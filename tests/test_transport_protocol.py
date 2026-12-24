"""Offline protocol normalization & loopback reliability tests (P1-M02 / P1-M03).

Uses ONLY synthetic SSE/JSON fixtures and an ephemeral 127.0.0.1 HTTP server.
Zero external network access, zero real credentials, zero paid API calls.
"""

from __future__ import annotations

import json
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from apps.host import domain, providers, transport


def split_bytes(raw: bytes, size: int = 5) -> list[bytes]:
    return [raw[i : i + size] for i in range(0, len(raw), size)]


def _reduce_sse(
    protocol: str,
    raw: bytes,
    *,
    chunk_size: int = 5,
    allowed_tools: tuple[str, ...] = (),
    local_free: bool = False,
) -> transport.NormalizedResult:
    reducer = transport.EventReducer(
        allowed_tools=allowed_tools,
        local_free_when_complete=local_free,
        provenance=transport.Provenance(
            provider="mock",
            protocol=protocol,
            model="synthetic-model",
            endpoint="http://127.0.0.1/mock",
            request_id="req-fixture",
            streamed=True,
            synthetic=True,
        ),
    )
    for event in transport.decode_sse_chunks(protocol, split_bytes(raw, chunk_size)):
        reducer.push(event)
    return reducer.finalize()


def test_chat_sse_split_chunks_and_tool_aggregation():
    raw = (
        'data: {"choices":[{"delta":{"content":"🌿 桥下"}}]}\n\n'
        'data: {"choices":[{"delta":{"content":"三道刻痕"}}]}\n\n'
        'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"tc-1","function":{"name":"quote_verify","arguments":"{\\"qu"}}]}}]}\n\n'
        'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"ote\\":\\"三道刻痕\\"}"}}]}}]}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"tool_calls"}]}\n\n'
        'data: {"choices":[],"usage":{"prompt_tokens":14,"completion_tokens":9}}\n\n'
        "data: [DONE]\n\n"
    ).encode()
    res = _reduce_sse("chat", raw, chunk_size=5, allowed_tools=("quote_verify",), local_free=True)
    assert res.status == "complete"
    assert res.text == "🌿 桥下三道刻痕"
    assert len(res.tool_proposals) == 1
    assert res.tool_proposals[0].id == "tc-1"
    assert res.tool_proposals[0].name == "quote_verify"
    assert json.loads(res.tool_proposals[0].arguments_json) == {"quote": "三道刻痕"}
    assert res.usage_known is True
    assert res.input_tokens == 14 and res.output_tokens == 9
    assert res.cost_micros == 0


