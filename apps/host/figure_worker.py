"""Offline figure renderer. Input is a bounded JSON document on stdin."""

import csv
import hashlib
import io
import json
import os
import platform
import sys
import zipfile
from pathlib import Path

MAX_INPUT = 16 * 1024 * 1024
MAX_OUTPUT = 24 * 1024 * 1024


def compute(spec, sources):
    rows = []
    for index, source in enumerate(sources, 1):
        text = source["text"]
        if not text:
            raise ValueError("missing text")
        hits = text.count(spec["term"])
        rows.append(
            {
                "index": index,
                "source": source["id"],
                "edition": source["edition"],
                "hash": source["hash"],
                "characters": len(text),
                "matches": hits,
                "per10000": round(hits * 10000 / len(text), 4),
            }
        )
    return rows


def render(spec, rows):
    import matplotlib
    from matplotlib import font_manager
    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator

    matplotlib.use("Agg")
    matplotlib.rcParams.update(
        {
            "svg.fonttype": "path",
            "svg.hashsalt": "scriptorium",
            "pdf.fonttype": 42,
            "text.parse_math": False,
        }
    )
    paths = [
        Path(os.getenv("SystemRoot", "C:/Windows")) / "Fonts/NotoSansSC-VF.ttf",
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/System/Library/Fonts/PingFang.ttc"),
    ]
    font = next((path for path in paths if path.is_file()), None)
    props = font_manager.FontProperties(fname=font) if font else font_manager.FontProperties()
    labels = [f"{row['index']}   {row['edition'][:24]}" for row in rows]
    title = spec["caption"]
    metric = spec["metric"]
    unit = "次" if metric == "matches" else "次 / 万字符"
    needed = title + unit + "".join(labels)
    glyphs = font_manager.get_font(font_manager.findfont(props)).get_charmap()
    if any(ord(c) not in glyphs for c in needed):
        raise ValueError("missing font")
    fig = Figure(figsize=(10, 2.1 + len(rows) * 0.48), layout="constrained")
    ax = fig.subplots()
    values = [row[metric] for row in rows]
    bars = ax.barh(range(len(rows)), values, color="#20614f", height=0.62)
    ax.set_yticks(range(len(rows)), labels, fontproperties=props, fontsize=10)
    ax.invert_yaxis()
    ax.set_title(title, fontproperties=props, fontsize=15, pad=15)
    ax.set_xlabel(unit, fontproperties=props, fontsize=11)
    ax.set_xlim(0, max(1, max(values)) * 1.22)
    if metric == "matches":
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.bar_label(bars, fmt="%g", padding=4, fontsize=10)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#d6dedb", linewidth=0.7)
    ax.spines[["top", "right", "left"]].set_visible(False)
    files = {}
    for fmt in ("svg", "pdf", "png"):
        buffer = io.BytesIO()
        metadata = {"pdf": {"CreationDate": None}, "svg": {"Date": None}}.get(fmt)
        fig.savefig(buffer, format=fmt, dpi=200, metadata=metadata)
        files["figure." + fmt] = buffer.getvalue()
    return files, {
        "matplotlib": matplotlib.__version__,
        "python": platform.python_version(),
        "font": Path(font_manager.findfont(props)).name,
        "dpi": 200,
    }


def encoded(value):
    return json.dumps(value, ensure_ascii=False, indent=2).encode()


def package(payload):
    spec = payload["spec"]
    rows = compute(spec, payload["sources"])
    files, renderer = render(spec, rows)
    table = io.StringIO()
    writer = csv.DictWriter(table, fieldnames=list(rows[0]))
    writer.writeheader()
    for row in rows:
        safe = dict(row)
        if safe["edition"].lstrip().startswith(("=", "+", "-", "@")):
            safe["edition"] = "'" + safe["edition"]
        writer.writerow(safe)
    files["data.csv"] = table.getvalue().encode("utf-8-sig")
    files["data.json"] = encoded(rows)
    files["input.json"] = encoded(payload)
    files["worker.py"] = Path(__file__).read_bytes()
    files["requirements.txt"] = ("matplotlib==" + renderer["matplotlib"] + "\n").encode()
    manifest = {
        "schema": "FigureIR/1",
        "dataType": "observed",
        "spec": spec,
        "algorithm": "python.str.count / non-overlapping exact matches",
        "denominator": "Unicode code points including spaces and line breaks",
        "renderer": renderer,
        "files": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
    }
    files["manifest.json"] = encoded(manifest)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, value in files.items():
            archive.writestr(name, value)
    if out.tell() > MAX_OUTPUT:
        raise ValueError("output too large")
    return out.getvalue()


if __name__ == "__main__":
    if sys.platform != "win32":
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
        resource.setrlimit(resource.RLIMIT_AS, (1536 << 20, 1536 << 20))
    raw = sys.stdin.buffer.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        raise ValueError("input too large")
    payload = json.loads(raw)
    if sys.argv[1:] == ["--compute"]:
        sys.stdout.buffer.write(encoded(compute(payload["spec"], payload["sources"])))
    else:
        sys.stdout.buffer.write(package(payload))
