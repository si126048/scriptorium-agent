//! Minimal loopback host lifecycle guard for Scriptorium 4.1 Desktop (Tauri 2).
//!
//! Security invariants:
//! - Binds strictly to `http://127.0.0.1:<port>/` — never `0.0.0.0`, external hosts, or `file://`.
//! - Grants only `core:default` to the webview (zero frontend shell/fs/http plugins).
//! - Cleanly terminates the child host process on `RunEvent::Exit`.
//! - Prefers standalone bundled layout (`host/`, `bin/`, `studio-dist/`) with repo fallback.

use std::{
    io::{BufRead, BufReader},
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::Mutex,
};
use tauri::{Manager, RunEvent};

#[cfg(windows)]
use std::os::windows::process::CommandExt;

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

struct HostProcess(Mutex<Option<Child>>);

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum RuntimeMode {
    Bundled {
        host_bin: PathBuf,
        cli_bin: PathBuf,
        studio_dist: PathBuf,
    },
    RepoDev {
        repo_root: PathBuf,
    },
}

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

pub fn detect_bundled_layout(exe_dir: &Path) -> Option<RuntimeMode> {
    let host_name = if cfg!(windows) {
        "scriptorium-host.exe"
    } else {
        "scriptorium-host"
    };
    let cli_name = if cfg!(windows) {
        "scriptorium-cli.exe"
    } else {
        "scriptorium-cli"
    };
    let host_bin = exe_dir.join("host").join(host_name);
    let cli_bin = exe_dir.join("bin").join(cli_name);
    let studio_dist = exe_dir.join("studio-dist");
    if host_bin.is_file() && cli_bin.is_file() && studio_dist.join("index.html").is_file() {
        return Some(RuntimeMode::Bundled {
            host_bin,
            cli_bin,
            studio_dist,
        });
    }
    None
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

pub fn resolve_runtime_mode() -> Option<RuntimeMode> {
    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            if let Some(bundled) = detect_bundled_layout(dir) {
                return Some(bundled);
            }
            #[cfg(target_os = "macos")]
            if let Some(contents) = dir.parent() {
                if let Some(bundled) = detect_bundled_layout(&contents.join("Resources")) {
                    return Some(bundled);
                }
            }
        }
    }
    find_repo_root().map(|repo_root| RuntimeMode::RepoDev { repo_root })
}

fn spawn_host(mode: &RuntimeMode, home: &Path, library: &Path) -> Result<(Child, String), String> {
    let mut cmd = match mode {
        RuntimeMode::Bundled {
            host_bin,
            cli_bin,
            studio_dist,
        } => {
            let mut c = Command::new(host_bin);
            c.current_dir(host_bin.parent().unwrap_or(home))
                .env("PYTHONUTF8", "1")
                .args(["--no-browser", "--port", "0", "--dist"])
                .arg(studio_dist)
                .arg("--binary")
                .arg(cli_bin)
                .arg("--home")
                .arg(home)
                .arg("--library")
                .arg(library);
            c
        }
        RuntimeMode::RepoDev { repo_root } => {
            let python = if cfg!(windows) { "python" } else { "python3" };
            let mut c = Command::new(python);
            c.current_dir(repo_root)
                .env("PYTHONUTF8", "1")
                .args([
                    "-m",
                    "apps.host.server",
                    "--no-browser",
                    "--port",
                    "0",
                    "--home",
                ])
                .arg(home);
            c
        }
    };

    cmd.stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit());
    #[cfg(windows)]
    cmd.creation_flags(CREATE_NO_WINDOW);

    let mut child = cmd
        .spawn()
        .map_err(|e| format!("failed to launch Scriptorium host: {e}"))?;
    let stdout = child
        .stdout
        .take()
        .ok_or_else(|| "missing stdout pipe from Scriptorium host".to_string())?;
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

fn default_data_root() -> PathBuf {
    #[cfg(windows)]
    if let Ok(local) = std::env::var("LOCALAPPDATA") {
        return PathBuf::from(local).join("ScriptoriumStudio");
    }
    #[cfg(not(windows))]
    if let Ok(home) = std::env::var("HOME") {
        return PathBuf::from(home).join(".scriptorium-studio");
    }
    std::env::temp_dir().join("scriptorium-studio")
}

/// Fast headless self-check invoked with `--verify-install`.
pub fn verify_install() -> Result<String, String> {
    let mode = resolve_runtime_mode()
        .ok_or_else(|| "could not locate bundled host or repo checkout".to_string())?;
    let probe_root =
        std::env::temp_dir().join(format!("scriptorium-verify-{}", std::process::id()));
    let home = probe_root.join("workspace");
    let lib = probe_root.join("library");
    let _ = std::fs::create_dir_all(&home);
    let _ = std::fs::create_dir_all(&lib);
    let result = spawn_host(&mode, &home, &lib);
    let output = match result {
        Ok((mut child, url)) => {
            let _ = child.kill();
            let _ = child.wait();
            Ok(url)
        }
        Err(e) => Err(e),
    };
    let _ = std::fs::remove_dir_all(&probe_root);
    output
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .manage(HostProcess(Mutex::new(None)))
        .setup(|app| {
            if let Some(mode) = resolve_runtime_mode() {
                let data_root = app
                    .path()
                    .app_local_data_dir()
                    .unwrap_or_else(|_| default_data_root());
                let home = data_root.join("workspace");
                let library = data_root.join("library");
                let _ = std::fs::create_dir_all(&home);
                let _ = std::fs::create_dir_all(&library);
                if let Ok((child, url_str)) = spawn_host(&mode, &home, &library) {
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
    use super::{detect_bundled_layout, validate_loopback_url, RuntimeMode};
    use std::fs;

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

    #[test]
    fn detects_standalone_bundled_layout() {
        let base = std::env::temp_dir().join(format!("scr-bundle-test-{}", std::process::id()));
        let _ = fs::remove_dir_all(&base);
        fs::create_dir_all(base.join("host")).unwrap();
        fs::create_dir_all(base.join("bin")).unwrap();
        fs::create_dir_all(base.join("studio-dist")).unwrap();
        let host_name = if cfg!(windows) {
            "scriptorium-host.exe"
        } else {
            "scriptorium-host"
        };
        let cli_name = if cfg!(windows) {
            "scriptorium-cli.exe"
        } else {
            "scriptorium-cli"
        };
        fs::write(base.join("host").join(host_name), b"stub").unwrap();
        fs::write(base.join("bin").join(cli_name), b"stub").unwrap();
        fs::write(base.join("studio-dist/index.html"), b"<html></html>").unwrap();

        let detected = detect_bundled_layout(&base);
        let _ = fs::remove_dir_all(&base);
        assert!(matches!(detected, Some(RuntimeMode::Bundled { .. })));
    }
}
