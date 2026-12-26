"""Build the standalone Scriptorium 4.2 desktop bundle.

Assembles:
  - `Scriptorium Studio.exe` (Tauri 2 shell)
  - `host/` (PyInstaller onedir Python host with swarm + PDF/DOCX + httpx)
  - `bin/scriptorium-cli.exe` (Rust SQLite WAL runtime)
  - `studio-dist/` (built Vite React Studio UI)
  - `README-QUICKSTART.txt` (bilingual researcher quick-start guide)

Verifies the assembled bundle with `--verify-install` and an isolated HTTP
`bootstrap` smoke check (without Python/Cargo on PATH), then zips it with SHA-256.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "apps/desktop/src-tauri"
VERSION = json.loads((DESKTOP / "tauri.conf.json").read_text(encoding="utf-8"))["version"]
IS_WIN = os.name == "nt"


def native_target(system: str, machine: str) -> str:
    os_name = {"Windows": "windows", "Darwin": "macos", "Linux": "linux"}.get(system)
    arch = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}.get(machine.lower())
    if not os_name or not arch:
        raise ValueError(f"Unsupported desktop target: {system} {machine}")
    return f"{os_name}-{arch}"


def binary_target(path: Path) -> str:
    """Check the actual CPU of a native executable, including reused builds."""
    with path.open("rb") as handle:
        header = handle.read(64)
        if header[:2] == b"MZ":
            handle.seek(struct.unpack_from("<I", header, 60)[0])
            signature, machine = struct.unpack("<4sH", handle.read(6))
            if signature != b"PE\0\0":
                raise ValueError(f"Invalid PE: {path}")
            system, mapping = "windows", {0x8664: "x64", 0xAA64: "arm64"}
        elif header[:6] == b"\x7fELF\x02\x01":
            machine = struct.unpack_from("<H", header, 18)[0]
            system, mapping = "linux", {62: "x64", 183: "arm64"}
        elif header[:4] in (b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"):
            # The macOS Python framework may contain both native slices.
            stride = 20 if header[3] == 0xBE else 32
            count = struct.unpack_from(">I", header, 4)[0]
            if not 1 <= count <= 32:
                raise ValueError(f"Invalid Mach-O architecture count: {path}")
            handle.seek(8)
            architectures = {struct.unpack(">I", handle.read(stride)[:4])[0] for _ in range(count)}
            supported = {0x01000007: "x64", 0x0100000C: "arm64"}
            if len(architectures) == 1:
                machine = architectures.pop()
            else:
                machine = next((code for code, arch in supported.items()
                                if f"macos-{arch}" == PLAT and code in architectures), None)
            system, mapping = "macos", supported
        elif header[:4] == b"\xcf\xfa\xed\xfe":
            machine = struct.unpack_from("<I", header, 4)[0]
            system, mapping = "macos", {0x01000007: "x64", 0x0100000C: "arm64"}
        else:
            raise ValueError(f"Unknown native binary: {path}")
        if machine not in mapping:
            raise ValueError(f"Unsupported CPU {machine}: {path}")
        return f"{system}-{mapping[machine]}"


PLAT = native_target(platform.system(), platform.machine())
BUNDLE_NAME = f"scriptorium-desktop-{VERSION}-{PLAT}"
OUT_ROOT = ROOT / "output"
STAGE = OUT_ROOT / f".desktop-stage-{PLAT}"
BUNDLE_DIR = OUT_ROOT / BUNDLE_NAME
ZIP_PATH = OUT_ROOT / f"{BUNDLE_NAME}-portable.zip"
SETUP_EXE = OUT_ROOT / f"Scriptorium-Studio-{VERSION}-{PLAT}-Setup.exe"
SUMS_PATH = OUT_ROOT / f"{BUNDLE_NAME}-SHA256SUMS.txt"

QUICKSTART_TEXT = """Scriptorium 4.2 Studio — Portable Researcher Desktop
===================================================

[中文快速启动]
1. 完整解压本压缩包到任意本机英文或中文目录（无需安装 Python / Node / Rust）。
2. 双击 `Scriptorium Studio.exe` 即可打开桌面工作台（仅监听本机 127.0.0.1，数据留在本机）。
3. 点击左侧「模型与费用」或「蜂群研究」，输入主力模型（例如 `deepseek-v4.1-flash-1214`）
   及供应商 API Key（仅保存于本机工作区 `.env.local`，绝不写入项目文件、导出或网络日志）。
