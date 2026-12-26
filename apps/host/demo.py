"""Reconstruct a local case from the public showcase and verified C01 witnesses."""

import json
import re
from pathlib import Path

from . import domain as dom

WITNESSES = (
    ("c01_1845_thesen_feuerbach_ms_de", "e4f2b35b673e23405e96ebc079b24cba64a5a741cdde9b7cda82259a3d47c947"),
    ("c01_1888_thesen_feuerbach_engels_de", "1e9ccf682ddfe06df5a4e4013ac31cd99caaeba5efe51a52f632b199380654e3"),
    ("c01_1845_theses_feuerbach_en", "7bd1da1f7d07f627a41159edcc5992ccba956d83fb4749755c6b1391e74bb31b"),
)
ENGLISH_URL = "https://en.wikisource.org/w/index.php?title=Theses_on_Feuerbach&oldid=14794076"
FOOTNOTE = re.compile(r"^\[\^e-([a-f0-9]{16})\]: .*?\[(\d+), (\d+)\) · \1 · ([a-f0-9]{12}) · ", re.MULTILINE)


def prepare(corpus: Path, showcase: Path, output: Path):
    corpus = corpus.resolve()
    catalog = dom.catalog(corpus)
    sources = []
    for stem, expected in WITNESSES:
        entry = next(item for item in catalog if item["reading_path"] == f"reading/{stem}.md")
        body = dom.library_body(corpus, entry)
        dom.require(dom.digest(body) == expected, "示例正文与展示版本不符")
        source = {k: entry[k] for k in ("title", "author", "edition", "language", "url", "sha256", "license")}
        if entry["language"] == "en":
            source.update(
                url=ENGLISH_URL,
                author="Karl Marx (translated by Carl Manchester, 2007)",
                edition="2007 Wikisource English Translation (PD-release, en.wikisource.org)",
                license="Public domain release (PD-release), Wikisource revision 14794076",
            )
        sources.append({**source, "text": body})
    assemble(sources, showcase, output)


def assemble(sources, showcase: Path, output: Path):
    drafts = {
        key: (showcase / name).read_text(encoding="utf-8-sig")
        for key, name in (
            ("zh", "paper-zh-draft.md"),
            ("en", "paper-en-draft.md"),
            ("long", "textology-10k-zh.md"),
        )
    }
    payload = {"sources": sources, "drafts": drafts}
    project(payload)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(json.dumps(payload, ensure_ascii=False).encode("utf-8"))


def restore_draft(p, draft):
    title, body = draft.strip().split("\n", 1)
    notes = list(FOOTNOTE.finditer(body))
    dom.require(notes and title.startswith("# "), "示例稿缺少标题或出处")
    sources = {src["hash"][:12]: src for src in p["sources"]}
    ids = {}
    for note in notes:
        old, start, end, digest = note.groups()
        source = sources[digest]
        item = dom.evidence(p, source, int(start), int(end))
        dom.require(dom.current(p, item), "示例引文失效")
        ids[old] = item["id"]
    body = body[:notes[0].start()].strip()
    body = re.sub(r"\[\^e-([a-f0-9]{16})\]", lambda match: "[[" + ids[match[1]] + "]]", body)
    dom.require("[^" not in body and "[[" in body, "示例脚注未全部恢复")
    clean_title = title.removeprefix("# ")
    for suffix in (" · 未审草稿", " · DRAFT"):
        clean_title = clean_title.removesuffix(suffix)
    return clean_title, body


def project(payload):
    p = dom.new_project({
        "title": "《关于费尔巴哈的提纲》· 离线研究案例",
        "question": "第 1、3、11 条的异文如何影响对实践概念的解释？",
    })
    dom.require(len(payload["sources"]) == len(WITNESSES), "示例版本数不符")
    for item, (_, expected) in zip(payload["sources"], WITNESSES, strict=True):
        dom.require(dom.digest(item["text"]) == expected, "示例正文校验失败")
        p["sources"].append(dom.source(
            item["title"], item["edition"], item["text"], item["sha256"],
            author=item["author"], url=item["url"], lang=item["language"], license=item["license"],
        ))
    for lang in ("zh", "en"):
        p["titles"][lang], p["drafts"][lang] = restore_draft(p, payload["drafts"][lang])
    long_title, long_text = restore_draft(p, payload["drafts"]["long"])
    guide = []
    for source, phrase in zip(p["sources"], ("oder Selbstveränderung", "umwälzende Praxis", "or self-changing"), strict=True):
        text = source["text"]
        dom.require(text.count(phrase) == 1, "第三条定位不唯一")
        pos = text.index(phrase)
        start = text.rfind("\n", 0, pos) + 1
        end = text.index("\n", pos)
        guide.append(dom.evidence(p, source, start, end)["id"])
    p["claims"].append({
        "id": dom.uid(), "refs": guide, "state": "disputed", "author": "导览重建 · 待核对",
        "text": "第三条的德文手稿含“或自我改变”，刊本省去这一短语，英译本保留了对应表达。",
        "objection": "文字差异能否独立支持概念位移的判断？还需要哪些版本和编辑史证据？",
        "reply": "",
    })
    p["demo"] = {
        "guide": guide, "longTitle": long_title, "longText": long_text,
        "sources": [{k: s[k] for k in ("title", "author", "url", "license", "hash")} for s in p["sources"]],
    }
    return p


def load(path: Path):
    dom.require(path.is_file(), "离线示例资源缺失")
    return project(json.loads(path.read_text(encoding="utf-8")))
