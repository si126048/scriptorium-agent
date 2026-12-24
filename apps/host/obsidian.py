"""File-based bridge. Only explicitly marked text can become a proposal."""

import json
import re
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from scriptorium.plugin.security import has_credentials

from . import domain as dom
from .topology import graph

START = "<!-- scriptorium:edit -->"
END = "<!-- /scriptorium:edit -->"
HEADER = re.compile(
    r"^---\ntype: (claim|source|evidence)\nrevision: (\d+)\n"
    r'scriptorium_project: "([a-f0-9]{16})"\nscriptorium_id: ([CSE][a-f0-9]{16})\n'
    r"scriptorium_base: ([a-f0-9]{64})\n---\n"
)


def content(p, key):
    if key.startswith("C"):
        return dom.pick(p["claims"], key[1:])["text"]
    return p.get("annotations", {}).get(key, "")


def header(p, key, kind):
    return (
        f'---\ntype: {kind}\nrevision: {p["rev"]}\nscriptorium_project: "{p["id"]}"\n'
        f"scriptorium_id: {key}\nscriptorium_base: {dom.digest(content(p, key))}\n---"
    )


def canvas(p, keys):
    keyset = set(keys)
    nodes, edges = [], []
    positions = {"C": 0, "E": 0, "S": 0}
    for key in keys:
        layer = key[0]
        nodes.append(
            {
                "id": key,
                "type": "file",
                "file": key + ".md",
                "x": "CES".index(layer) * 480,
                "y": positions[layer] * 310,
                "width": 380,
                "height": 250,
            }
        )
        positions[layer] += 1
    snapshot = graph(p)
    for edge in snapshot["edges"]:
        a, b = edge["source"], edge["target"]
        if a in keyset and b in keyset:
            edges.append(
                {
                    "id": dom.digest(edge["id"])[:16],
                    "fromNode": a,
                    "toNode": b,
                    "fromSide": "right",
                    "toSide": "left",
                    "label": edge["kind"],
                }
            )
    return {"nodes": nodes, "edges": edges}, snapshot


def vault(p, network):
    out = BytesIO()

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
    with ZipFile(out, "w", ZIP_DEFLATED) as archive:
        index = ["# Scriptorium · r" + str(p["rev"]), literal(p["title"]), literal(p["question"])]
        keys = []
        for key, kind, label, status, refs in network(p):
            keys.append(key)
            index.append(f"- {kind} [[{key}]] · {status}")
            lines = [header(p, key, kind), f"# {kind} · {key}", literal(status)]
            if kind != "claim":
                lines.append(literal(label))
            value = content(p, key)
            lines.extend(
                [
                    details[key],
                    " · ".join("[[" + r + "]]" for r in refs),
                    "## 主张修订" if kind == "claim" else "## 研究批注",
                    START + "\n" + literal(value) + "\n" + END,
                ]
            )
            archive.writestr(key + ".md", "\n\n".join(lines) + "\n")
        archive.writestr("Index.md", "\n\n".join(index))
        layout, snapshot = canvas(p, keys)
        archive.writestr("Research.canvas", json.dumps(layout, ensure_ascii=False, indent=2))
        archive.writestr("Research.graph.json", json.dumps(snapshot, ensure_ascii=False, indent=2))
    return out.getvalue()


def read_note(text):
    text = text.removeprefix("\ufeff").replace("\r\n", "\n")
    match = HEADER.match(text)
    dom.require(match and text.count(START) == text.count(END) == 1, "笔记头或编辑区有误")
    kind, revision, project, key, base = match.groups()
    dom.require(key[0] == {"claim": "C", "source": "S", "evidence": "E"}[kind], "笔记类型不符")
    body = text.split(START, 1)[1].split(END, 1)[0].strip("\n")
    lines = body.split("\n")
    value = "\n".join(line.removeprefix("    ") for line in lines).strip()
    dom.require(len(value) <= 8000 and not has_credentials(value), "编辑内容过长或包含疑似凭据")
    return int(revision), project, key, base, value


def propose(p, data, read):
    notes = data["notes"]
    dom.require(isinstance(notes, list) and 1 <= len(notes) <= 100, "请一次选择 1 至 100 个笔记")
    dom.require(sum(len(note.encode()) for note in notes) <= 4 << 20, "笔记总量超过 4 MB")
    history = p.setdefault("noteProposals", [])
    known = {item["id"] for item in history}
    seen = set()
    versions = {}
    for note in notes:
        rev, project, key, base, incoming = read_note(note)
        dom.require(
            project == p["id"] and rev <= p["rev"] and key not in seen, "项目、修订或笔记标识不符"
        )
        seen.add(key)
        if rev not in versions:
            versions[rev] = read(project, rev)
        old = content(versions[rev], key)
        dom.require(dom.digest(old) == base, "笔记基线与项目历史不符")
        if key[0] != "C":
            dom.pick(p["sources" if key[0] == "S" else "evidence"], key[1:])
        current = content(p, key)
        if incoming in (old, current):
            continue
        identifier = dom.digest(json.dumps([key, rev, incoming, current], ensure_ascii=False))[:16]
        if identifier in known:
            continue
        for item in history:
            if item["key"] == key and item["status"] == "pending" and item["current"] != current:
                item["status"] = "superseded"
        history.append(
            {
                "id": identifier,
                "key": key,
                "revision": rev,
                "base": old,
                "current": current,
                "incoming": incoming,
                "conflict": old != current,
                "status": "pending",
            }
        )
    dom.require(len(history) > len(known), "没有新的编辑提案")


def decide(p, data, root):
    proposal = dom.pick(p.get("noteProposals", []), data["id"])
    dom.require(proposal["status"] == "pending", "提案已处理")
    key = proposal["key"]
    if data["decision"] == "reject":
        proposal["status"] = "rejected"
        return
    dom.require(data["decision"] == "accept", "请选择提案处理方式")
    dom.require(content(p, key) == proposal["current"], "当前内容已变，请重新导入笔记")
    dom.require(not proposal["conflict"] or data.get("confirmConflict") is True, "请确认三方差异")
    value = data.get("text", proposal["incoming"]).strip()
    dom.require(len(value) <= 8000 and not has_credentials(value), "内容无效")
    if key[0] == "C":
        claim = dom.pick(p["claims"], key[1:])
        dom.require(value, "主张不能为空，可驳回删除提案")
        dom.mutate(p, "revise", {"id": claim["id"], "text": value, "refs": claim["refs"]}, root)
    else:
        annotations = p.setdefault("annotations", {})
        if value:
            annotations[key] = value
        else:
            annotations.pop(key, None)
    proposal.update(status="accepted", applied=value, appliedRevision=p["rev"] + 1)
