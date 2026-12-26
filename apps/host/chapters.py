"""Revision-bound bilingual chapters. Model output stays advisory until adopted."""

import json
import re
from copy import deepcopy

from scriptorium.plugin.security import has_credentials

from . import domain as dom
from .paper import TOKEN

LANGS = ("zh", "en")
ROLES = {"research": "主研", "review": "审稿", "write": None}


def fingerprint(value):
    return dom.digest(json.dumps(value, sort_keys=True, ensure_ascii=False))


def plain(data, key, limit):
    value = dom.field(data, key, limit)
    dom.require(
        not has_credentials(value)
        and not any(x in value for x in ("\n", "\r", "[[", "]]", "{{fig:")),
        "请使用单行纯文本",
    )
    return value


def track(title):
    return {
        "title": title,
        "text": "",
        "author": "",
        "paragraphs": [],
        "review": None,
        "history": [],
        "basis": "",
        "queue": None,
        "response": "",
    }


def outline(p, data):
    claims = p["claims"]
    dom.require(claims, "请先建立有证据的主张")
    paper = p.setdefault("paper", {"chapters": [], "terms": [], "assembled": {}})
    existing = {(c["kind"], tuple(c["claimIds"])): c for c in paper["chapters"]}
    chapters = []

    def add(kind, claim, zh, en, goal):
        key = (kind, (claim["id"],))
        old = existing.get(key)
        # Intro and conclusion retain their text when the evidence boundary moves.
        if kind != "argument":
            old = next((c for c in paper["chapters"] if c["kind"] == kind), None)
        chapter = old or {"id": dom.uid(), "zh": track(zh), "en": track(en)}
        group = [claim]
        if kind != "argument":
            requested = data.get(kind + "ClaimIds")
            if requested is not None:
                dom.require(
                    isinstance(requested, list)
                    and requested
                    and all(isinstance(x, str) for x in requested),
                    "总论章节需要至少一项主张",
                )
                group = [c for c in claims if c["id"] in requested]
                dom.require(len(group) == len(requested), "主张缺失或重复")
            elif len({r for c in claims for r in c["refs"]}) <= 12:
                group = claims
        chapter.update(
            kind=kind,
            claimIds=[c["id"] for c in group],
            refs=list(dict.fromkeys(r for c in group for r in c["refs"])),
            claimRefs={c["id"]: list(c["refs"]) for c in group},
            goal=goal,
        )
        chapters.append(chapter)

    add(
        "intro",
        claims[0],
        "研究问题与方法",
        "Question and method",
        "提出研究问题、方法、版本范围与材料限制",
    )
    for i, claim in enumerate(claims, 1):
        add(
            "argument",
            claim,
            f"论证 {i}",
            f"Argument {i}",
            "论证本项主张，区分引文与解释并处理反例",
        )
    add(
        "conclusion",
        claims[-1],
        "结论与局限",
        "Conclusion and limitations",
        "回到研究问题，限定结论并保留未决问题",
    )
    paper["chapters"] = chapters


def locate(p, d):
    lang = d["lang"]
    dom.require(lang in LANGS, "未知稿件语言")
    chapter = dom.pick(p["paper"]["chapters"], d["id"])
    return chapter, lang, chapter[lang]


def basis(p, chapter):
    keys = chapter["claimIds"]
    claims = [c for c in p["claims"] if c["id"] in keys]
    if len(claims) != len(keys) or any(c["state"] == "stale" for c in claims):
        return ""
    if {c["id"]: c["refs"] for c in claims} != chapter["claimRefs"]:
        return ""
    evidence = {e["id"]: e for e in p["evidence"]}
    if not all(r in evidence and dom.current(p, evidence[r]) for r in chapter["refs"]):
        return ""
    return fingerprint(
        [
            p["question"],
            p["method"],
            claims,
            [evidence[r] for r in chapter["refs"]],
            [e["id"] for e in p.get("debateEvents", []) if e.get("claimId") in keys],
        ]
    )


def parse_paragraphs(chapter, text):
    paragraphs = []
    used = set()
    for i, body in enumerate(re.split(r"\n[ \t]*\n+", text), 1):
        body = body.strip()
        refs = list(dict.fromkeys(TOKEN.findall(body)))
        prose = TOKEN.sub("", body)
        dom.require("[[" not in prose and "]]" not in prose, f"第 {i} 段引文标记错误")
        dom.require(refs and set(refs) <= set(chapter["refs"]), f"第 {i} 段缺少本章证据或引用越界")
        prose = re.sub(r"\{\{fig:[^}]*\}\}", "", prose)
        dom.require(
            any(ch.isalpha() for ch in prose) and not re.search(r"(?m)^#{1,6}\s", body),
            f"第 {i} 段须有正文，标题请单独填写",
        )
        used.update(refs)
        paragraphs.append(
            {
                "id": fingerprint([chapter["id"], i, body])[:16],
                "text": body,
                "refs": refs,
                "claimIds": [
                    key
                    for key, linked in chapter["claimRefs"].items()
                    if set(refs).intersection(linked)
                ],
            }
        )
    dom.require(used == set(chapter["refs"]), "正文未覆盖本章全部引文")
    return paragraphs


