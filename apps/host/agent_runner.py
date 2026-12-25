"""Unified multi-agent runner layer with native streaming tool loop and Misaka adapter hook.

Safety invariants:
- Reuses `apps/host/transport.py` (no redirects, no env proxies, credential redaction).
- Every tool execution goes through the explicit `ToolSpec` allowlist passed by the caller.
- Transient failures retry with bounded exponential backoff; optional fallback model switches once.
- Exposes `MisakaAgentRunner` implementing the exact same contract when `misaka` is installed.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from scriptorium.plugin.security import has_credentials

from . import providers, transport

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)
_INLINE_TOOL_RE = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.DOTALL | re.IGNORECASE)
_TRAILING_COMMA_RE = re.compile(r",\s*([}\]])")


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[[dict[str, Any]], dict[str, Any]]

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


@dataclass(frozen=True)
class AgentTask:
    agent_id: str
    role: str
    system_prompt: str
    user_prompt: str
    provider: str
    model: str
    url: str | None = None
    fallback_provider: str | None = None
    fallback_model: str | None = None
    fallback_url: str | None = None
    max_tokens: int = 8192
    max_tool_turns: int = 6
    max_retries: int = 2
    timeout: float = 180.0
    use_tools: bool = True
    temperature: float | None = None


@dataclass(frozen=True)
class RunnerEvent:
    kind: str  # "start" | "token" | "tool_call" | "tool_result" | "retry" | "fallback" | "done" | "error"
    agent_id: str
    data: dict[str, Any]
    timestamp: float = field(default_factory=time.time)


@dataclass
class AgentResult:
    ok: bool
    text: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    input_tokens: int | None = None
    output_tokens: int | None = None
    usage_known: bool = True
    elapsed_ms: int = 0
    retries: int = 0
    provider: str = ""
    model: str = ""
    used_fallback: bool = False
    error: str | None = None
    request_ids: list[str] = field(default_factory=list)


def strip_think(text: str) -> str:
    return _THINK_RE.sub("", text or "").strip()


def extract_json_lenient(text: str) -> Any:
    """Parse JSON from model output, tolerating `<think>` blocks, fences, prose, and trailing commas."""
    cleaned = strip_think(text)
    if not cleaned:
        return None

    candidates: list[str] = [cleaned]
    for match in _FENCE_RE.finditer(cleaned):
        candidates.append(match.group(1).strip())

    # Add balanced outermost object/array spans.
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = cleaned.find(open_ch)
        end = cleaned.rfind(close_ch)
        if start != -1 and end > start:
            candidates.append(cleaned[start : end + 1])

    seen: set[str] = set()
    for raw in candidates:
        if not raw or raw in seen:
            continue
        seen.add(raw)
        for attempt in (raw, _TRAILING_COMMA_RE.sub(r"\1", raw)):
            try:
                return json.loads(attempt)
            except json.JSONDecodeError:
                continue
    return None


def _parse_inline_tool_calls(text: str, allowed_names: set[str]) -> list[tuple[str, str, dict[str, Any]]]:
    calls: list[tuple[str, str, dict[str, Any]]] = []
    for idx, match in enumerate(_INLINE_TOOL_RE.finditer(text or "")):
        obj = extract_json_lenient(match.group(1))
        if not isinstance(obj, dict):
            continue
        name = str(obj.get("name") or "").strip()
        if name not in allowed_names:
            continue
        args = obj.get("arguments")
        if isinstance(args, str):
            parsed = extract_json_lenient(args)
            args = parsed if isinstance(parsed, dict) else {}
        if not isinstance(args, dict):
            args = {}
        calls.append((f"inline-{idx}", name, args))
    return calls


def _tool_guide_text(tools: Sequence[ToolSpec]) -> str:
    if not tools:
        return ""
    lines = ["你可以使用以下只读/受控学术工具："]
    for t in tools:
        lines.append(f"- {t.name}: {t.description}")
    lines.append(
        '如需调用工具且接口未自动触发 function calling，请输出：'
        '<tool_call>{"name":"工具名","arguments":{...}}</tool_call>。'
        "收集完证据后直接给出最终回答，不要再输出 <tool_call>。"
    )
    return "\n".join(lines)


def _endpoint_for(provider: str, model: str, custom_url: str | None) -> tuple[str, str, str, dict[str, str]]:
    if provider not in providers.CATALOG:
        raise ValueError(f"Unknown provider: {provider}")
    url, proto, env_name = providers.CATALOG[provider]
    if not env_name and custom_url:
        url = custom_url
    key = os.getenv(env_name, "") if env_name else ""
    if env_name and not key:
        raise transport.TransportError(
            "auth",
            f"Missing credential environment variable: {env_name}",
        )
    headers: dict[str, str] = {}
    if proto == "messages":
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    elif proto == "gemini":
        if "/" in model or ":" in model:
            raise ValueError("Gemini requires a short model name")
        url = f"{url}{model}:generateContent"
        headers = {"x-goog-api-key": key}
    elif key:
        headers["Authorization"] = "Bearer " + key
    return url, proto, env_name, headers


def _build_body(
    proto: str,
    model: str,
    messages: list[dict[str, Any]],
    max_tokens: int,
    tools: Sequence[ToolSpec],
    native_tools: bool,
    temperature: float | None,
) -> dict[str, Any]:
    if proto == "chat":
        body: dict[str, Any] = {"model": model, "messages": messages, "max_tokens": max_tokens}
        if temperature is not None:
            body["temperature"] = temperature
        if native_tools and tools:
            body["tools"] = [t.openai_schema() for t in tools]
            body["tool_choice"] = "auto"
        return body

    # Collapse conversation into clean system + text prompt for non-chat protocols.
    sys_parts = [m["content"] for m in messages if m.get("role") == "system" and m.get("content")]
    non_sys: list[str] = []
    for m in messages:
        role = m.get("role")
        if role == "system":
            continue
        if role == "tool":
            non_sys.append(f"[Tool Result: {m.get('name', 'tool')}]\n{m.get('content', '')}")
        elif role == "assistant" and m.get("content"):
            non_sys.append(f"[Assistant]\n{m['content']}")
        elif m.get("content"):
            non_sys.append(str(m["content"]))
    combined = "\n\n".join(non_sys)
    system_text = "\n\n".join(sys_parts)

    if proto == "responses":
        body = {"model": model, "input": combined, "max_output_tokens": max_tokens, "store": False}
        if system_text:
            body["instructions"] = system_text
        return body
    if proto == "messages":
        body = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": combined}],
        }
        if system_text:
            body["system"] = system_text
        return body
    # gemini
    body = {
        "contents": [{"parts": [{"text": (system_text + "\n\n" + combined).strip()}]}],
        "generationConfig": {"maxOutputTokens": max_tokens},
    }
    return body


def _is_retryable(exc: transport.TransportError) -> bool:
    return exc.kind in ("rate_limit", "provider_error", "timeout", "transport", "truncated")


class NativeSwarmRunner:
    """Default streaming multi-turn agent runner built on `apps/host/transport.py`."""

    name = "native"

    def run(
        self,
        task: AgentTask,
        tools: Sequence[ToolSpec] = (),
        on_event: Callable[[RunnerEvent], None] | None = None,
        cancel: threading.Event | None = None,
    ) -> AgentResult:
        started = time.monotonic()

        def emit(kind: str, data: dict[str, Any]) -> None:
            if on_event is not None:
                on_event(RunnerEvent(kind=kind, agent_id=task.agent_id, data=data))

        active_tools = list(tools) if task.use_tools else []
        tool_map = {t.name: t for t in active_tools}
        allowed_names = set(tool_map)

        attempts: list[tuple[str, str, str | None, bool]] = [
            (task.provider, task.model, task.url, False)
        ]
        if task.fallback_provider and task.fallback_model:
            attempts.append(
                (task.fallback_provider, task.fallback_model, task.fallback_url, True)
            )

        emit(
            "start",
            {
                "role": task.role,
                "provider": task.provider,
                "model": task.model,
                "tools": sorted(allowed_names),
            },
        )

        last_error = ""
        total_retries = 0
        for provider, model, custom_url, is_fallback in attempts:
            if is_fallback:
                emit(
                    "fallback",
                    {
                        "fromProvider": task.provider,
                        "fromModel": task.model,
                        "toProvider": provider,
                        "toModel": model,
                        "reason": last_error,
                    },
                )
            res = self._run_with_model(
                task=task,
                provider=provider,
                model=model,
                custom_url=custom_url,
                is_fallback=is_fallback,
                active_tools=active_tools,
                tool_map=tool_map,
                allowed_names=allowed_names,
                emit=emit,
                cancel=cancel,
                started=started,
            )
            total_retries += res.retries
            res.retries = total_retries
            if res.ok or (cancel is not None and cancel.is_set()):
                return res
            last_error = res.error or "agent_failed"
            if res.error == "credential_leak":
                return res

        return AgentResult(
            ok=False,
            text="",
            elapsed_ms=round((time.monotonic() - started) * 1000),
            retries=total_retries,
            provider=task.provider,
            model=task.model,
            error=last_error or "all_attempts_failed",
        )

    def _run_with_model(
        self,
        *,
        task: AgentTask,
        provider: str,
        model: str,
        custom_url: str | None,
        is_fallback: bool,
        active_tools: list[ToolSpec],
        tool_map: dict[str, ToolSpec],
        allowed_names: set[str],
        emit: Callable[[str, dict[str, Any]], None],
        cancel: threading.Event | None,
        started: float,
    ) -> AgentResult:
        try:
            url, proto, env_name, headers = _endpoint_for(provider, model, custom_url)
        except Exception as exc:  # noqa: BLE001
            emit("error", {"message": str(exc), "provider": provider, "model": model})
            return AgentResult(
                ok=False,
                text="",
                elapsed_ms=round((time.monotonic() - started) * 1000),
                provider=provider,
                model=model,
                used_fallback=is_fallback,
                error=str(exc),
            )

        native_tools = proto == "chat" and bool(active_tools)
        sys_prompt = task.system_prompt
        if active_tools and not native_tools:
            sys_prompt = (sys_prompt + "\n\n" + _tool_guide_text(active_tools)).strip()

        messages: list[dict[str, Any]] = []
        if sys_prompt:
            messages.append({"role": "system", "content": sys_prompt})
        messages.append({"role": "user", "content": task.user_prompt})

        total_in = 0
        total_out = 0
        any_in = False
        any_out = False
        all_usage_known = True
        recorded_calls: list[dict[str, Any]] = []
        req_ids: list[str] = []
        retries_used = 0
        last_text = ""

        for turn in range(max(1, task.max_tool_turns + 1)):
            if cancel is not None and cancel.is_set():
                return AgentResult(
                    ok=False,
                    text=last_text,
                    tool_calls=recorded_calls,
                    input_tokens=total_in if any_in else None,
                    output_tokens=total_out if any_out else None,
                    usage_known=False,
                    elapsed_ms=round((time.monotonic() - started) * 1000),
                    retries=retries_used,
                    provider=provider,
                    model=model,
                    used_fallback=is_fallback,
                    error="cancelled",
                    request_ids=req_ids,
                )

            # Final turn forces synthesis without tools so agent always produces an answer.
            allow_turn_tools = bool(active_tools) and turn < task.max_tool_turns
            use_native_turn = native_tools and allow_turn_tools
            declared_caps = ("text", "streaming", "tools") if use_native_turn else ("text", "streaming")
            body = _build_body(
                proto=proto,
                model=model,
                messages=messages,
                max_tokens=task.max_tokens,
                tools=active_tools if allow_turn_tools else (),
                native_tools=use_native_turn,
                temperature=task.temperature,
            )

            norm: transport.NormalizedResult | None = None
            turn_error: str | None = None
            for attempt_idx in range(task.max_retries + 1):
                if cancel is not None and cancel.is_set():
                    turn_error = "cancelled"
                    break

                def _on_sem_event(ev: transport.SemanticEvent, _turn: int = turn) -> None:
                    if isinstance(ev, transport.TextDelta) and ev.text:
                        emit("token", {"delta": ev.text, "turn": _turn})

                try:
                    norm = transport.execute_http(
                        provider=provider,
                        protocol=proto,
                        model=model,
                        url=url,
                        headers=headers,
                        body=body,
                        declared_capabilities=declared_caps,
                        required_capabilities=("text",),
                        allowed_tools=allowed_names if use_native_turn else (),
                        stream=True,
                        local_free_when_complete=not env_name,
                        cancel=cancel,
                        timeout=task.timeout,
                        on_event=_on_sem_event,
                    )
                    if norm.status == "complete":
                        break
                    turn_error = norm.error_kind or norm.status
                    if norm.status == "cancelled" or turn_error == "credential_leak":
                        break
                    if attempt_idx < task.max_retries:
                        retries_used += 1
                        wait_s = 0.8 if attempt_idx == 0 else 2.0
                        emit(
                            "retry",
                            {"turn": turn, "attempt": attempt_idx + 1, "reason": turn_error, "wait": wait_s},
                        )
                        time.sleep(wait_s)
                except transport.TransportError as exc:
                    turn_error = exc.kind
                    if exc.kind == "cancelled":
                        break
                    # Some OpenAI-compatible proxies reject `tools` field with HTTP 400.
                    if exc.status_code == 400 and use_native_turn:
                        native_tools = False
                        use_native_turn = False
                        declared_caps = ("text", "streaming")
                        messages[0]["content"] = (
                            messages[0]["content"] + "\n\n" + _tool_guide_text(active_tools)
                        ).strip()
                        body = _build_body(
                            proto=proto,
                            model=model,
                            messages=messages,
                            max_tokens=task.max_tokens,
                            tools=(),
                            native_tools=False,
                            temperature=task.temperature,
                        )
                        emit("retry", {"turn": turn, "attempt": attempt_idx + 1, "reason": "tools_fallback_inline"})
                        continue
                    if _is_retryable(exc) and attempt_idx < task.max_retries:
                        retries_used += 1
                        wait_s = min(5.0, float(exc.retry_after_secs)) if exc.retry_after_secs else (0.8 if attempt_idx == 0 else 2.0)
                        emit(
                            "retry",
                            {"turn": turn, "attempt": attempt_idx + 1, "reason": exc.kind, "wait": wait_s},
                        )
                        time.sleep(wait_s)
                        continue
                    break

            if norm is None or norm.status != "complete":
                err = turn_error or "provider_error"
                emit("error", {"message": err, "provider": provider, "model": model, "turn": turn})
                return AgentResult(
                    ok=False,
                    text=last_text or (norm.text if norm else ""),
                    tool_calls=recorded_calls,
                    input_tokens=total_in if any_in else None,
                    output_tokens=total_out if any_out else None,
                    usage_known=False,
                    elapsed_ms=round((time.monotonic() - started) * 1000),
                    retries=retries_used,
                    provider=provider,
                    model=model,
                    used_fallback=is_fallback,
                    error=err,
                    request_ids=req_ids,
                )

            if norm.provenance and norm.provenance.request_id:
                req_ids.append(norm.provenance.request_id)
            if norm.input_tokens is not None:
                total_in += norm.input_tokens
                any_in = True
            if norm.output_tokens is not None:
                total_out += norm.output_tokens
                any_out = True
            if not norm.usage_known:
                all_usage_known = False

            if has_credentials(norm.text):
                emit("error", {"message": "credential_leak", "provider": provider, "model": model})
                return AgentResult(
                    ok=False,
                    text="",
                    tool_calls=recorded_calls,
                    elapsed_ms=round((time.monotonic() - started) * 1000),
                    retries=retries_used,
                    provider=provider,
                    model=model,
                    used_fallback=is_fallback,
                    error="credential_leak",
                    request_ids=req_ids,
                )

            clean_text = strip_think(norm.text)
            if clean_text:
                last_text = clean_text

            # Collect native tool proposals first, else inline <tool_call> tags.
            pending_calls: list[tuple[str, str, dict[str, Any]]] = []
            if allow_turn_tools and norm.tool_proposals:
                for prop in norm.tool_proposals:
                    args_obj = extract_json_lenient(prop.arguments_json)
                    pending_calls.append(
                        (
                            prop.id or f"call-{turn}-{len(pending_calls)}",
                            prop.name,
                            args_obj if isinstance(args_obj, dict) else {},
                        )
                    )
            elif allow_turn_tools and active_tools:
                pending_calls = _parse_inline_tool_calls(clean_text, allowed_names)

            if not pending_calls:
                emit(
                    "done",
                    {
                        "provider": provider,
                        "model": model,
                        "chars": len(last_text),
                        "toolCalls": len(recorded_calls),
                        "inputTokens": total_in if any_in else None,
                        "outputTokens": total_out if any_out else None,
                        "usageKnown": all_usage_known and (any_in or any_out),
                    },
                )
                return AgentResult(
                    ok=True,
                    text=last_text,
                    tool_calls=recorded_calls,
                    input_tokens=total_in if any_in else None,
                    output_tokens=total_out if any_out else None,
                    usage_known=all_usage_known and (any_in or any_out),
                    elapsed_ms=round((time.monotonic() - started) * 1000),
                    retries=retries_used,
                    provider=provider,
                    model=model,
                    used_fallback=is_fallback,
                    request_ids=req_ids,
                )

            # Execute bounded tool calls and feed results back for next turn.
            if use_native_turn and norm.tool_proposals:
                messages.append(
                    {
                        "role": "assistant",
                        "content": norm.text or "",
                        "tool_calls": [
                            {
                                "id": cid,
                                "type": "function",
                                "function": {
                                    "name": cname,
                                    "arguments": json.dumps(cargs, ensure_ascii=False),
                                },
                            }
                            for cid, cname, cargs in pending_calls
                        ],
                    }
                )
            else:
                messages.append({"role": "assistant", "content": clean_text})

            for cid, cname, cargs in pending_calls[:8]:
                emit("tool_call", {"id": cid, "name": cname, "args": cargs, "turn": turn})
                spec = tool_map.get(cname)
                if spec is None:
                    result_obj: dict[str, Any] = {"ok": False, "error": f"Unknown tool: {cname}"}
                else:
                    try:
                        result_obj = spec.handler(cargs)
                    except Exception as exc:  # noqa: BLE001
                        result_obj = {"ok": False, "error": str(exc)[:400]}
                serialized = json.dumps(result_obj, ensure_ascii=False)
                if len(serialized) > 12000:
                    serialized = serialized[:12000] + "...(truncated)"
                recorded_calls.append(
                    {"id": cid, "name": cname, "args": cargs, "ok": bool(result_obj.get("ok", True))}
                )
                emit(
                    "tool_result",
                    {
                        "id": cid,
                        "name": cname,
                        "ok": bool(result_obj.get("ok", True)),
                        "summary": str(result_obj.get("summary") or result_obj.get("error") or "")[:180],
                    },
                )
                if use_native_turn and norm.tool_proposals:
                    messages.append(
                        {"role": "tool", "tool_call_id": cid, "name": cname, "content": serialized}
                    )
                else:
                    messages.append(
                        {"role": "user", "content": f"[TOOL RESULT {cname}]\n{serialized}"}
                    )

        return AgentResult(
            ok=bool(last_text.strip()),
            text=last_text,
            tool_calls=recorded_calls,
            input_tokens=total_in if any_in else None,
            output_tokens=total_out if any_out else None,
            usage_known=all_usage_known and (any_in or any_out),
            elapsed_ms=round((time.monotonic() - started) * 1000),
            retries=retries_used,
            provider=provider,
            model=model,
            used_fallback=is_fallback,
            error=None if last_text.strip() else "max_tool_turns_without_answer",
            request_ids=req_ids,
        )


def misaka_available() -> bool:
    """Return True when the optional `misaka` agent package is importable."""
    try:
        return importlib.util.find_spec("misaka") is not None
    except (ImportError, ValueError):
        return False


class MisakaAgentRunner:
    """Optional adapter hook delegating agent loops to upstream `misaka.agent` when installed.

    Scriptorium keeps exclusive ownership of SQLite state and tools; Misaka's own
    research_store / workflow scheduler are intentionally never invoked.
    """

    name = "misaka"

    def run(
        self,
        task: AgentTask,
        tools: Sequence[ToolSpec] = (),
        on_event: Callable[[RunnerEvent], None] | None = None,
        cancel: threading.Event | None = None,
    ) -> AgentResult:
        if not misaka_available():
            raise RuntimeError(
                "misaka Python package is not installed; use NativeSwarmRunner or install Misaka-Agent."
            )
        # Future hook: when Misaka-Agent package is present, inject ToolSpec list into
        # AgentOptions.initialState.tools and wrap `transport.execute_http` as streamFn.
        return NativeSwarmRunner().run(task, tools=tools, on_event=on_event, cancel=cancel)


def get_runner(kind: str = "native") -> NativeSwarmRunner | MisakaAgentRunner:
    if kind == "misaka" and misaka_available():
        return MisakaAgentRunner()
    return NativeSwarmRunner()
