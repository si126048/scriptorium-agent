"""Run a trusted, fixed worker with a fresh directory and a minimal environment."""

import os
import subprocess
import sys
import tempfile

from .domain import require

WORKERS = frozenset({"figure_worker", "notebook_worker", "paper_worker", "topology_worker"})


def command(script, args):
    if getattr(sys, "frozen", False):
        require(script.stem in WORKERS, "未知计算进程")
        return [sys.executable, "--worker", script.stem, *args]
    return [sys.executable, "-I", str(script), *args]


def execute(script, data, *, args=(), limit, error):
    require(len(data) <= limit, "材料过大，请缩小范围")
    with tempfile.TemporaryDirectory(prefix="scriptorium-worker-") as folder:
        env = {key: os.environ[key] for key in ("SystemRoot", "WINDIR") if key in os.environ}
        env.update(
            HOME=folder,
            USERPROFILE=folder,
            TMP=folder,
            TEMP=folder,
            MPLCONFIGDIR=folder,
            OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
        )
        try:
            process = subprocess.run(
                command(script, args),
                input=data,
                cwd=folder,
                env=env,
                timeout=45,
                capture_output=True,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError("处理超时，请缩小材料范围") from exc
    require(process.returncode == 0 and len(process.stdout) <= limit, error)
    return process.stdout
