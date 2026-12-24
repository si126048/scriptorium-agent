"""Offline, one-way exports. Only include user selections in the notes."""

from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from .bibliography import csl
from .domain import current
from .publishing import encoded


def bibliography(p):
    yield from (csl(item) for item in p.get("bibliography", []))
    for s in p["sources"]:
        if s.get("bibliography"):
            continue
        item = {
            "id": s["id"],
            "type": "document",
            "title": s["title"],
            "edition": s["edition"],
            "note": f"Scriptorium SHA256 {s['hash']}",
        }
        if s.get("author"):
            item["author"] = [{"literal": s["author"]}]
        if s.get("url"):
            item["URL"] = s["url"]
        yield item


def network(p):
    for s in p["sources"]:
        yield (
            "S" + s["id"],
            "source",
            s["title"] + " · " + s["edition"],
            s.get("warning") or ("frozen" if s.get("frozen") else s["status"]),
            [],
        )
    for e in p["evidence"]:
        yield (
            "E" + e["id"],
            "evidence",
            e["quote"],
            "matched" if current(p, e) else "stale",
            ["S" + e["source"]],
        )
    for c in p["claims"]:
        yield "C" + c["id"], "claim", c["text"], c["state"], ["E" + key for key in c["refs"]]


def graphml(p):
    from .topology import graph as research_graph

    root = ET.Element("graphml", xmlns="http://graphml.graphdrawing.org/xmlns")
    for k in ("kind", "label", "status"):
        ET.SubElement(root, "key", {"id": k, "for": "node", "attr.name": k, "attr.type": "string"})
    for k in ("relation", "state", "note"):
        ET.SubElement(root, "key", {"id": k, "for": "edge", "attr.name": k, "attr.type": "string"})
    graph = ET.SubElement(root, "graph", edgedefault="directed")
    snapshot = research_graph(p)
    for item in snapshot["nodes"]:
        node = ET.SubElement(graph, "node", id=item["id"])
        for k in ("kind", "label", "status"):
            ET.SubElement(node, "data", key=k).text = item[k]
    stale_nodes = {node["id"] for node in snapshot["nodes"] if node["status"] == "stale"}
    for item in snapshot["edges"]:
        edge = ET.SubElement(graph, "edge", source=item["source"], target=item["target"])
        detail = item["detail"] or {}
        ET.SubElement(edge, "data", key="relation").text = item["kind"]
        stale = (
            detail.get("stale") or item["source"] in stale_nodes or item["target"] in stale_nodes
        )
        ET.SubElement(edge, "data", key="state").text = "stale" if stale else "active"
        if detail:
            ET.SubElement(edge, "data", key="note").text = detail["note"]
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def vault(p):
    out = BytesIO()

    # Show imported text literally. Never turn its markup into external embeds.
    def literal(text):
        return "\n".join("    " + line for line in text.splitlines())

    details = {"S" + s["id"]: "SHA256 " + s["hash"] for s in p["sources"]}
    for e in p["evidence"]:
        details["E" + e["id"]] = (
            f"Line {e['line']} · [{e['start']}, {e['end']}) · SHA256 {e['hash']}"
        )
    for c in p["claims"]:
        details["C" + c["id"]] = (
            "Objection\n\n" + literal(c["objection"]) + "\n\nReply\n\n" + literal(c["reply"])
        )
    with ZipFile(out, "w", ZIP_DEFLATED) as z:
        index = ["# Scriptorium · r" + str(p["rev"]), literal(p["title"]), literal(p["question"])]
        for key, kind, label, status, refs in network(p):
            index.append(f"- {kind} [[{key}]] · {status}")
            lines = [
                f"---\ntype: {kind}\nrevision: {p['rev']}\n---",
                f"# {kind} · {key}",
                literal(status),
                literal(label),
                details[key],
                " · ".join(f"[[{r}]]" for r in refs),
            ]
            z.writestr(key + ".md", "\n\n".join(lines))
        z.writestr("Index.md", "\n\n".join(index))
    return out.getvalue()


def exchange(p, fmt):
    if fmt == "csl":
        return encoded(list(bibliography(p)))
    if fmt == "graphml":
        return graphml(p)
    return vault(p)
