import { useState } from "react";
import { BookText } from "lucide-react";
import { act, type BibliographyItem } from "./adapters/runtime";
import type { Desk } from "./ResearchBar";

function RecordView({ item }: { item: BibliographyItem }) {
  return (
    <div className="rt-bib-record">
      <div className="rt-row">
        <strong>{item.title}</strong>
        {item.removed && <span className="badge badge-stale">远端已删除</span>}
      </div>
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
      <small className="mono">
        {[item.library, item.key, item.version && "v" + item.version, item.url]
          .filter(Boolean)
          .join(" · ")}
      </small>
    </div>
  );
}

type Preview = {
  library: string;
  records: BibliographyItem[];
  deleted: string[];
  version: number | null;
  token: string;
  revision: number;
};

function Connectors({ s, save, report }: Pick<Desk, "s" | "save" | "report">) {
  const [mode, setMode] = useState("local");
  const [preview, show] = useState<Preview>();
  const [loading, wait] = useState(false);
  const current = preview?.revision === s.run.revision ? preview : undefined;
  const work = s.work!;
  async function lookup(form: HTMLFormElement) {
    const data = Object.fromEntries(new FormData(form));
    wait(true);
    report("");
    show(undefined);
    try {
      const batch = await act<Preview>(s, "bibFetch", {
        ...data,
        mode,
        consent: true,
      });
      show({ ...batch, revision: s.run.revision });
    } catch (error) {
      report(String(error));
    } finally {
      wait(false);
    }
  }
  return (
    <section className="rt-card rt-stack">
      <div className="rt-card-head">
        <h4>读取外部书目</h4>
        <span className="badge">仅元数据</span>
      </div>
      <form
        className="rt-stack"
        onChange={() => show(undefined)}
        onSubmit={(event) => {
          event.preventDefault();
          void lookup(event.currentTarget);
        }}
      >
        <div className="rt-row">
          <select
            value={mode}
            aria-label="书目服务"
            onChange={(e) => setMode(e.target.value)}
          >
            <option value="local">Zotero 桌面版</option>
            <option value="web">Zotero 在线库</option>
            <option value="crossref">Crossref DOI</option>
          </select>
          {mode === "crossref" ? (
            <input
              className="rt-flex"
              name="doi"
              placeholder="DOI"
              required
              maxLength={300}
            />
          ) : (
            <>
              <select name="scope" aria-label="库类型">
                <option value="users">个人库</option>
                <option value="groups">群组库</option>
              </select>
              <input
                className="rt-flex"
                name="number"
                inputMode="numeric"
                required
                pattern="[0-9]+"
                maxLength={18}
                placeholder="数字库 ID"
              />
            </>
          )}
          <button className="btn btn-primary" disabled={loading}>
            {loading ? "读取中…" : "读取并预览"}
          </button>
        </div>
        <small>
          {mode === "web"
            ? "向 api.zotero.org 发送库 ID 和同步版本。凭据从启动环境读取。"
            : mode === "local"
              ? "连接本机 23119 端口。请启用 Zotero 本地 API。"
              : "向 api.crossref.org 查询所填 DOI。"}
        </small>
      </form>
      {current && (
        <div className="rt-item-card rt-stack">
          <div className="rt-row">
            <strong>{current.library}</strong>
            <span className="badge badge-matched mono">
              {current.records.length} 条记录
            </span>
            {current.deleted.length > 0 && (
              <span className="badge badge-stale mono">
                {current.deleted.length} 条远端删除
              </span>
            )}
          </div>
          <details className="rt-disclosure" open>
            <summary>查看预览记录</summary>
            {current.records.map((item) => (
              <RecordView key={item.id} item={item} />
            ))}
            {current.deleted.map((key) => (
              <p key={key}>
                远端已删除 ·{" "}
                {work.bibliography.find(
                  (item) =>
                    item.key === key && item.library === current.library,
                )?.title ?? key}
              </p>
            ))}
          </details>
          <div className="rt-row">
            <button
              className="btn btn-primary"
              onClick={async () => {
                if (await save("bibApply", { token: current.token }))
                  show(undefined);
              }}
            >
              确认导入
            </button>
            <button className="btn" onClick={() => show(undefined)}>
              取消
            </button>
          </div>
        </div>
      )}
      {work.bibHistory.length > 0 && (
        <details className="rt-disclosure">
          <summary>最近导入记录（{work.bibHistory.length}）</summary>
          {work.bibHistory.map((entry) => (
            <p className="mono" key={entry.revision}>
              r{entry.revision} · {entry.library} · {entry.records} 条{" "}
              {entry.version !== null && "· v" + entry.version}
            </p>
          ))}
        </details>
      )}
    </section>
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
  const conflicts = Object.entries(work.bibConflicts);
  const records = work.bibliography.filter((item) =>
    [item.title, item.author, item.doi, item.library]
      .join(" ")
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  return (
    <div className="rt-stack">
      <div className="rt-intro">
        <div>
          <h3 className="rt-section-title">书目管理</h3>
          <p className="rt-section-desc">
            导入 Zotero JSON / CSL-JSON 或读取外部元数据，并绑定到具体原文版本；更改绑定会重置相关审查。
          </p>
        </div>
        <div className="rt-row">
          <span className="badge mono">{work.bibliography.length} 条</span>
          {conflicts.length > 0 && (
            <span className="badge badge-stale mono">
              {conflicts.length} 冲突
            </span>
          )}
        </div>
      </div>

      <Connectors s={s} save={save} report={report} />

      <section className="rt-card rt-stack">
        <div className="rt-card-head">
          <h4>本地 JSON 导入</h4>
          <span className="badge">限 2000 条 / 4 MB</span>
        </div>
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
            导入 Zotero JSON 或 CSL-JSON。书目仅提供出版信息，摘录需另行导入原文。
          </p>
          <div className="rt-row">
            <input
              className="rt-flex"
              name="library"
              required
              placeholder="书目库名称"
              maxLength={100}
            />
            <input type="file" name="file" accept=".json,.csljson" required />
            <button className="btn">导入书目</button>
          </div>
        </form>
      </section>

      {conflicts.map(([id, incoming]) => {
        const old = work.bibliography.find((item) => item.id === id);
        return (
          <section key={id} className="rt-card rt-alert-card rt-stack">
            <div className="rt-card-head">
              <h4>书目冲突</h4>
              <span className="badge badge-stale">待裁定</span>
            </div>
            <div className="rt-twoway">
              <div className="rt-diff-box">
                <small>当前记录</small>
                {old ? <RecordView item={old} /> : <p>无</p>}
              </div>
              <div className="rt-diff-box">
                <small>新导入记录</small>
                <RecordView item={incoming} />
              </div>
            </div>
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
                className="btn btn-primary"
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

      <section className="rt-card rt-stack">
        <div className="rt-card-head">
          <h4>书目记录与原文绑定</h4>
          <span className="badge mono">{records.length} 条</span>
        </div>
        {!work.bibliography.length ? (
          <div className="rt-empty">
            <BookText size={20} aria-hidden="true" />
            <strong>尚未导入书目记录</strong>
            <p>可通过上方 Zotero / Crossref 连接器预览，或上传本地 CSL-JSON 文件。</p>
          </div>
        ) : (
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
                  className="btn btn-sm"
                  onClick={() => void save("bibBind", { source, id: "" })}
                >
                  解除绑定
                </button>
              )}
              <input
                type="search"
                className="rt-flex"
                placeholder="检索标题、作者或 DOI"
                value={query}
                onChange={(e) => search(e.target.value)}
              />
            </div>
            <small>
              绑定后，脚注与书目采用所选出版信息，保留原文版本及行号。
            </small>
            <div className="rt-list">
              {records.map((item) => (
                <div key={item.id} className="rt-item-card rt-row">
                  <div className="rt-flex">
                    <RecordView item={item} />
                  </div>
                  <button
                    className={`btn btn-sm ${
                      linked === item.id ? "btn-primary" : ""
                    }`}
                    disabled={
                      !source ||
                      item.removed ||
                      linked === item.id ||
                      !!work.bibConflicts[item.id]
                    }
                    onClick={() =>
                      void save("bibBind", { source, id: item.id })
                    }
                  >
                    {linked === item.id ? "已绑定" : "绑定所选原文"}
                  </button>
                </div>
              ))}
            </div>
          </>
        )}
      </section>
    </div>
  );
}
