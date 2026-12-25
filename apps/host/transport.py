"""Typed streaming and non-streaming protocol transport (offline-testable).

Normalizes OpenAI-compatible Chat Completions (`chat`), OpenAI Responses
(`responses`), Anthropic Messages (`messages`), and Gemini (`gemini`) into a
single typed semantic event stream matching `crates/model-gateway/src/protocol.rs`.

Safety invariants:
- No redirects, no environment proxies, no retries, no unauthorized fallbacks.
- Unsupported capabilities and unauthorized tool names fail closed.
- Model-proposed tool calls are returned as read-only ToolProposal records;
  this module NEVER executes tools or side effects.
- Truncated streams, cancellations, errors, and missing token usage ALWAYS leave
  `usage_known=False` and `cost_micros=None` (never pretend free).
"""

from __future__ import annotations

import codecs
import json
import threading
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any

import httpx

from scriptorium.plugin.security import has_credentials


@dataclass(frozen=True)
class Provenance:
    provider: str
    protocol: str
    model: str
    endpoint: str
    request_id: str | None = None
    streamed: bool = False
    synthetic: bool = False


@dataclass(frozen=True)
class TextDelta:
    text: str


@dataclass(frozen=True)
class ToolCallDelta:
    index: int
    arguments_delta: str
    id: str | None = None
    name: str | None = None


@dataclass(frozen=True)
class ToolCallComplete:
    id: str
    name: str
    arguments_json: str


@dataclass(frozen=True)
class UsageEvent:
    input_tokens: int | None
    output_tokens: int | None
    known: bool


@dataclass(frozen=True)
class FinishEvent:
    reason: str


@dataclass(frozen=True)
class ErrorEvent:
    kind: str
    message: str
    status_code: int | None = None
    retry_after_secs: int | None = None


SemanticEvent = (
    Provenance
    | TextDelta
    | ToolCallDelta
    | ToolCallComplete
    | UsageEvent
    | FinishEvent
    | ErrorEvent
)


@dataclass(frozen=True)
class ToolProposal:
    id: str
    name: str
    arguments_json: str


@dataclass(frozen=True)
class NormalizedResult:
    status: str  # "complete" | "partial" | "cancelled" | "failed"
    text: str
    tool_proposals: tuple[ToolProposal, ...]
    input_tokens: int | None
    output_tokens: int | None
    usage_known: bool
    cost_micros: int | None
    finish_reason: str | None
    error_kind: str | None
    provenance: Provenance | None
    events: tuple[SemanticEvent, ...] = field(default_factory=tuple)


class TransportError(ValueError):
    """Redacted transport/protocol failure carrying partial-state metadata."""

    def __init__(
        self,
        kind: str,
        message: str,
        *,
        status_code: int | None = None,
        retry_after_secs: int | None = None,
        request_id: str | None = None,
        partial_text: str = "",
        usage_known: bool = False,
        completion: str = "failed",
    ):
        super().__init__(message)
        self.kind = kind
        self.status_code = status_code
        self.retry_after_secs = retry_after_secs
        self.request_id = request_id
        self.partial_text = partial_text
        self.usage_known = usage_known
        self.completion = completion


@dataclass(frozen=True)
class SSEFrame:
    event: str
    data: str


class SSEFrameDecoder:
    """Byte-incremental UTF-8 Server-Sent Events decoder."""

    def __init__(self) -> None:
        self._utf8 = codecs.getincrementaldecoder("utf-8")("replace")
        self._buf = ""
        self._event = ""
        self._data: list[str] = []

    def _emit_line(self, line: str) -> SSEFrame | None:
        if line == "":
            if not self._data and not self._event:
                return None
            frame = SSEFrame(event=self._event or "message", data="\n".join(self._data))
            self._event = ""
            self._data = []
            return frame
        if line.startswith(":"):
            return None
        field_name, sep, value = line.partition(":")
        if not sep:
            value = ""
        elif value.startswith(" "):
            value = value[1:]
        if field_name == "event":
            self._event = value
        elif field_name == "data":
            self._data.append(value)
        return None

    def feed(self, chunk: bytes) -> list[SSEFrame]:
        text = self._utf8.decode(chunk, final=False)
        return self._consume(text)

    def finish(self) -> list[SSEFrame]:
        frames = self._consume(self._utf8.decode(b"", final=True))
        if self._buf:
            frame = self._emit_line(self._buf.rstrip("\r"))
            self._buf = ""
            if frame:
                frames.append(frame)
        tail = self._emit_line("")
        if tail:
            frames.append(tail)
        return frames

    def _consume(self, text: str) -> list[SSEFrame]:
        self._buf += text
        frames: list[SSEFrame] = []
        while "\n" in self._buf:
            raw_line, self._buf = self._buf.split("\n", 1)
            frame = self._emit_line(raw_line.rstrip("\r"))
            if frame:
                frames.append(frame)
        return frames


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value >= 0:
        return value
    return None


