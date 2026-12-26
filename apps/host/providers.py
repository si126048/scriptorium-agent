"""Known transport endpoints only. All model calls require per-request consent."""

import os
import re
import threading
import time

from scriptorium.plugin.security import has_credentials

from . import context_compiler, transport
from .domain import field, require, uid

# Endpoint, protocol, credential reference. Models and pricing are configured by the researcher.
CATALOG = {
    "GPT": ("https://api.openai.com/v1/responses", "responses", "OPENAI_API_KEY"),
    "Claude": ("https://api.anthropic.com/v1/messages", "messages", "ANTHROPIC_API_KEY"),
    "Gemini": (
        "https://generativelanguage.googleapis.com/v1beta/models/",
        "gemini",
        "GEMINI_API_KEY",
    ),
    "DeepSeek": ("https://api.deepseek.com/chat/completions", "chat", "DEEPSEEK_API_KEY"),
    "Qwen": (
        "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        "chat",
        "DASHSCOPE_API_KEY",
    ),
    "GLM": ("https://open.bigmodel.cn/api/paas/v4/chat/completions", "chat", "ZHIPU_API_KEY"),
    "Kimi": ("https://api.moonshot.cn/v1/chat/completions", "chat", "MOONSHOT_API_KEY"),
    "MiniMax": ("https://api.minimax.io/v1/chat/completions", "chat", "MINIMAX_API_KEY"),
    "Ark / 豆包": (
        "https://ark.cn-beijing.volces.com/api/v3/chat/completions",
        "chat",
        "ARK_API_KEY",
    ),
    "硅基流动": ("https://api.siliconflow.cn/v1/chat/completions", "chat", "SILICONFLOW_API_KEY"),
    "OpenRouter": ("https://openrouter.ai/api/v1/chat/completions", "chat", "OPENROUTER_API_KEY"),
    "Ollama": ("http://127.0.0.1:11434/v1/chat/completions", "chat", ""),
    "vLLM": ("http://127.0.0.1:8000/v1/chat/completions", "chat", ""),
    "llama.cpp": ("http://127.0.0.1:8080/v1/chat/completions", "chat", ""),
    "LM Studio": ("http://127.0.0.1:1234/v1/chat/completions", "chat", ""),
}
PROBE = "Reply with the single word OK."
ROLES = {
    "主研": "提出可反驳的回答，并列明证据范围。",
    "校勘": "逐字比较，明确标出不能推断的内容。",
    "审稿": "独立找出薄弱处、可能反例和替代解释。",
    "中文写作": "独立撰写中文全文，含摘要、问题与方法、逐项论证、异议与回应、结论及局限。使用 Markdown 小标题。区分原文与解释，逐项保留对应引文标记，指出证据不足之处。",
    "英文写作": "Write a standalone English article with abstract, research question, method, arguments, objections, responses, limitations and conclusion. Use Markdown headings. Preserve original quotations and cite tokens for every claim. Explicitly mark translations and unresolved issues.",
}


def available():
    return {
        name: {
            "url": url,
            "protocol": proto,
            "env": key,
            "configured": bool(os.getenv(key)) if key else None,
            "local": not key,
            "capabilities": ["text", "streaming"],
        }
        for name, (url, proto, key) in CATALOG.items()
    }


def profile(p, role):
    name = p["roles"][role]
    saved = p.get("roleProfiles", {}).get(role) or p["profiles"][name]
    return {"model": saved["model"], "url": saved.get("url", CATALOG[name][0])}


def configure(p, d):
    name = d["provider"]
    require(name in CATALOG and d["role"] in ROLES, "未知供应商或角色")
    model = field(d, "model", 120)
    require(
        re.fullmatch(r"[a-zA-Z0-9_.:/-]+", model)
        and ".." not in model
        and not has_credentials(model),
        "模型 ID 格式错误",
    )
    budget = int(d["budget"])
    require(0 <= budget <= 10**12, "预算范围错误")
    if p["calls"]:
        require(d["currency"] == p["currency"], "有账目后不能切换货币单位")
    require(d["currency"] in ["CNY", "USD"], "货币无效")
    p["budget"] = budget
    p["currency"] = d["currency"]
    url = CATALOG[name][0]
    if not CATALOG[name][2] and d.get("port"):
        port = int(d["port"])
        require(1 <= port <= 65535, "端口范围为 1 到 65535")
        url = f"http://127.0.0.1:{port}/v1/chat/completions"
    if name == "Gemini":
        require(re.fullmatch("[A-Za-z0-9_.-]+", model), "请使用 Gemini 模型短名称")
    p.setdefault("roleProfiles", {})[d["role"]] = {"model": model, "url": url}
    p["roles"][d["role"]] = name


