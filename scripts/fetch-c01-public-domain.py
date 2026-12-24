"""Opt-in fetcher for indisputable Public Domain C01 primary-source witnesses.

Downloads ONLY Public Domain texts (Karl Marx d. 1883, Friedrich Engels d. 1895,
N. I. Stone 1904 translation, Samuel Moore & Edward Aveling 1887 translation)
into a directory STRICTLY OUTSIDE the Git repository.

Generates a valid Scriptorium `00 文献总目录/manifest.json` with dual SHA-256
hashes (`sha256` of raw file bytes and `body_sha256` of YAML-stripped Markdown
body) plus a `RIGHTS-MANIFEST.md`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scriptorium.plugin.core import _body_start

USER_AGENT = "Scriptorium/4.0 (https://github.com/si126048/scriptorium-agent)"

BLOCK_TAGS = frozenset(
    {"p", "div", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "tr"}
)
SKIP_TAGS = frozenset({"script", "style", "noscript", "head", "nav", "footer", "header"})


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth == 0 and t in BLOCK_TAGS:
            self._chunks.append("\n\n" if t in {"p", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote"} else "\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if self._skip_depth == 0 and t in BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._chunks.append(data)

    def get_text(self) -> str:
        raw = "".join(self._chunks).replace("\r\n", "\n").replace("\xa0", " ")
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw.split("\n")]
        joined = "\n".join(lines)
        joined = re.sub(r"\n{3,}", "\n\n", joined)
        return joined.strip()


def digest(raw: bytes | str) -> str:
    data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
    return sha256(data).hexdigest()


def detect_charset(raw: bytes, header_ct: str) -> str:
    m_hdr = re.search(r"charset=([a-zA-Z0-9._-]+)", header_ct, re.IGNORECASE)
    if m_hdr:
        return m_hdr.group(1)
    head = raw[:4096].decode("ascii", errors="ignore")
    m_meta = re.search(r'<meta[^>]+charset=["\']?([a-zA-Z0-9._-]+)', head, re.IGNORECASE)
    if m_meta:
        return m_meta.group(1)
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError:
        return "cp1252"
    return "utf-8"


def decode_html_bytes(raw: bytes, header_ct: str) -> str:
    charset = detect_charset(raw, header_ct).lower()
    if charset in ("utf8", "utf-8"):
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("cp1252", errors="replace")
    if charset in ("iso-8859-1", "latin1", "latin-1", "windows-1252", "cp1252"):
        return raw.decode("cp1252", errors="replace")
    try:
        return raw.decode(charset, errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")


def html_to_text(html_doc: str) -> str:
    # Strip HTML comments before parsing
    cleaned = re.sub(r"<!--.*?-->", "", html_doc, flags=re.DOTALL)
    m_body = re.search(r"<body\b[^>]*>(.*)</body>", cleaned, flags=re.IGNORECASE | re.DOTALL)
    if m_body:
        cleaned = m_body.group(1)
    parser = _TextExtractor()
    parser.feed(cleaned)
    return parser.get_text()


def wikisource_html_to_text(payload: bytes) -> str:
    data = json.loads(payload.decode("utf-8"))
    if "error" in data:
        raise ValueError(f"Wikisource API error: {data['error']}")
    fragment = data["parse"]["text"]["*"]
    # Remove MediaWiki metadata boxes, TOC, edit links, navbars, references
    fragment = re.sub(r"<!--.*?-->", "", fragment, flags=re.DOTALL)
    fragment = re.sub(r'<div\b[^>]*id=["\']?toc["\']?[^>]*>.*?</div>', "", fragment, flags=re.IGNORECASE | re.DOTALL)
    fragment = re.sub(r'<table\b[^>]*class=["\'][^"\']*(?:ws-header|headertemplate|metadata|ambox|navbox)[^"\']*["\'][^>]*>.*?</table>', "", fragment, flags=re.IGNORECASE | re.DOTALL)
    fragment = re.sub(r'<div\b[^>]*class=["\'][^"\']*(?:ws-header|headertemplate|ws-noexport|noprint|mw-references-wrap|printfooter|catlinks|toc)[^"\']*["\'][^>]*>.*?</div>', "", fragment, flags=re.IGNORECASE | re.DOTALL)
    fragment = re.sub(r'<sup\b[^>]*class=["\'][^"\']*reference[^"\']*["\'][^>]*>.*?</sup>', "", fragment, flags=re.IGNORECASE | re.DOTALL)
    fragment = re.sub(r'<span\b[^>]*class=["\'][^"\']*mw-editsection[^"\']*["\'][^>]*>.*?</span>', "", fragment, flags=re.IGNORECASE | re.DOTALL)
    # Remove inline wikisource page-number markers or empty spans cleanly
    text = html_to_text(fragment)
    # Strip trailing license/footer blocks if present
    text = re.sub(r"\nAnmerkungen\s*\n.*$", "", text, flags=re.DOTALL)
    text = re.sub(r"\nRetrieved from\b.*$", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"\nAbgerufen von\b.*$", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"\n↑.*$", "", text, flags=re.DOTALL)
    text = re.sub(r"\nThis work is in the public domain.*$", "", text, flags=re.DOTALL | re.IGNORECASE)
    return text.strip()


def slice_capital_section_4(full_text: str) -> str:
    """Slice Capital Vol. I Ch. 1 strictly to Section 4 (Commodity Fetishism)."""
    start_patterns = [
        r"SECTION\s+4[\.:]?\s*THE\s+FETISHISM\s+OF\s+COMMODITIES",
        r"Section\s+4\s*[:\.-]\s*The\s+Fetishism\s+of\s+Commodities",
        r"4\.\s*The\s+Fetishism\s+of\s+Commodities\s+and\s+the\s+Secret\s+Thereof",
    ]
    start_idx = -1
    for pat in start_patterns:
        m = re.search(pat, full_text, flags=re.IGNORECASE)
        if m:
            start_idx = m.start()
            break
    if start_idx < 0:
        raise ValueError("Could not locate Capital Ch. 1 Section 4 heading")
    tail = full_text[start_idx:]
    end_patterns = [
        r"\nFootnotes\b",
        r"\nNotes\s*\n\s*1\.",
        r"\nChapter\s+2\s*:\s*Exchange",
        r"\nTranscribed\s+by\b",
        r"\nKarl\s+Marx\s+Internet\s+Archive",
    ]
    end_idx = len(tail)
    for pat in end_patterns:
        m = re.search(pat, tail[2000:], flags=re.IGNORECASE)
        if m:
            end_idx = min(end_idx, 2000 + m.start())
    sliced = tail[:end_idx].strip()
    if not (15_000 <= len(sliced) <= 80_000):
        raise ValueError(f"Unexpected Capital Ch.1 Sec.4 length: {len(sliced)}")
    if "fetishism" not in sliced.lower():
        raise ValueError("Sliced Capital Sec.4 missing 'fetishism'")
    return sliced


def slice_1844_body(full_text: str) -> str:
    m = re.search(r"Die\s+entfremdete\s+Arbeit", full_text, flags=re.IGNORECASE)
    start = m.start() if m else 0
    tail = full_text[start:]
    m_end = re.search(r"\nAnfang\s+der\s+Seite\b|\nZurück\s+zum\s+Inhaltsverzeichnis|\nCopyright\b|\nPfad:", tail[2000:], flags=re.IGNORECASE)
    end = 2000 + m_end.start() if m_end else len(tail)
    sliced = tail[:end].strip()
    if len(sliced) < 10_000:
        raise ValueError(f"Unexpected 1844 witness length: {len(sliced)}")
    return sliced


def slice_1845_feuerbach_ms(full_text: str) -> str:
    m = re.search(r"\b1\.\s*\n|\b1\s+ad\s+Feuerbach|Der\s+Hauptmangel", full_text, flags=re.IGNORECASE)
    start = m.start() if m else 0
    # Go slightly earlier if "ad Feuerbach" heading exists right before Thesis 1
    head_m = re.search(r"ad\s+Feuerbach", full_text[: max(start + 40, 200)], flags=re.IGNORECASE)
    if head_m:
        start = head_m.start()
    tail = full_text[start:]
    m_end = re.search(r"\nAnfang\s+der\s+Seite\b|\nZurück\b|\nPfad:|\nMarxists\s+Internet\s+Archive", tail[500:], flags=re.IGNORECASE)
    end = 500 + m_end.start() if m_end else len(tail)
    sliced = tail[:end].strip()
    if "Feuerbach" not in sliced or len(sliced) < 1500:
        raise ValueError(f"Unexpected 1845 Feuerbach MS length: {len(sliced)}")
    return sliced


def slice_1857_intro(full_text: str) -> str:
    m = re.search(r"(?:I\.\s*PRODUCTION|1\.\s*Production\b|The\s+object\s+before\s+us)", full_text, flags=re.IGNORECASE)
    start = m.start() if m else 0
    tail = full_text[start:]
    m_end = re.search(
        r"\nTranscribed\s+by\b|\nTable\s+of\s+Contents\b|\nNext\s+Section|\nFootnotes\b|\nEnd\s+of\s+the\s+Project\s+Gutenberg",
        tail[5000:],
        flags=re.IGNORECASE,
    )
    end = 5000 + m_end.start() if m_end else len(tail)
    sliced = tail[:end].strip()
    if "method of political economy" not in sliced.lower() or len(sliced) < 15_000:
        raise ValueError(f"Unexpected 1857 Introduction length: {len(sliced)}")
    return sliced


def build_witness_specs() -> list[dict[str, Any]]:
    return [
        {
            "key": "c01_1844_entfremdete_arbeit_de",
            "title": "Ökonomisch-philosophische Manuskripte (1844): Die entfremdete Arbeit",
            "author": "Karl Marx",
            "edition": "1844 Paris Manuscript (Public Domain, DE, Marxists.org HTML)",
            "language": "de",
            "written": "1844",
            "published": "1932",
            "license": "Public Domain (Karl Marx, 1818-1883)",
            "url": "https://www.marxists.org/deutsch/archiv/marx-engels/1844/oek-phil/1-4_frem.htm",
            "ext": "htm",
            "parser": "html_1844",
        },
        {
            "key": "c01_1845_thesen_feuerbach_ms_de",
            "title": "Thesen über Feuerbach (1845 Notizbuch-Fassung)",
            "author": "Karl Marx",
            "edition": "1845 Notebook Original (Public Domain, DE, Marxists.org HTML)",
            "language": "de",
            "written": "1845",
            "published": "1924",
            "license": "Public Domain (Karl Marx, 1818-1883)",
            "url": "https://www.marxists.org/deutsch/archiv/marx-engels/1845/thesen/thesfeue-or.htm",
            "ext": "htm",
            "parser": "html_1845",
        },
        {
            "key": "c01_1888_thesen_feuerbach_engels_de",
            "title": "Thesen über Feuerbach (1888 Engels-Ausgabe)",
            "author": "Karl Marx (Hrsg. Friedrich Engels)",
            "edition": "1888 Published Edition (Public Domain, DE, de.wikisource.org)",
            "language": "de",
            "written": "1845",
            "published": "1888",
            "license": "Public Domain (Marx 1818-1883; Engels 1820-1895; Wikisource)",
            "url": "https://de.wikisource.org/w/api.php?action=parse&page=Thesen_%C3%BCber_Feuerbach&prop=text&format=json",
            "ext": "json",
            "parser": "wikisource_html",
        },
        {
            "key": "c01_1845_theses_feuerbach_en",
            "title": "Theses on Feuerbach (EN)",
            "author": "Karl Marx (trans. Carl Manchester, 2007)",
            "edition": "2007 Wikisource English Translation (CC BY-SA 4.0 / GFDL, en.wikisource.org)",
            "language": "en",
            "written": "1845",
            "published": "2007",
            "license": "CC BY-SA 4.0 / GFDL (Wikisource translation by Carl Manchester, 2007; German original Public Domain)",
            "url": "https://en.wikisource.org/w/api.php?action=parse&page=Theses_on_Feuerbach&prop=text&format=json",
            "ext": "json",
            "parser": "wikisource_html",
        },
        {
            "key": "c01_1857_introduction_en",
            "title": "Introduction to a Contribution to the Critique of Political Economy (1857)",
            "author": "Karl Marx (trans. N. I. Stone, 1904)",
            "edition": "1904 Charles H. Kerr Translation (Public Domain, EN, Marxists.org HTML)",
            "language": "en",
            "written": "1857",
            "published": "1904",
            "license": "Public Domain (Marx 1818-1883; Stone 1904 US PD)",
            "url": "https://www.marxists.org/archive/marx/works/1859/critique-pol-economy/appx1.htm",
            "fallback_url": "https://www.gutenberg.org/ebooks/46423.txt.utf-8",
            "ext": "htm",
            "parser": "html_1857",
        },
        {
            "key": "c01_1867_capital_ch1_s4_en",
            "title": "Capital Vol. I, Ch. 1, Sec. 4: The Fetishism of Commodities and the Secret Thereof",
            "author": "Karl Marx (trans. S. Moore & E. Aveling, ed. F. Engels, 1887)",
            "edition": "1887 English Edition Ch. 1 Sec. 4 (Public Domain, EN, Marxists.org HTML)",
            "language": "en",
            "written": "1867",
            "published": "1887",
            "license": "Public Domain (Marx 1883; Engels 1895; Moore & Aveling 1887)",
            "url": "https://www.marxists.org/archive/marx/works/1867-c1/ch01.htm",
            "ext": "htm",
            "parser": "html_capital_s4",
        },
    ]


def parse_witness_body(spec: dict[str, Any], raw: bytes, content_type: str) -> str:
    parser = spec["parser"]
    if parser == "wikisource_html":
        body = wikisource_html_to_text(raw)
        if spec["key"] == "c01_1888_thesen_feuerbach_engels_de":
            for pat in (r"\[69\]", r"\bAnhang\.", r"Marx\s+über\s+Feuerbach"):
                m = re.search(pat, body)
                if m:
                    body = body[m.start() :].strip()
                    break
            for marker in ("Objekts", "Anschauung", "umwälzende Praxis", "verändern"):
                if marker not in body:
                    raise ValueError(f"1888 DE Wikisource missing emphasized word: {marker}")
        elif spec["key"] == "c01_1845_theses_feuerbach_en":
            m = re.search(r"(?:^|\n)I\s*\n+\s*The main deficiency", body)
            if m:
                body = body[m.start() :].strip()
    elif parser == "plain_1857":
        body = slice_1857_intro(raw.decode("utf-8", errors="replace").replace("\r\n", "\n"))
    else:
        decoded = decode_html_bytes(raw, content_type)
        text = html_to_text(decoded)
        if parser == "html_1844":
            body = slice_1844_body(text)
        elif parser == "html_1845":
            body = slice_1845_feuerbach_ms(text)
        elif parser == "html_1857":
            body = slice_1857_intro(text)
        elif parser == "html_capital_s4":
            body = slice_capital_section_4(text)
        else:
            raise ValueError(f"Unknown parser: {parser}")
    if "\ufffd" in body:
        raise ValueError(f"Decoding produced replacement char U+FFFD in {spec['key']}")
    if spec["key"] == "c01_1845_thesen_feuerbach_ms_de" and "über" not in body and "Feuerbach" not in body:
        raise ValueError("1845 German Feuerbach witness missing expected German keywords")
    return body


def make_markdown(spec: dict[str, Any], body: str, raw_sha: str) -> str:
    front = [
        "---",
        f'title: "{spec["title"]}"',
        f'author: "{spec["author"]}"',
        f'edition: "{spec["edition"]}"',
        f'language: "{spec["language"]}"',
        f'written: "{spec["written"]}"',
        f'published: "{spec["published"]}"',
        f'license: "{spec["license"]}"',
        f'source_url: "{spec["url"]}"',
        f'raw_sha256: "{raw_sha}"',
        "---",
        "",
        body,
        "",
    ]
    return "\n".join(front)


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch legal Public Domain C01 Marx witnesses.")
    parser.add_argument("--confirm-network", action="store_true", help="Confirm outbound HTTPS fetch.")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(r"D:\ai\scriptorium-c01-public-domain"),
        help="Output corpus directory STRICTLY OUTSIDE the Git repository.",
    )
    args = parser.parse_args()
    if not args.confirm_network:
        print(
            "Refusing to fetch without --confirm-network.\n"
            r"Run: python scripts/fetch-c01-public-domain.py --confirm-network --out D:\ai\scriptorium-c01-public-domain"
        )
        return 2

    out_dir = args.out.resolve()
    repo_root = ROOT.resolve()
    if out_dir == repo_root or out_dir.is_relative_to(repo_root):
        raise SystemExit(
            f"SAFETY REFUSAL: --out ({out_dir}) MUST be outside the Git repository ({repo_root})."
        )

    raw_dir = out_dir / "raw"
    reading_dir = out_dir / "reading"
    catalog_dir = out_dir / "00 文献总目录"
    for d in (raw_dir, reading_dir, catalog_dir):
        d.mkdir(parents=True, exist_ok=True)

    specs = build_witness_specs()
    manifest_entries: list[dict[str, Any]] = []
    report_rows: list[dict[str, Any]] = []

    with httpx.Client(
        timeout=30.0,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT},
    ) as client:
        for spec in specs:
            used_url = spec["url"]
            used_spec = dict(spec)
            try:
                resp = client.get(used_url)
                resp.raise_for_status()
                raw_bytes = resp.content
                content_type = resp.headers.get("Content-Type", "")
                body = parse_witness_body(used_spec, raw_bytes, content_type)
            except (httpx.HTTPError, ValueError) as exc:
                fallback = spec.get("fallback_url")
                if not fallback:
                    raise RuntimeError(f"Failed to fetch {spec['key']} from {used_url}: {exc}") from exc
                print(f"[fallback] {spec['key']}: {exc}; trying {fallback}", file=sys.stderr)
                used_url = fallback
                used_spec["url"] = fallback
                used_spec["ext"] = "txt"
                used_spec["parser"] = "plain_1857"
                resp = client.get(fallback)
                resp.raise_for_status()
                raw_bytes = resp.content
                body = parse_witness_body(used_spec, raw_bytes, resp.headers.get("Content-Type", ""))

            raw_rel = f"raw/{spec['key']}.{used_spec['ext']}"
            reading_rel = f"reading/{spec['key']}.md"
            raw_sha = digest(raw_bytes)
            md_text = make_markdown(used_spec, body, raw_sha)
            normalized_md = md_text.replace("\r\n", "\n")
            body_text = normalized_md[_body_start(normalized_md) :].strip()
            body_sha = digest(body_text)

            (out_dir / raw_rel).write_bytes(raw_bytes)
            (out_dir / reading_rel).write_text(normalized_md, encoding="utf-8", newline="\n")

            entry = {
                "id": digest(spec["key"])[:16],
                "title": used_spec["title"],
                "author": used_spec["author"],
                "edition": used_spec["edition"],
                "language": used_spec["language"],
                "written": used_spec["written"],
                "published": used_spec["published"],
                "license": used_spec["license"],
                "url": used_url,
                "source_path": raw_rel,
                "reading_path": reading_rel,
                "sha256": raw_sha,
                "body_sha256": body_sha,
            }
            manifest_entries.append(entry)
            report_rows.append(
                {
                    "key": spec["key"],
                    "id": entry["id"],
                    "lang": entry["language"],
                    "chars": len(body_text),
                    "rawBytes": len(raw_bytes),
                    "sha256": raw_sha[:16],
                    "bodySha256": body_sha[:16],
                    "url": used_url,
                }
            )
            print(f"OK {spec['key']} ({entry['language']}): {len(body_text)} chars, id={entry['id']}")

    manifest_path = catalog_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest_entries, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    lines = [
        "# C01 Public Domain Primary-Source Corpus — Rights Manifest",
        "",
        f"Location (outside Git repo): `{out_dir}`",
        "",
        "> **Rights & Scope Disclosure**",
        "> - 5 witnesses below are **Public Domain** works/translations (Karl Marx d. 1883, Friedrich Engels d. 1895, N. I. Stone 1904, Samuel Moore & Edward Aveling 1887); 1 English Wikisource translation (`c01_1845_theses_feuerbach_en`, Carl Manchester 2007) is licensed under **CC BY-SA 4.0 / GFDL** (German original is Public Domain).",
        "> - Copyrighted modern Chinese editions (e.g., 中央编译局《马克思恩格斯文集》/《全集》) and copyrighted MEGA² critical apparatus are **NOT** included here.",
        "> - This corpus supports **C01 engineering acceptance & reproducible textual comparison**. It does **NOT** substitute for formal human scholarly peer review or authoritative Chinese-edition collation.",
        "",
        "| ID | Key | Lang | Chars | Raw SHA-256 | Body SHA-256 | License | Source URL |",
        "| :--- | :--- | :---: | ---: | :--- | :--- | :--- | :--- |",
    ]
    for entry, row in zip(manifest_entries, report_rows, strict=True):
        lines.append(
            f"| `{entry['id']}` | `{row['key']}` | `{entry['language']}` | {row['chars']} | "
            f"`{entry['sha256'][:16]}…` | `{entry['body_sha256'][:16]}…` | {entry['license']} | {entry['url']} |"
        )
    lines.append("")
    (out_dir / "RIGHTS-MANIFEST.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")

    print(json.dumps({"outDir": str(out_dir), "count": len(manifest_entries), "witnesses": report_rows}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
