"""Isolated read-only Research Notebook compute worker (P6).

Security invariants:
- Invoked strictly via `apps/host/worker.py` (`python -I`, scrubbed env, temp cwd, timeout).
- Static AST validator rejects imports, dunder attribute access, and dangerous builtins.
- Executes solely against a read-only `SNAPSHOT` projection and emits JSON `{"result": ...}`.
"""

from __future__ import annotations

import ast
import collections
import json
import math
import statistics
import sys
from typing import Any

FORBIDDEN_NAMES = frozenset(
    {
        "open",
        "eval",
        "exec",
        "compile",
        "__import__",
        "input",
        "breakpoint",
        "getattr",
        "setattr",
        "delattr",
        "globals",
        "locals",
        "vars",
        "memoryview",
        "type",
        "object",
    }
)


def validate_cell_ast(code: str) -> None:
    """Fail-closed AST validator prohibiting imports, dunders, and unsafe builtins."""
    if not isinstance(code, str) or not code.strip():
        raise ValueError("计算单元代码为空")
    if len(code) > 20_000:
        raise ValueError("计算单元代码超过 20,000 字符上限")
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise ValueError(f"语法错误：{exc.msg}（第 {exc.lineno} 行）") from exc
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            raise ValueError("安全限制：计算单元禁止 import 语句")  # noqa: TRY004
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise ValueError("安全限制：计算单元禁止访问双下划线属性")
        if isinstance(node, ast.Name) and (
            node.id in FORBIDDEN_NAMES or node.id.startswith("__")
        ):
            raise ValueError(f"安全限制：禁止标识符 {node.id}")


def run_cell(code: str, snapshot: dict[str, Any]) -> Any:
    validate_cell_ast(code)
    safe_builtins = {
        "len": len,
        "sum": sum,
        "min": min,
        "max": max,
        "sorted": sorted,
        "round": round,
        "abs": abs,
        "range": range,
        "enumerate": enumerate,
        "zip": zip,
        "list": list,
        "dict": dict,
        "set": set,
        "tuple": tuple,
        "str": str,
        "int": int,
        "float": float,
        "bool": bool,
        "any": any,
        "all": all,
    }
    env: dict[str, Any] = {
        "__builtins__": safe_builtins,
        "math": math,
        "statistics": statistics,
        "Counter": collections.Counter,
        "SNAPSHOT": json.loads(json.dumps(snapshot, ensure_ascii=False)),
        "RESULT": None,
    }
    compiled = compile(code, "<notebook-cell>", "exec")
    # Gated by AST validator above and executed inside isolated `python -I` temp worker.
    exec(compiled, env, env)  # noqa: S102
    # Round-trip JSON to guarantee serializability and strip non-data objects
    return json.loads(json.dumps(env.get("RESULT"), ensure_ascii=False))


def main() -> int:
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    result = run_cell(payload["code"], payload["snapshot"])
    sys.stdout.buffer.write(json.dumps({"result": result}, ensure_ascii=False).encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
