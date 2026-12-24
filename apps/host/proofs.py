"""Formalization records are tied to the precise claim and evidence snapshot."""

import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from . import domain as dom
from .logic import compile_argument

VERSION = "4.19.0"
ROOT = Path(__file__).resolve().parents[2]


def compiler():
    executable = "lean.exe" if os.name == "nt" else "lean"
    local = ROOT / ".scriptorium" / "tools" / f"lean-{VERSION}-windows" / "bin" / executable
    path = os.getenv("SCRIPTORIUM_LEAN") or (
        str(local) if local.is_file() else shutil.which(executable)
    )
    if not path or not Path(path).is_file():
        return None
    return Path(path).resolve()


def verify(code):
    binary = compiler()
    if not binary:
        return {"state": "unavailable", "diagnostic": "请配置 Lean " + VERSION}
    with tempfile.TemporaryDirectory(prefix="scriptorium-lean-") as directory:
        env = {key: os.environ[key] for key in ("SystemRoot", "WINDIR") if key in os.environ}
        env.update(
            HOME=directory,
            USERPROFILE=directory,
            TMP=directory,
            TEMP=directory,
            PATH=str(binary.parent),
        )

        def run(args):
            return subprocess.run(
                [str(binary), *args],
                cwd=directory,
                env=env,
                timeout=25,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                capture_output=True,
                check=False,
            )

        try:
            version = run(["--version"])
            name = version.stdout.decode("utf-8", "replace").strip()
            if version.returncode or not re.match(
                r"Lean \(version " + re.escape(VERSION) + r"[,)]", name
            ):
                return {"state": "unavailable", "diagnostic": "需要 Lean " + VERSION}
            Path(directory, "Proof.lean").write_text(code, encoding="utf-8")
            result = run(["-j", "1", "Proof.lean"])
        except (subprocess.TimeoutExpired, OSError):
            return {"state": "error", "diagnostic": "Lean 进程启动失败或已超时"}
    output = (result.stdout + result.stderr).decode("utf-8", "replace").strip()
    expected = "'research_argument' does not depend on any axioms"
    passed = result.returncode == 0 and output == expected
    return {
        "state": "verified" if passed else "error",
        "compiler": name,
        "diagnostic": output[:3000],
        "axioms": [] if passed else None,
    }


def snapshot(p, claim):
    return {
        "claim": claim["id"],
        "text": claim["text"],
        "method": p["method"],
        "evidence": [dom.pick(p["evidence"], ref) for ref in claim["refs"]],
    }


def status(p, proof):
    claim = dom.pick(p["claims"], proof["claim"])
    if claim["state"] == "stale" or snapshot(p, claim) != proof["snapshot"]:
        return "stale"
    return proof["result"]["state"]


def create(p, data):
    claim = dom.pick(p["claims"], data["claim"])
    dom.require(claim["state"] != "stale" and claim["refs"], "请先核对主张及证据")
    review = {"reviewer": dom.field(data, "reviewer", 100), "note": dom.field(data, "note", 1200)}
    dom.require(data.get("confirmed") is True, "请先核对形式化映射")
    record = {
        "id": dom.uid(),
        "revision": p["rev"],
        "claim": claim["id"],
        "snapshot": snapshot(p, claim),
        "review": review,
        "toolchain": "leanprover/lean4:v" + VERSION,
    }
    if data.get("inapplicable"):
        record["result"] = {"state": "inapplicable"}
    else:
        premises = dom.field(data, "premises", 600).splitlines()
        premises = [line.strip() for line in premises if line.strip()]
        conclusion = dom.field(data, "conclusion", 160)
        argument = compile_argument(premises, conclusion)
        mapping = {
            symbol: dom.field(data["mapping"], symbol, 500) for symbol in argument["symbols"]
        }
        record.update(premises=premises, conclusion=conclusion, mapping=mapping, argument=argument)
        if not argument["satisfying"]:
            record["result"] = {"state": "inconsistent"}
        elif argument["counterexample"] is not None:
            record["result"] = {"state": "counterexample"}
        else:
            record["result"] = verify(argument["code"])
    p.setdefault("proofs", []).append(record)


def retry(p, data):
    proof = dom.pick(p.get("proofs", []), data["id"])
    dom.require(status(p, proof) in ("error", "unavailable"), "请先更新失效的形式化记录")
    proof["result"] = verify(proof["argument"]["code"])


def archive(p, key):
    proof = dom.pick(p.get("proofs", []), key)
    report = {**proof, "status": status(p, proof), "project": p["id"], "exportRevision": p["rev"]}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("report.json", json.dumps(report, ensure_ascii=False, indent=2))
        if "argument" in proof:
            z.writestr("Proof.lean", proof["argument"]["code"])
            z.writestr("lean-toolchain", proof["toolchain"] + "\n")
    return out.getvalue()
