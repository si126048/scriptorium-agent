import io
import json
import re
import zipfile
from pathlib import Path

from . import bibliography, latex
from .domain import current, digest, pick, require
from .paper import TOKEN, template
from .worker import execute

PLOT = re.compile(r"\{\{fig:([a-f0-9]{16})\}\}")


def encoded(v):
    return json.dumps(v, ensure_ascii=False, indent=2).encode()


def graph(p):
    rows = []
    for c in p["claims"]:
        evidence = [pick(p["evidence"], ref) for ref in c["refs"]]
        rows.append(
            {
                "id": c["id"],
                "label": c["text"],
                "state": c["state"],
                "sources": [e["source"] for e in evidence],
                "evidence": c["refs"],
                "count": sum(current(p, e) for e in evidence),
            }
        )
    return {
        "schema": "FigureIR/1",
        "project": p["id"],
        "revision": p["rev"],
        "type": "evidence_count",
        "rows": rows,
    }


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


def chapter_index(p, lang):
    if not p.get("paper"):
        return {}
    from .chapters import composed, fingerprint

    draft = p["drafts"][lang]
    if draft != composed(p, lang) or p["paper"]["assembled"].get(lang) != fingerprint(
        [p["titles"][lang], draft]
    ):
        return {}
    return {"chapters": [
        {"id": ch["id"], "kind": ch["kind"], "title": ch[lang]["title"],
         "revision": ch[lang]["revision"], "paragraphs": ch[lang]["paragraphs"]}
        for ch in p["paper"]["chapters"]
    ]}


def manuscript(p, lang, style="default", *, formal=False):
    body = p["drafts"][lang].strip()
    require(body, "请先保存文稿")
    require(
        body.count("[[") == body.count("]]") == len(re.findall(r"\[\[[a-f0-9]{16}\]\]", body)),
        "请修正引用标记",
    )
    refs = []
    plots = {}

    def number(match):
        from . import figures

        figure = pick(p.get("figures", []), match[1])
        require(figures.status(p, figure) != "stale", "文稿中的图形已失效")
        require(not (formal or p["approved"]) or figure["review"], "定稿前请审查所引用的图形")
        if match[1] not in plots:
            label = ("图 " if lang == "zh" else "Figure ") + str(len(plots) + 1)
            plots[match[1]] = {
                "id": figure["id"],
                "label": label,
                "caption": figure["caption"],
                "alt": figure["alt"],
            }
        return plots[match[1]]["label"]

    require(body.count("{{fig:") == len(PLOT.findall(body)), "请修正图形标记")
    numbered = PLOT.sub(number, body)

    def cite(match):
        e = pick(p["evidence"], match[1])
        require(current(p, e), "请先处理稿件中的失效证据")
        if e not in refs:
            refs.append(e)
        return "[" + str(refs.index(e) + 1) + "]"

    clean = TOKEN.sub(cite, numbered)
    notes = []
    for i, e in enumerate(refs, 1):
        s = bibliography.metadata(p, pick(p["sources"], e["source"]))
        if style and style != "default":
            from . import csl_format

            notes.append(csl_format.format_reference(i, s, e, style=style, lang=lang))
            continue
        label = ("正文行" if lang == "zh" else "line") + " " + str(e["line"])
        if e["page"]:
            label += " · PDF " + str(e["page"])
        label += f" · [{e['start']}, {e['end']}) · {e['id']}"
        if s.get("frozen"):
            label += " · " + ("历史快照" if lang == "zh" else "archived snapshot")
        publication = " · ".join(
            s[k] for k in ("container", "publisher", "date", "doi") if s.get(k)
        )
        if publication:
            publication += " · "
        title_fmt = f"《{s['title']}》" if lang == "zh" else f'"{s["title"]}"'
        author_sep = "" if lang == "zh" else (", " if s.get("author") else "")
        notes.append(
            f"[{i}] {s.get('author', '')}{author_sep}{title_fmt} · {publication}{s['edition']} · {label} · {s['hash'][:12]} · {s.get('url', '')}"
        )
    status = (
        ("人工批准" if lang == "zh" else "Approved")
        if p["approved"]
        else ("未审草稿" if lang == "zh" else "DRAFT")
    )
    return {
        "schema": "ManuscriptIR/1",
        **chapter_index(p, lang),
        "language": lang,
        "status": status,
        "title": p.get("titles", {}).get(lang) or p["title"],
        "revision": p["rev"],
        "body": clean,
        "markedBody": numbered,
        "figures": list(plots.values()),
        "references": notes,
        "anchors": refs,
        "bibliography": [
            {
                k: source[k]
                for k in ("id", "title", "author", "edition", "url", "publisher", "date", "doi")
                if k in source
            }
            for source in (bibliography.metadata(p, item) for item in p["sources"])
            if any(e["source"] == source["id"] for e in refs)
        ],
    }


