"""Local, evidence-bound M07 reading cards. No automated scholarly validation."""

from __future__ import annotations

import json
import unicodedata

from scriptorium.plugin.security import has_credentials

from . import domain as dom
from . import sources

CATEGORIES = ("primary", "translation", "editorial", "secondary")
LEVELS = ("paraphrase", "reconstruction", "hypothesis")


def fingerprint(obj):
    return dom.digest(json.dumps(obj, sort_keys=True, ensure_ascii=False))


def normalized(text):
    return "".join(unicodedata.normalize("NFKC", text).casefold().split())


def anchor(p, ref, cache):
    e = dom.pick(p["evidence"], ref)
    src = dom.pick(p["sources"], e["source"])
    dom.require(dom.current(p, e), "引用已失效、撤销或馆藏版本异常")
    dom.require(
        0 <= e["start"] < e["end"] <= len(src["text"]) and e["quote"].strip(), "原文定位无效"
    )
    if src["id"] not in cache:
        dom.require(dom.digest(src["text"]) == src["hash"], "全文快照哈希不符")
        identity = sources.identity_card(src)
        stored = src.get("identity")
        dom.require(
            stored
            and stored["work"] == identity["work"]
            and stored["expression"] == identity["expression"]
            and stored["artifact"] == identity["artifact"]
            and stored["witness"]["id"] == identity["witness"]["id"],
            "来源身份不一致",
        )
        cache[src["id"]] = {
            "source": src["id"],
            "work": identity["work"]["id"],
            "expression": identity["expression"]["id"],
            "edition": src["edition"],
            "witness": identity["witness"]["id"],
            "artifact": identity["artifact"]["id"],
            "original": src["original"],
            "textHash": src["hash"],
            "normalizedHash": dom.digest(normalized(src["text"])),
            "catalog": src.get("catalog"),
            "offset": src.get("offset", 0),
            "mode": "frozen"
            if src.get("frozen")
            else "catalog"
            if src.get("catalog")
            else "snapshot",
        }
    return {
        **cache[src["id"]],
        "start": e["start"],
        "end": e["end"],
        "quoteHash": dom.digest(normalized(e["quote"])),
        "line": e["line"],
    }


def usable_text(data, key, limit):
    text = dom.field(data, key, limit)
    dom.require(not has_credentials(text) and "\x00" not in text, "请检查敏感信息或非法字符")
    return text


def save(p, data):
    from .methods import METHOD_SPECS

    dom.require(not ({"validated", "status", "review"} & set(data)), "研读卡不能自行声明评审状态")
    dom.require(data["methodId"] == "M07", "当前研读卡只支持 M07")
    rows = data["positions"]
    dom.require(isinstance(rows, list) and len(rows) == 2, "需要两项竞争解释")
    positions = []
    refs = []
    for row in rows:
        claim = dom.pick(p["claims"], row["claimId"])
        dom.require(claim["state"] not in ("stale", "rejected"), "请先修订失效或撤回的主张")
        dom.require(row["level"] in LEVELS, "未知解释层级")
        counter = row.get("counterRefs", [])
        queries = row.get("queries", [])
        dom.require(
            isinstance(counter, list)
            and all(isinstance(r, str) for r in counter)
            and len(set(counter)) == len(counter),
            "反证编号无效或重复",
        )
        dom.require(isinstance(queries, list) and len(queries) <= 5, "每项最多五个补证短语")
        phrases = list(dict.fromkeys(usable_text({"q": x}, "q", 80) for x in queries))
        dom.require(counter or phrases, "缺少反证时须提供补证短语")
        dom.require(
            not set(counter).intersection(claim["refs"]), "不可用同一引文同时支持和反驳同一主张"
        )
        positions.append(
            {
                "claimId": claim["id"],
                "claimText": claim["text"],
                "claimHash": fingerprint(claim),
                "level": row["level"],
                "supportRefs": list(claim["refs"]),
                "counterRefs": list(counter),
                "reason": usable_text(row, "reason", 1600),
                "challenge": usable_text(row, "challenge", 1600),
                "queries": phrases,
            }
        )
        refs.extend([*claim["refs"], *counter])
    dom.require(
        len({normalized(r["claimText"]) for r in positions}) == 2, "竞争解释不能是同一主张的重复"
    )
    refs = list(dict.fromkeys(refs))
    dom.require(1 <= len(refs) <= 12, "单张研读卡需要 1–12 条引文")
    categories = data["categories"]
    dom.require(
        isinstance(categories, dict)
        and set(categories) == set(refs)
        and all(v in CATEGORIES for v in categories.values()),
        "请为每条引文明确证据类别",
    )
    cache = {}
    anchors = {ref: anchor(p, ref, cache) for ref in refs}
    card = {
        "schema": "ReadingCard/1",
        "id": dom.uid(),
        "methodId": "M07",
        "version": METHOD_SPECS["M07"].version,
        "revision": p["rev"] + 1,
        "question": p["question"],
        "method": p["method"],
        "refs": refs,
        "scope": usable_text(data, "scope", 800),
        "categories": dict(categories),
        "positions": positions,
        "anchors": anchors,
        "validated": False,
    }
    if data.get("previous"):
        previous = dom.pick(p.get("readingCards", []), data["previous"])
        dom.require(
            not any(c.get("previous") == previous["id"] for c in p["readingCards"]),
            "请基于最新版本修订",
        )
        card["previous"] = previous["id"]
    p.setdefault("readingCards", []).append(card)
    return card


