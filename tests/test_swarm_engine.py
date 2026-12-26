"""Offline tests for Scriptorium 4.1 concurrent swarm engine, SSE streaming, and dual-mode policy."""

from __future__ import annotations

import json
import threading
import time
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest

from apps.host import (
    agent_runner,
    chapters,
    providers,
    server,
    swarm_tools,
)
from apps.host import domain as dom

SRC_1845 = (
    "3. Die materialistische Lehre, daß die Menschen Produkte der Umstände und der Erziehung, "
    "veränderte Menschen also Produkte anderer Umstände und geänderter Erziehung sind, vergißt, "
    "daß die Umstände eben von den Menschen verändert werden und daß der Erzieher selbst erzogen werden muß. "
    "Das Zusammenfallen des Änderns der Umstände und der menschlichen Tätigkeit kann nur als umwälzende Praxis "
    "gefaßt und rationell verstanden werden."
)
SRC_1888 = (
    "3. Die materialistische Lehre von der Veränderung der Umstände und der Erziehung vergißt, "
    "daß die Umstände von den Menschen verändert und der Erzieher selbst erzogen werden muß. "
    "Das Zusammenfallen des Änderns der Umstände und der menschlichen Tätigkeit oder Selbstveränderung "
    "kann nur als revolutionäre Praxis gefaßt und rationell verstanden werden."
)


