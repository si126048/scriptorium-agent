import { useMemo, useState } from "react";
import { Search } from "lucide-react";
import type { Desk } from "./ResearchBar";
import type { Evidence } from "./contracts/studio-contract";

function sections(text: string) {
  const result: { name: string; first: number; last: number; level: number }[] =
    [];
  const stack: typeof result = [];
  const lines = text.split("\n");
  lines.forEach((line, index) => {
    const heading = /^ {0,3}(#{1,6})\s+(.+)$/.exec(line);
    if (!heading) return;
    const level = heading[1]!.length;
    while (stack.length && stack.at(-1)!.level >= level)
      stack.pop()!.last = index;
    const section = {
      name: heading[2]!,
      first: index + 1,
      last: lines.length,
      level,
    };
    stack.push(section);
    result.push(section);
  });
  return result;
}

export function FullText({
  s,
  save,
  locate,
}: Desk & { locate: (e: Evidence) => void }) {
  const work = s.work!;
  const [history, select] = useState("");
  const record =
    work.searches.find((q) => q.id === history) ?? work.searches.at(-1);
  const [phrase, write] = useState(record?.phrase ?? "");
  const [source, choose] = useState(record?.source ?? "");
  const [first, setFirst] = useState(record?.first ?? 1);
  const [last, setLast] = useState(record?.last || "");
  const available = s.sources.filter(
    (src) => !work.alerts.some((a) => a.id === src.id),
  );
  const chapters = useMemo(
    () => sections(s.sources.find((src) => src.id === source)?.text ?? ""),
    [source, s.sources],
  );
  const texts = useMemo(() => {
    const result = new Map<string, string[]>();
    for (const hit of record?.hits ?? []) {
      if (result.has(hit.sourceId)) continue;
      const src = s.sources.find((x) => x.id === hit.sourceId);
      if (src) result.set(src.id, Array.from(src.text));
    }
    return result;
  }, [record, s.sources]);
  async function search(offset: number) {
    if (await save("search", { phrase, source, first, last, offset }))
      select("");
  }
  const edited =
    record &&
    (record.phrase !== phrase.trim() ||
      record.source !== source ||
      record.first !== first ||
      record.last !== Number(last));
  return (
    <div className="rt-stack">
      <div className="rt-intro">
        <div>
          <h3 className="rt-section-title">全文检索</h3>
          <p className="rt-section-desc">
            三字及以上经 SQLite FTS5 三元组索引粗筛后逐字精确匹配；支持行号与章节限定及一键摘录。
          </p>
        </div>
        <span className="badge mono">{available.length} 份可检索</span>
      </div>

      <form
        className="rt-card rt-stack"
        onSubmit={(event) => {
          event.preventDefault();
          void search(0);
        }}
      >
        <input
          type="search"
          placeholder="输入连续原文，区分大小写和标点"
          aria-label="检索原文"
          required
          maxLength={160}
          value={phrase}
          onChange={(e) => write(e.target.value)}
        />
        <div className="rt-row">
          <select
            aria-label="版本范围"
            value={source}
            onChange={(e) => {
              choose(e.target.value);
              setFirst(1);
              setLast("");
            }}
          >
            <option value="">项目内全部可用版本</option>
            {available.map((src) => (
              <option key={src.id} value={src.id}>
                {src.title} · {src.edition}
              </option>
            ))}
          </select>
          {chapters.length > 0 && (
            <select
              aria-label="章节"
              value={
                chapters.find(
                  (ch) => ch.first === first && ch.last === Number(last),
                )?.first ?? ""
              }
              onChange={(e) => {
                const chapter = chapters.find(
                  (ch) => ch.first === Number(e.target.value),
                );
                setFirst(chapter?.first ?? 1);
                setLast(chapter?.last ?? "");
              }}
            >
              <option value="">选择章节</option>
              {chapters.map((ch) => (
                <option key={ch.first} value={ch.first}>
                  {ch.name} · {ch.first}–{ch.last} 行
                </option>
              ))}
            </select>
          )}
          <label className="rt-inline-label">
            <span>起始行</span>
            <input
              type="number"
              min="1"
              required
              value={first}
              onChange={(e) => setFirst(Number(e.target.value))}
            />
          </label>
          <label className="rt-inline-label">
            <span>终止行</span>
            <input
              type="number"
              min={first}
              placeholder="不限"
              value={last}
              onChange={(e) => setLast(e.target.value)}
            />
          </label>
          <button
            className="btn btn-primary"
            disabled={!available.length || !phrase.trim()}
          >
            检索
          </button>
        </div>
      </form>

      {!record ? (
        <div className="rt-empty">
          <Search size={20} aria-hidden="true" />
          <strong>输入原文片段开始检索</strong>
          <p>检索范围、命中位置与回查记录均会随项目修订保存。</p>
        </div>
      ) : (
        <section className="rt-card rt-stack">
          <div className="rt-row">
            <select
              className="rt-flex"
              aria-label="最近检索"
              value={record.id}
              onChange={(event) => {
                const old = work.searches.find(
                  (q) => q.id === event.target.value,
                );
                if (!old) return;
                select(old.id);
                write(old.phrase);
                choose(old.source);
                setFirst(old.first);
                setLast(old.last || "");
              }}
            >
              {[...work.searches].reverse().map((q) => (
                <option key={q.id} value={q.id}>
                  r{q.revision} · {q.phrase} · {q.total} 处
                </option>
              ))}
            </select>
            <span className="badge mono">
              共 {record.total} 处
              {record.hits.length > 0 &&
                " · " +
                  (record.offset + 1) +
                  "–" +
                  (record.offset + record.hits.length)}
            </span>
            <button
              type="button"
              className="btn btn-sm"
              disabled={!record.offset || edited}
              onClick={() => void search(Math.max(0, record.offset - 30))}
            >
              上一页
            </button>
            <button
              type="button"
              className="btn btn-sm"
              disabled={
                record.offset + record.hits.length >= record.total || edited
              }
              onClick={() => void search(record.offset + record.hits.length)}
            >
              下一页
            </button>
          </div>
          {!record.hits.length ? (
            <div className="rt-empty-inline">当前范围内未找到完全匹配的原文。</div>
          ) : (
            <div className="rt-list">
              {record.hits.map((hit, index) => {
                const src = available.find((x) => x.id === hit.sourceId);
                if (!src) return <small key={index}>该版本当前不可用</small>;
                const chars = texts.get(src.id)!;
                const quote = chars.slice(hit.start, hit.end).join("");
                if (quote !== record.phrase)
                  return <small key={index}>原文已变化，请重新检索</small>;
                const read = work.accesses.some(
                  (a) =>
                    a.search === record.id &&
                    a.index === index &&
                    a.action === "locate",
                );
                const saved = s.evidence.some(
                  (e) =>
                    e.status === "matched" &&
                    e.sourceId === src.id &&
                    e.start === hit.start &&
                    e.end === hit.end,
                );
                const data = { search: record.id, index };
                return (
                  <article className="rt-item-card" key={record.id + "-" + index}>
                    <div className="rt-row">
                      <strong>
                        {src.title} · {src.edition}
                      </strong>
                      <span className="rt-muted mono">
                        第 {hit.line} 行{hit.page ? " · PDF " + hit.page + " 页" : ""}
                      </span>
                      {read && <span className="badge badge-matched">已回查</span>}
                      <span className="rt-spacer" />
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={async () => {
                          if (await save("locate", data))
                            locate({
                              ...hit,
                              sourceRevision: src.revision,
                              id: "search-" + record.id + "-" + index,
                              quote,
                              status: "matched",
                            });
                        }}
                      >
                        回查原文
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={saved}
                        onClick={() => void save("extract", data)}
                      >
                        {saved ? "已摘录" : "摘录为证据"}
                      </button>
                    </div>
                    <p className="rt-search-snippet">
                      {chars
                        .slice(Math.max(0, hit.start - 55), hit.start)
                        .join("")}
                      <mark className="rt-hit-mark">{quote}</mark>
                      {chars.slice(hit.end, hit.end + 55).join("")}
                    </p>
                  </article>
                );
              })}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
