import { useEffect, useState } from "react";
import { Download, Network } from "lucide-react";
import { act } from "./adapters/runtime";
import type { Desk } from "./ResearchBar";
import type { Evidence } from "./contracts/studio-contract";

const types: Record<string, string> = {
  version: "版本",
  author: "作者",
  claim: "主张",
  objection: "异议",
  reply: "回应",
  evidence: "引文",
  cites: "引用",
  located: "出自",
  attributed: "署名",
  objects: "质疑",
  answers: "回应",
  supports: "支持",
  challenges: "反驳",
  depends: "依赖",
  distinguishes: "区分",
};
type Node = { id: string; label: string; kind: string; status: string };
type Edge = {
  id: string;
  source: string;
  target: string;
  kind: string;
  detail: null | {
    id: string;
    stale: boolean;
    note: string;
    author: string;
    revision: number;
    method: string;
  };
};
type Diff<T> = { added: T[]; removed: T[]; changed: { before: T; after: T }[] };
type Graph = {
  nodes: Node[];
  edges: Edge[];
  diff?: { nodes: Diff<Node>; edges: Diff<Edge> };
  analysis: {
    metrics: Record<
      string,
      {
        incoming: number;
        outgoing: number;
        betweenness: number;
        community: number;
      }
    >;
    path: string[] | null;
    components: string[][];
    bridges: string[][];
    version: string;
  };
  scope: { kinds: string[]; nodes: number; edges: number };
};
const short = (value: string) =>
  Array.from(value).slice(0, 29).join("") + (value.length > 29 ? "…" : "");

function Relations({ s, save }: Desk) {
  const claims = s.claims.filter((c) => c.status !== "stale");
  if (claims.length < 2) return null;
  return (
    <details className="rt-card rt-disclosure">
      <summary>建立主张关系</summary>
      <form
        className="rt-stack"
        onSubmit={async (e) => {
          e.preventDefault();
          const form = e.currentTarget;
          if (await save("link", Object.fromEntries(new FormData(form))))
            form.reset();
        }}
      >
        <div className="rt-row">
          {["source", "target"].map((field, i) => (
            <label key={field} className="rt-flex">
              {i ? "目标" : "起点"}
              <select name={field} required>
                <option value="">选择主张</option>
                {claims.map((c) => (
                  <option value={c.id} key={c.id}>
                    {short(c.text)}
                  </option>
                ))}
              </select>
            </label>
          ))}
          <select name="kind" aria-label="关系类型">
            {["supports", "challenges", "depends", "distinguishes"].map((k) => (
              <option key={k} value={k}>
                {types[k]}
              </option>
            ))}
          </select>
        </div>
        <input
          required
          name="author"
          placeholder="关系提出者"
          maxLength={100}
        />
        <textarea
          required
          name="note"
          placeholder="解释这条关系的依据"
          maxLength={1200}
        />
        <button className="btn btn-primary">保存关系</button>
      </form>
    </details>
  );
}

