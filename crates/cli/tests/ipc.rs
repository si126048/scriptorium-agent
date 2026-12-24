use std::path::PathBuf;
use std::process::Command;

fn worker_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("..")
        .join("..")
        .join("apps")
        .join("host")
        .join("ipc_worker.py")
}

fn python_bin() -> &'static str {
    if cfg!(windows) {
        "python"
    } else {
        "python3"
    }
}

#[test]
fn cli_ipc_probe_scrubs_secrets_isolates_stderr_and_returns_proposal() {
    let exe = env!("CARGO_BIN_EXE_scriptorium-cli");
    let out = Command::new(exe)
        .args([
            "ipc-probe",
            python_bin(),
            worker_path().to_str().unwrap(),
            "echo_proposal",
        ])
        .env("DASHSCOPE_API_KEY", "sk-test-must-be-scrubbed")
        .env("OPENAI_API_KEY", "sk-openai-must-be-scrubbed")
        .output()
        .expect("run scriptorium-cli ipc-probe");
    assert!(
        out.status.success(),
        "stderr={}",
        String::from_utf8_lossy(&out.stderr)
    );
    let parsed: serde_json::Value = serde_json::from_slice(&out.stdout).unwrap();
    assert_eq!(parsed["backend"], "scriptorium-python-ipc-readonly");
    assert_eq!(parsed["heartbeats"], 1);
    assert_eq!(parsed["proposal"]["readOnly"], true);
    assert_eq!(
        parsed["proposal"]["credentialEnvKeys"],
        serde_json::json!([])
    );
    assert!(parsed["stderr_lines"].as_u64().unwrap() >= 2);
}

#[test]
fn cli_ipc_probe_fails_closed_on_corrupt_worker_stdout() {
    let exe = env!("CARGO_BIN_EXE_scriptorium-cli");
    let out = Command::new(exe)
        .args([
            "ipc-probe",
            python_bin(),
            worker_path().to_str().unwrap(),
            "bad_frame_test",
        ])
        .output()
        .expect("run scriptorium-cli ipc-probe bad_frame_test");
    assert!(!out.status.success());
    let stderr = String::from_utf8_lossy(&out.stderr);
    assert!(stderr.contains("invalid IPC worker JSON frame"), "{stderr}");
}
