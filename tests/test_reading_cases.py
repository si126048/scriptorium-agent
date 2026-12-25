"""No model, network, private library or scholarly approval in these cases."""

import json
import os
from copy import deepcopy
from pathlib import Path

import pytest

from apps.host import context_compiler, domain, methods, readings
from apps.host.server import Workspace


def fixture(second="乙本记载两道刻痕。"):
    p = domain.new_project({"title": "合成样例", "question": "两稿能否互证？"})
    refs = []
    for i, body in enumerate(("甲本记录三道刻痕。", second)):
        source = domain.source(f"文稿{i}", f"版本{i}", body, domain.digest(body))
        domain.attach(p, [source])
        ref = domain.evidence(p, source, 0, len(body))["id"]
        refs.append(ref)
        domain.mutate(
            p, "claim", {"text": ["刻痕可能是三道。", "刻痕可能只有两道。"][i], "refs": [ref]}, None
        )
    return p, {
        "methodId": "M07",
        "scope": "仅对照两稿的字面，不推断器物实况",
        "categories": dict.fromkeys(refs, "primary"),
        "positions": [
            {
                "claimId": c["id"],
                "level": "hypothesis",
                "reason": "稿本文字",
                "challenge": "另一稿本的数词不同",
                "counterRefs": [refs[1 - i]],
                "queries": ["刻痕", "拓片"],
            }
            for i, c in enumerate(p["claims"])
        ],
    }


def check(p, card):
    return methods.evaluate_eligibility(p, card["refs"], method_id="M07", card_id=card["id"])


def test_scope_counterevidence_and_method_limits():
    p, d = fixture()
    card = readings.save(p, d)
    result = check(p, card)
    assert result["allowed"] and not result["validated"] and result["academicReview"] == "blocked"
    assert not methods.evaluate_eligibility(p, card["refs"], method_id="M00")["allowed"]
    assert not methods.evaluate_eligibility(p, card["refs"], method_id="M07")["allowed"]
    assert not methods.evaluate_eligibility(
        p, card["refs"] * 2, method_id="M07", card_id=card["id"]
    )["allowed"]
    pack = context_compiler.compile_context_pack(
        p, "主研", "对比", card["refs"], method_id="M07", card_id=card["id"]
    )
    assert "counterRefs" in pack.prompt_text and len(pack.layers["C4"]) == 2
    assert pack.layers["C2"]["reading"]["validated"] is False
    with pytest.raises(ValueError, match="反证"):
        context_compiler.compile_context_pack(
            p, "主研", "对比", card["refs"][:1], method_id="M07", card_id=card["id"]
        )
    with pytest.raises(ValueError, match="自行声明"):
        readings.save(p, dict(d, validated=True))
    with pytest.raises(ValueError, match="同一引文"):
        bad = deepcopy(d)
        bad["positions"][0]["counterRefs"] = [card["refs"][0]]
        readings.save(p, bad)
    revised = readings.save(p, dict(d, previous=card["id"]))
    assert not check(p, card)["allowed"] and check(p, revised)["allowed"]
    domain.mutate(p, "revoke", {"id": card["refs"][0]}, None)
    assert readings.assess(p, revised)["state"] == "stale"


def test_frozen_witness_is_not_a_fresh_source():
    p, d = fixture()
    p["sources"][1]["frozen"] = {"note": "historical"}
    card = readings.save(p, d)
    result = check(p, card)
    assert not result["allowed"] and "历史快照" in "".join(result["refuseReasons"])


@pytest.mark.parametrize(
    "problem", ["same_text", "editorial", "no_counter", "tamper", "revision", "scope", "artifact"]
)
def test_boundaries(problem):
    p, d = fixture("甲本记录 三道刻痕。" if problem == "same_text" else "乙稿记载两道刻痕。")
    if problem == "editorial":
        d["categories"][p["evidence"][0]["id"]] = "editorial"
    if problem == "no_counter":
        d["positions"][1]["counterRefs"] = []
    card = readings.save(p, d)
    if problem == "tamper":
        p["sources"][0]["text"] += "追加内容不在引文范围"
    if problem == "artifact":
        p["sources"][0]["original"] = "altered"
    if problem == "revision":
        p["claims"][1]["text"] = "已另作解释"
    if problem == "scope":
        p["question"] = "不同问题"
    assert not check(p, card)["allowed"]
    assert not check(p, card)["validated"]