4. 导入原典（PDF / TEI-XML / TXT / MD / DOCX），在「蜂群研究」选择「万字文本学辨析 (Textology 10K)」
   即可一键并发生成带真实原典锚点、异文 diff 与术语谱系的初稿，事后自由审改并导出 MD / DOCX。
5. 自检命令（可选）：`Scriptorium Studio.exe --verify-install`

[English Quick Start]
1. Extract the full archive to any local directory (no Python / Node / Rust required).
2. Double-click `Scriptorium Studio.exe` (binds strictly to 127.0.0.1; all data stays local).
3. Open "Models & Budget" or "Swarm" to configure a model ID and local API key
   (stored only in your local workspace `.env.local`; never exported or committed).
4. Import primary sources (PDF / TEI-XML / TXT / MD / DOCX) and run a concurrent research swarm.
   Outputs are clearly marked as AI drafts with code-verified evidence offsets for human revision.
"""


def run(cmd: list[str], cwd: Path = ROOT, env: dict[str, str] | None = None) -> None:
    print(">>", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, env=env, check=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def smoke_test_bundle(bundle_dir: Path) -> None:
    exe_name = "Scriptorium Studio.exe" if IS_WIN else "Scriptorium Studio"
    host_name = "scriptorium-host.exe" if IS_WIN else "scriptorium-host"
    cli_name = "scriptorium-cli.exe" if IS_WIN else "scriptorium-cli"

    app_exe = bundle_dir / exe_name
    host_exe = bundle_dir / "host" / host_name
    cli_exe = bundle_dir / "bin" / cli_name
    dist_dir = bundle_dir / "studio-dist"

    for path in (app_exe, host_exe, cli_exe):
        actual = binary_target(path)
        if actual != PLAT:
            raise ValueError(f"{path.name}: expected {PLAT}, found {actual}")

    # 1. Desktop shell --verify-install self-check
    proc = subprocess.run(
        [str(app_exe), "--verify-install"],
        capture_output=True,
        text=True,
        timeout=45,
        check=True,
    )
    print("VERIFY_INSTALL:", proc.stdout.strip(), flush=True)
    assert "SCRIPTORIUM_DESKTOP_OK" in proc.stdout

    # 2. Isolated host HTTP bootstrap test with minimal PATH (no Python/Cargo).
    with tempfile.TemporaryDirectory(prefix="scr-bundle-smoke-") as td:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        tmp = Path(td)
        home = tmp / "workspace"
        lib = tmp / "library"
        home.mkdir()
        lib.mkdir()
        clean_env = {"SystemRoot": os.environ.get("SystemRoot", r"C:\Windows"), "PATH": "", "PYTHONUTF8": "1"} if IS_WIN else {"PATH": "/usr/bin:/bin", "PYTHONUTF8": "1"}
        host = subprocess.Popen(
            [
                str(host_exe),
                "--no-browser",
                "--port",
                "0",
                "--dist",
                str(dist_dir),
                "--binary",
                str(cli_exe),
                "--home",
                str(home),
                "--library",
                str(lib),
            ],
            env=clean_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            assert host.stdout is not None
            line = host.stdout.readline().strip()
            print("HOST_START:", line, flush=True)
            m = re.search(r"(http://127\.0\.0\.1:\d+/)", line)
            assert m, f"Unexpected host startup output: {line}"
            url = m.group(1)
            time.sleep(0.3)
            with opener.open(url, timeout=10) as res:
                html = res.read().decode("utf-8")
            tok_m = re.search(r'name="studio-session" content="([^"]+)"', html)
            assert tok_m, "Missing studio-session token meta tag"
            token = tok_m.group(1)

            def request(payload):
                req = urllib.request.Request(
                    url + "api",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "Origin": url.rstrip("/"),
                        "X-Studio": token,
                    },
                    method="POST",
                )
                with opener.open(req, timeout=20) as res:
                    return json.loads(res.read().decode("utf-8"))

            data = request({"op": "bootstrap"})
            assert len(data.get("swarmPresets", [])) >= 3, data
            assert "Qwen" in data.get("providers", {}), data
            if (host_exe.parent / "theses-demo.json").is_file():
                assert data.get("demoAvailable") is True
                case = request({"op": "thesesDemo"})
                assert len(case["sources"]) == 3 and len(case["work"]["demo"]["guide"]) == 3
                saved = request({
                    "op": "demoFeedback", "id": case["project"]["id"], "command": "demo-smoke",
                    "expected": case["run"]["revision"], "data": {"text": "offline smoke"},
                })
                assert saved["work"]["demo"]["feedback"] == "offline smoke"
                print("OFFLINE_CASE_OK", flush=True)
            print("ISOLATED_BOOTSTRAP_OK presets=", len(data["swarmPresets"]), "providers=", len(data["providers"]), flush=True)
        finally:
            host.terminate()
            try:
                host.wait(timeout=8)
            except subprocess.TimeoutExpired:
                host.kill()


def find_makensis() -> Path | None:
    which = shutil.which("makensis")
    if which:
        return Path(which)
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "tauri/NSIS/makensis.exe",
        Path(r"C:\Program Files (x86)\NSIS\makensis.exe"),
        Path(r"C:\Program Files\NSIS\makensis.exe"),
    ]
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def build_and_smoke_nsis(bundle_dir: Path) -> Path | None:
    if not IS_WIN:
        return None
    makensis = find_makensis()
    if makensis is None:
        print("MAKENSIS_NOT_FOUND: skipping Setup.exe installer", flush=True)
        return None
    nsi = ROOT / "scripts/installer.nsi"
    icon = ROOT / "apps/desktop/src-tauri/icons/icon.ico"
    if SETUP_EXE.exists():
        SETUP_EXE.unlink()
    run(
        [
            str(makensis),
            "/INPUTCHARSET",
            "UTF8",
            "/V2",
            f"/DAPP_VERSION={VERSION}",
            f"/DAPP_ARCH={PLAT.split('-')[1]}",
            f"/DSOURCE_DIR={bundle_dir}",
            f"/DOUTPUT_EXE={SETUP_EXE}",
            f"/DICON_FILE={icon}",
            str(nsi),
        ]
    )
    assert SETUP_EXE.is_file(), "Setup.exe was not generated"

    # Silent install -> --verify-install -> silent uninstall smoke test.
    with tempfile.TemporaryDirectory(prefix="scr-nsis-smoke-") as tmp:
        install_dir = Path(tmp) / "install"
        # NSIS requires /D=... as the final unquoted argument.
        subprocess.run([str(SETUP_EXE), "/S", "/SmokeOnly", f"/D={install_dir}"], check=True, timeout=180)
        installed_exe = install_dir / "Scriptorium Studio.exe"
        assert installed_exe.is_file(), f"Missing installed exe at {installed_exe}"
        proc = subprocess.run(
            [str(installed_exe), "--verify-install"],
            capture_output=True,
            text=True,
            timeout=45,
            check=True,
        )
        assert "SCRIPTORIUM_DESKTOP_OK" in proc.stdout, proc.stdout
        print("NSIS_INSTALL_VERIFY_OK:", proc.stdout.strip(), flush=True)
        uninstall = install_dir / "Uninstall.exe"
        assert uninstall.is_file(), "Missing Uninstall.exe"
        subprocess.run([str(uninstall), "/S", "/SmokeOnly"], check=True, timeout=90)
        time.sleep(1.5)
        print("NSIS_UNINSTALL_OK", flush=True)
    return SETUP_EXE


def build_macos_app() -> Path:
    """Create a Finder-launchable app with sidecars under Contents/Resources."""
    app = STAGE / "Scriptorium Studio.app"
    contents = app / "Contents"
    resources = contents / "Resources"
    shell = contents / "MacOS" / "Scriptorium Studio"
    shell.parent.mkdir(parents=True)
    shutil.copy2(BUNDLE_DIR / shell.name, shell)
    for directory in ("host", "bin", "studio-dist"):
        shutil.copytree(BUNDLE_DIR / directory, resources / directory, symlinks=True)
    config = json.loads((DESKTOP / "tauri.conf.json").read_text(encoding="utf-8"))
    info = {
        "CFBundleExecutable": shell.name,
        "CFBundleIdentifier": config["identifier"],
        "CFBundleName": config["productName"],
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": VERSION,
        "CFBundleVersion": VERSION,
        "NSHighResolutionCapable": True,
    }
    (contents / "Info.plist").write_bytes(plistlib.dumps(info))
    run([str(shell), "--verify-install"])
    archive = OUT_ROOT / f"{BUNDLE_NAME}.app.zip"
    run(["ditto", "-c", "-k", "--keepParent", str(app), str(archive)])
    return archive


def build_linux_deb() -> Path:
    """Install the sidecars and UI together so the desktop shell can resolve them."""
    root = STAGE / "deb"
    install = root / "opt/scriptorium-studio"
    shutil.copytree(BUNDLE_DIR, install, symlinks=True)
    control = root / "DEBIAN/control"
    control.parent.mkdir()
    cpu = "amd64" if PLAT.endswith("-x64") else "arm64"
    control.write_text(
        f"Package: scriptorium-studio\nVersion: {VERSION}\nArchitecture: {cpu}\n"
        "Maintainer: Scriptorium Contributors\n"
        "Depends: libwebkit2gtk-4.1-0, libgtk-3-0t64, libayatana-appindicator3-1\n"
        "Description: Scriptorium Studio desktop research workspace\n",
        encoding="utf-8",
    )
    desktop = root / "usr/share/applications/scriptorium-studio.desktop"
    desktop.parent.mkdir(parents=True)
    desktop.write_text(
        '[Desktop Entry]\nType=Application\nName=Scriptorium Studio\n'
        'Exec="/opt/scriptorium-studio/Scriptorium Studio"\n'
        'Icon=scriptorium-studio\nTerminal=false\nCategories=Education;Science;\n',
        encoding="utf-8",
    )
    icon = root / "usr/share/pixmaps/scriptorium-studio.png"
    icon.parent.mkdir(parents=True)
    shutil.copy2(DESKTOP / "icons/icon.png", icon)
    package = OUT_ROOT / f"{BUNDLE_NAME}.deb"
    run(["dpkg-deb", "--root-owner-group", "--build", str(root), str(package)])
    return package


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", choices=[f"{os}-{cpu}" for os in ("windows", "macos", "linux")
                                               for cpu in ("x64", "arm64")], default=PLAT)
    parser.add_argument("--demo", type=Path, help="Verified case data from scripts/prepare-demo.py")
    parser.add_argument(
        "--reuse-bundle",
        action="store_true",
        help="Reuse existing assembled bundle directory (refresh studio-dist, re-zip, rebuild Setup.exe).",
    )
    args = parser.parse_args()

    if args.target != PLAT or binary_target(Path(sys.executable)) != PLAT:
        parser.error(f"Native {args.target} runner and Python required, detected {PLAT}")
    if not args.demo:
        run([sys.executable, "scripts/prepare-demo.py"])
        args.demo = OUT_ROOT / "theses-demo.json"
    sys.path.insert(0, str(ROOT))
    from apps.host import demo
    demo.load(args.demo)
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    if args.reuse_bundle and BUNDLE_DIR.is_dir():
        dist_target = BUNDLE_DIR / "studio-dist"
        if dist_target.exists():
            shutil.rmtree(dist_target)
        shutil.copytree(ROOT / "apps/studio/dist", dist_target)
    else:
        if STAGE.exists():
            shutil.rmtree(STAGE)
        STAGE.mkdir(parents=True)
        if BUNDLE_DIR.exists():
            shutil.rmtree(BUNDLE_DIR)

        # 1. Build Studio frontend
        npm = "npm.cmd" if IS_WIN else "npm"
        run([npm, "--prefix", "apps/studio", "run", "build"])

        # 2. Build Rust CLI release
        run(["cargo", "build", "--release", "--locked", "-p", "scriptorium-cli"])

        # 3. Build standalone Python host (onedir)
        hidden = [
            "apps.host.server",
            "apps.host.swarm",
            "apps.host.swarm_tools",
            "apps.host.agent_runner",
            "apps.host.exchange",
            "apps.host.csl_format",
            "apps.host.academic_connectors",
            "apps.host.figure_ir",
            "apps.host.figures",
            "apps.host.figure_worker",
            "apps.host.paper_worker",
            "apps.host.topology_worker",
            "apps.host.notebook_worker",
            "apps.host.obsidian",
            "apps.host.proofs",
            "apps.host.logic",
            "scriptorium.plugin.security",
            "scriptorium.plugin.core",
            "httpx",
            "docx",
            "pymupdf",
            "matplotlib.backends.backend_agg",
            "matplotlib.backends.backend_pdf",
            "matplotlib.backends.backend_svg",
        ]
        excludes = [
            "scipy",
            "pandas",
            "numba",
            "llvmlite",
            "torch",
            "torchvision",
            "torchaudio",
            "tensorflow",
            "sklearn",
            "seaborn",
            "plotly",
            "bokeh",
            "sympy",
            "cv2",
            "IPython",
            "ipykernel",
            "jupyter",
            "notebook",
            "pytest",
            "ruff",
            "playwright",
            "misaka",
            "aiohttp",
            "openai",
            "anthropic",
            "transformers",
            "tkinter",
            "_tkinter",
            "tcl",
            "tk",
        ]
        pyinstaller_cmd = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onedir",
            "--console",
            "--name",
            "scriptorium-host",
            "--paths",
            str(ROOT),
            "--distpath",
            str(STAGE / "pydist"),
            "--workpath",
            str(STAGE / "pybuild"),
            "--specpath",
            str(STAGE),
            "--collect-data",
            "docx",
        ]
        pyinstaller_cmd.extend([
            "--add-data", f"{ROOT / 'apps/host/figure_worker.py'}:apps/host",
        ])
        for exc in excludes:
            pyinstaller_cmd.extend(["--exclude-module", exc])
        for mod in hidden:
            pyinstaller_cmd.extend(["--hidden-import", mod])
        pyinstaller_cmd.append(str(ROOT / "scripts/host_entry.py"))
        run(pyinstaller_cmd)

        # 4. Build Tauri 2 desktop shell release
        run(
            [
                "cargo",
                "build",
                "--release",
                "--locked",
                "--manifest-path",
                "apps/desktop/src-tauri/Cargo.toml",
            ]
        )

        # 5. Assemble portable bundle layout
        BUNDLE_DIR.mkdir(parents=True)
        exe_ext = ".exe" if IS_WIN else ""
        desktop_src = ROOT / "apps/desktop/src-tauri/target/release" / f"scriptorium-desktop{exe_ext}"
        cli_src = ROOT / "target/release" / f"scriptorium-cli{exe_ext}"
        host_src = STAGE / "pydist/scriptorium-host"
        dist_src = ROOT / "apps/studio/dist"

        shutil.copy2(desktop_src, BUNDLE_DIR / f"Scriptorium Studio{exe_ext}")
        (BUNDLE_DIR / "bin").mkdir()
        shutil.copy2(cli_src, BUNDLE_DIR / "bin" / f"scriptorium-cli{exe_ext}")
        shutil.copytree(host_src, BUNDLE_DIR / "host", symlinks=True)
        shutil.copytree(dist_src, BUNDLE_DIR / "studio-dist")

    shutil.copy2(args.demo, BUNDLE_DIR / "host" / "theses-demo.json")
    quickstart = QUICKSTART_TEXT if IS_WIN else QUICKSTART_TEXT.replace("Scriptorium Studio.exe", "Scriptorium Studio")
    (BUNDLE_DIR / "README-QUICKSTART.txt").write_text(quickstart, encoding="utf-8")
    with (BUNDLE_DIR / "README-QUICKSTART.txt").open("a", encoding="utf-8") as guide:
        guide.write("\n离线体验：在项目列表打开《提纲》快速导览，无需密钥或馆藏。\n")
        guide.write("Offline case: select the Theses on Feuerbach guide in the project list.\n")
    # Check the executable headers before launching the bundle or creating an archive.
    smoke_test_bundle(BUNDLE_DIR)

    # 7. Zip portable archive
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file_path in sorted(BUNDLE_DIR.rglob("*")):
            name = f"{BUNDLE_NAME}/{file_path.relative_to(BUNDLE_DIR).as_posix()}"
            if file_path.is_symlink():
                entry = zipfile.ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = 0o120777 << 16
                zf.writestr(entry, os.readlink(file_path))
            elif file_path.is_file():
                zf.write(file_path, arcname=name)

    sums = [f"{sha256_file(ZIP_PATH)}  {ZIP_PATH.name}"]
    zip_mb = ZIP_PATH.stat().st_size / (1024 * 1024)
    print(f"PORTABLE_BUNDLE_READY: {ZIP_PATH} ({zip_mb:.2f} MB)", flush=True)

    # 8. Build the OS-specific desktop package alongside the portable archive.
    if IS_WIN:
        setup = build_and_smoke_nsis(BUNDLE_DIR)
        if setup is None:
            raise RuntimeError("NSIS is required for Windows desktop packages")
    elif PLAT.startswith("macos-"):
        setup = build_macos_app()
    else:
        setup = build_linux_deb()
    sums.append(f"{sha256_file(setup)}  {setup.name}")
    size_mb = setup.stat().st_size / (1024 * 1024)
    print(f"DESKTOP_PACKAGE_READY: {setup} ({size_mb:.2f} MB)", flush=True)

    SUMS_PATH.write_bytes(("\n".join(sums) + "\n").encode("utf-8"))
    print("SHA256SUMS:\n" + "\n".join(sums), flush=True)


if __name__ == "__main__":
    main()