def test_chat_non_streaming_json():
    payload = {
        "id": "chatcmpl-123",
        "choices": [
            {
                "message": {"content": "非流式兼容 OK"},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 6, "completion_tokens": 4},
    }
    req_id, events = transport.parse_chat_json(payload)
    assert req_id == "chatcmpl-123"
    reducer = transport.EventReducer(local_free_when_complete=False)
    for ev in events:
        reducer.push(ev)
    res = reducer.finalize()
    assert res.status == "complete"
    assert res.text == "非流式兼容 OK"
    assert res.usage_known is True
    assert res.cost_micros is None  # cloud never assumed free


def test_responses_sse_and_json():
    raw = (
        "event: response.output_text.delta\n"
        'data: {"type":"response.output_text.delta","delta":"甲稿证据："}\n\n'
        "event: response.output_item.added\n"
        'data: {"type":"response.output_item.added","output_index":0,"item":{"type":"function_call","call_id":"fc-1","name":"source_read"}}\n\n'
        "event: response.function_call_arguments.delta\n"
        'data: {"type":"response.function_call_arguments.delta","output_index":0,"delta":"{\\"start\\":0}"}\n\n'
        "event: response.output_item.done\n"
        'data: {"type":"response.output_item.done","output_index":0,"item":{"type":"function_call","call_id":"fc-1","name":"source_read","arguments":"{\\"start\\":0}"}}\n\n'
        "event: response.completed\n"
        'data: {"type":"response.completed","response":{"status":"completed","usage":{"input_tokens":11,"output_tokens":7}}}\n\n'
    ).encode()
    res = _reduce_sse("responses", raw, chunk_size=7, allowed_tools=("source_read",))
    assert res.status == "complete"
    assert res.text == "甲稿证据："
    assert len(res.tool_proposals) == 1
    assert res.tool_proposals[0].name == "source_read"
    assert res.usage_known is True
    assert res.cost_micros is None

    req_id, events = transport.parse_responses_json(
        {
            "id": "resp-9",
            "status": "completed",
            "output": [{"content": [{"type": "output_text", "text": "JSON OK"}]}],
            "usage": {"input_tokens": 3, "output_tokens": 2},
        }
    )
    assert req_id == "resp-9"
    red = transport.EventReducer()
    for ev in events:
        red.push(ev)
    out = red.finalize()
    assert out.status == "complete" and out.text == "JSON OK" and out.usage_known


def test_messages_sse_and_json():
    raw = (
        "event: message_start\n"
        'data: {"type":"message_start","message":{"id":"msg-1","usage":{"input_tokens":15}}}\n\n'
        "event: content_block_start\n"
        'data: {"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}\n\n'
        "event: content_block_delta\n"
        'data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"核验通过"}}\n\n'
        "event: content_block_start\n"
        'data: {"type":"content_block_start","index":1,"content_block":{"type":"tool_use","id":"tu-1","name":"quote_verify"}}\n\n'
        "event: content_block_delta\n"
        'data: {"type":"content_block_delta","index":1,"delta":{"type":"input_json_delta","partial_json":"{\\"a\\":1}"}}\n\n'
        "event: message_delta\n"
        'data: {"type":"message_delta","delta":{"stop_reason":"tool_use"},"usage":{"output_tokens":12}}\n\n'
        "event: message_stop\n"
        'data: {"type":"message_stop"}\n\n'
    ).encode()
    res = _reduce_sse("messages", raw, chunk_size=6, allowed_tools=("quote_verify",))
    assert res.status == "complete"
    assert res.text == "核验通过"
    assert res.input_tokens == 15 and res.output_tokens == 12
    assert res.usage_known is True
    assert len(res.tool_proposals) == 1
    assert res.tool_proposals[0].arguments_json == '{"a":1}'

    req_id, events = transport.parse_messages_json(
        {
            "id": "msg-json",
            "stop_reason": "end_turn",
            "content": [{"type": "text", "text": "Anthropic JSON"}],
            "usage": {"input_tokens": 5, "output_tokens": 3},
        }
    )
    assert req_id == "msg-json"
    red = transport.EventReducer()
    for ev in events:
        red.push(ev)
    assert red.finalize().text == "Anthropic JSON"


def test_gemini_sse_filters_thought_and_json():
    raw = (
        'data: {"responseId":"gem-1","candidates":[{"content":{"parts":[{"text":"INTERNAL","thought":true},{"text":"可见结论"}]}}]}\n\n'
        'data: {"candidates":[{"content":{"parts":[{"functionCall":{"name":"quote_verify","args":{"x":1}}}]},"finishReason":"STOP"}],"usageMetadata":{"promptTokenCount":8,"candidatesTokenCount":6}}\n\n'
    ).encode()
    res = _reduce_sse("gemini", raw, chunk_size=9, allowed_tools=("quote_verify",))
    assert res.status == "complete"
    assert res.text == "可见结论"
    assert "INTERNAL" not in res.text
    assert res.tool_proposals[0].name == "quote_verify"
    assert res.usage_known is True and res.input_tokens == 8 and res.output_tokens == 6

    req_id, events = transport.parse_gemini_payload(
        {
            "responseId": "gem-json",
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "hidden", "thought": True},
                            {"text": "Gemini JSON"},
                        ]
                    },
                    "finishReason": "STOP",
                }
            ],
            "usageMetadata": {"promptTokenCount": 4, "candidatesTokenCount": 2},
        }
    )
    assert req_id == "gem-json"
    red = transport.EventReducer()
    for ev in events:
        red.push(ev)
    out = red.finalize()
    assert out.text == "Gemini JSON" and out.usage_known is True


@contextmanager
def mock_http_server(handler_fn):
    hits = {"count": 0}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            hits["count"] += 1
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length else b"{}"
            handler_fn(self, json.loads(raw))

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1/chat/completions", hits
    finally:
        server.shutdown()
        server.server_close()


