# Scriptorium 4.0 Desktop (Tauri 2)

Independent desktop wrapper around **Scriptorium 4.0 Studio** (`apps/studio/dist`) and the local loopback host (`apps/host/server.py`).

## Security Design
- Minimal Tauri 2 capability (`core:default` only — zero frontend shell, filesystem, or HTTP plugins).
- Strictly validates the spawned loopback host URL against `^http://127\.0\.0\.1:<port>/$` before navigating the WebView.
- Terminates the child Python host cleanly on application exit.
- Isolated from the root Cargo workspace (`[workspace]` table in `src-tauri/Cargo.toml`) so headless Linux CI stays fast and GTK-free.

## Prerequisites
- **Rust stable** + **`cargo-tauri`** (`cargo install tauri-cli`)
- **Python 3.12+** with `pip install -r apps/host/requirements.txt`
- **Node.js 22.12+** for building `apps/studio/dist`
- Platform WebView dependencies:
  - Windows: WebView2 Runtime (preinstalled on Windows 11)
  - macOS: Xcode Command Line Tools
  - Linux: `libwebkit2gtk-4.1-dev`, `libgtk-3-dev`, `libayatana-appindicator3-dev`

## Build & Run

```powershell
# 1. Build the Rust CLI & Studio frontend
cargo build --locked -p scriptorium-cli
npm --prefix apps/studio run build

# 2. Run unit tests for the desktop wrapper
cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml

# 3. Launch or package via Tauri 2 CLI
cd apps/desktop
cargo tauri dev
# Standalone Windows release executable (verified: 8,826,368 bytes, no external bundler needed):
cargo tauri build --no-bundle
# Full installer (requires NSIS / WiX installed locally):
cargo tauri build
```

Verified local Windows release binary (ignored by Git):
- Path: `apps/desktop/src-tauri/target/release/scriptorium-desktop.exe`
- Size: `8,826,368 bytes` (`~8.4 MB`)
- SHA-256: `7f43e261a2bbd802650e3e2438d29e508de5def695dbfddb9ef2ee38005f6452`