class _MockSwarmLLM:
    """In-process loopback OpenAI-compatible SSE mock server exercising tools, retries, and repair."""

    def __init__(self, *, inject_bad_cite_once: bool = True, fail_first_model: str | None = None):
        self.inject_bad_cite_once = inject_bad_cite_once
        self.fail_first_model = fail_first_model
        self.requests: list[dict] = []
        self.lock = threading.Lock()
        self.bad_cite_emitted = False
        self.fail_count = 0
        self.server: ThreadingHTTPServer | None = None
        self.port = 0

    def __enter__(self):
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length))
                with parent.lock:
                    parent.requests.append(body)
                model = body.get("model", "")
                if parent.fail_first_model and model == parent.fail_first_model:
                    with parent.lock:
                        parent.fail_count += 1
                    self.send_response(429)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"error":{"message":"rate_limit"}}')
                    return

                messages = body.get("messages", [])
                sys_msg = next((m.get("content", "") for m in messages if m.get("role") == "system"), "")
                user_msg = next((m.get("content", "") for m in messages if m.get("role") == "user"), "")
                has_tool_results = any(m.get("role") == "tool" for m in messages)

                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("x-request-id", "req-mock-swarm")
                self.end_headers()

                def send_delta(payload: dict):
                    self.wfile.write(f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode())
                    self.wfile.flush()

                def stream_text(text: str, finish: str = "stop"):
                    for i in range(0, len(text), 40):
                        send_delta({"choices": [{"index": 0, "delta": {"content": text[i : i + 40]}}]})
                    send_delta(
                        {
                            "choices": [{"index": 0, "delta": {}, "finish_reason": finish}],
                            "usage": {"prompt_tokens": 120, "completion_tokens": 240},
                        }
                    )
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()

                def stream_tool_call(call_id: str, name: str, args: dict):
                    send_delta(
                        {
                            "choices": [
                                {
                                    "index": 0,
                                    "delta": {
                                        "tool_calls": [
                                            {
                                                "index": 0,
                                                "id": call_id,
                                                "type": "function",
                                                "function": {
                                                    "name": name,
                                                    "arguments": json.dumps(args, ensure_ascii=False),
                                                },
                                            }
                                        ]
                                    },
                                }
                            ]
                        }
                    )
                    send_delta(
                        {
                            "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}],
                            "usage": {"prompt_tokens": 80, "completion_tokens": 40},
                        }
                    )
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()

                # Stage 1 Archivist: emit tool call to extract verbatim 1845 evidence.
                if "文本考古员" in sys_msg and not has_tool_results:
                    # Parse first source id from user prompt.
                    import re

                    m = re.search(r"id=([a-f0-9]{16})", user_msg)
                    sid = m.group(1) if m else ""
                    stream_tool_call(
                        "call-arch-1",
                        "extract_evidence",
                        {
                            "source_id": sid,
                            "quote": "umwälzende Praxis gefaßt und rationell verstanden werden.",
                        },
                    )
                    return

                if "文本考古员" in sys_msg and has_tool_results:
                    stream_text("已完成核心异文定位与证据锚定。")
                    return

                # Stage 1 Philologist: register a lexicon entry.
                if "语词谱系员" in sys_msg and not has_tool_results:
                    stream_tool_call(
                        "call-phil-1",
                        "lexicon_register",
                        {
                            "term": "umwälzende Praxis / revolutionäre Praxis",
                            "original_lang": "de",
                            "variants": ["umwälzende Praxis (1845)", "revolutionäre Praxis (1888)"],
                            "preferred_zh": "变革的实践 / 革命的实践",
                            "preferred_en": "revolutionizing practice / revolutionary practice",
                            "note": "1888年恩格斯刊本加入Selbstveränderung并将umwälzende改写为revolutionäre。",
                        },
                    )
                    return

                if "语词谱系员" in sys_msg and has_tool_results:
                    stream_text("已建立原语词谱系表。")
                    return

                # Extract available 16-hex evidence IDs from prompt.
                import re

                ev_ids = list(dict.fromkeys(re.findall(r"\[\[([a-f0-9]{16})\]\]", user_msg)))
                if not ev_ids:
                    ev_ids = list(dict.fromkeys(re.findall(r"\b([a-f0-9]{16})\b", user_msg)))

                if "构境与症候分析员" in sys_msg:
                    payload = {
                        "claims": [
                            {
                                "text": "1845手稿的umwälzende Praxis强调本体论层面的自我改变与环境改变共时发生。",
                                "refs": ev_ids[:1],
                                "type": "reconstruction",
                                "rationale": "与1888刊本增加Selbstveränderung及换词形成对照。",
                            },
                            {
                                "text": "1888刊本的revolutionäre Praxis强化了政治革命的显性语义指向。",
                                "refs": ev_ids[:1],
                                "type": "hypothesis",
                                "rationale": "文本表层由变革性转向革命性。",
                            },
                        ],
                        "symptomaticNotes": "此处存在从旧唯物主义直观到实践本体论的理论断裂与构境跃迁。",
                    }
                    stream_text("<think>先分析异文</think>\n```json\n" + json.dumps(payload, ensure_ascii=False) + "\n```")
                    return

                if "竞争解释与反套话审稿人" in sys_msg:
                    payload = {
                        "objections": [
                            {
                                "text": "1888年改动也可能只是恩格斯为了面向工人读者增强可读性的编辑润色，而非哲学倒退。",
                                "refs": ev_ids[:1],
                                "relation": "qualifies",
                                "rationale": "需结合1888年单行本序言语境核对。",
                            }
                        ],
                        "bannedCliches": ["伟大飞跃", "彻底超越"],
                        "criticSummary": "警惕过度诠释单字替换；需保留编辑润色作为竞争解释。",
                    }
                    stream_text(json.dumps(payload, ensure_ascii=False))
                    return

                if "论文总控大纲师" in sys_msg:
                    secs = [
                        {"kind": "intro", "title": f"第{i}节 文本学细读", "goal": "紧扣原典与异文", "refs": ev_ids[:2], "diffFocus": "Praxis"}
                        for i in range(1, 8)
                    ]
                    secs[0]["kind"] = "intro"
                    secs[-1]["kind"] = "conclusion"
                    stream_text(json.dumps({"title": "1845与1888《提纲》第三条文本学辨析", "sections": secs}, ensure_ascii=False))
                    return

                if "学术引文校对员" in sys_msg:
                    valid_ids = [x for x in re.findall(r"\b([a-f0-9]{16})\b", user_msg) if x != "deadbeefdeadbeef"]
                    good_id = valid_ids[0] if valid_ids else ""
                    stream_text(
                        f"经核对修复后的章节正文紧密围绕 1845 手稿中的 umwälzende Praxis 与 1888 刊本的 revolutionäre Praxis 展开细读 [[{good_id}]]。"
                    )
                    return

                if "重写作者" in sys_msg:
                    good_id = ev_ids[0] if ev_ids else ""
                    stream_text(f"这是按研究者指令重写后的深化段落，补充了词源与构境辨析 [[{good_id}]]。")
                    return

                # Stage 3 Section Writer: inject one bad citation on the very first section to verify auto-repair!
                if parent.inject_bad_cite_once and not parent.bad_cite_emitted:
                    with parent.lock:
                        parent.bad_cite_emitted = True
                    stream_text("本节初步分析包含一处需要自动修复的错误引文标记 [[deadbeefdeadbeef]]。")
                    return

                good_id = ev_ids[0] if ev_ids else ""
                body = (
                    f"从1845年手稿到1888年恩格斯刊本，第三条的句法压缩与语词替换揭示出思想史构境的细微迁移 [[{good_id}]]。"
                    "当 umwälzende Praxis 被改写为 revolutionäre Praxis 时，原典并非简单同义替换，"
                    "而是同时增补了 Selbstveränderung 的显性限定词。"
                    * 8
                )
                stream_text(body)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_port
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *args):
        if self.server:
            self.server.shutdown()
            self.server.server_close()


