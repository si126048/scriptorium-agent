import io
import json
import re
import zipfile

from .domain import current, digest, pick, require


def encoded(v):
    return json.dumps(v, ensure_ascii=False, indent=2).encode()


def graph(p):
    rows = []
    for c in p["claims"]:
        evidence = [pick(p["evidence"], ref) for ref in c["refs"]]
        rows.append(
            dict(
                id=c["id"],
                label=c["text"],
                state=c["state"],
                sources=[e["source"] for e in evidence],
                evidence=c["refs"],
                count=sum(current(p, e) for e in evidence),
            )
        )
    return dict(
        schema="FigureIR/1", project=p["id"], revision=p["rev"], type="evidence_count", rows=rows
    )


def svg(g):
    # The bundle ships this exact renderer for offline regeneration.
    import html

    rows = g["rows"]
    height = 106 + 49 * len(rows)
    maxcount = max([1] + [r["count"] for r in rows])
    bits = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="820" height="{height}" viewBox="0 0 820 {height}">',
        '<rect width="100%" height="100%" fill="#faf9f5"/>',
        '<g font-family="sans-serif" fill="#183933"><text x="24" y="33" font-size="19">各主张所引的有效片段数</text>',
    ]
    for i, row in enumerate(rows):
        y = 70 + i * 49
        width = 420 * row["count"] / maxcount
        label = html.escape(row["label"][:14] + ("…" if len(row["label"]) > 14 else ""))
        bits.append(
            f'<g><title>{html.escape(row["label"])}</title><text x="24" y="{y}" font-size="15">{i + 1}. {label}</text><rect x="312" y="{y - 15}" width="{width}" height="18" fill="#237563"/><text x="{324 + width}" y="{y}">{row["count"]}</text></g>'
        )
    bits.append(
        f'<text x="24" y="{height - 18}" font-size="13">片段数不代表论证强度 · r{g["revision"]}</text></g></svg>'
    )
    return "".join(bits).encode()


def manuscript(p, lang):
    body = p["drafts"][lang].strip()
    require(body, "请先保存文稿")
    require(
        body.count("[[") == body.count("]]") == len(re.findall(r"\[\[[a-f0-9]{16}\]\]", body)),
        "请修正引用标记",
    )
    refs = []

    def cite(match):
        e = pick(p["evidence"], match[1])
        require(current(p, e), "请先处理稿件中的失效证据")
        if e not in refs:
            refs.append(e)
        return "[" + str(refs.index(e) + 1) + "]"

    clean = re.sub(r"\[\[([a-f0-9]{16})\]\]", cite, body)
    notes = []
    for i, e in enumerate(refs, 1):
        s = pick(p["sources"], e["source"])
        label = ("正文行" if lang == "zh" else "line") + " " + str(e["line"])
        if e["page"]:
            label += " · PDF " + str(e["page"])
        notes.append(
            f"[{i}] {s.get('author', '')}《{s['title']}》 · {s['edition']} · {label} · {s['hash'][:12]} · {s.get('url', '')}"
        )
    status = (
        ("人工批准" if lang == "zh" else "Approved")
        if p["approved"]
        else ("未审草稿" if lang == "zh" else "DRAFT")
    )
    return {
        "schema": "ManuscriptIR/1",
        "language": lang,
        "status": status,
        "title": p["title"],
        "revision": p["rev"],
        "body": clean,
        "references": notes,
        "anchors": refs,
    }


def docx(m):
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Pt

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    style.paragraph_format.line_spacing = 1.5
    doc.sections[0].header.paragraphs[0].text = (
        "SCRIPTORIUM     /     " + m["status"] + "     /     r" + str(m["revision"])
    )
    doc.add_heading(m["title"], 0)
    for line in m["body"].splitlines():
        if line.startswith("#"):
            doc.add_heading(line.lstrip("# "), min(3, len(line) - len(line.lstrip("#"))))
        elif line:
            doc.add_paragraph(line)
    if m["references"]:
        doc.add_heading("引文出处" if m["language"] == "zh" else "References", 1)
        for note in m["references"]:
            doc.add_paragraph(note)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def export_text(m, fmt):
    if fmt == "docx":
        return docx(m)
    title = m["title"] + " · " + m["status"]
    lines = [title, m["body"], *m["references"]]
    if fmt == "md":
        return ("# " + "\n\n".join(lines) + "\n").encode()
    if fmt == "tex":
        esc = {"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
        clean = "".join(esc.get(c, "\\" + c if c in "#%&$_{}" else c) for c in "\n\n".join(lines))
        return (
            "\\documentclass[UTF8]{ctexart}\n\\begin{document}\n" + clean + "\n\\end{document}\n"
        ).encode()
    if fmt == "typ":
        return "\n\n".join(
            "#text(" + json.dumps(line, ensure_ascii=False) + ")" for line in lines
        ).encode()
    raise ValueError("格式无效")


def bundle(p, history, redacted=False):
    import inspect

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        summary = {
            "schema": "ResearchBundle/1",
            "revision": p["rev"],
            "documents": len(p["sources"]),
            "claims": len(p["claims"]),
            "approved": bool(p["approved"]),
            "files": {},
            "redacted": redacted,
        }

        def put(name, blob):
            z.writestr(name, blob)
            summary["files"][name] = digest(blob)

        if not redacted:
            put("project.json", encoded(p))
            put("history.json", encoded(history))
            g = graph(p)
            put("figure.json", encoded(g))
            put("figure.svg", svg(g))
            put(
                "render.py",
                (
                    inspect.getsource(svg)
                    + '\nimport json,pathlib\nroot=pathlib.Path(__file__).parent\n(root/"rebuilt.svg").write_bytes(svg(json.loads((root/"figure.json").read_text(encoding="utf-8"))))\n'
                ).encode(),
            )
            for lang in ["zh", "en"]:
                if p["drafts"][lang].strip():
                    try:
                        m = manuscript(p, lang)
                    except ValueError:
                        summary.setdefault("skipped", []).append(lang)
                        continue
                    put(lang + "/manuscript.json", encoded(m))
                    for ext in ("md", "docx", "tex", "typ"):
                        put(lang + "/paper." + ext, export_text(m, ext))
        put("manifest.json", encoded(summary))
    return out.getvalue()
