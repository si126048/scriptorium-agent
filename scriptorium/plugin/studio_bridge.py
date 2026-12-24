"""Read-only MCP bridge from Scriptorium 3.6 plugin to a 4.0 Studio SQLite DB (P4-X01).

Strict ownership invariant:
- Opens `<studio_home>/studio.sqlite3` EXCLUSIVELY in SQLite read-only URI mode
  (`?mode=ro`) and verifies `PRAGMA application_id == 1396920913`.
- Never writes to the 4.0 database and never exposes API keys or local secrets.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

STUDIO_APP_ID = 1396920913
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)


def _open_ro(studio_home: str | Path) -> sqlite3.Connection:
    db_path = (Path(studio_home) / "studio.sqlite3").resolve()
    if not db_path.is_file():
        raise FileNotFoundError(f"Studio database not found: {db_path}")
    uri = f"file:{db_path.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    app_id = conn.execute("PRAGMA application_id").fetchone()[0]
    if app_id != STUDIO_APP_ID:
        conn.close()
        raise ValueError("Database is not a Scriptorium 4.0 Studio workspace")
    return conn


def list_studio_projects(studio_home: str | Path) -> list[dict[str, Any]]:
    """List projects stored in a 4.0 Studio SQLite workspace (read-only)."""
    conn = _open_ro(studio_home)
    try:
        rows = conn.execute(
            "SELECT project, title, revision, created FROM versions v "
            "WHERE revision = (SELECT MAX(revision) FROM versions WHERE project = v.project) "
            "ORDER BY created DESC, revision DESC"
        ).fetchall()
        return [
            {"id": r[0], "title": r[1], "revision": r[2], "created": r[3]}
            for r in rows
        ]
    finally:
        conn.close()


def read_studio_project(
    studio_home: str | Path,
    project_id: str,
    revision: int | None = None,
) -> dict[str, Any]:
    """Read a sanitized, credential-free summary of a 4.0 Studio project snapshot."""
    conn = _open_ro(studio_home)
    try:
        if revision is None:
            row = conn.execute(
                "SELECT revision, state FROM versions WHERE project = ? "
                "ORDER BY revision DESC LIMIT 1",
                (project_id,),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT revision, state FROM versions WHERE project = ? AND revision = ?",
                (project_id, int(revision)),
            ).fetchone()
        if not row:
            raise ValueError(f"Project {project_id!r} (rev={revision}) not found")
        rev, raw_state = row
        p = json.loads(raw_state)
        claims = p.get("claims", [])
        return {
            "id": p.get("id"),
            "title": p.get("title"),
            "question": p.get("question"),
            "method": p.get("method"),
            "revision": rev,
            "phase": p.get("phase"),
            "sourceCount": len(p.get("sources", [])),
            "evidenceCount": len(p.get("evidence", [])),
            "claimCount": len(claims),
            "disputedClaims": sum(1 for c in claims if c.get("state") == "disputed"),
            "staleClaims": sum(1 for c in claims if c.get("state") == "stale"),
            "debateEventCount": len(p.get("debateEvents", [])),
            "branchCount": len(p.get("branches", [])),
            "divergenceCount": len(p.get("divergences", [])),
            "figureIrCount": len(p.get("figureIrs", [])),
            "proofCount": len(p.get("proofs", [])),
            "approved": bool(p.get("approved")),
            "sourceIdentities": [s.get("identity") for s in p.get("sources", []) if s.get("identity")],
        }
    finally:
        conn.close()


def create_studio_bridge_server(studio_home: str | Path) -> FastMCP:
    """Create a strictly read-only MCP bridge server inspecting a 4.0 Studio workspace."""
    server = FastMCP(
        "scriptorium-studio-bridge",
        instructions=(
            "Strictly read-only bridge to a local Scriptorium 4.0 Studio workspace. "
            "Never modifies Studio state or exposes API credentials."
        ),
    )

    @server.tool(structured_output=True, annotations=READ_ONLY)
    def studio_projects_list() -> dict[str, Any]:
        """List projects in the configured 4.0 Studio workspace (read-only)."""
        return {"projects": list_studio_projects(studio_home)}

    @server.tool(structured_output=True, annotations=READ_ONLY)
    def studio_project_summary(project_id: str, revision: int | None = None) -> dict[str, Any]:
        """Read a sanitized summary of a 4.0 Studio project snapshot (read-only)."""
        return read_studio_project(studio_home, project_id, revision)

    @server.tool(structured_output=True, annotations=READ_ONLY)
    def studio_dialectic_summary(project_id: str) -> dict[str, Any]:
        """Inspect debate actions, active branches, and unresolved divergences (read-only)."""
        summary = read_studio_project(studio_home, project_id)
        return {
            "id": summary["id"],
            "revision": summary["revision"],
            "debateEventCount": summary["debateEventCount"],
            "branchCount": summary["branchCount"],
            "divergenceCount": summary["divergenceCount"],
            "disputedClaims": summary["disputedClaims"],
        }

    return server
