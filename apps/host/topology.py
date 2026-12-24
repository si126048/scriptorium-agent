"""Project graph derived from one revision. No automatic semantic inference."""

import json
from pathlib import Path

from . import domain as dom
from .bibliography import metadata
from .worker import execute

RELATIONS = ("supports", "challenges", "depends", "distinguishes")


def fingerprint(claim):
    return dom.digest(json.dumps([claim["text"], claim["refs"]], ensure_ascii=False))


def change(p, action, data):
    links = p.setdefault("relations", [])
    if action == "unlink":
        links.remove(dom.pick(links, data["id"]))
    else:
        a, b = (dom.pick(p["claims"], data[k]) for k in ("source", "target"))
        kind = data["kind"]
        dom.require(a != b and kind in RELATIONS, "请选择不同主张和有效关系")
        dom.require(a["state"] != "stale" and b["state"] != "stale", "请先更新失效主张")
        dom.require(
            not any(
                l["source"] == a["id"] and l["target"] == b["id"] and l["kind"] == kind
                for l in links
            ),
            "请先移除已有关系",
        )
        links.append(
            {
                "id": dom.uid(),
                "source": a["id"],
                "target": b["id"],
                "kind": kind,
                "note": dom.field(data, "note", 1200),
                "author": dom.field(data, "author", 100),
                "revision": p["rev"],
                "method": p["method"],
                "fingerprints": [fingerprint(a), fingerprint(b)],
            }
        )
    dom.invalidate(p)


def graph(p):
    nodes, edges = {}, {}

    def add(key, kind, label, status):
        nodes[key] = {"id": key, "kind": kind, "label": label, "status": status}

    def link(a, b, kind, detail=None):
        key = a + "-" + kind + "-" + b
        edges[key] = {"id": key, "source": a, "target": b, "kind": kind, "detail": detail}

    for s in p["sources"]:
        s = metadata(p, s)
        key = "S" + s["id"]
        add(
            key,
            "version",
            s["title"] + " · " + s["edition"],
            "stale" if s.get("warning") else "active",
        )
        if s.get("author"):
            author = "A" + dom.digest(s["author"])[:16]
            add(author, "author", s["author"], "active")
            link(key, author, "attributed")
    for e in p["evidence"]:
        key = "E" + e["id"]
        add(key, "evidence", e["quote"], "active" if dom.current(p, e) else "stale")
        link(key, "S" + e["source"], "located")
    claims = {c["id"]: c for c in p["claims"]}
    for c in claims.values():
        key = "C" + c["id"]
        add(key, "claim", c["text"], c["state"])
        for ref in c["refs"]:
            link(key, "E" + ref, "cites")
        if c["objection"]:
            add("O" + c["id"], "objection", c["objection"], c["state"])
            link("O" + c["id"], key, "objects")
            if c["reply"]:
                add("R" + c["id"], "reply", c["reply"], c["state"])
                link("R" + c["id"], "O" + c["id"], "answers")
    for relation in p.get("relations", []):
        a, b = relation["source"], relation["target"]
        stale = (
            relation["method"] != p["method"]
            or any(claims[k]["state"] == "stale" for k in (a, b))
            or relation["fingerprints"] != [fingerprint(claims[k]) for k in (a, b)]
        )
        link("C" + a, "C" + b, relation["kind"], {**relation, "stale": stale})
    return {
        "schema": "ResearchGraph/1",
        "project": p["id"],
        "revision": p["rev"],
        "nodes": list(nodes.values()),
        "edges": list(edges.values()),
    }


def difference(before, after):
    diff = {}
    for kind in ("nodes", "edges"):
        left = {v["id"]: v for v in before[kind]}
        right = {v["id"]: v for v in after[kind]}
        diff[kind] = {
            "added": [right[k] for k in right if k not in left],
            "removed": [left[k] for k in left if k not in right],
            "changed": [
                {"before": left[k], "after": right[k]}
                for k in right
                if k in left and left[k] != right[k]
            ],
        }
    return diff


def analyze(p, data, previous=None):
    result = graph(p)
    if previous is not None:
        result["diff"] = difference(graph(previous), result)
        result["baseline"] = previous["rev"]
    kinds = data.get("kinds", [])
    allowed = {e["kind"] for e in result["edges"]}
    dom.require(isinstance(kinds, list) and all(k in allowed for k in kinds), "无效关系类型")
    nodes = [n["id"] for n in result["nodes"] if n["status"] != "stale"]
    valid = set(nodes)
    edges = sorted(
        {
            (e["source"], e["target"])
            for e in result["edges"]
            if (not kinds or e["kind"] in kinds)
            and e["source"] in valid
            and e["target"] in valid
            and not (e["detail"] or {}).get("stale")
        }
    )
    dom.require(len(nodes) <= 1000 and len(edges) <= 5000, "图谱过大，请缩小研究范围")
    ends = data.get("path", [])
    dom.require(not ends or (len(ends) == 2 and all(k in valid for k in ends)), "路径端点无效")
    request = {"nodes": nodes, "edges": edges, "path": ends}
    raw = execute(
        Path(__file__).with_name("topology_worker.py").resolve(),
        json.dumps(request).encode(),
        limit=4 << 20,
        error="拓扑计算失败，请检查 NetworkX",
    )
    result["analysis"] = json.loads(raw)
    result["scope"] = {
        "kinds": kinds,
        "revision": p["rev"],
        "nodes": len(nodes),
        "edges": len(edges),
        "path": ends,
        "staleExcluded": True,
    }
    return result
