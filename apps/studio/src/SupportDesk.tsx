import { useState, type FormEvent } from "react";
import "./SupportDesk.css";
import type { Desk } from "./ResearchBar";
import type { Snapshot } from "./contracts/studio-contract";

const relations = {
  supports: "支持",
  weakens: "削弱",
  qualifies: "限定",
  contextualizes: "背景",
  irrelevant: "无关",
};
const states = {
  proposed: "待复核",
  confirmed: "已确认",
  disputed: "有争议",
  stale: "已失效",
  unassessed: "未判定",
};
const kinds = {
  author_explicit: "作者明言",
  paraphrase: "转述",
  reconstruction: "重建",
  inference: "推论",
  hypothesis: "假说",
};
type Row = {
  claim: string;
  evidence: string;
  id?: string;
  state: keyof typeof states;
  relation: keyof typeof relations | "unassessed";
  claimType?: keyof typeof kinds;
  rationale?: string;
  reviewedBy?: string;
  reviewNote?: string;
  assessor?: { kind: string; id: string; model?: string };
  span?: [number, number];
  revision?: number;
  response?: { decision: string; by: string; note: string };
};
export type SupportReport = {
  covered: number;
  total: number;
  items: Row[];
  history: Row[];
  issues: { claim: string; evidence?: string; message: string }[];
};

function label(row: Row) {
  return (
    (row.relation === "unassessed" ? "" : relations[row.relation] + " · ") +
    states[row.state]
  );
}

function normalizeName(value: string) {
  return value.normalize("NFKC").toLocaleLowerCase().replace(/\s+/g, "");
}

function rowTone(row: Row): string {
  if (row.state === "confirmed" && row.relation === "supports") {
    return "badge-matched";
  }
  if (row.state === "disputed" || row.state === "stale") {
    return "badge-stale";
  }
  if (row.relation === "weakens" && !row.response) {
    return "badge-stale";
  }
  if (row.state === "confirmed") {
    return "badge-matched";
  }
  return "badge-warning";
}

function claimAuthorKeys(s: Snapshot, claimId: string): Set<string> {
  const keys = new Set<string>();
  const claim = s.claims.find((c) => c.id === claimId);
  if (claim?.author) keys.add(normalizeName(claim.author));
  const chapters = s.work?.paper?.chapters ?? [];
  for (const ch of chapters) {
    for (const lang of ["zh", "en"] as const) {
      const item = ch[lang];
      if (
        item.author &&
        item.paragraphs.some((para) => para.claimIds.includes(claimId))
      ) {
        keys.add(normalizeName(item.author));
      }
    }
  }
  return keys;
}

export function ParagraphSupport({
  s,
  claims,
  refs,
}: {
  s: Snapshot;
  claims: string[];
  refs: string[];
}) {
  const rows = s.work?.support?.items.filter(
    (r) => claims.includes(r.claim) && refs.includes(r.evidence),
  );
  if (!rows?.length) return null;
  return (
    <div className="sd-pill-row" aria-label="段落证据判定">
      {rows.map((row) => (
        <span
          key={row.claim + row.evidence}
          className={"badge " + rowTone(row)}
          title={row.rationale}
        >
          主张 {s.claims.findIndex((c) => c.id === row.claim) + 1} ·{" "}
          {row.evidence.slice(0, 6)} · {label(row)}
        </span>
      ))}
    </div>
  );
}

function RecordDetails({ row }: { row: Row }) {
  return (
    <>
      {row.rationale && (
        <p style={{ margin: 0, overflowWrap: "anywhere" }}>
          {row.claimType && <strong>{kinds[row.claimType]} · </strong>}
          {row.rationale}
        </p>
      )}
      {row.assessor && (
        <small className="sd-meta-line mono">
          提出 · {row.assessor.model ?? row.assessor.id} · r{row.revision}
        </small>
      )}
      {row.reviewedBy && (
        <small className="sd-meta-line">
          复核 · {row.reviewedBy} · {row.reviewNote}
        </small>
      )}
      {row.response && (
        <p style={{ margin: 0, overflowWrap: "anywhere" }}>
          <strong>
            {row.response.decision === "preserved" ? "保留分歧" : "已回应"} ·{" "}
            {row.response.by}
          </strong>{" "}
          · {row.response.note}
        </p>
      )}
    </>
  );
}

type FilterMode = "all" | "pendingReview" | "counterPending" | "confirmed";

