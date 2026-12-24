"""Research steps are persisted with the project. Only an explicitly approved
step can issue a request. A missing receipt is never a reason to retry it.
"""

import re

from . import domain as dom
from . import providers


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
        providers.prompt(p, role, refs, brief=brief)
        steps.append(
            {
                "role": role,
                "provider": provider,
                **providers.profile(p, role),
                "brief": brief,
                "passPrevious": bool(index and task.get("passPrevious")),
                "status": "waiting",
            }
        )
    p["queue"] = {"id": dom.uid(), "revision": p["rev"], "refs": refs, "steps": steps, "cursor": 0}


def active(p):
    queue = p.get("queue")
    dom.require(queue and queue["cursor"] < len(queue["steps"]), "没有待办任务")
    return queue, queue["steps"][queue["cursor"]]


def prepare(p):
    queue, step = active(p)
    dom.require(step["status"] == "waiting" and p["phase"] == "Running", "请先处理当前任务")
    provider = step["provider"]
    dom.require(
        p["roles"].get(step["role"]) == provider
        and providers.profile(p, step["role"])["model"] == step["model"]
        and providers.profile(p, step["role"])["url"]
        == step.get("url", providers.CATALOG[provider][0]),
        "模型配置已变化，请重建队列",
    )
    handoff = []
    if step["passPrevious"]:
        handoff.append(queue["steps"][queue["cursor"] - 1]["result"])
    args = {"role": step["role"], "refs": queue["refs"], "brief": step["brief"], "handoff": handoff}
    return {**args, "provider": provider, "preview": providers.prompt(p, **args)}


def reserve(p, data):
    request = prepare(p)
    dom.require(data["preview"] == request["preview"], "任务材料已变化，请重新预览")
    call, text = providers.reserve(
        p, {**request, "consent": data.get("consent"), "limit": data["limit"]}
    )
    queue, step = active(p)
    call.update(queue=queue["id"], step=queue["cursor"])
    step.update(status="running", call=call["id"])
    return call, text


def finish(p, call, result):
    queue, step = active(p)
    dom.require(step["call"] == call["id"], "请求与任务不匹配")
    if result is None:
        step["status"] = "failed"
        return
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
    dom.require(action in ("accept", "reject"), "请明确是否采纳")
    if action == "reject":
        step.update(status="rejected", reason=dom.field(data, "reason", 1200))
        close(p, "rejected")
        return
    dom.require(
        all(dom.current(p, dom.pick(p["evidence"], ref)) for ref in queue["refs"]), "队列引用已失效"
    )
    step["status"] = "accepted"
    queue["cursor"] += 1
    if queue["cursor"] == len(queue["steps"]):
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
