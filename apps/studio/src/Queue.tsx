import { useState } from "react";
import { act, type Task } from "./adapters/runtime";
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
  return { role, brief: defaults[role] ?? "", passPrevious: false };
}
function TaskList({ tasks }: { tasks: Task[] }) {
  return (
    <ol className="rt-queue-list">
      {tasks.map((task, index) => (
        <li className="rt-item-card" key={index}>
          <div className="rt-row">
            <strong>{task.role}</strong>
            <span className={`badge ${stageTone[task.status] ?? ""}`}>
              {stages[task.status] ?? task.status}
            </span>
            <span className="rt-muted mono">
              {task.provider} / {task.model}
            </span>
          </div>
          <p>
            {task.brief} {task.passPrevious ? "· 参考上一步意见" : ""}
          </p>
          {task.reason && <p className="rt-muted">说明：{task.reason}</p>}
        </li>
      ))}
    </ol>
  );
}

export function ResearchQueue({ s, home, save, report }: Desk) {
  const work = s.work!;
  const queue = work.queue;
  const step = queue?.steps[queue.cursor];
  const [tasks, edit] = useState(() => ["主研", "校勘", "审稿"].map(newTask));
  const [refs, select] = useState<string[]>([]);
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
    <details className="rt-disclosure" open={!!queue}>
      <summary>
        研究队列 {step ? "· " + step.role + " · " + stages[step.status] : ""}
      </summary>
      <div className="rt-stack">
        {!queue ? (
          <form
            className="rt-stack"
            onSubmit={(e) => {
              e.preventDefault();
              void save("plan", { refs, steps: tasks });
            }}
          >
            <p>按顺序执行。每步单独预览、授权和审阅，最多八步。</p>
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
                      <input
                        type="checkbox"
                        checked={task.passPrevious}
                        onChange={(e) =>
                          update(index, { passPrevious: e.target.checked })
                        }
                      />
                      <span>转交上一步意见</span>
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
                <textarea
                  required
                  maxLength={1200}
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
          </details>
        ))}
      </div>
    </details>
  );
}