export function ResearchGraph(desk: Desk & { locate: (e: Evidence) => void }) {
  const { s, save, report, locate } = desk;
  const [graph, show] = useState<Graph>();
  const [focus, select] = useState("");
  const [kind, filter] = useState("");
  const [baseline, compare] = useState("");
  const [target, route] = useState("");
  const [query, search] = useState("");
  const [loading, wait] = useState(false);
  const [failed, fail] = useState(false);
  const revision = s.run.revision;
  useEffect(() => {
    let current = true;
    show(undefined);
    fail(false);
    route("");
    act<Graph>(s, "topology")
      .then((g) => {
        if (current) {
          show(g);
          filter("");
          compare("");
        }
      })
      .catch((e) => {
        if (current) {
          fail(true);
          report(String(e));
        }
      });
    return () => {
      current = false;
    };
  }, [s, report]);
  if (!graph) {
    return (
      <div className="rt-empty">
        <Network size={20} aria-hidden="true" />
        <strong>{failed ? "图谱载入失败" : "正在载入研究图谱…"}</strong>
        <p>{failed ? "请检查本地 host 连接后重试。" : "正在读取节点、有向边与拓扑指标。"}</p>
      </div>
    );
  }
  const { nodes, edges, analysis, scope, diff } = graph;
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const active =
    byId.get(focus) ?? nodes.find((n) => n.kind === "claim") ?? nodes[0];
  if (!active) {
    return (
      <div className="rt-empty">
        <Network size={20} aria-hidden="true" />
        <strong>尚无可分析的图谱节点</strong>
        <p>导入文献并摘录原文、建立主张后，可在这里查看研究关系与拓扑结构。</p>
      </div>
    );
  }
  const metric = analysis.metrics[active.id];
  const related = edges.filter(
    (e) =>
      (!kind || e.kind === kind) &&
      (e.source === active.id || e.target === active.id),
  );
  const visible = nodes.filter((n) =>
    n.label.toLowerCase().includes(query.toLowerCase()),
  );
  const label = (id: string) =>
    types[byId.get(id)!.kind] + " · " + short(byId.get(id)!.label);
  function go(id: string) {
    select(id);
    route("");
    search("");
  }
  async function calculate() {
    wait(true);
    report("");
    try {
      show(
        await act<Graph>(s, "topology", {
          baseline,
          kinds: kind ? [kind] : [],
          path: target ? [active!.id, target] : [],
        }),
      );
    } catch (e) {
      report(String(e));
    } finally {
      wait(false);
    }
  }
  const evidence = s.evidence.find((e) => "E" + e.id === active.id);
  function download() {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(
      new Blob([JSON.stringify(graph, null, 2)], { type: "application/json" }),
    );
    link.download = "research-graph-r" + revision + ".json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }
  return (
    <div className="rt-stack">
      <div className="rt-intro">
        <div>
          <h3 className="rt-section-title">研究图谱</h3>
          <p className="rt-section-desc">
            沿版本、引文、主张、异议与回应逐层追溯关系；中心性仅描述网络结构，不构成哲学裁定。
          </p>
        </div>
        <span className="badge mono">
          {nodes.length} 节点 · {edges.length} 关系
        </span>
      </div>

      <Relations {...desk} />

      <div className="rt-card rt-stack">
        <div className="rt-row">
          <input
            type="search"
            placeholder="筛选节点"
            value={query}
            onChange={(e) => search(e.target.value)}
          />
          <select
            className="rt-flex"
            aria-label="图谱节点"
            value={active.id}
            onChange={(e) => go(e.target.value)}
          >
            {visible.map((n) => (
              <option key={n.id} value={n.id}>
                {label(n.id)}
              </option>
            ))}
          </select>
        </div>

        <div className="rt-graph">
          {(["source", "target"] as const).map((side) => {
            const items = related.filter((edge) => edge[side] !== active.id);
            return (
              <div key={side} className="rt-stack">
                <small className="rt-graph-col-label">
                  {side === "source" ? "指向当前节点" : "当前节点指向"}
                </small>
                {!items.length && (
                  <div className="rt-empty-inline">无</div>
                )}
                {items.map((edge) => (
                  <button
                    type="button"
                    key={edge.id}
                    className="btn btn-sm"
                    onClick={() => go(edge[side])}
                  >
                    {side === "source"
                      ? label(edge.source) + " → " + types[edge.kind]
                      : types[edge.kind] + " → " + label(edge.target)}
                    {edge.detail?.stale ? " · 待复核" : ""}
                  </button>
                ))}
              </div>
            );
          })}
          <section className="rt-graph-focus">
            <div className="rt-row">
              <span className="badge badge-runtime">{types[active.kind]}</span>
              <span
                className={`badge mono ${
                  active.status === "stale" ? "badge-stale" : ""
                }`}
              >
                {active.status === "stale" ? "已失效" : active.id}
              </span>
            </div>
            <p>{active.label}</p>
            {evidence?.status === "matched" && (
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => locate(evidence)}
              >
                回查原文 · 第 {evidence.line} 行
              </button>
            )}
            {metric && (
              <div className="rt-metric-row">
                <span className="badge mono">入度 {metric.incoming}</span>
                <span className="badge mono">出度 {metric.outgoing}</span>
                <span className="badge mono">中介 {metric.betweenness}</span>
                <span className="badge mono">社区 {metric.community}</span>
              </div>
            )}
          </section>
        </div>

        <div className="rt-row rt-graph-controls">
          <select
            aria-label="关系筛选"
            value={kind}
            onChange={(e) => filter(e.target.value)}
          >
            <option value="">全部关系</option>
            {[...new Set(edges.map((e) => e.kind))].map((k) => (
              <option key={k} value={k}>
                {types[k]}
              </option>
            ))}
          </select>
          <select
            aria-label="路径终点"
            className="rt-flex"
            value={target}
            onChange={(e) => route(e.target.value)}
          >
            <option value="">选择路径终点</option>
            {nodes
              .filter((n) => n.id !== active.id && n.status !== "stale")
              .map((n) => (
                <option key={n.id} value={n.id}>
                  {label(n.id)}
                </option>
              ))}
          </select>
          <select
            aria-label="对照版本"
            value={baseline}
            onChange={(e) => compare(e.target.value)}
          >
            <option value="">对照修订</option>
            {s.events
              .filter((e) => e.revision !== revision)
              .map((e) => (
                <option key={e.revision} value={e.revision}>
                  r{e.revision} · {e.label}
                </option>
              ))}
          </select>
          <button
            type="button"
            className="btn btn-primary"
            disabled={loading || (!!target && !metric)}
            onClick={() => void calculate()}
          >
            计算
          </button>
          <button type="button" className="btn" onClick={download}>
            <Download size={13} aria-hidden="true" />
            导出分析 JSON
          </button>
        </div>
        <small>
          r{revision} ·{" "}
          {scope.kinds.map((k) => types[k]).join("、") || "全部有效关系"} ·{" "}
          {scope.nodes} 个节点 · {scope.edges}{" "}
          条边。按方向计算路径和中心性，社区与桥接按无向关系计算。
        </small>
      </div>

      {analysis.path && (
        <div className="rt-card rt-row">
          {analysis.path.length
            ? analysis.path.map((id, i) => (
                <button
                  type="button"
                  key={id}
                  className="btn btn-sm"
                  onClick={() => go(id)}
                >
                  {i ? "→ " : ""}
                  {label(id)}
                </button>
              ))
            : "无有向路径"}
        </div>
      )}

      {diff && (
        <details className="rt-card rt-disclosure" open>
          <summary>修订差异</summary>
          {(["nodes", "edges"] as const).map((category) => {
            const changes = diff[category];
            return (
              <div key={category} className="rt-stack">
                <div className="rt-row">
                  <strong>{category === "nodes" ? "节点" : "关系"}</strong>
                  <span className="badge badge-matched mono">
                    新增 {changes.added.length}
                  </span>
                  <span className="badge badge-stale mono">
                    移除 {changes.removed.length}
                  </span>
                  <span className="badge badge-warning mono">
                    修改 {changes.changed.length}
                  </span>
                </div>
                {[
                  ...changes.added,
                  ...changes.removed,
                  ...changes.changed.map((c) => c.after),
                ].map((item) => (
                  <p key={item.id}>
                    {types[item.kind]} ·{" "}
                    {"label" in item
                      ? item.label
                      : item.source + " → " + item.target}
                  </p>
                ))}
              </div>
            );
          })}
        </details>
      )}

      <details className="rt-card rt-disclosure">
        <summary>
          强连通分量 {analysis.components.length} · 桥接边{" "}
          {analysis.bridges.length}
        </summary>
        {[...analysis.components, ...analysis.bridges].map((group, i) => (
          <div className="rt-row" key={i}>
            {group.map((id) => (
              <button
                type="button"
                key={id}
                className="btn btn-sm"
                onClick={() => go(id)}
              >
                {label(id)}
              </button>
            ))}
          </div>
        ))}
      </details>

      <section className="rt-card rt-stack">
        <div className="rt-card-head">
          <h4>直接关系</h4>
          <span className="badge mono">{related.length} 条</span>
        </div>
        {!related.length ? (
          <div className="rt-empty-inline">当前筛选下无直接连接。</div>
        ) : (
          <div className="rt-list">
            {related.map((edge) => {
              const outgoing = edge.source === active.id;
              const other = outgoing ? edge.target : edge.source;
              return (
                <div key={edge.id} className="rt-item-card rt-stack">
                  <div className="rt-row">
                    <span className="badge mono rt-graph-edge-badge">
                      {outgoing ? "→" : "←"} {types[edge.kind]}
                    </span>
                    <button
                      type="button"
                      className="btn btn-sm rt-flex"
                      style={{ justifyContent: "flex-start" }}
                      onClick={() => go(other)}
                    >
                      {label(other)}
                    </button>
                    {edge.detail && (
                      <button
                        type="button"
                        className="btn btn-sm btn-danger"
                        onClick={() =>
                          void save("unlink", { id: edge.detail!.id })
                        }
                      >
                        移除关系
                      </button>
                    )}
                  </div>
                  {edge.detail && (
                    <small>
                      {edge.detail.stale ? "待复核 · " : ""}
                      {edge.detail.author} · r{edge.detail.revision} ·{" "}
                      {edge.detail.method} · {edge.detail.note}
                    </small>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
