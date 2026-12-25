"""Repeatable local engineering gate verification for Scriptorium 4.0 Studio.

Uses ONLY isolated temporary directories, clearly-labeled synthetic / public-domain
short texts, and an ephemeral loopback mock LLM server (127.0.0.1).
Does NOT read private user libraries, incur paid API calls, or substitute for
C01 formal scholarly peer review.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from apps.host import proofs


def sha256_hex(raw: bytes | str) -> str:
    data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


class MockLLMHandler(BaseHTTPRequestHandler):
    """Minimal loopback OpenAI-compatible mock server (SSE + JSON, zero external network)."""

    request_counter = 0

    def log_message(self, *args):
        pass

    def do_POST(self):
        MockLLMHandler.request_counter += 1
        req_id = f"gate-mock-{MockLLMHandler.request_counter}"
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length))
        content = payload["messages"][0]["content"]
        if "PLAN_TEST" in content:
            answer = json.dumps({
                "summary": "Compare editions",
                "queries": ["witness"],
                "experts": [{"role": "主研", "name": "文本史", "brief": "Check dating"}],
            }, ensure_ascii=False)
            finish = "stop"
        elif content == "Reply with the single word OK.":
            answer = "OK"
            finish = "stop"
        else:
            tokens = re.findall(r"\[\[[a-f0-9]{16}\]\]", content)
            cite = tokens[0] if tokens else ""
            answer = f"[SYNTHETIC MOCK] Literal witness excerpt cited {cite}."
            finish = "stop"

        if payload.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("X-Request-Id", req_id)
            self.end_headers()
            if "TRUNCATE_TEST" in content:
                raw = (
                    b'data: {"choices":[{"delta":{"content":"[SYNTHETIC PARTIAL]"}}]}\n\n'
                )
                self.wfile.write(raw)
                self.wfile.flush()
                return
            mid = len(answer) // 2
            chunks = (
                f'data: {{"choices":[{{"delta":{{"content":{json.dumps(answer[:mid], ensure_ascii=False)}}}}}]}}\n\n'
                f'data: {{"choices":[{{"delta":{{"content":{json.dumps(answer[mid:], ensure_ascii=False)}}}}}]}}\n\n'
                f'data: {{"choices":[{{"delta":{{}},"finish_reason":"{finish}"}}]}}\n\n'
                'data: {"choices":[],"usage":{"prompt_tokens":12,"completion_tokens":8}}\n\n'
                "data: [DONE]\n\n"
            ).encode()
            for i in range(0, len(chunks), 7):
                self.wfile.write(chunks[i : i + 7])
                self.wfile.flush()
            return

        body = json.dumps(
            {
                "id": req_id,
                "choices": [{"message": {"content": answer}, "finish_reason": finish}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 8},
            }
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-Request-Id", req_id)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def raw_post(
    url: str,
    body: dict,
    *,
    token: str,
    origin: str | None = None,
    host: str | None = None,
) -> tuple[int, bytes, dict]:
    parsed = urllib.request.urlparse(url)
    origin_value = origin if origin is not None else f"{parsed.scheme}://{parsed.netloc}"
    headers = {
        "Content-Type": "application/json",
        "X-Studio": token,
    }
    if origin_value:
        headers["Origin"] = origin_value
    if host:
        headers["Host"] = host
    req = urllib.request.Request(
        f"{url.rstrip('/')}/api",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as err:
        return err.code, err.read(), dict(err.headers)


class GateClient:
    def __init__(self, url: str, token: str):
        self.url = url
        self.token = token
        self.counter = 0

    def next_cmd(self, prefix: str = "gate") -> str:
        self.counter += 1
        return f"{prefix}-{self.counter}"

    def call(
        self,
        op: str,
        *,
        project_id: str | None = None,
        expected: int | None = None,
        command: str | None = None,
        data: dict | None = None,
        expect_status: int = 200,
    ):
        payload: dict = {"op": op}
        if project_id is not None:
            payload["id"] = project_id
        if expected is not None:
            payload["expected"] = expected
        if command is not None:
            payload["command"] = command
        elif project_id is not None and op not in (
            "load",
            "preview",
            "export",
            "stepPreview",
            "topology",
        ):
            payload["command"] = self.next_cmd(op)
        if data is not None:
            payload["data"] = data
        status, raw, headers = raw_post(self.url, payload, token=self.token)
        assert status == expect_status, (
            f"op={op} expected HTTP {expect_status}, got {status}: "
            f"{raw.decode('utf-8', 'replace')[:400]}"
        )
        if "octet-stream" in headers.get("Content-Type", ""):
            return raw
        return json.loads(raw.decode("utf-8"))


def write_synthetic_library(lib_dir: Path) -> tuple[Path, bytes, str]:
    catalog_dir = lib_dir / "00 文献总目录"
    source_dir = lib_dir / "texts"
    catalog_dir.mkdir(parents=True, exist_ok=True)
    source_dir.mkdir(parents=True, exist_ok=True)

    md_path = source_dir / "synthetic_witness_a.md"
    yaml_header = "---\ntitle: YAML_HEADER_ONLY_DO_NOT_CITE\nauthor: Synthetic Fixture\n---\n"
    body_text = "🌿 桥下石壁见有三道刻痕。\n同日所记仅据目验，未加拓印。"
    raw_bytes = (yaml_header + body_text).encode("utf-8")
    md_path.write_bytes(raw_bytes)

    manifest = [
        {
            "id": "000000000000a001",
            "title": "合成校读样本甲（非真实文献）",
            "author": "合成样例",
            "edition": "甲稿（合成测试版）",
            "lang": "zh",
            "topic": "gate-test",
            "status": "合成样例",
            "source_path": "texts/synthetic_witness_a.md",
            "reading_path": "texts/synthetic_witness_a.md",
            "sha256": sha256_hex(raw_bytes),
            "body_sha256": sha256_hex(body_text),
        }
    ]
    (catalog_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return md_path, raw_bytes, body_text


def find_cli_binary() -> Path:
    exe = "scriptorium-cli.exe" if os.name == "nt" else "scriptorium-cli"
    path = ROOT / "target" / "debug" / exe
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing {path}. Build first with: cargo build --locked -p scriptorium-cli"
        )
    return path


def run_gate() -> dict:
    binary = find_cli_binary()
    mock_server = ThreadingHTTPServer(("127.0.0.1", 0), MockLLMHandler)
    mock_port = mock_server.server_port
    mock_thread = threading.Thread(target=mock_server.serve_forever, daemon=True)
    mock_thread.start()

    server_proc = None
    checks: dict[str, str] = {}

    try:
        with tempfile.TemporaryDirectory(prefix="scriptorium-gate-") as tmp:
            tmp_path = Path(tmp)
            home_dir = tmp_path / "home"
            lib_dir = tmp_path / "library"
            md_path, original_raw, _body_text = write_synthetic_library(lib_dir)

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
                stderr = server_proc.stderr.read() if server_proc.stderr else ""
                raise RuntimeError(f"Host server failed to start: {stderr}")
            base_url = line.split()[-1].rstrip("/")

            with urllib.request.urlopen(base_url + "/", timeout=10) as resp:
                html = resp.read().decode("utf-8")
            match = re.search(r'<meta name="studio-session" content="([^"]+)">', html)
            assert match, "Missing studio-session CSRF meta token"
            client = GateClient(base_url, match.group(1))

            # G07 (auth guards checked early)
            st_tok, _, _ = raw_post(base_url, {"op": "bootstrap"}, token="wrong-token")
            assert st_tok == 403, f"expected 403 for bad token, got {st_tok}"
            st_org, _, _ = raw_post(
                base_url, {"op": "bootstrap"}, token=client.token, origin="https://evil.example"
            )
            assert st_org == 403, f"expected 403 for foreign origin, got {st_org}"
            st_host, _, _ = raw_post(
                base_url, {"op": "bootstrap"}, token=client.token, host="evil.example:80"
            )
            assert st_host == 403, f"expected 403 for wrong host, got {st_host}"

            # Create Project A (main end-to-end gate)
            snap_a = client.call(
                "new",
                data={
                    "title": "Synthetic Gate Study (Non-C01)",
                    "question": "How do synthetic witnesses A and B diverge on mark count?",
                },
            )
            pid_a = snap_a["project"]["id"]

            # G01: Source identity, YAML header exclusion, tamper detection & wrong-edition block
            snap_a = client.call(
                "library",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"doc": "000000000000a001"},
            )
            src_a = snap_a["sources"][0]
            assert "YAML_HEADER_ONLY_DO_NOT_CITE" not in src_a["text"]
            assert src_a["text"].startswith("🌿 桥下石壁见有三道刻痕。")

            witness_b = "🌿 桥下石壁见有两道刻痕。\n后人抄录时，或遗最下之痕。"
            snap_a = client.call(
                "upload",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "edition": "乙稿（合成测试版）",
                    "name": "synthetic_witness_b.md",
                    "base64": base64.b64encode(witness_b.encode("utf-8")).decode("ascii"),
                },
            )
            src_b = snap_a["sources"][1]

            # G02: Exact Unicode code-point anchors (non-BMP emoji + CJK) & fabricated citations
            idx_a = src_a["text"].index("三道刻痕")
            idx_b = src_b["text"].index("两道刻痕")
            assert idx_a == 8, f"Expected code-point offset 8 with leading emoji, got {idx_a}"
            snap_a = client.call(
                "quote",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"source": src_a["id"], "start": idx_a, "end": idx_a + 4, "quote": "三道刻痕"},
            )
            ev_a = snap_a["evidence"][0]
            snap_a = client.call(
                "quote",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"source": src_b["id"], "start": idx_b, "end": idx_b + 4, "quote": "两道刻痕"},
            )
            ev_b = snap_a["evidence"][1]

            # Reject fabricated quote & wrong span
            client.call(
                "quote",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"source": src_a["id"], "start": idx_a, "end": idx_a + 4, "quote": "四道刻痕"},
                expect_status=400,
            )
            client.call(
                "claim",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"text": "Fake evidence claim", "refs": ["deadbeefdeadbeef"]},
                expect_status=400,
            )
            checks["G02_unicode_and_fake_citation_block"] = "pass"

            # G03: Competing claims, objection/disputed gate, resolution, and graph topology
            snap_a = client.call(
                "claim",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"text": "甲稿字面载有三道刻痕（合成样例）。", "refs": [ev_a["id"]]},
            )
            c1 = snap_a["claims"][0]
            snap_a = client.call(
                "claim",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"text": "乙稿字面载有两道刻痕，与甲稿差一字。", "refs": [ev_a["id"], ev_b["id"]]},
            )
            c2 = snap_a["claims"][1]
            snap_a = client.call(
                "respond",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"id": c1["id"], "objection": "未附实物拓片。", "reply": "仅限定为字面记录。"},
            )
            snap_a = client.call(
                "respond",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"id": c2["id"], "objection": "可能源于抄录脱漏。", "reply": ""},
            )
            assert snap_a["claims"][1]["state"] == "disputed"
            # Disputed claim blocks approval
            client.call(
                "approve",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"name": "Gate Reviewer"},
                expect_status=400,
            )
            snap_a = client.call(
                "respond",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "id": c2["id"],
                    "objection": "可能源于抄录脱漏。",
                    "reply": "保留脱漏与复勘两种解释。",
                },
            )
            base_rev_for_diff = snap_a["run"]["revision"]
            snap_a = client.call(
                "link",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "source": c1["id"],
                    "target": c2["id"],
                    "kind": "supports",
                    "author": "Gate Check",
                    "note": "Witness A grounds comparison with Witness B.",
                },
            )
            topo = client.call(
                "topology",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "baseline": base_rev_for_diff,
                    "kinds": ["cites", "supports"],
                    "path": ["C" + c1["id"], "C" + c2["id"]],
                },
            )
            assert topo["analysis"]["path"] == ["C" + c1["id"], "C" + c2["id"]]
            assert topo["diff"]["edges"]["added"]
            checks["G03_claims_objections_and_graph"] = "pass"

            # G04: Traceable Matplotlib figure, SHA-256 review gate & unreviewed block
            snap_a = client.call(
                "plot",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "term": "刻痕",
                    "metric": "per10000",
                    "sources": [src_a["id"], src_b["id"]],
                    "caption": "刻痕频次（合成样例）",
                    "alt": "甲乙两合成稿本每万字符出现刻痕频次",
                },
            )
            fig_id = snap_a["work"]["figures"][0]["id"]
            png_bytes = client.call(
                "export",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"format": "plotPng", "figure": fig_id},
            )
            assert png_bytes.startswith(b"\x89PNG")
            fig_sha = sha256_hex(png_bytes)
            client.call(
                "plotReview",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"figure": fig_id, "hash": "0" * 64, "name": "Gate", "note": "Wrong hash"},
                expect_status=400,
            )
            snap_a = client.call(
                "plotReview",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "figure": fig_id,
                    "hash": fig_sha,
                    "name": "Gate Reviewer",
                    "note": "Synthetic chart hash verified.",
                },
            )
            assert snap_a["work"]["figures"][0]["status"] == "reviewed"
            checks["G04_figure_review_gate"] = "pass"

            # G05: Mock loopback LLM desk, over-budget, consent, preview tamper & queue
            snap_a = client.call(
                "configure",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "role": "主研",
                    "provider": "Ollama",
                    "model": "mock-model",
                    "port": str(mock_port),
                    "currency": "CNY",
                    "budget": 1_000_000,
                },
            )
            preview = client.call(
                "preview",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"role": "主研", "refs": [ev_a["id"]], "handoff": [], "brief": "Check A"},
            )["text"]
            # Over-budget rejected
            client.call(
                "invoke",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "provider": "Ollama",
                    "role": "主研",
                    "refs": [ev_a["id"]],
                    "preview": preview,
                    "handoff": [],
                    "brief": "Check A",
                    "consent": True,
                    "limit": 2_000_000,
                },
                expect_status=400,
            )
            # Missing consent rejected
            client.call(
                "invoke",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "provider": "Ollama",
                    "role": "主研",
                    "refs": [ev_a["id"]],
                    "preview": preview,
                    "handoff": [],
                    "brief": "Check A",
                    "consent": False,
                    "limit": 0,
                },
                expect_status=400,
            )
            # Tampered preview rejected
            client.call(
                "invoke",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "provider": "Ollama",
                    "role": "主研",
                    "refs": [ev_a["id"]],
                    "preview": preview + " TAMPERED",
                    "handoff": [],
                    "brief": "Check A",
                    "consent": True,
                    "limit": 0,
                },
                expect_status=400,
            )
            # Probe & invoke via local loopback mock server
            snap_a = client.call(
                "probe",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "provider": "Ollama",
                    "role": "主研",
                    "refs": [],
                    "preview": "Reply with the single word OK.",
                    "consent": True,
                    "limit": 0,
                },
            )
            assert snap_a["work"]["calls"][-1]["probeResult"] == "ok"
            snap_a = client.call(
                "invoke",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "provider": "Ollama",
                    "role": "主研",
                    "refs": [ev_a["id"]],
                    "preview": preview,
                    "handoff": [],
                    "brief": "Check A",
                    "consent": True,
                    "limit": 0,
                },
            )
            assert snap_a["work"]["calls"][-1]["cost"] == 0
            assert snap_a["work"]["calls"][-1]["streamed"] is True
            assert snap_a["work"]["calls"][-1]["usageKnown"] is True
            assert snap_a["work"]["calls"][-1]["requestId"].startswith("gate-mock-")
            assert "SYNTHETIC MOCK" in snap_a["work"]["discussion"][-1]["text"]

            # 1-step queue against local loopback mock
            snap_a = client.call(
                "plan",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "refs": [ev_a["id"]],
                    "steps": [{"role": "主研", "brief": "Queue check", "passPrevious": False}],
                },
            )
            step_preview = client.call(
                "stepPreview", project_id=pid_a, expected=snap_a["run"]["revision"]
            )["preview"]
            snap_a = client.call(
                "step",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"preview": step_preview, "consent": True, "limit": 0},
            )
            assert snap_a["work"]["queue"]["steps"][0]["status"] == "review"
            snap_a = client.call(
                "decide",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"decision": "accept"},
            )
            assert snap_a["work"]["queue"] is None
            assert snap_a["work"]["completedQueues"][-1]["status"] == "completed"

            # A structured planning reply cannot start a new request by itself.
            snap_a = client.call(
                "plan", project_id=pid_a, expected=snap_a["run"]["revision"],
                data={"refs": [ev_a["id"]], "steps": [
                    {"role": "主研", "brief": "PLAN_TEST", "planning": True},
                    {"role": "主研", "brief": "obsolete"},
                ]},
            )
            preview = client.call(
                "stepPreview", project_id=pid_a, expected=snap_a["run"]["revision"]
            )["preview"]
            assert "experts" in preview
            snap_a = client.call(
                "step", project_id=pid_a, expected=snap_a["run"]["revision"],
                data={"preview": preview, "consent": True, "limit": 0},
            )
            plan = snap_a["work"]["queue"]["steps"][0]["suggestion"]
            assert plan["queries"] == ["witness"]
            assert plan["experts"][0]["brief"] == "【文本史】Check dating"
            count = len(snap_a["work"]["calls"])
            snap_a = client.call(
                "decide", project_id=pid_a, expected=snap_a["run"]["revision"],
                data={"decision": "replan"},
            )
            previous = snap_a["work"]["completedQueues"][-1]
            assert previous["status"] == "replanned" and previous["steps"][1]["status"] == "stopped"
            snap_a = client.call(
                "plan", project_id=pid_a, expected=snap_a["run"]["revision"],
                data={"refs": previous["refs"], "parent": previous["id"], "steps": plan["experts"]},
            )
            assert snap_a["work"]["queue"]["parent"] == previous["id"]
            assert len(snap_a["work"]["calls"]) == count
            snap_a = client.call("stop", project_id=pid_a, expected=snap_a["run"]["revision"])

            # Truncated SSE stream -> partial/unknown cost, blocks next invoke until settled
            trunc_preview = client.call(
                "preview",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "role": "主研",
                    "refs": [ev_a["id"]],
                    "handoff": [],
                    "brief": "TRUNCATE_TEST",
                },
            )["text"]
            snap_a = client.call(
                "invoke",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "provider": "Ollama",
                    "role": "主研",
                    "refs": [ev_a["id"]],
                    "preview": trunc_preview,
                    "handoff": [],
                    "brief": "TRUNCATE_TEST",
                    "consent": True,
                    "limit": 0,
                },
            )
            trunc_call = snap_a["work"]["calls"][-1]
            assert trunc_call["state"] == "failed"
            assert trunc_call["cost"] is None
            assert trunc_call["completion"] == "partial"
            assert trunc_call["usageKnown"] is False
            client.call(
                "invoke",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "provider": "Ollama",
                    "role": "主研",
                    "refs": [ev_a["id"]],
                    "preview": trunc_preview,
                    "handoff": [],
                    "brief": "TRUNCATE_TEST",
                    "consent": True,
                    "limit": 0,
                },
                expect_status=400,
            )
            snap_a = client.call(
                "settle",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"id": trunc_call["id"], "cost": 0},
            )
            assert snap_a["work"]["calls"][-1]["state"] == "reconciled"
            checks["G05_mock_model_budget_consent_queue"] = "pass"

            # G06: Pause / Resume idempotency & HTTP 409 conflict
            rev_before_pause = snap_a["run"]["revision"]
            pause_cmd = "gate-pause-idempotent-1"
            snap_a = client.call(
                "pause",
                project_id=pid_a,
                expected=rev_before_pause,
                command=pause_cmd,
            )
            assert snap_a["run"]["phase"] == "Paused"
            rev_paused = snap_a["run"]["revision"]
            assert rev_paused == rev_before_pause + 1
            # Paused blocks round
            client.call(
                "round",
                project_id=pid_a,
                expected=rev_paused,
                expect_status=400,
            )
            # Replay exact pause -> duplicate=true, same rev
            dup = client.call(
                "pause",
                project_id=pid_a,
                expected=rev_before_pause,
                command=pause_cmd,
            )
            assert dup.get("duplicate") is True and dup["run"]["revision"] == rev_paused
            # Stale expected revision with different command -> HTTP 409 Conflict
            client.call(
                "comment",
                project_id=pid_a,
                expected=rev_before_pause,
                command="different-stale-cmd",
                data={"text": "Should conflict"},
                expect_status=409,
            )
            rev_before_resume = snap_a["run"]["revision"]
            resume_cmd = "gate-resume-idempotent-1"
            snap_a = client.call(
                "resume",
                project_id=pid_a,
                expected=rev_before_resume,
                command=resume_cmd,
            )
            assert snap_a["run"]["phase"] == "Running"
            dup_r = client.call(
                "resume",
                project_id=pid_a,
                expected=rev_before_resume,
                command=resume_cmd,
            )
            assert dup_r.get("duplicate") is True
            checks["G06_pause_resume_idempotency_409"] = "pass"

            # G08: Bibliography conflict gate & Obsidian 3-way conflict gate
            csl_v1 = json.dumps(
                [
                    {
                        "id": "syn-1",
                        "type": "book",
                        "title": "Synthetic Book v1",
                        "DOI": "10.0000/syn.1",
                    }
                ]
            )
            csl_v2 = json.dumps(
                [
                    {
                        "id": "syn-1",
                        "type": "book",
                        "title": "Synthetic Book v2 Conflict",
                        "DOI": "10.0000/syn.1",
                    }
                ]
            )
            snap_a = client.call(
                "bibImport",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"library": "SyntheticBib", "text": csl_v1},
            )
            bib_id = snap_a["work"]["bibliography"][0]["id"]
            snap_a = client.call(
                "bibBind",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"source": src_a["id"], "id": bib_id},
            )
            snap_a = client.call(
                "bibImport",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"library": "SyntheticBib", "text": csl_v2},
            )
            assert bib_id in snap_a["work"]["bibConflicts"]
            client.call(
                "approve",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"name": "Gate Reviewer"},
                expect_status=400,
            )
            snap_a = client.call(
                "bibResolve",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"id": bib_id, "decision": "keep"},
            )
            assert not snap_a["work"]["bibConflicts"]

            # Obsidian vault export & annotation import + true 3-way conflict gate
            vault_zip = client.call(
                "export",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"format": "vault"},
            )
            with zipfile.ZipFile(io.BytesIO(vault_zip)) as zf:
                assert "Research.canvas" in zf.namelist()
                assert "Research.graph.json" in zf.namelist()
                note_md = zf.read(f"E{ev_a['id']}.md").decode("utf-8")
                note_ev_b = zf.read(f"E{ev_b['id']}.md").decode("utf-8")
            edited_note = re.sub(
                r"<!-- scriptorium:edit -->.*?<!-- /scriptorium:edit -->",
                "<!-- scriptorium:edit -->\n    External synthetic note.\n<!-- /scriptorium:edit -->",
                note_md,
                flags=re.DOTALL,
            )
            assert edited_note != note_md, "Failed to edit Obsidian marker block"
            snap_a = client.call(
                "noteImport",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"notes": [edited_note]},
            )
            prop_id = snap_a["work"]["noteProposals"][-1]["id"]
            snap_a = client.call(
                "noteDecision",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"id": prop_id, "decision": "accept"},
            )
            assert snap_a["work"]["annotations"]["E" + ev_a["id"]] == "External synthetic note."

            # Create a real 3-way conflict on ev_b annotation (base="", current="Local edit", incoming="External conflict")
            vault_zip_2 = client.call(
                "export",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"format": "vault"},
            )
            with zipfile.ZipFile(io.BytesIO(vault_zip_2)) as zf:
                note_ev_b_v2 = zf.read(f"E{ev_b['id']}.md").decode("utf-8")
            local_ev_b = re.sub(
                r"<!-- scriptorium:edit -->.*?<!-- /scriptorium:edit -->",
                "<!-- scriptorium:edit -->\n    Local Studio note.\n<!-- /scriptorium:edit -->",
                note_ev_b_v2,
                flags=re.DOTALL,
            )
            snap_a = client.call(
                "noteImport",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"notes": [local_ev_b]},
            )
            snap_a = client.call(
                "noteDecision",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"id": snap_a["work"]["noteProposals"][-1]["id"], "decision": "accept"},
            )
            conflict_ev_b = re.sub(
                r"<!-- scriptorium:edit -->.*?<!-- /scriptorium:edit -->",
                "<!-- scriptorium:edit -->\n    Conflicting external note.\n<!-- /scriptorium:edit -->",
                note_ev_b,
                flags=re.DOTALL,
            )
            snap_a = client.call(
                "noteImport",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"notes": [conflict_ev_b]},
            )
            conflict_prop = snap_a["work"]["noteProposals"][-1]
            assert conflict_prop["conflict"] is True
            # Accepting conflict without explicit confirmConflict=True must be blocked (400)
            client.call(
                "noteDecision",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"id": conflict_prop["id"], "decision": "accept", "confirmConflict": False},
                expect_status=400,
            )
            snap_a = client.call(
                "noteDecision",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"id": conflict_prop["id"], "decision": "reject"},
            )
            assert snap_a["work"]["annotations"]["E" + ev_b["id"]] == "Local Studio note."
            checks["G08_bibliography_and_obsidian_bridge"] = "pass"

            # G09: Formal Arguments (propositional logic + optional Lean 4.19.0)
            has_lean = proofs.compiler() is not None
            snap_a = client.call(
                "formalize",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "claim": c1["id"],
                    "premises": "A\nA -> B",
                    "conclusion": "B",
                    "mapping": {"A": "甲稿载三道刻痕", "B": "可作字面记载主张"},
                    "reviewer": "Gate Reviewer",
                    "note": "Synthetic modus ponens check.",
                    "confirmed": True,
                    "inapplicable": False,
                },
            )
            expected_valid = "verified" if has_lean else "unavailable"
            assert snap_a["work"]["proofs"][-1]["status"] == expected_valid
            valid_proof_id = snap_a["work"]["proofs"][-1]["id"]
            snap_a = client.call(
                "formalize",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "claim": c2["id"],
                    "premises": "A | B",
                    "conclusion": "A & B",
                    "mapping": {"A": "脱漏", "B": "复勘"},
                    "reviewer": "Gate Reviewer",
                    "note": "Synthetic counterexample.",
                    "confirmed": True,
                    "inapplicable": False,
                },
            )
            assert snap_a["work"]["proofs"][-1]["status"] == "counterexample"
            snap_a = client.call(
                "formalize",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "claim": c1["id"],
                    "premises": "A\n!A",
                    "conclusion": "B",
                    "mapping": {"A": "冲突命题", "B": "任意命题"},
                    "reviewer": "Gate Reviewer",
                    "note": "Synthetic inconsistency.",
                    "confirmed": True,
                    "inapplicable": False,
                },
            )
            assert snap_a["work"]["proofs"][-1]["status"] == "inconsistent"
            proof_zip = client.call(
                "export",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"format": "proof", "id": valid_proof_id},
            )
            with zipfile.ZipFile(io.BytesIO(proof_zip)) as zf:
                assert {"Proof.lean", "lean-toolchain", "report.json"} <= set(zf.namelist())
            checks["G09_formal_arguments"] = f"pass ({expected_valid})"

            # G10: Bilingual manuscripts, fabricated citation block, 4-area review gate,
            # private archive + render.py rebuild, and non-destructive restore
            snap_a = client.call(
                "draft",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={
                    "lang": "zh",
                    "title": "合成校读中文稿",
                    "text": f"# 结论\n\n伪造引文 [[0000000000000000]] {{fig:{fig_id}}}",
                },
            )
            client.call(
                "export",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"format": "md", "lang": "zh"},
                expect_status=400,
            )

            zh_text = (
                f"# 合成校读\n\n甲稿载「三道刻痕」[[{ev_a['id']}]]，"
                f"乙稿载「两道刻痕」[[{ev_b['id']}]]。频次见 {{{{fig:{fig_id}}}}}。"
            )
            en_text = (
                f"# Synthetic Collation\n\nWitness A reads three marks [[{ev_a['id']}]], "
                f"while Witness B reads two [[{ev_b['id']}]]. See {{{{fig:{fig_id}}}}}."
            )
            snap_a = client.call(
                "draft",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"lang": "zh", "title": "合成校读中文稿", "text": zh_text},
            )
            unapproved_zh = client.call(
                "export",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"format": "md", "lang": "zh"},
            ).decode("utf-8")
            assert "未审草稿" in unapproved_zh
            # Missing English draft blocks approval
            client.call(
                "approve",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"name": "Gate Reviewer"},
                expect_status=400,
            )
            snap_a = client.call(
                "draft",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"lang": "en", "title": "Synthetic English Draft", "text": en_text},
            )
            unapproved_en = client.call(
                "export",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"format": "md", "lang": "en"},
            ).decode("utf-8")
            assert "DRAFT" in unapproved_en

            from synthetic_assessments import exercise_support_gate

            snap_a = exercise_support_gate(client, snap_a)
            # 3/4 reviews still block approval
            for area in ("文献", "方法", "论证"):
                snap_a = client.call(
                    "review",
                    project_id=pid_a,
                    expected=snap_a["run"]["revision"],
                    data={"name": "Gate Reviewer", "area": area, "note": "Synthetic gate pass."},
                )
            client.call(
                "approve",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"name": "Gate Reviewer"},
                expect_status=400,
            )
            snap_a = client.call(
                "review",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"name": "Gate Reviewer", "area": "语言", "note": "Synthetic gate pass."},
            )
            snap_a = client.call(
                "approve",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"name": "Gate Reviewer"},
            )
            assert snap_a["work"]["approved"]["name"] == "Gate Reviewer"

            # Verify exports & redacted manifest
            for lang in ("zh", "en"):
                pdf_blob = client.call(
                    "export",
                    project_id=pid_a,
                    expected=snap_a["run"]["revision"],
                    data={"format": "pdf", "lang": lang},
                )
                assert pdf_blob.startswith(b"%PDF")
                docx_blob = client.call(
                    "export",
                    project_id=pid_a,
                    expected=snap_a["run"]["revision"],
                    data={"format": "docx", "lang": lang},
                )
                assert docx_blob.startswith(b"PK")
                tex_blob = client.call(
                    "export",
                    project_id=pid_a,
                    expected=snap_a["run"]["revision"],
                    data={"format": "texZip", "lang": lang},
                )
                with zipfile.ZipFile(io.BytesIO(tex_blob)) as zf:
                    assert "main.tex" in zf.namelist()
                    assert "references.bib" in zf.namelist()
                    assert f"figures/{fig_id}.png" in zf.namelist()

            summary_zip = client.call(
                "export",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"format": "summary"},
            )
            with zipfile.ZipFile(io.BytesIO(summary_zip)) as zf:
                assert zf.namelist() == ["manifest.json"]
                manifest_sum = json.loads(zf.read("manifest.json"))
                assert manifest_sum["redacted"] is True

            archive_zip = client.call(
                "export",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"format": "zip"},
            )
            rebuild_dir = tmp_path / "rebuild"
            rebuild_dir.mkdir()
            with zipfile.ZipFile(io.BytesIO(archive_zip)) as zf:
                names = set(zf.namelist())
                for req_name in (
                    "project.json",
                    "network.json",
                    "history.json",
                    "figure.svg",
                    "render.py",
                    "manifest.json",
                    "zh/paper.pdf",
                    "en/paper.pdf",
                    "zh/latex.zip",
                    "en/latex.zip",
                ):
                    assert req_name in names, f"Missing {req_name} in private archive"
                zf.extractall(rebuild_dir)
            subprocess.run(
                [sys.executable, "render.py"],
                cwd=rebuild_dir,
                check=True,
                timeout=20,
            )
            assert (rebuild_dir / "rebuilt.svg").read_bytes() == (
                rebuild_dir / "figure.svg"
            ).read_bytes()

            # Non-destructive restore clears approval & reviews while preserving calls & budget
            calls_before = len(snap_a["work"]["calls"])
            budget_before = snap_a["run"]["budgetMicros"]
            snap_restored = client.call(
                "restore",
                project_id=pid_a,
                expected=snap_a["run"]["revision"],
                data={"revision": base_rev_for_diff},
            )
            assert snap_restored["run"]["revision"] == snap_a["run"]["revision"] + 1
            assert snap_restored["work"]["approved"] is None
            assert snap_restored["work"]["reviews"] == {}
            assert len(snap_restored["work"]["calls"]) == calls_before
            assert snap_restored["run"]["budgetMicros"] == budget_before
            checks["G10_bilingual_review_archive_restore"] = "pass"

            # Project B: cross-project isolation + tamper alert + freeze + evidence revoke
            snap_b = client.call(
                "new",
                data={"title": "Isolated Project B", "question": "Tamper and isolation check"},
            )
            pid_b = snap_b["project"]["id"]
            assert snap_b["sources"] == [] and snap_b["evidence"] == []
            client.call(
                "claim",
                project_id=pid_b,
                expected=snap_b["run"]["revision"],
                data={"text": "Cross-project leak attempt", "refs": [ev_a["id"]]},
                expect_status=400,
            )
            snap_b = client.call(
                "library",
                project_id=pid_b,
                expected=snap_b["run"]["revision"],
                data={"doc": "000000000000a001"},
            )
            sb_src = snap_b["sources"][0]
            sb_idx = sb_src["text"].index("三道刻痕")
            snap_b = client.call(
                "quote",
                project_id=pid_b,
                expected=snap_b["run"]["revision"],
                data={"source": sb_src["id"], "start": sb_idx, "end": sb_idx + 4, "quote": "三道刻痕"},
            )
            sb_ev = snap_b["evidence"][0]
            snap_b = client.call(
                "claim",
                project_id=pid_b,
                expected=snap_b["run"]["revision"],
                data={"text": "Project B claim on witness A", "refs": [sb_ev["id"]]},
            )
            # Tamper library source on disk -> triggers alert, stale claim, blocks quote & review
            md_path.write_bytes(original_raw + b"\nTAMPERED_LINE")
            snap_tampered = client.call("load", project_id=pid_b)
            assert snap_tampered["work"]["alerts"], "Expected tamper alert"
            assert snap_tampered["claims"][0]["status"] == "stale"
            client.call(
                "quote",
                project_id=pid_b,
                expected=snap_tampered["run"]["revision"],
                data={"source": sb_src["id"], "start": sb_idx, "end": sb_idx + 4, "quote": "三道刻痕"},
                expect_status=400,
            )
            client.call(
                "review",
                project_id=pid_b,
                expected=snap_tampered["run"]["revision"],
                data={"name": "Gate", "area": "文献", "note": "Should be blocked"},
                expect_status=400,
            )
            # Freeze snapshot clears alert and restores pending review workflow
            snap_b = client.call(
                "freeze",
                project_id=pid_b,
                expected=snap_tampered["run"]["revision"],
                data={"source": sb_src["id"], "note": "Synthetic tamper verified and frozen."},
            )
            assert not snap_b["work"]["alerts"]
            assert snap_b["claims"][0]["status"] != "stale"
            # Revoke evidence marks dependent claim stale
            snap_b = client.call(
                "revoke",
                project_id=pid_b,
                expected=snap_b["run"]["revision"],
                data={"id": sb_ev["id"]},
            )
            assert snap_b["claims"][0]["status"] == "stale"
            # Restore original file before exiting temp dir
            md_path.write_bytes(original_raw)
            checks["G01_source_identity_tamper_freeze_revoke"] = "pass"
            checks["G07_cross_project_and_csrf_guards"] = "pass"

    finally:
        if server_proc is not None and server_proc.poll() is None:
            server_proc.terminate()
            try:
                server_proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server_proc.kill()
                server_proc.wait(timeout=5)
        mock_server.shutdown()
        mock_server.server_close()

    return {
        "status": "passed",
        "synthetic_data_only": True,
        "loopback_mock_llm_only": True,
        "c01_authorized_editions": "blocked",
        "c01_academic_review": "blocked",
        "checks": dict(sorted(checks.items())),
    }


if __name__ == "__main__":
    print(json.dumps(run_gate(), ensure_ascii=False, indent=2))
