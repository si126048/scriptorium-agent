import { useEffect, useRef, useState } from "react";
import {
  BookMarked,
  Blocks,
  MessagesSquare,
  FolderOpen,
  FilePenLine,
  Settings2,
  History,
  Library,
  Quote,
  Search,
  ChartNoAxesCombined,
  Network,
  X,
} from "lucide-react";
import { act, type Home, type Dict } from "./adapters/runtime";
import type { Snapshot, Evidence } from "./contracts/studio-contract";
import { Manuscript, ModelDesk } from "./ResearchDesk";
import { Collation } from "./Collation";
import { ResearchQueue } from "./Queue";
import { FullText } from "./FullText";
import { Figures } from "./Figures";
import { ResearchGraph } from "./ResearchGraph";

const tabs = [
  ["项目与馆藏", Library],
  ["证据与论证", Blocks],
  ["研究讨论", MessagesSquare],
  ["文稿与出版", FilePenLine],
  ["模型与费用", Settings2],
  ["修订历史", History],
  ["全文检索", Search],
  ["科研图形", ChartNoAxesCombined],
  ["研究图谱", Network],
] as const;
export type Desk = {
  s: Snapshot;
  home: Home;
  save: (op: string, data?: Dict) => Promise<boolean>;
  report: (msg: string) => void;
};
type Props = {
  snapshot: Snapshot;
  home: Home;
  onHome: () => void;
  onChange: (s: Snapshot) => void;
  onLocate: (e: Evidence) => void;
};

function fromSelection() {
  const sel = window.getSelection();
  if (!sel || !sel.rangeCount || sel.isCollapsed) return null;
  const range = sel.getRangeAt(0);
  const el =
    range.startContainer.parentElement?.closest<HTMLElement>("[data-source]");
  if (!el || !el.contains(range.endContainer)) return null;
  const plain = (r: Range) => {
    const f = r.cloneContents();
    f.querySelectorAll(".evidence-highlight-tag").forEach((n) => n.remove());
    return f.textContent ?? "";
  };
  const before = range.cloneRange();
  before.selectNodeContents(el);
  before.setEnd(range.startContainer, range.startOffset);
  const start = Array.from(plain(before)).length;
  const quote = plain(range);
  return quote.trim()
    ? {
        source: el.dataset.source,
        start,
        end: start + Array.from(quote).length,
        quote,
      }
    : null;
}

