"""Exact matching in the project's source snapshots, with auditable read locations."""

from bisect import bisect_right
from time import time

from . import domain as dom

PAGE_SIZE = 30


def find(p, data, sql):
    phrase = dom.field(data, "phrase", 160)
    dom.require("\x00" not in phrase, "查询中含无效字符")
    selected = data.get("source", "")
    first = int(data.get("first") or 1)
    last = int(data.get("last") or 0)
    offset = int(data.get("offset", 0))
    dom.require(first >= 1 and (last == 0 or last >= first) and offset >= 0, "行号或页码无效")
    sources = [
        s for s in p["sources"] if not s.get("warning") and (not selected or s["id"] == selected)
    ]
    dom.require(sources, "没有可检索的版本，请先导入或核对文献")
    scope = [s["id"] for s in sources]
    if len(phrase) >= 3:
        candidates = sql("search", id=p["id"], rev=p["rev"], phrase=phrase, sources=scope)
        sources = [s for s in sources if s["id"] in candidates]
    hits = []
    count = 0
    for s in sources:
        text = s["text"]
        start = 0
        line = 1
        while (position := text.find(phrase, start)) != -1:
            line += text.count("\n", start, position)
            start = position + 1
            if last and line > last:
                break
            if line < first:
                continue
            count += 1
            if count <= offset or len(hits) >= PAGE_SIZE:
                continue
            end = position + len(phrase)
            hits.append(
                {
                    "sourceId": s["id"],
                    "hash": s["hash"],
                    "start": position,
                    "end": end,
                    "line": line,
                    "page": bisect_right(s.get("pages", []), position) or None,
                }
            )
    record = {
        "id": dom.uid(),
        "revision": p["rev"],
        "phrase": phrase,
        "source": selected,
        "scope": scope,
        "first": first,
        "last": last,
        "offset": offset,
        "total": count,
        "hits": hits,
        "time": int(time()),
    }
    p.setdefault("searches", []).append(record)


def access(p, data, action):
    record = dom.pick(p.get("searches", []), data["search"])
    index = int(data["index"])
    dom.require(0 <= index < len(record["hits"]), "结果编号无效")
    hit = record["hits"][index]
    source = dom.pick(p["sources"], hit["sourceId"])
    start, end = hit["start"], hit["end"]
    dom.require(
        not source.get("warning")
        and source["hash"] == hit["hash"]
        and source["text"][start:end] == record["phrase"],
        "原文已变化，请重新搜索",
    )
    event = {"search": record["id"], "index": index, "action": action, "time": int(time())}
    if action == "extract":
        evidence = dom.evidence(p, source, start, end)
        event["evidence"] = evidence["id"]
        dom.invalidate(p)
    p.setdefault("accesses", []).append(event)
