"""Offline tests for the 11-action dialectic protocol and research branches (P2-D01)."""

from __future__ import annotations

import base64

import pytest

from apps.host import dialectic, domain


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