function matchesFilter(row: Row, filter: FilterMode): boolean {
  if (filter === "all") return true;
  if (filter === "pendingReview") {
    return row.state === "unassessed" || row.state === "proposed" || row.state === "disputed" || row.state === "stale";
  }
  if (filter === "counterPending") {
    return row.relation === "weakens" && !row.response;
  }
  return row.state === "confirmed";
}

type Props = Pick<Desk, "s" | "save">;
function Decision({
  s,
  save,
  row,
  forceOpen,
}: Props & { row: Row; forceOpen?: boolean }) {
  const evidence = s.evidence.find((e) => e.id === row.evidence);
  const claim = s.claims.find((c) => c.id === row.claim);
  const [replace, setReplace] = useState(false);
  const [saveError, setSaveError] = useState("");
  const [spanStart, setSpanStart] = useState(0);
  const [spanEnd, setSpanEnd] = useState(() =>
    evidence ? Array.from(evidence.quote).length : 1,
  );
  const [reviewer, setReviewer] = useState("");

  if (!claim || !evidence) return null;
  const size = Array.from(evidence.quote).length;
  const extra = !claim.evidenceIds.includes(evidence.id);
  const pending = row.relation === "weakens" && !row.response;
  const calls = s.work!.calls.filter(
    (c) => c.completion === "complete" && c.refs?.includes(row.evidence),
  );
  const spanInvalid =
    !Number.isInteger(spanStart) ||
    !Number.isInteger(spanEnd) ||
    spanStart < 0 ||
    spanStart >= spanEnd ||
    spanEnd > size;
  const blockedAuthors = claimAuthorKeys(s, claim.id);
  const reviewerKey = normalizeName(reviewer);
  const isSelfAuthor = Boolean(reviewerKey) && blockedAuthors.has(reviewerKey);
  const isSelfProposer =
    Boolean(reviewerKey) &&
    row.assessor?.kind === "human" &&
    normalizeName(row.assessor.id) === reviewerKey;
  const selfConflict = isSelfAuthor || isSelfProposer;
  const sourceEdition =
    s.sources.find((source) => source.id === evidence.sourceId)?.edition ?? "";

  async function submit(e: FormEvent<HTMLFormElement>, op: string) {
    e.preventDefault();
    setSaveError("");
    const form = e.currentTarget;
    const data = Object.fromEntries(new FormData(form));
    const ok = await save(
      op,
      op === "supportPropose"
        ? {
            ...data,
            claim: row.claim,
            evidence: row.evidence,
            span: [Number(data.start), Number(data.end)],
          }
        : { ...data, id: row.id },
    );
    if (ok) {
      form.reset();
      setReplace(false);
      if (op === "supportReview") setReviewer("");
    } else {
      setSaveError("保存未成功（可能存在版本冲突或规则拦截）。已保留当前表单输入，请刷新核对后重试。");
    }
  }

  return (
    <details className="rt-disclosure sd-decision" open={forceOpen}>
      <summary>
        <span className={"badge " + rowTone(row)}>{label(row)}</span>
        <span className="sd-summary-text">
          {sourceEdition} · {evidence.quote.slice(0, 48)}
        </span>
      </summary>
      <div className="rt-stack" style={{ paddingTop: 10 }}>
        <blockquote className="sd-quote-scroll">
          {row.span
            ? Array.from(evidence.quote).slice(...row.span).join("")
            : evidence.quote}
        </blockquote>
        <small className="sd-meta-line mono">
          引文 {row.evidence} · 第 {evidence.line} 行 · 码点共 {size}
        </small>
        <RecordDetails row={row} />

        {saveError && (
          <div className="sd-alert" role="alert">
            {saveError}
          </div>
        )}

        {pending && (
          <form
            className="rt-stack"
            onSubmit={(e) => void submit(e, "supportRespond")}
          >
            <select name="decision" aria-label="反证处理">
              <option value="answered">回应反证</option>
              <option value="preserved">保留分歧</option>
            </select>
            <input
              name="name"
              placeholder="回应人姓名"
              required
              maxLength={100}
            />
            <textarea
              name="note"
              placeholder="回应或保留分歧的理由"
              required
              maxLength={2000}
            />
            <button className="btn btn-primary">记录反证处理</button>
          </form>
        )}

        {row.state === "proposed" && (
          <form
            className="rt-stack"
            onSubmit={(e) => void submit(e, "supportReview")}
          >
            <input
              required
              maxLength={100}
              name="reviewer"
              placeholder="独立复核人姓名"
              value={reviewer}
              onChange={(e) => setReviewer(e.target.value)}
            />
            {selfConflict && (
              <div className="sd-warn" role="alert">
                {isSelfAuthor
                  ? "主张或关联章节作者不能自行确认或复核本条判定。"
                  : "判定提出者不能自行复核，请由独立研究者署名复核。"}
              </div>
            )}
            <textarea
              required
              maxLength={2000}
              name="note"
              placeholder="复核依据及限制"
            />
            <select
              name="decision"
              required
              aria-label="复核结论"
              defaultValue=""
            >
              <option disabled value="">
                选择复核结论
              </option>
              <option value="confirmed">确认上述关系</option>
              <option value="disputed">提出异议</option>
            </select>
            <button className="btn btn-primary" disabled={selfConflict}>
              提交独立复核
            </button>
          </form>
        )}

        {row.id && !pending && (
          <div className="rt-row">
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => {
                setReplace(!replace);
                setSaveError("");
              }}
            >
              {replace ? "取消重新判定" : "重新判定并保留历史"}
            </button>
          </div>
        )}

        {(!row.id || replace) && (
          <form
            className="rt-stack"
            onSubmit={(e) => void submit(e, "supportPropose")}
          >
            {row.span && (
              <blockquote className="sd-quote-scroll">
                {evidence.quote}
              </blockquote>
            )}
            <div className="sd-form-grid">
              <label>
                证据关系
                <select
                  name="relation"
                  aria-label="证据关系"
                  required
                  defaultValue={extra ? "weakens" : ""}
                >
                  <option disabled value="">
                    选择证据关系
                  </option>
                  {Object.entries(relations)
                    .filter(([k]) => !extra || k === "weakens")
                    .map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                </select>
              </label>
              <label>
                主张类型
                <select
                  name="claimType"
                  aria-label="主张类型"
                  required
                  defaultValue=""
                >
                  <option disabled value="">
                    选择主张类型
                  </option>
                  {Object.entries(kinds).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <div className="sd-form-grid">
              <label>
                引文起点
                <input
                  name="start"
                  type="number"
                  min={0}
                  max={Math.max(0, size - 1)}
                  required
                  value={spanStart}
                  onChange={(e) => setSpanStart(Number(e.target.value))}
                />
              </label>
              <label>
                终点（不含）
                <input
                  name="end"
                  type="number"
                  min={1}
                  max={size}
                  required
                  value={spanEnd}
                  onChange={(e) => setSpanEnd(Number(e.target.value))}
                />
              </label>
            </div>
            {spanInvalid && (
              <div className="sd-warn" role="alert">
                判定区间须满足 0 ≤ 起点 &lt; 终点 ≤ {size}（按 Unicode 码点计数）。
              </div>
            )}
            <small className="sd-meta-line">
              按引文内的 Unicode 码点计数，从 0 开始。默认覆盖整条引文。
            </small>
            {calls.length > 0 && (
              <select name="call" aria-label="判定来源">
                <option value="">人工提出</option>
                {calls.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.role} · {c.model} · {c.id}
                  </option>
                ))}
              </select>
            )}
            <input
              name="assessor"
              placeholder="提出或记录人姓名"
              required
              maxLength={100}
            />
            <textarea
              name="rationale"
              placeholder="说明该段原文与主张之间的关系"
              required
              maxLength={2000}
            />
            <button
              className="btn btn-primary"
              disabled={
                evidence.status !== "matched" ||
                claim.state === "stale" ||
                spanInvalid
              }
            >
              提出判定
            </button>
          </form>
        )}
      </div>
    </details>
  );
}