def _validate_model_id(model: str, provider: str) -> str:
    clean = str(model or "").strip()
    require(
        0 < len(clean) <= 120
        and re.fullmatch(r"[a-zA-Z0-9_.:/-]+", clean)
        and ".." not in clean
        and not has_credentials(clean),
        "模型 ID 格式错误",
    )
    if provider == "Gemini":
        require(re.fullmatch("[A-Za-z0-9_.-]+", clean), "请使用 Gemini 模型短名称")
    return clean


def _provider_url(provider: str, port=None) -> str:
    url = CATALOG[provider][0]
    if not CATALOG[provider][2] and port:
        pnum = int(port)
        require(1 <= pnum <= 65535, "端口范围为 1 到 65535")
        url = f"http://127.0.0.1:{pnum}/v1/chat/completions"
    return url


def configure_quick(p, d):
    """Configure all roles from one primary model (+ optional critic override) and mode policy."""
    primary_provider = d.get("provider")
    require(primary_provider in CATALOG, "未知主模型供应商")
    primary_model = _validate_model_id(d.get("model"), primary_provider)
    primary_url = _provider_url(primary_provider, d.get("port"))
    if not d.get("port") and p["roles"].get("主研") == primary_provider:
        primary_url = profile(p, "主研")["url"]

    critic_provider = d.get("criticProvider") or primary_provider
    critic_model_raw = d.get("criticModel")
    if critic_model_raw:
        require(critic_provider in CATALOG, "未知审稿模型供应商")
        critic_model = _validate_model_id(critic_model_raw, critic_provider)
        critic_url = _provider_url(critic_provider, d.get("criticPort"))
        if not d.get("criticPort") and p["roles"].get("审稿") == critic_provider:
            critic_url = profile(p, "审稿")["url"]
    else:
        critic_provider, critic_model, critic_url = primary_provider, primary_model, primary_url

    p.setdefault("roleProfiles", {})
    for role in ROLES:
        if role == "审稿":
            p["roles"][role] = critic_provider
            p["roleProfiles"][role] = {"model": critic_model, "url": critic_url}
        else:
            p["roles"][role] = primary_provider
            p["roleProfiles"][role] = {"model": primary_model, "url": primary_url}

    budget_policy = d.get("budgetPolicy", p.get("budgetPolicy", "hard"))
    require(budget_policy in ("soft", "hard"), "预算策略无效")
    gov_mode = d.get("governanceMode", p.get("governanceMode", "strict"))
    require(gov_mode in ("autopilot", "strict"), "治理模式无效")
    p["budgetPolicy"] = budget_policy
    p["governanceMode"] = gov_mode
    if "currency" in d and not p["calls"]:
        require(d["currency"] in ["CNY", "USD"], "货币无效")
        p["currency"] = d["currency"]
    if "budget" in d and d["budget"] not in (None, ""):
        budget = int(d["budget"])
        require(0 <= budget <= 10**12, "预算范围错误")
        p["budget"] = budget


def prompt(p, role, refs, handoff=None, brief="", *, memory=None, chapter=None):
    require(role in ROLES, "未知角色")
    pack = context_compiler.compile_context_pack(
        p,
        role,
        ROLES[role],
        refs,
        handoff=handoff,
        brief=brief,
        memory=memory,
        chapter=chapter,
    )
    return pack.prompt_text


