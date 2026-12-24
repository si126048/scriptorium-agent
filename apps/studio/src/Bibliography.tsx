import { useState } from "react";
import type { BibliographyItem } from "./adapters/runtime";
import type { Desk } from "./ResearchBar";

function RecordView({ item }: { item: BibliographyItem }) {
  return (
    <div>
      <strong>{item.title}</strong>
      <p>
        {[
          item.author,
          item.container,
          item.publisher,
          item.date,
          item.edition,
          item.doi,
        ]
          .filter(Boolean)
          .join(" · ")}
      </p>
      <small>
        {[item.library, item.key, item.version && "v" + item.version, item.url]
          .filter(Boolean)
          .join(" · ")}
      </small>
    </div>
  );
}

export function Bibliography({
  s,
  save,
  report,
}: Pick<Desk, "s" | "save" | "report">) {
  const work = s.work!;
  const [query, search] = useState("");
  const [source, select] = useState("");
  const linked = work.bibBindings[source];
  const records = work.bibliography.filter((item) =>
    [item.title, item.author, item.doi, item.library]
      .join(" ")
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  return (
    <details className="rt-item">
      <summary>
        书目管理 · {work.bibliography.length} 条{" "}
        {Object.keys(work.bibConflicts).length > 0 && "· 有待处理冲突"}
      </summary>
      <div className="rt-stack">
        <form
          className="rt-stack"
          onSubmit={async (event) => {
            event.preventDefault();
            const form = event.currentTarget;
            const data = new FormData(form);
            const file = data.get("file") as File;
            if (file.size > 4 * 1024 * 1024) {
              report("书目文件限 4 MB");
              return;
            }
            try {
              if (
                await save("bibImport", {
                  library: data.get("library"),
                  text: await file.text(),
                })
              )
                form.reset();
            } catch (error) {
              report(String(error));
            }
          }}
        >
          <p>
            导入 Zotero JSON 或 CSL-JSON。每次最多 2000
            条。书目只提供出版信息，摘录需另行导入原文。
          </p>
          <div className="rt-row">
            <input
              name="library"
              required
              placeholder="书目库名称"
              maxLength={100}
            />
            <input type="file" name="file" accept=".json,.csljson" required />
            <button className="btn">导入书目</button>
          </div>
        </form>
        {Object.entries(work.bibConflicts).map(([id, incoming]) => {
          const old = work.bibliography.find((item) => item.id === id);
          return (
            <section key={id} className="rt-item">
              <h3>书目冲突</h3>
              <p>当前记录</p>
              {old && <RecordView item={old} />}
              <p>新导入记录</p>
              <RecordView item={incoming} />
              <div className="rt-row">
                <button
                  className="btn"
                  onClick={() =>
                    void save("bibResolve", { id, decision: "keep" })
                  }
                >
                  保留当前
                </button>
                <button
                  className="btn"
                  onClick={() =>
                    void save("bibResolve", { id, decision: "replace" })
                  }
                >
                  使用新记录
                </button>
              </div>
            </section>
          );
        })}
        {work.bibliography.length > 0 && (
          <>
            <div className="rt-row">
              <select
                aria-label="绑定原文"
                value={source}
                onChange={(e) => select(e.target.value)}
              >
                <option value="">选择原文版本</option>
                {s.sources.map((src) => (
                  <option key={src.id} value={src.id}>
                    {src.title} · {src.edition}
                  </option>
                ))}
              </select>
              {linked && (
                <button
                  className="btn"
                  onClick={() => void save("bibBind", { source, id: "" })}
                >
                  解除绑定
                </button>
              )}
              <input
                placeholder="检索标题、作者或 DOI"
                value={query}
                onChange={(e) => search(e.target.value)}
              />
            </div>
            <small>
              绑定后，脚注与书目采用所选出版信息，保留原文版本及行号。更改绑定会重置审查。
            </small>
            {records.map((item) => (
              <div key={item.id} className="rt-item rt-row">
                <div className="rt-flex">
                  <RecordView item={item} />
                </div>
                <button
                  className="btn"
                  disabled={
                    !source ||
                    linked === item.id ||
                    !!work.bibConflicts[item.id]
                  }
                  onClick={() => void save("bibBind", { source, id: item.id })}
                >
                  {linked === item.id ? "已绑定" : "绑定所选原文"}
                </button>
              </div>
            ))}
          </>
        )}
      </div>
    </details>
  );
}
