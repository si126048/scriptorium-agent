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


def test_crossref_real_envelope_search_and_metadata_normalization():
    client = ac.ConnectorClient()
    search_payload = {
        "status": "ok",
        "message-type": "work-list",
        "message": {
            "total-results": 1,
            "items": [
                {
                    "DOI": "10.4324/9781315094151-38",
                    "title": ["The Fetishism of the Commodity and Its Secret"],
                    "author": [{"family": "Marx", "given": "Karl"}],
                    "issued": {"date-parts": [[2007, 5]]},
                    "publisher": "Routledge",
                    "container-title": ["Social Theory"],
                    "URL": "https://doi.org/10.4324/9781315094151-38",
                }
            ],
        },
    }
    single_payload = {
        "status": "ok",
        "message-type": "work",
        "message": search_payload["message"]["items"][0],
    }

    def fake_search(url: str, headers: dict[str, str]) -> bytes:
        assert "api.crossref.org/works?query=" in url
        return json.dumps(search_payload).encode("utf-8")

    def fake_meta(url: str, headers: dict[str, str]) -> bytes:
        assert url == "https://api.crossref.org/works/10.4324/9781315094151-38"
        return json.dumps(single_payload).encode("utf-8")

    items = client.search("crossref", "commodity fetishism", limit=2, transport_fn=fake_search)
    assert len(items) == 1
    rec = items[0]
    assert rec["doi"] == "10.4324/9781315094151-38"
    assert rec["title"] == "The Fetishism of the Commodity and Its Secret"
    assert rec["author"] == "Marx, Karl"
    assert rec["date"] == "2007-05"
    assert rec["publisher"] == "Routledge"
    assert rec["edition"] == "Social Theory"
    assert rec["url"] == "https://doi.org/10.4324/9781315094151-38"
    assert rec["rights"]["fulltextRead"] is False
    assert rec["rights"]["training"] is False

    meta = client.get_metadata(
        "crossref",
        "https://doi.org/10.4324/9781315094151-38",
        transport_fn=fake_meta,
    )
    assert meta["doi"] == "10.4324/9781315094151-38"
    assert meta["title"] == "The Fetishism of the Commodity and Its Secret"
    assert meta["rights"]["fulltextRead"] is False


def test_openalex_real_work_normalization_and_credit_error():
    client = ac.ConnectorClient()
    oa_work = {
        "id": "https://openalex.org/W123456",
        "doi": "https://doi.org/10.4324/9781315094151-38",
        "display_name": "The Fetishism of the Commodity and Its Secret",
        "publication_year": 2007,
        "authorships": [
            {"author": {"display_name": "Karl Marx"}},
            {"author": {"display_name": "Friedrich Engels"}},
        ],
        "primary_location": {
            "source": {
                "display_name": "Capital Studies",
                "host_organization_name": "Example Academic Press",
            }
        },
        "open_access": {
            "is_oa": True,
            "oa_status": "green",
            "oa_url": "https://repository.example.edu/paper.pdf",
        },
    }

    rec = client.get_metadata(
        "openalex",
        "10.4324/9781315094151-38",
        transport_fn=lambda u, h: json.dumps(oa_work).encode("utf-8"),
    )
    assert rec["title"] == "The Fetishism of the Commodity and Its Secret"
    assert rec["author"] == "Karl Marx; Friedrich Engels"
    assert rec["date"] == "2007"
    assert rec["doi"] == "10.4324/9781315094151-38"
    assert rec["publisher"] == "Example Academic Press"
    assert rec["accessStatus"] == "open_access_external"
    assert rec["fulltextUrl"] is None
    assert rec["oaUrl"] == "https://repository.example.edu/paper.pdf"
    assert client.check_access(rec)["canFetchFulltext"] is False
    assert rec["rights"]["fulltextRead"] is False
    assert rec["rights"]["training"] is False

    credit_err = {
        "error": "rate_limit",
        "message": "Daily budget exhausted",
        "creditsRequired": 10,
    }
    with pytest.raises(ValueError, match="Daily budget exhausted"):
        client.search(
            "openalex",
            "commodity fetishism",
            limit=2,
            transport_fn=lambda u, h: json.dumps(credit_err).encode("utf-8"),
        )


def test_crossref_search_url_encodes_spaces_and_openalex_uses_search_param(monkeypatch):
    monkeypatch.delenv("OPENALEX_API_KEY", raising=False)
    client = ac.ConnectorClient()
    seen: list[str] = []

    def capture(url: str, headers: dict[str, str]) -> bytes:
        seen.append(url)
        if "crossref" in url:
            return json.dumps({"status": "ok", "message": {"items": []}}).encode("utf-8")
        return json.dumps({"results": []}).encode("utf-8")

    client.search("crossref", "commodity fetishism marx", limit=3, transport_fn=capture)
    client.search("openalex", "commodity fetishism marx", limit=2, transport_fn=capture)

    assert seen[0] == "https://api.crossref.org/works?query=commodity+fetishism+marx&rows=3"
    assert seen[1] == "https://api.openalex.org/works?search=commodity+fetishism+marx&per-page=2"


def test_bibtex_and_ris_accept_csl_json_uppercase_doi_url_and_issued():
    csl_record = {
        "id": "rec123456",
        "type": "chapter",
        "title": "The Fetishism of the Commodity and Its Secret",
        "author": [{"literal": "Karl Marx"}],
        "issued": {"date-parts": [[2007, 5]]},
        "DOI": "10.4324/9781315094151-38",
        "URL": "https://doi.org/10.4324/9781315094151-38",
        "container-title": "Social Theory",
        "publisher": "Routledge",
    }
    bib = csl_format.export_bibtex([csl_record]).decode("utf-8")
    assert "doi = {10.4324/9781315094151-38}" in bib
    assert "url = {https://doi.org/10.4324/9781315094151-38}" in bib
    assert "author = {Karl Marx}" in bib
    assert "year = {2007}" in bib
    assert "edition = {Social Theory}" in bib

    ris = csl_format.export_ris([csl_record]).decode("utf-8")
    assert "DO  - 10.4324/9781315094151-38" in ris
    assert "UR  - https://doi.org/10.4324/9781315094151-38" in ris
    assert "AU  - Karl Marx" in ris
    assert "PY  - 2007" in ris
