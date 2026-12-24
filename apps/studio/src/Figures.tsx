import { useEffect, useState } from "react";
import { act, type Work } from "./adapters/runtime";
import type { Desk } from "./ResearchBar";

type Figure = Work["figures"][number];

function Plot({ figure, s, report, save }: Desk & { figure: Figure }) {
  const [preview, show] = useState<{ url: string; hash: string }>();
  const [loading, wait] = useState(false);
  useEffect(
    () => () => {
      if (preview) URL.revokeObjectURL(preview.url);
    },
    [preview],
  );
  async function render(format: string) {
    wait(true);
    report("");
    try {
      const blob = await act<Blob>(s, "export", { format, figure: figure.id });
      if (format === "plotPng") {
        const digest = await crypto.subtle.digest(
          "SHA-256",
          await blob.arrayBuffer(),
        );
        const hash = Array.from(new Uint8Array(digest), (v) =>
          v.toString(16).padStart(2, "0"),
        ).join("");
        show({
          url: URL.createObjectURL(new Blob([blob], { type: "image/png" })),
          hash,
        });
      } else {
        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download =
          "Scriptorium-" + figure.id + "." + format.slice(4).toLowerCase();
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 30000);
      }
    } catch (error) {
      report(String(error));
    } finally {
      wait(false);
    }
  }
  return (
    <details className="rt-item">
      <summary>
        {figure.caption} ·{" "}
        {figure.status === "stale"
          ? "来源失效"
          : figure.review
            ? "已审"
            : "草稿"}
      </summary>
      <div className="rt-stack">
        <p>
          “{figure.term}” ·{" "}
          {figure.metric === "matches" ? "出现次数" : "每万字符频次"} · r
          {figure.revision}
        </p>
        <table>
          <thead>
            <tr>
              <th>版本</th>
              <th>字符</th>
              <th>次数</th>
              <th>每万字符</th>
            </tr>
          </thead>
          <tbody>
            {figure.rows.map((row, i) => (
              <tr key={row.source}>
                <td>
                  {i + 1} {row.edition}
                </td>
                <td>{row.characters}</td>
                <td>{row.matches}</td>
                <td>{row.per10000}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p>{figure.alt}</p>
        {figure.review && (
          <p>
            {figure.review.name} · {figure.review.note}
          </p>
        )}
        {figure.status !== "stale" && (
          <>
            <div className="rt-row">
              <button
                className="btn"
                disabled={loading}
                onClick={() => void render("plotPng")}
              >
                {loading ? "正在绘图…" : "预览 PNG"}
              </button>
              {["Svg", "Pdf", "Zip"].map((ext) => (
                <button
                  key={ext}
                  className="btn"
                  disabled={loading}
                  onClick={() => void render("plot" + ext)}
                >
                  {ext === "Zip" ? "私有复现包 ZIP" : ext.toUpperCase()}
                </button>
              ))}
            </div>
            {preview && (
              <>
                <img
                  style={{ width: "100%" }}
                  src={preview.url}
                  alt={figure.alt}
                />
                <a
                  href={preview.url}
                  download={"Scriptorium-" + figure.id + ".png"}
                >
                  保存 PNG
                </a>
                <form
                  className="rt-stack"
                  onSubmit={(event) => {
                    event.preventDefault();
                    void save("plotReview", {
                      ...Object.fromEntries(new FormData(event.currentTarget)),
                      figure: figure.id,
                      hash: preview.hash,
                    });
                  }}
                >
                  <input required name="name" placeholder="审查人" />
                  <textarea
                    required
                    name="note"
                    placeholder="记录图题、数据、排版和字体的审查意见"
                  />
                  <button className="btn" disabled={loading}>
                    确认审查
                  </button>
                </form>
              </>
            )}
          </>
        )}
      </div>
    </details>
  );
}
export function Figures(desk: Desk) {
  const { s, save } = desk;
  const [selected, select] = useState<string[]>([]);
  const available = s.sources.filter(
    (src) => !s.work!.alerts.some((a) => a.id === src.id),
  );
  return (
    <div className="rt-stack">
      <form
        className="rt-stack"
        onSubmit={(event) => {
          event.preventDefault();
          void save("plot", {
            ...Object.fromEntries(new FormData(event.currentTarget)),
            sources: selected,
          });
        }}
      >
        <div className="rt-row">
          <input
            required
            name="term"
            placeholder="术语或连续原文"
            maxLength={100}
          />
          <select name="metric" aria-label="统计指标">
            <option value="matches">出现次数</option>
            <option value="per10000">每万字符频次</option>
          </select>
        </div>
        <small>
          按原文逐字匹配，区分大小写，重复命中不重叠。字符数包含空格和换行。
        </small>
        <div className="rt-choices">
          {available.map((src) => (
            <label key={src.id}>
              <input
                type="checkbox"
                checked={selected.includes(src.id)}
                disabled={selected.length >= 20 && !selected.includes(src.id)}
                onChange={(event) =>
                  select(
                    event.target.checked
                      ? [...selected, src.id]
                      : selected.filter((id) => id !== src.id),
                  )
                }
              />
              {src.title} · {src.edition}
            </label>
          ))}
        </div>
        <input required name="caption" maxLength={65} placeholder="图题" />
        <textarea
          required
          name="alt"
          maxLength={400}
          placeholder="替代文本，描述图中数据和主要差异"
        />
        <button className="btn btn-primary" disabled={!selected.length}>
          计算并保存图形
        </button>
      </form>
      {s.work!.figures.length > 0 && (
        <small>私有复现包含所选版本的完整正文。</small>
      )}
      {[...s.work!.figures].reverse().map((figure) => (
        <Plot key={figure.id} {...desk} figure={figure} />
      ))}
    </div>
  );
}
