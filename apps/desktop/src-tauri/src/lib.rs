//! Minimal loopback host lifecycle guard for Scriptorium 4.0 Desktop (Tauri 2).
//!
//! Security invariants:
//! - Binds strictly to `http://127.0.0.1:<port>/` — never `0.0.0.0`, external hosts, or `file://`.
//! - Grants only `core:default` to the webview (zero frontend shell/fs/http plugins).
//! - Cleanly terminates the child Python host on `RunEvent::Exit`.

use std::{
    io::{BufRead, BufReader},
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::Mutex,
};
use tauri::{Manager, RunEvent};

struct HostProcess(Mutex<Option<Child>>);

/// Accept ONLY strict loopback URLs printed by `apps.host.server`.
pub fn validate_loopback_url(raw: &str) -> Result<String, String> {
    let trimmed = raw.trim();
    let Some(rest) = trimmed.strip_prefix("http://127.0.0.1:") else {
        return Err(format!("refusing non-loopback host URL: {trimmed}"));
    };
    let (port_str, suffix) = match rest.split_once('/') {
        Some((p, s)) => (p, s),
        None => (rest, ""),
    };
    let port: u16 = port_str
        .parse()
        .map_err(|_| format!("invalid loopback port in URL: {trimmed}"))?;
    if port == 0 {
        return Err("loopback port must be non-zero".into());
    }
    if !suffix.is_empty() {
        return Err(format!("unexpected path suffix in loopback URL: {trimmed}"));
    }
    Ok(format!("http://127.0.0.1:{port}/"))
}

fn find_repo_root() -> Option<PathBuf> {
    let mut cur = std::env::current_exe().ok()?.parent()?.to_path_buf();
    for _ in 0..8 {
        if cur.join("apps/host/server.py").is_file() {
            return Some(cur);
        }
        cur = cur.parent()?.to_path_buf();
    }
    if let Ok(cwd) = std::env::current_dir() {
        if cwd.join("apps/host/server.py").is_file() {
            return Some(cwd);
        }
    }
    None
}

fn spawn_host(root: &Path, home: &Path) -> Result<(Child, String), String> {
    let python = if cfg!(windows) { "python" } else { "python3" };
    let mut cmd = Command::new(python);
    cmd.current_dir(root)
        .env("PYTHONUTF8", "1")
        .args([
            "-m",
            "apps.host.server",
            "--no-browser",
            "--port",
            "0",
            "--home",
        ])
        .arg(home)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit());
    let mut child = cmd
        .spawn()
        .map_err(|e| format!("failed to launch Python host: {e}"))?;
    let stdout = child
        .stdout
        .take()
        .ok_or_else(|| "missing stdout pipe from Python host".to_string())?;
    let mut line = String::new();
    BufReader::new(stdout)
        .read_line(&mut line)
        .map_err(|e| format!("failed reading host startup URL: {e}"))?;
    let candidate = line.split_whitespace().last().unwrap_or("");
    let url = validate_loopback_url(candidate).inspect_err(|_| {
        let _ = child.kill();
        let _ = child.wait();
    })?;
    Ok((child, url))
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .manage(HostProcess(Mutex::new(None)))
        .setup(|app| {
            if let Some(root) = find_repo_root() {
                let home = app
                    .path()
                    .app_local_data_dir()
                    .unwrap_or_else(|_| root.join(".scriptorium/desktop"));
                if let Ok((child, url_str)) = spawn_host(&root, &home) {
                    if let Ok(parsed) = url_str.parse() {
                        if let Some(win) = app.get_webview_window("main") {
                            let _ = win.navigate(parsed);
                        }
                    }
                    *app.state::<HostProcess>().0.lock().unwrap() = Some(child);
                }
            }
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error building Scriptorium Studio desktop app");

    app.run(|handle, event| {
        if let RunEvent::Exit = event {
            if let Some(mut child) = handle
                .state::<HostProcess>()
                .0
                .lock()
                .ok()
                .and_then(|mut g| g.take())
            {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    });
}

#[cfg(test)]
mod tests {
    use super::validate_loopback_url;

    #[test]
    fn accepts_strict_loopback_origin() {
        assert_eq!(
            validate_loopback_url("http://127.0.0.1:43127/"),
            Ok("http://127.0.0.1:43127/".into())
        );
        assert_eq!(
            validate_loopback_url("http://127.0.0.1:5000"),
            Ok("http://127.0.0.1:5000/".into())
        );
    }

    #[test]
    fn rejects_non_loopback_and_malformed_urls() {
        for bad in [
            "https://evil.example/",
            "http://0.0.0.0:43127/",
            "file:///etc/passwd",
            "http://127.0.0.1:0/",
            "http://127.0.0.1:43127/extra",
            "http://127.0.0.1.evil.com:43127/",
        ] {
            assert!(validate_loopback_url(bad).is_err(), "should reject {bad}");
        }
    }
}
