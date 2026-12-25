"""Offline round-four chapter workflow, including real Rust persistence and mock model calls."""

import io
import json
import os
import zipfile
from pathlib import Path

import pytest

from apps.host import chapters, domain, providers, schedule
from apps.host.server import Workspace


def project():
    p = domain.new_project({"title": "校读", "question": "甲本如何描述刻痕？"})
    source = domain.source("甲本", "校样", "有三道刻痕。\n尚待核查。", "raw")
    domain.attach(p, [source])
    ev = domain.evidence(p, source, 0, 6)
    domain.mutate(p, "claim", {"refs": [ev["id"]], "text": "仅就甲稿可读到三道。"}, None)
    domain.mutate(
        p,
        "respond",
        {"id": p["claims"][0]["id"], "objection": "可能有缺失", "reply": "限甲本"},
        None,
    )
    return p


def payload(ch, lang="zh"):
    base = "甲本记载刻痕。" if lang == "zh" else "The witness records incisions."
    return {
        "id": ch["id"],
        "lang": lang,
        "title": ch[lang]["title"],
        "author": "Author",
        "text": base + "[[" + ch["refs"][0] + "]]",
    }


def test_paragraph_and_term_rules_and_changed_basis():
    p = project()
    chapters.apply(p, "paperOutline", {})
    ch = p["paper"]["chapters"][1]
    data = payload(ch)
    for body in (
        "[[bad]]",
        "伪引[[ffffffffffffffff]]",
        data["text"] + "\n\n无引文",
        data["text"][-20:],
    ):
        with pytest.raises(ValueError):
            chapters.apply(p, "chapterSave", dict(data, text=body))
    chapters.apply(p, "chapterSave", dict(data, text=data["text"] + "\n\n" + data["text"]))
    chapters.apply(
        p, "paperTerms", {"terms": [{"zh": "刻线", "en": "incision", "zhVariants": ["刻痕"]}]}
    )
    issues = [x for x in chapters.snapshot(p)["issues"] if x["paragraph"]]
    assert len({x["paragraph"] for x in issues}) == 2
    assert ch["zh"]["paragraphs"][0]["claimIds"] == [p["claims"][0]["id"]]
    domain.mutate(
        p, "revise", {"id": p["claims"][0]["id"], "text": "调整范围", "refs": ch["refs"]}, None
    )
    assert chapters.snapshot(p)["chapters"][1]["zh"]["stale"]
    chapters.apply(p, "paperOutline", {})
    assert ch["zh"]["text"] and chapters.snapshot(p)["chapters"][1]["zh"]["stale"]
    domain.mutate(p, "revoke", {"id": ch["refs"][0]}, None)
    with pytest.raises(ValueError, match="证据"):
        chapters.apply(p, "chapterSave", data)


def test_no_cross_language_or_stale_transfer_and_no_self_review():
    p = project()
    chapters.apply(p, "paperOutline", {})
    ch = p["paper"]["chapters"][1]
    chapters.apply(p, "chapterSave", payload(ch))
    for role in ("英文写作", "审稿"):
        providers.configure(
            p, {"role": role, "provider": "Ollama", "model": "mock", "budget": 0, "currency": "CNY"}
        )
    d = payload(ch, "en")
    chapters.apply(p, "chapterPlan", dict(d, mode="write"))
    preview = schedule.prepare(p)["preview"]
    assert "甲本记载刻痕。" not in preview
    with pytest.raises(ValueError, match="授权"):
        schedule.reserve(p, {"preview": preview, "consent": False, "limit": 0})
    assert not p["calls"]
    chapters.apply(p, "paperTerms", {"terms": [{"zh": "甲本", "en": "witness"}]})
    with pytest.raises(ValueError, match="已变化"):
        schedule.prepare(p)
    schedule.close(p, "stopped")
    chapters.apply(p, "chapterSave", d)
    ch["en"]["writer"] = ["Ollama", "mock"]
    with pytest.raises(ValueError, match="写作模型"):
        chapters.apply(p, "chapterPlan", dict(d, mode="review"))
    with pytest.raises(ValueError, match="作者"):
        chapters.apply(p, "chapterReview", dict(d, reviewer="author", decision="accept", note="ok"))


