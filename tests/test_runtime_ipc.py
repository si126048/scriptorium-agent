"""Offline tests for the versioned stdio NDJSON IPC worker (P1-A01)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "apps" / "host" / "ipc_worker.py"


def _run_worker(frames: list[dict], *, extra_env: dict[str, str] | None = None):
    env = {
        k: v
        for k, v in os.environ.items()
        if not any(m in k.upper() for m in ("API_KEY", "TOKEN", "SECRET", "PASSWORD", "COOKIE"))
    }
    env["PYTHONUTF8"] = "1"
    if extra_env:
        env.update(extra_env)
    raw_in = "".join(json.dumps(f, ensure_ascii=False) + "\n" for f in frames)
    proc = subprocess.run(
        [sys.executable, "-I", str(WORKER)],
        input=raw_in,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=10,
        check=False,
    )
    out_frames = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    return proc.returncode, out_frames, proc.stderr


def test_ipc_worker_handshake_heartbeat_citation_and_stderr_separation():
    rc, frames, stderr = _run_worker(
        [
            {"type": "hello", "schema_version": 1},
            {
                "type": "run_task",
                "request_id": "r1",
                "task_id": "t1",
                "lease_id": "l1",
                "kind": "citation_check",
                "payload": {"body": "🌿 甲稿载三道刻痕。", "quote": "三道刻痕"},
            },
        ]
    )
    assert rc == 0
    assert [f["type"] for f in frames] == ["ready", "heartbeat", "proposal"]
    assert frames[0]["schema_version"] == 1
    assert frames[2]["proposal"] == {
        "kind": "citation_check",
        "matched": True,
        "start": 5,
        "end": 9,
        "readOnly": True,
    }
    assert "[ipc-worker]" in stderr


def test_ipc_worker_rejects_schema_mismatch_fail_closed():
    rc, frames, _stderr = _run_worker([{"type": "hello", "schema_version": 99}])
    assert rc == 1
    assert len(frames) == 1
    assert frames[0]["type"] == "error"
    assert frames[0]["code"] == "schema_mismatch"


def test_ipc_worker_handles_cooperative_cancel():
    rc, frames, _stderr = _run_worker(
        [
            {"type": "hello", "schema_version": 1},
            {"type": "cancel", "request_id": "r2", "task_id": "t2"},
        ]
    )
    assert rc == 0
    assert frames[-1] == {
        "type": "error",
        "request_id": "r2",
        "code": "canceled",
        "message": "Task canceled cooperatively",
    }