def docx(m):
    from docx import Document
    from docx.opc.constants import CONTENT_TYPE as CT
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.opc.packuri import PackURI
    from docx.opc.part import Part
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt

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
    from lxml.etree import tostring

    notes = OxmlElement("w:footnotes")

    def child(parent, tag, **attrs):
        node = OxmlElement("w:" + tag)
        for key, value in attrs.items():
            node.set(qn("w:" + key), str(value))
        parent.append(node)
        return node

    for n, kind in [(-1, "separator"), (0, "continuationSeparator")]:
        foot = child(notes, "footnote", id=n, type=kind)
        child(child(child(foot, "p"), "r"), kind)
    refs = {e["id"]: note.split("] ", 1)[1] for e, note in zip(m["anchors"], m["references"])}
    count = 0
    for line in m["markedBody"].splitlines():
        if not line:
            continue
        level = min(3, len(line) - len(line.lstrip("#")))
        paragraph = doc.add_heading("", level) if level else doc.add_paragraph()
        for idx, part in enumerate(TOKEN.split(line.lstrip("# ") if level else line)):
            if idx % 2 == 0:
                paragraph.add_run(part)
                continue
            count += 1
            run = paragraph.add_run()
            run.font.superscript = True
            child(run._r, "footnoteReference", id=count)
            fp = child(child(notes, "footnote", id=count), "p")
            marker = child(fp, "r")
            child(child(marker, "rPr"), "vertAlign", val="superscript")
            child(marker, "footnoteRef")
            text = child(child(fp, "r"), "t")
            text.set(qn("xml:space"), "preserve")
            text.text = " " + refs[part]
    if count:
        part = Part(
            PackURI("/word/footnotes.xml"),
            CT.WML_FOOTNOTES,
            tostring(notes, encoding="UTF-8", xml_declaration=True),
            doc.part.package,
        )
        doc.part.relate_to(part, RT.FOOTNOTES)
    for plot in m.get("figures", []):
        image = doc.add_picture(io.BytesIO(m["images"][plot["id"]]), width=Inches(5.9))
        image._inline.docPr.set("descr", plot["alt"])
        doc.add_paragraph(plot["label"] + " · " + plot["caption"], style="Caption")
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def export_text(m, fmt):
    if fmt == "docx":
        return docx(m)
    title = m["title"] + " · " + m["status"]
    plots = m.get("figures", [])
    captions = [plot["label"] + " · " + plot["caption"] for plot in plots]
    if fmt == "md":
        body = TOKEN.sub(lambda match: "[^e-" + match[1] + "]", m["markedBody"])
        notes = [
            f"[^e-{e['id']}]: " + note.split("] ", 1)[1].replace("\n", " ")
            for e, note in zip(m["anchors"], m["references"])
        ]
        images = [
            f"![{plot['alt'].replace(']', r'\]')}](figures/{plot['id']}.png)\n\n" + caption
            for plot, caption in zip(plots, captions)
        ]
        return ("# " + "\n\n".join([title, body, *images, *notes]) + "\n").encode()
    if fmt == "tex":
        return latex.single(m)
    if fmt == "typ":
        return template(m)
    if fmt == "pdf":
        return execute(
            Path(__file__).with_name("paper_worker.py").resolve(),
            source_package(m, "typ"),
            limit=32 << 20,
            error="PDF 排版失败，请检查 Typst、中文字体及文稿长度",
        )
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
            from . import figures, proofs

            for proof in p.get("proofs", []):
                put("proofs/" + proof["id"] + ".zip", proofs.archive(p, proof["id"]))

            for figure in p.get("figures", []):
                if figures.status(p, figure) == "stale":
                    summary.setdefault("staleFigures", []).append(figure["id"])
                    continue
                put(
                    "figures/" + figure["id"] + ".zip",
                    figures.export(p, {"format": "plotZip", "figure": figure["id"]}),
                )
            from . import assessments

            put("project.json", encoded(p))
            put("support-assessments.json", encoded(assessments.report(p)))
            put("research-log.json", encoded(assessments.audit_log(p)))
            if p.get("paper"):
                from . import chapters

                put("chapters.json", encoded(chapters.snapshot(p)))
            from .topology import graph as research_graph

            put("network.json", encoded(research_graph(p)))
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
                    attach_images(p, m)
                    for key, blob in m["images"].items():
                        put(lang + "/figures/" + key + ".png", blob)
                    put(lang + "/latex.zip", source_package(m, "tex"))
                    for ext in ("md", "docx", "tex", "typ", "pdf"):
                        try:
                            put(lang + "/paper." + ext, export_text(m, ext))
                        except ValueError:
                            if ext != "pdf":
                                raise
                            summary.setdefault("skipped", []).append(lang + "/paper.pdf")
        put("manifest.json", encoded(summary))
    return out.getvalue()


def attach_images(p, m):
    from . import figures

    m["images"] = {}
    for plot in m["figures"]:
        data = figures.export(p, {"format": "plotZip", "figure": plot["id"]})
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            m["images"][plot["id"]] = archive.read("figure.png")


def source_package(m, extension):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        if extension == "tex":
            for path, content in latex.project(m).items():
                archive.writestr(path, content)
        else:
            archive.writestr("paper." + extension, export_text(m, extension))
        for key, blob in m["images"].items():
            archive.writestr("figures/" + key + ".png", blob)
    return out.getvalue()


def download(p, lang, fmt, style="default"):
    m = manuscript(p, lang, style=style)
    if fmt in ("docx", "pdf"):
        attach_images(p, m)
    if fmt in ("mdZip", "texZip", "typZip"):
        attach_images(p, m)
        return source_package(m, fmt[:-3])
    return export_text(m, fmt)
