"""Offline pre-release security, legal/NOTICE, lockfile, and SBOM audit gate (P6-REL).

Pure Python stdlib. Checks ONLY git-tracked files, never reads private user
libraries, and fails closed on forbidden tracked files or real secret patterns.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import tomllib
from hashlib import sha256
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_ARTIFACTS = (
    "LICENSE",
    "NOTICE",
    "LICENSE-MISAKA",
    "Cargo.lock",
    "apps/studio/package-lock.json",
    "pyproject.toml",
    "apps/host/requirements.txt",
)

FORBIDDEN_PATH_PATTERNS = (
    re.compile(r"\.sqlite3?$", re.IGNORECASE),
    re.compile(r"\.db$", re.IGNORECASE),
    re.compile(r"(^|/)\.env(?!\.(?:example|sample|template)$)(\.|$)", re.IGNORECASE),
    re.compile(r"(^|/)\.scriptorium/"),
)

# High-confidence real credential patterns. Test files containing intentionally
# synthetic fake keys (`sk-Q9w8...`, `sk-ws-A1b2...`) are checked only against
# the concrete key-header prefix patterns below.
SECRET_PATTERNS = (
    ("bailian-ecdsa", re.compile(r"sk-ws-H\.[A-Za-z0-9._-]{20,}")),
    ("anthropic-key", re.compile(r"sk-ant-api[0-9A-Za-z_-]{20,}")),
    ("openai-proj-key", re.compile(r"sk-proj-[0-9A-Za-z_-]{20,}")),
    ("google-api-key", re.compile(r"AIzaSy[0-9A-Za-z_-]{20,}")),
    ("github-pat", re.compile(r"(?:ghp_|github_pat_)[0-9A-Za-z_]{20,}")),
    ("private-key-pem", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
)

BINARY_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".ico", ".gif", ".webp", ".pdf", ".zip"})


def _sha256_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def scan_text_for_secrets(text: str) -> list[str]:
    hits: list[str] = []
    for name, pattern in SECRET_PATTERNS:
        if pattern.search(text):
            hits.append(name)
    return hits


def build_sbom(root: Path) -> dict[str, Any]:
    """Generate a compact deterministic CycloneDX-style SBOM summary from lockfiles."""
    cargo_lock = root / "Cargo.lock"
    cargo_count = 0
    if cargo_lock.is_file():
        cargo_count = sum(
            1 for line in cargo_lock.read_text(encoding="utf-8").splitlines() if line == "[[package]]"
        )

    npm_lock = root / "apps/studio/package-lock.json"
    npm_count = 0
    if npm_lock.is_file():
        npm_data = json.loads(npm_lock.read_text(encoding="utf-8"))
        npm_count = len(npm_data.get("packages") or {})

    py_reqs = root / "apps/host/requirements.txt"
    host_deps = 0
    if py_reqs.is_file():
        host_deps = sum(
            1
            for line in py_reqs.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        )

    py_meta = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    project = py_meta.get("project", {})

    lock_hashes = {
        rel: _sha256_file(root / rel)
        for rel in ("Cargo.lock", "apps/studio/package-lock.json", "pyproject.toml", "apps/host/requirements.txt")
        if (root / rel).is_file()
    }
    return {
        "bomFormat": "ScriptoriumSBOM",
        "specVersion": "1.0",
        "component": {
            "name": project.get("name", "scriptorium"),
            "version": project.get("version", "0.0.0"),
            "license": project.get("license", "UNKNOWN"),
        },
        "counts": {
            "cargoPackages": cargo_count,
            "npmPackages": npm_count,
            "pythonHostRequirements": host_deps,
            "pythonPluginDependencies": len(project.get("dependencies", [])),
        },
        "lockfileSha256": lock_hashes,
    }


def run_audit(root: Path = ROOT) -> dict[str, Any]:
    missing_artifacts = [rel for rel in REQUIRED_ARTIFACTS if not (root / rel).is_file()]

    tracked = (
        subprocess.check_output(["git", "ls-files"], cwd=root, text=True, encoding="utf-8")
        .splitlines()
    )
    forbidden_paths = [
        rel for rel in tracked if any(pat.search(rel) for pat in FORBIDDEN_PATH_PATTERNS)
    ]

    secret_findings: list[dict[str, Any]] = []
    for rel in tracked:
        path = root / rel
        if path.suffix.lower() in BINARY_SUFFIXES or not path.is_file():
            continue
        if path.stat().st_size > 2 << 20:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        hits = scan_text_for_secrets(text)
        if hits:
            secret_findings.append({"path": rel, "patterns": hits})

    sbom = build_sbom(root)
    passed = not missing_artifacts and not forbidden_paths and not secret_findings
    return {
        "status": "passed" if passed else "failed",
        "missingArtifacts": missing_artifacts,
        "forbiddenTrackedPaths": forbidden_paths,
        "secretFindings": secret_findings,
        "trackedFilesScanned": len(tracked),
        "sbom": sbom,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Pre-release security, NOTICE & SBOM audit")
    parser.add_argument("--emit-sbom", type=Path, help="Optional path to write SBOM JSON")
    args = parser.parse_args()

    result = run_audit(ROOT)
    if args.emit_sbom:
        args.emit_sbom.parent.mkdir(parents=True, exist_ok=True)
        args.emit_sbom.write_text(
            json.dumps(result["sbom"], ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
