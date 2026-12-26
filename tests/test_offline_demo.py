"""The built-in case should open without the original library or model credentials."""

import json
from pathlib import Path

import pytest

from apps.host import demo, domain, publishing

SHOWCASE = Path(__file__).resolve().parents[1] / "examples/theses-1845-1888-showcase"


def test_case_uses_pinned_sources_and_restores_citations(tmp_path):
    sources = json.loads((SHOWCASE / "witnesses.json").read_text("utf8"))
    resource = tmp_path / "demo.json"
    demo.assemble(sources, SHOWCASE, resource)
    project = demo.load(resource)
    assert not project["calls"] and not project["reviews"] and not project["approved"]
    assert len(project["demo"]["guide"]) == len(project["sources"]) == 3
    for ev in project["evidence"]:
        assert domain.current(project, ev)
    for lang in ("zh", "en"):
        manuscript = publishing.manuscript(project, lang)
        assert len(manuscript["references"]) == 6
        assert manuscript["status"] in ("未审草稿", "DRAFT")
        exported = publishing.export_text(manuscript, "md").decode("utf-8")
        marker = "· 未审草稿" if lang == "zh" else "· DRAFT"
        heading = exported.splitlines()[0]
        assert heading.count(marker) == 1
        assert f"{marker} {marker}" not in heading
    assert not project["demo"]["longTitle"].endswith(" · 未审草稿")
    assert "[[" in project["demo"]["longText"]
    sources[1]["text"] += "x"
    with pytest.raises(ValueError, match="校验失败"):
        demo.assemble(sources, SHOWCASE, resource)
