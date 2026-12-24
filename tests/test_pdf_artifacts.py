"""Offline tests for the content-addressed PDF artifact store & page renderer (P3-UI02)."""

from __future__ import annotations

import base64
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")

from apps.host import artifacts, domain


def _make_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    for idx in (1, 2):
        page = doc.new_page(width=300, height=400)
        page.insert_text((40, 80), f"Synthetic PDF page {idx}")
    return doc.tobytes()


def test_pdf_artifact_store_render_bounds_and_tamper_rejection(tmp_path: Path):
    pdf_bytes = _make_pdf_bytes()
    p = domain.new_project({"title": "PDF Viewer Test", "question": "Q"})
    domain.mutate(
        p,
        "upload",
        {
            "edition": "PDF 测试版",
            "name": "sample.pdf",
            "base64": base64.b64encode(pdf_bytes).decode("ascii"),
        },
        None,
    )
    src = p["sources"][0]
    assert len(src["pages"]) == 2

    digest = artifacts.put_pdf(tmp_path, pdf_bytes)
    assert digest == src["original"]
    assert artifacts.has_pdf(tmp_path, digest) is True

    png1 = artifacts.render_pdf_page_png(tmp_path, digest, 1)
    png2 = artifacts.render_pdf_page_png(tmp_path, digest, 2)
    assert png1.startswith(b"\x89PNG")
    assert png2.startswith(b"\x89PNG")

    with pytest.raises(ValueError, match="正整数"):
        artifacts.render_pdf_page_png(tmp_path, digest, 0)
    with pytest.raises(ValueError, match="超出范围"):
        artifacts.render_pdf_page_png(tmp_path, digest, 3)
    with pytest.raises(ValueError, match="无效的内容哈希"):
        artifacts.render_pdf_page_png(tmp_path, "../etc/passwd", 1)

    # Tamper stored artifact -> render refused
    stored = tmp_path / "artifacts" / f"{digest}.pdf"
    stored.write_bytes(pdf_bytes + b"tamper")
    with pytest.raises(ValueError, match="哈希不匹配"):
        artifacts.render_pdf_page_png(tmp_path, digest, 1)
