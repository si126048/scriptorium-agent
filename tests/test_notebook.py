"""Offline tests for sandboxed, approval-gated Research Notebook cells (P6)."""

from __future__ import annotations

import base64

import pytest

from apps.host import domain, notebook


def _make_project():
    p = domain.new_project({"title": "Notebook Test", "question": "Stats check"})
    for ed, name, text in (
        ("甲稿", "a.md", "一二三四五六七八九十"),
        ("乙稿", "b.md", "一二三四五"),
    ):
        domain.mutate(
            p,
            "upload",
            {
                "edition": ed,
                "name": name,
                "base64": base64.b64encode(text.encode("utf-8")).decode("ascii"),
            },
            None,
        )
    return p


def test_notebook_requires_approval_runs_isolated_and_invalidates_on_edit():
    p = _make_project()
    code = (
        "counts = [s['charCount'] for s in SNAPSHOT['sources']]\n"
        "RESULT = {'total': sum(counts), 'mean': statistics.mean(counts), 'n': len(counts)}\n"
    )
    cell = notebook.create_cell(p, {"title": "Char stats", "code": code})

    # Unapproved execution blocked
    with pytest.raises(ValueError, match="未经人工确认"):
        notebook.run_cell(p, {"id": cell["id"]})

    # Wrong hash approval blocked
    with pytest.raises(ValueError, match="哈希不匹配"):
        notebook.approve_cell(
            p, {"id": cell["id"], "codeHash": "0" * 64, "reviewer": "R", "note": "bad"}
        )

    notebook.approve_cell(
        p,
        {
            "id": cell["id"],
            "codeHash": cell["codeHash"],
            "reviewer": "Reviewer",
            "note": "Read-only stats only.",
        },
    )
    ran = notebook.run_cell(p, {"id": cell["id"]})
    assert ran["lastRun"]["result"] == {"total": 15, "mean": 7.5, "n": 2}
    assert len(ran["lastRun"]["snapshotHash"]) == 64
    assert len(ran["lastRun"]["outputHash"]) == 64

    # Modifying cell code invalidates approval and blocks execution
    cell["code"] = code + "\nRESULT['extra'] = 1\n"
    with pytest.raises(ValueError, match="代码已变更"):
        notebook.run_cell(p, {"id": cell["id"]})


@pytest.mark.parametrize(
    "bad_code",
    [
        "import os\nRESULT = os.listdir('.')",
        "from socket import socket\nRESULT = 1",
        "RESULT = open('/etc/passwd').read()",
        "RESULT = ().__class__.__subclasses__()",
        "RESULT = eval('1+1')",
        "exec('x=1')\nRESULT = 1",
    ],
)
def test_notebook_ast_validator_blocks_unsafe_code(bad_code):
    with pytest.raises(ValueError, match="安全限制"):
        notebook.validate_cell_ast(bad_code)
