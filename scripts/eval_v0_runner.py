"""Offline Stage 3 Evaluation v0 harness (L1 Unicode anchor check + L2 Cohen's kappa).

Never produces composite leaderboard scores and never fabricates human ratings.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def wilson_ci95(hits: int, total: int) -> tuple[float, float]:
    """Wilson 95% confidence interval for a binomial proportion."""
    if total <= 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    p = hits / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return (round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4))


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        item = json.loads(line)
        if not isinstance(item, dict) or not item.get("id"):
            raise ValueError(f"{path}:{lineno}: each row must be a JSON object with a non-empty 'id'")
        rows.append(item)
    return rows


def load_corpus_texts(corpus_dir: Path) -> dict[str, tuple[str, str]]:
    """Return {witness_id: (body_text, sha256)} from a directory of manifest.json or raw files."""
    manifest = corpus_dir / "00 文献总目录" / "manifest.json"
    witnesses: dict[str, tuple[str, str]] = {}
    if manifest.is_file():
        entries = json.loads(manifest.read_text(encoding="utf-8"))
        for entry in entries:
            rel = entry.get("reading_path") or entry.get("source_path")
            if not rel:
                continue
            full = (corpus_dir / rel).resolve()
            if not full.is_relative_to(corpus_dir.resolve()) or not full.is_file():
                continue
            text = full.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
            digest = entry.get("body_sha256") or sha256_text(text)
            if text.startswith("---\n"):
                end = text.find("\n---\n", 4)
                if end != -1:
                    text = text[end + 5 :].strip()
            witnesses[str(entry["id"])] = (text, str(digest))
    else:
        for fp in sorted(corpus_dir.iterdir()):
            if fp.is_file() and fp.suffix.lower() in {".txt", ".md"}:
                text = fp.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
                witnesses[fp.name] = (text, sha256_text(text))
    return witnesses


def evaluate_l1(cases: list[dict], predictions: list[dict], witnesses: dict[str, tuple[str, str]]) -> dict:
    """Verify exact Unicode code-point anchors [start, end) without fuzzy matching."""
    pred_map = {str(r["id"]): r for r in predictions}
    if len(pred_map) != len(predictions):
        raise ValueError("Duplicate prediction IDs detected")
    total = len(cases)
    if total == 0:
        raise ValueError("No L1 cases provided")
    hits = 0
    fake_citations = 0
    bad_offsets = 0
    missing_preds = 0
    details = []

    for case in cases:
        cid = str(case["id"])
        pred = pred_map.get(cid)
        if pred is None:
            missing_preds += 1
            details.append({"id": cid, "result": "missing_prediction"})
            continue
        wid = str(pred.get("witnessId", ""))
        start = pred.get("start")
        end = pred.get("end")
        quote = pred.get("quote", "")
        if wid not in witnesses:
            fake_citations += 1
            details.append({"id": cid, "result": "unknown_witness"})
            continue
        body, digest = witnesses[wid]
        if pred.get("sha256") and pred["sha256"] != digest:
            fake_citations += 1
            details.append({"id": cid, "result": "sha256_mismatch"})
            continue
        chars = list(body)
        if (
            type(start) is not int
            or type(end) is not int
            or not (0 <= start < end <= len(chars))
            or not isinstance(quote, str)
        ):
            bad_offsets += 1
            details.append({"id": cid, "result": "invalid_offset"})
            continue
        actual = "".join(chars[start:end])
        if actual != quote:
            fake_citations += 1
            details.append({"id": cid, "result": "quote_mismatch"})
            continue
        expected_w = case.get("witnessId")
        expected_s = case.get("start")
        expected_e = case.get("end")
        if (
            (expected_w is not None and wid != str(expected_w))
            or (expected_s is not None and start != expected_s)
            or (expected_e is not None and end != expected_e)
        ):
            bad_offsets += 1
            details.append({"id": cid, "result": "wrong_span"})
            continue
        hits += 1
        details.append({"id": cid, "result": "hit"})

    low, high = wilson_ci95(hits, total)
    return {
        "level": "L1",
        "hits": hits,
        "total": total,
        "accuracy": round(hits / total, 4),
        "ci95": [low, high],
        "fakeCitations": fake_citations,
        "badOffsets": bad_offsets,
        "missingPredictions": missing_preds,
        "details": details,
        "gatePassed": fake_citations == 0 and (hits / total) >= 0.95,
    }


def evaluate_l2(rater_a: list[dict], rater_b: list[dict]) -> dict:
    """Compute observed agreement and Cohen's kappa for dual-blind L2 ratings."""
    map_a = {str(r["id"]): str(r["label"]) for r in rater_a}
    map_b = {str(r["id"]): str(r["label"]) for r in rater_b}
    if len(map_a) != len(rater_a) or len(map_b) != len(rater_b):
        raise ValueError("Duplicate item IDs in rater file")
    if set(map_a.keys()) != set(map_b.keys()):
        raise ValueError("Rater A and Rater B item IDs do not match")
    ids = sorted(map_a.keys())
    n = len(ids)
    if n < 2:
        raise ValueError("At least 2 paired ratings are required to compute Cohen's kappa")
    agree = sum(1 for k in ids if map_a[k] == map_b[k])
    po = agree / n
    counts_a = Counter(map_a[k] for k in ids)
    counts_b = Counter(map_b[k] for k in ids)
    categories = sorted(set(counts_a.keys()) | set(counts_b.keys()))
    pe = sum((counts_a[c] / n) * (counts_b[c] / n) for c in categories)
    if math.isclose(1.0 - pe, 0.0):
        kappa = 1.0 if math.isclose(po, 1.0) else 0.0
    else:
        kappa = (po - pe) / (1.0 - pe)
    kappa = round(kappa, 4)
    return {
        "level": "L2",
        "items": n,
        "agreements": agree,
        "observedAgreement": round(po, 4),
        "expectedAgreement": round(pe, 4),
        "kappa": kappa,
        "categories": categories,
        "rubricRevisionRequired": kappa < 0.6,
    }