def library(root):
    folder = root / "00 文献总目录"
    folder.mkdir(parents=True)
    entries = []
    for key, text in (
        ("a", "先有刻痕。\n另有拓片与刻痕互证。"),
        ("b", "另见刻痕。"),
        ("c", "无关文字。"),
    ):
        path = root / (key + ".md")
        path.write_text(text, encoding="utf8", newline="\n")
        entries.append(
            {
                "id": key,
                "edition": key,
                "title": key,
                "reading_path": path.name,
                "source_path": path.name,
                "body_sha256": domain.digest(text),
                "sha256": domain.digest(text),
            }
        )
    (folder / "manifest.json").write_text(json.dumps(entries), encoding="utf8")


def test_rank_integrity_and_missing_vs_not_found(tmp_path):
    library(tmp_path)
    p, d = fixture()
    d["positions"][0]["counterRefs"] = []
    card = readings.save(p, d)
    query = {"cardId": card["id"], "claimId": p["claims"][0]["id"]}
    result = readings.ranked_search(p, query, tmp_path)
    hits = result["hits"]
    assert [(hit["doc"], hit["score"]) for hit in hits] == [("a", 21), ("b", 11)]
    assert hits[0]["line"] == 2
    assert "quote" not in p["readingSearches"][0]["results"][0]
    assert len(p["evidence"]) == 2 and not check(p, card)["allowed"]
    readings.ranked_search(p, dict(query, docs=["c"]), tmp_path)
    assert p["readingSearches"][-1]["outcome"] == "noMatchInScope"
    (tmp_path / "c.md").unlink()
    readings.ranked_search(p, dict(query, docs=["c"]), tmp_path)
    assert p["readingSearches"][-1]["outcome"] == "incomplete"
    payload = {"searchId": result["searchId"], "index": 0, "hit": hits[0]}
    with pytest.raises(ValueError, match="改变"):
        readings.extract(p, dict(payload, hit=dict(hits[0], quote="改写")), tmp_path)
    (tmp_path / "a.md").write_text("changed")
    with pytest.raises(ValueError, match="原始文件"):
        readings.extract(p, payload, tmp_path)
    assert len(p["evidence"]) == 2
    readings.extract(p, dict(payload, index=1, hit=hits[1]), tmp_path)
    assert len(p["evidence"]) == 3 and not check(p, card)["allowed"]
    assert p["readingSearches"][0]["results"][1]["evidence"] == p["evidence"][-1]["id"]
    assert not p["calls"]


def test_reading_bridge_isolated_restore(tmp_path):
    binary = (
        Path(__file__).resolve().parents[1]
        / "target"
        / "debug"
        / ("scriptorium-cli.exe" if os.name == "nt" else "scriptorium-cli")
    )
    if not binary.exists():
        pytest.skip("Rust CLI not built")
    root = tmp_path / "library"
    library(root)
    ws = Workspace(root, tmp_path / "workspace", binary)
    p, d = fixture()
    ws.save(p, "new", domain.uid())
    original = p["rev"]
    snap = ws.snapshot(p)

    def run(op, data):
        nonlocal snap
        res = ws.dispatch(
            {
                "op": op,
                "command": domain.uid(),
                "id": p["id"],
                "expected": snap["run"]["revision"],
                "data": data,
            }
        )
        if "run" in res:
            snap = res
        return res

    card = run("readingSave", d)["work"]["readingCards"][0]
    args = {"methodId": "M07", "cardId": card["id"], "refs": card["refs"]}
    assert run("methodCheck", args)["allowed"]
    with pytest.raises(ValueError, match="不能用于模型调用"):
        run("invoke", dict(args, role="主研"))
    assert not snap["work"]["calls"]
    assert "experimentalReading" in run("contextPreview", dict(args, role="主研"))["text"]
    page = run("readingSearch", {"cardId": card["id"], "claimId": p["claims"][0]["id"]})[
        "readingCandidates"
    ]
    run("readingExtract", {"searchId": page["searchId"], "index": 0, "hit": page["hits"][0]})
    assert len(snap["evidence"]) == 3 and not snap["work"]["calls"]
    run("restore", {"revision": original})
    assert not snap["work"]["readingCards"] and not snap["work"]["readingSearches"]
    assert not run("methodCheck", args)["allowed"]
