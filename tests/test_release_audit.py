"""Tests for P6 pre-release security, NOTICE, secret-scan & SBOM audit gate."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "verify-release-audit.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("verify_release_audit", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_release_audit_passes_and_emits_sbom(tmp_path: Path):
    mod = _load_module()
    res = mod.run_audit(ROOT)
    assert res["status"] == "passed", res
    assert res["missingArtifacts"] == []
    assert res["forbiddenTrackedPaths"] == []
    assert res["secretFindings"] == []
    assert res["sbom"]["counts"]["cargoPackages"] > 0
    assert res["sbom"]["counts"]["npmPackages"] > 0
    assert res["sbom"]["counts"]["pythonHostRequirements"] > 0
    out = tmp_path / "sbom.json"
    out.write_text(json.dumps(res["sbom"]), encoding="utf-8")
    assert json.loads(out.read_text(encoding="utf-8"))["bomFormat"] == "ScriptoriumSBOM"


def test_secret_scanner_detects_synthetic_credentials():
    mod = _load_module()
    assert "openai-proj-key" in mod.scan_text_for_secrets("sk-proj-" + "aB12" * 8)
    assert "anthropic-key" in mod.scan_text_for_secrets("sk-ant-api03-" + "zY98" * 8)
    assert "private-key-pem" in mod.scan_text_for_secrets("-----BEGIN " + "RSA PRIVATE KEY-----")
    assert mod.scan_text_for_secrets("ordinary humanities text with no secret") == []
