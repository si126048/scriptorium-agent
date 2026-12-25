"""Unified Figure IR v2 with sanitized SVG and allowlisted TikZ export (P3-F01/F02/F03).

Safety invariants:
- Pure Python stdlib; zero shell calls, zero TeX execution, zero external URIs.
- `sanitize_svg` rejects scripts, event handlers, foreignObject, and external links.
- `validate_tikz_allowlist` rejects dangerous TeX primitives (`\\write18`, `\\input`, etc.).
- Stale figures (after source tamper, evidence revoke, or claim edit) cannot be exported.
"""

from __future__ import annotations

import html
import io
import json
import re
import zipfile
from typing import Any

from . import domain as dom

SCHEMA_VERSION = 2
FIGURE_TYPES = ("argument_graph", "version_timeline")

_FORBIDDEN_SVG = re.compile(
    r"(<script\b|<foreignObject\b|javascript:|on[a-z]+\s*=|(?:xlink:)?href\s*=\s*[\"']\s*https?:|url\s*\(\s*[\"']?\s*https?:)",
    re.IGNORECASE,
)
_FORBIDDEN_TIKZ = re.compile(
    r"(\\write18|\\immediate|\\input(?![A-Za-z])|\\include(?![A-Za-z])|\\openin(?![A-Za-z])|\\openout(?![A-Za-z])|\\read(?![A-Za-z])|\\catcode(?![A-Za-z])|\\directlua(?![A-Za-z])|\\ShellEscape(?![A-Za-z]))",
    re.IGNORECASE,
)
_TIKZ_ESCAPE_MAP = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "$": r"\$",
    "&": r"\&",
    "#": r"\#",
    "%": r"\%",
    "_": r"\_",
    "^": r"\textasciicircum{}",
    "~": r"\textasciitilde{}",
}


