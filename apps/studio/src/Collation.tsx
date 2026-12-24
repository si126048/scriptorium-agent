import { useMemo } from "react";
import type { Evidence } from "./contracts/studio-contract";

// Longest common subsequence over Unicode code points. Each excerpt is capped
// at 3000 code points by the host. Offsets match the stored half-open spans.
function align(left: string, right: string) {
  const a = Array.from(left),
    b = Array.from(right),
    width = b.length + 1;
  const matrix = new Uint16Array((a.length + 1) * width);
  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      const k = i * width + j;
      matrix[k] =
        a[i] === b[j]
          ? 1 + matrix[k + width + 1]!
          : Math.max(matrix[k + 1]!, matrix[k + width]!);
    }
  }
  const runs: {
    same: boolean;
    left: string;
    right: string;
    x: number;
    y: number;
  }[] = [];
  let i = 0,
    j = 0;
  while (i < a.length || j < b.length) {
    const same = a[i] === b[j];
    if (runs.at(-1)?.same !== same)
      runs.push({ same, left: "", right: "", x: i, y: j });
    const r = runs[runs.length - 1]!;
    const k = i * width + j;
    if (same) {
      r.left += a[i++];
      r.right += b[j++];
    } else if (
      j === b.length ||
      (i < a.length && matrix[k + width]! >= matrix[k + 1]!)
    )
      r.left += a[i++];
    else r.right += b[j++];
  }
  return runs;
}

export function Collation({
  a,
  b,
  append,
}: {
  a: Evidence;
  b: Evidence;
  append: (s: string) => void;
}) {
  const runs = useMemo(() => align(a.quote, b.quote), [a.quote, b.quote]);
  const changes = runs.filter((r) => !r.same);
  return (
    <section className="rt-item-card rt-stack">
      <div className="rt-row">
        <strong>逐字对读</strong>
        <span
          className={`badge mono ${
            changes.length ? "badge-warning" : "badge-matched"
          }`}
        >
          {changes.length} 处差异
        </span>
      </div>
      <small>
        按勾选顺序排列，保留标点与空格。增删方向仅表示两段文字的差别。
      </small>
      <div className="rt-collation-grid">
        {(["left", "right"] as const).map((side) => (
          <div className="rt-collation-line" key={side}>
            <span className="rt-collation-tag">
              {side === "left" ? "甲" : "乙"}
            </span>
            <div className="rt-collation-text">
              {runs.map((r, i) =>
                r.same ? (
                  r[side]
                ) : side === "left" ? (
                  <del className="rt-diff-del" key={i}>
                    {r.left}
                  </del>
                ) : (
                  <ins className="rt-diff-ins" key={i}>
                    {r.right}
                  </ins>
                ),
              )}
            </div>
          </div>
        ))}
      </div>
      {changes.length > 0 && (
        <details className="rt-disclosure">
          <summary>查看异文位置，选取一处写入主张</summary>
          <div className="rt-stack">
            {changes.slice(0, 100).map((r, i) => {
              const message =
                "甲文第 " +
                (a.start + r.x + 1) +
                " 字处" +
                (r.left ? "作「" + r.left + "」" : "无对应文字") +
                "，乙文第 " +
                (b.start + r.y + 1) +
                " 字处" +
                (r.right ? "作「" + r.right + "」" : "无对应文字") +
                "。";
              return (
                <button
                  type="button"
                  className="btn rt-wrap-btn"
                  key={i}
                  onClick={() => append(message)}
                >
                  {message}
                </button>
              );
            })}
            {changes.length > 100 && (
              <small>仅列出前 100 处，请缩小选段。</small>
            )}
          </div>
        </details>
      )}
    </section>
  );
}
