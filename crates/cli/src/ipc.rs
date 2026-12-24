//! Versioned stdio NDJSON IPC host for isolated read-only Python workers.
//!
//! Only Rust owns SQLite WAL writes. Workers receive a scrubbed environment
//! (zero API credentials), emit diagnostics strictly on stderr, and return
//! typed proposals on stdout framed as newline-delimited JSON.

use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::{
    env,
    error::Error,
    io::{BufRead, BufReader, Read, Write},
    path::Path,
    process::{Child, Command, Stdio},
    sync::mpsc,
    thread,
    time::{Duration, Instant},
};

pub const IPC_SCHEMA_VERSION: u32 = 1;
const MAX_FRAME_BYTES: usize = 4 << 20;

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(tag = "type", rename_all = "snake_case")]
pub enum HostFrame {
    Hello {
        schema_version: u32,
    },
    RunTask {
        request_id: String,
        task_id: String,
        lease_id: String,
        kind: String,
        payload: Value,
    },
    Cancel {
        request_id: String,
        task_id: String,
    },
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(tag = "type", rename_all = "snake_case")]
pub enum WorkerFrame {
    Ready {
        schema_version: u32,
        backend: String,
        capabilities: Vec<String>,
    },
    Heartbeat {
        request_id: String,
        task_id: String,
        lease_id: String,
    },
    Proposal {
        request_id: String,
        task_id: String,
        lease_id: String,
        proposal: Value,
    },
    Error {
        request_id: Option<String>,
        code: String,
        message: String,
    },
}

#[derive(Debug, Clone, Serialize)]
pub struct WorkerOutcome {
    pub backend: String,
    pub capabilities: Vec<String>,
    pub heartbeats: u64,
    pub proposal: Value,
    pub stderr_lines: usize,
}

fn is_secret_env_name(name: &str) -> bool {
    let upper = name.to_ascii_uppercase();
    ["API_KEY", "TOKEN", "SECRET", "PASSWORD", "COOKIE"]
        .iter()
        .any(|needle| upper.contains(needle))
}

fn apply_scrubbed_env(cmd: &mut Command) {
    cmd.env_clear();
    for (k, v) in env::vars() {
        let keep = matches!(
            k.to_ascii_uppercase().as_str(),
            "PATH" | "SYSTEMROOT" | "WINDIR" | "TEMP" | "TMP" | "HOME" | "USERPROFILE" | "LANG"
        );
        if keep && !is_secret_env_name(&k) {
            cmd.env(k, v);
        }
    }
    cmd.env("PYTHONUTF8", "1");
    cmd.env("PYTHONUNBUFFERED", "1");
}

fn send_frame(stdin: &mut impl Write, frame: &HostFrame) -> Result<(), Box<dyn Error>> {
    let mut line = serde_json::to_vec(frame)?;
    if line.len() > MAX_FRAME_BYTES {
        return Err("IPC host frame exceeds size limit".into());
    }
    line.push(b'\n');
    stdin.write_all(&line)?;
    stdin.flush()?;
    Ok(())
}

fn recv_frame(
    rx: &mpsc::Receiver<Result<String, String>>,
    deadline: Instant,
) -> Result<WorkerFrame, Box<dyn Error>> {
    let now = Instant::now();
    if now >= deadline {
        return Err("IPC worker timed out".into());
    }
    let raw = match rx.recv_timeout(deadline - now) {
        Ok(Ok(line)) => line,
        Ok(Err(msg)) => return Err(msg.into()),
        Err(_) => return Err("IPC worker timed out".into()),
    };
    if raw.len() > MAX_FRAME_BYTES {
        return Err("IPC worker frame exceeds size limit".into());
    }
    let frame: WorkerFrame =
        serde_json::from_str(&raw).map_err(|e| format!("invalid IPC worker JSON frame: {e}"))?;
    Ok(frame)
}

fn cleanup(child: &mut Child) {
    let _ = child.kill();
    let _ = child.wait();
}

pub struct WorkerTask<'a> {
    pub python_bin: &'a str,
    pub script: &'a Path,
    pub request_id: &'a str,
    pub task_id: &'a str,
    pub lease_id: &'a str,
    pub kind: &'a str,
    pub payload: Value,
    pub timeout: Duration,
    pub schema_version: u32,
}

