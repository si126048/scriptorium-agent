"""Read-only metadata connectors. Requests never include project text or attachments."""

import json
import os
import re
from time import monotonic
from urllib.parse import quote

import httpx

from . import bibliography
from . import domain as dom

LIMIT = 4 << 20
MAX_ITEMS = 2000
BACKOFF = {}


def request(client, url, params, headers):
    host = httpx.URL(url).host
    dom.require(monotonic() >= BACKOFF.get(host, 0), "服务暂时限流，请稍后再试")
    with client.stream("GET", url, params=params, headers=headers) as response:
        delay = response.headers.get("Backoff") or response.headers.get("Retry-After")
        if delay:
            BACKOFF[host] = monotonic() + (int(delay) if delay.isdigit() else 60)
        if response.status_code in (429, 503):
            if not delay:
                BACKOFF[host] = monotonic() + 60
            raise ValueError("服务暂时限流，请稍后再试")
        if response.status_code in (401, 403):
            raise ValueError("书目库访问被拒绝，请检查账号与只读权限")
        dom.require(response.status_code == 200, "书目服务未返回可用记录")
        data = bytearray()
        for chunk in response.iter_bytes(chunk_size=65536):
            data.extend(chunk)
            dom.require(len(data) <= LIMIT, "书目响应超过 4 MB")
        return json.loads(data), response.headers


def crossref(client, data):
    doi = dom.field(data, "doi", 300)
    doi = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", doi, flags=re.IGNORECASE)
    dom.require(re.fullmatch(r"10\.\d{4,9}/[^\s?#]+", doi), "请填写有效 DOI")
    url = "https://api.crossref.org/works/" + quote(doi, safe="/")
    payload, _ = request(
        client,
        url,
        {},
        {"User-Agent": "Scriptorium/4.0 (https://github.com/si126048/scriptorium-agent)"},
    )
    work = payload["message"]
    dom.require(work["DOI"].casefold() == doi.casefold(), "返回的 DOI 与请求不符")
    title = work.get("title") or []
    dom.require(title, "该记录缺少标题")
    item = {
        "title": title[0],
        "id": doi.casefold(),
        "DOI": work["DOI"],
        "author": work.get("author", []),
        "publisher": work.get("publisher"),
        "container-title": (work.get("container-title") or [""])[0],
        "issued": work.get("published") or work.get("issued"),
        "URL": work.get("URL"),
        "type": work.get("type"),
    }
    return {
        "library": "Crossref",
        "records": [bibliography.normalize(item, "Crossref")],
        "deleted": [],
        "version": None,
    }


def zotero(client, data, cursors):
    mode = data["mode"]
    scope = data["scope"]
    number = dom.field(data, "number", 18)
    dom.require(
        mode in ("local", "web")
        and scope in ("users", "groups")
        and number.isascii()
        and number.isdecimal(),
        "请填写数字形式的 Zotero 库 ID",
    )
    base = "http://127.0.0.1:23119/api" if mode == "local" else "https://api.zotero.org"
    library = f"Zotero/{mode}/{scope}/{number}"
    endpoint = f"{base}/{scope}/{number}"
    headers = {"Zotero-API-Version": "3"}
    if mode == "web":
        token = os.getenv("ZOTERO_API_KEY")
        dom.require(token, "在线同步需在启动环境中配置 ZOTERO_API_KEY")
        headers["Zotero-API-Key"] = token
    since = cursors.get(library, 0) if mode == "web" else 0
    params = {"format": "json", "limit": 100, "includeTrashed": 1}
    if since:
        params["since"] = since
    version = None
    records, deleted = [], set()
    seen = set()
    expected_total = None
    start = 0
    while True:
        page, info = request(client, endpoint + "/items/top", {**params, "start": start}, headers)
        current = int(info["Last-Modified-Version"])
        total = int(info["Total-Results"])
        dom.require(expected_total is None or total == expected_total, "书目数量已变化，请重新读取")
        expected_total = total
        dom.require(
            since <= current and (version is None or current == version),
            "同步期间书目库已变化，请重新读取",
        )
        version = current
        dom.require(
            0 <= total <= MAX_ITEMS and isinstance(page, list) and start + len(page) <= total,
            "单次同步最多 2000 条变更",
        )
        for entry in page:
            item = entry["data"]
            key = entry["key"]
            dom.require(isinstance(key, str) and key not in seen, "书目分页出现重复条目")
            seen.add(key)
            if item.get("deleted"):
                deleted.add(key)
                continue
            record = bibliography.normalize(
                {**item, "key": key, "version": entry["version"]}, library
            )
            if record:
                records.append(record)
        start += len(page)
        if start == total:
            break
        dom.require(page, "书目分页数据不完整")
    if since:
        changes, info = request(client, endpoint + "/deleted", {"since": since}, headers)
        dom.require(
            int(info["Last-Modified-Version"]) == version, "同步期间书目库已变化，请重新读取"
        )
        deleted.update(changes.get("items", []))
    dom.require(
        not any(item["key"] in deleted for item in records), "书目同时出现更新和删除，请重新读取"
    )
    return {"library": library, "records": records, "deleted": sorted(deleted), "version": version}


def fetch(data, cursors):
    dom.require(data.get("consent") is True, "请确认本次书目查询")
    try:
        with httpx.Client(timeout=12, follow_redirects=False, trust_env=False) as client:
            if data["mode"] == "crossref":
                return crossref(client, data)
            return zotero(client, data, cursors)
    except (
        httpx.HTTPError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        json.JSONDecodeError,
    ) as exc:
        raise ValueError("书目服务连接失败或数据不完整，请核对库 ID 和服务状态") from exc


def apply(p, batch):
    library = batch["library"]
    removed = set(batch["deleted"])
    for item in p.get("bibliography", []):
        if item["library"] == library and item["key"] in removed:
            item["removed"] = True
            p.get("bibConflicts", {}).pop(item["id"], None)
            if any(s.get("bibliography") == item["id"] for s in p["sources"]):
                dom.invalidate(p)
    bibliography.merge_records(p, batch["records"])
    if batch["version"] is not None:
        p.setdefault("bibCursors", {})[library] = batch["version"]
    p.setdefault("bibHistory", []).append(
        {
            "library": library,
            "version": batch["version"],
            "revision": p["rev"],
            "records": len(batch["records"]),
            "deleted": len(removed),
        }
    )
