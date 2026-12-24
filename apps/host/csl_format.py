"""Deterministic CSL / GB/T 7714-2015 / Chicago / APA formatter and BibTeX/RIS export (P3-P02).

Never fabricates DOIs, publishers, dates, or page numbers; missing metadata fields
are cleanly omitted, and printed pages are kept distinct from PDF file pages.
"""

from __future__ import annotations

import re
from typing import Any

STYLES: tuple[str, ...] = ("default", "gbt7714", "chicago-note", "apa")


def _clean(value: Any) -> str:
    return " ".join(str(value or "").split())


def format_locator(evidence: dict[str, Any], lang: str = "zh") -> str:
    """Format exact printed page, PDF file page, and Unicode code-point span."""
    parts: list[str] = []
    printed = _clean(evidence.get("printedPage"))
    file_page = evidence.get("page")
    if printed:
        parts.append(f"第 {printed} 页" if lang == "zh" else f"p. {printed}")
    if file_page:
        parts.append(f"PDF {file_page}")
    if "line" in evidence:
        parts.append(("正文行 " if lang == "zh" else "line ") + str(evidence["line"]))
    if "start" in evidence and "end" in evidence:
        parts.append(f"[{evidence['start']}, {evidence['end']})")
    if evidence.get("id"):
        parts.append(str(evidence["id"]))
    return " · ".join(parts)


def format_reference(
    index: int,
    source_meta: dict[str, Any],
    evidence: dict[str, Any],
    *,
    style: str = "gbt7714",
    lang: str = "zh",
) -> str:
    """Render one deterministic reference line without inventing missing fields."""
    if style not in STYLES:
        raise ValueError(f"Unsupported citation style: {style}")
    author = _clean(source_meta.get("author"))
    title = _clean(source_meta.get("title"))
    edition = _clean(source_meta.get("edition"))
    publisher = _clean(source_meta.get("publisher"))
    date = _clean(source_meta.get("date"))
    doi = _clean(source_meta.get("doi"))
    url = _clean(source_meta.get("url"))
    locator = format_locator(evidence, lang=lang)
    short_hash = _clean(source_meta.get("hash"))[:12]

    if style == "gbt7714":
        segments: list[str] = []
        if author:
            segments.append(f"{author}.")
        segments.append(f"{title}[M].")
        if edition:
            segments.append(f"{edition}.")
        pub_part = ", ".join(x for x in (publisher, date) if x)
        printed = _clean(evidence.get("printedPage"))
        if pub_part and printed:
            segments.append(f"{pub_part}: {printed}.")
        elif pub_part:
            segments.append(f"{pub_part}.")
        elif printed:
            segments.append(f"{printed}.")
        if doi:
            segments.append(f"DOI:{doi}.")
        elif url:
            segments.append(url)
        tail = f" ({locator})" if locator else ""
        return f"[{index}] " + " ".join(segments) + tail

    if style == "chicago-note":
        head = f"{author}, " if author else ""
        meta = ", ".join(x for x in (edition, publisher, date) if x)
        paren = f" ({meta})" if meta else ""
        doi_part = f", doi:{doi}" if doi else ""
        return f"{index}. {head}*{title}*{paren}, {locator}{doi_part}."

    if style == "apa":
        head = f"{author} " if author else ""
        year = f"({date}). " if date else ""
        ed = f" ({edition})" if edition else ""
        pub = f" {publisher}." if publisher else ""
        doi_part = f" https://doi.org/{doi}" if doi else ""
        return f"{index}. {head}{year}*{title}*{ed}.{pub}{doi_part} [{locator}]"

    # default legacy style
    publication = " · ".join(
        _clean(source_meta.get(k)) for k in ("container", "publisher", "date", "doi") if source_meta.get(k)
    )
    pub_prefix = f"{publication} · " if publication else ""
    return (
        f"[{index}] {author}《{title}》 · {pub_prefix}{edition} · {locator}"
        + (f" · {short_hash}" if short_hash else "")
        + (f" · {url}" if url else "")
    )


