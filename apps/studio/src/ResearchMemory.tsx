import { useState } from "react";
import { act } from "./adapters/runtime";
import type { Desk } from "./ResearchBar";

type Hit = {
  doc: string; title: string; edition: string; original: string;
  hash: string; bodyHash: string; start: number; quote: string; line: number;
};
type Page = { hits: Hit[]; next: number | null; skipped: number; scanned: number };

export function LibraryLookup({ desk, initial = "" }: { desk: Desk; initial?: string }) {
  const { s, save, report } = desk;
  const [phrase, change] = useState(initial);
  const [page, show] = useState<Page>();
  const [busy, setBusy] = useState(false);
  async function lookup(offset: number) {
    setBusy(true);
    try {
      show(await act<Page>(s, "libraryPassages", { phrase, offset }));
    } catch (error) {
      show(undefined);
      report(String(error));
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="rt-disclosure">
      <summary>馆藏正文补证 · 本机检索</summary>
      <div className="rt-stack">
        <form className="rt-row" onSubmit={(e) => { e.preventDefault(); void lookup(0); }}>
          <input className="rt-flex" required aria-label="馆藏原文片段" value={phrase}
            maxLength={80} disabled={busy} placeholder="输入原文短语，精确匹配"
            onChange={(e) => { change(e.target.value); show(undefined); }} />
          <button className="btn" disabled={busy || !phrase.trim()}>{busy ? "核验中…" : "检索馆藏正文"}</button>
        </form>
        {page && <>
          <small>本页检查 {page.scanned} 条目录，跳过 {page.skipped} 条无法核验的记录。每个版本展示首个匹配段落。</small>
          {!page.hits.length && <p>本页没有可核验的匹配段落。</p>}
          {page.hits.map((hit) => (
            <article className="rt-item-card rt-stack" key={hit.doc + hit.edition + hit.start}>
              <strong>{hit.title} · {hit.edition} · 第 {hit.line} 行</strong>
              <blockquote>{hit.quote}</blockquote>
              <button type="button" className="btn btn-sm" onClick={() => void save("libraryQuote", hit)}>
                加入该版本并摘录此段
              </button>
            </article>
          ))}
          {page.next !== null && <button className="btn" type="button" disabled={busy}
            onClick={() => void lookup(page.next!)}>继续检索后续馆藏</button>}
        </>}
      </div>
    </details>
  );
}

const states = { active: "当前", closed: "已处理", stale: "证据失效", other: "其他问题或方法" };

export function ResearchMemory({ desk, refs, selected, change }: {
  desk: Desk; refs: string[]; selected: string[]; change: (ids: string[]) => void;
}) {
  const { s, save } = desk;
  const work = s.work!;
  const progress = work.progress;
  if (!progress) return null;
  const accepted = work.completedQueues.flatMap((q) =>
    q.question === s.project.question && q.refs.every((id) => refs.includes(id))
      ? q.steps.flatMap((step, i) => step.status === "accepted" && step.result !== undefined
        ? [{ queue: q.id, step: i, role: step.role, revision: q.revision, brief: step.brief }] : [])
      : []);
  return (
    <section className="rt-item-card rt-stack">
      <strong>{progress.ready ? "主张已回应，可准备写作" : "建议继续研究"}</strong>
      {progress.reasons.map((reason) => <small key={reason}>{reason}</small>)}
      <details className="rt-disclosure">
        <summary>研究记忆 · {progress.cards.length} 条 · 已选 {selected.length}/4</summary>
        <p>先勾选下方共享证据。记忆默认留在本机，主动选中后随新队列发送给非审稿角色。</p>
        <form className="rt-stack" onSubmit={async (e) => {
          e.preventDefault();
          const form = e.currentTarget;
          const data = new FormData(form);
          const origin = accepted[Number(data.get("origin"))];
          if (await save("remember", { refs, kind: data.get("kind"), text: data.get("text"),
            queue: origin?.queue, step: origin?.step })) form.reset();
        }}>
          <select name="kind" aria-label="记忆类型">
            <option>待补证</option><option>争议</option><option>结论</option>
          </select>
          <select name="origin" aria-label="记忆来源">
            <option value="-1">研究者手记</option>
            {accepted.map((item, i) => <option key={i} value={i}>
              r{item.revision} · {item.role} · {item.brief.slice(0, 40)}
            </option>)}
          </select>
          <textarea required maxLength={800} name="text" placeholder="说明结论的适用范围、争议或需要补查的原文" />
          <button className="btn" disabled={!refs.length}>关联所选证据并保存</button>
        </form>
        {[...progress.cards].reverse().map((card) => (
          <article className="rt-item-card rt-stack" key={card.id}>
            <strong>{card.kind} · r{card.revision} · {states[card.state]}</strong>
            <p>{card.text}</p>
            <small>{card.question} {card.queue && "· 来源 " + card.queue + " 第 " + (card.step! + 1) + " 步"}</small>
            {card.refs.map((id) => <small key={id}>{id} · {s.evidence.find((e) => e.id === id)?.quote ?? "证据缺失"}</small>)}
            {card.state === "active" && <label className="rt-checkbox-row">
              <input type="checkbox" checked={selected.includes(card.id)}
                disabled={!selected.includes(card.id) && (selected.length >= 4 || !card.refs.every((r) => refs.includes(r)))}
                onChange={(e) => change(e.target.checked ? [...selected, card.id] : selected.filter((id) => id !== card.id))} />
              带入新队列（需选齐关联证据）
            </label>}
            {card.resolution ? <p>处理记录 · {card.resolution}</p> : card.state !== "other" && (
              <form className="rt-row" onSubmit={async (e) => {
                e.preventDefault();
                const resolution = new FormData(e.currentTarget).get("resolution");
                if (await save("resolveMemory", { id: card.id, resolution }))
                  change(selected.filter((id) => id !== card.id));
              }}>
                <input required name="resolution" maxLength={600} placeholder="填写处理结果或归档理由" />
                <button className="btn">记录并归档</button>
              </form>
            )}
          </article>
        ))}
      </details>
    </section>
  );
}