export function ResearchBar({
  snapshot: s,
  home,
  onHome,
  onChange,
  onLocate,
  locked,
  onBusy,
}: Props & { locked: boolean; onBusy: (v: boolean) => void }) {
  const [tab, setTab] = useState(-1);
  const [busy, wait] = useState(false);
  const [error, report] = useState("");
  const [message, notify] = useState("");
  const [quote, setQuote] = useState<ReturnType<typeof fromSelection>>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const running = useRef(false);
  useEffect(() => {
    function read() {
      setQuote(fromSelection());
    }
    document.addEventListener("selectionchange", read);
    return () => document.removeEventListener("selectionchange", read);
  }, []);
  useEffect(() => {
    if (tab >= 0) dialog.current?.showModal();
    else dialog.current?.close();
  }, [tab]);
  function open(i: number) {
    if (
      i < 0 &&
      dialog.current?.querySelector('[data-unsaved="true"]') &&
      !confirm("文稿尚未保存。放弃本次编辑？")
    )
      return;
    report("");
    notify("");
    setTab(i);
  }
  async function save(op: string, data: Dict = {}) {
    if (running.current) return false;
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
        setTab(1);
      }
      notify("已保存 · r" + next.run.revision);
      if (op === "invoke" && next.work?.calls.at(-1)?.state === "failed")
        report("请求失败。请先核对账单，系统不会自动重试。");
      return true;
    } catch (e) {
      report(e instanceof Error ? e.message : "操作未完成");
      return false;
    } finally {
      running.current = false;
      onBusy(false);
      wait(false);
    }
  }
  const desk = { s, home, save, report };
  const loc = (e: Evidence) => {
    open(-1);
    onLocate(e);
  };
  return (
    <>
      <nav className="runtime-bar" aria-label="研究工具" inert={locked || busy}>
        <button onClick={onHome}>
          <FolderOpen size={15} />
          项目列表
        </button>
        {tabs.map(([label, Icon], i) => (
          <button key={label} onClick={() => open(i)}>
            <Icon size={15} />
            {label}
          </button>
        ))}
        {!!s.work?.alerts.length && (
          <button role="alert" onClick={() => open(0)}>
            ⚠ {s.work.alerts.length} 个版本待核对
          </button>
        )}
        <button
          className="quote-action"
          disabled={!quote || busy}
          title="选中原文后摘录"
          onMouseDown={(e) => e.preventDefault()}
          onClick={() => {
            if (quote) void save("quote", quote);
          }}
        >
          <Quote size={14} />
          {quote ? "摘录 " + (quote.end - quote.start) + " 字" : "选文摘录"}
        </button>
      </nav>
      {tab < 0 && error && (
        <div role="alert" className="rt-error">
          {error}
          <button className="btn" onClick={() => report("")}>
            关闭
          </button>
        </div>
      )}
      <dialog
        ref={dialog}
        className="rt-dialog"
        onCancel={(e) => {
          e.preventDefault();
          if (!busy) open(-1);
        }}
      >
        <header className="rt-row">
          <BookMarked size={17} />
          <strong>{tabs[tab]?.[0]}</strong>
          <span className="rt-muted">项目 r{s.run.revision}</span>
          <span className="rt-spacer" />
          <span role="status">{busy ? "处理中…" : message}</span>
          <button
            className="btn btn-ghost"
            disabled={busy}
            onClick={() => open(-1)}
            aria-label="关闭面板"
          >
            <X size={18} />
          </button>
        </header>
        {error && (
          <div className="rt-error" role="alert">
            {error}
          </div>
        )}
        <fieldset disabled={busy} className="rt-panel" key={tab}>
          {tab === 0 && <Collection {...desk} />}
          {tab === 1 && <Arguments {...desk} locate={loc} />}
          {tab === 2 && <Discussion {...desk} />}
          {tab === 3 && <Manuscript {...desk} />}
          {tab === 4 && <ModelDesk {...desk} />}
          {tab === 6 && <FullText {...desk} locate={loc} />}
          {tab === 7 && <Figures {...desk} />}
          {tab === 8 && <ResearchGraph {...desk} locate={loc} />}
          {tab === 5 && (
            <div className="rt-stack">
              <p>恢复会新建修订，重置审查。当前预算、模型配置和账单会保留。</p>
              {[...s.events].reverse().map((e) => (
                <div className="rt-row rt-item" key={e.revision}>
                  <b>r{e.revision}</b>
                  {e.label}
                  <span className="rt-muted">
                    {new Date((e.time || 0) * 1000).toLocaleString()}
                  </span>
                  <span className="rt-spacer" />
                  {e.revision !== s.run.revision && (
                    <button
                      className="btn"
                      onClick={() => {
                        if (confirm("恢复此版本的研究内容？"))
                          void save("restore", { revision: e.revision });
                      }}
                    >
                      恢复内容
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </fieldset>
      </dialog>
    </>
  );
}

function Collection({ s, home, save, report }: Desk) {
  const [query, search] = useState("");
  const list = home.catalog.filter((x) =>
    [x.title, x.author, x.topic, x.lang]
      .join(" ")
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  return (
    <div className="rt-stack">
      {s.work?.alerts.map((a) => (
        <form
          key={a.id}
          className="rt-stack"
          onSubmit={(e) => {
            e.preventDefault();
            void save("freeze", {
              source: a.id,
              note: new FormData(e.currentTarget).get("note"),
            });
          }}
        >
          <strong>
            {a.title} · {a.edition} · {a.reason}
          </strong>
          <p>
            引文已停用。可恢复原文件后重新打开项目，或核对快照{" "}
            {a.hash.slice(0, 12)} 后停止跟踪该版本。保留快照后需重新审查。
          </p>
          <input name="note" placeholder="核对依据和保留理由" required />
          <button className="btn">保留历史快照并停止跟踪</button>
        </form>
      ))}
      <form
        className="rt-stack"
        onSubmit={(e) => {
          e.preventDefault();
          void save(
            "question",
            Object.fromEntries(new FormData(e.currentTarget)),
          );
        }}
      >
        <label>
          研究问题
          <textarea
            name="question"
            defaultValue={s.project.question}
            required
          />
        </label>
        <div className="rt-row">
          <input
            name="method"
            defaultValue={s.work?.method}
            aria-label="研究方法"
            required
          />
          <button className="btn">更新问题与方法</button>
        </div>
      </form>
      <h3>导入本地文件</h3>
      <form
        className="rt-row"
        onSubmit={async (e) => {
          e.preventDefault();
          const form = e.currentTarget;
          const d = new FormData(form);
          const f = d.get("file") as File;
          if (!f?.size || f.size > 16 * 1024 * 1024) {
            report("请选择 16 MB 以内的文件");
            return;
          }
          const reader = new FileReader();
          reader.onerror = () => report("无法读取文件");
          reader.onload = async () => {
            if (
              await save("upload", {
                edition: d.get("edition"),
                name: f.name,
                base64: String(reader.result).split(",")[1],
              })
            )
              form.reset();
          };
          reader.readAsDataURL(f);
        }}
      >
        <input
          name="file"
          required
          type="file"
          accept=".txt,.md,.markdown,.docx,.pdf"
        />
        <input name="edition" required placeholder="版本或译者" />
        <button className="btn">导入</button>
      </form>
      <small>
        按文本导入 TXT、Markdown、DOCX 段落或 PDF 文字层。扫描件需先完成 OCR。
      </small>
      <h3>PhiloForge 馆藏 · {list.length}</h3>
      <input
        type="search"
        aria-label="检索馆藏"
        placeholder="按书名、作者、语言或主题检索"
        value={query}
        onChange={(e) => search(e.target.value)}
      />
      {list.map((item) => (
        <div className="rt-row rt-item" key={item.id}>
          <div className="rt-flex">
            <strong>{item.title}</strong>
            <small>
              {[item.author, item.edition, item.lang, item.status]
                .filter(Boolean)
                .join(" · ")}
            </small>
          </div>
          <button
            className="btn"
            onClick={() => void save("library", { doc: item.id })}
          >
            加入项目
          </button>
        </div>
      ))}
    </div>
  );
}

export function Choose({
  s,
  refs,
  change,
}: {
  s: Snapshot;
  refs: string[];
  change: (r: string[]) => void;
}) {
  return (
    <div className="rt-choices">
      {s.evidence
        .filter((e) => e.status === "matched")
        .map((e) => (
          <label key={e.id}>
            <input
              type="checkbox"
              checked={refs.includes(e.id)}
              onChange={() =>
                change(
                  refs.includes(e.id)
                    ? refs.filter((id) => id !== e.id)
                    : [...refs, e.id],
                )
              }
            />
            <span>
              {s.sources.find((x) => x.id === e.sourceId)?.edition} · {e.quote}
            </span>
          </label>
        ))}
    </div>
  );
}

function Arguments({
  s,
  save,
  locate,
}: Desk & { locate: (e: Evidence) => void }) {
  const [id, edit] = useState("");
  const [text, setText] = useState("");
  const [refs, choose] = useState<string[]>([]);
  const pair = refs.map((id) =>
    s.evidence.find((e) => e.id === id && e.status === "matched"),
  );
  return (
    <div className="rt-stack">
      <h3>证据簿 · {s.evidence.length}</h3>
      {!s.evidence.length && <p>在原典中选中文字，点击“选文摘录”。</p>}
      {s.evidence.map((e) => (
        <div className="rt-item" key={e.id}>
          <div className="rt-row">
            <strong>
              {s.sources.find((x) => x.id === e.sourceId)?.edition}
            </strong>
            第 {e.line} 行 {e.page && " · PDF " + e.page}{" "}
            <span className="rt-spacer" />
            {e.status === "matched" ? (
              <>
                <button className="btn" onClick={() => locate(e)}>
                  回查
                </button>
                <button
                  className="btn"
                  onClick={() => {
                    if (confirm("撤销后，关联的主张和审查会失效。"))
                      void save("revoke", { id: e.id });
                  }}
                >
                  撤销
                </button>
              </>
            ) : (
              "不可用"
            )}
          </div>
          <blockquote>{e.quote}</blockquote>
        </div>
      ))}
      <h3>{id ? "修订主张" : "新建主张"}</h3>
      <textarea
        placeholder="写下可被反驳的判断"
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      <Choose s={s} refs={refs} change={choose} />
      {pair.length === 2 && pair[0] && pair[1] ? (
        <Collation
          a={pair[0]}
          b={pair[1]}
          append={(line) => setText((prev) => prev + line)}
        />
      ) : (
        <small>同时勾选两条引文，可逐字对读并摘取异文。</small>
      )}
      <div className="rt-row">
        <button
          className="btn btn-primary"
          disabled={!text.trim() || !refs.length}
          onClick={async () => {
            if (await save(id ? "revise" : "claim", { id, text, refs })) {
              edit("");
              setText("");
              choose([]);
            }
          }}
        >
          保存主张
        </button>
        {id && (
          <button
            className="btn"
            onClick={() => {
              edit("");
              setText("");
              choose([]);
            }}
          >
            取消修订
          </button>
        )}
      </div>
      {s.claims.map((c, i) => (
        <form
          key={c.id + c.text}
          className="rt-item rt-stack"
          onSubmit={(e) => {
            e.preventDefault();
            void save("respond", {
              id: c.id,
              ...Object.fromEntries(new FormData(e.currentTarget)),
            });
          }}
        >
          <div className="rt-row">
            <b>主张 {i + 1}</b>
            {c.author} ·{" "}
            {c.status === "stale" ? "证据失效" : c.reply ? "已回应" : "待回应"}
            <span className="rt-spacer" />
            <button
              className="btn"
              type="button"
              onClick={(e) => {
                edit(c.id);
                setText(c.text);
                choose(
                  c.evidenceIds.filter((x) =>
                    s.evidence.some(
                      (v) => v.id === x && v.status === "matched",
                    ),
                  ),
                );
                e.currentTarget
                  .closest("fieldset")
                  ?.querySelector("textarea")
                  ?.focus();
              }}
            >
              修订
            </button>
          </div>
          <p>{c.text}</p>
          <label>
            异议或限制
            <textarea
              required
              name="objection"
              defaultValue={c.objection ?? ""}
            />
          </label>
          <label>
            回应（留空保留争议）
            <textarea name="reply" defaultValue={c.reply} />
          </label>
          <button className="btn">记录异议与回应</button>
        </form>
      ))}
    </div>
  );
}
function Discussion(desk: Desk) {
  const { s, save } = desk;
  return (
    <div className="rt-stack">
      <h3>{s.project.question}</h3>
      <ResearchQueue {...desk} />
      <div className="rt-row">
        <button
          className="btn btn-primary"
          disabled={s.run.phase !== "Running"}
          onClick={() => void save("round")}
        >
          运行本地对读
        </button>
        <small>按证据簿顺序比较前两条有效引文，不调用模型。</small>
      </div>
      <form
        className="rt-stack"
        onSubmit={async (e) => {
          e.preventDefault();
          const f = e.currentTarget;
          if (await save("comment", Object.fromEntries(new FormData(f))))
            f.reset();
        }}
      >
        <textarea required name="text" placeholder="添加手记或提出不同解释" />
        <button className="btn">记录手记</button>
      </form>
      {[...s.work!.discussion].reverse().map((m, i) => (
        <section className="rt-item" key={i}>
          <b>{m.role}</b> · {m.via} · {new Date(m.time * 1000).toLocaleString()}
          <p>{m.text}</p>
          {m.refs?.length && m.text.includes("[[") ? (
            <details>
              <summary>提取主张</summary>
              <form
                className="rt-stack"
                onSubmit={async (event) => {
                  event.preventDefault();
                  const form = event.currentTarget;
                  const text = new FormData(form).get("text");
                  if (
                    await save("proposal", {
                      index: s.work!.discussion.length - 1 - i,
                      text,
                    })
                  )
                    form.reset();
                }}
              >
                <textarea
                  name="text"
                  required
                  maxLength={8000}
                  placeholder="粘贴一条主张，保留对应的双括号引文标记"
                />
                <button className="btn">写入证据与论证</button>
              </form>
            </details>
          ) : null}
        </section>
      ))}
    </div>
  );
}
