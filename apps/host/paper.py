"""Trusted Typst template. Manuscript content is passed exclusively as text."""

import json
import re
import sys

TOKEN = re.compile(r"\[\[([a-f0-9]{16})\]\]")


def _font_stack():
    if sys.platform.startswith("linux"):
        return '("Libertinus Serif", "Noto Sans CJK SC")'
    if sys.platform == "darwin":
        return '("Libertinus Serif", "PingFang SC")'
    return '("Libertinus Serif", "Noto Sans SC", "SimSun")'


def literal(value):
    # Typst escapes control characters as \u{...}, unlike JSON.
    encoded = (
        json.dumps(value, ensure_ascii=False).replace(r"\b", r"\u0008").replace(r"\f", r"\u000c")
    )
    return re.sub(
        r"\\\\|\\u([0-9a-f]{4})",
        lambda match: r"\u{" + match[1] + "}" if match[1] else match[0],
        encoded,
    )


def template(m):
    language = m["language"]
    status = literal(m["status"] + "   /   r" + str(m["revision"]))
    content = [
        '#set page(paper: "a4", margin: (x: 26mm, y: 25mm), numbering: "1",',
        '  header: align(right, text(size: 9pt, fill: rgb("#58685f"), ' + status + ")))",
        "#set text(font: "
        + _font_stack()
        + ', lang: "'
        + language
        + '", size: 11pt)',
        "#set par(justify: true, leading: 0.75em, spacing: 1em)",
        "#set heading(numbering: none)",
        '#align(center, text(size: 18pt, weight: "bold", ' + literal(m["title"]) + "))",
        "#v(8mm)",
    ]
    refs = {
        e["id"]: note.split("] ", 1)[1]
        for e, note in zip(m["anchors"], m["references"], strict=True)
    }
    for line in m["markedBody"].splitlines():
        if not line.strip():
            continue
        heading = re.match(r"^(#{1,3})\s+(.+)$", line)
        if heading:
            line = heading[2]
        parts = []
        for i, piece in enumerate(TOKEN.split(line)):
            if i % 2:
                parts.append("#footnote(text(" + literal(refs[piece]) + "))")
            elif piece:
                parts.append("#text(" + literal(piece) + ")")
        paragraph = "".join(parts)
        if heading:
            paragraph = "#heading(level: " + str(len(heading[1])) + ")[" + paragraph + "]"
        content.extend([paragraph, ""])
    for plot in m.get("figures", []):
        key = plot["id"]
        if not re.fullmatch("[a-f0-9]{16}", key):
            raise ValueError("invalid figure")
        caption = literal(plot["label"] + " · " + plot["caption"])
        content.extend(
            [
                "#block(breakable: false, width: 100%)[",
                '#align(center, image("figures/'
                + key
                + '.png", width: 90%, height: 14cm, fit: "contain", alt: '
                + literal(plot["alt"])
                + "))",
                "#align(center, text(size: 10pt, " + caption + "))",
                "]",
            ]
        )
    return "\n".join(content).encode()
