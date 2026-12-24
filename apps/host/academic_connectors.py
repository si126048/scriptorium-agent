"""Academic Connector SDK with explicit rights manifests and SSRF guard (P4-S01).

Whitepaper §9 contract:
- 6 methods: `capabilities`, `search`, `get_metadata`, `check_access`,
  `fetch_if_authorized`, `export_citation`.
- Metadata retrieval NEVER marks fulltext as read.
- Training and public redistribution default strictly to `False`.
- Outbound URLs enforce HTTPS-only, official host allowlists, and reject IP
  literals, loopback, RFC1918 private ranges, and link-local/metadata addresses.
"""

from __future__ import annotations

import ipaddress
import json
import os
from collections.abc import Callable
from hashlib import sha256
from typing import Any
from urllib.parse import quote, quote_plus, urlsplit

import httpx

from . import csl_format

USER_AGENT = "Scriptorium/4.0 (https://github.com/si126048/scriptorium-agent)"

CONNECTOR_REGISTRY: dict[str, dict[str, Any]] = {
    "crossref": {
        "name": "Crossref REST API",
        "allowedHosts": ("api.crossref.org",),
        "fulltextFetch": False,
        "authRequired": False,
        "status": "metadata_only",
    },
    "openalex": {
        "name": "OpenAlex Works API",
        "allowedHosts": ("api.openalex.org",),
        "fulltextFetch": True,
        "authRequired": False,
        "status": "open_access_only",
    },
    "mega": {
        "name": "MEGAdigital Catalog",
        "allowedHosts": ("telota.bbaw.de", "mega.bbaw.de"),
        "fulltextFetch": False,
        "authRequired": True,
        "status": "planned",
    },
    "ncpss": {
        "name": "国家哲学社会科学文献中心 (NCPSSD)",
        "allowedHosts": ("www.ncpssd.cn", "ncpssd.cn"),
        "fulltextFetch": False,
        "authRequired": True,
        "status": "planned",
    },
    "local_csl": {
        "name": "Local CSL-JSON Import",
        "allowedHosts": (),
        "fulltextFetch": False,
        "authRequired": False,
        "status": "offline",
    },
}


def default_rights(*, fulltext_authorized: bool = False) -> dict[str, bool]:
    """Return conservative default rights flags for an academic record."""
    return {
        "discovery": True,
        "preview": True,
        "fulltext": bool(fulltext_authorized),
        "indexing": bool(fulltext_authorized),
        "externalModelProcessing": False,
        "training": False,
        "publicDistribution": False,
        "fulltextRead": False,
    }


def validate_outbound_url(url: str, allowed_hosts: tuple[str, ...]) -> str:
    """Reject non-HTTPS, IP literals, private/loopback/metadata hosts, and non-allowlisted hosts."""
    parsed = urlsplit(str(url or "").strip())
    if parsed.scheme.lower() != "https":
        raise ValueError("SSRF 防护：外部连接器仅允许 HTTPS 协议")
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host or host in ("localhost", "localhost.localdomain"):
        raise ValueError("SSRF 防护：禁止访问本地回环地址")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("SSRF 防护：禁止直接请求 IP 字面量地址")
    if host not in {h.lower() for h in allowed_hosts}:
        raise ValueError(f"SSRF 防护：主机 {host} 不在连接器官方白名单内")
    return url