def _cli_binary() -> Path:
    root = Path(__file__).resolve().parents[1]
    name = "scriptorium-cli.exe" if (root / "target/debug/scriptorium-cli.exe").exists() else "scriptorium-cli"
    return root / "target/debug" / name


def _make_workspace(tmp_path: Path):
    binary = _cli_binary()
    if not binary.is_file():
        pytest.skip("scriptorium-cli binary not built in this job")
    lib = tmp_path / "lib"
    lib.mkdir()
    home = tmp_path / "home"
    return server.Workspace(lib, home, binary)


def test_extract_json_lenient_and_misaka_hook():
    raw = '<think>reasoning...</think>\n好的，这是结果：\n```json\n{"a": 1, "b": [2, 3,],}\n```\n说明文字'
    assert agent_runner.extract_json_lenient(raw) == {"a": 1, "b": [2, 3]}
    assert agent_runner.extract_json_lenient("") is None
    assert isinstance(agent_runner.get_runner("native"), agent_runner.NativeSwarmRunner)
    if not agent_runner.misaka_available():
        with pytest.raises(RuntimeError, match="not installed"):
            agent_runner.MisakaAgentRunner().run(
                agent_runner.AgentTask(
                    agent_id="a1",
                    role="test",
                    system_prompt="",
                    user_prompt="hi",
                    provider="Ollama",
                    model="local",
                )
            )


def test_runner_retries_and_fallback_switch():
    with _MockSwarmLLM(inject_bad_cite_once=False, fail_first_model="flaky-model") as mock:
        runner = agent_runner.NativeSwarmRunner()
        events = []
        task = agent_runner.AgentTask(
            agent_id="t-retry",
            role="反套话与竞争解释审稿人",
            system_prompt="你是竞争解释与反套话审稿人",
            user_prompt="test",
            provider="Ollama",
            model="flaky-model",
            url=f"http://127.0.0.1:{mock.port}/v1/chat/completions",
            fallback_provider="Ollama",
            fallback_model="stable-model",
            fallback_url=f"http://127.0.0.1:{mock.port}/v1/chat/completions",
            max_retries=1,
            use_tools=False,
        )
        res = runner.run(task, on_event=events.append)
        assert res.ok is True
        assert res.used_fallback is True
        assert res.model == "stable-model"
        assert res.retries >= 1
        assert any(e.kind == "fallback" for e in events)
        assert any(e.kind == "token" for e in events)


def test_toolbox_diff_extract_lexicon_verify():
    p = dom.new_project({"title": "Textology", "question": "1845 vs 1888"})
    sa = dom.source("关于费尔巴哈的提纲", "1845稿本", SRC_1845, "h1", lang="de")
    sb = dom.source("马克思论费尔巴哈", "1888刊本", SRC_1888, "h2", lang="de")
    p["sources"] = [sa, sb]
    tb = swarm_tools.SwarmToolbox(p, Path("."), threading.RLock())

    diff = tb.diff_passages({"source_a_id": sa["id"], "source_b_id": sb["id"], "query_a": "umwälzende"})
    assert diff["ok"] is True
    assert "[-umwälzende-]" in diff["inlineDiff"]
    assert "{+revolutionäre+}" in diff["inlineDiff"]

    ev = tb.extract_evidence({"source_id": sa["id"], "quote": "umwälzende Praxis"})
    assert ev["ok"] is True
    ev_id = ev["evidenceId"]

    lex = tb.lexicon_register(
        {
            "term": "umwälzende Praxis",
            "original_lang": "de",
            "variants": ["revolutionäre Praxis"],
            "preferred_zh": "变革的实践",
            "refs": [ev_id],
        }
    )
    assert lex["ok"] is True
    assert len(p["lexicon"]) == 1

    bad = tb.verify_citations({"text": f"OK [[{ev_id}]] BAD [[deadbeefdeadbeef]] MAL [[123]]"})
    assert bad["validCount"] == 1
    assert bad["unknownIds"] == ["deadbeefdeadbeef"]
    assert bad["malformedCount"] == 1


