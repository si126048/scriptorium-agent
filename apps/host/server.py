"""Loopback-only Studio bridge. Launch with python -m apps.host.server."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

from . import (
    agent_runner,
    artifacts,
    assessments,
    bibliography,
    chapters,
    connectors,
    demo,
    dialectic,
    figure_ir,
    figures,
    notebook,
    obsidian,
    proofs,
    providers,
    readings,
    schedule,
    search,
    swarm,
    topology,
)
from . import domain as dom
from . import publishing as pub

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "apps/studio/dist"
_ENV_ALLOWLIST = frozenset(env for _, _, env in providers.CATALOG.values() if env)


def _read_local_env(home: Path) -> dict[str, str]:
    path = home / ".env.local"
    if not path.is_file():
        return {}
    out: dict[str, str] = {}
    try:
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key, value = key.strip(), value.strip()
            if key in _ENV_ALLOWLIST and value:
                out[key] = value
    except OSError:
        return {}
    return out


def _load_local_env(home: Path) -> None:
    for key, value in _read_local_env(home).items():
        os.environ.setdefault(key, value)


def _write_local_env(home: Path, values: dict[str, str]) -> None:
    home.mkdir(parents=True, exist_ok=True)
    target = home / ".env.local"
    tmp = home / ".env.local.tmp"
    lines = ["# Scriptorium local provider credentials (never exported or committed)"]
    for key in sorted(values):
        if key in _ENV_ALLOWLIST and values[key]:
            lines.append(f"{key}={values[key]}")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tmp.replace(target)
    try:
        os.chmod(target, 0o600)
    except OSError:
        pass
NAMES = {
    "setPolicy": "切换治理与预算模式",
    "configureQuick": "一键配置蜂群模型",
    "thesesDemo": "创建《提纲》离线案例",
    "demoFeedback": "记录公测反馈",
    "swarmStart": "启动并发研究蜂群",
    "swarmSteer": "发送蜂群实时纠偏",
    "swarmContinue": "推进蜂群下一阶段",
    "swarmCancel": "终止蜂群任务",
    "swarmRewrite": "单节局部重写",
    "swarmFork": "候选稿另存为项目",
    "swarmCheckpoint": "保存蜂群阶段断点",
    "swarmComplete": "蜂群完成并合成初稿",
    "swarmFailed": "蜂群运行异常",
    "researchLog": "补记研究日志",
    "supportPropose": "提出证据支持判定",
    "supportReview": "独立复核证据关系",
    "supportRespond": "记录反证回应",
    "readingSave": "保存竞争解释研读卡",
    "readingSearch": "按反证缺口检索本地馆藏",
    "readingExtract": "复核并摘录补证候选",
    "paperOutline": "同步章节目录",
    "paperTerms": "更新论文术语",
    "chapterSave": "保存章节修订",
    "chapterPlan": "安排章节任务",
    "chapterReview": "登记独立审稿",
    "paperAssemble": "合成全文草稿",
    "formalize": "记录形式化推理",
    "proofRetry": "重新运行 Lean",
    "noteImport": "导入笔记提案",
    "noteDecision": "审阅笔记提案",
    "bibApply": "同步外部书目",
    "bibImport": "导入书目",
    "bibResolve": "处理书目冲突",
    "bibBind": "绑定文献书目",
    "probe": "模型连通性检查",
    "link": "建立主张关系",
    "unlink": "移除主张关系",
    "plot": "计算术语频次",
    "plotReview": "审查科研图形",
    "search": "全文检索",
    "locate": "回查检索结果",
    "extract": "摘录检索结果",
    "remember": "保存研究记忆",
    "resolveMemory": "记录记忆处理结果",
    "plan": "安排研究任务",
    "decide": "审阅任务结果",
    "stop": "结束任务队列",
    "proposal": "从讨论采纳主张",
    "new": "新建项目",
    "pilot": "导入双稿示例",
    "libraryQuote": "核验并摘录馆藏段落",
    "library": "加入馆藏",
    "freeze": "保留已核对的历史快照",
    "upload": "导入个人文献",
    "question": "修订研究问题",
    "quote": "摘录证据",
    "revoke": "撤销引文",
    "claim": "提出主张",
    "revise": "修订主张",
    "respond": "记录异议与回应",
    "draft": "保存文稿",
    "round": "本地对读",
    "comment": "记录手记",
    "review": "提交分项审查",
    "approve": "人工批准定稿",
    "configure": "保存模型配置",
    "reserve": "预留模型调用",
    "returned": "记录模型回答",
    "failed": "调用异常，请核对费用",
    "settle": "人工对账",
    "pause": "暂停研究",
    "resume": "继续研究",
    "restore": "恢复历史内容",
}


class Conflict(ValueError):
    pass


class Workspace:
    def __init__(self, library, home, binary):
        self.library = Path(library).resolve()
        self.home = Path(home).resolve()
        self.db = self.home / "studio.sqlite3"
        dom.require(not self.db.is_relative_to(self.library), "项目目录不能设在资料库内")
        self.db.parent.mkdir(parents=True, exist_ok=True)
        _load_local_env(self.home)
        self.binary = Path(binary).resolve(strict=True)
        self.lock = threading.RLock()
        self.busy = set()
        self.pending_books = {}
        self.swarm = swarm.SwarmManager(self)
        self.demo_path = (
            Path(sys.executable).resolve().parent / "theses-demo.json"
            if getattr(sys, "frozen", False) else ROOT / "output" / "theses-demo.json"
        )

    def sql(self, op, **params):
        payload = pub.encoded(dict(op=op, **params))
        dom.require(len(payload) < 120 << 20, "项目过大，请另建项目")
        reply = subprocess.run(
            [self.binary, "workspace", self.db],
            input=payload,
            capture_output=True,
            check=False,
            timeout=40,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if reply.returncode:
            raise RuntimeError("workspace unavailable")
        return json.loads(reply.stdout)

    def read(self, id, rev=None):
        p = self.sql("read", id=id, rev=rev)
        dom.require(p is not None, "找不到项目或版本")
        p.setdefault("titles", {"zh": "", "en": ""})
        dom.check_library(p, self.library)
        # Older workspaces may carry an approval predating the debate checks.
        if p.get("approved"):
            try:
                dom.check_release(p)
            except ValueError:
                dom.invalidate(p)
        return p

    def save(self, p, kind, key):
        if p.get("approved") and p["approved"].get("fingerprint") != assessments.release_key(p):
            dom.invalidate(p)
        result = self.sql("write", id=p["id"], command=key, kind=kind, state=p, expected=p["rev"])
        if "conflict" in result:
            raise Conflict("项目版本已变化，请刷新后重试")
        if "duplicate" in result:
            raise Conflict("命令已处理，请刷新")
        p["rev"] = result["rev"]

    def snapshot(self, p):
        unknown = any(c["cost"] is None for c in p["calls"])
        history = self.sql("history", id=p["id"])
        return {
            "schemaVersion": 1,
            "mode": "runtime",
            "project": {"id": p["id"], "name": p["title"], "question": p["question"]},
            "sources": [
                {
                    "id": s["id"],
                    "projectId": p["id"],
                    "title": s["title"],
                    "edition": s["edition"],
                    "language": s.get("lang", ""),
                    "locator": s.get("author") or "本地快照",
                    "text": s["text"],
                    "revision": 1,
                    "printedPage": (
                        s["printedPages"][0]["label"]
                        if len(s.get("printedPages") or []) == 1
                        else (
                            f"{s['printedPages'][0]['label']}–{s['printedPages'][-1]['label']}"
                            if s.get("printedPages")
                            else None
                        )
                    ),
                    "filePage": 1 if s.get("pages") else None,
                    "pageCount": len(s.get("pages") or []),
                    "hasPdfArtifact": (
                        s.get("format") != "tei-xml"
                        and bool(s.get("pages"))
                        and artifacts.has_pdf(self.home, s.get("original", ""))
                    ),
                    "review": "approved" if p["approved"] else "pending",
                    "hash": s["hash"],
                    "offset": s.get("offset", 0),
                    "catalog": s.get("catalog"),
                }
                for s in p["sources"]
            ],
            "evidence": [
                {
                    "id": e["id"],
                    "sourceId": e["source"],
                    "sourceRevision": 1,
                    "start": e["start"],
                    "end": e["end"],
                    "quote": e["quote"],
                    "status": "matched" if dom.current(p, e) else "stale",
                    "line": e["line"],
                    "page": e["page"],
                    "printedPage": e.get("printedPage"),
                }
                for e in p["evidence"]
            ],
            "claims": [
                {
                    "id": c["id"],
                    "text": c["text"],
                    "evidenceIds": c["refs"],
                    "objection": c["objection"] or None,
                    "reply": c["reply"],
                    "author": c["author"],
                    "state": c["state"],
                    "status": "stale"
                    if c["state"] == "stale"
                    else "approved"
                    if p["approved"]
                    else "pending",
                }
                for c in p["claims"]
            ],
            "run": {
                "id": p["id"],
                "revision": p["rev"],
                "phase": "InFlight" if p["id"] in self.busy else p["phase"],
                "spentMicros": None if unknown else sum(c["cost"] for c in p["calls"]),
                "currency": p["currency"],
                "budgetMicros": p["budget"],
                "pending": next((c["id"] for c in p["calls"] if c["cost"] is None), None),
            },
            "events": [
                {
                    "revision": e["rev"],
                    "kind": e["kind"],
                    "label": NAMES.get(e["kind"], e["kind"]),
                    "time": e["time"],
                }
                for e in reversed(history)
            ],
            "work": {
                "demo": p.get("demo"),
                "swarms": p.get("swarms", []),
                "lexicon": p.get("lexicon", []),
                "governanceMode": p.get("governanceMode", "strict"),
                "budgetPolicy": p.get("budgetPolicy", "hard"),
                "proofs": [
                    {**item, "status": proofs.status(p, item)} for item in p.get("proofs", [])
                ],
                "openChallengeIds": [e["id"] for e in dom.open_challenges(p)],
                "debateEvents": p.get("debateEvents", []),
                "branches": p.get("branches", []),
                "divergences": p.get("divergences", []),
                "figureIrs": [
                    {**item, "status": figure_ir.status(p, item)}
                    for item in p.get("figureIrs", [])
                ],
                "notebookCells": p.get("notebookCells", []),
                "noteProposals": p.get("noteProposals", []),
                "annotations": p.get("annotations", {}),
                "bibliography": p.get("bibliography", []),
                "bibHistory": p.get("bibHistory", [])[-10:],
                "bibConflicts": p.get("bibConflicts", {}),
                "bibBindings": {
                    s["id"]: s["bibliography"] for s in p["sources"] if s.get("bibliography")
                },
                "roleProfiles": {role: providers.profile(p, role) for role in p["roles"]},
                "figures": [
                    {**fig, "status": figures.status(p, fig)} for fig in p.get("figures", [])
                ],
                "readingCards": readings.snapshot(p),
                "readingSearches": p.get("readingSearches", []),
                "researchLog": p.get("researchLog", []),
                "support": assessments.report(p),
                "paper": chapters.snapshot(p),
                "progress": schedule.progress(p),
                "queue": p.get("queue"),
                "searches": p.get("searches", [])[-30:],
                "accesses": p.get("accesses", [])[-100:],
                "completedQueues": chapters.annotate_completed_queues(p),
                "alerts": [
                    {
                        "id": s["id"],
                        "title": s["title"],
                        "edition": s["edition"],
                        "reason": s["warning"],
                        "hash": s["hash"],
                    }
                    for s in p["sources"]
                    if s.get("warning")
                ],
            }
            | {
                k: p[k]
                for k in (
                    "discussion",
                    "drafts",
                    "titles",
                    "reviews",
                    "approved",
                    "calls",
                    "profiles",
                    "roles",
                    "method",
                )
            },
        }

    def bootstrap(self):
        keys = ("id", "title", "author", "lang", "edition", "topic", "status")
        try:
            entries = [{k: v.get(k) for k in keys} for v in dom.catalog(self.library)]
        except (OSError, ValueError):
            entries = []
        return {
            "projects": self.sql("list"),
            "demoAvailable": self.demo_path.is_file(),
            "catalog": entries,
            "providers": providers.available(),
            "roles": list(providers.ROLES),
            "swarmPresets": swarm.public_presets(),
            "misakaAvailable": agent_runner.misaka_available(),
        }

    def fetch_books(self, q):
        with self.lock:
            p = self.read(q["id"])
            if p["rev"] != q["expected"]:
                raise Conflict("项目已改变，请刷新以查看最新版本")
        batch = connectors.fetch(q["data"], p.get("bibCursors", {}))
        key = dom.uid()
        with self.lock:
            if self.read(p["id"])["rev"] != p["rev"]:
                raise Conflict("读取期间项目已改变，请重新查询")
            self.pending_books[p["id"]] = (key, p["rev"], monotonic() + 600, batch)
        return {**batch, "token": key}

    def save_api_key(self, d: dict):
        provider = str(d.get("provider") or "")
        dom.require(provider in providers.CATALOG, "未知供应商")
        env_name = providers.CATALOG[provider][2]
        dom.require(bool(env_name), "本地模型无需配置密钥")
        current = _read_local_env(self.home)
        if d.get("clear") is True:
            current.pop(env_name, None)
            _write_local_env(self.home, current)
            os.environ.pop(env_name, None)
            return {
                "ok": True,
                "provider": provider,
                "env": env_name,
                "configured": False,
                "providers": providers.available(),
            }
        raw_key = str(d.get("apiKey") or "").strip()
        dom.require(
            8 <= len(raw_key) <= 512
            and not any(ch in raw_key for ch in ("\n", "\r", "\x00")),
            "密钥长度须在 8–512 字符之间且不含换行符",
        )
        current[env_name] = raw_key
        _write_local_env(self.home, current)
        os.environ[env_name] = raw_key
        return {
            "ok": True,
            "provider": provider,
            "env": env_name,
            "configured": True,
            "providers": providers.available(),
        }

    def dispatch(self, q):
        if q["op"] == "saveApiKey":
            with self.lock:
                return self.save_api_key(q.get("data", {}))
        if q["op"] == "bibFetch":
            return self.fetch_books(q)
        if q["op"] == "swarmPresets":
            return {"presets": swarm.public_presets(), "misakaAvailable": agent_runner.misaka_available()}
        if q["op"] == "swarmStart":
            return {"run": self.swarm.start(q["id"], q.get("data", {}))}
        if q["op"] == "swarmStatus":
            d = q.get("data", {})
            return {"run": self.swarm.get_status(q["id"], d.get("runId"))}
        if q["op"] == "swarmSteer":
            d = q.get("data", {})
            return {"run": self.swarm.steer(q["id"], d["runId"], d.get("message", ""))}
        if q["op"] == "swarmContinue":
            d = q.get("data", {})
            return {"run": self.swarm.continue_run(q["id"], d["runId"], d.get("instruction", ""))}
        if q["op"] == "swarmCancel":
            d = q.get("data", {})
            return {"run": self.swarm.cancel(q["id"], d["runId"])}
        if q["op"] == "swarmRewrite":
            return self.swarm.rewrite_section(q["id"], q.get("data", {}))
        with self.lock:
            op = q["op"]
            if op == "bootstrap":
                return self.bootstrap()
            if op == "load":
                return self.snapshot(self.read(q["id"]))
            d = q.get("data", {})
            if op == "thesesDemo":
                p = demo.load(self.demo_path)
                self.save(p, op, dom.uid())
                return self.snapshot(p)
            if op in ("new", "pilot"):
                p = dom.pilot(self.library) if op == "pilot" else dom.new_project(d)
                self.save(p, op, dom.uid())
                return self.snapshot(p)
            p = self.read(q["id"])
            if op not in (
                "preview",
                "contextPreview",
                "methodCheck",
                "debateStatus",
                "export",
                "libraryPassages",
                "suggestPlan",
                "stepPreview",
                "topology",
            ):
                key = dom.field(q, "command", 120)
                fingerprint = dom.digest(json.dumps(q, sort_keys=True, ensure_ascii=False))
                if p["rev"] != q["expected"]:
                    old = self.sql("receipt", id=p["id"], command=key)
                    if old and old[1] == fingerprint:
                        return dict(self.snapshot(p), duplicate=True)
                p["_request"] = fingerprint
            if p["rev"] != q["expected"]:
                raise Conflict("项目已改变，请刷新以查看最新版本")
            if op in ("preview", "invoke", "plan", "step", "stepPreview") and (
                d.get("cardId") or d.get("methodId") == "M07"
            ):
                raise ValueError("M07 研读卡仅供本地 methodCheck 与 contextPreview，不能用于模型调用")
            if op == "preview":
                return {
                    "text": providers.prompt(
                        p, d["role"], d["refs"], d.get("handoff"), d.get("brief", "")
                    )
                }
            if op == "contextPreview":
                from . import context_compiler

                role = d["role"]
                dom.require(role in providers.ROLES, "未知角色")
                pack = context_compiler.compile_context_pack(
                    p,
                    role,
                    providers.ROLES[role],
                    d["refs"],
                    handoff=d.get("handoff"),
                    brief=d.get("brief", ""),
                    max_tokens=int(d.get("maxTokens", 7500)),
                    permission_profile=str(d.get("permissionProfile", "local-only")),
                    method_id=d.get("methodId"),
                    card_id=d.get("cardId"),
                )
                return {**pack.metadata(), "text": pack.prompt_text}
            if op == "methodCheck":
                from . import methods

                return methods.evaluate_eligibility(
                    p, d.get("refs", []), method_id=d.get("methodId"), card_id=d.get("cardId")
                )
            if op == "debateStatus":
                return dialectic.status(p)
            if op == "export":
                return self.export(p, d)
            if op == "topology":
                before = self.read(p["id"], int(d["baseline"])) if d.get("baseline") else None
                return topology.analyze(p, d, before)
            if op == "libraryPassages":
                return search.library_passages(self.library, d)
            if op == "suggestPlan":
                return schedule.suggest(p, d)
            if op == "stepPreview":
                return schedule.prepare(p)
            dom.require(p["id"] not in self.busy, "当前调用尚未结束")
            if op == "swarmFork":
                return self.swarm.fork_candidate(p, dom.field(d, "runId", 120))
            if op in ("invoke", "step", "probe"):
                call, text = (
                    schedule.reserve(p, d)
                    if op == "step"
                    else providers.reserve(p, d, probe=op == "probe")
                )
                self.save(p, "probe" if op == "probe" else "reserve", key)
                self.busy.add(p["id"])
            else:
                candidates = None
                if op == "demoFeedback":
                    dom.require(p.get("demo"), "请在离线案例中提交反馈")
                    message = dom.field(d, "text", 2000)
                    dom.require(not dom.has_credentials(message), "请先移除敏感信息")
                    p["demo"]["feedback"] = message
                elif op == "researchLog":
                    assessments.log_entry(p, d)
                elif op in ("supportPropose", "supportReview", "supportRespond"):
                    assessments.mutate(p, op, d)
                elif op == "readingSave":
                    readings.save(p, d)
                elif op == "readingSearch":
                    candidates = readings.ranked_search(p, d, self.library)
                elif op == "readingExtract":
                    readings.extract(p, d, self.library)
                elif op == "paperOutline" or op in chapters.ACTIONS:
                    chapters.apply(p, op, d)
                elif op == "formalize":
                    proofs.create(p, d)
                elif op == "debateAction":
                    dialectic.record_action(p, d)
                elif op == "figureIrCreate":
                    figure_ir.create(p, d, self.sql("history", id=p["id"]))
                elif op == "figureIrReview":
                    figure_ir.review(p, d)
                elif op == "notebookCreate":
                    notebook.create_cell(p, d)
                elif op == "notebookApprove":
                    notebook.approve_cell(p, d)
                elif op == "notebookRun":
                    notebook.run_cell(p, d)
                elif op == "proofRetry":
                    proofs.retry(p, d)
                elif op == "noteImport":
                    obsidian.propose(p, d, self.read)
                elif op == "noteDecision":
                    obsidian.decide(p, d, self.library)
                elif op == "bibApply":
                    token, revision, expiry, batch = self.pending_books.get(
                        p["id"], (None, None, 0, None)
                    )
                    dom.require(
                        token == d["token"] and revision == p["rev"] and expiry > monotonic(),
                        "预览已失效，请重新读取",
                    )
                    connectors.apply(p, batch)
                elif op == "bibImport":
                    bibliography.merge(p, d)
                elif op == "bibResolve":
                    bibliography.resolve(p, d)
                elif op == "bibBind":
                    bibliography.bind(p, d)
                elif op in ("link", "unlink"):
                    topology.change(p, op, d)
                elif op == "plot":
                    figures.create(p, d)
                elif op == "plotReview":
                    figures.review(p, d)
                elif op == "search":
                    search.find(p, d, self.sql)
                elif op in ("locate", "extract"):
                    search.access(p, d, op)
                elif op == "remember":
                    schedule.remember(p, d)
                elif op == "resolveMemory":
                    schedule.resolve_memory(p, d)
                elif op == "plan":
                    schedule.create(p, d)
                elif op == "decide":
                    schedule.decide(p, d)
                elif op == "stop":
                    schedule.active(p)
                    schedule.close(p, "stopped")
                elif op == "proposal":
                    schedule.propose(p, d, self.library)
                elif op == "configure":
                    providers.configure(p, d)
                elif op == "configureQuick":
                    providers.configure_quick(p, d)
                elif op == "setPolicy":
                    gov = d.get("governanceMode")
                    bud = d.get("budgetPolicy")
                    if gov is not None:
                        dom.require(gov in ("autopilot", "strict"), "治理模式无效")
                        p["governanceMode"] = gov
                    if bud is not None:
                        dom.require(bud in ("soft", "hard"), "预算策略无效")
                        p["budgetPolicy"] = bud
                elif op == "settle":
                    call = dom.pick(p["calls"], d["id"])
                    dom.require(
                        call["cost"] is None and 0 <= int(d["cost"]) <= 10**13, "费用无效或已对账"
                    )
                    call.update(cost=int(d["cost"]), state="reconciled", previous=call["state"])
                elif op == "restore":
                    if p.get("queue"):
                        schedule.close(p, "stopped")
                    old = self.read(p["id"], int(d["revision"]))
                    if "paper" in old:
                        p["paper"] = old["paper"]
                    else:
                        p.pop("paper", None)
                    p["assessments"] = old.get("assessments", [])
                    p["readingCards"] = old.get("readingCards", [])
                    p["readingSearches"] = old.get("readingSearches", [])
                    p["memory"] = old.get("memory", [])
                    p["figures"] = old.get("figures", [])
                    p["figureIrs"] = old.get("figureIrs", [])
                    p["notebookCells"] = old.get("notebookCells", [])
                    p["debateEvents"] = old.get("debateEvents", [])
                    p["branches"] = old.get("branches", [])
                    p["divergences"] = old.get("divergences", [])
                    p["proofs"] = old.get("proofs", [])
                    p["relations"] = old.get("relations", [])
                    p["bibliography"] = old.get("bibliography", [])
                    p["bibConflicts"] = old.get("bibConflicts", {})
                    p["bibCursors"] = old.get("bibCursors", {})
                    p["bibHistory"] = old.get("bibHistory", [])
                    p["annotations"] = old.get("annotations", {})
                    p["noteProposals"] = old.get("noteProposals", [])
                    for name in (
                        "question",
                        "method",
                        "sources",
                        "evidence",
                        "claims",
                        "drafts",
                        "titles",
                        "discussion",
                    ):
                        p[name] = old[name]
                    dom.invalidate(p)
                else:
                    dom.mutate(p, op, d, self.library)
                    if op == "upload" and str(d.get("name", "")).lower().endswith(".pdf"):
                        import base64

                        artifacts.put_pdf(self.home, base64.b64decode(d["base64"], validate=True))
                self.save(p, op, key)
                self.pending_books.pop(p["id"], None)
                result = self.snapshot(p)
                if candidates is not None:
                    result["readingCandidates"] = candidates
                return result
        try:
            result = None
            started = monotonic()
            try:
                result = providers.invoke(call, text)
            except Exception:  # noqa: BLE001 - persist a failed reservation without exposing provider data
                call["state"] = "failed"
                call.setdefault("errorKind","provider_failure")
            call.update(elapsedMs=round((monotonic()-started)*1000),retryCount=0)
            with self.lock:
                if op == "step":
                    schedule.finish(p, call, result)
                elif op == "probe" and result is not None:
                    call["probeResult"] = "ok" if result["text"].strip() == "OK" else "unexpected"
                elif result is not None:
                    result["call"] = call["id"]
                    p["discussion"].append(result)
                self.save(p, call["state"], dom.uid())
        finally:
            with self.lock:
                self.busy.discard(p["id"])
        return self.snapshot(p)

    def export(self, p, d):
        if p.get("approved"):
            dom.check_release(p)
        elif d.get("formal"):
            raise ValueError("当前版本未获批准，只能导出草稿")
        fmt = d["format"]
        if fmt == "proof":
            return proofs.archive(p, d["id"])
        if fmt in ("plotPng", "plotSvg", "plotPdf", "plotZip"):
            return figures.export(p, d)
        if fmt == "pdfPage":
            src = dom.pick(p["sources"], d["source"])
            dom.require(not src.get("warning"), "稿本存在篡改警报，拒绝渲染")
            return artifacts.render_pdf_page_png(self.home, src["original"], int(d["page"]))
        if fmt in ("figureIrSvg", "figureIrTikz", "figureIrJson", "figureIrZip"):
            return figure_ir.export(p, d)
        if fmt in ("csl", "bibtex", "ris", "vault", "graphml"):
            from .exchange import exchange

            return exchange(p, fmt)
        if fmt in ("zip", "summary"):
            return pub.bundle(p, self.sql("history", id=p["id"]), fmt == "summary")
        if fmt == "svg":
            dom.require(p["claims"], "请先建立有证据的主张")
            return pub.svg(pub.graph(p))
        if fmt == "figure":
            return pub.encoded(pub.graph(p))
        dom.require(d["lang"] in ("zh", "en"), "语言无效")
        return pub.download(p, d["lang"], fmt, style=d.get("style", "default"))


class Bridge(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body, code=200, mime="application/json; charset=utf-8"):
        raw = body if isinstance(body, bytes) else pub.encoded(body)
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data: blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(raw)

    def local(self):
        return self.headers.get("Host") == self.server.address

    def do_GET(self):
        if not self.local():
            return self.send({}, 403)
        dist = getattr(self.server, "dist", DIST)
        name = urlsplit(self.path).path
        if name == "/":
            body = (
                (dist / "index.html")
                .read_text(encoding="utf-8")
                .replace(
                    "<head>", f'<head><meta name="studio-session" content="{self.server.token}">'
                )
            )
            return self.send(body.encode(), mime="text/html; charset=utf-8")
        path = (dist / name.lstrip("/")).resolve()
        if not path.is_relative_to((dist / "assets").resolve()) or not path.is_file():
            return self.send({}, 404)
        return self.send(
            path.read_bytes(),
            mime={".js": "text/javascript", ".css": "text/css"}.get(
                path.suffix, "application/octet-stream"
            ),
        )

    def _stream_swarm(self, req):
        run_id = dom.field(req, "runId", 120)
        after_seq = max(0, int(req.get("afterSeq") or 0))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        try:
            for item in self.server.workspace.swarm.broker.iter_events(run_id, after_seq=after_seq):
                if item is None:
                    self.wfile.write(b": heartbeat\n\n")
                else:
                    payload = json.dumps(item, ensure_ascii=False)
                    frame = f"id: {item['seq']}\nevent: {item['type']}\ndata: {payload}\n\n"
                    self.wfile.write(frame.encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass

    def do_POST(self):
        if (
            not self.local()
            or self.path not in ("/api", "/api/swarm/stream")
            or self.headers.get("Origin") != "http://" + self.server.address
            or not secrets.compare_digest(self.headers.get("X-Studio", ""), self.server.token)
        ):
            return self.send({}, 403)
        if self.path == "/api/swarm/stream":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                dom.require(0 < length <= 65536, "请求超出限制")
                req = json.loads(self.rfile.read(length))
            except (ValueError, KeyError, TypeError):
                return self.send({"error": "无效的流订阅参数"}, 400)
            return self._stream_swarm(req)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            dom.require(0 < length <= 24 << 20, "请求超出限制")
            req = json.loads(self.rfile.read(length))
            result = self.server.workspace.dispatch(req)
        except Conflict as e:
            return self.send({"error": str(e)}, 409)
        except (ValueError, KeyError, TypeError, IndexError, OSError) as e:
            return self.send(
                {"error": str(e) if type(e) is ValueError else "文件或参数不正确，请检查后重试"},
                400,
            )
        except Exception:  # noqa: BLE001 - keep internal errors out of the browser
            return self.send({"error": "无法完成操作，请检查运行时和本地依赖"}, 500)
        self.send(
            result,
            mime="application/octet-stream"
            if isinstance(result, bytes)
            else "application/json; charset=utf-8",
        )


def _default_dist() -> Path:
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        for cand in (exe_dir.parent / "studio-dist", exe_dir / "studio-dist"):
            if (cand / "index.html").is_file():
                return cand
    return DIST


def _default_binary() -> Path:
    name = "scriptorium-cli.exe" if os.name == "nt" else "scriptorium-cli"
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        for cand in (exe_dir.parent / "bin" / name, exe_dir / name):
            if cand.is_file():
                return cand
    return ROOT / "target/debug" / name


def serve():
    cli = argparse.ArgumentParser()
    cli.add_argument("--library", type=Path, default=ROOT.parent / "PhiloForge-Library")
    cli.add_argument("--home", type=Path, default=ROOT / ".scriptorium/studio")
    cli.add_argument("--dist", type=Path, default=_default_dist())
    cli.add_argument("--port", type=int, default=43127)
    cli.add_argument("--no-browser", action="store_true")
    cli.add_argument("--binary", type=Path, default=_default_binary())
    args = cli.parse_args()
    dist = args.dist.resolve()
    if not (dist / "index.html").is_file():
        cli.error("请先构建 Studio")
    args.library.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Bridge)
    server.address = "127.0.0.1:" + str(server.server_port)
    server.token = secrets.token_hex(32)
    server.dist = dist
    server.workspace = Workspace(args.library, args.home, args.binary)
    server.workspace.sql("list")
    url = "http://" + server.address + "/"
    print("Scriptorium Studio", url, flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    serve()
