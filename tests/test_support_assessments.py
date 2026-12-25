"""Engineering states only. No model traffic or academic judgments."""

from copy import deepcopy

import pytest

from apps.host import assessments, domain
from apps.host.server import Workspace


def fixture():
    p = domain.new_project({"title": "Fixture", "question": "What is written?"})
    source = domain.source("Example", "A", "🌿三道刻痕。\n另一处仅存两道。", "fixture")
    domain.attach(p, [source])
    a = domain.evidence(p, source, 0, 6)["id"]
    b = domain.evidence(p, source, 7, len(source["text"]))["id"]
    domain.mutate(p, "claim", {"refs": [a], "text": "Three marks."}, None)
    cid = p["claims"][0]["id"]
    domain.mutate(p, "respond", {"id": cid, "objection": "Scope?", "reply": "A only"}, None)
    for lang, body in (("zh", "甲本三道。"), ("en", "A has three.")):
        domain.mutate(p, "draft", {"lang": lang, "text": body + "[[" + a + "]]"}, None)
    return (
        p,
        {
            "claim": cid,
            "evidence": a,
            "relation": "supports",
            "claimType": "paraphrase",
            "assessor": "Proposer",
            "rationale": "Synthetic literal match",
            "span": [1, 3],
        },
        b,
    )


def sign(p):
    for area in ("文献", "方法", "论证", "语言"):
        domain.mutate(p, "review", {"area": area, "name": "TEST", "note": "Synthetic only"}, None)
    domain.mutate(p, "approve", {"name": "TEST"}, None)


def decide(p, item, decision="confirmed", reviewer="Checker"):
    assessments.mutate(
        p,
        "supportReview",
        {"id": item["id"], "reviewer": reviewer, "decision": decision, "note": "test"},
    )


def test_unassessed_migration_draft_only_and_independent_confirmation():
    p, data, _ = fixture()
    row = assessments.report(p)["items"][0]
    assert row["relation"] == "unassessed" and "assessments" not in p
    with pytest.raises(ValueError, match="支持判定"):
        sign(p)
    assert b"DRAFT" in Workspace.export(None, p, {"format": "md", "lang": "en"})
    p["approved"] = {"name": "legacy"}
    with pytest.raises(ValueError, match="批准版本"):
        Workspace.export(None, p, {"format": "md", "lang": "en"})
    domain.invalidate(p)
    for changes in (
        {"span": [0, 100]},
        {"span": [1, 1]},
        {"state": "confirmed"},
        {"reviewedBy": "any"},
    ):
        with pytest.raises(ValueError):
            assessments.mutate(p, "supportPropose", dict(data, **changes))
    assessments.mutate(p, "supportPropose", data)
    item = p["assessments"][0]
    assert item["state"] == "proposed" and item["absoluteSpan"] == [1, 3]
    for reviewer in ("研究者", "Ｐｒｏｐｏｓｅｒ"):
        with pytest.raises(ValueError, match="自行"):
            decide(p, item, reviewer=reviewer)
    decide(p, item)
    sign(p)
    original = deepcopy(p)
    for key in ("drafts", "claims", "evidence", "figures", "assessments", "reviews"):
        p = deepcopy(original)
        if key == "drafts":
            p[key]["zh"] += "变化"
        elif key == "reviews":
            p[key]["文献"]["note"] = "changed"
        else:
            p.setdefault(key, []).append({})
        with pytest.raises(ValueError, match="批准版本"):
            domain.check_release(p)


def test_counterevidence_must_be_answered_and_not_overwritten():
    p, data, b = fixture()
    assessments.mutate(p, "supportPropose", data)
    decide(p, p["assessments"][0])
    counter = dict(data, evidence=b, relation="weakens")
    assessments.mutate(p, "supportPropose", counter)
    item = p["assessments"][-1]
    decide(p, item)
    with pytest.raises(ValueError, match="反证"):
        sign(p)
    with pytest.raises(ValueError, match="反证"):
        assessments.mutate(p, "supportPropose", counter)
    assessments.mutate(
        p,
        "supportRespond",
        {"id": item["id"], "decision": "preserved", "name": "TEST", "note": "Different context"},
    )
    sign(p)
    assert assessments.report(p)["covered"] == 1


