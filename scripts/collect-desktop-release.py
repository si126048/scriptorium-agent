"""Check the six packages from one release workflow run and create a handoff manifest."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

TARGETS = tuple(f"{os}-{arch}" for os in ("windows", "macos", "linux") for arch in ("x64", "arm64"))
ROOT = Path(__file__).resolve().parents[1]


def collect(folder: Path, revision: str):
    version = json.loads((ROOT / "apps/desktop/src-tauri/tauri.conf.json").read_text("utf8"))["version"]
    result = {"revision": revision, "version": version, "targets": {}}
    case_hashes = set()
    for target in TARGETS:
        name = f"scriptorium-desktop-{version}-{target}"
        sums = folder / f"{name}-SHA256SUMS.txt"
        portable = f"{name}-portable.zip"
        if target.startswith("windows-"):
            native = f"Scriptorium-Studio-{version}-{target}-Setup.exe"
        elif target.startswith("macos-"):
            native = f"{name}.app.zip"
        else:
            native = f"{name}.deb"
        files = {}
        for row in sums.read_text("utf8").splitlines():
            digest, file = row.split("  ", 1)
            if file in files or file not in (portable, native):
                raise ValueError(f"Unexpected package name: {file}")
            with (folder / file).open("rb") as handle:
                actual = hashlib.file_digest(handle, "sha256").hexdigest()
            if actual != digest:
                raise ValueError(f"Checksum mismatch: {file}")
            files[file] = actual
        if set(files) != {portable, native}:
            raise ValueError(f"Incomplete package pair: {target}")
        with ZipFile(folder / portable) as archive:
            data = archive.read(f"{name}/host/theses-demo.json")
            case_hashes.add(hashlib.sha256(data).hexdigest())
        result["targets"][target] = files
    if len(case_hashes) != 1:
        raise ValueError("Offline cases differ between targets")
    result["demoSha256"] = case_hashes.pop()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    manifest = collect(args.folder, args.revision)
    (args.folder / "desktop-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", "utf8")
    print("Six desktop package pairs verified")
