"""Evidence-to-claim decisions. Missing records remain unassessed, including old snapshots."""

import json
import unicodedata

from scriptorium.plugin.security import has_credentials

from . import domain as dom

RELATIONS = ("supports", "weakens", "qualifies", "contextualizes", "irrelevant")
TYPES = ("author_explicit", "paraphrase", "reconstruction", "inference", "hypothesis")


def fingerprint(data):
    return dom.digest(json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")))


def text(d, key, limit=2000):
    value = dom.field(d, key, limit)
    dom.require(not has_credentials(value), "内容含疑似凭据")
    return value


def name_key(value):
    return "".join(unicodedata.normalize("NFKC", value).casefold().split())


def authors(p, claim):
    names = {name_key(claim.get("author", ""))}
    for ch in p.get("paper", {}).get("chapters", []):
        for lang in ("zh", "en"):
            item = ch[lang]
            if any(claim["id"] in para["claimIds"] for para in item["paragraphs"]):
                names.add(name_key(item["author"]))
    return names


def binding(p, claim, ev, source):
    return fingerprint(
        [
            p["question"],
            p["method"],
            claim["text"],
            claim["refs"],
            claim.get("author"),
            claim.get("assessmentRevision"),
            ev,
            source["original"],
            source["hash"],
            source.get("bodyHash"),
            source["edition"],
            source.get("offset"),
            source.get("frozen"),
        ]
    )


def state(p, record, claim, ev, source, *, intact=None):
    if (
        not claim
        or not ev
        or not source
        or not dom.current(p, ev)
        or not (intact if intact is not None else dom.digest(source["text"]) == source["hash"])
        or claim["state"] in ("rejected", "stale")
        or record["binding"] != binding(p, claim, ev, source)
    ):
        return "stale"
    if record.get("reviewedBy") and name_key(record["reviewedBy"]) in authors(p, claim):
        return "stale"
    return record["state"]


def report(p):
    claims = {c["id"]: c for c in p["claims"]}
    evidence = {e["id"]: e for e in p["evidence"]}
    sources = {s["id"]: s for s in p["sources"]}
    live, history, issues = {}, [], []
    integrity = {}
    for stored in p.get("assessments", []):
        key = (stored["claim"], stored["evidence"])
        ev = evidence.get(key[1])
        source = sources.get(ev["source"]) if ev else None
        if source and source["id"] not in integrity:
            integrity[source["id"]] = dom.digest(source["text"]) == source["hash"]
        current = state(
            p,
            stored,
            claims.get(key[0]),
            ev,
            source,
            intact=integrity.get(source["id"]) if source else None,
        )
        item = {**stored, "state": current}
        if current == "stale" or stored.get("replacedBy"):
            history.append(item)
        else:
            live[key] = item
    covered = 0
    for cid, claim in claims.items():
        for ref in claim["refs"]:
            live.setdefault(
                (cid, ref),
                {"claim": cid, "evidence": ref, "relation": "unassessed", "state": "unassessed"},
            )
        rows = [r for (c, _), r in live.items() if c == cid]
        if any(r["state"] == "confirmed" and r["relation"] == "supports" for r in rows):
            covered += 1
        else:
            issues.append({"claim": cid, "message": "缺少人工确认的支持证据"})
        for row in rows:
            if row["state"] == "disputed":
                issues.append(
                    {
                        "claim": cid,
                        "evidence": row["evidence"],
                        "message": "证据关系存在争议，请重新判定并复核",
                    }
                )
            elif row["state"] != "confirmed":
                issues.append(
                    {"claim": cid, "evidence": row["evidence"], "message": "证据关系待复核"}
                )
            elif row["relation"] == "weakens" and not row.get("response"):
                issues.append(
                    {
                        "claim": cid,
                        "evidence": row["evidence"],
                        "message": "反证缺少回应或保留分歧记录",
                    }
                )
    return {
        "schema": "SupportAssessment/1",
        "items": list(live.values()),
        "history": history,
        "issues": issues,
        "covered": covered,
        "total": len(claims),
    }


def mutate(p, op, d):
    dom.require(
        not {
            "state",
            "reviewedBy",
            "reviewRevision",
            "binding",
            "response",
            "assessorKind",
        }.intersection(d),
        "状态和复核信息只能由对应操作生成",
    )
    records = p.setdefault("assessments", [])
    if op == "supportPropose":
        claim = dom.pick(p["claims"], d["claim"])
        ev = dom.pick(p["evidence"], d["evidence"])
        source = dom.pick(p["sources"], ev["source"])
        dom.require(
            claim["state"] not in ("stale", "rejected")
            and dom.current(p, ev)
            and dom.digest(source["text"]) == source["hash"],
            "主张或证据已失效",
        )
        dom.require(
            d["relation"] in RELATIONS and d["claimType"] in TYPES, "证据关系或主张类型无效"
        )
        dom.require(ev["id"] in claim["refs"] or d["relation"] == "weakens", "支持依据须先关联主张")
        span = d.get("span", [0, len(ev["quote"])])
        dom.require(
            isinstance(span, list)
            and len(span) == 2
            and all(type(x) is int for x in span)
            and 0 <= span[0] < span[1] <= len(ev["quote"])
            and ev["quote"][span[0] : span[1]].strip(),
            "判定范围须在引文内",
        )
        assessor = {"kind": "human", "id": text(d, "assessor", 100)}
        if d.get("call"):
            call = dom.pick(p["calls"], d["call"])
            dom.require(
                call["state"] in ("returned", "reconciled")
                and call.get("completion") == "complete"
                and ev["id"] in call["refs"]
                and not call.get("probe"),
                "无法核验模型判定来源",
            )
            assessor = {
                "kind": "model",
                "id": call["id"],
                "provider": call["provider"],
                "model": call["model"],
                "recordedBy": assessor["id"],
            }
        item = {
            "id": dom.uid(),
            "claim": claim["id"],
            "evidence": ev["id"],
            "relation": d["relation"],
            "claimType": d["claimType"],
            "rationale": text(d, "rationale"),
            "assessor": assessor,
            "span": span,
            "method": "B06@1",
            "state": "proposed",
            "revision": p["rev"] + 1,
            "binding": binding(p, claim, ev, source),
            "claimText": claim["text"],
            "source": source["id"],
            "sourceHash": source["hash"],
            "absoluteSpan": [ev["start"] + x for x in span],
            "reviewedBy": None,
        }
        for old in records:
            if (old["claim"], old["evidence"]) != (claim["id"], ev["id"]) or old.get("replacedBy"):
                continue
            if state(p, old, claim, ev, source) != "stale":
                dom.require(
                    not (old["relation"] == "weakens" and not old.get("response")),
                    "请先记录反证的处理意见",
                )
            old["replacedBy"] = item["id"]
        records.append(item)
    else:
        item = dom.pick(records, d["id"])
        claim = dom.pick(p["claims"], item["claim"])
        ev = dom.pick(p["evidence"], item["evidence"])
        source = dom.pick(p["sources"], ev["source"])
        dom.require(
            not item.get("replacedBy") and state(p, item, claim, ev, source) != "stale",
            "判定已失效或被替代",
        )
        if op == "supportReview":
            reviewer = text(d, "reviewer", 100)
            dom.require(
                item["state"] == "proposed" and d["decision"] in ("confirmed", "disputed"),
                "该判定不能再次复核",
            )
            dom.require(name_key(reviewer) not in authors(p, claim), "主张或段落作者不能自行确认")
            dom.require(
                item["assessor"]["kind"] != "human"
                or name_key(item["assessor"]["id"]) != name_key(reviewer),
                "判定提出者不能自行复核",
            )
            item.update(
                state=d["decision"],
                reviewedBy=reviewer,
                reviewNote=text(d, "note"),
                reviewRevision=p["rev"] + 1,
            )
        else:
            dom.require(
                op == "supportRespond"
                and item["relation"] == "weakens"
                and d["decision"] in ("answered", "preserved")
                and not item.get("response"),
                "请核对反证处理状态",
            )
            item["response"] = {
                "decision": d["decision"],
                "by": text(d, "name", 100),
                "note": text(d, "note"),
                "revision": p["rev"] + 1,
            }
    dom.invalidate(p)


def release_key(p):
    keys = (
        "id",
        "title",
        "question",
        "method",
        "drafts",
        "titles",
        "claims",
        "evidence",
        "figures",
        "figureIrs",
        "proofs",
        "relations",
        "debateEvents",
        "divergences",
        "bibliography",
        "bibConflicts",
        "assessments",
        "paper",
        "reviews",
    )
    payload = {k: p.get(k) for k in keys}
    payload["sources"] = [
        {k: v for k, v in source.items() if k != "text"}
        | {"actualHash": dom.digest(source["text"])}
        for source in p["sources"]
    ]
    return fingerprint(payload)


FAILURES = ("定位错误", "版本混用", "转述失真", "论证跳步", "漏掉反证", "编造内容", "工具故障")


def log_entry(p, d):
    kind = d["kind"]
    dom.require(kind in (*FAILURES, "人工修改"), "未知研究日志类别")
    call = dom.pick(p["calls"], d["call"]) if d.get("call") else None
    p.setdefault("researchLog", []).append(
        {
            "id": dom.uid(),
            "revision": p["rev"] + 1,
            "kind": kind,
            "call": call["id"] if call else None,
            "author": text(d, "author", 100),
            "reason": text(d, "reason"),
        }
    )


def audit_log(p):
    fields = (
        "id",
        "revision",
        "provider",
        "model",
        "role",
        "time",
        "state",
        "previous",
        "completion",
        "input",
        "output",
        "usageKnown",
        "requestId",
        "elapsedMs",
        "retryCount",
        "errorKind",
        "cost",
        "limit",
    )
    return {
        "currency": p["currency"],
        "unit": "micros",
        "calls": [{k: call.get(k) for k in fields} for call in p["calls"]],
        "notes": p.get("researchLog", []),
    }