@pytest.mark.parametrize("change", ["sameTextRevision", "withdraw", "tamper", "warning", "author"])
def test_binding_cannot_survive_material_change(change):
    p, data, _ = fixture()
    assessments.mutate(p, "supportPropose", data)
    decide(p, p["assessments"][0])
    if change == "sameTextRevision":
        c = p["claims"][0]
        domain.mutate(p, "revise", {"id": c["id"], "text": c["text"], "refs": c["refs"]}, None)
    elif change == "withdraw":
        domain.mutate(p, "revoke", {"id": data["evidence"]}, None)
    elif change == "tamper":
        p["sources"][0]["text"] += "改动"
    elif change == "warning":
        p["sources"][0]["warning"] = "原件变化"
    else:
        p["claims"][0]["author"] = "Checker"
    result = assessments.report(p)
    assert result["covered"] == 0 and result["history"][0]["state"] == "stale"


def test_model_can_only_propose_and_disputed_evidence_blocks():
    p, data, _ = fixture()
    p["calls"].append(
        {
            "id": "mock",
            "state": "returned",
            "completion": "complete",
            "provider": "mock",
            "model": "unit",
            "refs": [data["evidence"]],
        }
    )
    assessments.mutate(p, "supportPropose", dict(data, call="mock"))
    item = p["assessments"][0]
    assert item["state"] == "proposed" and item["assessor"]["kind"] == "model"
    decide(p, item, "disputed")
    with pytest.raises(ValueError, match="支持判定"):
        sign(p)
    assessments.mutate(p, "supportPropose", dict(data, relation="contextualizes"))
    decide(p, p["assessments"][-1])
    assert assessments.report(p)["covered"] == 0
    assessments.log_entry(
        p, {"kind": "论证跳步", "call": "mock", "author": "TEST", "reason": "test"}
    )
    assert assessments.audit_log(p)["notes"][0]["call"] == "mock"
    # Verify disputed specifically reports the disputed message before replacement.
    p2, data2, _ = fixture()
    assessments.mutate(p2, "supportPropose", data2)
    decide(p2, p2["assessments"][0], "disputed")
    assert any("争议" in iss["message"] for iss in assessments.report(p2)["issues"])


def test_approval_invalidated_by_figures_bibliography_topology_and_question():
    from apps.host import bibliography, chapters, figure_ir, figures, topology

    p, data, _ = fixture()
    assessments.mutate(p, "supportPropose", data)
    decide(p, p["assessments"][0])
    sign(p)
    approved = deepcopy(p)

    # figure_ir.create invalidates approval
    p1 = deepcopy(approved)
    figure_ir.create(p1, {"type": "argument_graph", "caption": "Arg graph", "alt": "alt"})
    assert p1["approved"] is None

    # figures.create invalidates approval
    p2 = deepcopy(approved)
    figures.create(
        p2,
        {
            "sources": [p2["sources"][0]["id"]],
            "metric": "matches",
            "term": "刻痕",
            "caption": "Count",
            "alt": "alt",
        },
    )
    assert p2["approved"] is None

    # bibliography binding invalidates approval
    p3 = deepcopy(approved)
    rec = {
        "id": "bib1",
        "title": "Example",
        "author": "Anon",
        "edition": "A",
        "library": "manual",
        "key": "k1",
        "version": "1",
        "doi": "",
        "date": "2026",
        "publisher": "",
        "container": "",
        "url": "",
    }
    bibliography.merge_records(p3, [rec])
    bibliography.bind(p3, {"source": p3["sources"][0]["id"], "id": "bib1"})
    assert p3["approved"] is None

    # topology relation change invalidates approval (needs >=2 claims)
    p4 = deepcopy(approved)
    b_ev = p4["evidence"][1]["id"]
    domain.mutate(p4, "claim", {"refs": [b_ev], "text": "Second claim."}, None)
    assert p4["approved"] is None

    p4_signed = deepcopy(p4)
    domain.mutate(
        p4_signed,
        "respond",
        {"id": p4_signed["claims"][1]["id"], "objection": "Scope?", "reply": "B only"},
        None,
    )
    assessments.mutate(
        p4_signed,
        "supportPropose",
        dict(data, claim=p4_signed["claims"][1]["id"], evidence=b_ev),
    )
    decide(p4_signed, p4_signed["assessments"][-1])
    for lang, body in (("zh", "甲本三道，乙本两道。"), ("en", "A three, B two.")):
        domain.mutate(
            p4_signed,
            "draft",
            {"lang": lang, "text": body + f"[[{data['evidence']}]][[{b_ev}]]"},
            None,
        )
    sign(p4_signed)
    assert p4_signed["approved"] is not None
    topology.change(
        p4_signed,
        "link",
        {
            "source": p4_signed["claims"][0]["id"],
            "target": p4_signed["claims"][1]["id"],
            "kind": "supports",
            "note": "linked",
            "author": "TEST",
        },
    )
    assert p4_signed["approved"] is None

    # Question/method change invalidates approval and makes assessment stale
    p5 = deepcopy(approved)
    domain.mutate(p5, "question", {"question": "Changed question?", "method": p5["method"]}, None)
    assert p5["approved"] is None
    assert assessments.report(p5)["covered"] == 0

    # Freeze after warning alters binding -> prior assessment stays stale
    p6 = deepcopy(approved)
    p6["sources"][0]["warning"] = "原件变动"
    domain.mutate(p6, "freeze", {"source": p6["sources"][0]["id"], "note": "Keep snapshot"}, None)
    assert p6["approved"] is None
    assert assessments.report(p6)["covered"] == 0

    # Chapter author conflict: confirming reviewer later authors a chapter covering the claim
    p7 = deepcopy(approved)
    chapters.apply(p7, "paperOutline", {})
    ch = p7["paper"]["chapters"][1]
    chapters.apply(
        p7,
        "chapterSave",
        {
            "id": ch["id"],
            "lang": "zh",
            "title": "论证",
            "author": "ｃｈｅｃｋｅｒ",
            "text": f"甲本三道。[[{data['evidence']}]]",
        },
    )
    assert assessments.report(p7)["covered"] == 0
    assert assessments.report(p7)["history"][0]["state"] == "stale"

    # Unreviewed referenced figure blocks formal=True export
    p8 = deepcopy(approved)
    figures.create(
        p8,
        {
            "sources": [p8["sources"][0]["id"]],
            "metric": "matches",
            "term": "刻痕",
            "caption": "Count",
            "alt": "alt",
        },
    )
    fid = p8["figures"][0]["id"]
    from apps.host import publishing

    p8["drafts"]["zh"] += f"\n\n{{{{fig:{fid}}}}}"
    with pytest.raises(ValueError, match="审查所引用的图形"):
        publishing.manuscript(p8, "zh", formal=True)


