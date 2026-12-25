import { useState } from "react";
import { AlertTriangle, BookOpen, FileUp, MessageSquare, Scale } from "lucide-react";
import type { Dict, Home } from "../../adapters/runtime";
import type { Evidence, Snapshot } from "../../contracts/studio-contract";
import type { ConfirmOptions } from "../ConfirmDialog";
import { Collation } from "../../Collation";
import { ResearchQueue } from "../../Queue";
import { SupportDesk } from "../../SupportDesk";
import { ReadingCardDesk } from "../../ReadingCardDesk";

export type ResearchTabId =
  | "collection"
  | "fulltext"
  | "swarm"
  | "graph"
  | "arguments"
  | "formal"
  | "figures"
  | "discussion"
  | "manuscript"
  | "bibliography"
  | "notes"
  | "models"
  | "history";

export type Desk = {
  s: Snapshot;
  home: Home;
  save: (op: string, data?: Dict) => Promise<boolean>;
  saveWithResult?: <T = Snapshot>(op: string, data?: Dict) => Promise<T | null>;
  report: (msg: string) => void;
  navigate: (tab: ResearchTabId) => void;
  confirmAction: (opts: ConfirmOptions) => Promise<boolean>;
};

export function Choose({
  s,
  refs,
  change,
}: {
  s: Snapshot;
  refs: string[];
  change: (r: string[]) => void;
}) {
  const matched = s.evidence.filter((e) => e.status === "matched");
  if (!matched.length) {
    return (
      <div className="rt-empty-inline">
        暂无可用引文。请先在原典中选中文字并点击「选文摘录」。
      </div>
    );
  }
  return (
    <div className="rt-choices">
      {matched.map((e) => (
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
            <strong className="rt-choice-edition">
              {s.sources.find((x) => x.id === e.sourceId)?.edition}
            </strong>{" "}
            · {e.quote}
          </span>
        </label>
      ))}
    </div>
  );
}

