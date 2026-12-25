import { LibraryLookup, ResearchMemory } from "./ResearchMemory";
import { useState } from "react";
import { act, type Task, type ResearchSuggestion } from "./adapters/runtime";
import type { Desk } from "./ResearchBar";

const stages: Record<string, string> = {
  waiting: "待执行",
  running: "请求已发出",
  review: "待审阅",
  accepted: "已采纳",
  rejected: "已驳回",
  failed: "调用失败",
  completed: "已完成",
  stopped: "已结束",
  replanned: "已转入重新规划",
};

const stageTone: Record<string, string> = {
  waiting: "",
  running: "badge-runtime",
  review: "badge-warning",
  accepted: "badge-matched",
  rejected: "badge-stale",
  failed: "badge-stale",
  completed: "badge-matched",
  stopped: "",
};

const defaults: Record<string, string> = {
  主研: "独立初读，给出可反驳的解释与证据边界。",
  校勘: "核对异文、版本及字面差异。",
  审稿: "提出替代解释与反例，指出需要补充的证据。",
  中文写作: "据所选证据独立撰写中文稿，说明未决争议。",
  英文写作:
    "Write a standalone English draft including the unresolved objections.",
};
function newTask(role: string) {
  return { role, planning: false, brief: defaults[role] ?? "", passPrevious: false, passResearch: false };
}
function Recommendations({ plan, desk }: { plan: ResearchSuggestion; desk: Desk }) {
  const { s, home, save } = desk;
  const matches = home.catalog.filter((book) => {
    const metadata = [book.title, book.author, book.topic, book.edition].join(" ").toLowerCase();
    return plan.queries.some((word) => metadata.includes(word.toLowerCase()));
  });
  return (
    <section className="rt-item-card rt-stack">
      <strong>分工与补证建议 · 待人工核对</strong>
      <p>{plan.summary}</p>
      {plan.experts.map((item, i) => <p key={i}>{item.role} · {item.brief}</p>)}
      {plan.queries.length > 0 && <>
        <small>检索项目原文，结果保存在「全文检索」</small>
        <div className="rt-row">
          {plan.queries.map((phrase) => (
            <button type="button" className="btn btn-sm" key={phrase}
              disabled={!s.sources.length}
              onClick={() => void save("search", { phrase })}>{phrase}</button>
          ))}
        </div>
        <LibraryLookup desk={desk} initial={plan.queries[0]} />
        <small>本地馆藏目录匹配 {matches.length} 份 · 仅显示前 8 份，加入项目后需另行摘录</small>
        {matches.slice(0, 8).map((book) => (
          <div className="rt-row" key={book.id}>
            <span className="rt-flex">{book.title} · {book.author} · {book.edition}</span>
            <button type="button" className="btn btn-sm"
              onClick={() => void save("library", { doc: book.id })}>加入项目</button>
          </div>
        ))}
      </>}
    </section>
  );
}

function TaskList({ tasks }: { tasks: Task[] }) {
  return (
    <ol className="rt-queue-list">
      {tasks.map((task, index) => (
        <li className="rt-item-card" key={index}>
          <div className="rt-row">
            <strong>{task.role}{task.planning ? " · 规划" : ""}</strong>
            <span className={`badge ${stageTone[task.status] ?? ""}`}>
              {stages[task.status] ?? task.status}
            </span>
            <span className="rt-muted mono">
              {task.provider} / {task.model}
            </span>
          </div>
          <p>
            {task.brief} {task.passResearch ? "· 参考已采纳的研究意见" : task.passPrevious ? "· 参考上一步意见" : ""}
          </p>
          {task.reason && <p className="rt-muted">说明：{task.reason}</p>}
        </li>
      ))}
    </ol>
  );
}