def _bib_escape(value: str) -> str:
    return (
        value.replace("\\", r"\textbackslash{}")
        .replace("{", r"\{")
        .replace("}", r"\}")
        .replace("&", r"\&")
        .replace("%", r"\%")
        .replace("#", r"\#")
    )


def _cite_key(entry: dict[str, Any], idx: int) -> str:
    raw = re.sub(r"[^A-Za-z0-9]+", "", str(entry.get("id") or f"ref{idx}"))
    return f"scr_{raw[:16] or idx}"


def _csl_author(value: Any) -> str:
    if isinstance(value, list):
        parts: list[str] = []
        for item in value:
            if isinstance(item, dict):
                lit = _clean(item.get("literal") or item.get("name"))
                if lit:
                    parts.append(lit)
                else:
                    fam = _clean(item.get("family"))
                    giv = _clean(item.get("given"))
                    if fam and giv:
                        parts.append(f"{fam}, {giv}")
                    elif fam or giv:
                        parts.append(fam or giv)
            elif item:
                parts.append(_clean(item))
        return "; ".join(p for p in parts if p)
    return _clean(value)


def _csl_year(entry: dict[str, Any]) -> str:
    raw = _clean(entry.get("date"))
    if raw:
        return raw[:4]
    issued = entry.get("issued")
    if isinstance(issued, dict):
        parts = issued.get("date-parts") or []
        if parts and isinstance(parts[0], list) and parts[0]:
            return str(parts[0][0])[:4]
    return ""


def export_bibtex(entries: list[dict[str, Any]]) -> bytes:
    """Export bibliography records to deterministic BibTeX bytes."""
    blocks: list[str] = []
    for idx, item in enumerate(entries, 1):
        key = _cite_key(item, idx)
        fields = [
            ("title", _clean(item.get("title"))),
            ("author", _csl_author(item.get("author"))),
            ("edition", _clean(item.get("edition") or item.get("container-title"))),
            ("publisher", _clean(item.get("publisher"))),
            ("year", _csl_year(item)),
            ("doi", _clean(item.get("doi") or item.get("DOI"))),
            ("url", _clean(item.get("url") or item.get("URL"))),
            ("note", _clean(item.get("note"))),
        ]
        lines = [f"@book{{{key},"]
        for fname, fval in fields:
            if fval:
                lines.append(f"  {fname} = {{{_bib_escape(fval)}}},")
        lines.append("}")
        blocks.append("\n".join(lines))
    return ("\n\n".join(blocks) + ("\n" if blocks else "")).encode("utf-8")


def export_ris(entries: list[dict[str, Any]]) -> bytes:
    """Export bibliography records to deterministic RIS bytes."""
    records: list[str] = []
    for idx, item in enumerate(entries, 1):
        lines = ["TY  - BOOK", f"ID  - {_cite_key(item, idx)}"]
        mapping = (
            ("TI", item.get("title")),
            ("AU", _csl_author(item.get("author"))),
            ("ET", item.get("edition") or item.get("container-title")),
            ("PB", item.get("publisher")),
            ("PY", _csl_year(item)),
            ("DO", item.get("doi") or item.get("DOI")),
            ("UR", item.get("url") or item.get("URL")),
            ("N1", item.get("note")),
        )
        for tag, val in mapping:
            cleaned = _clean(val)
            if cleaned:
                lines.append(f"{tag}  - {cleaned}")
        lines.append("ER  - ")
        records.append("\n".join(lines))
    return ("\n\n".join(records) + ("\n" if records else "")).encode("utf-8")


def verify_citation_bijection(
    body_tokens: list[str],
    bibliography_ids: list[str],
) -> dict[str, Any]:
    """Audit inline citation IDs against bibliography/evidence registry IDs."""
    used = set(body_tokens)
    known = set(bibliography_ids)
    missing = sorted(used - known)
    unused = sorted(known - used)
    return {
        "valid": not missing,
        "usedCount": len(used),
        "knownCount": len(known),
        "missingInRegistry": missing,
        "unusedInBody": unused,
    }