def test_loopback_sse_split_packets_and_json_compat():
    def handle(h: BaseHTTPRequestHandler, body: dict):
        if body.get("stream"):
            h.send_response(200)
            h.send_header("Content-Type", "text/event-stream; charset=utf-8")
            h.send_header("X-Request-Id", "loop-req-42")
            h.end_headers()
            payload = (
                'data: {"choices":[{"delta":{"content":"流式汉字"}}]}\n\n'
                'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
                'data: {"choices":[],"usage":{"prompt_tokens":9,"completion_tokens":5}}\n\n'
                "data: [DONE]\n\n"
            ).encode()
            for chunk in split_bytes(payload, 3):
                h.wfile.write(chunk)
                h.wfile.flush()
        else:
            raw = json.dumps(
                {
                    "id": "json-req-7",
                    "choices": [{"message": {"content": "OK"}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 2, "completion_tokens": 1},
                }
            ).encode()
            h.send_response(200)
            h.send_header("Content-Type", "application/json")
            h.send_header("Content-Length", str(len(raw)))
            h.end_headers()
            h.wfile.write(raw)

    with mock_http_server(handle) as (url, _hits):
        res_s = transport.execute_http(
            provider="Ollama",
            protocol="chat",
            model="mock",
            url=url,
            headers={},
            body={"model": "mock", "messages": [{"role": "user", "content": "hi"}]},
            stream=True,
            local_free_when_complete=True,
        )
        assert res_s.status == "complete"
        assert res_s.text == "流式汉字"
        assert res_s.provenance is not None
        assert res_s.provenance.streamed is True
        assert res_s.provenance.request_id == "loop-req-42"
        assert res_s.cost_micros == 0

        res_j = transport.execute_http(
            provider="Ollama",
            protocol="chat",
            model="mock",
            url=url,
            headers={},
            body={"model": "mock", "messages": [{"role": "user", "content": "hi"}]},
            stream=False,
            local_free_when_complete=True,
        )
        assert res_j.status == "complete"
        assert res_j.text == "OK"
        assert res_j.provenance is not None and res_j.provenance.streamed is False


@pytest.mark.parametrize(
    ("code", "headers", "expected_kind"),
    [
        (401, {}, "auth"),
        (403, {}, "auth"),
        (429, {"Retry-After": "7"}, "rate_limit"),
        (302, {"Location": "http://127.0.0.1/other"}, "transport"),
        (500, {}, "provider_error"),
    ],
)
def test_http_errors_never_retry(code, headers, expected_kind):
    def handle(h: BaseHTTPRequestHandler, _body: dict):
        h.send_response(code)
        h.send_header("X-Request-Id", f"err-{code}")
        for k, v in headers.items():
            h.send_header(k, v)
        h.end_headers()
        h.wfile.write(b'{"error":"secret-token-should-not-leak"}')

    with mock_http_server(handle) as (url, hits):
        with pytest.raises(transport.TransportError) as info:
            transport.execute_http(
                provider="Ollama",
                protocol="chat",
                model="mock",
                url=url,
                headers={},
                body={"model": "mock", "messages": [{"role": "user", "content": "x"}]},
            )
        assert hits["count"] == 1
        assert info.value.kind == expected_kind
        assert info.value.status_code == code
        assert "secret-token-should-not-leak" not in str(info.value)
        if code == 429:
            assert info.value.retry_after_secs == 7


def test_unsupported_capability_and_unauthorized_tool_and_credential_leak():
    def handle(h: BaseHTTPRequestHandler, _body: dict):
        h.send_response(200)
        h.send_header("Content-Type", "text/event-stream")
        h.end_headers()
        h.wfile.write(
            
                b'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"t1","function":{"name":"exec_shell","arguments":"{}"}}]}}]}\n\n'
                b'data: {"choices":[{"delta":{},"finish_reason":"tool_calls"}]}\n\n'
                b'data: {"choices":[],"usage":{"prompt_tokens":3,"completion_tokens":2}}\n\n'
                b"data: [DONE]\n\n"
            
        )

    with mock_http_server(handle) as (url, hits):
        with pytest.raises(transport.TransportError) as cap_err:
            transport.execute_http(
                provider="Ollama",
                protocol="chat",
                model="mock",
                url=url,
                headers={},
                body={},
                declared_capabilities=("text",),
                required_capabilities=("text", "json"),
                stream=False,
            )
        assert cap_err.value.kind == "unsupported_capability"
        assert hits["count"] == 0

        res = transport.execute_http(
            provider="Ollama",
            protocol="chat",
            model="mock",
            url=url,
            headers={},
            body={},
            allowed_tools=(),
            local_free_when_complete=True,
        )
        assert res.status == "failed"
        assert res.error_kind == "unauthorized_tool"
        assert res.tool_proposals == ()
        assert res.cost_micros is None

    # Credential leak must never echo the secret or mark free
    fake_secret = "sk-" + "A1b2C3d4" * 4
    leaked = _reduce_sse(
        "chat",
        (
            f'data: {{"choices":[{{"delta":{{"content":"key={fake_secret}"}}}}]}}\n\n'
            'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
            'data: {"choices":[],"usage":{"prompt_tokens":1,"completion_tokens":1}}\n\n'
            "data: [DONE]\n\n"
        ).encode(),
        local_free=True,
    )
    assert leaked.status == "failed"
    assert leaked.error_kind == "credential_leak"
    assert fake_secret not in leaked.text
    assert leaked.cost_micros is None


def test_truncation_missing_usage_timeout_and_cancel():
    # Truncated stream -> partial, usage_known=False, cost=None
    def handle_truncate(h: BaseHTTPRequestHandler, _body: dict):
        h.send_response(200)
        h.send_header("Content-Type", "text/event-stream")
        h.end_headers()
        h.wfile.write('data: {"choices":[{"delta":{"content":"半截"}}]}\n\n'.encode())
        h.wfile.flush()

    with mock_http_server(handle_truncate) as (url, _hits):
        res = transport.execute_http(
            provider="Ollama",
            protocol="chat",
            model="mock",
            url=url,
            headers={},
            body={},
            local_free_when_complete=True,
        )
        assert res.status == "partial"
        assert res.error_kind == "truncated"
        assert res.usage_known is False
        assert res.cost_micros is None

    # Missing usage -> usage_known=False, cost=None even on local loopback
    def handle_no_usage(h: BaseHTTPRequestHandler, _body: dict):
        h.send_response(200)
        h.send_header("Content-Type", "text/event-stream")
        h.end_headers()
        h.wfile.write(
            'data: {"choices":[{"delta":{"content":"无用量"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'.encode()
        )

    with mock_http_server(handle_no_usage) as (url, _hits):
        res = transport.execute_http(
            provider="Ollama",
            protocol="chat",
            model="mock",
            url=url,
            headers={},
            body={},
            local_free_when_complete=True,
        )
        assert res.status == "complete"
        assert res.usage_known is False
        assert res.cost_micros is None

    # Server stall -> timeout
    def handle_stall(h: BaseHTTPRequestHandler, _body: dict):
        time.sleep(1.2)
        h.send_response(200)
        h.end_headers()

    with mock_http_server(handle_stall) as (url, _hits):
        with pytest.raises(transport.TransportError) as info:
            transport.execute_http(
                provider="Ollama",
                protocol="chat",
                model="mock",
                url=url,
                headers={},
                body={},
                timeout=0.2,
            )
        assert info.value.kind == "timeout"
        assert info.value.usage_known is False

    # Cancellation before send and mid-stream
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(transport.TransportError) as info_pre:
        transport.execute_http(
            provider="Ollama",
            protocol="chat",
            model="mock",
            url="http://127.0.0.1:9/v1/chat/completions",
            headers={},
            body={},
            cancel=cancel,
        )
    assert info_pre.value.kind == "cancelled"

    def handle_cancel_mid(h: BaseHTTPRequestHandler, _body: dict):
        h.send_response(200)
        h.send_header("Content-Type", "text/event-stream")
        h.end_headers()
        h.wfile.write(b'data: {"choices":[{"delta":{"content":"first"}}]}\n\n')
        h.wfile.flush()
        time.sleep(0.15)
        h.wfile.write(b'data: {"choices":[{"delta":{"content":"second"}}]}\n\n')
        h.wfile.flush()

    mid_cancel = threading.Event()
    timer = threading.Timer(0.05, mid_cancel.set)
    timer.start()
    try:
        with mock_http_server(handle_cancel_mid) as (url, _hits):
            res_c = transport.execute_http(
                provider="Ollama",
                protocol="chat",
                model="mock",
                url=url,
                headers={},
                body={},
                cancel=mid_cancel,
                local_free_when_complete=True,
            )
            assert res_c.status == "cancelled"
            assert res_c.usage_known is False
            assert res_c.cost_micros is None
    finally:
        timer.cancel()


def test_providers_invoke_records_partial_and_blocks_reinvoke():
    def handle_truncate(h: BaseHTTPRequestHandler, _body: dict):
        h.send_response(200)
        h.send_header("Content-Type", "text/event-stream")
        h.send_header("X-Request-Id", "trunc-req-1")
        h.end_headers()
        h.wfile.write(b'data: {"choices":[{"delta":{"content":"truncated"}}]}\n\n')
        h.wfile.flush()

    with mock_http_server(handle_truncate) as (url, _hits):
        port = url.split(":")[2].split("/")[0]
        p = domain.new_project({"title": "Gate", "question": "Q"})
        providers.configure(
            p,
            {
                "role": "主研",
                "provider": "Ollama",
                "model": "mock",
                "port": port,
                "currency": "CNY",
                "budget": 1_000_000,
            },
        )
        call, preview = providers.reserve(
            p,
            {
                "role": "主研",
                "provider": "Ollama",
                "refs": [],
                "preview": providers.PROBE,
                "consent": True,
                "limit": 0,
            },
            probe=True,
        )
        with pytest.raises(transport.TransportError):
            providers.invoke(call, preview)
        assert call["state"] == "failed"
        assert call["completion"] == "partial"
        assert call["usageKnown"] is False
        assert call["cost"] is None
        assert call["requestId"] == "trunc-req-1"
        # Next reserve MUST be blocked until manual reconciliation
        with pytest.raises(ValueError, match="上次费用未知"):
            providers.reserve(
                p,
                {
                    "role": "主研",
                    "provider": "Ollama",
                    "refs": [],
                    "preview": providers.PROBE,
                    "consent": True,
                    "limit": 0,
                },
                probe=True,
            )


def test_qwen_dashscope_catalog_and_missing_key_rejected(monkeypatch):
    url, proto, env_name = providers.CATALOG["Qwen"]
    assert url == "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
    assert proto == "chat"
    assert env_name == "DASHSCOPE_API_KEY"

    monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)
    p = domain.new_project({"title": "Qwen Gate", "question": "Q"})
    providers.configure(
        p,
        {
            "role": "主研",
            "provider": "Qwen",
            "model": "qwen-plus",
            "currency": "CNY",
            "budget": 1_000_000,
        },
    )
    with pytest.raises(ValueError, match="未设置供应商环境变量"):
        providers.reserve(
            p,
            {
                "role": "主研",
                "provider": "Qwen",
                "refs": [],
                "preview": providers.PROBE,
                "consent": True,
                "limit": 100_000,
            },
            probe=True,
        )


