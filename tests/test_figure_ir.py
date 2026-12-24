"""Offline tests for Figure IR v2, SVG sanitization, and allowlisted TikZ (P3-F01/F02/F03)."""

from __future__ import annotations

import base64
import io
import json
import zipfile

import pytest

from apps.host import dialectic, domain, figure_ir


def _setup_project():
    p = domain.new_project({"title": "Figure IR Test", "question": "Arg graph & timeline"})
    for edition, name, body in (
        ("甲稿", "a.md", "甲稿载有三道刻痕，仅据目验。"),
        ("乙稿", "b.md", "乙稿载有两道刻痕，或有脱漏。"),
    ):
        domain.mutate(
            p,
            "upload",
            {
                "edition": edition,
                "name": name,
                "base64": base64.b64encode(body.encode("utf-8")).decode("ascii"),
            },
            None,
        )
    sa, sb = p["sources"][0], p["sources"][1]
    domain.mutate(p, "quote", {"source": sa["id"], "start": 0, "end": 7, "quote": sa["text"][:7]}, None)
    domain.mutate(p, "quote", {"source": sb["id"], "start": 0, "end": 7, "quote": sb["text"][:7]}, None)
    ea, eb = p["evidence"][0]["id"], p["evidence"][1]["id"]
    domain.mutate(p, "claim", {"text": "甲乙存在一字异文_#100%&$", "refs": [ea, eb]}, None)
    dialectic.record_action(
        p,
        {
            "action": "challenge",
            "actor": "Critic",
            "via": "human",
            "claimId": p["claims"][0]["id"],
            "text": "需核底本来源",
            "refs": [ea],
        },
    )
    return p, ea, eb


def test_argument_graph_and_timeline_svg_tikz_review_and_stale_block():
    p, ea, _eb = _setup_project()

    fig = figure_ir.create(
        p,
        {"type": "argument_graph", "caption": "论证关系图（合成）", "alt": "主张、证据与异议关系"},
    )
    assert fig["schema_version"] == 2
    assert fig["figure_type"] == "argument_graph"
    assert figure_ir.status(p, fig) == "draft"

    svg_bytes = figure_ir.export(p, {"figure": fig["id"], "format": "figureIrSvg"})
    svg_text = svg_bytes.decode("utf-8")
    assert "DRAFT" in svg_text
    assert "Legend:" in svg_text
    assert fig["data_hash"][:12] in svg_text
    assert "challenge" in svg_text

    # Wrong hash rejected; exact SVG SHA-256 approves figure
    with pytest.raises(ValueError, match="哈希不匹配"):
        figure_ir.review(p, {"figure": fig["id"], "hash": "0" * 64, "name": "R", "note": "bad"})
    figure_ir.review(
        p,
        {
            "figure": fig["id"],
            "hash": domain.digest(svg_bytes),
            "name": "Reviewer",
            "note": "Checked SVG layout.",
        },
    )
    assert figure_ir.status(p, fig) == "reviewed"

    # TikZ escapes LaTeX specials and passes allowlist validator
    tikz_text = figure_ir.export(p, {"figure": fig["id"], "format": "figureIrTikz"}).decode("utf-8")
    assert r"\begin{tikzpicture}" in tikz_text
    assert r"\_" in tikz_text and r"\#" in tikz_text and r"\%" in tikz_text

    # ZIP bundle contains reproducible manifest with matching SHA-256s
    blob = figure_ir.export(p, {"figure": fig["id"], "format": "figureIrZip"})
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        assert set(zf.namelist()) == {
            "figure_ir.json",
            "figure.svg",
            "figure.tex",
            "render_manifest.json",
        }
        manifest = json.loads(zf.read("render_manifest.json"))
        for name, expected_hash in manifest["files"].items():
            assert domain.digest(zf.read(name)) == expected_hash

    # Version timeline Figure IR works
    tl = figure_ir.create(
        p,
        {"type": "version_timeline", "caption": "版本时间轴", "alt": "甲乙稿本顺序"},
        history=[{"rev": 2, "kind": "upload"}, {"rev": 1, "kind": "new"}],
    )
    assert tl["figure_type"] == "version_timeline"
    assert tl["data_class"] == "plotted_actual"
    assert figure_ir.export(p, {"figure": tl["id"], "format": "figureIrSvg"}).startswith(b"<svg")

    # Revoking evidence flips argument_graph to stale and blocks export
    domain.mutate(p, "revoke", {"id": ea}, None)
    assert figure_ir.status(p, fig) == "stale"
    with pytest.raises(ValueError, match="失效"):
        figure_ir.export(p, {"figure": fig["id"], "format": "figureIrSvg"})


@pytest.mark.parametrize(
    "bad_svg",
    [
        "<svg><script>alert(1)</script></svg>",
        '<svg><rect onload="x()"/></svg>',
        '<svg><a href="javascript:alert(1)">x</a></svg>',
        "<svg><foreignObject><div>html</div></foreignObject></svg>",
        '<svg><image href="https://evil.example/a.png"/></svg>',
    ],
)
def test_svg_sanitizer_rejects_unsafe_content(bad_svg):
    with pytest.raises(ValueError, match="SVG 安全检查失败"):
        figure_ir.sanitize_svg(bad_svg)


@pytest.mark.parametrize(
    "bad_tex",
    [
        r"\immediate\write18{ls}",
        r"\input{/etc/passwd}",
        r"\include{evil}",
        r"\openout1=evil.txt",
        r"\catcode`\@=11",
        r"\directlua{os.execute('id')}",
    ],
)
def test_tikz_allowlist_rejects_dangerous_primitives(bad_tex):
    with pytest.raises(ValueError, match="TikZ 安全检查失败"):
        figure_ir.validate_tikz_allowlist(bad_tex)
