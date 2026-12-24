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
from collections.abc import Callable
from hashlib import sha256
from typing import Any
from urllib.parse import urlsplit

from . import csl_format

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


def _normalize_record(
    connector_id: str,
    raw: dict[str, Any],
) -> dict[str, Any]:
    access_status = str(raw.get("accessStatus") or "metadata_only")
    oa_url = raw.get("fulltextUrl")
    rights = default_rights(fulltext_authorized=(access_status == "open_access_fulltext" and bool(oa_url)))
    return {
        "connector": connector_id,
        "id": str(raw.get("id") or raw.get("doi") or ""),
        "doi": str(raw.get("doi") or ""),
        "title": str(raw.get("title") or ""),
        "author": str(raw.get("author") or ""),
        "date": str(raw.get("date") or ""),
        "publisher": str(raw.get("publisher") or ""),
        "edition": str(raw.get("edition") or ""),
        "url": str(raw.get("url") or ""),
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
        url = validate_outbound_url(f"https://{host}/works?query={q}&rows={limit}", caps["allowedHosts"])
        raw = transport_fn(url, {"Accept": "application/json"})
        data = json.loads(raw.decode("utf-8"))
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
        url = validate_outbound_url(f"https://{host}/works/{ident}", caps["allowedHosts"])
        raw = transport_fn(url, {"Accept": "application/json"})
        return _normalize_record(connector_id, json.loads(raw.decode("utf-8")))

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