def assess(p, card, cache=None):
    from .methods import METHOD_SPECS

    cache = {} if cache is None else cache
    stale, gaps = [], []
    if card["question"] != p["question"] or card["method"] != p["method"]:
        stale.append("研究问题或方法已改变")
    if card["version"] != METHOD_SPECS["M07"].version:
        stale.append("方法版本已更新")
    if any(c.get("previous") == card["id"] for c in p.get("readingCards", [])):
        stale.append("已有新版研读卡")
    for ref in card["refs"]:
        try:
            if anchor(p, ref, cache) != card["anchors"][ref]:
                stale.append(f"{ref} 来源或定位已改变")
        except ValueError as exc:
            stale.append(f"{ref} {exc}")
    anchors = card["anchors"]
    if any(a["mode"] == "frozen" for a in anchors.values()):
        gaps.append("历史快照只能回查，须重新核验馆藏原件才能用于本轮 M07")
    direct = {r for r in anchors if card["categories"][r] in ("primary", "translation")}
    supports = []
    for i, row in enumerate(card["positions"], 1):
        claim = next((c for c in p["claims"] if c["id"] == row["claimId"]), None)
        if fingerprint(claim) != row["claimHash"]:
            stale.append(f"解释 {i} 关联主张已修订")
        base = [anchors[r] for r in row["supportRefs"] if r in direct]
        supports.append(base)
        if not base:
            gaps.append(f"解释 {i} 缺少原文或译文依据")
        rivals = [anchors[r] for r in row["counterRefs"] if r in direct]
        if not any(
            all(
                c["quoteHash"] != a["quoteHash"]
                and not (
                    c["normalizedHash"] == a["normalizedHash"]
                    and c["start"] < a["end"]
                    and a["start"] < c["end"]
                )
                for a in base
            )
            for c in rivals
        ):
            gaps.append(f"解释 {i} 仍需与正证不重复的反证材料")
    if not any(
        a["witness"] != b["witness"]
        and a["normalizedHash"] != b["normalizedHash"]
        and (a["original"] != b["original"] or a["offset"] != b["offset"])
        and normalized(a["edition"]) != normalized(b["edition"])
        and a["edition"] != "版本未核"
        and b["edition"] != "版本未核"
        for a in supports[0]
        for b in supports[1]
    ):
        gaps.append("两项解释须分别锚定可区分的见证版本，改名副本不能计数")
    return {
        "state": "stale" if stale else "needsEvidence" if gaps else "eligible",
        "validated": False,
        "refuseReasons": stale + gaps,
        "gaps": gaps,
    }


def snapshot(p):
    cache = {}
    return [{**card, **assess(p, card, cache)} for card in p.get("readingCards", [])]