def test_soft_budget_vs_strict_budget():
    p = dom.new_project({"title": "Budget", "question": "Test"})
    providers.configure_quick(
        p,
        {
            "provider": "Ollama",
            "model": "qwen2.5",
            "criticProvider": "Ollama",
            "criticModel": "glm-local",
            "budgetPolicy": "soft",
            "governanceMode": "autopilot",
        },
    )
    assert p["budgetPolicy"] == "soft"
    assert p["governanceMode"] == "autopilot"
    assert p["roles"]["审稿"] == "Ollama"
    assert p["roleProfiles"]["审稿"]["model"] == "glm-local"

    # Simulate an existing call with unknown cost.
    p["calls"].append({"id": "c0", "cost": None, "state": "failed"})
    # Strict call MUST still refuse!
    with pytest.raises(ValueError, match="上次费用未知"):
        providers.reserve(
            p,
            {"role": "主研", "provider": "Ollama", "refs": [], "preview": providers.PROBE, "consent": True, "limit": 0},
            probe=True,
        )
    # Soft budget call succeeds cleanly.
    call, _ = providers.reserve(
        p,
        {"role": "主研", "provider": "Ollama", "refs": [], "preview": providers.PROBE, "consent": True, "limit": 0, "softBudget": True},
        probe=True,
    )
    assert call["cost"] is None


def test_full_textology_10k_swarm_sse_steer_rewrite_and_export(tmp_path: Path):
    ws = _make_workspace(tmp_path)
    p = dom.new_project({"title": "提纲第三条", "question": "1845与1888版本中的实践概念演进"})
    p["sources"] = [
        dom.source("关于费尔巴哈的提纲", "1845稿本", SRC_1845, "hash-1845", lang="de"),
        dom.source("马克思论费尔巴哈", "1888刊本", SRC_1888, "hash-1888", lang="de"),
    ]
    ws.save(p, "new", "init-1")

    with _MockSwarmLLM(inject_bad_cite_once=True) as mock:
        url = f"http://127.0.0.1:{mock.port}/v1/chat/completions"
        # Configure project roles pointing at the loopback mock endpoint.
        p = ws.read(p["id"])
        providers.configure_quick(
            p,
            {
                "provider": "Ollama",
                "model": "mock-primary",
                "port": mock.port,
                "criticProvider": "Ollama",
                "criticModel": "mock-critic",
                "criticPort": mock.port,
                "budgetPolicy": "soft",
                "governanceMode": "autopilot",
            },
        )
        assert p["roleProfiles"]["主研"]["url"] == url
        ws.save(p, "configureQuick", "cfg-1")

        # Start HTTP bridge to verify real POST /api/swarm/stream SSE endpoint!
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Bridge)
        httpd.address = f"127.0.0.1:{httpd.server_port}"
        httpd.token = "test-studio-token"
        httpd.workspace = ws
        ht = threading.Thread(target=httpd.serve_forever, daemon=True)
        ht.start()
        try:
            run = ws.swarm.start(
                p["id"],
                {
                    "preset": "textology_10k",
                    "interactionMode": "interactive",
                    "languages": ["zh"],
                    "hypothesis": "1888年改写凸显了实践概念的政治化转向",
                },
            )
            run_id = run["id"]

            # Subscribe to SSE stream in background thread.
            seen_events: list[str] = []

            def consume_sse():
                with httpx.stream(
                    "POST",
                    f"http://{httpd.address}/api/swarm/stream",
                    trust_env=False,
                    headers={"Origin": f"http://{httpd.address}", "X-Studio": httpd.token},
                    json={"runId": run_id, "afterSeq": 0},
                    timeout=30.0,
                ) as res:
                    assert res.status_code == 200
                    for line in res.iter_lines():
                        if line.startswith("event:"):
                            seen_events.append(line.split(":", 1)[1].strip())

            sse_thread = threading.Thread(target=consume_sse, daemon=True)
            sse_thread.start()

            # Wait for Stage 1 interactive pause, steer, and resume through Stage 2 -> Stage 3.
            deadline = time.time() + 60.0
            resumed_stages = 0
            while time.time() < deadline:
                st = ws.swarm.get_status(p["id"], run_id)
                if st["status"] == "awaiting_continue":
                    if resumed_stages == 0:
                        ws.swarm.steer(p["id"], run_id, "请重点比较 umwälzende 与 revolutionäre")
                    ws.swarm.continue_run(p["id"], run_id)
                    resumed_stages += 1
                elif st["status"] in ("completed", "failed", "cancelled"):
                    break
                time.sleep(0.1)

            final = ws.swarm.get_status(p["id"], run_id)
            sse_thread.join(timeout=10.0)

            assert final["status"] == "completed", final
            assert len(final["sections"]) == 7
            assert final["totalChars"] > 500
            assert resumed_stages >= 2
            assert len(final["steerings"]) == 1
            assert any(e == "token" for e in seen_events)
            assert any(e == "tool_call" for e in seen_events)
            assert any(e == "stage_change" for e in seen_events)
            assert any(e == "run_done" for e in seen_events)
            assert any(e == "awaiting_continue" for e in seen_events)
            assert any(e == "steering" for e in seen_events)

            loaded = ws.read(p["id"])
            assert len(loaded["evidence"]) >= 1
            assert len(loaded["lexicon"]) >= 1
            assert len(loaded["assessments"]) >= 1
            assert all(a["state"] == "proposed" for a in loaded["assessments"])
            assert all(a["assessor"]["kind"] == "model" for a in loaded["assessments"])
            assert loaded["readingCards"] and loaded["readingCards"][0]["validated"] is False
            assert loaded["figureIrs"] and loaded["figureIrs"][0]["figure_type"] == "argument_graph"
            assert "AI 蜂群初稿" in loaded["drafts"]["zh"]
            # Bad citation [[deadbeefdeadbeef]] must have been repaired out of the final draft!
            assert "deadbeefdeadbeef" not in loaded["drafts"]["zh"]

            # Immediate Markdown & DOCX export must succeed without formal approval lockout.
            md = ws.export(loaded, {"format": "md", "lang": "zh"})
            docx = ws.export(loaded, {"format": "docx", "lang": "zh"})
            assert len(md) > 300
            assert len(docx) > 1000

            # Post-hoc single-section rewrite updates draft and keeps citations clean.
            sec_id = loaded["paper"]["chapters"][0]["id"]
            rw = ws.swarm.rewrite_section(
                p["id"],
                {"sectionId": sec_id, "lang": "zh", "instruction": "进一步突出词源考据"},
            )
            assert rw["chars"] > 10
            assert "研究者指令重写后" in rw["snapshot"]["work"]["drafts"]["zh"]
            assert rw["snapshot"]["work"]["paper"]["chapters"][0]["zh"]["history"]
            assert not rw["snapshot"]["work"]["paper"]["chapters"][0]["zh"]["stale"]
        finally:
            httpd.shutdown()
            httpd.server_close()