def test_qwen_dashscope_loopback_bearer_usage_unknown_cost_and_redaction(monkeypatch):
    fake_key = "sk-" + "Q9w8E7r6" * 4
    seen = {}

    def handle(h: BaseHTTPRequestHandler, body: dict):
        seen["auth"] = h.headers.get("Authorization")
        seen["stream_options"] = body.get("stream_options")
        if body.get("model") == "qwen-auth-fail":
            h.send_response(401)
            h.send_header("X-Request-Id", "qwen-err-401")
            h.end_headers()
            h.wfile.write(f'{{"error":"invalid {fake_key}"}}'.encode())
            return
        h.send_response(200)
        h.send_header("Content-Type", "text/event-stream; charset=utf-8")
        h.send_header("X-Request-Id", "qwen-ok-001")
        h.end_headers()
        raw = (
            b'data: {"choices":[{"delta":{"content":"OK"}}]}\n\n'
            b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
            b'data: {"choices":[],"usage":{"prompt_tokens":10,"completion_tokens":1}}\n\n'
            b"data: [DONE]\n\n"
        )
        h.wfile.write(raw)
        h.wfile.flush()

    monkeypatch.setenv("DASHSCOPE_API_KEY", fake_key)
    with mock_http_server(handle) as (url, _hits):
        monkeypatch.setitem(providers.CATALOG, "Qwen", (url, "chat", "DASHSCOPE_API_KEY"))
        p = domain.new_project({"title": "Qwen Loopback", "question": "Q"})
        providers.configure(
            p,
            {
                "role": "主研",
                "provider": "Qwen",
                "model": "qwen-plus",
                "currency": "CNY",
                "budget": 1_000_000,
            },
        )
        call, preview = providers.reserve(
            p,
            {
                "role": "主研",
                "provider": "Qwen",
                "refs": [],
                "preview": providers.PROBE,
                "consent": True,
                "limit": 100_000,
            },
            probe=True,
        )
        reply = providers.invoke(call, preview)
        assert reply["text"] == "OK"
        assert seen["auth"] == f"Bearer {fake_key}"
        assert seen["stream_options"] == {"include_usage": True}
        assert call["state"] == "returned"
        assert call["requestId"] == "qwen-ok-001"
        assert call["streamed"] is True
        assert call["usageKnown"] is True
        assert call["cost"] is None  # Cloud cost MUST stay unknown until manual billing settle
        assert fake_key not in json.dumps(call, ensure_ascii=False)

        # HTTP 401 must never echo API key in exception or call record
        bad_call = {**call, "model": "qwen-auth-fail", "cost": None}
        with pytest.raises(transport.TransportError) as err_info:
            providers.invoke(bad_call, preview)
        assert err_info.value.kind == "auth"
        assert fake_key not in str(err_info.value)
        assert fake_key not in json.dumps(bad_call, ensure_ascii=False)