def _canonical_hash(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return dom.digest(raw)


def _escape_tikz(text: str) -> str:
    return "".join(_TIKZ_ESCAPE_MAP.get(ch, ch) for ch in text)


def _short(text: str, limit: int = 24) -> str:
    clean = " ".join(str(text).split())
    return clean if len(clean) <= limit else clean[: limit - 1] + "…"


def sanitize_svg(svg_text: str) -> str:
    """Fail-closed SVG sanitizer prohibiting scripts, event handlers, and external refs."""
    if _FORBIDDEN_SVG.search(svg_text):
        raise ValueError("SVG 安全检查失败：检测到禁止的脚本、事件或外部引用")
    return svg_text


def validate_tikz_allowlist(tex_source: str) -> str:
    """Fail-closed TikZ validator rejecting dangerous TeX I/O and shell primitives."""
    if _FORBIDDEN_TIKZ.search(tex_source):
        raise ValueError("TikZ 安全检查失败：检测到禁止的 TeX 命令")
    return tex_source


def _build_argument_graph(p: dict[str, Any]) -> tuple[list[dict], list[dict], list[str], dict]:
    claims = [c for c in p.get("claims", []) if c.get("state") != "stale"]
    dom.require(bool(claims), "请先建立至少一条有效主张")
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    seen_nodes: set[str] = set()
    claim_digests: dict[str, str] = {}
    source_refs: list[str] = []

    def add_node(node: dict[str, Any]) -> None:
        if node["id"] not in seen_nodes:
            seen_nodes.add(node["id"])
            nodes.append(node)

    for c in claims:
        cid = "C" + c["id"]
        claim_digests[c["id"]] = _canonical_hash({"text": c["text"], "state": c["state"]})
        add_node(
            {
                "id": cid,
                "kind": "claim",
                "label": _short(c["text"], 28),
                "sourceRef": c["id"],
                "status": c["state"],
            }
        )
        source_refs.append(cid)
        for ref in c["refs"]:
            ev = dom.pick(p["evidence"], ref)
            dom.require(dom.current(p, ev), f"主张引用证据 {ref} 已失效，无法出图")
            src = dom.pick(p["sources"], ev["source"])
            dom.require(not src.get("warning"), f"稿本「{src['edition']}」存在篡改警报")
            eid = "E" + ev["id"]
            sid = "S" + src["id"]
            add_node(
                {
                    "id": eid,
                    "kind": "evidence",
                    "label": _short(ev["quote"], 22),
                    "sourceRef": ev["id"],
                    "status": "matched",
                }
            )
            add_node(
                {
                    "id": sid,
                    "kind": "source",
                    "label": _short(src["edition"], 18),
                    "sourceRef": src["id"],
                    "hash": src["hash"],
                    "status": "verified",
                }
            )
            edges.append({"source": eid, "target": cid, "relation": "cites", "status": "active"})
            edges.append({"source": sid, "target": eid, "relation": "contains", "status": "active"})
            source_refs.extend([eid, sid])

    for rel in p.get("relations", []):
        src_id = "C" + rel["source"]
        tgt_id = "C" + rel["target"]
        if src_id in seen_nodes and tgt_id in seen_nodes:
            edges.append(
                {
                    "source": src_id,
                    "target": tgt_id,
                    "relation": rel.get("kind", "supports"),
                    "status": "active",
                }
            )

    for ev in p.get("debateEvents", []):
        if ev.get("action") in ("challenge", "defer") and ev.get("claimId"):
            cid = "C" + ev["claimId"]
            if cid in seen_nodes:
                nid = "D" + ev["id"]
                add_node(
                    {
                        "id": nid,
                        "kind": "objection" if ev["action"] == "challenge" else "divergence",
                        "label": _short(ev.get("text", ""), 22),
                        "sourceRef": ev["id"],
                        "status": ev["action"],
                    }
                )
                edges.append(
                    {
                        "source": nid,
                        "target": cid,
                        "relation": ev["action"],
                        "status": "open",
                    }
                )

    return nodes, edges, sorted(set(source_refs)), claim_digests


def _build_version_timeline(
    p: dict[str, Any], history: list[dict[str, Any]] | None
) -> tuple[list[dict], list[dict], list[str], dict]:
    sources = p.get("sources", [])
    dom.require(bool(sources), "请先导入至少一个版本")
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    source_refs: list[str] = []
    prev_id: str | None = None

    for idx, src in enumerate(sources):
        dom.require(not src.get("warning"), f"稿本「{src['edition']}」存在篡改警报")
        nid = "S" + src["id"]
        nodes.append(
            {
                "id": nid,
                "kind": "witness",
                "label": f"{idx + 1}. {_short(src['edition'], 18)}",
                "meta": f"{src['hash'][:10]} · {len(src['text'])} chars",
                "sourceRef": src["id"],
                "hash": src["hash"],
                "status": "verified",
            }
        )
        source_refs.append(nid)
        if prev_id:
            edges.append(
                {"source": prev_id, "target": nid, "relation": "collated_with", "status": "active"}
            )
        prev_id = nid

    for item in (history or [])[:6]:
        rid = f"R{item.get('rev', 0)}"
        nodes.append(
            {
                "id": rid,
                "kind": "milestone",
                "label": f"r{item.get('rev', 0)} · {item.get('kind', '')}",
                "sourceRef": rid,
                "status": "recorded",
            }
        )
        if prev_id and prev_id.startswith("R"):
            edges.append(
                {"source": prev_id, "target": rid, "relation": "revision_next", "status": "active"}
            )
        prev_id = rid

    return nodes, edges, sorted(set(source_refs)), {}


def create(
    p: dict[str, Any], d: dict[str, Any], history: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """Build and persist a Figure IR v2 object on project `p`."""
    fig_type = d.get("type")
    dom.require(fig_type in FIGURE_TYPES, "不支持的 Figure IR 类型")
    caption = dom.field(d, "caption", 120)
    alt_text = dom.field(d, "alt", 400)
    dom.require(all(ch.isprintable() for ch in caption + alt_text), "图题与替代文本须为单行可打印字符")

    if fig_type == "argument_graph":
        nodes, edges, source_refs, claim_digests = _build_argument_graph(p)
        data_class = "conceptual_diagram"
        algorithm = {"name": "layered_dag", "version": "1.0.0", "seed": None}
    else:
        nodes, edges, source_refs, claim_digests = _build_version_timeline(p, history)
        data_class = "plotted_actual"
        algorithm = {"name": "chronological_linear", "version": "1.0.0", "seed": None}

    source_hashes = {
        s["id"]: s["hash"] for s in p["sources"] if ("S" + s["id"]) in set(source_refs)
    }
    evidence_ids = [r[1:] for r in source_refs if r.startswith("E")]
    data_hash = _canonical_hash({"nodes": nodes, "edges": edges})
    fig = {
        "schema_version": SCHEMA_VERSION,
        "id": dom.uid(),
        "project": p["id"],
        "revision": p["rev"],
        "snapshot_id": f"{p['id']}@r{p['rev']}",
        "figure_type": fig_type,
        "data_class": data_class,
        "caption": caption,
        "alt_text": alt_text,
        "source_refs": source_refs,
        "source_hashes": source_hashes,
        "evidence_ids": evidence_ids,
        "claim_digests": claim_digests,
        "algorithm": algorithm,
        "nodes": nodes,
        "edges": edges,
        "data_hash": data_hash,
        "render_targets": ["svg", "tikz", "json"],
        "review": None,
    }
    p.setdefault("figureIrs", []).append(fig)
    dom.invalidate(p)
    return fig


def status(p: dict[str, Any], fig: dict[str, Any]) -> str:
    """Re-verify Figure IR against current project sources, evidence, and claims."""
    src_map = {s["id"]: s for s in p.get("sources", [])}
    for sid, expected_hash in fig.get("source_hashes", {}).items():
        s = src_map.get(sid)
        if not s or s.get("warning") or s["hash"] != expected_hash:
            return "stale"
    ev_map = {e["id"]: e for e in p.get("evidence", [])}
    for eid in fig.get("evidence_ids", []):
        e = ev_map.get(eid)
        if not e or not dom.current(p, e):
            return "stale"
    cl_map = {c["id"]: c for c in p.get("claims", [])}
    for cid, expected_digest in fig.get("claim_digests", {}).items():
        c = cl_map.get(cid)
        if not c or c.get("state") == "stale":
            return "stale"
        now_digest = _canonical_hash({"text": c["text"], "state": c["state"]})
        if now_digest != expected_digest:
            return "stale"
    rev = fig.get("review")
    if rev and rev.get("dataHash") == fig.get("data_hash"):
        return "reviewed"
    return "draft"


_KIND_STYLE = {
    "source": ("#2558D4", "#EFF4FF"),
    "witness": ("#2558D4", "#EFF4FF"),
    "evidence": ("#0F766E", "#ECFDF5"),
    "claim": ("#111318", "#FFFFFF"),
    "objection": ("#B91C1C", "#FEF2F2"),
    "divergence": ("#D97706", "#FFFBEB"),
    "milestone": ("#4B5563", "#F3F4F6"),
}


def render_svg(fig: dict[str, Any], *, current_status: str | None = None) -> bytes:
    """Render deterministic, sanitized SVG with legend and provenance footer."""
    nodes = fig["nodes"]
    edges = fig["edges"]
    badge = (current_status or ("reviewed" if fig.get("review") else "draft")).upper()
    row_h = 68
    top = 86
    width = 900
    height = max(240, top + row_h * len(nodes) + 64)
    pos: dict[str, tuple[int, int]] = {}

    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(fig["alt_text"])}">'
        ),
        f'<rect width="{width}" height="{height}" fill="#F6F7F9"/>',
        (
            f'<rect x="16" y="16" width="{width - 32}" height="{height - 32}" '
            'fill="#FFFFFF" stroke="#D1D5DB" stroke-width="1"/>'
        ),
        '<rect x="16" y="16" width="868" height="2" fill="#2558D4"/>',
        (
            f'<text x="32" y="46" font-family="sans-serif" font-size="16" font-weight="600" '
            f'fill="#111318">{html.escape(fig["caption"])}</text>'
        ),
        (
            f'<text x="{width - 32}" y="46" text-anchor="end" font-family="monospace" '
            f'font-size="11" fill="#2558D4">{html.escape(badge)}</text>'
        ),
        (
            '<text x="32" y="68" font-family="sans-serif" font-size="11" fill="#4B5563">'
            f'Type: {html.escape(fig["figure_type"])} · Data: {html.escape(fig["data_class"])} · '
            f'Nodes: {len(nodes)} · Edges: {len(edges)}</text>'
        ),
    ]

    for i, node in enumerate(nodes):
        y = top + i * row_h
        col_x = {
            "source": 40,
            "witness": 40,
            "evidence": 290,
            "claim": 540,
            "objection": 610,
            "divergence": 610,
            "milestone": 360,
        }.get(node["kind"], 40)
        box_w = 240
        box_h = 46
        pos[node["id"]] = (col_x, y + box_h // 2)
        stroke, fill = _KIND_STYLE.get(node["kind"], ("#374151", "#FFFFFF"))
        parts.append(
            f'<g data-node-id="{html.escape(node["id"])}">'
            f'<rect x="{col_x}" y="{y}" width="{box_w}" height="{box_h}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
            f'<text x="{col_x + 10}" y="{y + 18}" font-family="monospace" font-size="10" '
            f'fill="{stroke}">{html.escape(node["kind"].upper())} · {html.escape(node["id"][:10])}</text>'
            f'<text x="{col_x + 10}" y="{y + 35}" font-family="sans-serif" font-size="12" '
            f'fill="#111318">{html.escape(node["label"])}</text></g>'
        )

    for edge in edges:
        if edge["source"] not in pos or edge["target"] not in pos:
            continue
        x1, y1 = pos[edge["source"]]
        x2, y2 = pos[edge["target"]]
        color = "#B91C1C" if edge["relation"] in ("challenge", "defer") else "#6B7280"
        parts.append(
            f'<line x1="{x1 + 120}" y1="{y1}" x2="{x2}" y2="{y2}" '
            f'stroke="{color}" stroke-width="1" stroke-dasharray="3,2"/>'
        )

    rels = sorted({e["relation"] for e in edges}) or ["none"]
    footer_y = height - 28
    parts.append(
        f'<text x="32" y="{footer_y}" font-family="monospace" font-size="10" fill="#6B7280">'
        f'Legend: {", ".join(html.escape(r) for r in rels)} | '
        f'{html.escape(fig["snapshot_id"])} | sha256:{fig["data_hash"][:12]}</text>'
    )
    parts.append("</svg>")
    safe = sanitize_svg("".join(parts))
    return safe.encode("utf-8")


def render_tikz(fig: dict[str, Any], *, current_status: str | None = None) -> bytes:
    """Render allowlisted standalone TikZ source (never executed here)."""
    badge = (current_status or ("reviewed" if fig.get("review") else "draft")).upper()
    lines = [
        f"% Scriptorium FigureIR/2 — id={fig['id']} snapshot={fig['snapshot_id']} status={badge}",
        f"% data_hash={fig['data_hash']} algorithm={fig['algorithm']['name']}@{fig['algorithm']['version']}",
        f"% Caption: {_escape_tikz(fig['caption'])}",
        r"\begin{tikzpicture}[",
        r"  every node/.style={draw, rectangle, align=left, font=\small, inner sep=5pt},",
        r"  edge_rel/.style={->, thin}",
        r"]",
    ]
    for i, node in enumerate(fig["nodes"]):
        nid = re.sub(r"[^A-Za-z0-9]", "", node["id"]) or f"n{i}"
        label = _escape_tikz(f"{node['kind'].upper()}: {node['label']}")
        lines.append(f"  \\node ({nid}) at (0, {-i * 1.4:.1f}) {{{label}}};")
    for edge in fig["edges"]:
        s = re.sub(r"[^A-Za-z0-9]", "", edge["source"])
        t = re.sub(r"[^A-Za-z0-9]", "", edge["target"])
        rel = _escape_tikz(edge["relation"])
        lines.append(f"  \\draw[edge_rel] ({s}) -- node[right,draw=none] {{\\scriptsize {rel}}} ({t});")
    lines.append(r"\end{tikzpicture}")
    tex = "\n".join(lines) + "\n"
    return validate_tikz_allowlist(tex).encode("utf-8")


def review(p: dict[str, Any], d: dict[str, Any]) -> dict[str, Any]:
    """Approve a Figure IR snapshot by exact rendered SVG SHA-256 hash."""
    fig = dom.pick(p.get("figureIrs", []), d["figure"])
    cur = status(p, fig)
    dom.require(cur != "stale", "图形已失效，请重新生成")
    svg_hash = dom.digest(render_svg(fig, current_status=cur))
    dom.require(d.get("hash") == svg_hash, "SVG 哈希不匹配，请重新预览")
    fig["review"] = {
        "name": dom.field(d, "name", 100),
        "note": dom.field(d, "note", 1200),
        "revision": p["rev"],
        "svgHash": svg_hash,
        "dataHash": fig["data_hash"],
    }
    dom.invalidate(p)
    return fig


def export(p: dict[str, Any], d: dict[str, Any]) -> bytes:
    """Export sanitized SVG, allowlisted TikZ, JSON IR, or reproducible ZIP bundle."""
    fig = dom.pick(p.get("figureIrs", []), d["figure"])
    cur = status(p, fig)
    dom.require(cur != "stale", "图形已失效，请重新生成并审查")
    fmt = d["format"]
    svg_bytes = render_svg(fig, current_status=cur)
    tikz_bytes = render_tikz(fig, current_status=cur)
    ir_bytes = json.dumps(fig, ensure_ascii=False, indent=2).encode("utf-8")

    if fmt == "figureIrSvg":
        return svg_bytes
    if fmt == "figureIrTikz":
        return tikz_bytes
    if fmt == "figureIrJson":
        return ir_bytes
    if fmt == "figureIrZip":
        manifest = {
            "schema": "FigureRenderManifest/2",
            "figureId": fig["id"],
            "snapshotId": fig["snapshot_id"],
            "status": cur,
            "dataHash": fig["data_hash"],
            "files": {
                "figure_ir.json": dom.digest(ir_bytes),
                "figure.svg": dom.digest(svg_bytes),
                "figure.tex": dom.digest(tikz_bytes),
            },
            "review": fig.get("review"),
        }
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("figure_ir.json", ir_bytes)
            zf.writestr("figure.svg", svg_bytes)
            zf.writestr("figure.tex", tikz_bytes)
            zf.writestr(
                "render_manifest.json",
                json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"),
            )
        return buf.getvalue()
    raise ValueError("不支持的 Figure IR 导出格式")