def test_swarm_cancel(tmp_path: Path):
    ws = _make_workspace(tmp_path)
    p = dom.new_project({"title": "Cancel Test", "question": "Test cancel"})
    p["sources"] = [dom.source("S1", "E1", SRC_1845, "h1", lang="de")]
    with _MockSwarmLLM(inject_bad_cite_once=False) as mock:
        providers.configure_quick(
            p,
            {"provider": "Ollama", "model": "mock-primary", "port": mock.port},
        )
        ws.save(p, "new", "init-cancel")
        run = ws.swarm.start(
            p["id"], {"preset": "quick", "interactionMode": "interactive", "languages": ["zh"]}
        )
        time.sleep(0.2)
        cancelled = ws.swarm.cancel(p["id"], run["id"])
        assert cancelled["status"] == "cancelled"
        # Wait briefly for worker thread to exit cleanly.
        deadline = time.time() + 10.0
        while time.time() < deadline:
            st = ws.swarm.get_status(p["id"], run["id"])
            if st["status"] in ("cancelled", "completed", "failed"):
                break
            time.sleep(0.1)
        assert ws.swarm.get_status(p["id"], run["id"])["status"] in ("cancelled", "completed")


def test_local_api_key_vault_never_leaks_to_snapshot_or_response(tmp_path: Path, monkeypatch):
    ws = _make_workspace(tmp_path)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    fake_secret = "sk-test-local-vault-0123456789abcdef"

    res = ws.dispatch({"op": "saveApiKey", "data": {"provider": "DeepSeek", "apiKey": fake_secret}})
    assert res["ok"] is True
    assert res["env"] == "DEEPSEEK_API_KEY"
    assert res["configured"] is True
    assert res["providers"]["DeepSeek"]["configured"] is True
    assert fake_secret not in json.dumps(res)

    env_file = tmp_path / "home" / ".env.local"
    assert env_file.is_file()
    assert f"DEEPSEEK_API_KEY={fake_secret}" in env_file.read_text(encoding="utf-8")

    # Verify fresh Workspace reloads .env.local automatically.
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    ws2 = server.Workspace(tmp_path / "lib", tmp_path / "home", _cli_binary())
    assert ws2.bootstrap()["providers"]["DeepSeek"]["configured"] is True

    # Clear removes it from both .env.local and process env.
    cleared = ws2.dispatch({"op": "saveApiKey", "data": {"provider": "DeepSeek", "clear": True}})
    assert cleared["configured"] is False
    assert fake_secret not in env_file.read_text(encoding="utf-8")
    assert cleared["providers"]["DeepSeek"]["configured"] is False