def test_persist_review_revise_release_restore_and_export(tmp_path, monkeypatch):
    binary = (
        Path(__file__).resolve().parents[1]
        / "target"
        / "debug"
        / ("scriptorium-cli.exe" if os.name == "nt" else "scriptorium-cli")
    )
    if not binary.exists():
        pytest.skip("build the local Rust CLI for integration testing")
    ws = Workspace(tmp_path / "lib", tmp_path / "home", binary)
    p = project()
    ws.save(p, "new", domain.uid())
    snap = ws.snapshot(p)

    def run(op, **data):
        nonlocal snap
        result = ws.dispatch(
            {
                "id": p["id"],
                "op": op,
                "command": domain.uid(),
                "expected": snap["run"]["revision"],
                "data": data,
            }
        )
        if isinstance(result, dict) and "run" in result:
            snap = result
        return result

    run("paperOutline")
    outline = snap["work"]["paper"]["chapters"]
    ch = outline[1]
    d = payload(ch)
    ref = "[[" + ch["refs"][0] + "]]"
    for i, role in enumerate(("主研", "中文写作", "审稿")):
        run("configure", provider="Ollama", role=role, model=f"mock-{i}", currency="CNY", budget=0)

    def mock(call, text):
        call.update(state="returned", cost=0)
        return {
            "via": "mock",
            "role": call["role"],
            "refs": call["refs"],
            "time": 1,
            "text": {"主研": "独立研读记录", "中文写作": d["text"], "审稿": "需限定版本"}[
                call["role"]
            ],
        }

    monkeypatch.setattr(providers, "invoke", mock)

    def request(mode, **extra):
        run("chapterPlan", id=ch["id"], lang="zh", mode=mode, **extra)
        preview = run("stepPreview")["preview"]
        if mode == "review":
            assert d["text"] in preview and "独立研读记录" not in preview
        if extra:
            assert "独立研读记录" in preview
        run("step", preview=preview, limit=0, consent=True)
        run("decide", decision="accept")
        return snap["work"]["completedQueues"][-1]["id"]

    research = request("research")
    q_res = snap["work"]["completedQueues"][-1]["chapter"]
    assert q_res["fingerprintMatch"] is True
    assert q_res["reusable"] is True
    assert q_res["staleReason"] is None

    writer = request("write", researchQueue=research)
    q_write = snap["work"]["completedQueues"][-1]["chapter"]
    assert q_write["fingerprintMatch"] is True
    assert q_write["reusable"] is True
    assert q_write["staleReason"] is None

    run("chapterSave", **d, queue=writer)
    # After saving the chapter, previous research/write queues no longer match its fingerprint.
    by_id = {q["id"]: q["chapter"] for q in snap["work"]["completedQueues"]}
    assert by_id[research]["fingerprintMatch"] is False
    assert by_id[research]["reusable"] is False
    assert by_id[research]["staleReason"]
    assert by_id[writer]["fingerprintMatch"] is False
    assert by_id[writer]["reusable"] is False

    review = request("review")
    by_id = {q["id"]: q["chapter"] for q in snap["work"]["completedQueues"]}
    assert by_id[review]["fingerprintMatch"] is True
    assert by_id[review]["reusable"] is True
    run("chapterReview", **d, reviewer="Reader", decision="revise", note="需限定版本", queue=review)
    with pytest.raises(ValueError, match="修改正文"):
        run("chapterSave", **d, response="改了")
    revised = dict(d, text="仅就甲本而言有刻痕。" + ref, response="补充范围")
    run("chapterSave", **revised)
    by_id = {q["id"]: q["chapter"] for q in snap["work"]["completedQueues"]}
    assert by_id[review]["fingerprintMatch"] is False
    assert by_id[review]["reusable"] is False
    assert by_id[review]["staleReason"]
    with pytest.raises(ValueError, match="过期"):
        run("chapterReview", **d, reviewer="Reader", decision="accept", note="ok", queue=review)
    for lang in ("zh", "en"):
        for c in outline:
            if lang != "zh" or c != ch:
                run("chapterSave", **payload(c, lang))
            run(
                "chapterReview",
                lang=lang,
                id=c["id"],
                reviewer="Reader",
                decision="accept",
                note="checked",
            )
        run("paperAssemble", lang=lang, title="校读" if lang == "zh" else "A reading")
    assert not snap["work"]["paper"]["issues"]
    run("supportPropose", claim=ch["claimIds"][0], evidence=ch["refs"][0], assessor="Test proposer",
        relation="supports", claimType="reconstruction", rationale="test relation")
    assessment = snap["work"]["support"]["items"][0]["id"]
    with pytest.raises(ValueError, match="作者"):
        run("supportReview", id=assessment, reviewer="Author", decision="confirmed", note="test")
    run("supportReview", id=assessment, reviewer="Test verifier", decision="confirmed", note="test")
    for area in ("文献", "方法", "论证", "语言"):
        run("review", area=area, name="Researcher", note="checked")
    run("approve", name="Researcher")
    approved = snap["run"]["revision"]
    for lang in ("zh", "en"):
        assert b"## " in run("export", format="md", lang=lang)
        with zipfile.ZipFile(io.BytesIO(run("export", format="docx", lang=lang))) as doc:
            assert b"document" in doc.read("word/document.xml")
    with zipfile.ZipFile(io.BytesIO(run("export", format="zip"))) as archive:
        assert json.loads(archive.read("support-assessments.json"))["covered"] == 1
        record = json.loads(archive.read("chapters.json"))
        index = json.loads(archive.read("zh/manuscript.json"))["chapters"]
        assert index[1]["paragraphs"][0]["refs"] == ch["refs"]
        assert record["chapters"][1]["zh"]["history"][0]["review"]["queue"] == review
    with zipfile.ZipFile(io.BytesIO(run("export", format="summary"))) as archive:
        assert "chapters.json" not in archive.namelist()
        assert "support-assessments.json" not in archive.namelist()
    with pytest.raises(ValueError, match="只能导出草稿"):
        run("figureIrCreate", type="argument_graph", caption="Synthetic", alt="test")
        run("export", format="md", lang="zh", formal=True)
    run("draft", lang="zh", text="另行编辑。" + ref)
    assert not snap["work"]["approved"] and not snap["work"]["paper"]["assembled"]["zh"]
    with pytest.raises(ValueError, match="覆盖"):
        run("paperAssemble", lang="zh", title="校读")
    run("restore", revision=approved)
    assert snap["work"]["paper"]["assembled"]["zh"] and not snap["work"]["approved"]


def test_outline_groups_evidence_and_limits_scope():
    p = project()
    ev = domain.evidence(p, p["sources"][0], 7, 11)
    domain.mutate(p, "claim", {"refs": [ev["id"]], "text": "第二句留待核查"}, None)
    chapters.apply(p, "paperOutline", {})
    intro, first, second, end = p["paper"]["chapters"]
    assert len(intro["refs"]) == len(end["refs"]) == 2
    data = payload(intro)
    data["text"] += "\n\n核查第二句。[[" + ev["id"] + "]]"
    chapters.apply(p, "chapterSave", data)
    assert [x["claimIds"] for x in intro["zh"]["paragraphs"]] == [
        first["claimIds"],
        second["claimIds"],
    ]
    chapters.apply(p, "paperOutline", {"introClaimIds": second["claimIds"]})
    assert chapters.snapshot(p)["chapters"][0]["zh"]["stale"]
    with pytest.raises(ValueError, match="越界"):
        chapters.apply(p, "chapterSave", data)
