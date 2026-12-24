"""Offline tests for Context Compiler (P1-C01/P2-C02) and MethodSpec Engine (P2-ME01)."""

from __future__ import annotations

import base64

import pytest

from apps.host import context_compiler, domain, methods, providers


def _make_project(method: str = "构境论 · 内在批判 · 视差"):
    p = domain.new_project(
        {
            "title": "Context Compiler Test",
            "question": "Compare synthetic witnesses",
        }
    )
    p["method"] = method
    txt_a = "甲稿载有三道刻痕，仅据目验记录。"
    txt_b = "乙稿载有两道刻痕，或有抄录脱漏。"
    domain.mutate(
        p,
        "upload",
        {
            "edition": "甲稿",
            "name": "a.md",
            "base64": base64.b64encode(txt_a.encode("utf-8")).decode("ascii"),
        },
        None,
    )
    domain.mutate(
        p,
        "upload",
        {
            "edition": "乙稿",
            "name": "b.md",
            "base64": base64.b64encode(txt_b.encode("utf-8")).decode("ascii"),
        },
        None,
    )
    sa, sb = p["sources"][0], p["sources"][1]
    domain.mutate(
        p,
        "quote",
        {"source": sa["id"], "start": 0, "end": 7, "quote": "甲稿载有三道刻"},
        None,
    )
    domain.mutate(
        p,
        "quote",
        {"source": sb["id"], "start": 0, "end": 7, "quote": "乙稿载有两道刻"},
        None,
    )
    ea, eb = p["evidence"][0], p["evidence"][1]
    domain.mutate(
        p,
        "claim",
        {"text": "甲乙存在字面异文。", "refs": [ea["id"], eb["id"]]},
        None,
    )
    domain.mutate(
        p,
        "respond",
        {
            "id": p["claims"][0]["id"],
            "objection": "未附实物拓片，不可断言原作。",
            "reply": "仅限定为字面记载。",
        },
        None,
    )
    p["discussion"].append(
        {
            "role": "审稿",
            "via": "mock / m1",
            "refs": [ea["id"]],
            "text": "待审长评" * 80,
        }
    )
    return p, sa, sb, ea, eb


def test_context_pack_cache_key_hit_and_invalidation():
    p, _sa, _sb, ea, eb = _make_project()
    pack1 = context_compiler.compile_context_pack(
        p, "主研", providers.ROLES["主研"], [ea["id"], eb["id"]], brief="Check"
    )
    pack2 = context_compiler.compile_context_pack(
        p, "主研", providers.ROLES["主研"], [ea["id"], eb["id"]], brief="Check"
    )
    assert pack1.cache_key == pack2.cache_key
    assert pack1.method_check["status"] == "experimental"
    assert pack1.method_check["validated"] is False
    assert "B01" in pack1.layers["C0"] and "B10" in pack1.layers["C0"]

    # Permission profile change invalidates cache_key
    pack_cloud = context_compiler.compile_context_pack(
        p,
        "主研",
        providers.ROLES["主研"],
        [ea["id"], eb["id"]],
        brief="Check",
        permission_profile="cloud-consented",
    )
    assert pack_cloud.cache_key != pack1.cache_key

    # Revision change invalidates cache_key
    p_rev = {**p, "rev": p["rev"] + 1}
    pack_rev = context_compiler.compile_context_pack(
        p_rev, "主研", providers.ROLES["主研"], [ea["id"], eb["id"]], brief="Check"
    )
    assert pack_rev.cache_key != pack1.cache_key


def test_context_compiler_trims_optional_c5_but_preserves_counter_evidence_and_fails_tight_budget():
    p, _sa, _sb, ea, eb = _make_project()
    full = context_compiler.compile_context_pack(
        p,
        "主研",
        providers.ROLES["主研"],
        [ea["id"], eb["id"]],
        handoff=[0],
        brief="Check",
    )
    assert len(full.layers["C5"]) == 1
    assert full.omitted == ()

    # Budget fits C0-C4 (mandatory) but NOT C5 (optional opinion)
    no_c5 = context_compiler.compile_context_pack(
        p,
        "主研",
        providers.ROLES["主研"],
        [ea["id"], eb["id"]],
        handoff=[],
        brief="Check",
    )
    tight_budget = no_c5.token_estimate + 5
    trimmed = context_compiler.compile_context_pack(
        p,
        "主研",
        providers.ROLES["主研"],
        [ea["id"], eb["id"]],
        handoff=[0],
        brief="Check",
        max_tokens=tight_budget,
    )
    assert trimmed.layers["C5"] == []
    assert trimmed.omitted[0]["layer"] == "C5"
    assert trimmed.omitted[0]["index"] == 0
    assert trimmed.layers["C3"][0]["objection"] == "未附实物拓片，不可断言原作。"
    assert len(trimmed.layers["C4"]) == 2

    # Tight budget smaller than mandatory C0-C4 fails closed
    with pytest.raises(ValueError, match="上下文预算不足"):
        context_compiler.compile_context_pack(
            p,
            "主研",
            providers.ROLES["主研"],
            [ea["id"], eb["id"]],
            brief="Check",
            max_tokens=200,
        )


def test_method_spec_refuses_tampered_source_cross_project_and_insufficient_witnesses():
    p, sa, _sb, ea, _eb = _make_project()
    # Explicit M07 (parallax) requires >= 2 distinct witnesses
    chk = methods.evaluate_eligibility(p, [ea["id"]], method_id="M07")
    assert chk["allowed"] is False
    assert chk["status"] == "experimental"
    assert chk["validated"] is False
    assert any("M07" in r for r in chk["refuseReasons"])

    # Cross-project ref rejected
    other = domain.new_project({"title": "Project B", "question": "Q"})
    chk_iso = methods.evaluate_eligibility(other, [ea["id"]])
    assert chk_iso["allowed"] is False
    assert any("跨项目隔离" in r for r in chk_iso["refuseReasons"])

    # Tampered witness rejected
    sa["warning"] = "file hash changed"
    chk_tamper = methods.evaluate_eligibility(p, [ea["id"]])
    assert chk_tamper["allowed"] is False
    assert any("篡改" in r for r in chk_tamper["refuseReasons"])
