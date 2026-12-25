import json

import pytest

from apps.host import domain, search


def test_verified_excerpt_reuses_source_and_rejects_changed_files(tmp_path):
    folder = tmp_path / "00 文献总目录"
    folder.mkdir()
    raw = tmp_path / "original.txt"
    raw.write_text("original", encoding="utf8")
    reading = tmp_path / "reading.md"
    body = "原稿\n  所谓异化的规定。\n另有第二段。"
    reading.write_text(body, encoding="utf8")
    entry = {"id": "example", "title": "手稿", "edition": "甲本", "reading_path": reading.name,
             "source_path": raw.name, "sha256": domain.digest(raw.read_bytes()), "body_sha256": domain.digest(body)}
    (folder / "manifest.json").write_text(json.dumps([entry]), encoding="utf8")
    p = domain.new_project({"title": "研究", "question": "如何理解？"})
    hit = search.library_passages(tmp_path, {"phrase": "异化"})["hits"][0]
    assert hit["line"] == 2 and hit["quote"] == "所谓异化的规定。"
    with pytest.raises(ValueError, match="候选"):
        domain.mutate(p, "libraryQuote", dict(hit, start=0), tmp_path)
    assert not p["sources"]
    domain.mutate(p, "libraryQuote", hit, tmp_path)
    assert domain.current(p, p["evidence"][0])
    with pytest.raises(ValueError, match="已摘录"):
        domain.mutate(p, "libraryQuote", hit, tmp_path)
    second = search.library_passages(tmp_path, {"phrase": "第二段"})["hits"][0]
    domain.mutate(p, "libraryQuote", second, tmp_path)
    assert len(p["sources"]) == 1 and len(p["evidence"]) == 2
    raw.write_text("changed", encoding="utf8")
    assert search.library_passages(tmp_path, {"phrase": "异化"})["skipped"] == 1
    with pytest.raises(ValueError, match="原始文件"):
        domain.mutate(p, "libraryQuote", hit, tmp_path)
