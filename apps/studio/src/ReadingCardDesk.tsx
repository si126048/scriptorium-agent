import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
} from "react";
import {
  AlertTriangle,
  Eye,
  FileSearch,
  GitBranchPlus,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import "./ReadingCardDesk.css";
import type { Desk } from "./ResearchBar";
import {
  ANCHOR_MODE_LABELS,
  CATEGORIES,
  CATEGORY_LABELS,
  collectUnionRefs,
  extractReadingCards,
  extractReadingSearches,
  extractReadingCandidate,
  inspectContextPreview,
  inspectMethodCheck,
  isLatestReadingCard,
  LEVEL_LABELS,
  LEVELS,
  saveReadingCard,
  searchReadingCandidates,
  STATE_LABELS,
  validateReadingDraft,
  type ContextPreviewResult,
  type DraftEvidenceCategory,
  type InterpretationLevel,
  type MethodCheckResult,
  type ReadingCandidateHit,
  type ReadingCandidates,
  type ReadingCard,
  type ReadingPositionDraft,
} from "./adapters/readings";

type TabId = "builder" | "cards" | "search";

function emptyPosition(): ReadingPositionDraft {
  return {
    claimId: "",
    level: "hypothesis",
    counterRefs: [],
    reason: "",
    challenge: "",
    queriesText: "",
  };
}

function stateBadgeClass(state: ReadingCard["state"]): string {
  if (state === "eligible") return "badge-runtime";
  if (state === "stale") return "badge-stale";
  return "badge-warning";
}

function modeBadgeClass(mode: "catalog" | "snapshot" | "frozen"): string {
  if (mode === "catalog") return "badge-matched";
  if (mode === "frozen") return "badge-stale";
  return "badge-warning";
}

export function ReadingCardDesk(desk: Desk) {
  const { s, home, confirmAction, report } = desk;
  const w = s.work;
  const cards = useMemo(() => extractReadingCards(w), [w]);
  const searches = useMemo(() => extractReadingSearches(w), [w]);

  const [tab, setTab] = useState<TabId>(cards.length ? "cards" : "builder");
  const [previousCardId, setPreviousCardId] = useState<string | null>(null);
  const [scope, setScope] = useState("");
  const [positions, setPositions] = useState<
    [ReadingPositionDraft, ReadingPositionDraft]
  >([emptyPosition(), emptyPosition()]);
  const [categories, setCategories] = useState<
    Record<string, DraftEvidenceCategory>
  >({});
  const [saveConflictHint, setSaveConflictHint] = useState("");

  const [selectedCardId, setSelectedCardId] = useState("");
  const [methodCheck, setMethodCheck] = useState<MethodCheckResult | null>(
    null,
  );
  const [ctxPreview, setCtxPreview] = useState<ContextPreviewResult | null>(
    null,
  );
  const [inspectError, setInspectError] = useState("");
  const [inspectBusy, setInspectBusy] = useState(false);

  const [searchCardId, setSearchCardId] = useState("");
  const [searchClaimId, setSearchClaimId] = useState("");
  const [scopeMode, setScopeMode] = useState<"all" | "selected">("all");
  const [selectedDocs, setSelectedDocs] = useState<string[]>([]);
  const [liveCandidates, setLiveCandidates] = useState<
    Record<string, ReadingCandidates>
  >({});
  const [extractError, setExtractError] = useState("");

  const cardBtnRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const claimById = useMemo(
    () => new Map(s.claims.map((c) => [c.id, c])),
    [s.claims],
  );
  const evidenceById = useMemo(
    () => new Map(s.evidence.map((e) => [e.id, e])),
    [s.evidence],
  );
  const sourceById = useMemo(
    () => new Map(s.sources.map((src) => [src.id, src])),
    [s.sources],
  );
  const alertSourceIds = useMemo(
    () => new Set((w?.alerts ?? []).map((a) => a.id)),
    [w?.alerts],
  );

  // Clean up local selection and one-shot candidates if history restore removed them
  const cardIdSig = cards.map((c) => c.id).join(",");
  useEffect(() => {
    if (!cards.length) {
      setSelectedCardId("");
      setSearchCardId("");
      setPreviousCardId(null);
      setMethodCheck(null);
      setCtxPreview(null);
      return;
    }
    if (!cards.some((c) => c.id === selectedCardId)) {
      setSelectedCardId(cards[cards.length - 1]!.id);
    }
    if (!cards.some((c) => c.id === searchCardId)) {
      const latestActive = [...cards]
        .reverse()
        .find((c) => c.state !== "stale");
      setSearchCardId(latestActive?.id ?? cards[cards.length - 1]!.id);
    }
    if (previousCardId && !cards.some((c) => c.id === previousCardId)) {
      setPreviousCardId(null);
    }
  }, [cardIdSig]); // eslint-disable-line react-hooks/exhaustive-deps

  const searchIdSig = searches.map((r) => r.id).join(",");
  useEffect(() => {
    const valid = new Set(searches.map((r) => r.id));
    setLiveCandidates((prev) => {
      const entries = Object.entries(prev).filter(([id]) => valid.has(id));
      return entries.length === Object.keys(prev).length
        ? prev
        : Object.fromEntries(entries);
    });
  }, [searchIdSig]); // eslint-disable-line react-hooks/exhaustive-deps

  const activeCard = useMemo(
    () => cards.find((c) => c.id === selectedCardId) ?? cards[cards.length - 1] ?? null,
    [cards, selectedCardId],
  );

  const searchCard = useMemo(
    () => cards.find((c) => c.id === searchCardId) ?? null,
    [cards, searchCardId],
  );

  useEffect(() => {
    if (!searchCard) {
      setSearchClaimId("");
      return;
    }
    if (!searchCard.positions.some((pos) => pos.claimId === searchClaimId)) {
      const withQueries = searchCard.positions.find(
        (pos) => pos.queries.length > 0,
      );
      setSearchClaimId(withQueries?.claimId ?? searchCard.positions[0]?.claimId ?? "");
    }
  }, [searchCard?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  // Reset read-only inspection outputs when switching active card or revision
  useEffect(() => {
    setMethodCheck(null);
    setCtxPreview(null);
    setInspectError("");
  }, [activeCard?.id, s.run.revision]);

  const draftValidation = useMemo(
    () =>
      validateReadingDraft({
        scope,
        positions,
        claims: s.claims,
        categories,
        previous: previousCardId ?? undefined,
      }),
    [scope, positions, s.claims, categories, previousCardId],
  );

  if (!w) return null;

  const usableClaims = s.claims.filter(
    (c) => c.state !== "stale" && c.state !== "rejected" && c.status !== "stale",
  );
  const matchedEvidence = s.evidence.filter((e) => e.status === "matched");

  function updatePosition(
    idx: 0 | 1,
    patch: Partial<ReadingPositionDraft>,
  ) {
    setPositions((prev) => {
      const next: [ReadingPositionDraft, ReadingPositionDraft] = [
        { ...prev[0] },
        { ...prev[1] },
      ];
      next[idx] = { ...next[idx], ...patch };
      // Automatically drop any counterRef that overlaps the newly chosen claim's supportRefs
      if (patch.claimId !== undefined) {
        const supportSet = new Set(
          claimById.get(patch.claimId)?.evidenceIds ?? [],
        );
        next[idx].counterRefs = next[idx].counterRefs.filter(
          (r) => !supportSet.has(r),
        );
      }
      return next;
    });
  }

  function startRevision(card: ReadingCard) {
    setPreviousCardId(card.id);
    setScope(card.scope);
    const p0 = card.positions[0];
    const p1 = card.positions[1];
    setPositions([
      p0
        ? {
            claimId: p0.claimId,
            level: p0.level,
            counterRefs: [...p0.counterRefs],
            reason: p0.reason,
            challenge: p0.challenge,
            queriesText: p0.queries.join(", "),
          }
        : emptyPosition(),
      p1
        ? {
            claimId: p1.claimId,
            level: p1.level,
            counterRefs: [...p1.counterRefs],
            reason: p1.reason,
            challenge: p1.challenge,
            queriesText: p1.queries.join(", "),
          }
        : emptyPosition(),
    ]);
    // Keep previously declared categories as explicit starting point for review
    setCategories({ ...card.categories });
    setSaveConflictHint("");
    setTab("builder");
  }

  async function handleSave() {
    if (!draftValidation.payload) {
      report(draftValidation.errors[0] ?? "请先修正研读卡字段。");
      return;
    }
    setSaveConflictHint("");
    const ok = await saveReadingCard(desk, draftValidation.payload);
    if (ok) {
      setPreviousCardId(null);
      setScope("");
      setPositions([emptyPosition(), emptyPosition()]);
      setCategories({});
      setSaveConflictHint("");
      setTab("cards");
    } else {
      setSaveConflictHint(
        "保存未成功（可能是版本冲突 HTTP 409 或后端校验拒绝）。当前表单草稿已完整保留，请核对提示或刷新项目版本后再重试。",
      );
    }
  }

  async function handleRunMethodCheck() {
    if (!activeCard) return;
    setInspectBusy(true);
    setInspectError("");
    try {
      const res = await inspectMethodCheck(s, {
        methodId: "M07",
        cardId: activeCard.id,
        refs: activeCard.refs,
      });
      setMethodCheck(res);
    } catch (e) {
      setInspectError(e instanceof Error ? e.message : "方法门禁检查失败");
    } finally {
      setInspectBusy(false);
    }
  }

  async function handleRunContextPreview() {
    if (!activeCard) return;
    setInspectBusy(true);
    setInspectError("");
    try {
      const res = await inspectContextPreview(s, {
        methodId: "M07",
        cardId: activeCard.id,
        refs: activeCard.refs,
        role: "主研",
      });
      setCtxPreview(res);
    } catch (e) {
      setInspectError(e instanceof Error ? e.message : "上下文预览失败");
    } finally {
      setInspectBusy(false);
    }
  }

  async function handleSearch() {
    if (!searchCard || !searchClaimId) return;
    if (scopeMode === "selected" && !selectedDocs.length) {
      report("请至少选择一个馆藏目录条目，或改为扫描全部目录。");
      return;
    }
    setExtractError("");
    const payload: { cardId: string; claimId: string; docs?: string[] } = {
      cardId: searchCard.id,
      claimId: searchClaimId,
    };
    if (scopeMode === "selected") payload.docs = selectedDocs;
    const candidates = await searchReadingCandidates(desk, payload);
    if (candidates) {
      setLiveCandidates((prev) => ({
        ...prev,
        [candidates.searchId]: candidates,
      }));
    }
  }

  async function handleExtract(
    searchId: string,
    index: number,
    hit: ReadingCandidateHit,
  ) {
    const ok = await confirmAction({
      title: "确认导入对应版本并摘录候选？",
      message: `将核验并导入「${hit.title} · ${hit.edition}」（第 ${hit.line} 行）并摘录该段落为新引文。摘录不会自动将其登记为反证，也不会调用模型。`,
      confirmLabel: "确认核验并摘录",
      cancelLabel: "取消",
      tone: "primary",
    });
    if (!ok) return;
    setExtractError("");
    const saved = await extractReadingCandidate(desk, {
      searchId,
      index,
      hit,
    });
    if (!saved) {
      setExtractError(
        "候选核验或摘录失败（可能候选已被修改或馆藏原件已变动）。严禁降级为手工复制粘贴，请重新检索核验。",
      );
    }
  }

  function onCardKeyDown(e: KeyboardEvent<HTMLButtonElement>, idx: number) {
    if (!cards.length) return;
    let next = idx;
    if (e.key === "ArrowRight" || e.key === "ArrowDown") {
      next = (idx + 1) % cards.length;
    } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
      next = (idx - 1 + cards.length) % cards.length;
    } else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = cards.length - 1;
    else return;
    e.preventDefault();
    setSelectedCardId(cards[next]!.id);
    cardBtnRefs.current[next]?.focus();
  }

  const unionRefs = collectUnionRefs(
    claimById.get(positions[0].claimId),
    claimById.get(positions[1].claimId),
    positions[0].counterRefs,
    positions[1].counterRefs,
  );

  const selectedSearchPos = searchCard?.positions.find(
    (pos) => pos.claimId === searchClaimId,
  );

  return (
    <section className="rc-desk" aria-label="M07 多版本竞争解释研读卡">
      <div className="rc-header">
        <div className="rc-header-title">
          <span className="rc-eyebrow">M07 · EXPERIMENTAL READING CARD</span>
          <h4>多版本竞争解释与补证</h4>
        </div>
        <div className="rt-row">
          <span className="badge badge-warning mono">
            实验性 · validated: false
          </span>
          <span className="badge mono">非学术认证</span>
        </div>
      </div>

      <div className="rc-callout rc-callout-info">
        <strong>边界与真实性声明：</strong>
        <span>
          证据类别由研究者声明，软件不保证真实性；eligible 仅代表可作探索性对照，validated 永远为 false，不替代人工四审或正式批准。本面板仅用于本地记录与预览，不提供直接发送模型按钮。
        </span>
      </div>

      <div className="rc-tabs" role="tablist" aria-label="研读卡工作区">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "builder"}
          className={`rc-tab-btn ${tab === "builder" ? "is-active" : ""}`}
          onClick={() => setTab("builder")}
        >
          {previousCardId ? "修订研读卡" : "编制研读卡"}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "cards"}
          className={`rc-tab-btn ${tab === "cards" ? "is-active" : ""}`}
          onClick={() => setTab("cards")}
        >
          已存卡片与检查 ({cards.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "search"}
          className={`rc-tab-btn ${tab === "search" ? "is-active" : ""}`}
          onClick={() => setTab("search")}
        >
          馆藏补证检索 ({searches.length})
        </button>
      </div>

      {/* TAB 1: Builder / Revision */}
      {tab === "builder" && (
        <div className="rt-stack">
          {previousCardId && (
            <div className="rc-callout rc-callout-warning">
              <div className="rt-row">
                <strong>
                  正在基于旧卡 {previousCardId.slice(0, 8)} 创建新修订
                </strong>
                <span className="rt-spacer" />
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => setPreviousCardId(null)}
                >
                  取消修订改为新建
                </button>
              </div>
              <span>保存后旧卡会保留并标为 stale（已有新版研读卡）。</span>
            </div>
          )}

          {saveConflictHint && (
            <div className="rc-callout rc-callout-danger" role="alert">
              <strong>保存未成功 · 已保留本地草稿</strong>
              <span>{saveConflictHint}</span>
            </div>
          )}

          <label className="rc-field">
            适用范围与边界限定（scope，限 800 字）
            <textarea
              aria-label="适用范围"
              rows={2}
              maxLength={800}
              value={scope}
              onChange={(e) => setScope(e.target.value)}
              placeholder="例如：限定两份见证的同一段落，暂不判断编者意图"
            />
          </label>

          <div className="rc-positions-grid">
            {([0, 1] as const).map((idx) => {
              const pos = positions[idx];
              const otherClaimId = positions[idx === 0 ? 1 : 0].claimId;
              const claim = claimById.get(pos.claimId);
              const supportSet = new Set(claim?.evidenceIds ?? []);
              const counterOptions = matchedEvidence.filter(
                (e) => !supportSet.has(e.id),
              );
              return (
                <div className="rc-position-card" key={idx}>
                  <div className="rc-position-head">
                    <strong>竞争解释 {idx + 1}</strong>
                    <span className="badge mono">
                      支持引文 {claim?.evidenceIds.length ?? 0} · 反证{" "}
                      {pos.counterRefs.length}
                    </span>
                  </div>

                  <label className="rc-field">
                    绑定既有主张
                    <select
                      aria-label={`解释 ${idx + 1} 主张`}
                      value={pos.claimId}
                      onChange={(e) =>
                        updatePosition(idx, { claimId: e.target.value })
                      }
                    >
                      <option value="">请选择有效主张…</option>
                      {usableClaims.map((c) => (
                        <option
                          key={c.id}
                          value={c.id}
                          disabled={c.id === otherClaimId}
                        >
                          {c.text.slice(0, 48)}
                          {c.text.length > 48 ? "…" : ""}
                        </option>
                      ))}
                    </select>
                  </label>

                  {claim && (
                    <div className="rc-evidence-list">
                      <small className="mono">
                        自动取自该主张的正证（只读，不可手填覆盖）：
                      </small>
                      {claim.evidenceIds.map((refId) => {
                        const ev = evidenceById.get(refId);
                        const src = ev ? sourceById.get(ev.sourceId) : undefined;
                        const hasAlert = src
                          ? alertSourceIds.has(src.id)
                          : false;
                        const isStale = !ev || ev.status !== "matched";
                        const unverifiedEdition =
                          src?.edition === "版本未核";
                        return (
                          <div
                            key={refId}
                            className={`rc-quote-card ${
                              isStale || hasAlert
                                ? "is-stale"
                                : unverifiedEdition
                                  ? "is-warn"
                                  : ""
                            }`}
                          >
                            <div className="rc-quote-meta">
                              <span>[[{refId}]]</span>
                              {src && (
                                <span>
                                  {src.title} · {src.edition}
                                </span>
                              )}
                              {ev && (
                                <span>
                                  行 {ev.line}
                                  {ev.printedPage
                                    ? ` · 印刷页 ${ev.printedPage}`
                                    : ""}
                                </span>
                              )}
                              {(isStale || hasAlert) && (
                                <span
                                  style={{ color: "var(--color-cinnabar)" }}
                                >
                                  {hasAlert
                                    ? "馆藏版本异常警告"
                                    : "引文已失效"}
                                </span>
                              )}
                              {unverifiedEdition && (
                                <span style={{ color: "var(--color-amber)" }}>
                                  版本未核
                                </span>
                              )}
                            </div>
                            {ev && (
                              <p className="rc-quote-scroll">{ev.quote}</p>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}

                  <label className="rc-field">
                    解释层级（level）
                    <select
                      aria-label={`解释 ${idx + 1} 层级`}
                      value={pos.level}
                      onChange={(e) =>
                        updatePosition(idx, {
                          level: e.target.value as InterpretationLevel,
                        })
                      }
                    >
                      {LEVELS.map((lv) => (
                        <option key={lv} value={lv}>
                          {LEVEL_LABELS[lv]}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label className="rc-field">
                    论证理由（reason，限 1600 字）
                    <textarea
                      aria-label={`解释 ${idx + 1} 理由`}
                      rows={2}
                      maxLength={1600}
                      value={pos.reason}
                      onChange={(e) =>
                        updatePosition(idx, { reason: e.target.value })
                      }
                      placeholder="说明此读法为何与支持引文相契合"
                    />
                  </label>

                  <label className="rc-field">
                    质疑与可推翻条件（challenge，限 1600 字）
                    <textarea
                      aria-label={`解释 ${idx + 1} 质疑`}
                      rows={2}
                      maxLength={1600}
                      value={pos.challenge}
                      onChange={(e) =>
                        updatePosition(idx, { challenge: e.target.value })
                      }
                      placeholder="说明何种文本或版本证据可能削弱或推翻此读法"
                    />
                  </label>

                  <div className="rc-field">
                    <span>反证引用（counterRefs，禁止与本主张正证重叠）</span>
                    <div className="rc-counter-checks">
                      {!counterOptions.length ? (
                        <small>暂无其他可用引文作为反证，请在下方填写补证短语。</small>
                      ) : (
                        counterOptions.map((ev) => {
                          const src = sourceById.get(ev.sourceId);
                          const checked = pos.counterRefs.includes(ev.id);
                          return (
                            <label className="rc-check-item" key={ev.id}>
                              <input
                                type="checkbox"
                                checked={checked}
                                onChange={() =>
                                  updatePosition(idx, {
                                    counterRefs: checked
                                      ? pos.counterRefs.filter(
                                          (x) => x !== ev.id,
                                        )
                                      : [...pos.counterRefs, ev.id],
                                  })
                                }
                              />
                              <span>
                                <code>{ev.id.slice(0, 6)}</code>{" "}
                                {src?.edition ?? ""}：{ev.quote.slice(0, 36)}
                                {ev.quote.length > 36 ? "…" : ""}
                              </span>
                            </label>
                          );
                        })
                      )}
                    </div>
                  </div>

                  <label className="rc-field">
                    补证查找短语（最多 5 条，每条 ≤ 80 字
                    {pos.counterRefs.length === 0 ? " · 无反证时必填" : " · 可选"}
                    ）
                    <input
                      aria-label={`解释 ${idx + 1} 补证短语`}
                      value={pos.queriesText}
                      onChange={(e) =>
                        updatePosition(idx, { queriesText: e.target.value })
                      }
                      placeholder="多个短语用逗号分隔，例如：Praxis, Materialismus"
                    />
                  </label>
                </div>
              );
            })}
          </div>

          {/* Explicit Evidence Category Declaration (never pre-selects primary) */}
          <div className="rc-category-grid">
            <div className="rt-row">
              <strong>引文证据类别声明（{unionRefs.length} / 12 条）</strong>
              <span className="rt-spacer" />
              <small>须由研究者逐条手动声明；绝不预选「原文」</small>
            </div>
            {!unionRefs.length ? (
              <small>选择两项主张后，此处会列出正反证并集供声明类别。</small>
            ) : (
              unionRefs.map((refId) => {
                const ev = evidenceById.get(refId);
                const src = ev ? sourceById.get(ev.sourceId) : undefined;
                const val = categories[refId] ?? "";
                return (
                  <div
                    key={refId}
                    className={`rc-category-row ${val ? "" : "is-missing"}`}
                  >
                    <div className="rc-quote-meta">
                      <code>[[{refId}]]</code>
                      <span>{src?.edition ?? ""}</span>
                      <span>{ev?.quote.slice(0, 42) ?? ""}</span>
                    </div>
                    <select
                      aria-label={`引文 ${refId} 证据类别`}
                      value={val}
                      onChange={(e) =>
                        setCategories((prev) => ({
                          ...prev,
                          [refId]: e.target.value as DraftEvidenceCategory,
                        }))
                      }
                    >
                      <option value="">请声明类别…</option>
                      {CATEGORIES.map((cat) => (
                        <option key={cat} value={cat}>
                          {CATEGORY_LABELS[cat]}
                        </option>
                      ))}
                    </select>
                  </div>
                );
              })
            )}
          </div>

          {draftValidation.errors.length > 0 && (
            <ul className="rc-diag-list" role="alert" aria-label="研读卡校验提示">
              {draftValidation.errors.map((err, i) => (
                <li key={i}>{err}</li>
              ))}
            </ul>
          )}

          <div className="rt-row">
            <button
              type="button"
              className="btn btn-primary"
              disabled={!draftValidation.payload}
              onClick={() => void handleSave()}
            >
              <GitBranchPlus size={14} aria-hidden="true" />
              {previousCardId ? "保存新版研读卡" : "保存研读卡"}
            </button>
            <small>
              仅写入本地项目研究记录，不发起模型调用，不颁发学术认证。
            </small>
          </div>
        </div>
      )}

      {/* TAB 2: Saved Cards, Anchor Audit & Local Inspection */}
      {tab === "cards" && (
        <div className="rt-stack">
          {!cards.length ? (
            <div className="rt-empty">
              <strong>暂无研读卡</strong>
              <p>请在「编制研读卡」中选择两项既有主张，声明证据类别与补证方向后保存。</p>
            </div>
          ) : (
            <>
              <div
                className="rc-card-strip"
                role="listbox"
                aria-label="已存研读卡列表"
              >
                {cards.map((card, idx) => {
                  const isActive = activeCard?.id === card.id;
                  const latest = isLatestReadingCard(cards, card.id);
                  return (
                    <button
                      type="button"
                      role="option"
                      aria-selected={isActive}
                      key={card.id}
                      ref={(el) => {
                        cardBtnRefs.current[idx] = el;
                      }}
                      className={`rc-card-btn ${isActive ? "is-active" : ""}`}
                      onClick={() => setSelectedCardId(card.id)}
                      onKeyDown={(e) => onCardKeyDown(e, idx)}
                    >
                      <div className="rt-row">
                        <span className="mono" style={{ fontSize: 11 }}>
                          {card.id.slice(0, 8)} · r{card.revision}
                        </span>
                        <span className={`badge ${stateBadgeClass(card.state)}`}>
                          {card.state}
                        </span>
                      </div>
                      <small style={{ color: "var(--color-ink-secondary)" }}>
                        {card.scope.slice(0, 26)}
                        {card.scope.length > 26 ? "…" : ""}
                        {!latest ? "（旧版）" : ""}
                      </small>
                    </button>
                  );
                })}
              </div>

              {activeCard && (
                <div className="rt-stack">
                  <div className="rc-inspect-box">
                    <div className="rt-row">
                      <span className={`badge ${stateBadgeClass(activeCard.state)}`}>
                        {STATE_LABELS[activeCard.state]}
                      </span>
                      <span className="badge mono">
                        validated: {String(activeCard.validated)}
                      </span>
                      <span className="badge mono">
                        M07 v{activeCard.version}
                      </span>
                      {activeCard.previous && (
                        <span className="badge mono">
                          修订自 {activeCard.previous.slice(0, 8)}
                        </span>
                      )}
                      <span className="rt-spacer" />
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={!isLatestReadingCard(cards, activeCard.id)}
                        onClick={() => startRevision(activeCard)}
                      >
                        基于此卡修订
                      </button>
                    </div>
                    <p style={{ margin: 0, fontSize: 13 }}>
                      <strong>适用范围：</strong>
                      {activeCard.scope}
                    </p>
                    {activeCard.refuseReasons.length > 0 && (
                      <div className="rc-callout rc-callout-warning">
                        <strong>
                          <AlertTriangle
                            size={12}
                            style={{ verticalAlign: "-1px" }}
                            aria-hidden="true"
                          />{" "}
                          门禁拒绝 / 缺口（{activeCard.refuseReasons.length} 项）
                        </strong>
                        {activeCard.refuseReasons.map((r, i) => (
                          <span key={i}>• {r}</span>
                        ))}
                      </div>
                    )}
                    {activeCard.state === "eligible" && (
                      <div className="rc-callout rc-callout-info">
                        <span>
                          当前状态 eligible 仅表示满足探索性对照的工程前提，validated 仍为 false，不代表学术成立或人工批准。
                        </span>
                      </div>
                    )}
                  </div>

                  {/* 2-Column Position Detail with Anchor Modes */}
                  <div className="rc-positions-grid">
                    {activeCard.positions.map((pos, idx) => (
                      <div className="rc-position-card" key={pos.claimId}>
                        <div className="rc-position-head">
                          <strong>解释 {idx + 1}</strong>
                          <span className="badge mono">
                            {LEVEL_LABELS[pos.level]}
                          </span>
                        </div>
                        <p style={{ margin: 0, fontSize: 12.5 }}>
                          <strong>主张：</strong>
                          {pos.claimText}
                        </p>
                        <small>
                          <strong>理由：</strong>
                          {pos.reason}
                        </small>
                        <small>
                          <strong>质疑：</strong>
                          {pos.challenge}
                        </small>
                        {pos.queries.length > 0 && (
                          <div className="rc-kv">
                            <span>补证短语：</span>
                            {pos.queries.map((q) => (
                              <span key={q} className="badge mono">
                                {q}
                              </span>
                            ))}
                          </div>
                        )}
                        <div className="rc-evidence-list">
                          {[
                            ...pos.supportRefs.map((r) => ({ r, kind: "正证" })),
                            ...pos.counterRefs.map((r) => ({ r, kind: "反证" })),
                          ].map(({ r, kind }) => {
                            const anc = activeCard.anchors[r];
                            const ev = evidenceById.get(r);
                            const cat = activeCard.categories[r];
                            return (
                              <div
                                key={`${kind}-${r}`}
                                className={`rc-quote-card ${
                                  anc?.mode === "frozen"
                                    ? "is-stale"
                                    : anc?.mode === "snapshot"
                                      ? "is-warn"
                                      : ""
                                }`}
                              >
                                <div className="rc-quote-meta">
                                  <span className="badge">{kind}</span>
                                  <span className="badge mono">{cat}</span>
                                  {anc && (
                                    <span
                                      className={`badge ${modeBadgeClass(anc.mode)}`}
                                    >
                                      {ANCHOR_MODE_LABELS[anc.mode]}
                                    </span>
                                  )}
                                  <span>[[{r}]]</span>
                                  {anc && (
                                    <span>
                                      {anc.edition} · 行 {anc.line} · [{anc.start},{" "}
                                      {anc.end})
                                    </span>
                                  )}
                                </div>
                                {anc?.mode === "frozen" && (
                                  <small style={{ color: "var(--color-cinnabar)" }}>
                                    警告：历史冻结快照只能回查，不能作为本轮新核验依据。
                                  </small>
                                )}
                                {ev && (
                                  <p className="rc-quote-scroll">{ev.quote}</p>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* Read-only Local Inspection Panel (ZERO send-to-model buttons) */}
                  <div className="rc-inspect-box">
                    <div className="rt-row">
                      <strong>本地只读门禁与上下文检查（不调用模型）</strong>
                      <span className="rt-spacer" />
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={inspectBusy}
                        onClick={() => void handleRunMethodCheck()}
                      >
                        <ShieldCheck size={13} aria-hidden="true" />
                        本地 M07 门禁检查
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={inspectBusy}
                        onClick={() => void handleRunContextPreview()}
                      >
                        <Eye size={13} aria-hidden="true" />
                        本地上下文预览
                      </button>
                    </div>

                    {inspectError && (
                      <div className="rc-callout rc-callout-danger" role="alert">
                        <span>{inspectError}</span>
                      </div>
                    )}

                    {methodCheck && (
                      <div className="rt-stack">
                        <div className="rc-kv">
                          <span
                            className={`badge ${
                              methodCheck.allowed
                                ? "badge-runtime"
                                : "badge-stale"
                            }`}
                          >
                            allowed: {String(methodCheck.allowed)}
                          </span>
                          <span className="badge mono">
                            validated: {String(methodCheck.validated)}
                          </span>
                          <span className="badge mono">
                            academicReview:{" "}
                            {methodCheck.academicReview ?? "blocked"}
                          </span>
                        </div>
                        <div className="rc-kv">
                          <strong>实际执行门禁 (enforcedMethodIds)：</strong>
                          {(methodCheck.enforcedMethodIds ?? []).map((id) => (
                            <span key={id} className="badge badge-runtime mono">
                              {id}
                            </span>
                          ))}
                        </div>
                        <div className="rc-kv">
                          <span>参考匹配 (activeMethodIds，不代表门禁通过)：</span>
                          {methodCheck.activeMethodIds.map((id) => (
                            <span key={id} className="badge mono">
                              {id}
                            </span>
                          ))}
                        </div>
                        {methodCheck.refuseReasons.length > 0 && (
                          <ul className="rc-diag-list">
                            {methodCheck.refuseReasons.map((r, i) => (
                              <li key={i}>{r}</li>
                            ))}
                          </ul>
                        )}
                      </div>
                    )}

                    {ctxPreview && (
                      <div className="rt-stack">
                        <div className="rc-kv">
                          <span className="badge mono">
                            cacheKey: {ctxPreview.cacheKey.slice(0, 12)}
                          </span>
                          <span className="badge mono">
                            {ctxPreview.tokenEstimate} / {ctxPreview.maxTokens}{" "}
                            tokens
                          </span>
                          <span className="badge mono">
                            C3={ctxPreview.layerCounts.C3_claims ?? 0} · C4=
                            {ctxPreview.layerCounts.C4_passages ?? 0}
                          </span>
                          <span className="badge mono">
                            omitted={ctxPreview.omitted.length}
                          </span>
                        </div>
                        <pre className="rc-preview-scroll">
                          {ctxPreview.text}
                        </pre>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* TAB 3: Ranked Catalog Search & Verified Extraction */}
      {tab === "search" && (
        <div className="rt-stack">
          {!cards.length ? (
            <div className="rt-empty">
              <strong>请先保存研读卡</strong>
              <p>补证检索严格基于研读卡某项解释已登记的精确短语。</p>
            </div>
          ) : (
            <div className="rc-inspect-box">
              <div className="rc-positions-grid">
                <label className="rc-field">
                  选择研读卡
                  <select
                    aria-label="检索研读卡"
                    value={searchCardId}
                    onChange={(e) => setSearchCardId(e.target.value)}
                  >
                    {cards.map((c) => (
                      <option
                        key={c.id}
                        value={c.id}
                        disabled={c.state === "stale"}
                      >
                        {c.id.slice(0, 8)} · r{c.revision} · {c.state}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="rc-field">
                  选择待补证解释
                  <select
                    aria-label="检索解释项"
                    value={searchClaimId}
                    onChange={(e) => setSearchClaimId(e.target.value)}
                  >
                    {(searchCard?.positions ?? []).map((pos, idx) => (
                      <option
                        key={pos.claimId}
                        value={pos.claimId}
                        disabled={!pos.queries.length}
                      >
                        解释 {idx + 1}（短语 {pos.queries.length} 条）
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              {selectedSearchPos && (
                <div className="rc-kv">
                  <span>精确短语：</span>
                  {selectedSearchPos.queries.length ? (
                    selectedSearchPos.queries.map((q) => (
                      <span key={q} className="badge mono">
                        {q}
                      </span>
                    ))
                  ) : (
                    <span>无已登记补证短语</span>
                  )}
                </div>
              )}

              <div className="rc-callout">
                <strong>检索范围说明（点击检索前确认）：</strong>
                <div className="rt-row">
                  <label className="rc-check-item">
                    <input
                      type="radio"
                      name="rc-scope-mode"
                      checked={scopeMode === "all"}
                      onChange={() => setScopeMode("all")}
                    />
                    <span>扫描全部本地馆藏目录（{home.catalog.length} 份）</span>
                  </label>
                  <label className="rc-check-item">
                    <input
                      type="radio"
                      name="rc-scope-mode"
                      checked={scopeMode === "selected"}
                      onChange={() => setScopeMode("selected")}
                    />
                    <span>仅检索指定目录条目</span>
                  </label>
                </div>
                {scopeMode === "selected" && (
                  <div className="rc-counter-checks">
                    {home.catalog.map((book) => {
                      const checked = selectedDocs.includes(book.id);
                      return (
                        <label className="rc-check-item" key={book.id}>
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() =>
                              setSelectedDocs((prev) =>
                                checked
                                  ? prev.filter((id) => id !== book.id)
                                  : [...prev, book.id],
                              )
                            }
                          />
                          <span>
                            {book.title} · {book.edition} ({book.id.slice(0, 8)})
                          </span>
                        </label>
                      );
                    })}
                  </div>
                )}
              </div>

              <div className="rt-row">
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  disabled={
                    !searchCard ||
                    searchCard.state === "stale" ||
                    !selectedSearchPos?.queries.length
                  }
                  onClick={() => void handleSearch()}
                >
                  <FileSearch size={13} aria-hidden="true" />
                  按反证缺口检索馆藏
                </button>
                <small>
                  单次写请求返回候选；得分仅反映短语命中数与新文本加分，不证明反驳关系。
                </small>
              </div>
            </div>
          )}

          {extractError && (
            <div className="rc-callout rc-callout-danger" role="alert">
              <span>{extractError}</span>
            </div>
          )}

          {[...searches].reverse().map((rec) => {
            const live = liveCandidates[rec.id];
            return (
              <div className="rc-search-record" key={rec.id}>
                <div className="rt-row">
                  <strong className="mono">
                    检索 {rec.id.slice(0, 8)} · r{rec.revision}
                  </strong>
                  <span
                    className={`badge ${
                      rec.outcome === "candidates"
                        ? rec.complete
                          ? "badge-runtime"
                          : "badge-warning"
                        : rec.outcome === "incomplete"
                          ? "badge-stale"
                          : ""
                    }`}
                  >
                    {rec.outcome}
                  </span>
                  {!rec.complete && (
                    <span className="badge badge-stale">
                      范围不完整 (complete=false)
                    </span>
                  )}
                  <span className="rt-muted mono">
                    核验 {rec.verifiedDocs} 份 · 命中 {rec.matchedVersions} 版 ·{" "}
                    {rec.algorithm}
                  </span>
                </div>

                {!rec.complete && rec.unavailable.length > 0 && (
                  <div className="rc-callout rc-callout-warning">
                    <strong>
                      <ShieldAlert
                        size={12}
                        style={{ verticalAlign: "-1px" }}
                        aria-hidden="true"
                      />{" "}
                      未能核验的目录 ID（不得视为无反证）：
                    </strong>
                    <span className="mono">{rec.unavailable.join(", ")}</span>
                  </div>
                )}

                {rec.outcome === "noMatchInScope" && (
                  <div className="rc-callout">
                    <span>
                      已核验范围内未命中精确短语（noMatchInScope）。这仅说明本次核验范围与精确字面无匹配，绝不等于原文缺席或不存在反证。
                    </span>
                  </div>
                )}

                {rec.outcome === "candidates" && (
                  <small>
                    候选排序得分不证明反驳关系；须经研究者确认导入对应版本并摘录，再手动修订研读卡选择类别与论证作用。
                  </small>
                )}

                {!live && rec.results.length > 0 && (
                  <div className="rc-callout">
                    <span>
                      未确认候选正文仅随当次检索响应返回，刷新或重开后请重新检索。
                    </span>
                  </div>
                )}

                {rec.results.map((summary, idx) => {
                  const hit = live?.hits[idx];
                  const extractedId = summary.evidence;
                  return (
                    <div className="rc-hit-card" key={`${rec.id}-${idx}`}>
                      <div className="rt-row">
                        <strong className="mono">
                          #{idx + 1} · score {summary.score}
                        </strong>
                        <span>
                          {summary.title} · {summary.edition}
                        </span>
                        <span className="badge mono">行 {summary.line}</span>
                        {summary.newText && (
                          <span className="badge badge-matched">新文本</span>
                        )}
                        {summary.matched.map((m) => (
                          <span key={m} className="badge mono">
                            命中 {m}
                          </span>
                        ))}
                      </div>
                      {hit && <p className="rc-quote-scroll">{hit.quote}</p>}
                      <div className="rt-row">
                        {extractedId ? (
                          <>
                            <span className="badge badge-matched mono">
                              已摘录 → [[{extractedId}]]
                            </span>
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => {
                                const target = cards.find(
                                  (c) =>
                                    c.id === rec.cardId &&
                                    isLatestReadingCard(cards, c.id),
                                );
                                if (target) startRevision(target);
                                else setTab("builder");
                              }}
                            >
                              去修订研读卡以手动选用
                            </button>
                          </>
                        ) : hit ? (
                          <button
                            type="button"
                            className="btn btn-sm"
                            onClick={() => void handleExtract(rec.id, idx, hit)}
                          >
                            确认导入版本并摘录
                          </button>
                        ) : null}
                      </div>
                    </div>
                  );
                })}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
