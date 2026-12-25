"""Pure local research operations. All durable project writes go through Rust."""

import base64
import io
import json
import re
import uuid
from hashlib import sha256
from pathlib import Path
from time import time

from scriptorium.plugin.core import _body_start
from scriptorium.plugin.security import has_credentials

from . import sources as source_id


def uid():
    return uuid.uuid4().hex[:16]


def digest(raw):
    return sha256(raw if isinstance(raw, bytes) else raw.encode()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def field(d, key, limit=8000):
    s = d.get(key)
    require(
        isinstance(s, str) and 0 < len(s.strip()) <= limit, f"请检查 {key}，最多 {limit} 个字符"
    )
    return s.strip()


def pick(items, key):
    item = next((v for v in items if v["id"] == key), None)
    require(item is not None, "对象不存在，请刷新项目")
    return item


def catalog(root):
    path = root / "00 文献总目录/manifest.json"
    if not path.is_file():
        return []
    require(path.resolve().is_relative_to(root), "目录越界")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def source(title, edition, text, raw_id, **extra):
    require(text.strip() and len(text.encode()) <= 4_000_000, "正文为空或超过 4 MB，请按章节导入")
    require(not has_credentials(text), "发现疑似凭据，请在原文件副本中检查并脱敏")
    record = dict(
        id=uid(),
        title=title,
        edition=edition,
        text=text,
        hash=digest(text),
        original=raw_id,
        status="待人工核对",
        **extra,
    )
    record.setdefault("printedPages", [])
    record.setdefault("format", "text")
    record["identity"] = source_id.identity_card(record)
    return record


def library_body(root, entry, *, verify_original=True):
    def checked(name, limit):
        path = (root / entry[name]).resolve()
        require(
            path.is_relative_to(root) and path.is_file() and path.stat().st_size <= limit,
            "文件不存在或超限",
        )
        return path.read_bytes()

    if verify_original:
        require(
            digest(checked("source_path", 64 << 20)) == entry["sha256"], "原始文件已改变，请重新核对"
        )
    md = checked("reading_path", 5 << 20).decode("utf-8-sig").replace("\r\n", "\n")
    text = md[_body_start(md) :].strip()
    require(digest(text) == entry["body_sha256"], "阅读稿哈希不符，已停止导入")

    return text


def from_library(root, key, entries=None):
    entry = pick(catalog(root) if entries is None else entries, key)
    text = library_body(root, entry)

    def part(title, edition, start, end):
        return source(
            title,
            edition,
            text[start:end].strip(),
            entry["sha256"],
            catalog=key,
            author=entry.get("author", ""),
            url=entry.get("url", ""),
            bodyHash=entry["body_sha256"],
            offset=start + len(text[start:end]) - len(text[start:end].lstrip()),
        )

    if key == "94143b9fa738473c":
        bounds = [
            "（马克思1845年稿本）",
            "写于1845年春，原文是德文",
            "（恩格斯1888年发表的稿本）",
            "卡·马克思写于1845年春",
        ]
        require(all(text.count(x) == 1 for x in bounds), "稿本边界需要重新核对")
        a, b, c, d = map(text.index, bounds)
        require(a < b < c < d, "稿本次序异常")
        return [
            part("关于费尔巴哈的提纲", "1845 年稿本", a + len(bounds[0]), b),
            part("马克思论费尔巴哈", "1888 年发表稿", c + len(bounds[2]), d),
        ]
    return [part(entry["title"], entry.get("edition") or "版本未核", 0, len(text))]


def check_library(p, root):
    watched = [s for s in p["sources"] if s.get("catalog") and not s.get("frozen")]
    if not watched:
        return
    try:
        entries = catalog(root)
    except (OSError, ValueError):
        entries = []
    versions = {}
    for s in watched:
        key = s["catalog"]
        if key not in versions:
            try:
                versions[key] = from_library(root, key, entries)
            except (OSError, ValueError, KeyError, TypeError):
                versions[key] = []
        if any(
            all(s.get(k) == v.get(k) for k in ("original", "bodyHash", "hash", "offset", "edition"))
            for v in versions[key]
        ):
            s.pop("warning", None)
        else:
            s["warning"] = "馆藏版本已变化" if versions[key] else "原件或阅读稿无法核验"
    if any(s.get("warning") for s in watched):
        invalidate(p)


def uploaded(d):
    name = field(d, "name", 200)
    raw = base64.b64decode(d["base64"], validate=True)
    require(len(raw) <= 16 << 20, "单个文件限 16 MB")
    suffix = Path(name).suffix.lower()
    pages = []
    if suffix == ".pdf":
        import pymupdf

        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            require(len(doc) <= 1500 and not doc.needs_pass, "不支持加密或超长 PDF")
            text = ""
            for page in doc:
                pages.append(len(text))
                text += page.get_text() + "\n"
    elif suffix == ".docx":
        from zipfile import ZipFile

        from docx import Document

        with ZipFile(io.BytesIO(raw)) as z:
            require(sum(f.file_size for f in z.infolist()) < 64 << 20, "文档解压后过大")
        text = "\n".join(p.text for p in Document(io.BytesIO(raw)).paragraphs)
    elif suffix in (".xml", ".tei"):
        parsed = source_id.parse_tei_xml(raw, name)
        edition = (d.get("edition") or "").strip() or parsed["edition"]
        return source(
            parsed["title"],
            edition,
            parsed["text"],
            digest(raw),
            pages=pages,
            printedPages=parsed["printedPages"],
            format=parsed["format"],
            author=parsed["author"],
            lang=parsed["lang"],
            date=parsed["date"],
        )
    else:
        require(suffix in (".txt", ".md", ".markdown"), "不支持此格式")
        text = raw.decode("utf-8-sig").replace("\r\n", "\n")
        text = text[_body_start(text) :].strip()
    return source(name, field(d, "edition", 120), text, digest(raw), pages=pages)


def new_project(d):
    return {
        "id": uid(),
        "title": field(d, "title", 150),
        "question": field(d, "question", 1200),
        "rev": 0,
        "sources": [],
        "evidence": [],
        "claims": [],
        "discussion": [],
        "drafts": {"zh": "", "en": ""},
        "titles": {"zh": "", "en": ""},
        "reviews": {},
        "approved": None,
        "phase": "Running",
        "budget": 0,
        "calls": [],
        "profiles": {},
        "roles": {},
        "currency": "CNY",
        "method": "双稿对读",
    }


def evidence(p, s, a, b):
    require(not s.get("warning"), "请先核对馆藏版本")
    require(
        isinstance(a, int)
        and isinstance(b, int)
        and 0 <= a < b <= len(s["text"])
        and b - a <= 3000,
        "引文范围无效，单条最多 3000 字",
    )
    for e in p["evidence"]:
        if e["status"] == "matched" and (e["source"], e["start"], e["end"]) == (s["id"], a, b):
            return e
    quote = s["text"][a:b]
    require(quote.strip(), "请选择原文")
    loc = source_id.locate_pages(s, a)
    e = {
        "id": uid(),
        "source": s["id"],
        "start": a,
        "end": b,
        "quote": quote,
        "hash": s["hash"],
        "status": "matched",
        "line": s["text"].count("\n", 0, a) + 1,
        "page": loc["filePage"],
        "printedPage": loc["printedPage"],
    }
    p["evidence"].append(e)
    return e


def current(p, e):
    s = pick(p["sources"], e["source"])
    return (
        not s.get("warning")
        and e["status"] == "matched"
        and s["hash"] == e["hash"]
        and s["text"][e["start"] : e["end"]] == e["quote"]
    )


def open_challenges(p, *, claim_id=None):
    answered = set()
    pending = {}
    for event in p.get("debateEvents", []):
        if event["action"] == "challenge":
            pending[event["id"]] = event
        elif event["action"] in ("concede", "distinguish", "clarify", "revise"):
            original = pending.get(event.get("challengeId"))
            if original and original["claimId"] == event.get("claimId"):
                answered.add(original["id"])
    return [e for key, e in pending.items() if key not in answered
            and (claim_id is None or e["claimId"] == claim_id)]


def check_release(p):
    from . import assessments, chapters, publishing, topology

    if p.get("approved"):
        require(p["approved"].get("fingerprint") == assessments.release_key(p),
                "批准版本与当前内容不一致，请重新审查")

    chapters.check_release(p)
    require(not open_challenges(p), "请在结构化研讨中逐条回应未解决的质疑")
    require(
        len(p["reviews"]) == 4
        and p["claims"]
        and all(c["state"] == "resolved" for c in p["claims"]),
        "请完成四项审查及所有主张的异议回应",
    )
    require(all(p["drafts"].values()), "请完成两种语言的稿件")
    for lang in ("zh", "en"):
        body = p["drafts"][lang]
        prose = re.sub(r"\[\[[a-f0-9]{16}\]\]|\{\{fig:[^}]*\}\}", "", body)
        require(any(ch.isalpha() for ch in prose), "两稿均需正文，不能只包含引文或图形标记")
        require(
            set(re.findall(r"\[\[([a-f0-9]{16})\]\]", body))
            == {ref for c in p["claims"] for ref in c["refs"]},
            "两稿需引用所有主张所据证据，请核对引用",
        )

    removed = {item["id"] for item in p.get("bibliography", []) if item.get("removed")}
    require(not any(s.get("warning") or s.get("bibliography") in p.get("bibConflicts", {})
                    or s.get("bibliography") in removed for s in p["sources"]),
            "请先核验原件并处理书目冲突")
    require(all(digest(s["text"]) == s["hash"] for s in p["sources"]), "文献快照不完整")
    require(not any((edge["detail"] or {}).get("stale") for edge in topology.graph(p)["edges"]),
            "请先复核失效的主张关系")
    issues = assessments.report(p)["issues"]
    if issues:
        raise ValueError("证据支持判定未通过：" + issues[0]["message"])
    for lang in ("zh","en"):
        publishing.manuscript(p, lang, formal=True)


def invalidate(p):
    p["reviews"] = {}
    p["approved"] = None
    for c in p["claims"]:
        if not all(current(p, pick(p["evidence"], x)) for x in c["refs"]):
            c["state"] = "stale"


def attach(p, items):
    fresh = [
        s
        for s in items
        if not any(
            (s["hash"], s["edition"], s["original"], s.get("bodyHash"))
            == (v["hash"], v["edition"], v["original"], v.get("bodyHash"))
            for v in p["sources"]
        )
    ]
    require(fresh, "当前项目已有该版本")
    p["sources"].extend(fresh)


def pilot(root):
    p = new_project(
        {"title": "《提纲》双稿对读", "question": "第三条如何表述环境的改变与人的活动之间的关系？"}
    )
    p["sources"] = from_library(root, "94143b9fa738473c")
    refs = []
    for s in p["sources"]:
        a = s["text"].index("环境的改变和人的活动")
        refs.append(evidence(p, s, a, s["text"].index("。", a) + 1)["id"])
    p["claims"].append(
        {
            "id": uid(),
            "text": "第三条中，1845 年稿本写有“或自我改变”，1888 年发表稿的对应句中没有这几个字。",
            "refs": refs,
            "state": "pending",
            "objection": "此处差异能否排除中文翻译或底本选择的影响？",
            "reply": "",
            "author": "示例 · 待复核",
        }
    )
    return p


def offline(p):
    items = [e for e in p["evidence"] if current(p, e)]
    require(items, "请先在阅读器中摘录证据")
    sources = {x["id"]: x for x in p["sources"]}
    labels = list(dict.fromkeys(sources[e["source"]]["edition"] for e in items))
    msg = [
        (
            "主研",
            "本轮问题："
            + p["question"]
            + "。共选取 "
            + str(len(items))
            + " 条有效引文，涉及 "
            + "、".join(labels)
            + "。",
        )
    ]
    if len(items) > 1:
        import difflib

        a, b = items[:2]
        diff = []
        for op, i, j, k, l in difflib.SequenceMatcher(
            None, a["quote"], b["quote"], autojunk=False
        ).get_opcodes():
            if op != "equal":
                diff.append(
                    "“" + (a["quote"][i:j] or "∅") + "” → “" + (b["quote"][k:l] or "∅") + "”"
                )
        msg.append(("校勘", "前两条引文按字符对齐：" + ("；".join(diff[:10]) or "字面相同。")))
    unresolved = sum(c["state"] != "resolved" for c in p["claims"])
    msg.append(
        (
            "审稿",
            f"{unresolved} 条主张仍需回应或复核。"
            + (
                "当前只有一个版本，不能据此推出版本差异。"
                if len(labels) == 1
                else "请核对稿本来源、译者和编辑改动，再判断差异能否支持解释。"
            ),
        )
    )
    for role, text in msg:
        p["discussion"].append(
            {
                "role": role,
                "text": text,
                "via": "本地规则",
                "time": int(time()),
                "refs": [x["id"] for x in items],
            }
        )


def mutate(p, kind, d, root):
    if kind == "pause" or kind == "resume":
        require(p["phase"] == ("Running" if kind == "pause" else "Paused"), "任务状态已改变")
        p["phase"] = "Paused" if kind == "pause" else "Running"
        return
    if kind == "freeze":
        s = pick(p["sources"], d["source"])
        require(s.get("warning") and digest(s["text"]) == s["hash"], "快照不可冻结")
        s["frozen"] = {"note": field(d, "note"), "time": int(time())}
        s.pop("warning")
        for c in p["claims"]:
            if c["state"] == "stale":
                c["state"] = "pending"
    elif kind == "libraryQuote":
        candidates = from_library(root, d["doc"])
        item = next((x for x in candidates if x["hash"] == d["hash"]
                     and x["edition"] == d["edition"] and x["original"] == d["original"]
                     and x["bodyHash"] == d["bodyHash"]), None)
        require(item is not None, "馆藏版本已改变，请重新检索")
        start = d["start"]
        quote = field(d, "quote", 3000)
        require(isinstance(start, int) and start >= 0 and item["text"][start:start + len(quote)] == quote,
                "候选引文已变化，请重新检索")
        source_item = next((x for x in p["sources"] if all(x.get(k) == item[k]
                           for k in ("catalog", "hash", "original", "edition", "bodyHash"))), None)
        if not source_item:
            attach(p, [item])
            source_item = item
        require(not any(e["source"] == source_item["id"] and e["start"] == start
                        and e["quote"] == quote and current(p, e) for e in p["evidence"]),
                "此段已摘录")
        evidence(p, source_item, start, start + len(quote))
    elif kind == "library":
        attach(p, from_library(root, d["doc"]))
    elif kind == "upload":
        attach(p, [uploaded(d)])
    elif kind == "question":
        p["question"] = field(d, "question", 1200)
        p["method"] = field(d, "method", 80)
        for c in p["claims"]:
            c["state"] = "pending"
    elif kind == "quote":
        s = pick(p["sources"], d["source"])
        require(s["text"][d["start"] : d["end"]] == d["quote"], "选文已改变")
        evidence(p, s, d["start"], d["end"])
    elif kind == "revoke":
        pick(p["evidence"], d["id"])["status"] = "revoked"
    elif kind in ("claim", "revise"):
        require(
            d["refs"] and all(current(p, pick(p["evidence"], x)) for x in d["refs"]), "需要有效证据"
        )
        c = {
            "text": field(d, "text"),
            "refs": list(dict.fromkeys(d["refs"])),
            "state": "pending",
            "author": "研究者",
        }
        if kind == "claim":
            p["claims"].append(dict(id=uid(), objection="", reply="", **c))
        else:
            pick(p["claims"], d["id"]).update(c, reply="", assessmentRevision=uid())
    elif kind == "respond":
        c = pick(p["claims"], d["id"])
        c.update(objection=field(d, "objection"), reply=d.get("reply", "").strip()[:8000])
        c["state"] = (
            "resolved" if c["reply"] and not open_challenges(p, claim_id=c["id"]) else "disputed"
        )
    elif kind == "draft":
        require(d["lang"] in ("zh", "en") and len(d["text"]) <= 300000, "文稿过长")
        p["drafts"][d["lang"]] = d["text"]
        if "title" in d:
            title = d["title"].strip()
            require(len(title) <= 200 and not any(ch in title for ch in "\r\n"), "请检查稿件标题")
            p["titles"][d["lang"]] = title
    elif kind == "round":
        require(p["phase"] == "Running", "请先恢复任务")
        offline(p)
    elif kind == "comment":
        p["discussion"].append(
            {"role": "研究者", "via": "手记", "text": field(d, "text"), "time": int(time())}
        )
    elif kind == "review":
        require(not any(s.get("warning") for s in p["sources"]), "请先核对馆藏版本")
        require(d["area"] in ["文献", "方法", "论证", "语言"], "审查类型无效")
        p["reviews"][d["area"]] = {
            "name": field(d, "name", 100),
            "note": field(d, "note"),
            "time": int(time()),
        }
        p["approved"] = None
        return
    elif kind == "approve":
        check_release(p)
        from . import assessments

        p["approved"] = {"name": field(d, "name", 100), "time": int(time()),
                         "revision": p["rev"] + 1, "fingerprint": assessments.release_key(p)}
        return
    else:
        raise ValueError("未知操作")
    invalidate(p)
