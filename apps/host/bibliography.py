"""Read local bibliographic exports without treating metadata as source text."""

import json
import re
from urllib.parse import urlsplit

from scriptorium.plugin.security import has_credentials

from . import domain as dom


def value(item, key, limit=500):
    raw = item.get(key) or ""
    dom.require(isinstance(raw, (int, str)) and len(str(raw)) <= limit, "请检查书目字段 " + key)
    return " ".join(str(raw).split())


def creator(person):
    if person.get("literal") or person.get("name"):
        return value(person, "literal") or value(person, "name")
    return " ".join(
        v
        for v in (
            value(person, "family") or value(person, "lastName"),
            value(person, "given") or value(person, "firstName"),
        )
        if v
    )


def normalize(item, library):
    zotero = "itemType" in item
    kind = value(item, "itemType" if zotero else "type")
    if kind in ("attachment", "note", "annotation"):
        return None
    title = " ".join(dom.field(item, "title", 1000).split())
    people = item.get("creators" if zotero else "author") or []
    dom.require(isinstance(people, list) and len(people) <= 100, "作者字段无效")
    names = [creator(p) for p in people if p.get("creatorType", "author") == "author"]
    date = value(item, "date") if zotero else ""
    if not zotero and item.get("issued"):
        date_parts = item["issued"].get("date-parts", [])
        if date_parts and date_parts[0]:
            date = "-".join(str(n) for n in date_parts[0][:3])
    doi = value(item, "DOI").removeprefix("https://doi.org/")
    url = value(item, "url" if zotero else "URL", 1500)
    if url:
        parsed = urlsplit(url)
        dom.require(
            parsed.scheme in ("https", "http") and parsed.hostname and not parsed.username,
            "书目网址无效",
        )
    key = value(item, "key" if zotero else "id")
    record = {
        "title": title,
        "author": "; ".join(n for n in names if n),
        "date": date,
        "edition": value(item, "edition"),
        "publisher": value(item, "publisher"),
        "container": value(item, "publicationTitle" if zotero else "container-title"),
        "doi": doi,
        "url": url,
        "type": kind,
        "key": key,
        "library": library,
        "version": value(item, "version") if zotero else "",
    }
    dom.require(not has_credentials(json.dumps(record, ensure_ascii=False)), "书目含疑似凭据")
    identity = key or doi.casefold() or dom.digest(json.dumps(record, ensure_ascii=False))
    record["id"] = dom.digest(json.dumps([library, identity], ensure_ascii=False))[:16]
    return record


def parse(data):
    text = dom.field(data, "text", 4 << 20)
    library = dom.field(data, "library", 100)
    try:
        raw = json.loads(text)
        items = raw.get("items", [raw]) if isinstance(raw, dict) else raw
        dom.require(isinstance(items, list) and 0 < len(items) <= 2000, "每次导入 1 至 2000 条书目")
        records = {}
        for item in items:
            if "data" in item and isinstance(item["data"], dict):
                item = {**item["data"], "key": item.get("key"), "version": item.get("version")}
            record = normalize(item, library)
            if record:
                key = record["id"]
                dom.require(
                    key not in records or records[key] == record, "文件中同一标识对应多条不同书目"
                )
                records[key] = record
    except (TypeError, AttributeError, KeyError, IndexError, json.JSONDecodeError) as exc:
        raise ValueError("请使用 Zotero JSON 或 CSL-JSON 书目文件") from exc
    dom.require(records, "未找到可导入的书目")
    return list(records.values())


def merge(p, data):
    merge_records(p, parse(data))


def merge_records(p, records):
    current = {record["id"]: record for record in p.get("bibliography", [])}
    conflicts = p.setdefault("bibConflicts", {})
    known = {r["doi"].casefold(): r for r in current.values() if r["doi"]}
    for item in records:
        key = item["id"]
        old = current.get(key)
        if not old and item["doi"]:
            old = known.get(item["doi"].casefold())
        if old:
            if (
                old.get("removed")
                and old["library"] == item["library"]
                and old["key"] == item["key"]
            ):
                old.pop("removed")
            if old != {**item, "id": old["id"]}:
                conflicts[old["id"]] = item
                if any(s.get("bibliography") == old["id"] for s in p["sources"]):
                    dom.invalidate(p)
            continue
        current[key] = item
        if item["doi"]:
            known[item["doi"].casefold()] = item
    p["bibliography"] = list(current.values())


def resolve(p, data):
    key = data["id"]
    incoming = p.get("bibConflicts", {}).get(key)
    dom.require(incoming and data["decision"] in ("replace", "keep"), "请先选择冲突版本")
    if data["decision"] == "replace":
        record = dom.pick(p["bibliography"], key)
        if (
            record["version"].isdigit()
            and incoming["version"].isdigit()
            and record["key"] == incoming["key"]
        ):
            dom.require(
                int(incoming["version"]) >= int(record["version"]), "导入版本较旧，请保留当前书目"
            )
        record.update(incoming, id=key)
        record.pop("removed", None)
        if any(s.get("bibliography") == key for s in p["sources"]):
            dom.invalidate(p)
    del p["bibConflicts"][key]


def bind(p, data):
    source = dom.pick(p["sources"], data["source"])
    key = data.get("id")
    if key:
        dom.require(not dom.pick(p["bibliography"], key).get("removed"), "该书目已在远端删除")
        source["bibliography"] = key
    else:
        source.pop("bibliography", None)
    dom.invalidate(p)


def metadata(p, source):
    if not source.get("bibliography"):
        return source
    record = dom.pick(p["bibliography"], source["bibliography"])
    result = {**source}
    for key in ("title", "author", "date", "publisher", "container", "doi", "url"):
        if record.get(key):
            result[key] = record[key]
    return result


def csl(record):
    item = {
        "id": record["id"],
        "type": {"journalArticle": "article-journal", "bookSection": "chapter"}.get(
            record.get("type"), record.get("type") or "document"
        ),
        "title": record["title"],
    }
    for key, target in (
        ("edition", "edition"),
        ("url", "URL"),
        ("doi", "DOI"),
        ("publisher", "publisher"),
        ("container", "container-title"),
    ):
        if record.get(key):
            item[target] = record[key]
    if record.get("author"):
        item["author"] = [{"literal": name} for name in record["author"].split("; ")]
    if re.fullmatch(r"\d{4}(?:-\d{1,2}){0,2}", record.get("date", "")):
        item["issued"] = {"date-parts": [[int(n) for n in record["date"].split("-")]]}
    return item
