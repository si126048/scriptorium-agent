"""Offline tests for the 11-action dialectic protocol and research branches (P2-D01)."""

from __future__ import annotations

import base64
import json

import pytest

from apps.host import assessments, dialectic, domain, providers, schedule


def _setup_project():
    p = domain.new_project({"title": "Dialectic Test", "question": "Compare A and B"})
    for edition, name, body in (
        ("甲稿", "a.md", "对象化的劳动显现为异化的规定。"),
        ("乙稿", "b.md", "对象化的劳动显现为外化的规定。"),
    ):
        domain.mutate(
            p,
            "upload",
            {
                "edition": edition,
                "name": name,
                "base64": base64.b64encode(body.encode("utf-8")).decode("ascii"),
            },
            None,
        )
    sa, sb = p["sources"][0], p["sources"][1]
    domain.mutate(p, "quote", {"source": sa["id"], "start": 0, "end": 12, "quote": sa["text"][:12]}, None)
    domain.mutate(p, "quote", {"source": sb["id"], "start": 0, "end": 12, "quote": sb["text"][:12]}, None)
    return p, p["evidence"][0]["id"], p["evidence"][1]["id"]


def test_all_11_actions_branch_limits_divergence_and_synthesis_guards():
    p, ea, eb = _setup_project()

    # 1. branch (create 2 active branches)
    b1_ev = dialectic.record_action(
        p,
        {
            "action": "branch",
            "actor": "Lead",
            "via": "model-a",
            "text": "连续性解释分支",
            "premise": "两词在早期手稿可互换",
            "scope": "甲乙短摘",
            "refs": [ea],
        },
    )
    b2_ev = dialectic.record_action(
        p,
        {
            "action": "branch",
            "actor": "Lead",
            "via": "model-a",
            "text": "断裂解释分支",
            "premise": "用词替换反映问题式转移",
            "scope": "甲乙短摘",
            "refs": [eb],
        },
    )
    b1, b2 = b1_ev["branchId"], b2_ev["branchId"]

    # 2. propose inside branch b1
    prop = dialectic.record_action(
        p,
        {
            "action": "propose",
            "actor": "Reader",
            "via": "model-a",
            "text": "甲稿用异化。",
            "branchId": b1,
            "refs": [ea],
        },
    )
    cid = prop["claimId"]

    # 3. support with same actor/model and no new evidence flags independentWarning
    sup = dialectic.record_action(
        p,
        {
            "action": "support",
            "actor": "Reader",
            "via": "model-a",
            "claimId": cid,
            "text": "赞同该说法。",
            "refs": [ea],
        },
    )
    assert sup["independentWarning"] is True

    # 4. challenge marks claim disputed and blocks synthesis without preserveDivergence
    ch = dialectic.record_action(
        p,
        {
            "action": "challenge",
            "actor": "Critic",
            "via": "model-b",
            "claimId": cid,
            "text": "未排除翻译差异。",
            "refs": [ea],
        },
    )
    assert p["claims"][0]["state"] == "disputed"

    with pytest.raises(ValueError, match="未决异议"):
        dialectic.record_action(
            p,
            {
                "action": "synthesize",
                "actor": "Lead",
                "via": "human",
                "text": "强行综合",
                "sourceBranches": [b1, b2],
                "reconcileNote": "Attempt premature merge",
                "refs": [ea, eb],
            },
        )

    # 5-8. request_evidence, clarify, distinguish, concede
    dialectic.record_action(
        p,
        {
            "action": "request_evidence",
            "actor": "Critic",
            "via": "human",
            "claimId": cid,
            "text": "请补充德语原词。",
            "refs": [ea],
        },
    )
    dialectic.record_action(
        p,
        {
            "action": "clarify",
            "actor": "Reader",
            "via": "model-a",
            "claimId": cid,
            "text": "仅指中文字面。",
            "refs": [ea],
        },
    )
    dialectic.record_action(
        p,
        {
            "action": "distinguish",
            "actor": "Reader",
            "via": "model-a",
            "claimId": cid,
            "text": "区分字面与德文词源。",
            "refs": [ea],
        },
    )
    dialectic.record_action(
        p,
        {
            "action": "concede",
            "actor": "Reader",
            "via": "model-a",
            "claimId": cid,
            "challengeId": ch["id"],
            "text": "承认未排除译本因素。",
            "refs": [ea],
        },
    )
    assert p["claims"][0]["state"] == "pending"

    # 9. defer preserves explicit divergence
    dialectic.record_action(
        p,
        {
            "action": "defer",
            "actor": "Human",
            "via": "human",
            "claimId": cid,
            "text": "暂缓裁定连续/断裂。",
            "refs": [ea],
        },
    )
    assert len(p["divergences"]) == 1

    # 10. revise records diff and resets approvals
    p["approved"] = {"name": "Old Approver"}
    rev = dialectic.record_action(
        p,
        {
            "action": "revise",
            "actor": "Human",
            "via": "human",
            "claimId": cid,
            "text": "甲稿中文字面载有「异化」，待核德文原词。",
            "reason": "回应翻译异议",
            "refs": [ea],
        },
    )
    assert rev["diff"]["before"] == "甲稿用异化。"
    assert rev["diff"]["after"] == "甲稿中文字面载有「异化」，待核德文原词。"
    assert p["approved"] is None

    # 11. synthesize merges b1 and b2
    dialectic.record_action(
        p,
        {
            "action": "synthesize",
            "actor": "Human",
            "via": "human",
            "text": "综合两分支为有限字面结论。",
            "sourceBranches": [b1, b2],
            "reconcileNote": "保留德文词源为后续核查项。",
            "refs": [ea, eb],
        },
    )
    assert {e["action"] for e in p["debateEvents"]} == set(dialectic.ACTIONS)


