"""Compile only the built-in manuscript template in an isolated working directory."""

import io
import re
import sys
import zipfile
from pathlib import Path

MAX_BYTES = 32 << 20


def compile_document(raw):
    import pymupdf
    import typst

    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if sum(item.file_size for item in archive.infolist()) > MAX_BYTES:
            raise ValueError("input too large")
        source = archive.read("paper.typ")
        for name in archive.namelist():
            if name == "paper.typ":
                continue
            if not re.fullmatch(r"figures/[a-f0-9]{16}\.png", name):
                raise ValueError("invalid input")
            Path("figures").mkdir(exist_ok=True)
            Path(name).write_bytes(archive.read(name))
    result, warnings = typst.compile_with_warnings(source, root=str(Path.cwd()), format="pdf")
    if warnings:
        raise ValueError("font or layout warning")
    if len(result) > MAX_BYTES:
        raise ValueError("output too large")
    with pymupdf.open(stream=result, filetype="pdf") as document:
        if not 1 <= document.page_count <= 500:
            raise ValueError("page count")
        for page in document:
            for block in page.get_text("blocks"):
                if not page.rect.contains(pymupdf.Rect(block[:4])):
                    raise ValueError("text outside page")
            for font in page.get_fonts():
                if not document.extract_font(font[0])[-1]:
                    raise ValueError("font not embedded")
    return result


if __name__ == "__main__":
    if sys.platform != "win32":
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
        resource.setrlimit(resource.RLIMIT_AS, (2048 << 20, 2048 << 20))
    data = sys.stdin.buffer.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("input too large")
    sys.stdout.buffer.write(compile_document(data))