def default_http_transport(timeout: float = 12.0, max_bytes: int = 4 << 20) -> TransportFn:
    """Create a read-only, redirect-free, no-env-proxy httpx transport for allowlisted APIs."""

    def _transport(url: str, headers: dict[str, str]) -> bytes:
        req_headers = {"User-Agent": USER_AGENT, **headers}
        try:
            with httpx.Client(
                timeout=timeout, follow_redirects=False, trust_env=False
            ) as client, client.stream("GET", url, headers=req_headers) as response:
                data = bytearray()
                for chunk in response.iter_bytes(chunk_size=65536):
                    data.extend(chunk)
                    if len(data) > max_bytes:
                        raise ValueError("外部学术接口响应超过 4 MB 上限")
                if response.status_code in (429, 503):
                    detail = ""
                    try:
                        parsed = json.loads(data.decode("utf-8", "replace"))
                        if isinstance(parsed, dict) and (
                            "creditsRequired" in parsed or "reason" in parsed
                        ):
                            detail = f"（{parsed.get('reason') or parsed.get('message') or 'credit-gated'}）"
                    except json.JSONDecodeError:
                        pass
                    raise ValueError(
                        f"外部学术接口限流或需要 API Key / 额度{detail}，请稍后重试或配置对应环境变量"
                    )
                if response.status_code in (401, 403):
                    raise ValueError("外部学术接口拒绝访问，请检查只读权限或 API Key")
                if response.status_code == 404:
                    raise ValueError("外部学术接口未找到该文献记录")
                if response.status_code != 200:
                    raise ValueError(f"外部学术接口返回异常状态码: {response.status_code}")
                return bytes(data)
        except httpx.HTTPError as exc:
            raise ValueError(f"外部学术接口连接失败: {type(exc).__name__}") from exc

    return _transport


def _extract_date_parts(raw_date: Any) -> str:
    if isinstance(raw_date, dict):
        parts = raw_date.get("date-parts") or []
        if parts and isinstance(parts[0], list) and parts[0]:
            formatted = []
            for idx, item in enumerate(parts[0][:3]):
                s = str(item)
                formatted.append(s.zfill(2) if idx > 0 and s.isdigit() else s)
            return "-".join(formatted)
    if isinstance(raw_date, (int, str)):
        return str(raw_date)
    return ""


def _strip_doi_prefix(value: str) -> str:
    v = value.strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/"):
        if v.lower().startswith(prefix):
            return v[len(prefix) :]
    return v


def _normalize_record(
    connector_id: str,
    raw: dict[str, Any],
) -> dict[str, Any]:
    allowed_hosts = CONNECTOR_REGISTRY.get(connector_id, {}).get("allowedHosts", ())
    is_openalex = any(k in raw for k in ("display_name", "authorships", "open_access"))

    if is_openalex:
        title_raw = raw.get("title") or raw.get("display_name") or ""
        title = title_raw[0] if isinstance(title_raw, list) and title_raw else str(title_raw)
        authorships = raw.get("authorships") or []
        author_names = [
            str((a.get("author") or {}).get("display_name") or "").strip()
            for a in authorships
            if isinstance(a, dict)
        ]
        author = "; ".join(n for n in author_names if n)
        date = str(raw.get("publication_year") or raw.get("publication_date") or "")
        doi = _strip_doi_prefix(str(raw.get("doi") or ""))
        primary_loc = raw.get("primary_location") or {}
        source_obj = primary_loc.get("source") if isinstance(primary_loc, dict) else None
        publisher = ""
        edition = ""
        if isinstance(source_obj, dict):
            publisher = str(
                source_obj.get("host_organization_name") or source_obj.get("display_name") or ""
            )
            edition = str(source_obj.get("display_name") or "")
        url = str(raw.get("doi") or raw.get("id") or "")
        oa = raw.get("open_access") or {}
        oa_url_raw = oa.get("oa_url") if isinstance(oa, dict) else None
        oa_url_str = str(oa_url_raw).strip() if oa_url_raw else None
        fulltext_url: str | None = None
        if isinstance(oa, dict) and oa.get("is_oa") and oa_url_str:
            try:
                validate_outbound_url(oa_url_str, allowed_hosts)
                access_status = "open_access_fulltext"
                fulltext_url = oa_url_str
            except ValueError:
                access_status = "open_access_external"
                fulltext_url = None
        else:
            access_status = str(raw.get("accessStatus") or "metadata_only")
            if access_status == "open_access_fulltext" and raw.get("fulltextUrl"):
                fulltext_url = str(raw["fulltextUrl"])
        rights = default_rights(
            fulltext_authorized=(access_status == "open_access_fulltext" and bool(fulltext_url))
        )
        record: dict[str, Any] = {
            "connector": connector_id,
            "id": str(raw.get("id") or doi),
            "doi": doi,
            "title": title,
            "author": author,
            "date": date,
            "publisher": publisher,
            "edition": edition,
            "url": url,
            "fulltextUrl": fulltext_url,
            "accessStatus": access_status,
            "fulltextObtained": False,
            "fulltextHash": None,
            "rights": rights,
        }
        if oa_url_str and access_status == "open_access_external":
            record["oaUrl"] = oa_url_str
        return record

    # Crossref or synthetic test shape
    title_val = raw.get("title") or ""
    if isinstance(title_val, list):
        title = next((str(t).strip() for t in title_val if str(t).strip()), "")
    else:
        title = str(title_val)

    author_val = raw.get("author") or ""
    if isinstance(author_val, list):
        parts = []
        for person in author_val:
            if isinstance(person, dict):
                if person.get("name"):
                    parts.append(str(person["name"]).strip())
                else:
                    fam = str(person.get("family") or "").strip()
                    giv = str(person.get("given") or "").strip()
                    if fam and giv:
                        parts.append(f"{fam}, {giv}")
                    elif fam or giv:
                        parts.append(fam or giv)
            elif person:
                parts.append(str(person).strip())
        author = "; ".join(p for p in parts if p)
    else:
        author = str(author_val)

    doi = _strip_doi_prefix(str(raw.get("doi") or raw.get("DOI") or ""))
    date = _extract_date_parts(raw.get("date") or raw.get("issued") or raw.get("published"))
    container_val = raw.get("container-title") or []
    container_first = (
        str(container_val[0]).strip()
        if isinstance(container_val, list) and container_val and container_val[0]
        else ""
    )
    edition = str(raw.get("edition") or container_first or "")
    url = str(raw.get("url") or raw.get("URL") or "")
    access_status = str(raw.get("accessStatus") or "metadata_only")
    oa_url = raw.get("fulltextUrl")
    rights = default_rights(
        fulltext_authorized=(access_status == "open_access_fulltext" and bool(oa_url))
    )
    return {
        "connector": connector_id,
        "id": str(raw.get("id") or doi),
        "doi": doi,
        "title": title,
        "author": author,
        "date": date,
        "publisher": str(raw.get("publisher") or ""),
        "edition": edition,
        "url": url,
        "fulltextUrl": str(oa_url) if oa_url else None,
        "accessStatus": access_status,
        "fulltextObtained": False,
        "fulltextHash": None,
        "rights": rights,
    }