export function CollectionPanel({ s, home, save, report }: Desk) {
  const [query, search] = useState("");
  const list = home.catalog.filter((x) =>
    [x.title, x.author, x.topic, x.lang]
      .join(" ")
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  return (
    <div className="rt-stack">
      <div className="rt-intro">
        <div>
          <h3 className="rt-section-title">项目与馆藏</h3>
          <p className="rt-section-desc">
            维护研究问题、方法边界与本地原文快照。导入后保留内容哈希，不随源文件自动改写。
          </p>
        </div>
        <span className="badge mono">{s.sources.length} 份已载入</span>
      </div>

      {s.work?.alerts.map((a) => (
        <form
          key={a.id}
          className="rt-stack rt-alert-card"
          onSubmit={(e) => {
            e.preventDefault();
            void save("freeze", {
              source: a.id,
              note: new FormData(e.currentTarget).get("note"),
            });
          }}
        >
          <div className="rt-row">
            <AlertTriangle size={15} aria-hidden="true" />
            <strong>
              {a.title} · {a.edition} · {a.reason}
            </strong>
          </div>
          <p>
            引文已停用。可恢复原文件后重新打开项目，或核对快照{" "}
            <code className="mono">{a.hash.slice(0, 12)}</code>{" "}
            后停止跟踪该版本。保留快照后需重新审查。
          </p>
          <input name="note" placeholder="核对依据和保留理由" required />
          <button className="btn">保留历史快照并停止跟踪</button>
        </form>
      ))}

      <form
        className="rt-card rt-stack"
        onSubmit={(e) => {
          e.preventDefault();
          void save(
            "question",
            Object.fromEntries(new FormData(e.currentTarget)),
          );
        }}
      >
        <div className="rt-card-head">
          <h4>研究问题与方法</h4>
        </div>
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
            className="rt-flex"
            name="method"
            defaultValue={s.work?.method}
            aria-label="研究方法"
            required
          />
          <button className="btn btn-primary">更新问题与方法</button>
        </div>
      </form>

      <section className="rt-card rt-stack">
        <div className="rt-card-head">
          <h4>
            <FileUp size={14} aria-hidden="true" /> 导入本地文件
          </h4>
          <span className="badge">限 16 MB</span>
        </div>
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
            accept=".txt,.md,.markdown,.docx,.pdf,.tei,.xml"
          />
          <input
            className="rt-flex"
            name="edition"
            required
            placeholder="版本或译者"
          />
          <button className="btn">导入</button>
        </form>
        <small>
          按文本导入 TXT、Markdown、DOCX 段落、PDF 文字层或 TEI-XML（保留印刷页码锚点）。扫描件需先完成 OCR。
        </small>
      </section>

      <section className="rt-card rt-stack">
        <div className="rt-card-head">
          <h4>
            <BookOpen size={14} aria-hidden="true" /> PhiloForge 馆藏
          </h4>
          <span className="badge mono">{list.length} 篇</span>
        </div>
        <input
          type="search"
          aria-label="检索馆藏"
          placeholder="按书名、作者、语言或主题检索"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
        {!list.length ? (
          <div className="rt-empty">
            <strong>{home.catalog.length ? "无匹配馆藏条目" : "未连接本地馆藏目录"}</strong>
            <p>
              {home.catalog.length
                ? "尝试更换关键词，或直接在上方导入本地文献。"
                : "可通过上方「导入本地文件」添加 TXT、Markdown、DOCX 或 PDF。"}
            </p>
          </div>
        ) : (
          <div className="rt-list">
            {list.map((item) => (
              <div className="rt-row rt-item-card" key={item.id}>
                <div className="rt-flex">
                  <strong>{item.title}</strong>
                  <small>
                    {[item.author, item.edition, item.lang, item.status]
                      .filter(Boolean)
                      .join(" · ")}
                  </small>
                </div>
                <button
                  className="btn btn-sm"
                  onClick={() => void save("library", { doc: item.id })}
                >
                  加入项目
                </button>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

export function ArgumentsPanel({
  s,
  save,
  locate,
  confirmAction,
  navigate,
}: Desk & { locate: (e: Evidence) => void }) {
  const [id, edit] = useState("");
  const [text, setText] = useState("");
  const [refs, choose] = useState<string[]>([]);
  const pair = refs.map((refId) =>
    s.evidence.find((e) => e.id === refId && e.status === "matched"),
  );
  const matchedCount = s.evidence.filter((e) => e.status === "matched").length;
  return (
    <div className="rt-stack">
      <div className="rt-intro">
        <div>
          <h3 className="rt-section-title">证据与论证</h3>
          <p className="rt-section-desc">
            管理 Unicode 码点级引文快照、逐字异文对读与可反驳的研究主张。字面吻合不等于学术核准。
          </p>
        </div>
        <div className="rt-row">
          <span className="badge badge-matched mono">
            {matchedCount} / {s.evidence.length} 有效引文
          </span>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => navigate("formal")}
          >
            前往形式化推理
          </button>
        </div>
      </div>

      <section className="rt-card rt-stack">
        <div className="rt-card-head">
          <h4>证据簿</h4>
          <span className="badge mono">{s.evidence.length} 条</span>
        </div>
        {!s.evidence.length ? (
          <div className="rt-empty">
            <Scale size={20} aria-hidden="true" />
            <strong>尚未摘录原文证据</strong>
            <p>关闭面板后在原典中选中文字，点击「选文摘录」即可建立精确锚点。</p>
          </div>
        ) : (
          <div className="rt-list">
            {s.evidence.map((e) => (
              <div className="rt-item-card" key={e.id}>
                <div className="rt-row">
                  <strong>
                    {s.sources.find((x) => x.id === e.sourceId)?.edition}
                  </strong>
                  <span className="rt-muted mono">
                    第 {e.line} 行{e.page ? ` · PDF ${e.page}` : ""} · [{e.start},{" "}
                    {e.end})
                  </span>
                  <span className="rt-spacer" />
                  {e.status === "matched" ? (
                    <>
                      <button className="btn btn-sm" onClick={() => locate(e)}>
                        回查
                      </button>
                      <button
                        className="btn btn-sm btn-danger"
                        onClick={async () => {
                          const ok = await confirmAction({
                            title: "撤销此条引文？",
                            message:
                              "撤销后，依赖该引文的主张、形式化推理记录与人工审查将自动标为失效或需复核。",
                            confirmLabel: "确认撤销",
                            tone: "danger",
                          });
                          if (ok) void save("revoke", { id: e.id });
                        }}
                      >
                        撤销
                      </button>
                    </>
                  ) : (
                    <span className="badge badge-stale">不可用</span>
                  )}
                </div>
                <blockquote>{e.quote}</blockquote>
              </div>
            ))}
          </div>
        )}
      </section>

      <SupportDesk s={s} save={save} />
      <section className="rt-card rt-stack">
        <div className="rt-card-head">
          <h4>{id ? "修订主张" : "新建主张"}</h4>
          {id && <span className="badge badge-warning">编辑中</span>}
        </div>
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
      </section>

      {!!s.claims.length && (
        <section className="rt-card rt-stack">
          <div className="rt-card-head">
            <h4>已登记主张</h4>
            <span className="badge mono">{s.claims.length} 条</span>
          </div>
          {s.claims.map((c, i) => (
            <form
              key={c.id + c.text}
              className="rt-item rt-item-card rt-stack"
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
                <span
                  className={`badge ${
                    c.status === "stale"
                      ? "badge-stale"
                      : c.reply
                        ? "badge-matched"
                        : "badge-pending"
                  }`}
                >
                  {c.status === "stale"
                    ? "证据失效"
                    : c.reply
                      ? "已回应"
                      : "待回应"}
                </span>
                <span className="rt-muted">{c.author}</span>
                <span className="rt-spacer" />
                <button
                  className="btn btn-sm"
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
        </section>
      )}
    </div>
  );
}

export function DiscussionPanel(desk: Desk) {
  const { s, save } = desk;
  return (
    <div className="rt-stack">
      <div className="rt-intro">
        <div>
          <h3 className="rt-section-title">研究讨论</h3>
          <p className="rt-section-desc">{s.project.question}</p>
        </div>
        <span className="badge mono">{s.work!.discussion.length} 条记录</span>
      </div>

      <section className="rt-card rt-stack">
        <ResearchQueue {...desk} />
      </section>

      <StructuredDebateCard {...desk} />

      <ReadingCardDesk {...desk} />

      <section className="rt-card rt-stack">
        <div className="rt-card-head">
          <h4>本地对读与手记</h4>
        </div>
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
      </section>

      {!s.work!.discussion.length ? (
        <div className="rt-empty">
          <MessageSquare size={20} aria-hidden="true" />
          <strong>暂无讨论记录</strong>
          <p>运行本地对读、记录个人手记，或在研究队列中授权模型单步执行。</p>
        </div>
      ) : (
        <div className="rt-list">
          {[...s.work!.discussion].reverse().map((m, i) => (
            <section className="rt-item-card" key={i}>
              <div className="rt-row">
                <b>{m.role}</b>
                <span className="badge">{m.via}</span>
                <span className="rt-muted mono">
                  {new Date(m.time * 1000).toLocaleString()}
                </span>
              </div>
              <p>{m.text}</p>
              {m.refs?.length && m.text.includes("[[") ? (
                <details className="rt-disclosure">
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
      )}
    </div>
  );
}

const DEBATE_ACTIONS = [
  "propose",
  "support",
  "challenge",
  "clarify",
  "request_evidence",
  "revise",
  "concede",
  "distinguish",
  "defer",
  "branch",
  "synthesize",
] as const;

function StructuredDebateCard({ s, save }: Desk) {
  const [action, setAction] = useState<(typeof DEBATE_ACTIONS)[number]>("challenge");
  const [refs, setRefs] = useState<string[]>([]);
  const events = s.work?.debateEvents ?? [];
  const [target, setTarget] = useState("");
  const pending = events.filter((event) => s.work?.openChallengeIds?.includes(event.id));
  const related = pending.filter((event) => event.claimId === target);
  const branches = s.work?.branches ?? [];
  const divergences = s.work?.divergences ?? [];
  return (
    <details className="rt-card rt-disclosure">
      <summary>
        <span>结构化研讨（11 动作与分支）</span>{" "}
        <span className="badge mono">
          {pending.length} 待回应 · {events.length} 动作 · {branches.length} 分支 · {divergences.length} 分歧
        </span>
      </summary>
      <div className="rt-stack">
        <form
          className="rt-stack"
          onSubmit={async (e) => {
            e.preventDefault();
            const form = e.currentTarget;
            const fd = new FormData(form);
            const payload: Dict = {
              action,
              actor: fd.get("actor"),
              via: fd.get("via"),
              text: fd.get("text"),
              refs,
            };
            const claimId = String(fd.get("claimId") || "");
            if (claimId) payload.claimId = claimId;
            if (fd.get("challengeId")) payload.challengeId = fd.get("challengeId");
            if (action === "branch") {
              payload.premise = fd.get("premise");
              payload.scope = fd.get("scope");
            }
            if (await save("debateAction", payload)) {
              setTarget("");
              form.reset();
              setRefs([]);
            }
          }}
        >
          <div className="rt-row">
            <select
              aria-label="研讨动作"
              value={action}
              onChange={(e) =>
                setAction(e.target.value as (typeof DEBATE_ACTIONS)[number])
              }
            >
              {DEBATE_ACTIONS.map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
            </select>
            <input name="actor" required placeholder="参与者" defaultValue="研究者" />
            <input name="via" required placeholder="来源/模型" defaultValue="human" />
          </div>
          {action !== "propose" && action !== "branch" && action !== "synthesize" && (
            <select name="claimId" required value={target} onChange={(e) => setTarget(e.target.value)} aria-label="目标主张">
              <option value="">选择目标主张…</option>
              {s.claims.map((c, idx) => (
                <option key={c.id} value={c.id}>
                  主张 {idx + 1}: {c.text.slice(0, 28)}
                </option>
              ))}
            </select>
          )}
          {related.length > 0 && ["clarify", "concede", "distinguish", "revise"].includes(action) && (
            <label>
              回应质疑
              <select name="challengeId" key={target} required defaultValue="">
                <option value="">请选择本次回应的质疑</option>
                {related.map((item) => (
                  <option key={item.id} value={item.id}>{item.actor} · {item.text}</option>
                ))}
              </select>
            </label>
          )}
          {action === "branch" && (
            <div className="rt-row">
              <input className="rt-flex" name="premise" required placeholder="分支前提" />
              <input className="rt-flex" name="scope" required placeholder="适用范围" />
            </div>
          )}
          <textarea name="text" required placeholder="记录论据、异议、修订或暂缓理由" />
          <Choose s={s} refs={refs} change={setRefs} />
          <button className="btn btn-primary">提交研讨动作</button>
        </form>
        {!!events.length && (
          <div className="rt-list">
            {[...events].reverse().map((ev) => (
              <div className="rt-item-card rt-stack" key={ev.id}>
                <div className="rt-row">
                  <span className="badge mono">{ev.action}</span>
                  {pending.includes(ev) && (
                    <button type="button" className="btn btn-sm" onClick={() => {
                      setTarget(ev.claimId ?? "");
                      setAction("clarify");
                    }}>待回应 · 选择主张</button>
                  )}
                  <b>{ev.actor}</b>
                  <span className="rt-muted mono">{ev.via}</span>
                  {ev.independentWarning && (
                    <span className="badge badge-warning">同模型非独立赞同</span>
                  )}
                </div>
                <p>{ev.text}</p>
                {ev.diff && (
                  <small className="mono">
                    {ev.diff.before} → {ev.diff.after}
                  </small>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </details>
  );
}