export function ResearchQueue(desk: Desk) {
  const { s, home, save, report } = desk;
  const work = s.work!;
  const queue = work.queue;
  const step = queue?.steps[queue.cursor];
  const [tasks, edit] = useState(() => ["主研", "校勘", "审稿"].map(newTask));
  const [refs, select] = useState<string[]>([]);
  const [memory, remember] = useState<string[]>([]);
  const [parent, link] = useState("");
  function resumePlan(id: string, evidence: string[], plan: ResearchSuggestion) {
    const specialists = plan.experts.map((expert) => ({ ...newTask(expert.role), ...expert }));
    edit([
      ...specialists,
      { ...newTask("主研"), brief: "综合本轮核查结果，回应上一轮的证据缺口。\n" + plan.summary.slice(0, 900),
        passResearch: specialists.length > 0 },
      { ...newTask("审稿"), planning: true, passResearch: true,
        brief: "复核本轮研究，说明仍需补查的证据，必要时提出新分工。若无需补查，请明确说明。" },
    ]);
    select(evidence);
    remember([]);
    link(id);
    propose(undefined);
  }
  const [proposal, propose] = useState<{
    steps: ReturnType<typeof newTask>[];
    notes: string[];
    key: string;
  }>();
  const scope = JSON.stringify([s.project.id, s.run.revision, refs]);
  async function suggest() {
    try {
      const result = await act<{ steps: ReturnType<typeof newTask>[]; notes: string[] }>(
        s, "suggestPlan", { refs },
      );
      propose({ ...result, key: scope });
    } catch (error) {
      report(String(error));
    }
  }
  const [preview, show] = useState({ revision: 0, text: "" });
  const [amount, limit] = useState("");
  const [approved, approve] = useState(false);
  const [reason, explain] = useState("");
  const enabled = s.run.phase === "Running";
  const blocked = work.calls.some((c) => c.cost === null);
  const message =
    step?.result === undefined ? undefined : work.discussion[step.result];
  function update(index: number, patch: Partial<(typeof tasks)[number]>) {
    edit(tasks.map((task, i) => (i === index ? { ...task, ...patch } : task)));
  }
  async function inspect() {
    try {
      const response = await act<{ preview: string }>(s, "stepPreview");
      show({ revision: s.run.revision, text: response.preview });
      approve(false);
      limit("");
    } catch (error) {
      report(String(error));
    }
  }
  return (
    <details className="rt-disclosure" open={!!queue || !!parent}>
      <summary>
        研究队列 {step ? "· " + step.role + " · " + stages[step.status] : ""}
      </summary>
      <div className="rt-stack">
        <LibraryLookup desk={desk} />
        {!queue && <ResearchMemory desk={desk} refs={refs} selected={memory} change={remember} />}
        {!queue ? (
          <form
            className="rt-stack"
            onSubmit={(e) => {
              e.preventDefault();
              void save("plan", { refs, steps: tasks, parent, memory }).then((ok) => {
                if (ok) { link(""); remember([]); }
              });
            }}
          >
            <p>按顺序执行。每步单独预览、授权和审阅，最多八步。</p>
            {parent && <div className="rt-row">
              <span>已承接上一轮建议，请保留原证据，可另选补充引文。</span>
              <button type="button" className="btn btn-sm" onClick={() => link("")}>解除关联</button>
            </div>}
            <button type="button" className="btn" onClick={() => {
              edit([{ ...newTask("主研"), planning: true,
                brief: "分析研究问题与现有证据，识别需要哪些领域的专家，并设计互相独立、能用原文核查的任务。" }]);
              link("");
              propose(undefined);
            }}>改用主研规划任务 · 执行前需授权</button>
            <button type="button" className="btn" disabled={!refs.length}
              onClick={() => void suggest()}>
              根据下方所选证据生成计划 · 本地运行
            </button>
            {proposal?.key === scope && (
              <section className="rt-item-card rt-stack">
                <strong>建议计划 · {proposal.steps.map((item) => item.role).join(" → ")}</strong>
                {proposal.notes.map((note) => <small key={note}>{note}</small>)}
                <button type="button" className="btn" onClick={() => {
                  edit(proposal.steps);
                  link("");
                  propose(undefined);
                }}>用建议替换下方任务并继续编辑</button>
              </section>
            )}
            {tasks.map((task, index) => (
              <div key={index} className="rt-item-card rt-stack">
                <div className="rt-row">
                  <select
                    aria-label="研究角色"
                    value={task.role}
                    onChange={(e) => update(index, newTask(e.target.value))}
                  >
                    {home.roles.map((role) => (
                      <option key={role}>{role}</option>
                    ))}
                  </select>
                  <small className="rt-flex">
                    {work.roles[task.role] ?? "请在模型与费用中配置"}
                  </small>
                  {index > 0 && (
                    <label className="rt-checkbox-row">
                      <select aria-label="意见转交"
                        value={task.passResearch ? "research" : task.passPrevious ? "previous" : "none"}
                        onChange={(e) => update(index, {
                          passPrevious: e.target.value === "previous",
                          passResearch: e.target.value === "research",
                        })}>
                        <option value="none">独立研读</option>
                        <option value="previous">转交上一步意见</option>
                        <option value="research">转交最近六步研究意见（排除写作稿）</option>
                      </select>
                    </label>
                  )}
                  <button
                    type="button"
                    className="btn btn-sm"
                    disabled={tasks.length === 1}
                    onClick={() => edit(tasks.filter((_, i) => i !== index))}
                  >
                    移除
                  </button>
                </div>
                {["主研", "审稿"].includes(task.role) && (
                  <label className="rt-checkbox-row">
                    <input type="checkbox" checked={task.planning}
                      onChange={(e) => update(index, { planning: e.target.checked })} />
                    请求专家分工与补证建议
                  </label>
                )}
                <textarea
                  required
                  maxLength={task.planning ? 900 : 1200}
                  value={task.brief}
                  onChange={(e) => update(index, { brief: e.target.value })}
                />
              </div>
            ))}
            <div className="rt-row">
              <button
                type="button"
                className="btn btn-sm"
                disabled={tasks.length >= 8}
                onClick={() => edit([...tasks, newTask("中文写作")])}
              >
                添加任务
              </button>
            </div>
            <strong>共享证据 · {refs.length} / 12</strong>
            <div className="rt-choices">
              {s.evidence
                .filter((e) => e.status === "matched")
                .map((e) => (
                  <label key={e.id}>
                    <input
                      type="checkbox"
                      checked={refs.includes(e.id)}
                      disabled={refs.length >= 12 && !refs.includes(e.id)}
                      onChange={(event) =>
                        select(
                          event.target.checked
                            ? [...refs, e.id]
                            : refs.filter((id) => id !== e.id),
                        )
                      }
                    />
                    <span>
                      <strong className="rt-choice-edition">
                        {
                          s.sources.find((source) => source.id === e.sourceId)
                            ?.edition
                        }
                      </strong>{" "}
                      · {e.quote}
                    </span>
                  </label>
                ))}
            </div>
            <button
              className="btn btn-primary"
              disabled={
                !enabled ||
                !refs.length ||
                tasks.some((t) => !work.roles[t.role])
              }
            >
              保存研究队列
            </button>
          </form>
        ) : (
          step && (
            <>
              <TaskList tasks={queue.steps} />
              {step.status === "waiting" && (
                <>
                  {blocked && (
                    <div className="rt-alert-card">
                      请先在模型与费用中核对上次账单。
                    </div>
                  )}
                  <div className="rt-row">
                    <button
                      type="button"
                      className="btn"
                      disabled={!enabled || blocked}
                      onClick={() => void inspect()}
                    >
                      预览本步请求
                    </button>
                  </div>
                  {preview.revision === s.run.revision && (
                    <form
                      className="rt-item-card rt-stack"
                      onSubmit={(e) => {
                        e.preventDefault();
                        approve(false);
                        void save("step", {
                          preview: preview.text,
                          consent: approved,
                          limit: Math.round(Number(amount) * 1e6),
                        });
                      }}
                    >
                      <pre className="rt-code">{preview.text}</pre>
                      <div className="rt-row">
                        <span>预留金额 · {s.run.currency}</span>
                        <input
                          required
                          type="number"
                          step="0.000001"
                          min={
                            home.providers[step.provider]?.local ? 0 : 0.000001
                          }
                          value={amount}
                          onChange={(e) => {
                            limit(e.target.value);
                            approve(false);
                          }}
                        />
                      </div>
                      <label className="rt-checkbox-row">
                        <input
                          type="checkbox"
                          checked={approved}
                          onChange={(e) => approve(e.target.checked)}
                        />
                        <span>
                          我授权向 {step.provider} 的 {step.model} {step.url}
                          发送以上内容并承担本次费用。
                        </span>
                      </label>
                      <button
                        className="btn btn-primary"
                        disabled={!approved || !enabled || blocked}
                      >
                        执行本步
                      </button>
                    </form>
                  )}
                </>
              )}
              {message && step.status === "review" && (
                <div className="rt-item-card rt-stack">
                  <pre className="rt-code">{message.text}</pre>
                  {step.planError && <p role="alert">{step.planError}</p>}
                  {step.suggestion && <>
                    <Recommendations plan={step.suggestion} desk={desk} />
                    <button type="button" className="btn" disabled={queue.question !== s.project.question}
                      onClick={async () => {
                        const suggestion = step.suggestion;
                        if (suggestion && await save("decide", { decision: "replan" })) {
                          resumePlan(queue.id, queue.refs, suggestion);
                        }
                      }}>采纳建议，结束剩余步骤并编辑新队列</button>
                  </>}
                  <div className="rt-row">
                    <button
                      type="button"
                      className="btn btn-primary"
                      onClick={() =>
                        void save("decide", { decision: "accept" })
                      }
                    >
                      采纳意见并推进
                    </button>
                    <input
                      className="rt-flex"
                      value={reason}
                      placeholder="驳回理由"
                      onChange={(e) => explain(e.target.value)}
                    />
                    <button
                      type="button"
                      className="btn btn-danger"
                      disabled={!reason.trim()}
                      onClick={() =>
                        void save("decide", { decision: "reject", reason })
                      }
                    >
                      驳回并结束
                    </button>
                  </div>
                </div>
              )}
              {step.status === "running" && (
                <div className="rt-alert-card">
                  请求结果待确认。若服务已中断，请结束队列并核对账单。
                </div>
              )}
              <div className="rt-row">
                <button
                  type="button"
                  className="btn"
                  disabled={s.run.phase === "InFlight"}
                  onClick={() => void save("stop")}
                >
                  结束队列
                </button>
              </div>
            </>
          )
        )}
        {[...work.completedQueues].reverse().map((q) => (
          <details className="rt-disclosure" key={q.id}>
            <summary>
              r{q.revision} · {stages[q.status ?? ""]} · {q.cursor}/
              {q.steps.length} 步
            </summary>
            <TaskList tasks={q.steps} />
            {q.parent && <small>承接队列 {q.parent}</small>}
            <small>队列 {q.id} · {q.question}</small>
            {q.steps.map((item, i) => item.status === "accepted" && item.suggestion && (
              <div key={i} className="rt-stack">
                <Recommendations plan={item.suggestion} desk={desk} />
                {!queue && q.status === "replanned" && i === q.cursor - 1 && q.question === s.project.question &&
                  <button className="btn" type="button" onClick={() => {
                    if (item.suggestion) resumePlan(q.id, q.refs, item.suggestion);
                  }}>重新载入此分工并替换编辑中的任务</button>}
              </div>
            ))}
          </details>
        ))}
      </div>
    </details>
  );
}