def test_dashscope_reasoning_content_body_id_fallback_and_finish_reason_preserved(monkeypatch):
    """Mirror live Bailian deepseek-v4.1-flash-1214 SSE shape without external calls."""
    fake_key = "sk-ws-" + "A1b2C3d4" * 4

    def handle(h: BaseHTTPRequestHandler, body: dict):
        h.send_response(200)
        h.send_header("Content-Type", "text/event-stream; charset=utf-8")
        # Intentionally omit X-Request-Id header to verify SSE JSON `id` fallback.
        h.end_headers()
        raw = (
            b'data: {"id":"chatcmpl-bailian-body-id","choices":[{"delta":{"reasoning_content":"INTERNAL_THOUGHT_MUST_NOT_LEAK"}}]}\n\n'
            b'data: {"id":"chatcmpl-bailian-body-id","choices":[{"delta":{"content":"Literal answer [[a1b2c3d4e5f60708]]."}}]}\n\n'
            b'data: {"id":"chatcmpl-bailian-body-id","choices":[{"delta":{},"finish_reason":"length"}]}\n\n'
            b'data: {"id":"chatcmpl-bailian-body-id","choices":[],"usage":{"prompt_tokens":325,"completion_tokens":540}}\n\n'
            b"data: [DONE]\n\n"
        )
        for chunk in split_bytes(raw, 11):
            h.wfile.write(chunk)
            h.wfile.flush()

    monkeypatch.setenv("DASHSCOPE_API_KEY", fake_key)
    with mock_http_server(handle) as (url, _hits):
        monkeypatch.setitem(providers.CATALOG, "Qwen", (url, "chat", "DASHSCOPE_API_KEY"))
        p = domain.new_project({"title": "Bailian Wire Shape", "question": "Q"})
        providers.configure(
            p,
            {
                "role": "主研",
                "provider": "Qwen",
                "model": "deepseek-v4.1-flash-1214",
                "currency": "CNY",
                "budget": 1_000_000,
            },
        )
        call, preview = providers.reserve(
            p,
            {
                "role": "主研",
                "provider": "Qwen",
                "refs": [],
                "preview": providers.PROBE,
                "consent": True,
                "limit": 100_000,
            },
            probe=True,
        )
        reply = providers.invoke(call, preview)
        assert "INTERNAL_THOUGHT_MUST_NOT_LEAK" not in reply["text"]
        assert reply["text"] == "Literal answer [[a1b2c3d4e5f60708]]."
        assert call["requestId"] == "chatcmpl-bailian-body-id"
        assert call["finishReason"] == "length"
        assert call["input"] == 325
        assert call["output"] == 540
        assert call["usageKnown"] is True
        assert call["cost"] is None


