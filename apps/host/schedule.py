"""Research steps are persisted with the project. Only an explicitly approved
step can issue a request. A missing receipt is never a reason to retry it.
"""

import json
import re

from . import domain as dom
from . import providers

PLAN_FORMAT = """
仅返回一个 JSON 对象，不要代码围栏。格式为
{"summary":"研究判断与依据，保留引文标记","queries":["书名或原文检索短语"],
"experts":[{"name":"具体专长","role":"校勘","brief":"需核查的问题、方法和预期产物"}]}。
根据当前研究问题及引文选派至多四位专家，role 只能为主研或校勘，专长可以自定。
列出至多五个确实需要补查的关键词。审稿无补证需求时两个数组可为空。
不得提出模型、路径、网址、费用或工具指令。"""
PLANNERS = ("主研", "审稿")


def parse_plan(text, role):
    """Only extract bounded, displayable suggestions. Never execute model-supplied operations."""
    dom.require(role in PLANNERS, "仅主研和审稿可提出分工")
    raw = text.strip()
    if raw.startswith("```") and raw.endswith("```"):
        raw = raw[3:-3].removeprefix("json").strip()
    obj = json.loads(raw)
    dom.require(isinstance(obj, dict) and set(obj) == {"summary", "queries", "experts"}, "规划字段不完整")
    summary = dom.field(obj, "summary", 2000)
    queries, experts = obj["queries"], obj["experts"]
    dom.require(isinstance(queries, list) and len(queries) <= 5, "最多五个检索词")
    terms = [dom.field({"term": term}, "term", 80) for term in queries]
    dom.require(isinstance(experts, list) and len(experts) <= 4, "最多四项专家任务")
    dom.require(role != "主研" or experts, "主研需提出至少一项任务")
    tasks = []
    for item in experts:
        dom.require(isinstance(item, dict) and set(item) == {"name", "role", "brief"}
                    and item["role"] in ("主研", "校勘"), "专家任务或角色无效")
        name = dom.field(item, "name", 60)
        brief = dom.field(item, "brief", 800)
        tasks.append({"role": item["role"], "brief": f"【{name}】{brief}"})
    return {"summary": summary, "queries": list(dict.fromkeys(terms)), "experts": tasks}


def memory_cards(p):
    valid = {ev["id"] for ev in p["evidence"] if dom.current(p, ev)}
    cards = []
    for card in p.get("memory", []):
        state = "active"
        if card["question"] != p["question"] or card["method"] != p["method"]:
            state = "other"
        elif not set(card["refs"]) <= valid:
            state = "stale"
        elif card.get("resolution"):
            state = "closed"
        cards.append({**card, "state": state})
    return cards


def remember(p, data):
    kind = data["kind"]
    dom.require(kind in ("结论", "争议", "待补证"), "请选择记忆类型")
    text = dom.field(data, "text", 800)
    refs = data["refs"]
    dom.require(isinstance(refs, list) and 1 <= len(refs) <= 12 and
                all(dom.current(p, dom.pick(p["evidence"], ref)) for ref in refs), "请关联有效引文")
    dom.require(set(re.findall(r"\[\[([a-f0-9]{16})\]\]", text)) <= set(refs), "手记引用超出范围")
    card = {"id": dom.uid(), "kind": kind, "text": text, "refs": list(dict.fromkeys(refs)),
            "question": p["question"], "method": p["method"], "revision": p["rev"]}
    if data.get("queue"):
        queue = dom.pick(p.get("completedQueues", []), data["queue"])
        index = data["step"]
        dom.require(isinstance(index, int) and 0 <= index < len(queue["steps"]), "任务编号无效")
        step = queue["steps"][index]
        dom.require(step["status"] == "accepted" and queue.get("question") == p["question"]
                    and set(queue["refs"]) <= set(refs), "仅可引用当前问题已采纳且证据齐全的意见")
        card.update(queue=queue["id"], step=index, call=step["call"])
    p.setdefault("memory", []).append(card)


