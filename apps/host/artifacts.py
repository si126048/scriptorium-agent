"""Content-addressed local PDF artifact store and on-demand page renderer (P3-UI02 / §7.3).

Security invariants:
- Strictly validates 64-hex SHA-256 digests and allowlisted extensions (no traversal).
- Verifies stored PDF bytes against the expected SHA-256 before every render.
- Bounds rendered PNG output size and rejects out-of-range page numbers.
"""

from __future__ import annotations

import re
from hashlib import sha256
from pathlib import Path

_HEX64 = re.compile(r"^[a-f0-9]{64}$")
MAX_PDF_BYTES = 16 << 20
MAX_PNG_BYTES = 8 << 20


def _artifact_path(home: Path, digest: str, ext: str = "pdf") -> Path:
    if not _HEX64.match(str(digest or "")):
        raise ValueError("无效的内容哈希，拒绝访问")
    if ext != "pdf":
        raise ValueError("不支持的制品扩展名")
    root = (Path(home) / "artifacts").resolve()
    target = (root / f"{digest}.{ext}").resolve()
    if not target.is_relative_to(root):
        raise ValueError("制品路径越界")
    return target


def put_pdf(home: Path, raw: bytes) -> str:
    """Store raw PDF bytes under `<home>/artifacts/<sha256>.pdf` idempotently."""
    if not raw or len(raw) > MAX_PDF_BYTES:
        raise ValueError("PDF 文件为空或超过 16 MB 限制")
    digest = sha256(raw).hexdigest()
    target = _artifact_path(home, digest, "pdf")
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        tmp = target.with_suffix(".pdf.tmp")
        tmp.write_bytes(raw)
        tmp.replace(target)
    return digest


def has_pdf(home: Path, digest: str) -> bool:
    """Check whether a verified content-addressed PDF artifact exists locally."""
    if not _HEX64.match(str(digest or "")):
        return False
    try:
        return _artifact_path(home, digest, "pdf").is_file()
    except ValueError:
        return False


def render_pdf_page_png(
    home: Path,
    expected_sha256: str,
    page_number: int,
    *,
    dpi: int = 130,
) -> bytes:
    """Render one 1-based page of a hash-verified PDF artifact to PNG bytes."""
    import pymupdf

    if not isinstance(page_number, int) or page_number < 1:
        raise ValueError("页码须为正整数")
    target = _artifact_path(home, expected_sha256, "pdf")
    if not target.is_file():
        raise ValueError("未找到原始 PDF 制品，请重新导入")
    raw = target.read_bytes()
    if sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("PDF 制品哈希不匹配，拒绝渲染")
    bounded_dpi = max(72, min(int(dpi), 200))
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        if page_number > len(doc):
            raise ValueError(f"页码超出范围（共 {len(doc)} 页）")
        pix = doc[page_number - 1].get_pixmap(dpi=bounded_dpi, alpha=False)
        png = pix.tobytes("png")
    if len(png) > MAX_PNG_BYTES:
        raise ValueError("渲染图像超出大小限制")
    return png
