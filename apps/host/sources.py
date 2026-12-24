"""Five-layer source identity, printed/file page mapping, and safe TEI-XML import (P2-L01).

Security invariants:
- Pure Python stdlib `xml.etree.ElementTree`.
- Rejects `<!DOCTYPE` and `<!ENTITY` declarations fail-closed before parsing
  to prevent XXE and entity-expansion attacks.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from hashlib import sha256
from pathlib import Path
from typing import Any

_FORBIDDEN_XML = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_BLOCK_TAGS = frozenset({"p", "ab", "head", "l", "item", "quote"})


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _hash_id(prefix: str, payload: str) -> str:
    return prefix + sha256(payload.encode("utf-8")).hexdigest()[:16]


def _first_text(root: ET.Element, target: str) -> str:
    for elem in root.iter():
        if _local(elem.tag) == target:
            text = " ".join("".join(elem.itertext()).split())
            if text:
                return text
    return ""


def parse_tei_xml(raw: bytes, filename: str) -> dict[str, Any]:
    """Parse a TEI-XML witness while preserving `<pb n='...'/>` printed page anchors."""
    decoded = raw.decode("utf-8-sig")
    if _FORBIDDEN_XML.search(decoded):
        raise ValueError("TEI XML 安全检查失败：禁止 DOCTYPE 或 ENTITY 声明")
    try:
        root = ET.fromstring(decoded)
    except ET.ParseError as exc:
        raise ValueError("TEI XML 格式无效，无法解析") from exc

    title = _first_text(root, "title") or Path(filename).stem
    author = _first_text(root, "author")
    edition = _first_text(root, "edition") or "TEI-XML 稿本"
    date = _first_text(root, "date")
    lang = ""
    for elem in root.iter():
        if _local(elem.tag) == "language":
            lang = elem.attrib.get("ident", "") or "".join(elem.itertext()).strip()
            if lang:
                break

    body_root: ET.Element | None = None
    for elem in root.iter():
        if _local(elem.tag) == "body":
            body_root = elem
            break
    if body_root is None:
        body_root = root

    chunks: list[str] = []
    printed_pages: list[dict[str, Any]] = []
    cursor = 0

    def append_text(piece: str) -> None:
        nonlocal cursor
        if not piece:
            return
        chunks.append(piece)
        cursor += len(piece)

    def ensure_break() -> None:
        if chunks and not chunks[-1].endswith("\n"):
            append_text("\n")

    def walk(elem: ET.Element) -> None:
        tag = _local(elem.tag)
        if tag == "pb":
            label = elem.attrib.get("n", "").strip()
            if label:
                printed_pages.append({"offset": cursor, "label": label})
            if elem.tail:
                append_text(elem.tail.strip() if not chunks else elem.tail)
            return
        is_block = tag in _BLOCK_TAGS
        if is_block:
            ensure_break()
        if elem.text:
            cleaned = re.sub(r"[ \t\r\n]+", " ", elem.text)
            if is_block:
                cleaned = cleaned.lstrip()
            append_text(cleaned)
        for child in elem:
            walk(child)
        if is_block:
            ensure_break()
        if elem.tail and elem is not body_root:
            cleaned = re.sub(r"[ \t\r\n]+", " ", elem.tail)
            append_text(cleaned)

    walk(body_root)
    text = "".join(chunks).strip()
    if not text:
        raise ValueError("TEI XML 正文为空")

    # Adjust printed-page offsets for stripped leading whitespace
    leading = len("".join(chunks)) - len("".join(chunks).lstrip())
    adjusted_pages = [
        {"offset": max(0, min(len(text), item["offset"] - leading)), "label": item["label"]}
        for item in printed_pages
    ]
    return {
        "title": title,
        "author": author,
        "edition": edition,
        "lang": lang,
        "date": date,
        "text": text,
        "printedPages": adjusted_pages,
        "format": "tei-xml",
    }


def locate_pages(source: dict[str, Any], offset: int) -> dict[str, Any]:
    """Resolve both 1-based file page and printed page label for a code-point offset."""
    file_pages = source.get("pages") or []
    file_page = sum(1 for n in file_pages if n <= offset) or None
    printed_label: str | None = None
    for item in source.get("printedPages") or []:
        if item["offset"] <= offset:
            printed_label = item["label"]
        else:
            break
    return {
        "filePage": file_page,
        "printedPage": printed_label,
        "indexConvention": "1-based",
    }


def identity_card(source: dict[str, Any]) -> dict[str, Any]:
    """Build deterministic Work → Expression → Witness → Artifact identity metadata."""
    title = str(source.get("title") or "")
    author = str(source.get("author") or "")
    lang = str(source.get("lang") or "")
    date = str(source.get("date") or "")
    edition = str(source.get("edition") or "")
    original_hash = str(source.get("original") or "")
    body_hash = str(source.get("bodyHash") or source.get("hash") or "")
    text_hash = str(source.get("hash") or "")
    return {
        "schema": "SourceIdentity/1",
        "work": {
            "id": _hash_id("W-", f"{author}|{title}"),
            "title": title,
            "author": author,
        },
        "expression": {
            "id": _hash_id("X-", f"{author}|{title}|{lang}|{date}"),
            "language": lang,
            "date": date,
        },
        "witness": {
            "id": _hash_id("T-", f"{title}|{edition}|{body_hash}"),
            "edition": edition,
            "frozen": bool(source.get("frozen")),
        },
        "artifact": {
            "id": _hash_id("A-", f"{original_hash}|{text_hash}"),
            "format": str(source.get("format") or "text"),
            "originalHash": original_hash,
            "bodyHash": body_hash,
            "textHash": text_hash,
            "charCount": len(source.get("text") or ""),
            "filePageCount": len(source.get("pages") or []),
            "printedPageCount": len(source.get("printedPages") or []),
        },
    }