def resolve_memory(p, data):
    card = dom.pick(p.get("memory", []), data["id"])
    dom.require(not card.get("resolution"), "此条已有处理记录")
    card.update(resolution=dom.field(data, "resolution", 600), resolvedRevision=p["rev"])


def progress(p):
    cards = memory_cards(p)
    gaps = [m for m in cards if m["state"] in ("active", "stale") and m["kind"] != "结论"
            and not m.get("resolution")]
    reasons = []
    if not p["claims"]:
        reasons.append("尚无可写入的主张")
    valid = {ev["id"] for ev in p["evidence"] if dom.current(p, ev)}
    if any(c["state"] != "resolved" or not set(c["refs"]) <= valid for c in p["claims"]):
        reasons.append("有主张尚未回应或已失效")
    if dom.open_challenges(p):
        reasons.append("仍有结构化质疑待处理")
    if gaps:
        reasons.append(f"研究记忆有 {len(gaps)} 项争议或补证任务待处理")
    if any(m["state"] == "stale" and not m.get("resolution") for m in cards):
        reasons.append("部分研究记忆的证据已失效，请复核")
    return {"ready": not reasons, "reasons": reasons, "cards": cards}


def suggest(p, data):
    """Build a local proposal from selected passages without reserving any call."""
    refs = data.get("refs")
    dom.require(isinstance(refs, list) and 1 <= len(refs) <= 12
                and all(isinstance(r, str) for r in refs), "请选择 1–12 条有效证据")
    selected = set(refs)
    sources = set()
    for ref in selected:
        ev = dom.pick(p["evidence"], ref)
        dom.require(dom.current(p, ev), "选中的证据已经失效，请重新选择")
        sources.add(ev["source"])
    claims = [c for c in p["claims"] if selected.intersection(c["refs"])]
    complete = [c for c in claims if set(c["refs"]) <= selected and c["state"] != "stale"]
    issues = dom.open_challenges(p)
    disputed = any(c["state"] == "disputed" for c in complete)
    tasks = []
    notes = [f"已选 {len(selected)} 条证据，来自 {len(sources)} 份文献，完整覆盖 {len(complete)} 条有效主张。"]

    def add(role, brief, share=False):
        tasks.append({"role": role, "brief": brief, "passPrevious": False, "passResearch": share, "planning": False})

    assessment = progress(p)
    notes.extend(assessment["reasons"])
    if len(sources) > 1:
        add("校勘", "先判定所选段落是否可比。列出原词、版本差异及可定位的引文，不把不同著作当成同一稿本。")
    if any(card["kind"] != "结论" and card["state"] == "active" for card in assessment["cards"]):
        add("主研", "围绕已选记忆中的争议或待补证项，逐项区分可核查的引文与待寻原文，列出下一步检索词。")
        tasks[-1]["planning"] = True
        notes.append("请在研究记忆中勾选本轮要核查的事项，只有选中的记忆会随任务发送。")
    if issues or disputed:
        notes.append(f"项目有 {len(issues)} 条未回应的结构化质疑。本轮先核查争议，暂缓写作。")
        add("审稿", "逐条核对当前证据范围内的异议，给出反例与缺失的原文。标明无法判断的部分。")
        add("主研", "区分可回应和需补证的异议，逐条提出修订建议，说明哪些结论需要撤回。", True)
    else:
        add("主研", "围绕研究问题提出两种竞争解释，分别列明引文、适用范围和能推翻解释的证据。", bool(tasks))
        add("审稿", "独立研读所选原文，寻找反例、替代解释和版本误用，列出必须补查的证据。")
        add("主研", "对照初读和独立审稿意见，提出可核查的修订主张，保留无法裁决的分歧。", True)
        if assessment["ready"] and len(complete) == len(p["claims"]):
            add("中文写作", "根据已回应的主张独立撰写中文全文，逐段保留引文和异议，说明研究局限。", True)
            add("英文写作", "Write an independent English article from the evidence and reviewed claims. Keep citation markers and objections.", True)
        else:
            notes.append("请先建立主张、回应异议并选齐全部依据，再生成包含双语写作的计划。")
    if len(complete) < len(claims):
        notes.append("部分主张缺少所选范围外的证据或已经失效。请补齐后重新规划。")
    missing = sorted({t["role"] for t in tasks if not p["roles"].get(t["role"])})
    if missing:
        notes.append("创建队列前请配置模型：" + "、".join(missing))
    return {"steps": tasks, "notes": notes}


