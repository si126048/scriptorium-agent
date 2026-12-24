import { useState } from "react";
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
    <section className="rt-item rt-stack">
      <strong>
        {isClaim ? "主张修订" : "研究批注"} · {item.key} · r{item.revision}{" "}
        {item.conflict && "· 存在冲突"}
      </strong>
      <div className="rt-row">
        <div className="rt-flex">
          <small>导出时</small>
          <p>{item.base || "空"}</p>
        </div>
        <div className="rt-flex">
          <small>当前内容</small>
          <p>{item.current || "空"}</p>
        </div>
        <div className="rt-flex">
          <small>外部修改</small>
          <p>{item.incoming || "空"}</p>
        </div>
      </div>
      <textarea
        aria-label="合并后的内容"
        maxLength={8000}
        value={text}
        onChange={(e) => {
          write(e.target.value);
          confirm(false);
        }}
      />
      {item.conflict && (
        <label>
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(e) => confirm(e.target.checked)}
          />
          我已核对三方差异，采用以上内容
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
    <details className="rt-item">
      <summary>Obsidian 笔记 · {pending.length} 条待审</summary>
      <div className="rt-stack">
        <p>
          从下方导出私有笔记，编辑两条注释标记之间的内容，再选取修改过的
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
          <button className="btn" disabled={reading}>
            生成提案
          </button>
        </form>
        {pending.map((item) => (
          <Review key={item.id} item={item} save={save} />
        ))}
        {Object.entries(work.annotations).map(([key, text]) => (
          <div className="rt-item" key={key}>
            <small>{key} · 批注</small>
            <p>{text}</p>
          </div>
        ))}
        {work.noteProposals.some((p) => p.status !== "pending") && (
          <details>
            <summary>审阅记录</summary>
            {work.noteProposals
              .filter((p) => p.status !== "pending")
              .map((item) => (
                <div className="rt-item" key={item.id}>
                  <small>
                    {item.key} · {item.status === "accepted" ? "采纳" : item.status==="superseded"?"已被新提案取代":"驳回"}{" "}
                    · r{item.revision}
                  </small>
                  <p>{item.applied ?? item.incoming}</p>
                </div>
              ))}
          </details>
        )}
      </div>
    </details>
  );
}