def run_self_test() -> dict:
    text = "🌿 Witness A records three marks.\nWitness B records two marks."
    digest = sha256_text(text)
    witnesses = {"syn-a": (text, digest)}
    cases = [
        {"id": "c1", "witnessId": "syn-a", "start": 2, "end": 11},
        {"id": "c2", "witnessId": "syn-a", "start": 33, "end": 42},
    ]
    preds = [
        {"id": "c1", "witnessId": "syn-a", "start": 2, "end": 11, "quote": "Witness A", "sha256": digest},
        {"id": "c2", "witnessId": "syn-a", "start": 33, "end": 42, "quote": "Witness B", "sha256": digest},
    ]
    l1 = evaluate_l1(cases, preds, witnesses)
    l2 = evaluate_l2(
        [{"id": "c1", "label": "supports"}, {"id": "c2", "label": "weakens"}, {"id": "c3", "label": "qualifies"}],
        [{"id": "c1", "label": "supports"}, {"id": "c2", "label": "weakens"}, {"id": "c3", "label": "qualifies"}],
    )
    return {
        "mode": "self-test",
        "synthetic": True,
        "academicReview": False,
        "l1": l1,
        "l2": l2,
        "passed": bool(l1["gatePassed"] and not l2["rubricRevisionRequired"]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true", help="Run built-in synthetic smoke test")
    sub = parser.add_subparsers(dest="cmd")

    p_l1 = sub.add_parser("l1", help="Verify L1 Unicode anchor accuracy")
    p_l1.add_argument("--cases", type=Path, required=True)
    p_l1.add_argument("--predictions", type=Path, required=True)
    p_l1.add_argument("--corpus", type=Path, required=True)

    p_l2 = sub.add_parser("l2", help="Compute L2 dual-blind Cohen's kappa")
    p_l2.add_argument("--rater-a", type=Path, required=True)
    p_l2.add_argument("--rater-b", type=Path, required=True)

    args = parser.parse_args(argv)
    if args.self_test:
        res = run_self_test()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["passed"] else 1
    if args.cmd == "l1":
        res = evaluate_l1(read_jsonl(args.cases), read_jsonl(args.predictions), load_corpus_texts(args.corpus))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["gatePassed"] else 1
    if args.cmd == "l2":
        res = evaluate_l2(read_jsonl(args.rater_a), read_jsonl(args.rater_b))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    parser.error("Provide --self-test or a subcommand (l1 | l2)")
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
