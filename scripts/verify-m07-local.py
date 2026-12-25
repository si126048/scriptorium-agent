"""Read-only local C01 witness checks. No models, no network, no simulated reviewers."""

from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.host import domain, methods, readings


def verify(root):
    entries = domain.catalog(root)
    p = domain.new_project(
        {"title": "C01 M07 engineering fixture", "question": "第一条中词序异文支持多大范围的解释？"}
    )
    # Engineering hypotheses used to exercise the interface, not a textual verdict.
    hypotheses = [
        ("1845 Notizbuch", "sinnlich menschliche Tätigkeit", "词序变化或改变强调重点。"),
        ("1888 Engels", "menschliche sinnliche Thätigkeit", "词序变化或不影响相邻论旨。"),
    ]
    refs = []
    for title, phrase, claim in hypotheses:
        entry = next(e for e in entries if title in e["title"])
        source = domain.from_library(root, entry["id"], entries)[0]
        domain.attach(p, [source])
        start = source["text"].index(phrase)
        ref = domain.evidence(p, source, start, start + len(phrase))["id"]
        refs.append(ref)
        domain.mutate(p, "claim", {"text": claim, "refs": [ref]}, None)
    domain.check_library(p, root)
    case = {
        "methodId": "M07",
        "scope": "仅限两份本地德文见证第一条，未经校勘版确认",
        "categories": dict.fromkeys(refs, "primary"),
        "positions": [
            {
                "claimId": claim["id"],
                "level": "hypothesis",
                "reason": "将本稿词序作为待检线索，不推断编者意图。",
                "challenge": "对照另一版措辞，检查邻近语境是否支持相反解释。",
                "counterRefs": [refs[1 - i]],
                "queries": ["Praxis", "Materialismus"],
            }
            for i, claim in enumerate(p["claims"])
        ],
    }
    draft = deepcopy(case)
    draft["positions"][0]["counterRefs"] = []
    incomplete = readings.save(p, draft)
    assert readings.assess(p, incomplete)["state"] == "needsEvidence"
    found = readings.ranked_search(
        p, {"cardId": incomplete["id"], "claimId": p["claims"][0]["id"]}, root
    )
    record = p["readingSearches"][-1]
    assert len(p["evidence"]) == 2 and not p["calls"]
    if record["unavailable"] or len(found["hits"]) < 2:
        raise ValueError("C01 scope failed integrity or hit checks")
    card = readings.save(p, dict(case, previous=incomplete["id"]))
    gate = methods.evaluate_eligibility(p, refs, method_id="M07", card_id=card["id"])
    assert gate["allowed"] and not gate["validated"]
    domain.mutate(p, "revoke", {"id": refs[0]}, None)
    assert readings.assess(p, card)["state"] == "stale"
    return {
        "scope": "C01-local-engineering-only",
        "checked": record["verifiedDocs"],
        "matchedVersions": record["matchedVersions"],
        "scopeHash": record["scopeHash"],
        "topScores": [hit["score"] for hit in found["hits"]],
        "engineering": "pass",
        "methodVersion": card["version"],
        "validated": False,
        "academicReview": "blocked",
        "modelCalls": len(p["calls"]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", required=True, type=Path)
    print(json.dumps(verify(parser.parse_args().corpus.resolve(strict=True)), indent=2))
