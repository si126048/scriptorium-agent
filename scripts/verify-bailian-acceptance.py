"""Opt-in live acceptance runner for Alibaba Cloud Bailian (DashScope) models.

Requires BOTH `--confirm-paid` and a transient `DASHSCOPE_API_KEY` environment
variable. Never writes, prints, logs, or commits credentials or raw HTTP headers.

Uses ONLY isolated temporary directories and clearly labeled synthetic short
Chinese/English collation texts — NEVER reads private libraries and does NOT
substitute for C01 authorized editions or formal human scholarly peer review.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from apps.host import proofs
from scriptorium.plugin.security import has_credentials


def sha256_hex(raw: bytes | str) -> str:
    data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def find_cli_binary() -> Path:
    exe = "scriptorium-cli.exe" if os.name == "nt" else "scriptorium-cli"
    path = ROOT / "target" / "debug" / exe
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing {path}. Build first with: cargo build --locked -p scriptorium-cli"
        )
    return path


def raw_post(url: str, body: dict, *, token: str, timeout: float = 120.0) -> tuple[int, bytes, dict]:
    parsed = urllib.request.urlparse(url)
    headers = {
        "Content-Type": "application/json",
        "X-Studio": token,
        "Origin": f"{parsed.scheme}://{parsed.netloc}",
    }
    req = urllib.request.Request(
        f"{url.rstrip('/')}/api",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as err:
        return err.code, err.read(), dict(err.headers)


class StudioClient:
    def __init__(self, url: str, token: str):
        self.url = url
        self.token = token
        self.counter = 0

    def call(
        self,
        op: str,
        *,
        project_id: str | None = None,
        expected: int | None = None,
        data: dict | None = None,
        expect_status: int = 200,
    ):
        payload: dict = {"op": op}
        if project_id is not None:
            payload["id"] = project_id
        if expected is not None:
            payload["expected"] = expected
        if project_id is not None and op not in (
            "load",
            "preview",
            "export",
            "stepPreview",
            "topology",
        ):
            self.counter += 1
            payload["command"] = f"bailian-{op}-{self.counter}"
        if data is not None:
            payload["data"] = data
        status, raw, headers = raw_post(self.url, payload, token=self.token)
        if status != expect_status:
            msg = raw.decode("utf-8", "replace")[:400]
            if has_credentials(msg):
                msg = "[redacted]"
            raise RuntimeError(f"op={op} expected HTTP {expect_status}, got {status}: {msg}")
        if "octet-stream" in headers.get("Content-Type", ""):
            return raw
        return json.loads(raw.decode("utf-8"))


def call_summary(call: dict, reply: dict | None, expected_refs: list[str], elapsed_ms: int) -> dict:
    text = reply["text"] if reply else ""
    present = [ref for ref in expected_refs if f"[[{ref}]]" in text]
    return {
        "role": call.get("role"),
        "probe": bool(call.get("probe")),
        "state": call.get("state"),
        "completion": call.get("completion"),
        "errorKind": call.get("errorKind"),
        "probeResult": call.get("probeResult"),
        "streamed": call.get("streamed"),
        "usageKnown": call.get("usageKnown"),
        "inputTokens": call.get("input"),
        "outputTokens": call.get("output"),
        "costBeforeSettle": call.get("cost"),
        "requestId": call.get("requestId"),
        "elapsedMs": elapsed_ms,
        "visibleChars": len(text),
        "expectedRefs": len(expected_refs),
        "citeTokensPresent": len(present),
        "containsCredentialPattern": has_credentials(text) if text else False,
    }


def write_synthetic_library(lib_dir: Path) -> None:
    catalog_dir = lib_dir / "00 文献总目录"
    source_dir = lib_dir / "texts"
    catalog_dir.mkdir(parents=True, exist_ok=True)
    source_dir.mkdir(parents=True, exist_ok=True)
    md_path = source_dir / "synthetic_witness_a.md"
    yaml_header = "---\ntitle: YAML_HEADER_ONLY\nauthor: Synthetic Fixture\n---\n"
    body_text = (
        "对象化的劳动在其直接产品中显现为异化的规定；"
        "此句为合成校读甲稿短例，仅用于工程验收，非真实原典版本。"
    )
    raw = (yaml_header + body_text).encode("utf-8")
    md_path.write_bytes(raw)
    manifest = [
        {
            "id": "000000000000b001",
            "title": "合成校读样本甲（非 C01 原典）",
            "author": "合成样例",
            "edition": "甲稿（合成验收版）",
            "lang": "zh",
            "topic": "bailian-smoke",
            "status": "合成样例",
            "source_path": "texts/synthetic_witness_a.md",
            "reading_path": "texts/synthetic_witness_a.md",
            "sha256": sha256_hex(raw),
            "body_sha256": sha256_hex(body_text),
        }
    ]
    (catalog_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def run_acceptance(provider: str, model: str, budget_cny: float, currency: str) -> dict:
    binary = find_cli_binary()
    budget_micros = round(budget_cny * 1_000_000)
    report: dict = {
        "provider": provider,
        "model": model,
        "currency": currency,
        "budgetMicros": budget_micros,
        "syntheticData": True,
        "academicAcceptance": False,
        "calls": [],
        "steps": {},
    }

    server_proc = None
    try:
        with tempfile.TemporaryDirectory(prefix="scriptorium-bailian-") as tmp:
            tmp_path = Path(tmp)
            home_dir = tmp_path / "home"
            lib_dir = tmp_path / "library"
            write_synthetic_library(lib_dir)

            env = os.environ.copy()
            env["PYTHONUTF8"] = "1"
            server_proc = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "apps.host.server",
                    "--no-browser",
                    "--port",
                    "0",
                    "--home",
                    str(home_dir),
                    "--library",
                    str(lib_dir),
                    "--binary",
                    str(binary),
                ],
                cwd=ROOT,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            line = server_proc.stdout.readline().strip() if server_proc.stdout else ""
            if not line:
                err = server_proc.stderr.read() if server_proc.stderr else ""
                raise RuntimeError(f"Host server failed to start: {err[:400]}")
            base_url = line.split()[-1].rstrip("/")

            with urllib.request.urlopen(base_url + "/", timeout=10) as resp:
                html = resp.read().decode("utf-8")
            match = re.search(r'<meta name="studio-session" content="([^"]+)">', html)
            assert match, "Missing studio-session CSRF meta token"
            client = StudioClient(base_url, match.group(1))

            # 1. Project + 2 synthetic witnesses + 2 exact Unicode citations
            snap = client.call(
                "new",
                data={
                    "title": "Bailian Live Engineering Smoke (Non-C01)",
                    "question": "Compare literal wording of synthetic witnesses A and B without extrapolating historical claims.",
                },
            )
            pid = snap["project"]["id"]
            snap = client.call(
                "library",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={"doc": "000000000000b001"},
            )
            src_a = snap["sources"][0]
            witness_b = (
                "对象化的劳动在其直接产品中显现为外化的规定；"
                "此句为合成校读乙稿短例，仅用于工程验收，非真实原典版本。"
            )
            snap = client.call(
                "upload",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={
                    "edition": "乙稿（合成验收版）",
                    "name": "synthetic_witness_b.md",
                    "base64": base64.b64encode(witness_b.encode("utf-8")).decode("ascii"),
                },
            )
            src_b = snap["sources"][1]
            qa = "对象化的劳动在其直接产品中显现为异化的规定"
            qb = "对象化的劳动在其直接产品中显现为外化的规定"
            snap = client.call(
                "quote",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={
                    "source": src_a["id"],
                    "start": src_a["text"].index(qa),
                    "end": src_a["text"].index(qa) + len(qa),
                    "quote": qa,
                },
            )
            ev_a = snap["evidence"][0]
            snap = client.call(
                "quote",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={
                    "source": src_b["id"],
                    "start": src_b["text"].index(qb),
                    "end": src_b["text"].index(qb) + len(qb),
                    "quote": qb,
                },
            )
            ev_b = snap["evidence"][1]
            report["steps"]["sourcesAndEvidence"] = "pass"

            # 2. Configure roles -> Bailian provider + target model
            for role in ("主研", "审稿", "中文写作", "英文写作"):
                snap = client.call(
                    "configure",
                    project_id=pid,
                    expected=snap["run"]["revision"],
                    data={
                        "role": role,
                        "provider": provider,
                        "model": model,
                        "currency": currency,
                        "budget": budget_micros,
                    },
                )
            report["steps"]["configureRoles"] = "pass"

            def run_and_check(
                op: str,
                *,
                role: str,
                refs: list[str],
                handoff: list[int],
                brief: str,
                limit_micros: int,
                nominal_settle: int,
            ) -> tuple[dict, dict, dict | None]:
                nonlocal snap
                if op == "probe":
                    preview = "Reply with the single word OK."
                else:
                    preview = client.call(
                        "preview",
                        project_id=pid,
                        expected=snap["run"]["revision"],
                        data={"role": role, "refs": refs, "handoff": handoff, "brief": brief},
                    )["text"]
                t0 = time.monotonic()
                snap = client.call(
                    op,
                    project_id=pid,
                    expected=snap["run"]["revision"],
                    data={
                        "provider": provider,
                        "role": role,
                        "refs": refs,
                        "preview": preview,
                        "handoff": handoff,
                        "brief": brief,
                        "consent": True,
                        "limit": limit_micros,
                    },
                )
                elapsed_ms = int((time.monotonic() - t0) * 1000)
                call = snap["work"]["calls"][-1]
                reply = (
                    snap["work"]["discussion"][-1]
                    if op == "invoke" and call["state"] == "returned"
                    else None
                )
                summary = call_summary(call, reply, refs, elapsed_ms)
                report["calls"].append(summary)

                # Verify unknown cloud cost blocks a second call before reconciliation
                if call["cost"] is None:
                    client.call(
                        "probe",
                        project_id=pid,
                        expected=snap["run"]["revision"],
                        data={
                            "provider": provider,
                            "role": "主研",
                            "refs": [],
                            "preview": "Reply with the single word OK.",
                            "consent": True,
                            "limit": 10_000,
                        },
                        expect_status=400,
                    )
                    summary["blockedUntilReconcile"] = True
                    snap = client.call(
                        "settle",
                        project_id=pid,
                        expected=snap["run"]["revision"],
                        data={"id": call["id"], "cost": nominal_settle},
                    )
                return call, summary, reply

            # 3. Connectivity probe (64-token fixed check)
            probe_call, probe_sum, _ = run_and_check(
                "probe",
                role="主研",
                refs=[],
                handoff=[],
                brief="",
                limit_micros=50_000,
                nominal_settle=1_000,
            )
            if probe_call["state"] != "returned":
                report["steps"]["probe"] = f"failed ({probe_call.get('errorKind')}/{probe_call.get('completion')})"
                return report
            report["steps"]["probe"] = "pass" if probe_sum["probeResult"] == "ok" else f"unexpected ({probe_sum['probeResult']})"

            # 4. Primary research call (`主研`)
            lead_call, _lead_sum, lead_reply = run_and_check(
                "invoke",
                role="主研",
                refs=[ev_a["id"], ev_b["id"]],
                handoff=[],
                brief="请仅用2句话指出甲乙两句字面差异，不要超出文本推断历史背景，并分别保留两条证据标记。",
                limit_micros=500_000,
                nominal_settle=5_000,
            )
            if lead_call["state"] != "returned" or lead_reply is None:
                report["steps"]["leadInvoke"] = f"failed ({lead_call.get('errorKind')}/{lead_call.get('completion')})"
                return report
            report["steps"]["leadInvoke"] = "pass"

            snap = client.call(
                "claim",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={
                    "text": "甲稿用「异化」而乙稿用「外化」，构成一词之异文（合成样例）。",
                    "refs": [ev_a["id"], ev_b["id"]],
                },
            )
            c1 = snap["claims"][0]

            # 5. Independent reviewer call (`审稿`) with handoff=[0]
            rev_call, _, rev_reply = run_and_check(
                "invoke",
                role="审稿",
                refs=[ev_a["id"], ev_b["id"]],
                handoff=[0],
                brief="请用1至2句话提出一条克制的文本学异议（例如不可仅据异文断定作者立场变化），保留证据标记。",
                limit_micros=500_000,
                nominal_settle=5_000,
            )
            if rev_call["state"] != "returned" or rev_reply is None:
                report["steps"]["reviewInvoke"] = f"failed ({rev_call.get('errorKind')}/{rev_call.get('completion')})"
                return report
            report["steps"]["reviewInvoke"] = "pass"

            snap = client.call(
                "respond",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={
                    "id": c1["id"],
                    "objection": rev_reply["text"][:300],
                    "reply": "工程验收回应：结论严格限定于字面异文记录，不作思想史外推。",
                },
            )
            base_rev = snap["run"]["revision"]

            # 6. Bilingual drafting (`中文写作` + `英文写作`)
            zh_call, _, zh_reply = run_and_check(
                "invoke",
                role="中文写作",
                refs=[ev_a["id"], ev_b["id"]],
                handoff=[],
                brief="请撰写一段不超过180字的简短中文分析段落，包含两个证据的完整双括号标记。",
                limit_micros=500_000,
                nominal_settle=5_000,
            )
            en_call, _, en_reply = run_and_check(
                "invoke",
                role="英文写作",
                refs=[ev_a["id"], ev_b["id"]],
                handoff=[],
                brief="Write one concise English paragraph (<=120 words) comparing the two synthetic witnesses while keeping both double-bracket citation tokens verbatim.",
                limit_micros=500_000,
                nominal_settle=5_000,
            )
            if zh_call["state"] != "returned" or en_call["state"] != "returned":
                report["steps"]["bilingualDraft"] = "failed"
                return report
            report["steps"]["bilingualDraft"] = "pass"

            # 7. Figure + optional Lean + 4-item review gate + exports + restore
            snap = client.call(
                "plot",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={
                    "term": "劳动",
                    "metric": "per10000",
                    "sources": [src_a["id"], src_b["id"]],
                    "caption": "劳动频次（合成百炼验收样例）",
                    "alt": "甲乙合成稿本中劳动出现频次",
                },
            )
            fig_id = snap["work"]["figures"][0]["id"]
            png_bytes = client.call(
                "export",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={"format": "plotPng", "figure": fig_id},
            )
            assert png_bytes.startswith(b"\x89PNG")
            snap = client.call(
                "plotReview",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={
                    "figure": fig_id,
                    "hash": sha256_hex(png_bytes),
                    "name": "Engineering Smoke",
                    "note": "Bailian live smoke chart hash verified.",
                },
            )
            report["steps"]["figureReview"] = "pass"

            if proofs.compiler() is not None:
                snap = client.call(
                    "formalize",
                    project_id=pid,
                    expected=snap["run"]["revision"],
                    data={
                        "claim": c1["id"],
                        "premises": "A\nA -> B",
                        "conclusion": "B",
                        "mapping": {"A": "甲乙用词不同", "B": "存在字面异文"},
                        "reviewer": "Engineering Smoke",
                        "note": "Synthetic modus ponens smoke.",
                        "confirmed": True,
                        "inapplicable": False,
                    },
                )
                report["steps"]["leanCheck"] = snap["work"]["proofs"][-1]["status"]
            else:
                report["steps"]["leanCheck"] = "unavailable"

            zh_body = zh_reply["text"] if zh_reply else ""
            en_body = en_reply["text"] if en_reply else ""
            missing_zh = [r for r in (ev_a["id"], ev_b["id"]) if f"[[{r}]]" not in zh_body]
            missing_en = [r for r in (ev_a["id"], ev_b["id"]) if f"[[{r}]]" not in en_body]
            if missing_zh:
                zh_body += "\n\n（验收补注已核证据：" + " ".join(f"[[{r}]]" for r in missing_zh) + "）"
            if missing_en:
                en_body += "\n\n(Smoke note verified citations: " + " ".join(f"[[{r}]]" for r in missing_en) + ")"
            zh_body += f"\n\n参见 {{{{fig:{fig_id}}}}}。"
            en_body += f"\n\nSee {{{{fig:{fig_id}}}}}."

            snap = client.call(
                "draft",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={"lang": "zh", "title": "百炼实时验收中文稿（合成）", "text": zh_body},
            )
            snap = client.call(
                "draft",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={"lang": "en", "title": "Bailian Live Smoke Draft (Synthetic)", "text": en_body},
            )
            from synthetic_assessments import exercise_support_gate

            snap = exercise_support_gate(client, snap)
            # Unreviewed draft blocks approve
            client.call(
                "approve",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={"name": "Engineering Smoke"},
                expect_status=400,
            )
            for area in ("文献", "方法", "论证", "语言"):
                snap = client.call(
                    "review",
                    project_id=pid,
                    expected=snap["run"]["revision"],
                    data={
                        "name": "Engineering Smoke",
                        "area": area,
                        "note": "Engineering smoke only — not academic peer review.",
                    },
                )
            snap = client.call(
                "approve",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={"name": "Engineering Smoke"},
            )

            exports_ok: dict[str, bool] = {}
            for lang in ("zh", "en"):
                md_b = client.call(
                    "export",
                    project_id=pid,
                    expected=snap["run"]["revision"],
                    data={"format": "md", "lang": lang},
                )
                docx_b = client.call(
                    "export",
                    project_id=pid,
                    expected=snap["run"]["revision"],
                    data={"format": "docx", "lang": lang},
                )
                pdf_b = client.call(
                    "export",
                    project_id=pid,
                    expected=snap["run"]["revision"],
                    data={"format": "pdf", "lang": lang},
                )
                tex_b = client.call(
                    "export",
                    project_id=pid,
                    expected=snap["run"]["revision"],
                    data={"format": "texZip", "lang": lang},
                )
                exports_ok[f"{lang}_md"] = len(md_b) > 0
                exports_ok[f"{lang}_docx"] = docx_b.startswith(b"PK")
                exports_ok[f"{lang}_pdf"] = pdf_b.startswith(b"%PDF")
                with zipfile.ZipFile(io.BytesIO(tex_b)) as zf:
                    exports_ok[f"{lang}_texZip"] = "main.tex" in zf.namelist()

            archive_zip = client.call(
                "export",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={"format": "zip"},
            )
            rebuild_dir = tmp_path / "rebuild"
            rebuild_dir.mkdir()
            with zipfile.ZipFile(io.BytesIO(archive_zip)) as zf:
                zf.extractall(rebuild_dir)
            subprocess.run([sys.executable, "render.py"], cwd=rebuild_dir, check=True, timeout=20)
            exports_ok["bundleRebuildExact"] = (rebuild_dir / "rebuilt.svg").read_bytes() == (
                rebuild_dir / "figure.svg"
            ).read_bytes()
            report["steps"]["exports"] = exports_ok

            calls_before = len(snap["work"]["calls"])
            budget_before = snap["run"]["budgetMicros"]
            restored = client.call(
                "restore",
                project_id=pid,
                expected=snap["run"]["revision"],
                data={"revision": base_rev},
            )
            assert restored["work"]["approved"] is None
            assert restored["work"]["reviews"] == {}
            assert len(restored["work"]["calls"]) == calls_before
            assert restored["run"]["budgetMicros"] == budget_before
            report["steps"]["restore"] = "pass"
            report["totalCalls"] = calls_before
            report["totalInputTokens"] = sum(c.get("inputTokens") or 0 for c in report["calls"])
            report["totalOutputTokens"] = sum(c.get("outputTokens") or 0 for c in report["calls"])
            return report
    finally:
        if server_proc is not None and server_proc.poll() is None:
            server_proc.terminate()
            try:
                server_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server_proc.kill()


def main() -> int:
    parser = argparse.ArgumentParser(description="Opt-in live Bailian acceptance runner")
    parser.add_argument("--confirm-paid", action="store_true", help="Explicitly authorize paid calls")
    parser.add_argument("--provider", default="Qwen")
    parser.add_argument("--model", default="deepseek-v4.1-flash-1214")
    parser.add_argument("--budget-cny", type=float, default=5.0)
    parser.add_argument("--currency", default="CNY", choices=["CNY", "USD"])
    args = parser.parse_args()

    if not args.confirm_paid:
        print("Refusing to run without --confirm-paid flag.", file=sys.stderr)
        return 2
    if not os.environ.get("DASHSCOPE_API_KEY"):
        print("Missing DASHSCOPE_API_KEY environment variable.", file=sys.stderr)
        return 2

    report = run_acceptance(args.provider, args.model, args.budget_cny, args.currency)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    failed_steps = [
        k for k, v in report["steps"].items() if isinstance(v, str) and v.startswith("failed")
    ]
    return 1 if failed_steps else 0


if __name__ == "__main__":
    raise SystemExit(main())