def test_debate_stall_detection_and_branch_cap_and_revoked_evidence():
    p, ea, eb = _setup_project()
    prop = dialectic.record_action(
        p,
        {"action": "propose", "actor": "Lead", "via": "m1", "text": "初始主张", "refs": [ea]},
    )
    cid = prop["claimId"]

    # 3 non-incremental clarify actions trigger no_increment stall
    for _ in range(dialectic.STALL_WINDOW):
        dialectic.record_action(
            p,
            {"action": "clarify", "actor": "Lead", "via": "m1", "claimId": cid, "text": "重复澄清", "refs": [ea]},
        )
    st = dialectic.status(p)
    assert st["stalled"] is True
    assert st["stopReason"] == "no_increment"
    assert st["canContinue"] is False

    # Branch cap enforced
    for i in range(dialectic.MAX_BRANCHES):
        dialectic.record_action(
            p,
            {
                "action": "branch",
                "actor": "Lead",
                "via": "human",
                "text": f"Branch {i}",
                "premise": "P",
                "scope": "S",
                "refs": [eb],
            },
        )
    with pytest.raises(ValueError, match="上限"):
        dialectic.record_action(
            p,
            {
                "action": "branch",
                "actor": "Lead",
                "via": "human",
                "text": "Overflow",
                "premise": "P",
                "scope": "S",
                "refs": [eb],
            },
        )

    # Revoked evidence rejected
    domain.mutate(p, "revoke", {"id": ea}, None)
    with pytest.raises(ValueError, match="失效"):
        dialectic.record_action(
            p,
            {"action": "propose", "actor": "Lead", "via": "m1", "text": "Bad", "refs": [ea]},
        )


def _review(p):
    for area in ("文献", "方法", "论证", "语言"):
        domain.mutate(p, "review", {"area": area, "name": "test", "note": "checked"}, None)


