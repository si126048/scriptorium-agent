import { useState } from "react";
import { CheckCircle2, ChevronDown, Download, RotateCcw, Sigma } from "lucide-react";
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

const toneClass: Record<string, string> = {
  verified: "badge-matched",
  counterexample: "badge-warning",
  inconsistent: "badge-stale",
  inapplicable: "",
  unavailable: "badge-pending",
  error: "badge-stale",
  stale: "badge-stale",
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
    <details
      className="rt-card rt-proof-card"
      open={proof.status === "verified" || proof.status === "counterexample"}
    >
      <summary className="rt-proof-summary">
        <span className={`badge ${toneClass[proof.status] ?? ""}`}>
          {proof.status === "verified" && (
            <CheckCircle2 size={11} aria-hidden="true" />
          )}
          {labels[proof.status] ?? proof.status}
        </span>
        <span className="rt-muted mono">r{proof.revision}</span>
        <span className="rt-flex rt-proof-title">
          {proof.snapshot.text.slice(0, 64)}
        </span>
        <ChevronDown size={15} className="rt-proof-chevron" aria-hidden="true" />
      </summary>
      <div className="rt-stack rt-proof-body">
        <p>{proof.snapshot.text}</p>
        <div className="rt-row rt-proof-meta">
          <span className="badge">{proof.review.reviewer}</span>
          <span className="rt-muted">{proof.review.note}</span>
        </div>
        {result && (
          <>
            <div className="rt-proof-sequent mono">
              {proof.premises?.join(" , ")} <span className="rt-turnstile">⊢</span>{" "}
              {proof.conclusion}
            </div>
            <div className="rt-symbol-grid">
              {Object.entries(proof.mapping ?? {}).map(([key, value]) => (
                <div className="rt-symbol-row" key={key}>
                  <span className="rt-symbol-key mono">{key}</span>
                  <span>{value}</span>
                </div>
              ))}
            </div>
            <small>
              共枚举 <strong className="mono">{result.assignments}</strong>{" "}
              种布尔赋值，其中{" "}
              <strong className="mono">{result.satisfying}</strong>{" "}
              种满足全部前提。
            </small>
            {result.counterexample && (
              <div className="rt-alert-card rt-counterexample">
                <strong>反例赋值</strong>
                <p className="mono">
                  {Object.entries(result.counterexample)
                    .map(([k, v]) => k + " = " + (v ? "真" : "假"))
                    .join("，")}
                </p>
              </div>
            )}
            <details className="rt-disclosure">
              <summary>Lean 源码与编译记录</summary>
              <pre className="rt-code">{result.code}</pre>
              {proof.result.compiler && (
                <small className="mono">{proof.result.compiler}</small>
              )}
              {proof.result.diagnostic && (
                <pre className="rt-code rt-code-diag">
                  {proof.result.diagnostic}
                </pre>
              )}
            </details>
          </>
        )}
        <div className="rt-row">
          {["error", "unavailable"].includes(proof.status) && (
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => void save("proofRetry", { id: proof.id })}
            >
              <RotateCcw size={13} aria-hidden="true" />
              重试编译
            </button>
          )}
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => void download()}
          >
            <Download size={13} aria-hidden="true" />
            导出记录 ZIP
          </button>
        </div>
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
  const proofs = s.work!.proofs;
  const verifiedCount = proofs.filter((p) => p.status === "verified").length;
  const counterCount = proofs.filter((p) => p.status === "counterexample").length;
  const inconsistentCount = proofs.filter((p) => p.status === "inconsistent").length;
  const selected = claims.find((c) => c.id === claim);
  return (
    <div className="rt-stack">
      <div className="rt-intro">
        <div>
          <h3 className="rt-section-title">形式化推理</h3>
          <p className="rt-section-desc">
            将命题逻辑前提与结论交给本地 Lean 4.19.0
            检验，检查反例、前提一致性与公理依赖。
          </p>
        </div>
        <div className="rt-row">
          <span className="badge mono">lean4:v4.19.0</span>
          {verifiedCount > 0 && (
            <span className="badge badge-matched mono">
              已证明 {verifiedCount}
            </span>
          )}
          {counterCount > 0 && (
            <span className="badge badge-warning mono">
              反例 {counterCount}
            </span>
          )}
          {inconsistentCount > 0 && (
            <span className="badge badge-stale mono">
              矛盾 {inconsistentCount}
            </span>
          )}
        </div>
      </div>

      <form
        className="rt-card rt-stack"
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
        <div className="rt-card-head">
          <h4>新建形式化检查</h4>
          <span className="badge mono">{claims.length} 条可用主张</span>
        </div>
        <select
          value={claim}
          required
          onChange={(e) => select(e.target.value)}
          aria-label="待形式化主张"
        >
          <option value="">选择待形式化的主张</option>
          {claims.map((c) => (
            <option key={c.id} value={c.id}>
              {c.text.slice(0, 68)}
            </option>
          ))}
        </select>
        {selected && (
          <>
            <div className="rt-item-card rt-stack">
              <p>{selected.text}</p>
              {s.evidence
                .filter((e) => selected.evidenceIds.includes(e.id))
                .map((e) => (
                  <blockquote key={e.id}>{e.quote}</blockquote>
                ))}
            </div>
            <label className="rt-checkbox-row">
              <input
                type="checkbox"
                checked={skip}
                onChange={(e) => setSkip(e.target.checked)}
              />
              <span>记录为不适合命题逻辑形式化</span>
            </label>
            {!skip && (
              <>
                <div className="rt-syntax-hint">
                  每行一条前提（最多 8 条），大写字母表示命题（最多 6 个）。运算符：
                  <code className="mono">!</code> 否定、
                  <code className="mono">&amp;</code> 且、
                  <code className="mono">|</code> 或、
                  <code className="mono">-&gt;</code> 蕴含，支持括号分组。
                </div>
                <textarea
                  required
                  className="mono"
                  value={premises}
                  maxLength={600}
                  placeholder={"前提，例如\nA\nA -> B"}
                  onChange={(e) => setPremises(e.target.value)}
                />
                <input
                  required
                  className="mono"
                  value={conclusion}
                  placeholder="结论，例如 B"
                  maxLength={160}
                  onChange={(e) => setConclusion(e.target.value)}
                />
                {symbols.length > 0 && (
                  <div className="rt-symbol-grid">
                    {symbols.map((key) => (
                      <div className="rt-symbol-input" key={key}>
                        <span className="rt-symbol-key mono">{key}</span>
                        <input
                          name={key}
                          required
                          maxLength={500}
                          placeholder={key + " 对应的自然语言命题"}
                        />
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}
            <div className="rt-row">
              <input
                className="rt-flex"
                name="reviewer"
                required
                placeholder="核对人"
                maxLength={100}
              />
            </div>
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
            <label className="rt-checkbox-row">
              <input
                name="confirmed"
                type="checkbox"
                checked={confirmed}
                onChange={(e) => confirm(e.target.checked)}
              />
              <span>
                我已核对{skip ? "不适用原因" : "符号与原文的对应关系"}
              </span>
            </label>
            <div className="rt-row">
              <button
                className="btn btn-primary"
                disabled={!confirmed || (!skip && symbols.length > 6)}
              >
                {skip ? "保存说明" : "检查推理并运行 Lean"}
              </button>
              <small>
                证明仅针对所填前提和结论。历史事实和文本解释由研究者判断。
              </small>
            </div>
          </>
        )}
      </form>

      <div className="rt-stack">
        <div className="rt-card-head">
          <h4>验证记录</h4>
          <span className="badge mono">{proofs.length} 条</span>
        </div>
        {!proofs.length ? (
          <div className="rt-empty">
            <Sigma size={20} aria-hidden="true" />
            <strong>尚未建立形式化记录</strong>
            <p>在上方选择一条有效主张，输入符号化前提与结论即可运行检验。</p>
          </div>
        ) : (
          [...proofs]
            .reverse()
            .map((proof) => (
              <Report key={proof.id} proof={proof} {...desk} />
            ))
        )}
      </div>
    </div>
  );
}
