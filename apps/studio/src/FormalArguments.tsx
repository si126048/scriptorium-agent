import { useState } from "react";
import type { Desk } from "./ResearchBar";
import { act, type Work } from "./adapters/runtime";

const labels: Record<string, string> = {
  verified: "Lean 已证明",
  counterexample: "发现反例",
  inconsistent: "前提不可同时成立",
  inapplicable: "不适用",
  unavailable: "缺少工具链",
  error: "编译失败",
  stale: "原主张或证据已变更",
};
type Proof = Work["proofs"][number];

function Report({
  proof,
  s,
  save,
  report,
}: Pick<Desk, "s" | "save" | "report"> & { proof: Proof }) {
  async function download() {
    try {
      const blob = await act<Blob>(s, "export", {
        format: "proof",
        id: proof.id,
      });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = "proof-" + proof.id + ".zip";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    } catch (err) {
      report(String(err));
    }
  }
  const result = proof.argument;
  return (
    <details className="rt-item">
      <summary>
        {labels[proof.status]} · r{proof.revision} ·{" "}
        {proof.snapshot.text.slice(0, 48)}
      </summary>
      <p>{proof.snapshot.text}</p>
      <p>
        {proof.review.reviewer} · {proof.review.note}
      </p>
      {result && (
        <>
          <p>
            {proof.premises?.join("，")} ⊢ {proof.conclusion}
          </p>
          {Object.entries(proof.mapping ?? {}).map(([key, value]) => (
            <p key={key}>
              {key} · {value}
            </p>
          ))}
          <small>
            共 {result.assignments} 种赋值，{result.satisfying} 种满足全部前提。
          </small>
          {result.counterexample && (
            <p>
              反例 ·{" "}
              {Object.entries(result.counterexample)
                .map(([k, v]) => k + " = " + (v ? "真" : "假"))
                .join("，")}
            </p>
          )}
          <details>
            <summary>Lean 源码与编译记录</summary>
            <pre>{result.code}</pre>
            <small>{proof.result.compiler}</small>
            <p>{proof.result.diagnostic}</p>
          </details>
        </>
      )}
      <div className="rt-row">
        {["error", "unavailable"].includes(proof.status) && (
          <button
            className="btn"
            onClick={() => void save("proofRetry", { id: proof.id })}
          >
            重试编译
          </button>
        )}
        <button className="btn" onClick={() => void download()}>
          导出记录 ZIP
        </button>
      </div>
    </details>
  );
}

export function FormalArguments(desk: Pick<Desk, "s" | "save" | "report">) {
  const { s, save } = desk;
  const [claim, select] = useState("");
  const [premises, setPremises] = useState("");
  const [conclusion, setConclusion] = useState("");
  const [skip, setSkip] = useState(false);
  const [confirmed, confirm] = useState(false);
  const symbols = [
    ...new Set((premises + conclusion).match(/[A-Z]/g) ?? []),
  ].sort();
  const claims = s.claims.filter((c) => c.status !== "stale");
  const selected = claims.find((c) => c.id === claim);
  return (
    <details className="rt-item">
      <summary>形式化推理 · {s.work!.proofs.length} 条记录</summary>
      <form
        className="rt-stack"
        onChange={(event) => {
          if (
            !(
              event.target instanceof HTMLInputElement &&
              event.target.name === "confirmed"
            )
          )
            confirm(false);
        }}
        onSubmit={async (event) => {
          event.preventDefault();
          const form = event.currentTarget;
          const data = Object.fromEntries(new FormData(form));
          const mapping = Object.fromEntries(
            symbols.map((key) => [key, data[key]]),
          );
          if (
            await save("formalize", {
              claim,
              premises,
              conclusion,
              mapping,
              reviewer: data.reviewer,
              note: data.note,
              confirmed,
              inapplicable: skip,
            })
          ) {
            confirm(false);
          }
        }}
      >
        <select
          value={claim}
          required
          onChange={(e) => select(e.target.value)}
          aria-label="待形式化主张"
        >
          <option value="">选择待形式化的主张</option>
          {claims.map((c) => (
            <option key={c.id} value={c.id}>
              {c.text.slice(0, 60)}
            </option>
          ))}
        </select>
        {selected && (
          <>
            <p>{selected.text}</p>
            {s.evidence
              .filter((e) => selected.evidenceIds.includes(e.id))
              .map((e) => (
                <blockquote key={e.id}>{e.quote}</blockquote>
              ))}
            <label>
              <input
                type="checkbox"
                checked={skip}
                onChange={(e) => setSkip(e.target.checked)}
              />
              记录为不适合命题逻辑形式化
            </label>
            {!skip && (
              <>
                <small>
                  每行一条前提，最多八条。用大写字母表示命题，最多六个。!
                  表示否定，&amp; 表示且，| 表示或，-&gt;
                  表示蕴含。可用括号分组。
                </small>
                <textarea
                  required
                  value={premises}
                  maxLength={600}
                  placeholder={"前提，例如\nA\nA -> B"}
                  onChange={(e) => setPremises(e.target.value)}
                />
                <input
                  required
                  value={conclusion}
                  placeholder="结论，例如 B"
                  maxLength={160}
                  onChange={(e) => setConclusion(e.target.value)}
                />
                {symbols.map((key) => (
                  <input
                    name={key}
                    required
                    key={key}
                    maxLength={500}
                    placeholder={key + " 对应的自然语言命题"}
                  />
                ))}
              </>
            )}
            <input
              name="reviewer"
              required
              placeholder="核对人"
              maxLength={100}
            />
            <textarea
              required
              name="note"
              placeholder={
                skip
                  ? "说明不适用的原因"
                  : "说明前提、结论与原文的对应关系及局限"
              }
              maxLength={1200}
            />
            <label>
              <input
                name="confirmed"
                type="checkbox"
                checked={confirmed}
                onChange={(e) => confirm(e.target.checked)}
              />
              我已核对{skip ? "不适用原因" : "符号与原文的对应关系"}
            </label>
            <button
              className="btn btn-primary"
              disabled={!confirmed || (!skip && symbols.length > 6)}
            >
              {skip ? "保存说明" : "检查推理并运行 Lean"}
            </button>
            <small>
              证明仅针对所填前提和结论。历史事实和文本解释由研究者判断。
            </small>
          </>
        )}
      </form>
      {[...s.work!.proofs].reverse().map((proof) => (
        <Report key={proof.id} proof={proof} {...desk} />
      ))}
    </details>
  );
}