def create(p, data):
    dom.require(p["phase"] == "Running" and not p.get("queue"), "请先结束当前队列并恢复研究")
    refs = list(dict.fromkeys(data["refs"]))
    tasks = data["steps"]
    dom.require(1 <= len(tasks) <= 8, "每组安排 1 至 8 步")
    steps = []
    for index, task in enumerate(tasks):
        role = task["role"]
        provider = p["roles"].get(role)
        dom.require(provider, f"请先配置{role}的模型")
        brief = dom.field(task, "brief", 1200)
        planning = task.get("planning") is True
        if planning:
            dom.require(role in PLANNERS, "该角色不支持规划")
        providers.prompt(p, role, refs, brief=brief + PLAN_FORMAT if planning else brief)
        steps.append(
            {
                "role": role,
                "provider": provider,
                **providers.profile(p, role),
                "brief": brief,
                "planning": planning,
                "passPrevious": bool(index and task.get("passPrevious")),
                "passResearch": bool(index and task.get("passResearch")),
                "status": "waiting",
            }
        )
    queue = {"id": dom.uid(), "revision": p["rev"], "refs": refs, "steps": steps,
             "cursor": 0, "question": p["question"]}
    memory = data.get("memory", [])
    dom.require(isinstance(memory, list) and len(memory) <= 4, "最多带入四条研究记忆")
    if memory:
        dom.require(all(isinstance(key, str) for key in memory) and len(set(memory)) == len(memory), "记忆编号无效")
        queue["memory"] = memory
    if data.get("parent"):
        parent = dom.pick(p.get("completedQueues", []), data["parent"])
        dom.require(parent["status"] == "replanned" and parent.get("question") == p["question"],
                    "研究问题已变化，请重新规划")
        dom.require(set(parent["refs"]) <= set(refs), "请保留上一轮证据或另建独立队列")
        queue["parent"] = parent["id"]
    if memory:
        extra = memory_payload(p, queue)
        for step in steps:
            if step["role"] != "审稿" and queue.get("memory"):
                brief = step["brief"] + (PLAN_FORMAT if step["planning"] else "")
                providers.prompt(p, step["role"], refs, brief=brief, memory=extra)
    p["queue"] = queue


def active(p):
    queue = p.get("queue")
    dom.require(queue and queue["cursor"] < len(queue["steps"]), "没有待办任务")
    return queue, queue["steps"][queue["cursor"]]


def memory_payload(p, queue):
    if not queue.get("memory"):
        return []
    cards = memory_cards(p)
    selected = []
    for key in queue["memory"]:
        card = dom.pick(cards, key)
        dom.require(card["state"] == "active" and set(card["refs"]) <= set(queue["refs"]),
                    "记忆已变化或未选齐其证据，请重新规划")
        selected.append({k: card[k] for k in ("kind", "text", "refs", "revision")})
    return selected