def reserve(p, d, *, probe=False, memory=None, chapter=None):
    require(p["phase"] == "Running" and d.get("consent") is True, "需要明确本次调用授权")
    role = d["role"]
    name = p["roles"].get(role)
    require(name in CATALOG and name == d["provider"], "请先配置角色和模型")
    text = PROBE if probe else prompt(p, role, d["refs"], d.get("handoff"), d.get("brief", ""), memory=memory, chapter=chapter)
    require(text == d["preview"], "预览已经变化")
    key = CATALOG[name][2]
    require(not key or os.getenv(key), "未设置供应商环境变量")
    soft_call = p.get("budgetPolicy") == "soft" and d.get("softBudget") is True
    if not soft_call:
        require(not any(c["cost"] is None for c in p["calls"]), "上次费用未知，请先对账")
    limit = int(d.get("limit") or 0)
    if soft_call:
        require(0 <= limit <= 10**12, "预算范围错误")
    else:
        require(
            0 <= limit <= 10**12
            and (not key or limit > 0)
            and sum(c["cost"] for c in p["calls"]) + limit <= p["budget"],
            "预算不足，或本次预留金额未填写",
        )
    call = {
        "id": uid(),
        "provider": name,
        **profile(p, role),
        "probe": probe,
        "role": role,
        "refs": [] if probe else d["refs"],
        "handoff": [] if probe else d.get("handoff", []),
        "brief": "" if probe else d.get("brief", ""),
        "revision": p["rev"],
        "time": int(time.time()),
        "limit": limit,
        "cost": None,
        "state": "pending",
    }
    p["calls"].append(call)
    return call, text


def invoke(
    call,
    text,
    *,
    stream=True,
    cancel: threading.Event | None = None,
    allowed_tools=(),
    required_capabilities=None,
    timeout=90.0,
):
    url, proto, env = CATALOG[call["provider"]]
    if not env:
        url = call["url"]
        require(
            re.fullmatch(r"http://127\.0\.0\.1:\d{1,5}/v1/chat/completions", url), "本地地址无效"
        )
    key = os.getenv(env, "") if env else ""
    headers = {}
    model = call["model"]
    msg = [{"role": "user", "content": text}]
    tokens = 64 if call.get("probe") else 8192
    body = {"model": model, "messages": msg, "max_tokens": tokens}
    if proto == "messages":
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    elif proto == "gemini":
        require("/" not in model and ":" not in model, "请使用模型短名称")
        url += model + ":generateContent"
        headers = {"x-goog-api-key": key}
        body = {
            "contents": [{"parts": [{"text": text}]}],
            "generationConfig": {"maxOutputTokens": tokens},
        }
    else:
        if key:
            headers["Authorization"] = "Bearer " + key
        if proto == "responses":
            body = {"model": model, "input": text, "max_output_tokens": tokens, "store": False}
    # No fallback, redirect, retries, environment proxies or response bodies in logs.
    try:
        result = transport.execute_http(
            provider=call["provider"],
            protocol=proto,
            model=model,
            url=url,
            headers=headers,
            body=body,
            declared_capabilities=("text", "streaming"),
            required_capabilities=required_capabilities or ("text",),
            allowed_tools=allowed_tools,
            stream=stream,
            local_free_when_complete=not env,
            cancel=cancel,
            timeout=timeout,
        )
    except transport.TransportError as exc:
        call.update(
            state="failed",
            completion=exc.completion,
            errorKind=exc.kind,
            usageKnown=False,
            requestId=exc.request_id,
            cost=None,
        )
        raise

    call.update(
        input=result.input_tokens,
        output=result.output_tokens,
        usageKnown=result.usage_known,
        completion=result.status,
        finishReason=result.finish_reason,
        streamed=bool(result.provenance and result.provenance.streamed),
        requestId=result.provenance.request_id if result.provenance else None,
        cost=result.cost_micros,
    )
    if result.status != "complete":
        call.update(state="failed", errorKind=result.error_kind or "incomplete", cost=None)
        raise transport.TransportError(
            result.error_kind or "truncated",
            f"Incomplete model response ({result.status})",
            request_id=call["requestId"],
            partial_text=result.text,
            usage_known=False,
            completion=result.status,
        )
    answer = result.text
    require(
        isinstance(answer, str) and answer.strip() and not has_credentials(answer), "无可用回答"
    )
    call["state"] = "returned"
    reply = {
        "text": answer[:50000],
        "role": call["role"],
        "via": call["provider"] + " / " + model,
        "time": int(time.time()),
        "refs": call["refs"],
        "streamed": call["streamed"],
        "usageKnown": call["usageKnown"],
    }
    if call["requestId"]:
        reply["requestId"] = call["requestId"]
    if result.tool_proposals:
        reply["toolProposals"] = [
            {"id": p.id, "name": p.name, "arguments_json": p.arguments_json}
            for p in result.tool_proposals
        ]
    return reply