def set_terms(p, data):
    terms = data["terms"]
    dom.require(isinstance(terms, list) and len(terms) <= 100, "最多登记 100 个术语")
    result = []
    seen = {lang: set() for lang in LANGS}
    for term in terms:
        entry = {}
        for lang in LANGS:
            key = lang + "Variants"
            variants = term.get(key, [])
            dom.require(
                isinstance(variants, list) and len(variants) <= 12, "每个术语最多十二种变体"
            )
            entry[lang] = plain(term, lang, 100)
            entry[key] = [plain({"term": word}, "term", 100) for word in variants]
            for word in [entry[lang], *entry[key]]:
                dom.require(word.casefold() not in seen[lang], "术语或变体重复")
                seen[lang].add(word.casefold())
        result.append(entry)
    p["paper"]["terms"] = result


def marker(p, ch, lang):
    item = ch[lang]
    return fingerprint(
        [
            basis(p, ch),
            item["title"],
            item["text"],
            item["author"],
            item["review"],
            item.get("revision"),
            p["paper"]["terms"],
        ]
    )


def accepted(p, data, mode):
    if not data.get("queue"):
        return None
    q = dom.pick(p.get("completedQueues", []), data["queue"])
    chapter, lang, _ = locate(p, data)
    expected = {
        "id": chapter["id"],
        "lang": lang,
        "mode": mode,
        "fingerprint": marker(p, chapter, lang),
    }
    dom.require(
        q["status"] == "completed"
        and all(q.get("chapter", {}).get(k) == v for k, v in expected.items())
        and q["steps"][0]["status"] == "accepted",
        "任务结果已过期、未采纳或不属于本章",
    )
    return q["steps"][0]


def save(p, d):
    ch, _, item = locate(p, d)
    current = basis(p, ch)
    dom.require(current, "请复核证据并同步目录")
    body = dom.field(d, "text", 50000).replace("\r\n", "\n")
    dom.require(not has_credentials(body), "请检查正文中的敏感信息")
    paragraphs = parse_paragraphs(ch, body)
    author = plain(d, "author", 100)
    title = plain(d, "title", 180)
    step = accepted(p, d, "write")
    response = ""
    if (item["review"] or {}).get("decision") == "revise":
        dom.require(body != item["text"], "请按审稿意见修改正文")
        response = dom.field(d, "response", 2000)
    dom.require(not has_credentials(response), "请检查回应中的敏感信息")
    if item["text"]:
        item["history"].append({k: v for k, v in item.items() if k != "history"})
    item.update(
        text=body,
        title=title,
        author=author,
        basis=current,
        paragraphs=paragraphs,
        revision=p["rev"] + 1,
        review=None,
        response=response,
        queue=d.get("queue"),
        writer=[step["provider"], step["model"]] if step else item.get("writer"),
    )


def review(p, d):
    ch, _, item = locate(p, d)
    dom.require(item["text"] and item["basis"] == basis(p, ch), "请先保存有效章节")
    dom.require(not item["review"], "请先修订本章，再提交新审稿")
    reviewer = plain(d, "reviewer", 100)
    authors = {x["author"].casefold() for x in [*item["history"], item]}
    dom.require(reviewer.casefold() not in authors, "本章作者不能担任独立审稿人")
    dom.require(d["decision"] in ("revise", "accept"), "请明确要求修订或通过")
    step = accepted(p, d, "review")
    note = dom.field(d, "note", 4000)
    dom.require(not has_credentials(note), "请检查审稿意见中的敏感信息")
    item["review"] = {
        "decision": d["decision"],
        "reviewer": reviewer,
        "note": note,
        "revision": p["rev"] + 1,
        "queue": d.get("queue"),
        "call": step["call"] if step else None,
    }


def composed(p, lang):
    return "\n\n".join(
        "## " + ch[lang]["title"] + "\n\n" + ch[lang]["text"] for ch in p["paper"]["chapters"]
    )


