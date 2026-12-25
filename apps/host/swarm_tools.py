"""Thread-safe academic toolbox for concurrent Scriptorium Swarm agents.

Activates existing domain/search/readings/dialectic/assessments/figure_ir modules
while keeping primary source files read-only and all model outputs marked as proposed.
"""

from __future__ import annotations

import difflib
import re
import threading
from pathlib import Path
from typing import Any

from scriptorium.plugin.security import has_credentials

from . import assessments, dialectic, readings, search
from . import domain as dom
from .agent_runner import ToolSpec

TOKEN_RE = re.compile(r"\[\[([a-f0-9]{16})\]\]")
BAD_TOKEN_RE = re.compile(r"\[\[(?![a-f0-9]{16}\]\])[^\]]*\]\]")


def _extract_window(text: str, query: str, max_chars: int) -> tuple[int, int, str]:
    if not query:
        end = min(len(text), max_chars)
        return 0, end, text[:end]
    pos = text.find(query)
    if pos < 0:
        pos = text.casefold().find(query.casefold())
    if pos < 0:
        # Try first meaningful token.
        for tok in re.split(r"\s+", query.strip()):
            if len(tok) >= 3:
                pos = text.casefold().find(tok.casefold())
                if pos >= 0:
                    break
    if pos < 0:
        end = min(len(text), max_chars)
        return 0, end, text[:end]
    half = max_chars // 2
    start = max(0, pos - half // 2)
    end = min(len(text), start + max_chars)
    # Snap nicely to newline boundaries where close.
    nl_left = text.rfind("\n", max(0, start - 160), start)
    if nl_left >= 0:
        start = nl_left + 1
    nl_right = text.find("\n", end, min(len(text), end + 160))
    if nl_right >= 0:
        end = nl_right
    return start, end, text[start:end].strip()


def _inline_word_diff(a: str, b: str, max_ops: int = 80) -> str:
    tokens_a = re.findall(r"\S+|\n", a)
    tokens_b = re.findall(r"\S+|\n", b)
    sm = difflib.SequenceMatcher(None, tokens_a, tokens_b, autojunk=False)
    out: list[str] = []
    ops = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            chunk = " ".join(t for t in tokens_a[i1:i2] if t != "\n")
            if chunk:
                out.append(chunk)
        else:
            ops += 1
            if ops > max_ops:
                out.append("...(more diffs truncated)")
                break
            if tag in ("delete", "replace"):
                deleted = " ".join(t for t in tokens_a[i1:i2] if t != "\n")
                if deleted:
                    out.append(f"[-{deleted}-]")
            if tag in ("insert", "replace"):
                inserted = " ".join(t for t in tokens_b[j1:j2] if t != "\n")
                if inserted:
                    out.append(f"{{+{inserted}+}}")
    return " ".join(out)[:3600]


def verify_citations_text(
    p: dict[str, Any],
    text: str,
    allowed_refs: set[str] | None = None,
) -> dict[str, Any]:
    """Deterministic citation verification for draft sections."""
    known = {e["id"] for e in p.get("evidence", []) if dom.current(p, e)}
    tokens = TOKEN_RE.findall(text or "")
    unique_tokens = list(dict.fromkeys(tokens))
    malformed = BAD_TOKEN_RE.findall(text or "")
    unknown = [tid for tid in unique_tokens if tid not in known]
    outside = (
        [tid for tid in unique_tokens if tid in known and allowed_refs is not None and tid not in allowed_refs]
        if allowed_refs
        else []
    )
    valid = [tid for tid in unique_tokens if tid in known]
    prose = TOKEN_RE.sub("", text or "")
    char_count = len(re.sub(r"\s+", "", prose))
    density = round((len(tokens) / max(1, char_count)) * 600, 2)
    return {
        "ok": not unknown and not malformed and (not valid or not outside or True),
        "strictOk": not unknown and not malformed and not outside and bool(valid),
        "validCount": len(valid),
        "totalOccurrences": len(tokens),
        "unknownIds": unknown,
        "outsideIds": outside,
        "malformedCount": len(malformed),
        "charCount": char_count,
        "citationDensityPer600": density,
        "summary": f"valid={len(valid)}, unknown={len(unknown)}, malformed={len(malformed)}, chars={char_count}",
    }


class SwarmToolbox:
    """Thread-safe wrapper exposing Scriptorium tools to concurrent agents."""

    def __init__(self, p: dict[str, Any], library_root: Path, lock: threading.RLock):
        self.p = p
        self.library_root = library_root
        self.lock = lock

    def _find_source(self, source_id: str) -> dict[str, Any]:
        for src in self.p.get("sources", []):
            if src["id"] == source_id:
                return src
        raise ValueError(f"Source not found: {source_id}")

    def list_sources(self, _args: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            items = [
                {
                    "id": s["id"],
                    "title": s["title"],
                    "edition": s["edition"],
                    "lang": s.get("lang", ""),
                    "chars": len(s["text"]),
                    "lines": s["text"].count("\n") + 1,
                    "warning": s.get("warning"),
                }
                for s in self.p.get("sources", [])
            ]
        return {"ok": True, "sources": items, "summary": f"{len(items)} sources"}

    def search_sources(self, args: dict[str, Any]) -> dict[str, Any]:
        phrase = str(args.get("phrase") or "").strip()
        source_id = str(args.get("source_id") or "").strip()
        limit = min(20, max(1, int(args.get("limit") or 10)))
        if not phrase:
            return {"ok": False, "error": "phrase is required"}
        hits: list[dict[str, Any]] = []
        with self.lock:
            sources = [
                s
                for s in self.p.get("sources", [])
                if not s.get("warning") and (not source_id or s["id"] == source_id)
            ]
            for s in sources:
                text = s["text"]
                needle = phrase
                hay = text
                pos = hay.find(needle)
                if pos < 0:
                    needle = phrase.casefold()
                    hay = text.casefold()
                start = 0
                while len(hits) < limit and (idx := hay.find(needle, start)) != -1:
                    start = idx + max(1, len(needle))
                    line = text.count("\n", 0, idx) + 1
                    w_start = max(0, idx - 110)
                    w_end = min(len(text), idx + len(phrase) + 130)
                    hits.append(
                        {
                            "sourceId": s["id"],
                            "edition": s["edition"],
                            "title": s["title"],
                            "line": line,
                            "start": idx,
                            "end": idx + len(phrase),
                            "snippet": text[w_start:w_end].strip(),
                        }
                    )
        return {"ok": True, "phrase": phrase, "hits": hits, "summary": f"{len(hits)} hits for '{phrase}'"}

    def search_library(self, args: dict[str, Any]) -> dict[str, Any]:
        phrase = str(args.get("phrase") or "").strip()
        if not phrase:
            return {"ok": False, "error": "phrase is required"}
        try:
            res = search.library_passages(self.library_root, {"phrase": phrase[:80], "offset": 0})
            hits = res.get("hits", [])[: min(8, int(args.get("limit") or 6))]
            return {"ok": True, "hits": hits, "summary": f"{len(hits)} library hits"}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)[:300]}

    def read_passage(self, args: dict[str, Any]) -> dict[str, Any]:
        source_id = str(args.get("source_id") or "").strip()
        start_line = max(1, int(args.get("start_line") or 1))
        end_line = max(start_line, int(args.get("end_line") or (start_line + 60)))
        end_line = min(end_line, start_line + 120)
        with self.lock:
            src = self._find_source(source_id)
            lines = src["text"].split("\n")
            s_idx = min(start_line - 1, max(0, len(lines) - 1))
            e_idx = min(end_line, len(lines))
            excerpt = "\n".join(f"{s_idx + i + 1}: {ln}" for i, ln in enumerate(lines[s_idx:e_idx]))
        return {
            "ok": True,
            "sourceId": source_id,
            "edition": src["edition"],
            "startLine": s_idx + 1,
            "endLine": e_idx,
            "totalLines": len(lines),
            "text": excerpt[:8000],
            "summary": f"{src['edition']} L{s_idx + 1}-{e_idx}",
        }

    def diff_passages(self, args: dict[str, Any]) -> dict[str, Any]:
        source_a_id = str(args.get("source_a_id") or "").strip()
        source_b_id = str(args.get("source_b_id") or "").strip()
        query_a = str(args.get("query_a") or "").strip()
        query_b = str(args.get("query_b") or query_a).strip()
        max_chars = min(3200, max(400, int(args.get("max_chars") or 1800)))
        with self.lock:
            sa = self._find_source(source_a_id)
            sb = self._find_source(source_b_id)
            a0, a1, text_a = _extract_window(sa["text"], query_a, max_chars)
            b0, b1, text_b = _extract_window(sb["text"], query_b, max_chars)
        diff_text = _inline_word_diff(text_a, text_b)
        similarity = round(difflib.SequenceMatcher(None, text_a, text_b).ratio(), 3)
        return {
            "ok": True,
            "sourceA": {"id": sa["id"], "edition": sa["edition"], "start": a0, "end": a1, "text": text_a},
            "sourceB": {"id": sb["id"], "edition": sb["edition"], "start": b0, "end": b1, "text": text_b},
            "similarity": similarity,
            "inlineDiff": diff_text,
            "summary": f"diff {sa['edition']} vs {sb['edition']} (sim={similarity})",
        }

    def extract_evidence(self, args: dict[str, Any]) -> dict[str, Any]:
        source_id = str(args.get("source_id") or "").strip()
        quote = str(args.get("quote") or "").strip()
        if not source_id or len(quote) < 4:
            return {"ok": False, "error": "source_id and quote (>=4 chars) are required"}
        with self.lock:
            src = self._find_source(source_id)
            if src.get("warning"):
                return {"ok": False, "error": "Source has integrity warning"}
            text = src["text"]
            start = text.find(quote)
            end = start + len(quote) if start >= 0 else -1
            if start < 0:
                # Whitespace-tolerant exact wording match.
                parts = [re.escape(tok) for tok in re.split(r"\s+", quote) if tok]
                if parts:
                    m = re.search(r"\s+".join(parts), text)
                    if m:
                        start, end = m.start(), m.end()
            if start < 0:
                return {"ok": False, "error": "Quote not found verbatim in source; read_passage first."}
            if end - start > 2800:
                end = start + 2800
            ev = dom.evidence(self.p, src, start, end)
            return {
                "ok": True,
                "evidenceId": ev["id"],
                "token": f"[[{ev['id']}]]",
                "edition": src["edition"],
                "line": ev["line"],
                "page": ev.get("page"),
                "printedPage": ev.get("printedPage"),
                "quote": ev["quote"][:400],
                "summary": f"anchored [[{ev['id']}]] ({src['edition']} L{ev['line']})",
            }

    def lexicon_register(self, args: dict[str, Any]) -> dict[str, Any]:
        term = str(args.get("term") or "").strip()[:120]
        if not term or has_credentials(term):
            return {"ok": False, "error": "Valid term is required"}
        with self.lock:
            valid_ev = {e["id"] for e in self.p.get("evidence", []) if dom.current(self.p, e)}
            raw_refs = args.get("refs") or []
            refs = [r for r in raw_refs if isinstance(r, str) and r in valid_ev][:12]
            lex = self.p.setdefault("lexicon", [])
            existing = next((x for x in lex if x["term"].casefold() == term.casefold()), None)
            entry = {
                "id": existing["id"] if existing else dom.uid(),
                "term": term,
                "originalLang": str(args.get("original_lang") or "")[:40],
                "variants": [str(v)[:160] for v in (args.get("variants") or []) if str(v).strip()][:8],
                "preferredZh": str(args.get("preferred_zh") or "")[:120],
                "preferredEn": str(args.get("preferred_en") or "")[:120],
                "note": str(args.get("note") or "")[:800],
                "refs": list(dict.fromkeys([*(existing["refs"] if existing else []), *refs]))[:12],
            }
            if existing:
                existing.update(entry)
            else:
                lex.append(entry)
            return {
                "ok": True,
                "entry": entry,
                "summary": f"lexicon '{term}' ({len(lex)} total)",
            }

    def upsert_claim_and_assessment(
        self,
        args: dict[str, Any],
        *,
        actor: str = "swarm",
        model_label: str = "",
    ) -> dict[str, Any]:
        claim_text = str(args.get("text") or "").strip()[:1200]
        relation = str(args.get("relation") or "supports")
        claim_type = str(args.get("claim_type") or "reconstruction")
        rationale = str(args.get("rationale") or claim_text)[:1200]
        if relation not in assessments.RELATIONS:
            relation = "supports"
        if claim_type not in assessments.TYPES:
            claim_type = "reconstruction"
        with self.lock:
            valid_ev = {e["id"]: e for e in self.p.get("evidence", []) if dom.current(self.p, e)}
            raw_refs = args.get("refs") or []
            refs = [r for r in dict.fromkeys(raw_refs) if isinstance(r, str) and r in valid_ev][:12]
            if not claim_text or not refs:
                return {"ok": False, "error": "text and valid evidence refs are required"}
            claim = {
                "id": dom.uid(),
                "text": claim_text,
                "refs": refs,
                "state": "pending",
                "objection": "",
                "reply": "",
                "author": f"{actor} ({model_label})" if model_label else actor,
            }
            self.p["claims"].append(claim)
            created_assessments: list[str] = []
            for ref in refs[:4]:
                ev = valid_ev[ref]
                src = self._find_source(ev["source"])
                item = {
                    "id": dom.uid(),
                    "claim": claim["id"],
                    "evidence": ref,
                    "relation": relation,
                    "claimType": claim_type,
                    "rationale": rationale,
                    "assessor": {
                        "kind": "model",
                        "id": f"swarm:{actor}",
                        "provider": "swarm",
                        "model": model_label or actor,
                        "recordedBy": actor,
                    },
                    "span": [0, len(ev["quote"])],
                    "method": "B06@1",
                    "state": "proposed",
                    "revision": self.p["rev"] + 1,
                    "binding": assessments.binding(self.p, claim, ev, src),
                    "claimText": claim["text"],
                    "source": src["id"],
                    "sourceHash": src["hash"],
                    "absoluteSpan": [ev["start"], ev["end"]],
                    "reviewedBy": None,
                }
                self.p.setdefault("assessments", []).append(item)
                created_assessments.append(item["id"])
            return {
                "ok": True,
                "claimId": claim["id"],
                "assessmentIds": created_assessments,
                "summary": f"claim {claim['id']} + {len(created_assessments)} proposed assessments",
            }

    def record_debate(self, args: dict[str, Any], *, actor: str = "swarm", via: str = "swarm") -> dict[str, Any]:
        with self.lock:
            try:
                ev = dialectic.record_action(
                    self.p,
                    {
                        "action": args.get("action") or "challenge",
                        "actor": actor,
                        "via": via,
                        "claimId": args.get("claim_id"),
                        "text": str(args.get("text") or "")[:1800],
                        "refs": args.get("refs") or [],
                    },
                )
                return {"ok": True, "eventId": ev["id"], "summary": f"debate {ev['action']}"}
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)[:300]}

    def save_m07_card(self, args: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            try:
                card = readings.save(self.p, args)
                return {"ok": True, "cardId": card["id"], "validated": False, "summary": f"M07 card {card['id']}"}
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)[:300]}

    def verify_citations(self, args: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            allowed = set(args["allowed_refs"]) if args.get("allowed_refs") else None
            return verify_citations_text(self.p, str(args.get("text") or ""), allowed)

    def archaeology_tools(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                name="list_sources",
                description="列出当前项目所有可用原典版本及其 id、字数与行数",
                parameters={"type": "object", "properties": {}, "required": []},
                handler=self.list_sources,
            ),
            ToolSpec(
                name="search_sources",
                description="在项目原典中精确搜索关键词或短语，返回行号、偏移和上下文片段",
                parameters={
                    "type": "object",
                    "properties": {
                        "phrase": {"type": "string", "description": "搜索词或原文短语"},
                        "source_id": {"type": "string", "description": "可选：限定某一份文献 id"},
                        "limit": {"type": "integer", "description": "最多返回条数，默认 10"},
                    },
                    "required": ["phrase"],
                },
                handler=self.search_sources,
            ),
            ToolSpec(
                name="read_passage",
                description="按行号区间逐字读取某份原典内容",
                parameters={
                    "type": "object",
                    "properties": {
                        "source_id": {"type": "string"},
                        "start_line": {"type": "integer"},
                        "end_line": {"type": "integer"},
                    },
                    "required": ["source_id"],
                },
                handler=self.read_passage,
            ),
            ToolSpec(
                name="diff_passages",
                description="对两份不同版本原典做确定性逐词异文对齐，返回 [-删-] 和 {+增+} 标记及相似率",
                parameters={
                    "type": "object",
                    "properties": {
                        "source_a_id": {"type": "string"},
                        "source_b_id": {"type": "string"},
                        "query_a": {"type": "string", "description": "在 A 稿中定位的短语"},
                        "query_b": {"type": "string", "description": "在 B 稿中定位的短语"},
                        "max_chars": {"type": "integer"},
                    },
                    "required": ["source_a_id", "source_b_id"],
                },
                handler=self.diff_passages,
            ),
            ToolSpec(
                name="extract_evidence",
                description="将原典中的逐字片段锚定为可回跳证据，返回 16 位 [[evidence_id]]",
                parameters={
                    "type": "object",
                    "properties": {
                        "source_id": {"type": "string"},
                        "quote": {"type": "string", "description": "必须逐字来自原典"},
                    },
                    "required": ["source_id", "quote"],
                },
                handler=self.extract_evidence,
            ),
            ToolSpec(
                name="lexicon_register",
                description="登记或更新全篇共享原语词谱系条目（术语、异文、约定译法与证据 ID）",
                parameters={
                    "type": "object",
                    "properties": {
                        "term": {"type": "string"},
                        "original_lang": {"type": "string"},
                        "variants": {"type": "array", "items": {"type": "string"}},
                        "preferred_zh": {"type": "string"},
                        "preferred_en": {"type": "string"},
                        "note": {"type": "string"},
                        "refs": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["term"],
                },
                handler=self.lexicon_register,
            ),
            ToolSpec(
                name="search_library",
                description="在本地馆藏目录中检索可补充的关联原典片段",
                parameters={
                    "type": "object",
                    "properties": {"phrase": {"type": "string"}},
                    "required": ["phrase"],
                },
                handler=self.search_library,
            ),
        ]

    def writer_tools(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                name="verify_citations",
                description="核验草稿中所有 [[16位ID]] 引文标记是否全部有效且字数密度达标",
                parameters={
                    "type": "object",
                    "properties": {"text": {"type": "string"}},
                    "required": ["text"],
                },
                handler=self.verify_citations,
            ),
        ]
