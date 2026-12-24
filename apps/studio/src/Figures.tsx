import { useEffect, useState } from "react";
import { ChartNoAxesCombined } from "lucide-react";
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
    <details className="rt-card rt-disclosure" open>
      <summary>
        <span>{figure.caption}</span>{" "}
        <span
          className={`badge ${
            figure.status === "stale"
              ? "badge-stale"
              : figure.review
                ? "badge-matched"
                : "badge-pending"
          }`}
        >
          {figure.status === "stale"
            ? "来源失效"
            : figure.review
              ? "已审"
              : "草稿"}
        </span>
      </summary>
      <div className="rt-stack">
        <p>
          “{figure.term}” ·{" "}
          {figure.metric === "matches" ? "出现次数" : "每万字符频次"} ·{" "}
          <span className="mono">r{figure.revision}</span>
        </p>
        <div className="rt-table-wrap">
          <table className="rt-table">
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
                    {i + 1}. {row.edition}
                  </td>
                  <td className="mono">{row.characters}</td>
                  <td className="mono">{row.matches}</td>
                  <td className="mono">{row.per10000}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <small>{figure.alt}</small>
        {figure.review && (
          <div className="rt-item-card">
            <small>
              已审查 · {figure.review.name} · {figure.review.note}
            </small>
          </div>
        )}
        {figure.status !== "stale" && (
          <>
            <div className="rt-row">
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={loading}
                onClick={() => void render("plotPng")}
              >
                {loading ? "正在绘图…" : "预览 PNG"}
              </button>
              {["Svg", "Pdf", "Zip"].map((ext) => (
                <button
                  type="button"
                  key={ext}
                  className="btn btn-sm"
                  disabled={loading}
                  onClick={() => void render("plot" + ext)}
                >
                  {ext === "Zip" ? "私有复现包 ZIP" : ext.toUpperCase()}
                </button>
              ))}
            </div>
            {preview && (
              <div className="rt-stack">
                <div className="rt-figure-frame">
                  <img src={preview.url} alt={figure.alt} />
                </div>
                <div className="rt-row">
                  <a
                    className="btn btn-sm"
                    href={preview.url}
                    download={"Scriptorium-" + figure.id + ".png"}
                  >
                    保存 PNG
                  </a>
                  <span className="rt-muted mono">
                    SHA-256: {preview.hash.slice(0, 12)}…
                  </span>
                </div>
                <form
                  className="rt-item-card rt-stack"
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
                  <button className="btn">确认审查</button>
                </form>
              </div>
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
      <div className="rt-intro">
        <div>
          <h3 className="rt-section-title">科研图形</h3>
          <p className="rt-section-desc">
            统计跨版本术语出现次数与每万字符频次，导出 Matplotlib
            矢量图及可复现数据包。
          </p>
        </div>
        <span className="badge mono">{s.work!.figures.length} 幅图形</span>
      </div>

      <form
        className="rt-card rt-stack"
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
            className="rt-flex"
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
              <span>
                {src.title} · {src.edition}
              </span>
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

      {!s.work!.figures.length ? (
        <div className="rt-empty">
          <ChartNoAxesCombined size={20} aria-hidden="true" />
          <strong>尚未生成科研图形</strong>
          <p>选择至少一个版本并填写术语与图题后，即可计算频次并渲染 PNG/SVG/PDF。</p>
        </div>
      ) : (
        <>
          <small>私有复现包含所选版本的完整正文。</small>
          {[...s.work!.figures].reverse().map((figure) => (
            <Plot key={figure.id} {...desk} figure={figure} />
          ))}
        </>
      )}

      <FigureIrSection {...desk} />
    </div>
  );
}

type FigureIr = NonNullable<Work["figureIrs"]>[number];

function FigureIrCard({ fig, s, report, save }: Desk & { fig: FigureIr }) {
  const [preview, setPreview] = useState<{ url: string; hash: string }>();
  const [loading, setLoading] = useState(false);
  useEffect(
    () => () => {
      if (preview) URL.revokeObjectURL(preview.url);
    },
    [preview],
  );
  async function fetchExport(format: string) {
    setLoading(true);
    report("");
    try {
      const blob = await act<Blob>(s, "export", { format, figure: fig.id });
      if (format === "figureIrSvg") {
        const digest = await crypto.subtle.digest(
          "SHA-256",
          await blob.arrayBuffer(),
        );
        const hash = Array.from(new Uint8Array(digest), (v) =>
          v.toString(16).padStart(2, "0"),
        ).join("");
        setPreview({
          url: URL.createObjectURL(new Blob([blob], { type: "image/svg+xml" })),
          hash,
        });
      } else {
        const ext =
          format === "figureIrTikz"
            ? "tex"
            : format === "figureIrJson"
              ? "json"
              : "zip";
        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = `Scriptorium-FigureIR-${fig.id}.${ext}`;
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 30000);
      }
    } catch (error) {
      report(String(error));
    } finally {
      setLoading(false);
    }
  }
  return (
    <details className="rt-card rt-disclosure">
      <summary>
        <span>{fig.caption}</span>{" "}
        <span className="badge mono">{fig.figure_type}</span>{" "}
        <span
          className={`badge ${
            fig.status === "stale"
              ? "badge-stale"
              : fig.status === "reviewed"
                ? "badge-matched"
                : "badge-pending"
          }`}
        >
          {fig.status === "stale"
            ? "来源失效"
            : fig.status === "reviewed"
              ? "已审"
              : "草稿"}
        </span>
      </summary>
      <div className="rt-stack">
        <small className="mono">
          {fig.snapshot_id} · sha256:{fig.data_hash.slice(0, 12)} ·{" "}
          {fig.nodes.length} 节点 / {fig.edges.length} 边
        </small>
        {fig.review && (
          <div className="rt-item-card">
            <small>
              已审查 · {fig.review.name} · {fig.review.note}
            </small>
          </div>
        )}
        {fig.status !== "stale" && (
          <>
            <div className="rt-row">
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={loading}
                onClick={() => void fetchExport("figureIrSvg")}
              >
                {loading ? "生成中…" : "预览净化 SVG"}
              </button>
              <button
                type="button"
                className="btn btn-sm"
                disabled={loading}
                onClick={() => void fetchExport("figureIrTikz")}
              >
                TikZ (.tex)
              </button>
              <button
                type="button"
                className="btn btn-sm"
                disabled={loading}
                onClick={() => void fetchExport("figureIrJson")}
              >
                JSON IR
              </button>
              <button
                type="button"
                className="btn btn-sm"
                disabled={loading}
                onClick={() => void fetchExport("figureIrZip")}
              >
                清单包 ZIP
              </button>
            </div>
            {preview && (
              <div className="rt-stack">
                <div className="rt-figure-frame">
                  <img src={preview.url} alt={fig.alt_text} />
                </div>
                <form
                  className="rt-item-card rt-stack"
                  onSubmit={(event) => {
                    event.preventDefault();
                    void save("figureIrReview", {
                      ...Object.fromEntries(new FormData(event.currentTarget)),
                      figure: fig.id,
                      hash: preview.hash,
                    });
                  }}
                >
                  <input required name="name" placeholder="审查人" />
                  <textarea
                    required
                    name="note"
                    placeholder="核对节点来源、图例与 SVG 哈希"
                  />
                  <button className="btn">确认 Figure IR 审查</button>
                </form>
              </div>
            )}
          </>
        )}
      </div>
    </details>
  );
}

function FigureIrSection(desk: Desk) {
  const { s, save } = desk;
  const list = s.work?.figureIrs ?? [];
  return (
    <section className="rt-card rt-stack">
      <div className="rt-card-head">
        <h4>Figure IR v2（论证图 / 版本时间轴）</h4>
        <span className="badge mono">{list.length} 份 IR</span>
      </div>
      <form
        className="rt-stack"
        onSubmit={async (event) => {
          event.preventDefault();
          const form = event.currentTarget;
          if (
            await save(
              "figureIrCreate",
              Object.fromEntries(new FormData(form)),
            )
          ) {
            form.reset();
          }
        }}
      >
        <div className="rt-row">
          <select name="type" aria-label="Figure IR 类型">
            <option value="argument_graph">论证关系图 (argument_graph)</option>
            <option value="version_timeline">版本时间轴 (version_timeline)</option>
          </select>
          <input
            className="rt-flex"
            required
            name="caption"
            maxLength={120}
            placeholder="图题（单行）"
          />
        </div>
        <input
          required
          name="alt"
          maxLength={400}
          placeholder="替代文本，说明节点关系与数据来源"
        />
        <button className="btn btn-primary">生成 Figure IR v2</button>
      </form>
      {[...list].reverse().map((fig) => (
        <FigureIrCard key={fig.id} {...desk} fig={fig} />
      ))}
    </section>
  );
}