def _parse_json(raw: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise TransportError("protocol", "Malformed JSON frame in model response") from exc
    if not isinstance(parsed, dict):
        raise TransportError("protocol", "Expected JSON object in model response")
    return parsed


def _parse_usage_chat(usage: Any) -> UsageEvent | None:
    if not isinstance(usage, dict):
        return None
    inp = _as_int(usage.get("prompt_tokens", usage.get("input_tokens")))
    out = _as_int(usage.get("completion_tokens", usage.get("output_tokens")))
    return UsageEvent(inp, out, inp is not None and out is not None)


def parse_chat_sse(frame: SSEFrame) -> list[SemanticEvent]:
    if frame.data.strip() == "[DONE]":
        return [FinishEvent(reason="done")]
    if not frame.data.strip():
        return []
    data = _parse_json(frame.data)
    events: list[SemanticEvent] = []
    if isinstance(data.get("error"), dict):
        events.append(ErrorEvent(kind="provider_error", message="Provider returned stream error"))
        return events
    for choice in data.get("choices") or []:
        if not isinstance(choice, dict):
            continue
        delta = choice.get("delta") or {}
        if isinstance(delta.get("content"), str) and delta["content"]:
            events.append(TextDelta(delta["content"]))
        for tc in delta.get("tool_calls") or []:
            if not isinstance(tc, dict):
                continue
            fn = tc.get("function") or {}
            events.append(
                ToolCallDelta(
                    index=int(tc.get("index", 0)),
                    id=tc.get("id") if isinstance(tc.get("id"), str) else None,
                    name=fn.get("name") if isinstance(fn.get("name"), str) else None,
                    arguments_delta=(
                        fn["arguments"] if isinstance(fn.get("arguments"), str) else ""
                    ),
                )
            )
        reason = choice.get("finish_reason")
        if isinstance(reason, str) and reason:
            events.append(FinishEvent(reason=reason))
    usage = _parse_usage_chat(data.get("usage"))
    if usage is not None:
        events.append(usage)
    return events


def parse_chat_json(data: dict[str, Any]) -> tuple[str | None, list[SemanticEvent]]:
    req_id = data.get("id") if isinstance(data.get("id"), str) else None
    events: list[SemanticEvent] = []
    choices = data.get("choices") or []
    if choices and isinstance(choices[0], dict):
        msg = choices[0].get("message") or {}
        if isinstance(msg.get("content"), str) and msg["content"]:
            events.append(TextDelta(msg["content"]))
        for idx, tc in enumerate(msg.get("tool_calls") or []):
            if not isinstance(tc, dict):
                continue
            fn = tc.get("function") or {}
            events.append(
                ToolCallComplete(
                    id=str(tc.get("id") or f"call-{idx}"),
                    name=str(fn.get("name") or ""),
                    arguments_json=(
                        fn["arguments"]
                        if isinstance(fn.get("arguments"), str)
                        else json.dumps(fn.get("arguments") or {}, ensure_ascii=False)
                    ),
                )
            )
        reason = choices[0].get("finish_reason")
        events.append(FinishEvent(reason=reason if isinstance(reason, str) and reason else "stop"))
    usage = _parse_usage_chat(data.get("usage"))
    if usage is not None:
        events.append(usage)
    return req_id, events


def parse_responses_sse(frame: SSEFrame) -> list[SemanticEvent]:
    if not frame.data.strip() or frame.data.strip() == "[DONE]":
        return []
    data = _parse_json(frame.data)
    kind = frame.event if frame.event != "message" else str(data.get("type") or "")
    events: list[SemanticEvent] = []
    if kind == "response.output_text.delta":
        delta = data.get("delta")
        if isinstance(delta, str) and delta:
            events.append(TextDelta(delta))
    elif kind == "response.output_item.added":
        item = data.get("item") or {}
        if item.get("type") == "function_call":
            events.append(
                ToolCallDelta(
                    index=int(data.get("output_index", 0)),
                    id=str(item.get("call_id") or item.get("id") or ""),
                    name=item.get("name") if isinstance(item.get("name"), str) else None,
                    arguments_delta="",
                )
            )
    elif kind == "response.function_call_arguments.delta":
        delta = data.get("delta")
        if isinstance(delta, str):
            events.append(
                ToolCallDelta(
                    index=int(data.get("output_index", 0)),
                    arguments_delta=delta,
                )
            )
    elif kind == "response.output_item.done":
        item = data.get("item") or {}
        if item.get("type") == "function_call":
            events.append(
                ToolCallComplete(
                    id=str(item.get("call_id") or item.get("id") or ""),
                    name=str(item.get("name") or ""),
                    arguments_json=str(item.get("arguments") or "{}"),
                )
            )
    elif kind == "response.completed":
        resp = data.get("response") or {}
        usage = _parse_usage_chat(resp.get("usage"))
        if usage is not None:
            events.append(usage)
        events.append(FinishEvent(reason=str(resp.get("status") or "completed")))
    elif kind in ("response.failed", "error"):
        events.append(ErrorEvent(kind="provider_error", message="Provider returned stream error"))
    return events


def parse_responses_json(data: dict[str, Any]) -> tuple[str | None, list[SemanticEvent]]:
    req_id = data.get("id") if isinstance(data.get("id"), str) else None
    events: list[SemanticEvent] = []
    for item in data.get("output") or []:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "function_call":
            events.append(
                ToolCallComplete(
                    id=str(item.get("call_id") or item.get("id") or ""),
                    name=str(item.get("name") or ""),
                    arguments_json=str(item.get("arguments") or "{}"),
                )
            )
            continue
        for part in item.get("content") or []:
            if (
                isinstance(part, dict)
                and part.get("type") == "output_text"
                and isinstance(part.get("text"), str)
                and part["text"]
            ):
                events.append(TextDelta(part["text"]))
    usage = _parse_usage_chat(data.get("usage"))
    if usage is not None:
        events.append(usage)
    events.append(FinishEvent(reason=str(data.get("status") or "completed")))
    return req_id, events


def parse_messages_sse(frame: SSEFrame) -> list[SemanticEvent]:
    if not frame.data.strip():
        return []
    data = _parse_json(frame.data)
    kind = frame.event if frame.event != "message" else str(data.get("type") or "")
    events: list[SemanticEvent] = []
    if kind == "message_start":
        msg = data.get("message") or {}
        usage = msg.get("usage")
        if isinstance(usage, dict):
            inp = _as_int(usage.get("input_tokens"))
            events.append(UsageEvent(inp, None, False))
    elif kind == "content_block_start":
        block = data.get("content_block") or {}
        if block.get("type") == "tool_use":
            events.append(
                ToolCallDelta(
                    index=int(data.get("index", 0)),
                    id=str(block.get("id") or ""),
                    name=block.get("name") if isinstance(block.get("name"), str) else None,
                    arguments_delta="",
                )
            )
        elif block.get("type") == "text" and isinstance(block.get("text"), str) and block["text"]:
            events.append(TextDelta(block["text"]))
    elif kind == "content_block_delta":
        delta = data.get("delta") or {}
        if delta.get("type") == "text_delta" and isinstance(delta.get("text"), str):
            events.append(TextDelta(delta["text"]))
        elif delta.get("type") == "input_json_delta" and isinstance(
            delta.get("partial_json"), str
        ):
            events.append(
                ToolCallDelta(
                    index=int(data.get("index", 0)),
                    arguments_delta=delta["partial_json"],
                )
            )
    elif kind == "message_delta":
        delta = data.get("delta") or {}
        usage = data.get("usage")
        if isinstance(usage, dict):
            out = _as_int(usage.get("output_tokens"))
            events.append(UsageEvent(None, out, out is not None))
        reason = delta.get("stop_reason")
        if isinstance(reason, str) and reason:
            events.append(FinishEvent(reason=reason))
    elif kind == "message_stop":
        events.append(FinishEvent(reason="message_stop"))
    elif kind == "error":
        events.append(ErrorEvent(kind="provider_error", message="Provider returned stream error"))
    return events


def parse_messages_json(data: dict[str, Any]) -> tuple[str | None, list[SemanticEvent]]:
    req_id = data.get("id") if isinstance(data.get("id"), str) else None
    events: list[SemanticEvent] = []
    for part in data.get("content") or []:
        if not isinstance(part, dict):
            continue
        if part.get("type") == "text" and isinstance(part.get("text"), str) and part["text"]:
            events.append(TextDelta(part["text"]))
        elif part.get("type") == "tool_use":
            events.append(
                ToolCallComplete(
                    id=str(part.get("id") or ""),
                    name=str(part.get("name") or ""),
                    arguments_json=json.dumps(part.get("input") or {}, ensure_ascii=False),
                )
            )
    usage = data.get("usage")
    if isinstance(usage, dict):
        inp = _as_int(usage.get("input_tokens"))
        out = _as_int(usage.get("output_tokens"))
        events.append(UsageEvent(inp, out, inp is not None and out is not None))
    reason = data.get("stop_reason")
    events.append(FinishEvent(reason=reason if isinstance(reason, str) and reason else "end_turn"))
    return req_id, events


def parse_gemini_payload(data: dict[str, Any]) -> tuple[str | None, list[SemanticEvent]]:
    req_id = data.get("responseId") if isinstance(data.get("responseId"), str) else None
    events: list[SemanticEvent] = []
    if isinstance(data.get("error"), dict):
        events.append(ErrorEvent(kind="provider_error", message="Provider returned stream error"))
        return req_id, events
    for cand in data.get("candidates") or []:
        if not isinstance(cand, dict):
            continue
        content = cand.get("content") or {}
        for idx, part in enumerate(content.get("parts") or []):
            if not isinstance(part, dict) or part.get("thought"):
                continue
            if isinstance(part.get("text"), str) and part["text"]:
                events.append(TextDelta(part["text"]))
            fn = part.get("functionCall")
            if isinstance(fn, dict):
                events.append(
                    ToolCallComplete(
                        id=str(fn.get("id") or f"gemini-call-{idx}"),
                        name=str(fn.get("name") or ""),
                        arguments_json=json.dumps(fn.get("args") or {}, ensure_ascii=False),
                    )
                )
        reason = cand.get("finishReason")
        if isinstance(reason, str) and reason:
            events.append(FinishEvent(reason=reason))
    usage = data.get("usageMetadata")
    if isinstance(usage, dict):
        inp = _as_int(usage.get("promptTokenCount"))
        out = _as_int(usage.get("candidatesTokenCount"))
        events.append(UsageEvent(inp, out, inp is not None and out is not None))
    return req_id, events


def parse_gemini_sse(frame: SSEFrame) -> list[SemanticEvent]:
    if not frame.data.strip() or frame.data.strip() == "[DONE]":
        return []
    _, events = parse_gemini_payload(_parse_json(frame.data))
    return events


SSE_PARSERS = {
    "chat": parse_chat_sse,
    "responses": parse_responses_sse,
    "messages": parse_messages_sse,
    "gemini": parse_gemini_sse,
}
JSON_PARSERS = {
    "chat": parse_chat_json,
    "responses": parse_responses_json,
    "messages": parse_messages_json,
    "gemini": parse_gemini_payload,
}


def decode_sse_chunks(
    protocol: str, chunks: Iterable[bytes], *, cancel: threading.Event | None = None
) -> Iterator[SemanticEvent]:
    parser = SSE_PARSERS[protocol]
    decoder = SSEFrameDecoder()
    for chunk in chunks:
        if cancel is not None and cancel.is_set():
            yield ErrorEvent(kind="cancelled", message="Request cancelled")
            return
        for frame in decoder.feed(chunk):
            yield from parser(frame)
    for frame in decoder.finish():
        yield from parser(frame)


class EventReducer:
    """Fail-closed semantic event reducer mirroring Rust `StreamAccumulator`."""

    def __init__(
        self,
        *,
        allowed_tools: Iterable[str] = (),
        local_free_when_complete: bool = False,
        provenance: Provenance | None = None,
        on_event: Callable[[SemanticEvent], None] | None = None,
    ) -> None:
        self.allowed_tools = frozenset(allowed_tools)
        self.local_free_when_complete = local_free_when_complete
        self.provenance = provenance
        self._on_event = on_event
        self._text: list[str] = []
        self._pending: dict[int, dict[str, str]] = {}
        self._completed: list[ToolProposal] = []
        self._seen_complete_ids: set[str] = set()
        self._input_tokens: int | None = None
        self._output_tokens: int | None = None
        self._usage_known = False
        self._finish_reason: str | None = None
        self._error_kind: str | None = None
        self._error_message: str | None = None
        self._cancelled = False
        self._events: list[SemanticEvent] = []
        if provenance is not None:
            self._events.append(provenance)

    def push(self, event: SemanticEvent) -> None:
        self._events.append(event)
        if self._on_event is not None:
            self._on_event(event)
        if isinstance(event, Provenance):
            self.provenance = event
        elif isinstance(event, TextDelta):
            self._text.append(event.text)
        elif isinstance(event, ToolCallDelta):
            if event.name and event.name not in self.allowed_tools:
                self._error_kind = "unauthorized_tool"
                self._error_message = "Model requested an unauthorized tool"
                return
            slot = self._pending.setdefault(event.index, {"id": "", "name": "", "args": ""})
            if event.id:
                slot["id"] = event.id
            if event.name:
                slot["name"] = event.name
            slot["args"] += event.arguments_delta
        elif isinstance(event, ToolCallComplete):
            if not event.name or event.name not in self.allowed_tools:
                self._error_kind = "unauthorized_tool"
                self._error_message = "Model requested an unauthorized tool"
                return
            key = event.id or f"{event.name}:{len(self._completed)}"
            if key not in self._seen_complete_ids:
                self._seen_complete_ids.add(key)
                self._completed.append(
                    ToolProposal(id=event.id, name=event.name, arguments_json=event.arguments_json)
                )
        elif isinstance(event, UsageEvent):
            if event.input_tokens is not None:
                self._input_tokens = event.input_tokens
            if event.output_tokens is not None:
                self._output_tokens = event.output_tokens
            self._usage_known = (
                event.known and self._input_tokens is not None and self._output_tokens is not None
            )
        elif isinstance(event, FinishEvent):
            if event.reason != "done" or self._finish_reason is None:
                self._finish_reason = event.reason
        elif isinstance(event, ErrorEvent):
            if event.kind == "cancelled":
                self._cancelled = True
            self._error_kind = event.kind
            self._error_message = event.message

    def set_request_id(self, request_id: str) -> None:
        if not request_id or self.provenance is None or self.provenance.request_id:
            return
        updated = Provenance(
            provider=self.provenance.provider,
            protocol=self.provenance.protocol,
            model=self.provenance.model,
            endpoint=self.provenance.endpoint,
            request_id=request_id,
            streamed=self.provenance.streamed,
            synthetic=self.provenance.synthetic,
        )
        self.provenance = updated
        if self._events and isinstance(self._events[0], Provenance):
            self._events[0] = updated

    def finalize(self) -> NormalizedResult:
        text = "".join(self._text)
        for slot in self._pending.values():
            name = slot["name"]
            if not name:
                continue
            if name not in self.allowed_tools:
                self._error_kind = "unauthorized_tool"
                self._error_message = "Model requested an unauthorized tool"
                break
            key = slot["id"] or f"{name}:{len(self._completed)}"
            if key not in self._seen_complete_ids:
                self._seen_complete_ids.add(key)
                self._completed.append(
                    ToolProposal(id=slot["id"], name=name, arguments_json=slot["args"])
                )

        if self._error_kind is None:
            for proposal in self._completed:
                if has_credentials(proposal.arguments_json):
                    self._error_kind = "credential_leak"
                    self._error_message = "Potential credential detected in tool proposal"
                    break
            if self._error_kind is None and has_credentials(text):
                self._error_kind = "credential_leak"
                self._error_message = "Potential credential detected in model response"

        if self._cancelled:
            status = "cancelled"
        elif self._error_kind is not None:
            status = "failed"
        elif self._finish_reason is None:
            status = "partial"
            self._error_kind = "truncated"
            self._error_message = "Stream ended before terminal completion marker"
        else:
            status = "complete"

        usage_known = (
            status == "complete"
            and self._usage_known
            and self._input_tokens is not None
            and self._output_tokens is not None
        )
        cost_micros = (
            0
            if (self.local_free_when_complete and status == "complete" and usage_known)
            else None
        )
        return NormalizedResult(
            status=status,
            text="" if self._error_kind == "credential_leak" else text,
            tool_proposals=tuple(self._completed) if status == "complete" else (),
            input_tokens=self._input_tokens,
            output_tokens=self._output_tokens,
            usage_known=usage_known,
            cost_micros=cost_micros,
            finish_reason=self._finish_reason,
            error_kind=self._error_kind,
            provenance=self.provenance,
            events=tuple(self._events),
        )


def _classify_status(code: int, headers: httpx.Headers) -> tuple[str, str, int | None]:
    retry_raw = headers.get("retry-after", "").strip()
    retry_after = int(retry_raw) if retry_raw.isdigit() else None
    if code in (401, 403):
        return "auth", f"Provider rejected credentials (HTTP {code})", None
    if code == 429:
        return "rate_limit", "Provider rate limit reached (HTTP 429)", retry_after
    if 300 <= code < 400:
        return "transport", f"Redirect refused by policy (HTTP {code})", None
    return "provider_error", f"Provider request failed (HTTP {code})", retry_after


def execute_http(
    *,
    provider: str,
    protocol: str,
    model: str,
    url: str,
    headers: dict[str, str],
    body: dict[str, Any],
    declared_capabilities: Iterable[str] = ("text", "streaming"),
    required_capabilities: Iterable[str] = ("text",),
    allowed_tools: Iterable[str] = (),
    stream: bool = True,
    local_free_when_complete: bool = False,
    cancel: threading.Event | None = None,
    timeout: float = 90.0,
    on_event: Callable[[SemanticEvent], None] | None = None,
) -> NormalizedResult:
    """Execute one HTTP request with strict policy guards and no automatic retry."""
    if protocol not in SSE_PARSERS:
        raise TransportError("unsupported_capability", f"Unsupported protocol: {protocol}")

    declared = set(declared_capabilities)
    required = set(required_capabilities)
    if stream:
        required.add("streaming")
    if allowed_tools:
        required.add("tools")
    missing = required - declared
    if missing:
        raise TransportError(
            "unsupported_capability",
            "Missing required capabilities: " + ", ".join(sorted(missing)),
        )

    if cancel is not None and cancel.is_set():
        raise TransportError("cancelled", "Request cancelled before send", completion="cancelled")

    req_url = url
    req_body = dict(body)
    if stream:
        if protocol == "chat":
            req_body["stream"] = True
            req_body.setdefault("stream_options", {"include_usage": True})
        elif protocol in ("responses", "messages"):
            req_body["stream"] = True
        elif protocol == "gemini" and req_url.endswith(":generateContent"):
            req_url = req_url.removesuffix(":generateContent") + ":streamGenerateContent?alt=sse"

    req_id: str | None = None
    reducer = EventReducer(
        allowed_tools=allowed_tools,
        local_free_when_complete=local_free_when_complete,
        on_event=on_event,
    )

    try:
        with httpx.Client(follow_redirects=False, trust_env=False, timeout=timeout) as client:
            if stream:
                with client.stream("POST", req_url, json=req_body, headers=headers) as res:
                    req_id = res.headers.get("x-request-id") or res.headers.get("request-id")
                    if res.status_code >= 300:
                        kind, msg, retry_after = _classify_status(res.status_code, res.headers)
                        raise TransportError(
                            kind,
                            msg,
                            status_code=res.status_code,
                            retry_after_secs=retry_after,
                            request_id=req_id,
                        )
                    ctype = res.headers.get("content-type", "").lower()
                    if "text/event-stream" in ctype:
                        prov = Provenance(
                            provider=provider,
                            protocol=protocol,
                            model=model,
                            endpoint=req_url,
                            request_id=req_id,
                            streamed=True,
                        )
                        reducer.push(prov)
                        parser = SSE_PARSERS[protocol]
                        decoder = SSEFrameDecoder()
                        for chunk in res.iter_bytes():
                            if cancel is not None and cancel.is_set():
                                reducer.push(ErrorEvent(kind="cancelled", message="Request cancelled"))
                                break
                            for frame in decoder.feed(chunk):
                                if not req_id and frame.data.strip() not in ("", "[DONE]"):
                                    try:
                                        maybe_obj = json.loads(frame.data)
                                    except json.JSONDecodeError:
                                        maybe_obj = None
                                    if isinstance(maybe_obj, dict) and isinstance(
                                        maybe_obj.get("id"), str
                                    ) and maybe_obj["id"]:
                                        req_id = maybe_obj["id"]
                                        reducer.set_request_id(req_id)
                                for event in parser(frame):
                                    reducer.push(event)
                                    if reducer._error_kind is not None:
                                        break
                                if reducer._error_kind is not None:
                                    break
                            if reducer._error_kind is not None:
                                break
                        if reducer._error_kind is None:
                            for frame in decoder.finish():
                                if not req_id and frame.data.strip() not in ("", "[DONE]"):
                                    try:
                                        maybe_obj = json.loads(frame.data)
                                    except json.JSONDecodeError:
                                        maybe_obj = None
                                    if isinstance(maybe_obj, dict) and isinstance(
                                        maybe_obj.get("id"), str
                                    ) and maybe_obj["id"]:
                                        req_id = maybe_obj["id"]
                                        reducer.set_request_id(req_id)
                                for event in parser(frame):
                                    reducer.push(event)
                                    if reducer._error_kind is not None:
                                        break
                                if reducer._error_kind is not None:
                                    break
                    else:
                        raw = res.read()
                        if cancel is not None and cancel.is_set():
                            raise TransportError(
                                "cancelled",
                                "Request cancelled during read",
                                request_id=req_id,
                                completion="cancelled",
                            )
                        data = _parse_json(raw.decode("utf-8", "replace"))
                        body_id, events = JSON_PARSERS[protocol](data)
                        prov = Provenance(
                            provider=provider,
                            protocol=protocol,
                            model=model,
                            endpoint=req_url,
                            request_id=req_id or body_id,
                            streamed=False,
                        )
                        reducer.push(prov)
                        for event in events:
                            reducer.push(event)
            else:
                res = client.post(req_url, json=req_body, headers=headers)
                req_id = res.headers.get("x-request-id") or res.headers.get("request-id")
                if res.status_code >= 300:
                    kind, msg, retry_after = _classify_status(res.status_code, res.headers)
                    raise TransportError(
                        kind,
                        msg,
                        status_code=res.status_code,
                        retry_after_secs=retry_after,
                        request_id=req_id,
                    )
                data = _parse_json(res.text)
                body_id, events = JSON_PARSERS[protocol](data)
                prov = Provenance(
                    provider=provider,
                    protocol=protocol,
                    model=model,
                    endpoint=req_url,
                    request_id=req_id or body_id,
                    streamed=False,
                )
                reducer.push(prov)
                for event in events:
                    reducer.push(event)
    except TransportError:
        raise
    except httpx.TimeoutException as exc:
        raise TransportError(
            "timeout",
            "Provider request timed out",
            request_id=req_id,
            partial_text="".join(reducer._text),
        ) from exc
    except httpx.HTTPError as exc:
        raise TransportError(
            "transport",
            "Provider transport failed",
            request_id=req_id,
            partial_text="".join(reducer._text),
            completion="partial" if reducer._text else "failed",
        ) from exc

    return reducer.finalize()