def _approved_project():
    p, a, b = _setup_project()
    domain.mutate(p, "claim", {"refs": [a], "text": "甲稿用异化。"}, None)
    cid = p["claims"][0]["id"]
    domain.mutate(p, "respond", {"id": cid, "objection": "版本？", "reply": "限甲稿"}, None)
    for lang, body in (("zh", "甲稿用异化。"), ("en", "A uses alienation.")):
        domain.mutate(p, "draft", {"lang": lang, "text": body + f"[[{a}]]"}, None)
    assessments.mutate(p, "supportPropose", {"claim": cid, "evidence": a, "assessor": "test",
        "claimType": "paraphrase", "relation": "supports", "rationale": "fixture"})
    assessments.mutate(p, "supportReview", {"id": p["assessments"][0]["id"], "reviewer": "fixture reviewer",
        "note": "test", "decision": "confirmed"})
    _review(p)
    domain.mutate(p, "approve", {"name": "test"}, None)
    return p, a, b, cid


def test_new_challenge_clears_approval_and_generic_reply_cannot_close_it():
    p, a, b, cid = _approved_project()
    event = {"claimId": cid, "actor": "R", "via": "human", "action": "challenge", "refs": [b]}
    first = dialectic.record_action(p, dict(event, text="check edition B"))
    assert not p["approved"] and not p["reviews"]
    assert p["claims"][0]["reply"] == ""
    second = dialectic.record_action(p, dict(event, text="check wording"))
    assert "check edition B" not in providers.prompt(p, "审稿", [a])
    assert "check edition B" in providers.prompt(p, "审稿", [a, b])
    response = {"id": cid, "objection": "版本？", "reply": "限甲稿"}
    domain.mutate(p, "respond", response, None)
    _review(p)
    with pytest.raises(ValueError, match="质疑"):
        domain.mutate(p, "approve", {"name": "test"}, None)
    reply = dict(event, action="clarify", challengeId=first["id"], text="limited to A")
    dialectic.record_action(p, reply)
    assert domain.open_challenges(p) == [second]
    with pytest.raises(ValueError):
        dialectic.record_action(p, dict(reply, action="revise"))
    dialectic.record_action(p, dict(reply, challengeId=second["id"]))
    domain.mutate(p, "respond", response, None)
    _review(p)
    domain.mutate(p, "approve", {"name": "test"}, None)
    assert p["approved"]


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_citations_alone_are_not_prose(lang):
    p, a, _, _ = _approved_project()
    domain.mutate(p, "draft", {"lang": lang, "text": f"## [[{a}]]。"}, None)
    _review(p)
    with pytest.raises(ValueError, match="正文"):
        domain.mutate(p, "approve", {"name": "test"}, None)


def test_local_plan_reacts_to_evidence_and_keeps_writers_independent():
    p, a, b, cid = _approved_project()
    data = {"refs": [a, b]}
    assert schedule.suggest(p, {"refs": [a]})["steps"][0]["role"] == "主研"
    result = schedule.suggest(p, data)
    assert result["steps"][0]["role"] == "校勘"
    assert not p["calls"] and "queue" not in p
    for role in providers.ROLES:
        providers.configure(p, {"provider": "Ollama", "role": role, "model": "test", "budget": 0, "currency": "CNY"})
    schedule.create(p, dict(data, steps=result["steps"]))
    for i, task in enumerate(p["queue"]["steps"]):
        args = schedule.prepare(p)
        if task["role"] == "审稿":
            assert args["handoff"] == []
        if task["role"] in ("中文写作", "英文写作"):
            assert args["handoff"] == [0, 1, 2, 3]
        task.update(status="review", result=i)
        p["discussion"].append({"via": "mock", "role": task["role"], "text": str(i)})
        schedule.decide(p, {"decision": "accept"})
    dialectic.record_action(p, {"actor": "R", "via": "test", "action": "challenge",
                                "claimId": cid, "text": "verify", "refs": [b]})
    assert [t["role"] for t in schedule.suggest(p, data)["steps"]] == ["校勘", "审稿", "主研"]
    domain.mutate(p, "revoke", {"id": b}, None)
    with pytest.raises(ValueError, match="失效"):
        schedule.suggest(p, data)


