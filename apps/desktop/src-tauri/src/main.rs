#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    if std::env::args().any(|a| a == "--verify-install") {
        match scriptorium_desktop_lib::verify_install() {
            Ok(url) => {
                println!("SCRIPTORIUM_DESKTOP_OK {url}");
                std::process::exit(0);
            }
            Err(err) => {
                eprintln!("SCRIPTORIUM_DESKTOP_FAIL {err}");
                std::process::exit(1);
            }
        }
    }
    scriptorium_desktop_lib::run();
}