pub fn run_python_worker(task: WorkerTask<'_>) -> Result<WorkerOutcome, Box<dyn Error>> {
    let WorkerTask {
        python_bin,
        script,
        request_id,
        task_id,
        lease_id,
        kind,
        payload,
        timeout,
        schema_version,
    } = task;
    let mut cmd = Command::new(python_bin);
    cmd.arg("-I")
        .arg(script)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    apply_scrubbed_env(&mut cmd);

    let mut child = cmd.spawn()?;
    let mut stdin = child.stdin.take().ok_or("missing worker stdin")?;
    let stdout = child.stdout.take().ok_or("missing worker stdout")?;
    let stderr = child.stderr.take().ok_or("missing worker stderr")?;

    let (tx, rx) = mpsc::channel::<Result<String, String>>();
    thread::spawn(move || {
        let reader = BufReader::new(stdout);
        for line in reader.lines() {
            match line {
                Ok(text) => {
                    if tx.send(Ok(text)).is_err() {
                        break;
                    }
                }
                Err(e) => {
                    let _ = tx.send(Err(format!("stdout read failed: {e}")));
                    break;
                }
            }
        }
    });

    let stderr_handle = thread::spawn(move || {
        let mut buf = String::new();
        let _ = stderr.take(1 << 20).read_to_string(&mut buf);
        buf.lines().count()
    });

    let deadline = Instant::now() + timeout;
    let outcome = (|| -> Result<WorkerOutcome, Box<dyn Error>> {
        send_frame(&mut stdin, &HostFrame::Hello { schema_version })?;
        let (backend, capabilities) = match recv_frame(&rx, deadline)? {
            WorkerFrame::Ready {
                schema_version: sv,
                backend,
                capabilities,
            } => {
                if sv != IPC_SCHEMA_VERSION {
                    return Err(format!("IPC schema mismatch: worker reported v{sv}").into());
                }
                (backend, capabilities)
            }
            WorkerFrame::Error { code, message, .. } => {
                return Err(format!("IPC worker rejected handshake ({code}): {message}").into());
            }
            other => return Err(format!("unexpected IPC handshake frame: {other:?}").into()),
        };

        send_frame(
            &mut stdin,
            &HostFrame::RunTask {
                request_id: request_id.into(),
                task_id: task_id.into(),
                lease_id: lease_id.into(),
                kind: kind.into(),
                payload,
            },
        )?;

        let mut heartbeats = 0u64;
        let proposal = loop {
            match recv_frame(&rx, deadline)? {
                WorkerFrame::Heartbeat {
                    request_id: rid,
                    task_id: tid,
                    lease_id: lid,
                } => {
                    if rid != request_id || tid != task_id || lid != lease_id {
                        return Err("IPC heartbeat mismatched request/task/lease".into());
                    }
                    heartbeats += 1;
                }
                WorkerFrame::Proposal {
                    request_id: rid,
                    task_id: tid,
                    lease_id: lid,
                    proposal,
                } => {
                    if rid != request_id || tid != task_id || lid != lease_id {
                        return Err("IPC proposal mismatched request/task/lease".into());
                    }
                    break proposal;
                }
                WorkerFrame::Error { code, message, .. } => {
                    return Err(format!("IPC worker error ({code}): {message}").into());
                }
                other => return Err(format!("unexpected IPC worker frame: {other:?}").into()),
            }
        };

        drop(stdin);
        let _ = child.wait();
        Ok(WorkerOutcome {
            backend,
            capabilities,
            heartbeats,
            proposal,
            stderr_lines: 0,
        })
    })();

    match outcome {
        Ok(mut out) => {
            out.stderr_lines = stderr_handle.join().unwrap_or(0);
            Ok(out)
        }
        Err(err) => {
            cleanup(&mut child);
            let _ = stderr_handle.join();
            Err(err)
        }
    }
}

pub fn cli_probe(args: &[String]) -> Result<(), Box<dyn Error>> {
    if args.len() != 3 {
        return Err("usage: scriptorium-cli ipc-probe PYTHON WORKER_PY KIND".into());
    }
    let out = run_python_worker(WorkerTask {
        python_bin: &args[0],
        script: Path::new(&args[1]),
        request_id: "req-cli-1",
        task_id: "task-cli-1",
        lease_id: "lease-cli-1",
        kind: &args[2],
        payload: serde_json::json!({"text": "Scriptorium IPC probe"}),
        timeout: Duration::from_secs(10),
        schema_version: IPC_SCHEMA_VERSION,
    })?;
    println!("{}", serde_json::to_string(&out)?);
    Ok(())
}