export function SupportDesk({ s, save }: Props) {
  const [extra, select] = useState<Record<string, string>>({});
  const [filter, setFilter] = useState<FilterMode>("all");
  const [expandAll, setExpandAll] = useState(false);
  const [expandKey, setExpandKey] = useState(0);
  const report = s.work?.support;
  if (!report) return null;

  const counts = {
    all: report.items.length,
    pendingReview: report.items.filter((r) => matchesFilter(r, "pendingReview")).length,
    counterPending: report.items.filter((r) => matchesFilter(r, "counterPending")).length,
    confirmed: report.items.filter((r) => matchesFilter(r, "confirmed")).length,
  };
  const filterOptions: readonly { id: FilterMode; label: string; count: number }[] = [
    { id: "all", label: "全部", count: counts.all },
    { id: "pendingReview", label: "待复核", count: counts.pendingReview },
    { id: "counterPending", label: "反证待处理", count: counts.counterPending },
    { id: "confirmed", label: "已确认", count: counts.confirmed },
  ];

  const toggleExpandAll = () => {
    setExpandAll((prev) => !prev);
    setExpandKey((k) => k + 1);
  };

  return (
    <section className="rt-card rt-stack sd-desk" aria-label="证据支持判定">
      <div className="rt-card-head">
        <h4>证据支持判定</h4>
        <div className="sd-head-meta">
          <span
            className={`badge mono ${
              report.total > 0 && report.covered === report.total
                ? "badge-matched"
                : report.total > 0
                  ? "badge-warning"
                  : ""
            }`}
          >
            已获支持 {report.covered}/{report.total}
          </span>
          {report.issues.length > 0 && (
            <span className="badge badge-stale mono">
              待处理 {report.issues.length}
            </span>
          )}
        </div>
      </div>
      <small className="sd-meta-line">
        每项主张至少需要一条人工确认的支持证据。全部关联需独立复核，反证需记录回应或保留分歧。变更后须重新四审。
      </small>

      {report.total > 0 && (
        <div className="sd-filter-bar" role="toolbar" aria-label="判定筛选">
          {filterOptions.map((opt) => (
            <button
              key={opt.id}
              type="button"
              className={`sd-filter-btn ${filter === opt.id ? "is-active" : ""}`}
              aria-pressed={filter === opt.id}
              onClick={() => setFilter(opt.id)}
            >
              <span>{opt.label}</span>
              <span className="mono">{opt.count}</span>
            </button>
          ))}
          <span className="sd-filter-spacer" />
          <button
            type="button"
            className="btn btn-sm"
            onClick={toggleExpandAll}
          >
            {expandAll ? "收起全部" : "展开全部"}
          </button>
        </div>
      )}

      {report.total === 0 ? (
        <div className="sd-empty">
          暂无待判定主张。请先在下方登记至少一条有证据的主张，再逐条建立证据支持判定。
        </div>
      ) : (
        s.claims.map((claim, i) => {
          const allRows = report.items.filter((row) => row.claim === claim.id);
          const rows = allRows.filter((row) => matchesFilter(row, filter));
          const others = s.evidence.filter(
            (e) =>
              e.status === "matched" && !allRows.some((r) => r.evidence === e.id),
          );
          const id = extra[claim.id];
          if (filter !== "all" && rows.length === 0 && !id) return null;
          const messages = Array.from(
            new Set(
              report.issues
                .filter((x) => x.claim === claim.id)
                .map((x) => x.message),
            ),
          );
          return (
            <div className="sd-claim-card rt-stack" key={claim.id}>
              <div className="sd-claim-title">
                <strong className="mono">{i + 1}</strong>
                <span>{claim.text}</span>
              </div>
              {rows.map((row) => (
                <Decision
                  key={`${row.id ?? row.evidence}-${expandKey}`}
                  row={row}
                  s={s}
                  save={save}
                  forceOpen={expandAll ? true : undefined}
                />
              ))}
              {!!others.length && (
                <select
                  aria-label="另选反证"
                  value={id ?? ""}
                  onChange={(e) =>
                    select({ ...extra, [claim.id]: e.target.value })
                  }
                >
                  <option value="">另选反证…</option>
                  {others.map((ev) => (
                    <option value={ev.id} key={ev.id}>
                      {ev.quote.slice(0, 55)}
                    </option>
                  ))}
                </select>
              )}
              {id && others.some((ev) => ev.id === id) && (
                <Decision
                  key={id}
                  row={{
                    claim: claim.id,
                    evidence: id,
                    state: "unassessed",
                    relation: "unassessed",
                  }}
                  s={s}
                  save={save}
                />
              )}
              {messages.length > 0 && (
                <div className="sd-issue-list">
                  {messages.map((m) => (
                    <span className="badge badge-warning" key={m}>
                      {m}
                    </span>
                  ))}
                </div>
              )}
            </div>
          );
        })
      )}

      {!!report.history.length && (
        <details className="rt-disclosure">
          <summary>历史判定 · {report.history.length}</summary>
          <div className="sd-history-list" style={{ paddingTop: 8 }}>
            {report.history.map((r) => (
              <div className="rt-item-card rt-stack" key={r.id}>
                <div className="rt-row">
                  <span className={"badge " + rowTone(r)}>{label(r)}</span>
                  <small className="sd-meta-line mono">
                    {r.claim} / {r.evidence}
                  </small>
                </div>
                <RecordDetails row={r} />
              </div>
            ))}
          </div>
        </details>
      )}
    </section>
  );
}
