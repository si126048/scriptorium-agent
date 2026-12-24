"""Read-only versioned NDJSON IPC worker for Rust runtime orchestration.

Contract invariants:
- `schema_version = 1`.
- Protocol frames go strictly to `sys.stdout` (one UTF-8 JSON object per line).
- Diagnostic logs go strictly to `sys.stderr` so logs never corrupt framing.
- Zero SQLite writes, zero arbitrary filesystem writes, zero API credentials.
"""

from __future__ import annotations

import json
import os
import sys
import time
from typing import Any

SCHEMA_VERSION = 1
CREDENTIAL_MARKERS = ("API_KEY", "TOKEN", "SECRET", "PASSWORD", "COOKIE")


def _log(msg: str) -> None:
    sys.stderr.write(f"[ipc-worker] {msg}\n")
    sys.stderr.flush()


def _emit(frame: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(frame, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _credential_env_keys() -> list[str]:
    return sorted(
        k for k in os.environ if any(marker in k.upper() for marker in CREDENTIAL_MARKERS)
    )


def handle_task(kind: str, payload: dict[str, Any]) -> dict[str, Any]:
    if kind == "echo_proposal":
        return {
            "kind": "echo_proposal",
            "credentialEnvKeys": _credential_env_keys(),
            "readOnly": True,
            "receivedKeys": sorted(payload.keys()),
            "echo": payload.get("text", ""),
        }
    if kind == "citation_check":
        quote = str(payload.get("quote", ""))
        body = str(payload.get("body", ""))
        start = body.find(quote) if quote else -1
        return {
            "kind": "citation_check",
            "matched": start >= 0,
            "start": start if start >= 0 else None,
            "end": (start + len(quote)) if start >= 0 else None,
            "readOnly": True,
        }
    if kind == "slow_cancel_test":
        sleep_secs = min(float(payload.get("sleep_secs", 5.0)), 10.0)
        time.sleep(max(0.0, sleep_secs))
        return {"kind": "slow_cancel_test", "finished": True}
    if kind == "bad_frame_test":
        sys.stdout.write("NOT-JSON-CORRUPT-FRAME\n")
        sys.stdout.flush()
        return {"kind": "bad_frame_test"}
    raise ValueError(f"Unsupported task kind: {kind}")


def main() -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    _log("starting read-only worker")
    hello_line = sys.stdin.readline()
    if not hello_line:
        return 1
    try:
        hello = json.loads(hello_line)
    except json.JSONDecodeError:
        _emit({"type": "error", "request_id": None, "code": "bad_json", "message": "Invalid hello"})
        return 1

    if hello.get("type") != "hello" or hello.get("schema_version") != SCHEMA_VERSION:
        _emit(
            {
                "type": "error",
                "request_id": None,
                "code": "schema_mismatch",
                "message": f"Expected schema_version {SCHEMA_VERSION}",
            }
        )
        return 1

    _emit(
        {
            "type": "ready",
            "schema_version": SCHEMA_VERSION,
            "backend": "scriptorium-python-ipc-readonly",
            "capabilities": ["echo_proposal", "citation_check", "slow_cancel_test"],
        }
    )

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            _emit(
                {
                    "type": "error",
                    "request_id": None,
                    "code": "bad_json",
                    "message": "Invalid request JSON",
                }
            )
            return 1

        msg_type = msg.get("type")
        if msg_type == "cancel":
            _log(f"cancel requested for task={msg.get('task_id')}")
            _emit(
                {
                    "type": "error",
                    "request_id": msg.get("request_id"),
                    "code": "canceled",
                    "message": "Task canceled cooperatively",
                }
            )
            return 0
        if msg_type != "run_task":
            _emit(
                {
                    "type": "error",
                    "request_id": msg.get("request_id"),
                    "code": "unknown_frame",
                    "message": f"Unsupported frame type: {msg_type}",
                }
            )
            return 1

        req_id = str(msg.get("request_id") or "")
        task_id = str(msg.get("task_id") or "")
        lease_id = str(msg.get("lease_id") or "")
        kind = str(msg.get("kind") or "")
        payload = msg.get("payload") if isinstance(msg.get("payload"), dict) else {}

        _log(f"executing read-only task={task_id} kind={kind}")
        _emit(
            {
                "type": "heartbeat",
                "request_id": req_id,
                "task_id": task_id,
                "lease_id": lease_id,
            }
        )
        try:
            proposal = handle_task(kind, payload)
        except ValueError as exc:
            _emit(
                {
                    "type": "error",
                    "request_id": req_id,
                    "code": "invalid_task",
                    "message": str(exc),
                }
            )
            return 0
        if kind == "bad_frame_test":
            return 0
        _emit(
            {
                "type": "proposal",
                "request_id": req_id,
                "task_id": task_id,
                "lease_id": lease_id,
                "proposal": proposal,
            }
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
