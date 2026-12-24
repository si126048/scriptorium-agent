"""Sandboxed, approval-gated Research Notebook compute cells (P6)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import domain as dom
from .notebook_worker import validate_cell_ast
from .worker import execute

WORKER = Path(__file__).with_name("notebook_worker.py").resolve()
MAX_INPUT = 2 << 20
MAX_OUTPUT = 1 << 20


def _snapshot_projection(p: dict[str, Any]) -> dict[str, Any]:
    """Minimal read-only projection passed to approved notebook cells."""
    return {
        "projectId": p["id"],
        "revision": p["rev"],
        "sources": [
            {
                "id": s["id"],
                "edition": s["edition"],
                "title": s["title"],
                "charCount": len(s.get("text") or ""),
                "hash": s.get("hash", ""),
            }
            for s in p.get("sources", [])
        ],
        "evidence": [
            {
                "id": e["id"],
                "source": e["source"],
                "line": e.get("line"),
                "page": e.get("page"),
                "printedPage": e.get("printedPage"),
                "matched": dom.current(p, e),
            }
            for e in p.get("evidence", [])
        ],
        "claims": [
            {"id": c["id"], "state": c["state"], "refCount": len(c.get("refs", []))}
            for c in p.get("claims", [])
        ],
        "debateActions": [e.get("action") for e in p.get("debateEvents", [])],
    }


def create_cell(p: dict[str, Any], d: dict[str, Any]) -> dict[str, Any]:
    code = str(d.get("code") or "")
    validate_cell_ast(code)
    cell: dict[str, Any] = {
        "id": dom.uid(),
        "title": dom.field(d, "title", 120),
        "code": code,
        "codeHash": dom.digest(code),
        "approved": False,
        "approval": None,
        "revision": p["rev"],
        "lastRun": None,
    }
    p.setdefault("notebookCells", []).append(cell)
    return cell


def approve_cell(p: dict[str, Any], d: dict[str, Any]) -> dict[str, Any]:
    cell = dom.pick(p.get("notebookCells", []), d["id"])
    validate_cell_ast(cell["code"])
    code_hash = dom.digest(cell["code"])
    dom.require(d.get("codeHash") == code_hash, "代码哈希不匹配，请重新审查")
    cell["approved"] = True
    cell["approval"] = {
        "reviewer": dom.field(d, "reviewer", 100),
        "note": dom.field(d, "note", 800),
        "codeHash": code_hash,
        "revision": p["rev"],
    }
    return cell


def run_cell(p: dict[str, Any], d: dict[str, Any]) -> dict[str, Any]:
    cell = dom.pick(p.get("notebookCells", []), d["id"])
    code_hash = dom.digest(cell["code"])
    approval = cell.get("approval")
    dom.require(
        bool(cell.get("approved")) and isinstance(approval, dict) and approval.get("codeHash") == code_hash,
        "未经人工确认或代码已变更的计算单元禁止执行",
    )
    validate_cell_ast(cell["code"])
    projection = _snapshot_projection(p)
    snap_bytes = json.dumps(projection, ensure_ascii=False, sort_keys=True).encode("utf-8")
    payload = json.dumps({"code": cell["code"], "snapshot": projection}, ensure_ascii=False).encode(
        "utf-8"
    )
    dom.require(len(payload) <= MAX_INPUT, "计算快照过大")
    raw_out = execute(
        WORKER,
        payload,
        limit=MAX_OUTPUT,
        error="计算单元执行失败或超时",
    )
    parsed = json.loads(raw_out.decode("utf-8"))
    cell["lastRun"] = {
        "revision": p["rev"],
        "snapshotHash": dom.digest(snap_bytes),
        "codeHash": code_hash,
        "outputHash": dom.digest(raw_out),
        "result": parsed["result"],
    }
    return cell