def assemble(p, d):
    lang = d["lang"]
    dom.require(lang in LANGS, "未知稿件语言")
    title = plain(d, "title", 200)
    for ch in p["paper"]["chapters"]:
        dom.require(
            ch[lang]["text"] and ch[lang]["basis"] == basis(p, ch), "有章节为空或证据已变化"
        )
    body = composed(p, lang)
    dom.require(len(body) <= 300000, "合稿超过三十万字符")
    changed = (p["drafts"][lang] and p["drafts"][lang] != body) or (
        p["titles"][lang] and p["titles"][lang] != title
    )
    dom.require(not changed or d.get("overwrite") is True, "请确认覆盖原有全文或标题")
    p["drafts"][lang] = body
    p["titles"][lang] = title
    p["paper"]["assembled"][lang] = fingerprint([title, body])


def snapshot(p):
    if not p.get("paper"):
        return None
    paper = deepcopy(p["paper"])
    issues = []
    paper["issues"] = issues

    def issue(lang, message, ch=None, paragraph=None):
        issues.append(
            {
                "lang": lang,
                "id": ch["id"] if ch else "",
                "paragraph": paragraph["id"] if paragraph else "",
                "message": message,
            }
        )

    outline_ids = [c["claimIds"][0] for c in paper["chapters"] if c["kind"] == "argument" and c["claimIds"]]
    if outline_ids != [c["id"] for c in p["claims"]]:
        issue("", "主张集合已变化，请同步目录")
    zh = [ch["zh"]["text"] for ch in paper["chapters"]]
    en = [ch["en"]["text"] for ch in paper["chapters"]]
    if all(zh) and zh == en:
        issue("", "两种语言的全文完全相同，请核对独立稿件")
    for lang in LANGS:
        draft = p["drafts"][lang]
        synced = draft == composed(p, lang) and paper["assembled"].get(lang) == fingerprint(
            [p["titles"][lang], draft]
        )
        paper["assembled"][lang] = synced
        if not synced:
            issue(lang, "全文尚未合成或已另行改动")
        glossary = []
        for term in paper["terms"]:
            for variant in term[lang + "Variants"]:
                pattern = re.escape(variant)
                if lang == "en":
                    pattern = r"(?<!\w)" + pattern + r"(?!\w)"
                glossary.append((re.compile(pattern, re.IGNORECASE), variant, term[lang]))
        for pattern, variant, preferred in glossary:
            if pattern.search(p["titles"][lang].replace(preferred, "")):
                issue(lang, f"总标题术语变体「{variant}」，请核对「{preferred}」")
        for ch in paper["chapters"]:
            item = ch[lang]
            item["stale"] = bool(item["text"]) and item["basis"] != basis(p, ch)
            if not item["text"]:
                issue(lang, "缺少正文", ch)
            elif item["stale"]:
                issue(lang, "章节依据已变化，请重新核查", ch)
            elif (item["review"] or {}).get("decision") != "accept":
                issue(lang, "尚未通过独立审稿", ch)
            for pattern, variant, preferred in glossary:
                for para in item["paragraphs"]:
                    if pattern.search(TOKEN.sub("", para["text"]).replace(preferred, "")):
                        issue(lang, f"术语变体「{variant}」，请核对「{preferred}」", ch, para)
                if pattern.search(item["title"].replace(preferred, "")):
                    issue(lang, f"章标题术语变体「{variant}」，请核对「{preferred}」", ch)
    return paper


def annotate_completed_queues(p):
    """Return read-only completedQueues annotated with exact chapter fingerprint reuse metadata."""
    queues = p.get("completedQueues", [])
    if not queues:
        return []
    paper_chapters = (p.get("paper") or {}).get("chapters", [])
    chapter_map = {ch["id"]: ch for ch in paper_chapters}
    discussion = p.get("discussion", [])
    out = []
    for q in queues:
        meta = q.get("chapter")
        if not isinstance(meta, dict):
            out.append(q)
            continue
        lang = meta.get("lang")
        mode = meta.get("mode")
        ch = chapter_map.get(meta.get("id")) if lang in LANGS else None
        has_basis = bool(ch and basis(p, ch))
        fingerprint_match = bool(has_basis and marker(p, ch, lang) == meta.get("fingerprint"))
        step = (q.get("steps") or [None])[0]
        step_accepted = bool(
            q.get("status") == "completed" and isinstance(step, dict) and step.get("status") == "accepted"
        )
        opinion_found = bool(
            isinstance(step, dict)
            and step.get("call")
            and any(m.get("call") == step.get("call") for m in discussion)
        )
        reusable = bool(
            step_accepted and fingerprint_match and (mode != "research" or opinion_found)
        )
        if reusable:
            stale_reason = None
        elif not ch or lang not in LANGS:
            stale_reason = "对应章节或语言不存在"
        elif not has_basis:
            stale_reason = "章节证据依据已变化，旧任务不可复用"
        elif not fingerprint_match:
            stale_reason = "章节内容、术语或审稿状态指纹已变化，旧任务不可复用"
        elif not step_accepted:
            stale_reason = "任务未完成或结果未被采纳"
        else:
            stale_reason = "原始研读意见不可定位，请重新研究"
        out.append(
            {
                **q,
                "chapter": {
                    **meta,
                    "fingerprintMatch": fingerprint_match,
                    "reusable": reusable,
                    "staleReason": stale_reason,
                },
            }
        )
    return out


