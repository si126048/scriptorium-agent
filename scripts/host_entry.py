"""Frozen entry point for standalone Scriptorium Host binary (PyInstaller)."""

from __future__ import annotations

import multiprocessing
import runpy
import sys


def main() -> None:
    multiprocessing.freeze_support()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", line_buffering=True)
    if sys.argv[1:2] == ["--worker"]:
        from apps.host.worker import WORKERS

        if len(sys.argv) < 3 or sys.argv[2] not in WORKERS:
            raise SystemExit("Unknown worker")
        worker = sys.argv[2]
        sys.argv[1:3] = []
        runpy.run_module(f"apps.host.{worker}", run_name="__main__")
        return
    from apps.host.server import serve

    serve()


if __name__ == "__main__":
    main()