def prepare(p):
    queue, step = active(p)
    dom.require(step["status"] == "waiting" and p["phase"] == "Running", "请先处理当前任务")
    dom.require(queue.get("question", p["question"]) == p["question"], "研究问题已变化，请重建队列")
    provider = step["provider"]
    dom.require(
        p["roles"].get(step["role"]) == provider
        and providers.profile(p, step["role"])["model"] == step["model"]
        and providers.profile(p, step["role"])["url"]
        == step.get("url", providers.CATALOG[provider][0]),
        "模型配置已变化，请重建队列",
    )
    handoff = []
    if step.get("passResearch"):
        handoff = [item["result"] for item in queue["steps"][:queue["cursor"]]
                   if item["role"] not in ("中文写作", "英文写作")][-6:]
    elif step["passPrevious"]:
        handoff.append(queue["steps"][queue["cursor"] - 1]["result"])
    args = {"role": step["role"], "refs": queue["refs"], "brief": step["brief"], "handoff": handoff}
    if step.get("planning"):
        args["brief"] += PLAN_FORMAT
    if step["role"] != "审稿":
        args["memory"] = memory_payload(p, queue)
    if queue.get("chapter"):
        from . import chapters

        args["chapter"] = chapters.task_context(p, queue["chapter"])
    return {**args, "provider": provider, "preview": providers.prompt(p, **args)}


def reserve(p, data):
    request = prepare(p)
    dom.require(data["preview"] == request["preview"], "任务材料已变化，请重新预览")
    call, text = providers.reserve(
        p, {**request, "consent": data.get("consent"), "limit": data["limit"]}, memory=request.get("memory"),
        chapter=request.get("chapter")
    )
    queue, step = active(p)
    call.update(queue=queue["id"], step=queue["cursor"])
    if queue.get("chapter"):
        call["chapter"] = queue["chapter"]
    step.update(status="running", call=call["id"])
    return call, text


def finish(p, call, result):
    queue, step = active(p)
    dom.require(step["call"] == call["id"], "请求与任务不匹配")
    if result is None:
        step["status"] = "failed"
        return
    if step.get("planning"):
        try:
            step["suggestion"] = parse_plan(result["text"], step["role"])
        except (ValueError, RecursionError):
            step["planError"] = "回答未符合规划格式，保留原文供审阅，不会生成任务。"
    step.update(status="review", result=len(p["discussion"]))
    result.update(queue=queue["id"], step=queue["cursor"], call=call["id"])
    p["discussion"].append(result)


def close(p, status):
    queue = p.pop("queue")
    queue["status"] = status
    p.setdefault("completedQueues", []).append(queue)


def decide(p, data):
    queue, step = active(p)
    dom.require(step["status"] == "review", "请先取得本步结果")
    action = data["decision"]
    dom.require(action in ("accept", "reject", "replan"), "请明确是否采纳")
    if action == "reject":
        step.update(status="rejected", reason=dom.field(data, "reason", 1200))
        close(p, "rejected")
        return
    dom.require(
        all(dom.current(p, dom.pick(p["evidence"], ref)) for ref in queue["refs"]), "队列引用已失效"
    )
    if action == "replan":
        dom.require(step.get("suggestion") and queue.get("question") == p["question"],
                    "没有适用于当前问题的分工建议")
    step["status"] = "accepted"
    queue["cursor"] += 1
    if action == "replan":
        for remaining in queue["steps"][queue["cursor"]:]:
            remaining["status"] = "stopped"
        close(p, "replanned")
    elif queue["cursor"] == len(queue["steps"]):
        close(p, "completed")


def propose(p, data, root):
    index = data["index"]
    dom.require(isinstance(index, int) and 0 <= index < len(p["discussion"]), "讨论记录不存在")
    message = p["discussion"][index]
    if "queue" in message:
        queues = [*p.get("completedQueues", [])]
        if p.get("queue"):
            queues.append(p["queue"])
        queue = dom.pick(queues, message["queue"])
        dom.require(queue["steps"][message["step"]]["status"] == "accepted", "请先采纳该轮意见")
    text = dom.field(data, "text")
    refs = list(dict.fromkeys(re.findall(r"\[\[([a-f0-9]{16})\]\]", text)))
    dom.require(refs and set(refs) <= set(message.get("refs", [])), "请保留本轮引文标记")
    dom.mutate(p, "claim", {"refs": refs, "text": re.sub(r"\[\[[a-f0-9]{16}\]\]", "", text)}, root)
    p["claims"][-1]["proposal"] = {
        "discussion": index,
        "revision": p["rev"],
        "call": message.get("call"),
        "via": message["via"],
        "role": message["role"],
    }