def test_workspace_support_gate_formal_export_and_history_restore(tmp_path):
    import os
    from pathlib import Path

    binary = (
        Path(__file__).resolve().parents[1]
        / "target"
        / "debug"
        / ("scriptorium-cli.exe" if os.name == "nt" else "scriptorium-cli")
    )
    if not binary.exists():
        pytest.skip("build the local Rust CLI for integration testing")
    ws = Workspace(tmp_path / "lib", tmp_path / "home", binary)
    p, data, b_ev = fixture()
    ws.save(p, "new", domain.uid())
    snap = ws.snapshot(p)

    def run(op, **payload):
        nonlocal snap
        result = ws.dispatch(
            {
                "id": p["id"],
                "op": op,
                "command": domain.uid(),
                "expected": snap["run"]["revision"],
                "data": payload,
            }
        )
        if isinstance(result, dict) and "run" in result:
            snap = result
        return result

    # Unapproved formal export blocked, draft export allowed
    with pytest.raises(ValueError, match="只能导出草稿"):
        run("export", format="md", lang="en", formal=True)
    assert b"DRAFT" in run("export", format="md", lang="en", formal=False)

    run("supportPropose", **data)
    sa_id = snap["work"]["support"]["items"][0]["id"]
    with pytest.raises(ValueError, match="自行"):
        run("supportReview", id=sa_id, reviewer="Proposer", decision="confirmed", note="nope")
    run("supportReview", id=sa_id, reviewer="Checker", decision="confirmed", note="ok")

    # Add confirmed counter-evidence -> blocks approve until responded
    run("supportPropose", **dict(data, evidence=b_ev, relation="weakens"))
    wk_id = next(x["id"] for x in snap["work"]["support"]["items"] if x["evidence"] == b_ev)
    run("supportReview", id=wk_id, reviewer="Checker", decision="confirmed", note="counter ok")
    for area in ("文献", "方法", "论证", "语言"):
        run("review", area=area, name="TEST", note="Synthetic")
    with pytest.raises(ValueError, match="反证"):
        run("approve", name="TEST")

    run("supportRespond", id=wk_id, decision="preserved", name="TEST", note="Scoped to A")
    for area in ("文献", "方法", "论证", "语言"):
        run("review", area=area, name="TEST", note="Synthetic")
    run("approve", name="TEST")
    approved_rev = snap["run"]["revision"]
    assert b"Approved" in run("export", format="md", lang="en", formal=True)

    # Restore an earlier revision clears approval, blocks formal export, allows draft export
    run("restore", revision=approved_rev - 2)
    assert snap["work"]["approved"] is None
    with pytest.raises(ValueError, match="只能导出草稿"):
        run("export", format="md", lang="en", formal=True)
    assert b"DRAFT" in run("export", format="md", lang="en", formal=False)
