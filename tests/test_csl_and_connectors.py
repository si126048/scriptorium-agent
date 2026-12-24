"""Offline tests for CSL/GB/T 7714 formatter (P3-P02) and Connector SDK (P4-S01)."""

from __future__ import annotations

import json

import pytest

from apps.host import academic_connectors as ac
from apps.host import csl_format


def test_csl_styles_distinguish_printed_and_file_pages_and_export_bibtex_ris():
    meta = {
        "id": "src001",
        "author": "马克思",
        "title": "关于费尔巴哈的提纲",
        "edition": "1845 年稿本",
        "publisher": "示例出版社",
        "date": "2026-01",
        "doi": "",
        "url": "",
        "hash": "abcdef1234567890",
    }
    ev = {"id": "aaaa1111bbbb2222", "line": 3, "page": 2, "printedPage": "14a", "start": 10, "end": 20}

    gb = csl_format.format_reference(1, meta, ev, style="gbt7714", lang="zh")
    assert "[M]" in gb and "14a" in gb and "PDF 2" in gb and "DOI:" not in gb

    chi = csl_format.format_reference(1, meta, ev, style="chicago-note", lang="en")
    assert "*关于费尔巴哈的提纲*" in chi and "p. 14a" in chi and "doi:" not in chi

    apa = csl_format.format_reference(1, meta, ev, style="apa", lang="en")
    assert "(2026-01)." in apa and "https://doi.org/" not in apa

    bib = csl_format.export_bibtex([meta]).decode("utf-8")
    assert "@book{scr_src001," in bib and "title = {关于费尔巴哈的提纲}" in bib

    ris = csl_format.export_ris([meta]).decode("utf-8")
    assert "TY  - BOOK" in ris and "TI  - 关于费尔巴哈的提纲" in ris and "ER  - " in ris

    audit_ok = csl_format.verify_citation_bijection(["e1", "e2"], ["e1", "e2", "e3"])
    assert audit_ok["valid"] is True and audit_ok["unusedInBody"] == ["e3"]
    audit_bad = csl_format.verify_citation_bijection(["e1", "ghost"], ["e1"])
    assert audit_bad["valid"] is False and audit_bad["missingInRegistry"] == ["ghost"]


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://api.crossref.org/works",
        "https://127.0.0.1/works",
        "https://localhost/works",
        "https://169.254.169.254/latest/meta-data",
        "https://10.0.0.1/internal",
        "https://evil.example/works",
    ],
)
def test_connector_ssrf_guard_rejects_disallowed_urls(bad_url):
    with pytest.raises(ValueError, match="SSRF 防护"):
        ac.validate_outbound_url(bad_url, ("api.crossref.org",))


def test_connector_rights_manifest_metadata_only_and_authorized_oa_fetch():
    client = ac.ConnectorClient()
    assert client.capabilities("ncpss")["fulltextFetch"] is False

    def fake_search(url: str, headers: dict[str, str]) -> bytes:
        assert url.startswith("https://api.openalex.org/works?")
        return json.dumps(
            {
                "items": [
                    {
                        "id": "W1",
                        "doi": "10.0000/meta-only",
                        "title": "Metadata Only Work",
                        "author": "A",
                        "accessStatus": "metadata_only",
                    },
                    {
                        "id": "W2",
                        "doi": "10.0000/oa-work",
                        "title": "Open Access Work",
                        "author": "B",
                        "accessStatus": "open_access_fulltext",
                        "fulltextUrl": "https://api.openalex.org/works/W2/fulltext",
                    },
                ]
            }
        ).encode("utf-8")

    records = client.search("openalex", "dialectics", limit=5, transport_fn=fake_search)
    meta_only, oa_rec = records[0], records[1]
    assert meta_only["fulltextObtained"] is False
    assert meta_only["rights"]["training"] is False
    assert meta_only["rights"]["publicDistribution"] is False
    assert client.check_access(meta_only)["canFetchFulltext"] is False

    with pytest.raises(ValueError, match="未取得全文"):
        client.fetch_if_authorized("openalex", meta_only, user_approved=True, transport_fn=lambda u, h: b"x")

    with pytest.raises(ValueError, match="授权"):
        client.fetch_if_authorized("openalex", oa_rec, user_approved=False, transport_fn=lambda u, h: b"x")

    fetched = client.fetch_if_authorized(
        "openalex",
        oa_rec,
        user_approved=True,
        transport_fn=lambda u, h: b"Authorized OA short sample.",
    )
    assert fetched["record"]["fulltextObtained"] is True
    assert len(fetched["sha256"]) == 64
    assert fetched["record"]["rights"]["training"] is False
    assert fetched["record"]["rights"]["publicDistribution"] is False
    assert client.export_citation(oa_rec, "bibtex").startswith(b"@book{")
