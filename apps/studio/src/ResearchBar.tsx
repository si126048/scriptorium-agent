import { useCallback, useEffect, useRef, useState } from "react";
import {
  Blocks,
  BookMarked,
  BookText,
  ChartNoAxesCombined,
  Cpu,
  FilePenLine,
  FolderOpen,
  History,
  Library,
  MessagesSquare,
  Network,
  NotebookPen,
  Quote,
  Search,
  Settings2,
  Sigma,
  X,
} from "lucide-react";
import { act, type Home, type Dict } from "./adapters/runtime";
import type { Snapshot, Evidence } from "./contracts/studio-contract";
import { useSelectionQuote } from "./hooks/useSelectionQuote";
import { ConfirmDialog, type ConfirmOptions } from "./components/ConfirmDialog";
import {
  ArgumentsPanel,
  Choose,
  CollectionPanel,
  DiscussionPanel,
  type Desk,
  type ResearchTabId,
} from "./components/research/ResearchPanels";
import { Manuscript, ModelDesk } from "./ResearchDesk";
import { FullText } from "./FullText";
import { Figures } from "./Figures";
import { ResearchGraph } from "./ResearchGraph";
import { Bibliography } from "./Bibliography";
import { NoteBridge } from "./NoteBridge";
import { FormalArguments } from "./FormalArguments";
import { SwarmDesk } from "./SwarmDesk";
import { DemoGuide } from "./DemoGuide";

export { Choose };
export type { Desk, ResearchTabId };

type TabDef = {
  id: ResearchTabId;
  label: string;
  Icon: typeof Library;
  group: string;
  topBar?: boolean;
  experimental?: boolean;
};

const TABS: readonly TabDef[] = [
  { id: "collection", label: "项目与馆藏", Icon: Library, group: "研究基础", topBar: true },
  { id: "fulltext", label: "全文检索", Icon: Search, group: "研究基础", topBar: true },
  { id: "swarm", label: "蜂群研究", Icon: Cpu, group: "研究基础", topBar: true },
  { id: "arguments", label: "证据与论证", Icon: Blocks, group: "论证与检验", topBar: true },
  { id: "discussion", label: "研究讨论", Icon: MessagesSquare, group: "论证与检验", topBar: true },
  { id: "manuscript", label: "文稿与出版", Icon: FilePenLine, group: "出版与协作", topBar: true },
  { id: "bibliography", label: "书目管理", Icon: BookText, group: "出版与协作" },
  { id: "notes", label: "Obsidian 笔记", Icon: NotebookPen, group: "出版与协作" },
  { id: "models", label: "模型与费用", Icon: Settings2, group: "治理与审计", topBar: true },
  { id: "history", label: "修订历史", Icon: History, group: "治理与审计", topBar: true },
  { id: "graph", label: "研究图谱", Icon: Network, group: "实验模块", experimental: true },
  { id: "formal", label: "形式化推理", Icon: Sigma, group: "实验模块", experimental: true },
  { id: "figures", label: "科研图形", Icon: ChartNoAxesCombined, group: "实验模块", experimental: true },
];

const RAIL_GROUPS = ["研究基础", "论证与检验", "出版与协作", "治理与审计"] as const;
const EXPERIMENTAL_TABS = TABS.filter((t) => t.experimental);

type Props = {
  snapshot: Snapshot;
  startGuide?: boolean;
  home: Home;
  onHome: () => void;
  onChange: (s: Snapshot) => void;
  onLocate: (e: Evidence) => void;
};