def test_swarm_hard_policy_prevents_cloud_start_and_rewrite(tmp_path):
    ws = _make_workspace(tmp_path)
    p = dom.new_project({"title": "预算", "question": "版本比较"})
    p["sources"] = [dom.source("S", "1845", SRC_1845, "h")]
    p.update(budgetPolicy="hard", governanceMode="strict", budget=500)
    ws.save(p, "new", "test")
    for config in (
        {"provider": "Qwen", "model": "cloud"},
        {"provider": "Ollama", "model": "local", "criticProvider": "GPT", "criticModel": "cloud"},
    ):
        with pytest.raises(ValueError, match="硬预算"):
            ws.swarm.start(p["id"], config)
        assert ws.read(p["id"]) == p
    providers.configure_quick(p, {"provider": "Ollama", "model": "local"})
    assert p["budgetPolicy"] == "hard" and p["governanceMode"] == "strict"
    p["paper"] = {"chapters": [{"id": "sec"}]}
    ws.save(p, "test", "set")
    with pytest.raises(ValueError, match="硬预算"):
        ws.swarm.rewrite_section(p["id"], {
            "sectionId": "sec", "lang": "zh", "instruction": "核查", "provider": "Qwen", "model": "cloud",
        })
    p["calls"] = [{"cost": None}]
    ws.save(p, "test", "unknown")
    with pytest.raises(ValueError, match="对账"):
        ws.swarm.start(p["id"], {"provider": "Ollama", "model": "local"})


def test_single_language_rerun_keeps_bilingual_review_and_forks(tmp_path):
    ws = _make_workspace(tmp_path)
    p = dom.new_project({"title": "双语", "question": "版本比较"})
    src = dom.source("S", "1845", SRC_1845, "h")
    p["sources"] = [src]
    ref = dom.evidence(p, src, 0, 50)["id"]
    section = {"id": dom.uid(), "title": "第一节", "kind": "intro", "refs": [ref]}
    run = {"primary": {"model": "local", "provider": "Ollama"}, "languages": ["zh", "en"]}
    text = {lang: {section["id"]: f"{lang} [[{ref}]]"} for lang in run["languages"]}
    ws.swarm._assemble_into_project(p, run, [section], text, "原稿")
    chapters.review(p, {"id": section["id"], "lang": "en", "reviewer": "Reviewer",
                        "note": "Check the wording", "decision": "revise"})
    old = deepcopy(p)
    rerun = {**run, "id": dom.uid(), "languages": ["zh"], "question": p["question"], "status": "completed"}
    changed = {**section, "id": dom.uid(), "title": "新目录"}
    ws.swarm._assemble_into_project(p, rerun, [changed], {"zh": {changed["id"]: f"新稿 [[{ref}]]"}}, "新稿")
    assert p == old
    assert "新稿" in rerun["candidate"]["drafts"]["zh"]
    p["swarms"] = [rerun]
    ws.save(p, "test", "rerun")
    fork = ws.dispatch({"op": "swarmFork", "id": p["id"], "expected": p["rev"], "command": "fork",
                        "data": {"runId": rerun["id"]}})
    created = ws.read(fork["id"])
    assert created["drafts"]["zh"] == rerun["candidate"]["drafts"]["zh"]
    assert created["drafts"]["en"] == ""
    assert ws.read(p["id"])["paper"] == old["paper"]
    assert not created["reviews"] and not created["approved"]