def check_release(p):
    if p.get("paper"):
        issues = snapshot(p)["issues"]
        if issues:
            raise ValueError(f"章节稿仍有 {len(issues)} 项待处理：" + issues[0]["message"])


def task_context(p, spec):
    ch, lang, item = locate(p, spec)
    dom.require(
        basis(p, ch) and marker(p, ch, lang) == spec["fingerprint"], "章节或依据已变化，请重新安排"
    )
    data = {
        "language": lang,
        "goal": ch["goal"],
        "section": item["title"],
        "claims": [
            {"text": dom.pick(p["claims"], key)["text"], "refs": ch["claimRefs"][key]}
            for key in ch["claimIds"]
        ],
        "terms": [t[lang] for t in p["paper"]["terms"]],
    }
    if spec.get("researchQueue"):
        step = accepted(p, {**spec, "queue": spec["researchQueue"]}, "research")
        result = next((m for m in p["discussion"] if m.get("call") == step["call"]), None)
        dom.require(result is not None, "无法定位原始研读记录，请重新研究")
        data["researchOpinion"] = result["text"]
    if spec["mode"] == "review":
        data["paragraphs"] = [{"id": x["id"], "text": x["text"]} for x in item["paragraphs"]]
    elif spec["mode"] == "write" and item["text"]:
        data["previousDraft"] = item["text"]
        if item["review"]:
            data["reviewNote"] = item["review"]["note"]
    return data


def plan(p, d):
    from . import providers, schedule

    ch, lang, item = locate(p, d)
    mode = d["mode"]
    dom.require(mode in ROLES, "未知任务类型")
    role = ROLES[mode] or ("中文写作" if lang == "zh" else "英文写作")
    if mode == "review":
        dom.require(
            item["text"] and item["basis"] == basis(p, ch) and not item["review"],
            "请先保存待审章节",
        )
        dom.require(p["roles"].get(role), "请先配置审稿模型")
        identity = [p["roles"][role], providers.profile(p, role)["model"]]
        dom.require(
            not any(x.get("writer") == identity for x in [*item["history"], item]),
            "独立审稿不能使用本章写作模型，请另选模型或人工审阅",
        )
    brief = {
        "research": "仅研究本章问题，核对逐字引文、反例和证据空缺，列出可辩驳的分论点。",
        "review": "独立审查本章，按段落 ID 指出引证错位、遗漏反例、术语问题及具体修改建议。不得代替人工批准。",
        "write": "仅写指定章节正文，不写标题。段落用空行隔开，每段逐项论证并附原始双括号引文，覆盖本章全部证据。"
        if lang == "zh"
        else "Write only this chapter in English, no heading. Separate paragraphs by blank lines. "
        "Cite evidence in each using original double brackets. Cover all selected evidence.",
    }[mode]
    spec = {"id": ch["id"], "lang": lang, "mode": mode, "fingerprint": marker(p, ch, lang)}
    if d.get("researchQueue"):
        dom.require(mode == "write", "仅本章写作可以转交已采纳的研读意见")
        spec["researchQueue"] = d["researchQueue"]
    context = task_context(p, spec)
    providers.prompt(p, role, ch["refs"], brief=brief, chapter=context)
    schedule.create(p, {"refs": ch["refs"], "steps": [{"role": role, "brief": brief}]})
    p["queue"]["chapter"] = spec


ACTIONS = {
    "paperTerms": set_terms,
    "chapterSave": save,
    "chapterReview": review,
    "paperAssemble": assemble,
    "chapterPlan": plan,
}


def apply(p, op, d):
    if op == "paperOutline":
        outline(p, d)
    else:
        dom.require(p.get("paper"), "请先生成章节目录")
        ACTIONS[op](p, d)
    if op != "chapterPlan":
        dom.invalidate(p)