export function ResearchBar({
  snapshot: s,
  startGuide,
  home,
  onHome,
  onChange,
  onLocate,
  locked,
  onBusy,
}: Props & { locked: boolean; onBusy: (v: boolean) => void }) {
  const [activeTab, setActiveTab] = useState<ResearchTabId | null>(null);
  const [expOpen, setExpOpen] = useState(false);
  const [busy, wait] = useState(false);
  const [error, report] = useState("");
  const [message, notify] = useState("");
  const [confirmState, setConfirmState] = useState<ConfirmOptions | null>(null);
  const confirmResolverRef = useRef<((ok: boolean) => void) | null>(null);
  const quote = useSelectionQuote();
  const dialog = useRef<HTMLDialogElement>(null);
  const running = useRef(false);

  const confirmAction = useCallback((opts: ConfirmOptions) => {
    confirmResolverRef.current?.(false);
    return new Promise<boolean>((resolve) => {
      confirmResolverRef.current = resolve;
      setConfirmState(opts);
    });
  }, []);

  const settleConfirm = useCallback((ok: boolean) => {
    const resolve = confirmResolverRef.current;
    confirmResolverRef.current = null;
    setConfirmState(null);
    resolve?.(ok);
  }, []);

  useEffect(() => {
    return () => {
      confirmResolverRef.current?.(false);
      confirmResolverRef.current = null;
    };
  }, []);

  useEffect(() => {
    const el = dialog.current;
    if (!el) return;
    if (activeTab !== null) {
      if (!el.open && typeof el.showModal === "function") el.showModal();
    } else if (el.open && typeof el.close === "function") {
      el.close();
    }
  }, [activeTab]);

  const open = useCallback(
    async (next: ResearchTabId | null) => {
      if (next === activeTab) return;
      if (
        activeTab === "manuscript" &&
        dialog.current?.querySelector('[data-unsaved="true"]')
      ) {
        const ok = await confirmAction({
          title: "放弃未保存的文稿？",
          message: "当前文稿存在尚未保存的编辑内容。切换或关闭后这些修改将会丢失。",
          confirmLabel: "放弃编辑",
          cancelLabel: "继续编辑",
          tone: "danger",
        });
        if (!ok) return;
      }
      report("");
      notify("");
      if (next && EXPERIMENTAL_TABS.some((t) => t.id === next)) {
        setExpOpen(true);
      }
      setActiveTab(next);
    },
    [activeTab, confirmAction],
  );

  async function saveWithResult<T = Snapshot>(
    op: string,
    data: Dict = {},
  ): Promise<T | null> {
    if (running.current) return null;
    running.current = true;
    onBusy(true);
    wait(true);
    report("");
    notify("");
    try {
      const next = await act<Snapshot>(s, op, data);
      onChange(next);
      if (op === "quote") {
        window.getSelection()?.removeAllRanges();
        setActiveTab("arguments");
      }
      notify("已保存 · r" + next.run.revision);
      if (op === "invoke" && next.work?.calls.at(-1)?.state === "failed")
        report("请求失败。请先核对账单，系统不会自动重试。");
      return next as T;
    } catch (e) {
      report(e instanceof Error ? e.message : "操作未完成");
      return null;
    } finally {
      running.current = false;
      onBusy(false);
      wait(false);
    }
  }

  async function save(op: string, data: Dict = {}) {
    return (await saveWithResult(op, data)) !== null;
  }

  const navigate = useCallback((tab: ResearchTabId) => void open(tab), [open]);
  const desk: Desk = {
    s,
    home,
    save,
    saveWithResult,
    report,
    navigate,
    confirmAction,
  };
  const loc = (e: Evidence) => {
    void open(null).then(() => onLocate(e));
  };

  const w = s.work;
  const counts: Partial<Record<ResearchTabId, { text: string; tone?: "alert" | "accent" }>> = {
    collection: w?.alerts.length
      ? { text: `${w.alerts.length}!`, tone: "alert" }
      : s.sources.length
        ? { text: String(s.sources.length) }
        : undefined,
    fulltext: w?.searches.length ? { text: String(w.searches.length) } : undefined,
    arguments: s.claims.length
      ? { text: `${s.evidence.length}/${s.claims.length}` }
      : s.evidence.length
        ? { text: String(s.evidence.length) }
        : undefined,
    formal: w?.proofs.length ? { text: String(w.proofs.length), tone: "accent" } : undefined,
    figures: w?.figures.length ? { text: String(w.figures.length) } : undefined,
    discussion: w?.discussion.length ? { text: String(w.discussion.length) } : undefined,
    bibliography:
      w && Object.keys(w.bibConflicts).length
        ? { text: `${Object.keys(w.bibConflicts).length}!`, tone: "alert" }
        : w?.bibliography.length
          ? { text: String(w.bibliography.length) }
          : undefined,
    notes: (() => {
      const pending = w?.noteProposals.filter((p) => p.status === "pending").length ?? 0;
      if (pending) return { text: String(pending), tone: "alert" as const };
      const total = w ? Object.keys(w.annotations).length : 0;
      return total ? { text: String(total) } : undefined;
    })(),
    models:
      w?.budgetPolicy !== "soft" && w?.calls.some((c) => c.cost === null)
        ? { text: "待对账", tone: "alert" }
        : w?.calls.length
          ? { text: String(w.calls.length) }
          : undefined,
    history: s.events.length ? { text: String(s.events.length) } : undefined,
  };

  const currentTab = TABS.find((t) => t.id === activeTab);

  return (
    <>
      <nav className="runtime-bar" aria-label="研究工具" inert={locked || busy}>
        <button type="button" onClick={onHome}>
          <FolderOpen size={14} aria-hidden="true" />
          项目列表
        </button>
        {w?.demo && (
          <DemoGuide s={s} start={startGuide} locate={onLocate} save={save}
            manuscript={() => void open("manuscript")} />
        )}
        <span className="runtime-bar-divider" aria-hidden="true" />
        {TABS.filter((t) => t.topBar).map(({ id, label, Icon }) => {
          const badge = counts[id];
          return (
            <button
              type="button"
              key={id}
              className={activeTab === id ? "is-active" : undefined}
              onClick={() => void open(id)}
            >
              <Icon size={14} aria-hidden="true" />
              {label}
              {badge?.tone === "alert" && (
                <span className="rt-dot-alert" aria-hidden="true" />
              )}
            </button>
          );
        })}
        {!!w?.alerts.length && (
          <button
            type="button"
            role="alert"
            className="runtime-alert-btn"
            onClick={() => void open("collection")}
          >
            {w.alerts.length} 个版本待核对
          </button>
        )}
        <button
          type="button"
          className="quote-action"
          disabled={!quote || busy}
          title="选中原文后摘录"
          onMouseDown={(e) => e.preventDefault()}
          onClick={() => {
            if (quote) void save("quote", { ...quote });
          }}
        >
          <Quote size={13} aria-hidden="true" />
          {quote ? `摘录 ${quote.end - quote.start} 字` : "选文摘录"}
        </button>
      </nav>

      {activeTab === null && error && (
        <div role="alert" className="rt-error">
          <span>{error}</span>
          <button type="button" className="btn btn-sm" onClick={() => report("")}>
            关闭
          </button>
        </div>
      )}

      <dialog
        ref={dialog}
        className="rt-dialog"
        aria-label={currentTab ? currentTab.label : "研究工作台"}
        onCancel={(e) => {
          e.preventDefault();
          if (!busy) void open(null);
        }}
      >
        <header className="rt-dialog-header">
          <div className="rt-row">
            <span className="ag-crosshair" aria-hidden="true">+</span>
            <BookMarked size={16} aria-hidden="true" />
            <strong>{currentTab?.label ?? "研究工具"}</strong>
            <span className="badge mono">r{s.run.revision}</span>
            <span className="rt-header-project">{s.project.name}</span>
          </div>
          <div className="rt-row">
            <span role="status" className="rt-status">
              {busy ? "处理中…" : message}
            </span>
            <button
              type="button"
              className="btn btn-ghost"
              disabled={busy}
              onClick={() => void open(null)}
              aria-label="关闭面板"
            >
              <X size={16} aria-hidden="true" />
            </button>
          </div>
        </header>

        <div className="rt-modal-shell">
          <aside className="rt-rail" aria-label="模块导航">
            {RAIL_GROUPS.map((group) => (
              <div className="rt-rail-group" key={group}>
                <div className="rt-rail-group-label">{group}</div>
                {TABS.filter((t) => !t.experimental && t.group === group).map(
                  ({ id, label, Icon }) => {
                    const badge = counts[id];
                    const isActive = activeTab === id;
                    return (
                      <button
                        type="button"
                        key={id}
                        className={`rt-rail-btn ${isActive ? "is-active" : ""}`}
                        aria-current={isActive ? "page" : undefined}
                        disabled={busy}
                        onClick={() => void open(id)}
                      >
                        <Icon size={14} aria-hidden="true" />
                        <span className="rt-rail-label">{label}</span>
                        {badge && (
                          <span
                            className={`rt-rail-pill ${
                              badge.tone === "alert"
                                ? "is-alert"
                                : badge.tone === "accent"
                                  ? "is-accent"
                                  : ""
                            }`}
                          >
                            {badge.text}
                          </span>
                        )}
                      </button>
                    );
                  },
                )}
              </div>
            ))}
            <details
              className="rt-rail-experimental"
              open={expOpen}
              onToggle={(e) => setExpOpen(e.currentTarget.open)}
            >
              <summary className="rt-rail-exp-summary">
                <span>实验模块 · 默认收起</span>
                <span className="rt-rail-pill">{EXPERIMENTAL_TABS.length}</span>
              </summary>
              <div className="rt-rail-group">
                {EXPERIMENTAL_TABS.map(({ id, label, Icon }) => {
                  const badge = counts[id];
                  const isActive = activeTab === id;
                  return (
                    <button
                      type="button"
                      key={id}
                      className={`rt-rail-btn ${isActive ? "is-active" : ""}`}
                      aria-current={isActive ? "page" : undefined}
                      disabled={busy}
                      onClick={() => void open(id)}
                    >
                      <Icon size={14} aria-hidden="true" />
                      <span className="rt-rail-label">{label}</span>
                      <span className="rt-rail-pill">
                        {badge ? badge.text : "实验"}
                      </span>
                    </button>
                  );
                })}
              </div>
            </details>
          </aside>

          <div className="rt-main">
            {error && (
              <div className="rt-error rt-error-inline" role="alert">
                <span>{error}</span>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => report("")}
                >
                  关闭
                </button>
              </div>
            )}
            <fieldset disabled={busy} className="rt-panel" key={activeTab}>
              {activeTab === "collection" && <CollectionPanel {...desk} />}
              {activeTab === "fulltext" && <FullText {...desk} locate={loc} />}
              {activeTab === "swarm" && <SwarmDesk {...desk} />}
              {activeTab === "graph" && <ResearchGraph {...desk} locate={loc} />}
              {activeTab === "arguments" && (
                <ArgumentsPanel {...desk} locate={loc} />
              )}
              {activeTab === "formal" && <FormalArguments {...desk} />}
              {activeTab === "figures" && <Figures {...desk} />}
              {activeTab === "discussion" && <DiscussionPanel {...desk} />}
              {activeTab === "manuscript" && <Manuscript {...desk} />}
              {activeTab === "bibliography" && <Bibliography {...desk} />}
              {activeTab === "notes" && <NoteBridge {...desk} />}
              {activeTab === "models" && <ModelDesk {...desk} />}
              {activeTab === "history" && (
                <div className="rt-stack">
                  <div className="rt-intro">
                    <div>
                      <h3 className="rt-section-title">修订历史</h3>
                      <p className="rt-section-desc">
                        恢复会新建修订并重置人工审查；当前预算、模型配置和账单记录会保留。
                      </p>
                    </div>
                    <span className="badge mono">{s.events.length} 条记录</span>
                  </div>
                  <details className="rt-disclosure">
                    <summary>研究日志 · {s.work?.researchLog?.length ?? 0} 条手记 · {s.work?.calls.length ?? 0} 次调用</summary>
                    <form className="rt-stack" onSubmit={async (e) => {
                      e.preventDefault();
                      const form = e.currentTarget;
                      if (await save("researchLog", Object.fromEntries(new FormData(form)))) form.reset();
                    }}>
                      <select aria-label="记录类别" name="kind">
                        {["人工修改","定位错误","版本混用","转述失真","论证跳步","漏掉反证","编造内容","工具故障"].map((kind) => <option key={kind}>{kind}</option>)}
                      </select>
                      <select aria-label="关联模型调用" name="call">
                        <option value="">项目级记录</option>
                        {s.work?.calls.map((c) => <option key={c.id} value={c.id}>{c.role} · {c.model} · {c.id}</option>)}
                      </select>
                      <input name="author" required maxLength={100} placeholder="记录人" />
                      <textarea name="reason" required maxLength={2000} placeholder="说明改动原因，或记录异常与处理结果" />
                      <button className="btn">追加研究日志</button>
                    </form>
                    {[...(s.work?.researchLog ?? [])].reverse().map((n) => <p key={n.id}>r{n.revision} · {n.author} · {n.kind} · {n.call} {n.reason}</p>)}
                    {[...(s.work?.calls ?? [])].reverse().map((c) => <p key={c.id}>
                      {c.role} · {c.model} · {c.id} · {c.errorKind ?? c.state} · {c.elapsedMs ?? "未知"} ms · 重试 {c.retryCount ?? "未知"} · 输入 {c.input ?? "未知"} / 输出 {c.output ?? "未知"} · {c.cost == null ? "费用未知" : c.cost / 1e6 + " " + s.run.currency}
                    </p>)}
                  </details>
                  {!s.events.length ? (
                    <div className="rt-empty">
                      <strong>暂无历史修订</strong>
                      <p>项目创建及每次保存操作都会自动追加不可变事件记录。</p>
                    </div>
                  ) : (
                    <div className="rt-list">
                      {[...s.events].reverse().map((e) => (
                        <div className="rt-row rt-item-card" key={e.revision}>
                          <b className="mono rt-rev-tag">r{e.revision}</b>
                          <span className="rt-flex">{e.label}</span>
                          <span className="rt-muted mono">
                            {new Date((e.time || 0) * 1000).toLocaleString()}
                          </span>
                          {e.revision !== s.run.revision ? (
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={async () => {
                                const ok = await confirmAction({
                                  title: `恢复到 r${e.revision}？`,
                                  message:
                                    "系统会以该版本的研究内容新建一条修订记录，并重置当前人工审查状态。预算、模型配置与已记录账单不会丢失。",
                                  confirmLabel: "确认恢复",
                                  tone: "primary",
                                });
                                if (ok) void save("restore", { revision: e.revision });
                              }}
                            >
                              恢复内容
                            </button>
                          ) : (
                            <span className="badge badge-matched">当前版本</span>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </fieldset>
          </div>
        </div>
      </dialog>

      <ConfirmDialog
        open={confirmState !== null}
        title={confirmState?.title ?? ""}
        message={confirmState?.message ?? ""}
        confirmLabel={confirmState?.confirmLabel ?? "确认"}
        cancelLabel={confirmState?.cancelLabel}
        tone={confirmState?.tone}
        onConfirm={() => settleConfirm(true)}
        onCancel={() => settleConfirm(false)}
      />
    </>
  );
}
