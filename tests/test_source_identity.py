"""Offline tests for 5-layer source identity, printed/file pages & TEI-XML import (P2-L01)."""

from __future__ import annotations

import base64

import pytest

from apps.host import domain, sources

SAMPLE_TEI = """<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0">
  <teiHeader>
    <fileDesc>
      <titleStmt>
        <title>合成校读 TEI 样本</title>
        <author>合成编者</author>
      </titleStmt>
      <editionStmt><edition>1845 模拟底本</edition></editionStmt>
      <publicationStmt><date>2026</date></publicationStmt>
    </fileDesc>
    <profileDesc><langUsage><language ident="zh">中文</language></langUsage></profileDesc>
  </teiHeader>
  <text>
    <body>
      <pb n="14a"/>
      <p>🌿 甲页载有三道刻痕。</p>
      <pb n="14b"/>
      <p>乙页记曰：仅据目验，未加拓印。</p>
    </body>
  </text>
</TEI>
""".encode()


def test_tei_xml_import_printed_page_mapping_and_identity_card():
    p = domain.new_project({"title": "TEI Test", "question": "Q"})
    domain.mutate(
        p,
        "upload",
        {
            "edition": "1845 模拟底本",
            "name": "witness_one.tei",
            "base64": base64.b64encode(SAMPLE_TEI).decode("ascii"),
        },
        None,
    )
    src = p["sources"][0]
    assert src["format"] == "tei-xml"
    assert src["title"] == "合成校读 TEI 样本"
    assert src["author"] == "合成编者"
    assert src["lang"] == "zh"
    assert src["identity"]["schema"] == "SourceIdentity/1"
    assert src["identity"]["artifact"]["printedPageCount"] == 2

    idx_a = src["text"].index("三道刻痕")
    idx_b = src["text"].index("仅据目验")
    domain.mutate(p, "quote", {"source": src["id"], "start": idx_a, "end": idx_a + 4, "quote": "三道刻痕"}, None)
    domain.mutate(p, "quote", {"source": src["id"], "start": idx_b, "end": idx_b + 4, "quote": "仅据目验"}, None)
    assert p["evidence"][0]["printedPage"] == "14a"
    assert p["evidence"][1]["printedPage"] == "14b"
    assert p["evidence"][0]["page"] is None  # No PDF file pages in TEI witness

    # Identical content uploaded under a different filename keeps identical 5-layer IDs
    parsed2 = sources.parse_tei_xml(SAMPLE_TEI, "renamed_copy.xml")
    s2 = domain.source(
        parsed2["title"],
        parsed2["edition"],
        parsed2["text"],
        domain.digest(SAMPLE_TEI),
        printedPages=parsed2["printedPages"],
        format=parsed2["format"],
        author=parsed2["author"],
        lang=parsed2["lang"],
        date=parsed2["date"],
    )
    assert s2["identity"]["work"]["id"] == src["identity"]["work"]["id"]
    assert s2["identity"]["witness"]["id"] == src["identity"]["witness"]["id"]
    assert s2["identity"]["artifact"]["id"] == src["identity"]["artifact"]["id"]


@pytest.mark.parametrize(
    "bad_xml",
    [
        b'<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><TEI>&xxe;</TEI>',
        b'<!ENTITY boom "aaaa"><TEI><body><p>x</p></body></TEI>',
    ],
)
def test_tei_xml_rejects_doctype_and_entity_declarations(bad_xml):
    with pytest.raises(ValueError, match="安全检查失败"):
        sources.parse_tei_xml(bad_xml, "evil.xml")
