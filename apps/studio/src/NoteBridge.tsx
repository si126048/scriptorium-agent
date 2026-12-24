import { useState } from "react";
import { NotebookPen } from "lucide-react";
import type { Desk } from "./ResearchBar";
import type { Work } from "./adapters/runtime";

type Proposal = Work["noteProposals"][number];
type Actions = Pick<Desk, "save" | "report" | "s">;

function Review({ item, save }: { item: Proposal; save: Desk["save"] }) {
  const [text, write] = useState(item.incoming);
  const [confirmed, confirm] = useState(false);
  const isClaim = item.key.startsWith("C");
  const canAccept =
    (!isClaim || text.trim().length > 0) && (!item.conflict || confirmed);
  return (
    <section
      className={`rt-card rt-stack ${item.conflict ? "rt-alert-card" : ""}`}
    >
      <div className="rt-row">
        <strong>{isClaim ? "主张修订" : "研究批注"}</strong>
        <span className="badge mono">{item.key}</span>
        <span className="badge mono">r{item.revision}</span>
        {item.conflict && <span className="badge badge-stale">存在冲突</span>}
      </div>
      <div className="rt-threeway">
        <div className="rt-diff-box">
          <small>导出时</small>
          <p>{item.base || "空"}</p>
        </div>
        <div className="rt-diff-box">
          <small>当前内容</small>
          <p>{item.current || "空"}</p>
        </div>
        <div className="rt-diff-box is-incoming">
          <small>外部修改</small>
          <p>{item.incoming || "空"}</p>
        </div>
      </div>
      <label>
        合并后的内容
        <textarea
          aria-label="合并后的内容"
          maxLength={8000}
          value={text}
          onChange={(e) => {
            write(e.target.value);
            confirm(false);
          }}
        />
      </label>
      {item.conflict && (
        <label className="rt-checkbox-row">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(e) => confirm(e.target.checked)}
          />
          <span>我已核对三方差异，采用以上内容</span>
        </label>
      )}
      <div className="rt-row">
        <button
          className="btn btn-primary"
          disabled={!canAccept}
          onClick={() =>
            void save("noteDecision", {
              id: item.id,
              decision: "accept",
              text,
              confirmConflict: confirmed,
            })
          }
        >
          {isClaim ? "修订主张" : text.trim() ? "保存批注" : "清除批注"}
        </button>
        <button
          className="btn"
          onClick={() =>
            void save("noteDecision", { id: item.id, decision: "reject" })
          }
        >
          驳回
        </button>
      </div>
    </section>
  );
}

export function NoteBridge({ s, save, report }: Actions) {
  const work = s.work!;
  const pending = work.noteProposals.filter((p) => p.status === "pending");
  const resolved = work.noteProposals.filter((p) => p.status !== "pending");
  const annotations = Object.entries(work.annotations);
  const [reading, wait] = useState(false);
  async function importNotes(form: HTMLFormElement) {
    const files = Array.from(
      form.querySelector<HTMLInputElement>("input[type=file]")?.files ?? [],
    );
    if (
      !files.length ||
      files.length > 100 ||
      files.reduce((total, f) => total + f.size, 0) > 4 * 1024 * 1024
    ) {
      report("每次最多 100 个笔记，总计不超过 4 MB");
      return;
    }
    wait(true);
    try {
      let notes = await Promise.all(files.map((f) => f.text()));
      if (
        files.length === 1 &&
        files[0]?.name.toLowerCase().endsWith(".json")
      ) {
        const batch = JSON.parse(notes[0]!);
        if (
          batch.schema !== "ScriptoriumNotes/1" ||
          !Array.isArray(batch.notes) ||
          !batch.notes.every((note: unknown) => typeof note === "string")
        ) {
          report("请选择 Scriptorium Bridge 导出的提案文件");
          return;
        }
        notes = batch.notes;
      }
      if (await save("noteImport", { notes })) form.reset();
    } catch (err) {
      report(String(err));
    } finally {
      wait(false);
    }
  }
  return (
    <div className="rt-stack">
      <div className="rt-intro">
        <div>
          <h3 className="rt-section-title">Obsidian 笔记</h3>
          <p className="rt-section-desc">
            导入修改后的 Markdown 笔记或 Bridge 提案包，按三方基线合并主张修订与研究批注。
          </p>
        </div>
        <span
          className={`badge mono ${pending.length ? "badge-warning" : ""}`}
        >
          {pending.length} 条待审
        </span>
      </div>

      <section className="rt-card rt-stack">
        <div className="rt-card-head">
          <h4>导入笔记提案</h4>
          <span className="badge">限 100 文件 / 4 MB</span>
        </div>
        <p>
          从「文稿与出版」导出 Obsidian 私有笔记，编辑两条注释标记之间的内容，再选取修改过的
          Markdown 文件。主张修订会重置原有审查，文献和引文只接受批注。
        </p>
        <form
          className="rt-row"
          onSubmit={(e) => {
            e.preventDefault();
            void importNotes(e.currentTarget);
          }}
        >
          <input
            required
            type="file"
            accept=".md,.json"
            multiple
            aria-label="选择修改过的笔记"
          />
          <button className="btn btn-primary" disabled={reading}>
            {reading ? "读取中…" : "生成提案"}
          </button>
        </form>
      </section>

      {pending.map((item) => (
        <Review key={item.id} item={item} save={save} />
      ))}

      {!pending.length && !annotations.length && !resolved.length && (
        <div className="rt-empty">
          <NotebookPen size={20} aria-hidden="true" />
          <strong>暂无待审笔记提案</strong>
          <p>导出的笔记经外部编辑后导入此处，系统会自动生成三方差异对照。</p>
        </div>
      )}

      {annotations.length > 0 && (
        <section className="rt-card rt-stack">
          <div className="rt-card-head">
            <h4>已保存批注</h4>
            <span className="badge mono">{annotations.length} 条</span>
          </div>
          <div className="rt-list">
            {annotations.map(([key, text]) => (
              <div className="rt-item-card" key={key}>
                <small className="mono">{key} · 批注</small>
                <p>{text}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      {resolved.length > 0 && (
        <details className="rt-card rt-disclosure">
          <summary>审阅记录（{resolved.length}）</summary>
          <div className="rt-list">
            {resolved.map((item) => (
              <div className="rt-item-card" key={item.id}>
                <div className="rt-row">
                  <span className="badge mono">{item.key}</span>
                  <span
                    className={`badge ${
                      item.status === "accepted"
                        ? "badge-matched"
                        : item.status === "superseded"
                          ? "badge-pending"
                          : "badge-stale"
                    }`}
                  >
                    {item.status === "accepted"
                      ? "采纳"
                      : item.status === "superseded"
                        ? "已被新提案取代"
                        : "驳回"}
                  </span>
                  <span className="rt-muted mono">r{item.revision}</span>
                </div>
                <p>{item.applied ?? item.incoming}</p>
              </div>
            ))}
          </div>
        </details>
      )}
    </div>
  );
}