TransportFn = Callable[[str, dict[str, str]], bytes]


class ConnectorClient:
    """Offline-testable facade implementing the 6 Whitepaper §9 connector methods."""

    def capabilities(self, connector_id: str) -> dict[str, Any]:
        if connector_id not in CONNECTOR_REGISTRY:
            raise ValueError(f"未知连接器: {connector_id}")
        return {"id": connector_id, **CONNECTOR_REGISTRY[connector_id]}

    def search(
        self,
        connector_id: str,
        query: str,
        *,
        limit: int = 10,
        transport_fn: TransportFn | None = None,
    ) -> list[dict[str, Any]]:
        caps = self.capabilities(connector_id)
        q = str(query or "").strip()
        if not q or limit < 1 or limit > 50:
            raise ValueError("查询词为空或 limit 超出范围 (1–50)")
        if connector_id == "local_csl":
            return []
        if transport_fn is None:
            raise ValueError("离线模式未提供 transport_fn；请显式授权联网后再调用")
        host = caps["allowedHosts"][0]
        if connector_id == "openalex":
            base_url = f"https://{host}/works?search={quote_plus(q)}&per-page={limit}"
            validate_outbound_url(base_url, caps["allowedHosts"])
            api_key = os.getenv("OPENALEX_API_KEY", "").strip()
            request_url = f"{base_url}&api_key={quote_plus(api_key)}" if api_key else base_url
        else:
            request_url = f"https://{host}/works?query={quote_plus(q)}&rows={limit}"
            validate_outbound_url(request_url, caps["allowedHosts"])
        raw = transport_fn(request_url, {"Accept": "application/json"})
        data = json.loads(raw.decode("utf-8"))
        if isinstance(data, dict) and data.get("error"):
            raise ValueError(
                f"连接器 {connector_id} 返回错误: {data.get('message') or data.get('error')}"
            )
        if isinstance(data.get("message"), dict) and "items" in data["message"]:
            items = data["message"]["items"] or []
        elif "results" in data:
            items = data["results"] or []
        else:
            items = data.get("items") or []
        return [_normalize_record(connector_id, item) for item in items[:limit]]

    def get_metadata(
        self,
        connector_id: str,
        identifier: str,
        *,
        transport_fn: TransportFn | None = None,
    ) -> dict[str, Any]:
        caps = self.capabilities(connector_id)
        ident = str(identifier or "").strip()
        if not ident:
            raise ValueError("标识符不能为空")
        if transport_fn is None:
            raise ValueError("离线模式未提供 transport_fn；请显式授权联网后再调用")
        host = caps["allowedHosts"][0]
        if connector_id == "crossref":
            cleaned = _strip_doi_prefix(ident)
            url = f"https://{host}/works/{quote(cleaned, safe='/')}"
        elif connector_id == "openalex":
            if ident.startswith("10."):
                url = f"https://{host}/works/https://doi.org/{quote(ident, safe='/')}"
            elif ident.lower().startswith("https://doi.org/"):
                url = f"https://{host}/works/{quote(ident, safe=':/')}"
            else:
                url = f"https://{host}/works/{quote(ident, safe='')}"
        else:
            url = f"https://{host}/works/{quote(ident, safe='')}"
        validate_outbound_url(url, caps["allowedHosts"])
        raw = transport_fn(url, {"Accept": "application/json"})
        data = json.loads(raw.decode("utf-8"))
        if isinstance(data, dict) and data.get("error"):
            raise ValueError(
                f"连接器 {connector_id} 返回错误: {data.get('message') or data.get('error')}"
            )
        if connector_id == "crossref" and isinstance(data.get("message"), dict):
            data = data["message"]
        return _normalize_record(connector_id, data)

    def check_access(self, record: dict[str, Any]) -> dict[str, Any]:
        rights = record.get("rights") or default_rights(fulltext_authorized=False)
        status = record.get("accessStatus", "metadata_only")
        can_fetch = (
            status == "open_access_fulltext"
            and bool(rights.get("fulltext"))
            and bool(record.get("fulltextUrl"))
        )
        reason = (
            "开放获取全文可供授权下载"
            if can_fetch
            else "仅有元数据或需机构授权，未取得全文不得标为已读"
        )
        return {"canFetchFulltext": can_fetch, "accessStatus": status, "reason": reason, "rights": rights}

    def fetch_if_authorized(
        self,
        connector_id: str,
        record: dict[str, Any],
        *,
        user_approved: bool = False,
        transport_fn: TransportFn | None = None,
    ) -> dict[str, Any]:
        caps = self.capabilities(connector_id)
        if not user_approved:
            raise ValueError("需要用户明确授权后方可下载全文")
        if not caps["fulltextFetch"]:
            raise ValueError(f"连接器 {connector_id} 仅支持元数据，不支持抓全文")
        access = self.check_access(record)
        if not access["canFetchFulltext"]:
            raise ValueError(access["reason"])
        target_url = validate_outbound_url(str(record["fulltextUrl"]), caps["allowedHosts"])
        if transport_fn is None:
            raise ValueError("离线模式未提供 transport_fn")
        body = transport_fn(target_url, {"Accept": "text/plain, text/markdown, application/pdf"})
        digest = sha256(body).hexdigest()
        updated = dict(record)
        updated["fulltextObtained"] = True
        updated["fulltextHash"] = digest
        updated["rights"] = {**access["rights"], "fulltextRead": False}
        return {"record": updated, "bytes": body, "sha256": digest}

    def export_citation(self, record: dict[str, Any], fmt: str = "csl") -> bytes:
        if fmt == "csl":
            return json.dumps(record, ensure_ascii=False, indent=2).encode("utf-8")
        if fmt == "bibtex":
            return csl_format.export_bibtex([record])
        if fmt == "ris":
            return csl_format.export_ris([record])
        raise ValueError(f"不支持的引文导出格式: {fmt}")
