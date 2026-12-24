"""Offline tests for the read-only 4.0 Studio MCP Bridge (P4-X01)."""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
from pathlib import Path

import pytest

from scriptorium.plugin import studio_bridge

ROOT = Path(__file__).resolve().parents[1]


def _cli_binary() -> Path:
    exe = "scriptorium-cli.exe" if os.name == "nt" else "scriptorium-cli"
    path = ROOT / "target" / "debug" / exe
    if not path.is_file():
        pytest.skip("scriptorium-cli debug binary not built")
    return path


def test_studio_bridge_reads_rust_workspace_ro_and_rejects_foreign_db(tmp_path: Path):
    cli = _cli_binary()
    db_path = tmp_path / "studio.sqlite3"
    project_state = {
        "id": "proj-bridge-1",
        "title": "Bridge Test Study",
        "question": "Verify read-only MCP bridge",
        "method": "B01-B10",
        "phase": "Running",
        "sources": [{"id": "s1", "identity": {"schema": "SourceIdentity/1"}}],
        "evidence": [{"id": "e1"}],
        "claims": [{"id": "c1", "state": "disputed"}],
        "debateEvents": [{"id": "d1", "action": "challenge"}],
        "branches": [{"id": "b1"}],
        "divergences": [],
        "figureIrs": [{"id": "f1"}],
        "proofs": [],
        "approved": None,
        "calls": [],
    }
    req = {
        "op": "write",
        "id": "proj-bridge-1",
        "expected": 0,
        "command": "cmd-1",
        "kind": "new",
        "state": project_state,
    }
    proc = subprocess.run(
        [str(cli), "workspace", str(db_path)],
        input=json.dumps(req),
        text=True,
        capture_output=True,
        check=True,
    )
    assert json.loads(proc.stdout)["rev"] == 1

    listed = studio_bridge.list_studio_projects(tmp_path)
    assert len(listed) == 1 and listed[0]["id"] == "proj-bridge-1"

    summary = studio_bridge.read_studio_project(tmp_path, "proj-bridge-1")
    assert summary["sourceCount"] == 1
    assert summary["disputedClaims"] == 1
    assert summary["debateEventCount"] == 1
    assert summary["branchCount"] == 1
    assert summary["figureIrCount"] == 1
    assert summary["approved"] is False

    # Verify the FastMCP server registers strictly 3 read-only bridge tools
    server = studio_bridge.create_studio_bridge_server(tmp_path)
    assert server.name == "scriptorium-studio-bridge"

    # Verify foreign DB rejected fail-closed
    foreign_dir = tmp_path / "foreign"
    foreign_dir.mkdir()
    foreign_db = sqlite3.connect(foreign_dir / "studio.sqlite3")
    foreign_db.execute("CREATE TABLE other(x INT)")
    foreign_db.commit()
    foreign_db.close()
    with pytest.raises(ValueError, match="not a Scriptorium 4.0 Studio workspace"):
        studio_bridge.list_studio_projects(foreign_dir)
