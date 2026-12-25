"""Repeatable C01 Public-Domain end-to-end engineering acceptance runner.

Runs 100% offline against an external Public Domain corpus directory prepared by
`scripts/fetch-c01-public-domain.py` (e.g., `D:\\ai\\scriptorium-c01-public-domain`).

Uses ONLY isolated temporary directories and local deterministic rules / Lean
verification — NEVER calls paid cloud APIs, NEVER reads private user libraries,
and does NOT substitute for formal human scholarly peer review or authoritative
copyrighted Chinese editions.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from apps.host import figure_ir
from apps.host import sources as source_id
from scriptorium.plugin.security import has_credentials


def sha256_hex(raw: bytes | str) -> str:
    data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def find_cli_binary() -> Path:
    exe = "scriptorium-cli.exe" if os.name == "nt" else "scriptorium-cli"
    path = ROOT / "target" / "debug" / exe
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing {path}. Build first with: cargo build --locked -p scriptorium-cli"
        )
    return path


def raw_post(url: str, body: dict, *, token: str, timeout: float = 90.0) -> tuple[int, bytes, dict]:
    parsed = urllib.request.urlparse(url)
    headers = {
        "Content-Type": "application/json",
        "X-Studio": token,
        "Origin": f"{parsed.scheme}://{parsed.netloc}",
    }
    req = urllib.request.Request(
        f"{url.rstrip('/')}/api",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as err:
        return err.code, err.read(), dict(err.headers)


class StudioClient:
    def __init__(self, url: str, token: str):
        self.url = url
        self.token = token
        self.counter = 0

    def call(
        self,
        op: str,
        *,
        project_id: str | None = None,
        expected: int | None = None,
        data: dict | None = None,
        expect_status: int = 200,
    ):
        payload: dict = {"op": op}
        if project_id is not None:
            payload["id"] = project_id
        if expected is not None:
            payload["expected"] = expected
        if project_id is not None and op not in (
            "load",
            "preview",
            "contextPreview",
            "methodCheck",
            "debateStatus",
            "export",
            "stepPreview",
            "topology",
        ):
            self.counter += 1
            payload["command"] = f"c01-{op}-{self.counter}"
        if data is not None:
            payload["data"] = data
        status, raw, headers = raw_post(self.url, payload, token=self.token)
        if status != expect_status:
            msg = raw.decode("utf-8", "replace")[:400]
            if has_credentials(msg):
                msg = "[redacted]"
            raise RuntimeError(f"op={op} expected HTTP {expect_status}, got {status}: {msg}")
        if "octet-stream" in headers.get("Content-Type", ""):
            return raw
        return json.loads(raw.decode("utf-8"))


def find_excerpt(source: dict, keyword: str, span: int = 220) -> tuple[int, int, str]:
    text = source["text"]
    idx = text.find(keyword)
    if idx < 0:
        idx = text.lower().find(keyword.lower())
    if idx < 0:
        raise AssertionError(f"Keyword {keyword!r} not found in source {source['title']}")
    start = idx
    end = min(len(text), idx + span)
    return start, end, text[start:end]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run C01 Public Domain engineering acceptance.")
    parser.add_argument(
        "--corpus",
        type=Path,
        default=Path(r"D:\ai\scriptorium-c01-public-domain"),
        help="Path to external C01 Public Domain corpus directory.",
    )
    args = parser.parse_args()
    corpus = args.corpus.resolve()
    manifest_file = corpus / "00 文献总目录" / "manifest.json"
    if not manifest_file.is_file():
        raise SystemExit(
            f"Corpus manifest missing at {manifest_file}.\n"
            r"Fetch first with: python scripts/fetch-c01-public-domain.py --confirm-network --out D:\ai\scriptorium-c01-public-domain"
        )

    cli = find_cli_binary()
    with tempfile.TemporaryDirectory(prefix="scriptorium-c01-accept-") as tmp:
        root = Path(tmp)
        home = root / "studio"
        home.mkdir()
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "apps.host.server",
                "--library",
                str(corpus),
                "--home",
                str(home),
                "--binary",
                str(cli),
                "--port",
                "0",
                "--no-browser",
            ],
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        try:
            url = ""
            deadline = time.monotonic() + 20.0
            while time.monotonic() < deadline:
                line = proc.stdout.readline() if proc.stdout else ""
                if not line:
                    if proc.poll() is not None:
                        err = proc.stderr.read() if proc.stderr else ""
                        raise RuntimeError(f"Studio Host exited early: {err[:400]}")
                    time.sleep(0.05)
                    continue
                if "Scriptorium Studio " in line:
                    url = line.split("Scriptorium Studio ", 1)[1].strip()
                    break
            if not url:
                raise RuntimeError("Did not receive Studio Host URL")
            html = urllib.request.urlopen(url, timeout=10).read().decode("utf-8", "replace")
            m = re.search(r'name="studio-session"\s+content="([^"]+)"', html)
            if not m:
                raise RuntimeError("Did not find CSRF token in Studio HTML")
            token = m.group(1)

            c = StudioClient(url, token)

            # 1. Bootstrap & import all 6 Public Domain witnesses via dual-hash library check
            boot = c.call("bootstrap")
            catalog = boot["catalog"]
            assert len(catalog) == 6, f"Expected 6 C01 witnesses, got {len(catalog)}"

            snap = c.call(
                "new",
                data={
                    "title": "C01 公版原典工程验收：马克思实践、方法与商品拜物教",
                    "question": "基于公版德/英原典核验：1844 异化劳动、1845 实践论（1845 vs 1888）、1857 政治经济学方法与 1867 商品拜物教之间的概念演进与异文边界。",
                },
            )
            pid = snap["run"]["id"]
            rev = snap["run"]["revision"]

            for entry in catalog:
                snap = c.call(
                    "library",
                    project_id=pid,
                    expected=rev,
                    data={"doc": entry["id"]},
                )
                rev = snap["run"]["revision"]

            sources = snap["sources"]
            assert len(sources) == 6
            for s in sources:
                assert len(s["hash"]) == 64 and s["catalog"]
                ident = source_id.identity_card(s)
                assert ident["work"]["id"].startswith("W-")
                assert ident["expression"]["id"].startswith("X-")
                assert ident["witness"]["id"].startswith("T-")
                assert ident["artifact"]["id"].startswith("A-")

            by_title = lambda needle: next(s for s in sources if needle in s["title"])
            s_1844 = by_title("1844")
            s_1845 = by_title("1845 Notizbuch")
            s_1888 = by_title("1888 Engels")
            s_1845_en = by_title("Theses on Feuerbach (EN)")
            s_1857 = by_title("1857")
            s_1867 = by_title("Fetishism")

            # 2. FTS5 search across real German & English Marx corpus
            search_counts = {}
            for phrase in ("entfremdete Arbeit", "Praxis", "THE METHOD OF POLITICAL ECONOMY", "Fetishism"):
                snap = c.call("search", project_id=pid, expected=rev, data={"phrase": phrase})
                rev = snap["run"]["revision"]
                last_search = snap["work"]["searches"][-1]
                search_counts[phrase] = last_search["total"]
                assert last_search["total"] >= 1, f"FTS5 returned 0 hits for {phrase!r}"

            # 3. Verbatim Unicode evidence extraction across all 4 C01 works
            quotes_spec = [
                (s_1844, "Die entfremdete Arbeit"),
                (s_1845, "Der Hauptmangel alles bisherigen Materialismus"),
                (s_1888, "Der Hauptmangel alles bisherigen Materialismus"),
                (s_1845_en, "The main deficiency"),
                (s_1857, "THE METHOD OF POLITICAL ECONOMY"),
                (s_1867, "The Fetishism of Commodities"),
            ]
            ev_ids: list[str] = []
            for src, kw in quotes_spec:
                start, end, excerpt = find_excerpt(src, kw, span=220)
                snap = c.call(
                    "quote",
                    project_id=pid,
                    expected=rev,
                    data={"source": src["id"], "start": start, "end": end, "quote": excerpt},
                )
                rev = snap["run"]["revision"]
                ev_ids.append(snap["evidence"][-1]["id"])
            ev_1844, ev_1845, ev_1888, ev_1845_en, ev_1857, ev_1867 = ev_ids

            # 4. Real 1845 vs 1888 German Thesen über Feuerbach LCS collation via `round`
            snap = c.call("round", project_id=pid, expected=rev)
            rev = snap["run"]["revision"]
            # Also explicitly verify thesis-1 1845 vs 1888 textual delta
            _, _, t1_1845 = find_excerpt(s_1845, "Der Hauptmangel alles bisherigen Materialismus", 320)
            _, _, t1_1888 = find_excerpt(s_1888, "Der Hauptmangel alles bisherigen Materialismus", 320)
            assert t1_1845 != t1_1888, "1845 and 1888 German witnesses should contain real editorial variants"
            collation_msgs = [m["text"] for m in snap["work"]["discussion"] if m.get("role") == "校勘"]

            # 5. Bind verified Crossref CSL-JSON bibliography & export BibTeX / RIS
            csl_records = json.dumps(
                [
                    {
                        "id": "marx_fetishism_ref",
                        "type": "chapter",
                        "title": "The Fetishism of the Commodity and Its Secret",
                        "author": [{"family": "Marx", "given": "Karl"}],
                        "DOI": "10.4324/9781315094151-38",
                        "URL": "https://doi.org/10.4324/9781315094151-38",
                        "container-title": "Social Theory",
                        "issued": {"date-parts": [[2007]]},
                    }
                ],
                ensure_ascii=False,
            )
            snap = c.call(
                "bibImport",
                project_id=pid,
                expected=rev,
                data={"text": csl_records, "library": "Crossref-Verified"},
            )
            rev = snap["run"]["revision"]
            bib_id = snap["work"]["bibliography"][0]["id"]
            snap = c.call(
                "bibBind",
                project_id=pid,
                expected=rev,
                data={"source": s_1867["id"], "id": bib_id},
            )
            rev = snap["run"]["revision"]
            bib_text = c.call("export", project_id=pid, expected=rev, data={"format": "bibtex"}).decode("utf-8")
            ris_text = c.call("export", project_id=pid, expected=rev, data={"format": "ris"}).decode("utf-8")
            assert "10.4324/9781315094151-38" in bib_text
            assert "10.4324/9781315094151-38" in ris_text

            # 6. MethodSpec check & Evidence-aware Context Compiler preview
            m_base = c.call(
                "methodCheck",
                project_id=pid,
                expected=rev,
                data={"refs": ev_ids, "methodId": "baseline"},
            )
            assert m_base["allowed"] is True
            m_exp = c.call(
                "methodCheck",
                project_id=pid,
                expected=rev,
                data={"refs": ev_ids, "methodId": "M01"},
            )
            assert m_exp["validated"] is False and m_exp["experimentalWarning"]
            ctx = c.call(
                "contextPreview",
                project_id=pid,
                expected=rev,
                data={
                    "role": "主研",
                    "refs": [ev_1844, ev_1845, ev_1888, ev_1867],
                    "brief": "对比 1844 异化劳动、1845/1888 提纲异文与 1867 商品拜物教",
                    "methodId": "baseline",
                },
            )
            assert ctx["cacheKey"] and ctx["omitted"] == []

            # 7. 11-action dialectic: competing claims + open challenge blocks approve
            snap = c.call(
                "debateAction",
                project_id=pid,
                expected=rev,
                data={
                    "action": "propose",
                    "actor": "研读员A",
                    "via": "本地规则",
                    "text": "连续性假说：1844 异化劳动与 1867 商品拜物教在社会关系颠倒结构上存在连续性。",
                    "refs": [ev_1844, ev_1867],
                },
            )
            rev = snap["run"]["revision"]
            claim_a = snap["claims"][0]["id"]

            snap = c.call(
                "debateAction",
                project_id=pid,
                expected=rev,
                data={
                    "action": "propose",
                    "actor": "研读员B",
                    "via": "本地规则",
                    "text": "断裂与转向假说：1845 实践论与 1857 方法论标志了从本质异化批判向社会形式分析的转型。",
                    "refs": [ev_1845, ev_1888, ev_1845_en, ev_1857],
                },
            )
            rev = snap["run"]["revision"]
            claim_b = snap["claims"][1]["id"]

            snap = c.call(
                "debateAction",
                project_id=pid,
                expected=rev,
                data={
                    "action": "challenge",
                    "actor": "审稿人",
                    "via": "本地规则",
                    "claimId": claim_a,
                    "refs": [ev_1857],
                    "text": "请区分 1844 年哲学手稿中的类本质设定与 1867 年资本论中的价值形式分析，避免直接等同。",
                },
            )
            rev = snap["run"]["revision"]
            challenge_id = snap["work"]["debateEvents"][-1]["id"]

            snap = c.call(
                "debateAction",
                project_id=pid,
                expected=rev,
                data={
                    "action": "request_evidence",
                    "actor": "审稿人",
                    "via": "本地规则",
                    "claimId": claim_a,
                    "refs": [ev_1888],
                    "text": "需补充 1845 稿本与 1888 恩格斯编辑本关于“感性活动/实践”的逐字异文依据。",
                },
            )
            rev = snap["run"]["revision"]

            snap = c.call(
                "debateAction",
                project_id=pid,
                expected=rev,
                data={
                    "action": "revise",
                    "actor": "研读员A",
                    "via": "本地规则",
                    "claimId": claim_a,
                    "refs": [ev_1844, ev_1867],
                    "reason": "收窄命题范围，保留方法论差异",
                    "text": "限定性连续假说：1844 异化劳动与 1867 商品拜物教在“社会关系物化呈现”层面上具结构可比性，但分析范式不同。",
                },
            )
            rev = snap["run"]["revision"]

            snap = c.call(
                "debateAction",
                project_id=pid,
                expected=rev,
                data={
                    "action": "distinguish",
                    "actor": "研读员A",
                    "via": "本地规则",
                    "claimId": claim_a,
                    "challengeId": challenge_id,
                    "refs": [ev_1857],
                    "text": "已区分“结构可比性”与“理论范式同一性”，保留两者张力。",
                },
            )
            rev = snap["run"]["revision"]

            # Mark both claims resolved with explicit human notes for release gate
            snap = c.call(
                "respond",
                project_id=pid,
                expected=rev,
                data={
                    "id": claim_a,
                    "objection": "已通过 distinguish 区分结构可比性与范式同一性。",
                    "reply": "经核对 1844 德文与 1867/1887 英译公版原典，已收窄为限定性连续假说。",
                },
            )
            rev = snap["run"]["revision"]
            snap = c.call(
                "respond",
                project_id=pid,
                expected=rev,
                data={
                    "id": claim_b,
                    "objection": "需注明 1845 与 1888 两版德文存在编辑改动。",
                    "reply": "已同时绑定 1845 笔记稿与 1888 恩格斯发表稿及 1857 导言英译本，保留编辑史说明。",
                },
            )
            rev = snap["run"]["revision"]

            # 8. Figure IR v2 (argument_graph + version_timeline) + SHA-256 review
            fig_statuses = []
            for ftype, caption in (
                ("argument_graph", "C01 公版原典主张与证据关系图"),
                ("version_timeline", "C01 1844–1888 见证与修订时间轴"),
            ):
                snap = c.call(
                    "figureIrCreate",
                    project_id=pid,
                    expected=rev,
                    data={
                        "type": ftype,
                        "caption": caption,
                        "alt": caption,
                    },
                )
                rev = snap["run"]["revision"]
                fig = snap["work"]["figureIrs"][-1]
                svg_bytes = c.call(
                    "export",
                    project_id=pid,
                    expected=rev,
                    data={"format": "figureIrSvg", "figure": fig["id"]},
                )
                figure_ir.sanitize_svg(svg_bytes.decode("utf-8"))
                snap = c.call(
                    "figureIrReview",
                    project_id=pid,
                    expected=rev,
                    data={
                        "figure": fig["id"],
                        "hash": sha256_hex(svg_bytes),
                        "name": "工程验收脚本",
                        "note": "SVG 安全与哈希一致核验通过（非人工美学审校）",
                    },
                )
                rev = snap["run"]["revision"]
                fig_statuses.append(snap["work"]["figureIrs"][-1]["status"])
                tikz_bytes = c.call(
                    "export",
                    project_id=pid,
                    expected=rev,
                    data={"format": "figureIrTikz", "figure": fig["id"]},
                )
                figure_ir.validate_tikz_allowlist(tikz_bytes.decode("utf-8"))

            # 9. Formal argument + Lean 4.19.0 verification
            snap = c.call(
                "formalize",
                project_id=pid,
                expected=rev,
                data={
                    "claim": claim_a,
                    "premises": "P -> Q\nQ -> R\nP",
                    "conclusion": "R",
                    "mapping": {
                        "P": "商品生产采取私人独立劳动社会化交换形式",
                        "Q": "生产者间的社会关系以物与物的关系呈现",
                        "R": "在受限结构模型下出现商品拜物教表象命题",
                    },
                    "confirmed": True,
                    "reviewer": "工程验收脚本",
                    "note": "仅验证命题推导有效性，不认证历史解释真伪",
                },
            )
            rev = snap["run"]["revision"]
            lean_status = snap["work"]["proofs"][-1]["status"]
            assert lean_status in ("verified", "unavailable"), f"Unexpected lean status: {lean_status}"

            # 10. Sandboxed Research Notebook computation over the real C01 snapshot
            nb_code = (
                "total_chars = sum(s['charCount'] for s in SNAPSHOT['sources'])\n"
                "RESULT = {\n"
                "    'sourceCount': len(SNAPSHOT['sources']),\n"
                "    'totalChars': total_chars,\n"
                "    'evidenceCount': len(SNAPSHOT['evidence']),\n"
                "    'matchedCount': sum(1 for e in SNAPSHOT['evidence'] if e['matched']),\n"
                "    'claimCount': len(SNAPSHOT['claims']),\n"
                "}\n"
            )
            snap = c.call(
                "notebookCreate",
                project_id=pid,
                expected=rev,
                data={"title": "C01 公版语料与引文覆盖统计", "code": nb_code},
            )
            rev = snap["run"]["revision"]
            cell = snap["work"]["notebookCells"][-1]
            snap = c.call(
                "notebookApprove",
                project_id=pid,
                expected=rev,
                data={
                    "id": cell["id"],
                    "codeHash": cell["codeHash"],
                    "reviewer": "工程验收脚本",
                    "note": "纯快照统计代码，无 import / IO / 副作用",
                },
            )
            rev = snap["run"]["revision"]
            snap = c.call(
                "notebookRun",
                project_id=pid,
                expected=rev,
                data={"id": cell["id"]},
            )
            rev = snap["run"]["revision"]
            nb_result = snap["work"]["notebookCells"][-1]["lastRun"]["result"]
            assert nb_result["sourceCount"] == 6 and nb_result["evidenceCount"] == 6
            assert nb_result["totalChars"] > 140_000

            # 11. Bilingual draft + 4-review gate + Typst/DOCX/LaTeX/Bundle + non-destructive restore
            cites = " ".join(f"[[{eid}]]" for eid in ev_ids)
            zh_draft = (
                "【工程验收草稿 · 公版德/英原典 · 非正式学术定稿】\n\n"
                "本草稿基于 6 份公版见证进行引文回查与异文比对："
                f"《1844 年手稿》{ev_1844}、1845 笔记稿与 1888 恩格斯发表稿《关于费尔巴哈的提纲》"
                f"{ev_1845} / {ev_1888} / {ev_1845_en}、1857 年《导言》英译本 {ev_1857} 以及 "
                f"1867/1887 年《资本论》卷一第一章第四节 {ev_1867}。\n\n"
                f"完整引文集合：{cites}。"
            )
            en_draft = (
                "[ENGINEERING ACCEPTANCE DRAFT — PUBLIC DOMAIN DE/EN WITNESSES — NOT PEER REVIEWED]\n\n"
                "This draft verifies exact Unicode citation anchors across six Public Domain Marx "
                f"witnesses (1844 alienation, 1845 vs 1888 Feuerbach Theses, 1857 Introduction, "
                f"and 1867/1887 Capital Vol. I Ch. 1 Sec. 4): {cites}."
            )
            snap = c.call(
                "draft",
                project_id=pid,
                expected=rev,
                data={"lang": "zh", "title": "C01 公版原典工程验收稿（中文）", "text": zh_draft},
            )
            rev = snap["run"]["revision"]
            snap = c.call(
                "draft",
                project_id=pid,
                expected=rev,
                data={"lang": "en", "title": "C01 Public-Domain Engineering Draft (EN)", "text": en_draft},
            )
            rev = snap["run"]["revision"]

            from synthetic_assessments import exercise_support_gate

            snap = exercise_support_gate(c, snap)
            rev = snap["run"]["revision"]
            # 3/4 reviews must block approve
            for area in ("文献", "方法", "论证"):
                snap = c.call(
                    "review",
                    project_id=pid,
                    expected=rev,
                    data={"area": area, "name": "工程验收", "note": "工程门禁测试记录"},
                )
                rev = snap["run"]["revision"]
            c.call(
                "approve",
                project_id=pid,
                expected=rev,
                data={"name": "工程验收"},
                expect_status=400,
            )

            snap = c.call(
                "review",
                project_id=pid,
                expected=rev,
                data={"area": "语言", "name": "工程验收", "note": "工程门禁测试记录"},
            )
            rev = snap["run"]["revision"]
            snap = c.call(
                "approve",
                project_id=pid,
                expected=rev,
                data={"name": "工程验收"},
            )
            rev = snap["run"]["revision"]
            assert snap["work"]["approved"] is not None

            # Exports: Typst PDF, DOCX, LaTeX, ZIP bundle
            export_sizes = {}
            for lang in ("zh", "en"):
                for fmt in ("pdf", "docx", "tex"):
                    blob = c.call(
                        "export",
                        project_id=pid,
                        expected=rev,
                        data={"format": fmt, "lang": lang, "style": "gbt7714"},
                    )
                    assert len(blob) > 200, f"Export {lang}/{fmt} unexpectedly small"
                    export_sizes[f"{lang}_{fmt}"] = len(blob)

            bundle_bytes = c.call("export", project_id=pid, expected=rev, data={"format": "zip"})
            with zipfile.ZipFile(io.BytesIO(bundle_bytes)) as zf:
                names = set(zf.namelist())
                assert "manifest.json" in names
            export_sizes["bundle_zip"] = len(bundle_bytes)

            # Non-destructive restore to prior revision clears approved while retaining history
            restore_rev = rev - 1
            snap = c.call(
                "restore",
                project_id=pid,
                expected=rev,
                data={"revision": restore_rev},
            )
            rev = snap["run"]["revision"]
            assert snap["work"]["approved"] is None
            assert len(snap["work"]["notebookCells"]) == 1

            summary = {
                "scope": "c01_public_domain_engineering_acceptance_not_human_peer_review",
                "corpusDir": str(corpus),
                "witnessCount": len(sources),
                "totalCorpusChars": nb_result["totalChars"],
                "fts5SearchHits": search_counts,
                "collation1845Vs1888Detected": bool(collation_msgs),
                "bibtexAndRisContainCrossrefDoi": True,
                "methodCheck": {
                    "baselineAllowed": m_base["allowed"],
                    "experimentalValidated": m_exp["validated"],
                },
                "contextCacheKey": ctx["cacheKey"][:16],
                "debateEventCount": len(snap["work"]["debateEvents"]),
                "figureIrStatuses": fig_statuses,
                "leanCheck": lean_status,
                "notebookResult": nb_result,
                "fourReviewGateBlockedAtThree": True,
                "exports": export_sizes,
                "nonDestructiveRestoreClearedApproval": True,
            }
            rendered = json.dumps(summary, ensure_ascii=False, indent=2)
            assert not has_credentials(rendered), "Unexpected credential-like token in output"
            print(rendered)
            return 0
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