def test_planning_rejects_model_control_fields_and_keeps_unstructured_reply():
    p, a, _, _ = _approved_project()
    providers.configure(p, {"role": "主研", "provider": "Ollama", "model": "test", "budget": 0, "currency": "CNY"})
    task = {"role": "主研", "brief": "规划", "planning": True}
    schedule.create(p, {"refs": [a], "steps": [task]})
    before = p["question"]
    p["question"] = "changed"
    with pytest.raises(ValueError, match="研究问题"):
        schedule.prepare(p)
    p["question"] = before
    expert = {"name": "术语史", "role": "校勘", "brief": "核对原词"}
    proposal = {"summary": "查证", "queries": ["异化", "异化"], "experts": [expert]}
    fence = chr(96) * 3
    parsed = schedule.parse_plan(fence + "json\n" + json.dumps(proposal) + "\n" + fence, "主研")
    assert parsed["queries"] == ["异化"]
    for invalid in (
        dict(proposal, experts=[dict(expert, provider="other")]),
        dict(proposal, experts=[dict(expert, role="英文写作")]),
        dict(proposal, queries=["x"] * 6),
        dict(proposal, experts=[expert] * 5),
        dict(proposal, consent=True),
    ):
        with pytest.raises(ValueError):
            schedule.parse_plan(json.dumps(invalid), "主研")
    request = schedule.prepare(p)
    call, _ = schedule.reserve(p, {**request, "consent": True, "limit": 0})
    schedule.finish(p, call, {"role": "主研", "text": "非结构化意见", "refs": [a]})
    assert p["discussion"][-1]["text"] == "非结构化意见"
    assert p["queue"]["steps"][0]["planError"]
    with pytest.raises(ValueError, match="分工建议"):
        schedule.decide(p, {"decision": "replan"})
    assert p["queue"]["steps"][0]["status"] == "review"


def test_memory_scoping_readiness_and_preview():
    p, a, b, _ = _approved_project()
    assert schedule.progress(p)["ready"]
    schedule.remember(p, {"kind": "待补证", "text": "查核译法差异", "refs": [a]})
    card = p["memory"][0]
    assert not schedule.progress(p)["ready"]
    tasks = schedule.suggest(p, {"refs": [a]})["steps"]
    assert tasks[0]["planning"] and not any("写作" in t["role"] for t in tasks)
    for role in ("主研", "审稿"):
        providers.configure(p, {"role": role, "provider": "Ollama", "model": "test", "budget": 0, "currency": "CNY"})
    data = {"steps": [{"role": "主研", "brief": "查证"}], "refs": [a], "memory": [card["id"]]}
    with pytest.raises(ValueError, match="记忆"):
        schedule.create(p, dict(data, refs=[b]))
    schedule.create(p, dict(data, steps=[{"role": "审稿", "brief": "独立"}]))
    assert card["text"] not in schedule.prepare(p)["preview"]
    schedule.close(p, "stopped")
    schedule.create(p, data)
    preview = schedule.prepare(p)["preview"]
    assert card["text"] in preview
    _, text = schedule.reserve(p, {"preview": preview, "limit": 0, "consent": True})
    assert text == preview
    schedule.close(p, "stopped")
    p["question"] = "另一个问题"
    assert schedule.memory_cards(p)[0]["state"] == "other"
    p["question"] = card["question"]
    schedule.resolve_memory(p, {"id": card["id"], "resolution": "已核查"})
    assert schedule.progress(p)["ready"]
    with pytest.raises(ValueError, match="记忆"):
        schedule.create(p, data)
    schedule.remember(p, {"kind": "结论", "text": "限定本文", "refs": [b]})
    domain.mutate(p, "revoke", {"id": b}, None)
    assert schedule.memory_cards(p)[-1]["state"] == "stale"
    assert not schedule.progress(p)["ready"]
