"""LaTeX article and editable project, using the same citation anchors as DOCX."""

import re

from .paper import TOKEN

HEADER = r"""\documentclass[UTF8,a4paper,11pt]{ctexart}
\usepackage{graphicx}
\usepackage[margin=26mm]{geometry}
\begin{document}
"""


def escape(value):
    replacements = {
        "\\": r"\textbackslash{}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
        "<": r"\textless{}",
        ">": r"\textgreater{}",
    }
    return "".join(replacements.get(c, "\\" + c if c in "#%&$_{}" else c) for c in value)


def sections(m):
    refs = {
        e["id"]: note.split("] ", 1)[1]
        for e, note in zip(m["anchors"], m["references"], strict=True)
    }
    groups = [
        [
            r"\begin{center}\Large " + escape(m["title"]) + r"\end{center}",
            r"\noindent " + escape(m["status"] + " / r" + str(m["revision"])),
        ]
    ]
    for line in m["markedBody"].splitlines():
        if not line.strip():
            continue
        heading = re.match(r"^(#{1,3})\s+(.+)$", line)
        if heading:
            line = heading[2]
        pieces = TOKEN.split(line)
        text = "".join(
            escape(part) if index % 2 == 0 else r"\footnote{" + escape(refs[part]) + "}"
            for index, part in enumerate(pieces)
        )
        if heading:
            level = len(heading[1])
            if level == 1:
                groups.append([])
            text = "\\" + ("sub" * (level - 1)) + "section*{" + text + "}"
        groups[-1].append(text)
    for plot in m["figures"]:
        groups[-1].append(
            "\\begin{center}\n\\includegraphics[width=0.9\\linewidth,height=14cm,keepaspectratio]{figures/"
            + plot["id"]
            + ".png}\n\\par "
            + escape(plot["label"] + " · " + plot["caption"])
            + "\n\\end{center}"
        )
    return ["\n\n".join(group) + "\n" for group in groups]


def single(m):
    return (HEADER + "\n".join(sections(m)) + "\\end{document}\n").encode()


def project(m):
    files = {}
    main = [HEADER]
    for i, section in enumerate(sections(m), 1):
        path = f"sections/{i:03}.tex"
        files[path] = section.encode()
        main.append("\\input{" + path + "}")
    main.append(r"\end{document}")
    files["main.tex"] = "\n".join(main).encode()
    records = []
    for source in m["bibliography"]:
        fields = []
        for name in ("title", "author", "edition", "url", "publisher", "doi", "date"):
            value = source.get(name)
            if value:
                fields.append("  " + name + " = {" + escape(value) + "}")
        records.append("@misc{src" + source["id"] + ",\n" + ",\n".join(fields) + "\n}")
    files["references.bib"] = "\n\n".join(records).encode()
    files["README.md"] = (
        "# Scriptorium\n\n"
        "使用 XeLaTeX 和 ctex、graphicx、geometry 宏包。在项目根目录运行以下命令。\n\n"
        "    xelatex -no-shell-escape -interaction=nonstopmode -halt-on-error main.tex\n\n"
        "引文已展开为脚注。references.bib 保存引用文献的书目数据，可供后续编辑。\n"
    ).encode()
    return files
