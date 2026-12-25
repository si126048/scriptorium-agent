"""Version-bound research figures. The worker receives only explicitly selected text."""

import io
import json
import zipfile
from functools import lru_cache
from pathlib import Path

from . import domain as dom
from .figure_worker import MAX_INPUT, MAX_OUTPUT, compute
from .publishing import encoded
from .worker import execute

WORKER = Path(__file__).with_name("figure_worker.py").resolve()


def dataset(p, ids):
    dom.require(1 <= len(ids) <= 20, "请选择 1 至 20 个版本")
    sources = []
    for source_id in ids:
        source = dom.pick(p["sources"], source_id)
        dom.require(
            not source.get("warning") and dom.digest(source["text"]) == source["hash"],
            "版本失效，请重新核对原文",
        )
        sources.append({key: source[key] for key in ("id", "hash", "edition", "text")})
    return sources


def run(payload, *, count_only=False):
    data = encoded(payload)
    dom.require(len(data) <= MAX_INPUT, "材料过大，请缩小版本范围")
    return worker(data, count_only, dom.digest(WORKER.read_bytes()))


@lru_cache(maxsize=4)
def worker(data, count_only, worker_hash):
    return execute(
        WORKER,
        data,
        args=("--compute",) if count_only else (),
        limit=MAX_OUTPUT,
        error="绘图失败，请检查 Matplotlib 和所需字体，或缩短图题",
    )


def create(p, d):
    ids = list(dict.fromkeys(d["sources"]))
    sources = dataset(p, ids)
    dom.require(d["metric"] in ("matches", "per10000"), "指标无效")
    spec = {
        "id": dom.uid(),
        "revision": p["rev"],
        "project": p["id"],
        "term": dom.field(d, "term", 100),
        "metric": d["metric"],
        "caption": dom.field(d, "caption", 65),
        "alt": dom.field(d, "alt", 400),
    }
    dom.require(
        all(c.isprintable() for c in spec["caption"] + spec["term"]), "请使用单行图题和检索词"
    )
    rows = json.loads(run({"spec": spec, "sources": sources}, count_only=True))
    p.setdefault("figures", []).append({**spec, "rows": rows, "review": None})
    dom.invalidate(p)


def payload(p, figure):
    sources = dataset(p, [row["source"] for row in figure["rows"]])
    spec = {
        key: figure[key]
        for key in ("id", "revision", "project", "term", "metric", "caption", "alt")
    }
    dom.require(compute(spec, sources) == figure["rows"], "图形数据已变化，请重新生成")
    return {"spec": spec, "sources": sources}


def status(p, figure):
    sources = {s["id"]: s for s in p["sources"]}
    for row in figure["rows"]:
        source = sources.get(row["source"])
        if not source or source.get("warning") or source["hash"] != row["hash"]:
            return "stale"
    return "reviewed" if figure["review"] else "draft"


def export(p, d):
    figure = dom.pick(p.get("figures", []), d["figure"])
    archive = run(payload(p, figure))
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        manifest = json.loads(z.read("manifest.json"))
        review = figure["review"]
        if review and d["format"] != "plotPng":
            dom.require(manifest["files"] == review["files"], "绘图环境已变化，请重新审查")
        if d["format"] == "plotZip":
            output = io.BytesIO()
            with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as result:
                for name in z.namelist():
                    if name != "manifest.json":
                        result.writestr(name, z.read(name))
                result.writestr("manifest.json", encoded({**manifest, "review": review}))
            return output.getvalue()
        return z.read("figure." + d["format"][4:].lower())


def review(p, d):
    figure = dom.pick(p.get("figures", []), d["figure"])
    with zipfile.ZipFile(io.BytesIO(run(payload(p, figure)))) as z:
        files = json.loads(z.read("manifest.json"))["files"]
    dom.require(d["hash"] == files["figure.png"], "预览已变更，请重新打开图形")
    figure["review"] = {
        "name": dom.field(d, "name", 100),
        "note": dom.field(d, "note", 1200),
        "revision": p["rev"],
        "files": files,
    }
    dom.invalidate(p)
