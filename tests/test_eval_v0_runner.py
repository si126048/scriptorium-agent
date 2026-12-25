"""Offline unit tests for Stage 3 eval v0 runner (L1 Unicode anchors & L2 Cohen's kappa)."""

from __future__ import annotations

import pytest

from scripts import eval_v0_runner as ev


def test_self_test_passes():
    res = ev.run_self_test()
    assert res["synthetic"] is True
    assert res["academicReview"] is False
    assert res["passed"] is True
    assert res["l1"]["fakeCitations"] == 0
    assert res["l1"]["ci95"][0] <= res["l1"]["accuracy"] <= res["l1"]["ci95"][1]


def test_l1_detects_exact_hits_fake_citations_and_bad_offsets():
    body = "🌿甲本三道刻痕。"
    digest = ev.sha256_text(body)
    witnesses = {"w1": (body, digest)}
    cases = [
        {"id": "1", "witnessId": "w1", "start": 1, "end": 7},
        {"id": "2", "witnessId": "w1", "start": 1, "end": 5},
        {"id": "3", "witnessId": "w1", "start": 1, "end": 3},
    ]
    preds = [
        {"id": "1", "witnessId": "w1", "start": 1, "end": 7, "quote": "甲本三道刻痕", "sha256": digest},
        {"id": "2", "witnessId": "w1", "start": 1, "end": 5, "quote": "伪造引文", "sha256": digest},
        {"id": "3", "witnessId": "w1", "start": 1, "end": 99, "quote": "越界", "sha256": digest},
    ]
    res = ev.evaluate_l1(cases, preds, witnesses)
    assert res["hits"] == 1
    assert res["total"] == 3
    assert res["fakeCitations"] == 1
    assert res["badOffsets"] == 1
    assert res["gatePassed"] is False


def test_l2_cohens_kappa_and_id_mismatch():
    perfect = ev.evaluate_l2(
        [{"id": "a", "label": "supports"}, {"id": "b", "label": "weakens"}],
        [{"id": "a", "label": "supports"}, {"id": "b", "label": "weakens"}],
    )
    assert perfect["kappa"] == 1.0
    assert perfect["rubricRevisionRequired"] is False

    low = ev.evaluate_l2(
        [
            {"id": "1", "label": "supports"},
            {"id": "2", "label": "supports"},
            {"id": "3", "label": "weakens"},
            {"id": "4", "label": "weakens"},
        ],
        [
            {"id": "1", "label": "supports"},
            {"id": "2", "label": "weakens"},
            {"id": "3", "label": "supports"},
            {"id": "4", "label": "weakens"},
        ],
    )
    assert low["kappa"] == 0.0
    assert low["rubricRevisionRequired"] is True

    with pytest.raises(ValueError, match="do not match"):
        ev.evaluate_l2(
            [{"id": "1", "label": "supports"}, {"id": "2", "label": "weakens"}],
            [{"id": "1", "label": "supports"}, {"id": "3", "label": "weakens"}],
        )
