import { useEffect, useState } from "react";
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
    <details>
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
        <button className="btn">保存关系</button>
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
  if (!graph) return <p>{failed ? "图谱载入失败" : "载入研究图谱…"}</p>;
  const { nodes, edges, analysis, scope, diff } = graph;
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const active =
    byId.get(focus) ?? nodes.find((n) => n.kind === "claim") ?? nodes[0];
  if (!active) return <p>导入文献并摘录原文后，可在这里查看研究关系。</p>;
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
      <Relations {...desk} />
      <div className="rt-row">
        <input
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
        <small>
          {nodes.length} 个节点 · {edges.length} 条关系
        </small>
      </div>
      <div className="rt-graph">
        {(["source", "target"] as const).map((side) => (
          <div key={side} className="rt-stack">
            <small>{side === "source" ? "指向当前节点" : "当前节点指向"}</small>
            {related
              .filter((edge) => edge[side] !== active.id)
              .map((edge) => (
                <button
                  key={edge.id}
                  className="btn"
                  onClick={() => go(edge[side])}
                >
                  {side === "source"
                    ? label(edge.source) + " → " + types[edge.kind]
                    : types[edge.kind] + " → " + label(edge.target)}
                  {edge.detail?.stale ? " · 待复核" : ""}
                </button>
              ))}
          </div>
        ))}
        <section className="rt-item">
          <strong>
            {types[active.kind]} ·{" "}
            {active.status === "stale" ? "已失效" : active.id}
          </strong>
          <p>{active.label}</p>
          {evidence?.status === "matched" && (
            <button className="btn" onClick={() => locate(evidence)}>
              回查原文 · 第 {evidence.line} 行
            </button>
          )}
          {metric && (
            <small>
              入度 {metric.incoming} · 出度 {metric.outgoing} · 中介中心性{" "}
              {metric.betweenness} · 社区 {metric.community}
            </small>
          )}
        </section>
      </div>
      <div className="rt-row">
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
          className="btn btn-primary"
          disabled={loading || (!!target && !metric)}
          onClick={() => void calculate()}
        >
          计算
        </button>
        <button className="btn" onClick={download}>
          导出分析 JSON
        </button>
      </div>
      <small>
        r{revision} ·{" "}
        {scope.kinds.map((k) => types[k]).join("、") || "全部有效关系"} ·{" "}
        {scope.nodes} 个节点 · {scope.edges}{" "}
        条边。按方向计算路径和中心性，社区与桥接按无向关系计算。中心性只反映网络结构。
      </small>
      {analysis.path && (
        <div className="rt-row">
          {analysis.path.length
            ? analysis.path.map((id, i) => (
                <button key={id} className="btn" onClick={() => go(id)}>
                  {i ? "→ " : ""}
                  {label(id)}
                </button>
              ))
            : "无有向路径"}
        </div>
      )}
      {diff && (
        <details open>
          <summary>修订差异</summary>
          {(["nodes", "edges"] as const).map((category) => {
            const changes = diff[category];
            return (
              <div key={category}>
                <strong>
                  {category === "nodes" ? "节点" : "关系"} · 新增{" "}
                  {changes.added.length} · 移除 {changes.removed.length} · 修改{" "}
                  {changes.changed.length}
                </strong>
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
      <details>
        <summary>
          强连通分量 {analysis.components.length} · 桥接边{" "}
          {analysis.bridges.length}
        </summary>
        {[...analysis.components, ...analysis.bridges].map((group, i) => (
          <div className="rt-row" key={i}>
            {group.map((id) => (
              <button key={id} className="btn" onClick={() => go(id)}>
                {label(id)}
              </button>
            ))}
          </div>
        ))}
      </details>
      <h3>直接关系</h3>
      {related.map((edge) => {
        const outgoing = edge.source === active.id;
        const other = outgoing ? edge.target : edge.source;
        return (
          <div key={edge.id} className="rt-item">
            <div className="rt-row">
              <span>
                {outgoing ? "→" : "←"} {types[edge.kind]}
              </span>
              <button className="btn rt-flex" onClick={() => go(other)}>
                {label(other)}
              </button>
              {edge.detail && (
                <button
                  className="btn"
                  onClick={() => void save("unlink", { id: edge.detail!.id })}
                >
                  移除关系
                </button>
              )}
            </div>
            {edge.detail && (
              <p>
                {edge.detail.stale ? "待复核 · " : ""}
                {edge.detail.author} · r{edge.detail.revision} ·{" "}
                {edge.detail.method} · {edge.detail.note}
              </p>
            )}
          </div>
        );
      })}
    </div>
  );
}