def context(card):
    return {
        "method": "M07",
        "version": card["version"],
        "scope": card["scope"],
        "validated": False,
        "categories": card["categories"],
        "positions": card["positions"],
        "limits": "仅供竞争解释对读。证据类别、反证关联和解释由研究者提出，未经学术验证。",
    }


def ranked_search(p, data, root):
    from .search import passage, passage_window

    card = dom.pick(p.get("readingCards", []), data["cardId"])
    dom.require(assess(p, card)["state"] != "stale", "研读卡已失效，请先修订")
    row = next((x for x in card["positions"] if x["claimId"] == data["claimId"]), None)
    dom.require(row and row["queries"], "该解释没有登记补证短语")
    queries = row["queries"]
    entries = dom.catalog(root)
    dom.require(len({e["id"] for e in entries}) == len(entries), "馆藏目录标识重复")
    requested = data.get("docs")
    if requested is not None:
        dom.require(
            isinstance(requested, list)
            and requested
            and all(isinstance(x, str) for x in requested),
            "请选择目录条目",
        )
        entries = [dom.pick(entries, key) for key in dict.fromkeys(requested)]
    dom.require(entries, "馆藏目录为空")
    known = {a["normalizedHash"] for a in card["anchors"].values()}
    ranked, unavailable, scope = [], [], []
    for entry in entries:
        scope.append({k: entry.get(k) for k in ("id", "sha256", "body_sha256", "edition")})
        try:
            # A missing or altered original cannot count as a successful negative search.
            versions = dom.from_library(root, entry["id"], entries)
        except (OSError, ValueError, KeyError, TypeError):
            unavailable.append(entry["id"])
            continue
        for source in versions:
            text = source["text"]
            novel = dom.digest(normalized(text)) not in known
            best = None
            for phrase in queries:
                cursor = 0
                while (index := text.find(phrase, cursor)) != -1:
                    cursor = index + 1
                    _, fragment = passage_window(text, index, phrase)
                    matched = [q for q in queries if q in fragment]
                    score = 10 * len(matched) + int(novel)
                    if best is None or score > best["score"]:
                        candidate = passage(entry, source, index, phrase)
                        best = {**candidate, "score": score, "matched": matched, "newText": novel}
                    if len(matched) == len(queries):
                        break
                if best and len(best["matched"]) == len(queries):
                    break
            if best:
                ranked.append(best)
    ranked.sort(key=lambda h: (-h["score"], h["doc"], h["start"]))
    hits = ranked[:10]
    record = {
        "id": dom.uid(),
        "cardId": card["id"],
        "claimId": row["claimId"],
        "revision": p["rev"] + 1,
        "terms": queries,
        "scope": scope,
        "scopeHash": fingerprint(scope),
        "unavailable": unavailable,
        "complete": not unavailable,
        "verifiedDocs": len(entries) - len(unavailable),
        "matchedVersions": len(ranked),
        "algorithm": "exact-window/1",
        "outcome": "candidates" if hits else "incomplete" if unavailable else "noMatchInScope",
        "results": [
            {k: v for k, v in hit.items() if k != "quote"} | {"digest": fingerprint(hit)}
            for hit in hits
        ],
    }
    p.setdefault("readingSearches", []).append(record)
    return {"searchId": record["id"], "hits": hits}


def extract(p, data, root):
    record = dom.pick(p.get("readingSearches", []), data["searchId"])
    card = dom.pick(p["readingCards"], record["cardId"])
    dom.require(assess(p, card)["state"] != "stale", "研读卡已失效，请重新检索")
    index = data["index"]
    dom.require(type(index) is int and 0 <= index < len(record["results"]), "无效候选")
    result = record["results"][index]
    dom.require(not result.get("evidence"), "候选已摘录")
    hit = data["hit"]
    dom.require(fingerprint(hit) == result["digest"], "候选已改变，请重新检索")
    dom.mutate(p, "libraryQuote", hit, root)
    result["evidence"] = p["evidence"][-1]["id"]
    result["extractedRevision"] = p["rev"] + 1
