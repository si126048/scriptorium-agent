import { ParagraphSupport } from "./SupportDesk";
import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
} from "react";
import {
  AlertTriangle,
  CheckCircle2,
  GitCompareArrows,
  ListChecks,
  Play,
  RefreshCw,
  ShieldAlert,
} from "lucide-react";
import "./ChapterDesk.css";
import type { Desk } from "./ResearchBar";
import {
  analyzeChapterDraft,
  assemblePaper,
  asWorkWithPaper,
  classifyChapterQueues,
  extractPaper,
  findLocalTermVariants,
  hasWriterReviewerModelConflict,
  isSelfReview,
  planChapterTask,
  reviewChapter,
  saveChapter,
  saveTerms,
  syncOutline,
  willAssembleOverwrite,
  type ChapterItem,
  type ChapterLang,
  type ChapterTrack,
  type PaperIssue,
  type PaperTerm,
} from "./adapters/chapters";

type DraftEntry = {
  title: string;
  text: string;
  author: string;
  response: string;
  queue: string;
};

type SubTab = "review" | "plan" | "terms";

function kindLabel(kind: ChapterItem["kind"]): string {
  if (kind === "intro") return "引言";
  if (kind === "conclusion") return "结论";
  return "论证";
}

function trackStatusBadge(
  track: ChapterTrack,
  isDirty: boolean,
): { label: string; cls: string } {
  if (isDirty) return { label: "未保存", cls: "badge-warning" };
  if (!track.text.trim()) return { label: "空章节", cls: "" };
  if (track.stale) return { label: "依据变化", cls: "badge-stale" };
  if (track.review?.decision === "accept")
    return { label: "已审通过", cls: "badge-matched" };
  if (track.review?.decision === "revise")
    return { label: "待修订", cls: "badge-stale" };
  return { label: "待独立审稿", cls: "badge-warning" };
}

function emptyDraftFromTrack(track: ChapterTrack): DraftEntry {
  return {
    title: track.title,
    text: track.text,
    author: track.author,
    response: "",
    queue: "",
  };
}

function isEntryDirty(
  entry: DraftEntry | undefined,
  track: ChapterTrack,
): boolean {
  if (!entry) return false;
  return (
    entry.title !== track.title ||
    entry.text !== track.text ||
    entry.author !== track.author ||
    entry.response.trim() !== "" ||
    entry.queue !== ""
  );
}

function ScopeSelector({
  claims,
  introIds,
  conclusionIds,
  onIntroChange,
  onConclusionChange,
}: {
  claims: Desk["s"]["claims"];
  introIds: string[];
  conclusionIds: string[];
  onIntroChange: (ids: string[]) => void;
  onConclusionChange: (ids: string[]) => void;
}) {
  const toggle = (list: string[], id: string, setter: (v: string[]) => void) => {
    setter(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  };
  return (
    <div className="ch-scope-grid">
      <div className="ch-scope-col">
        <h5>引言关联主张范围</h5>
        {claims.map((c, idx) => (
          <label className="ch-scope-option" key={`intro-${c.id}`}>
            <input
              type="checkbox"
              checked={introIds.includes(c.id)}
              onChange={() => toggle(introIds, c.id, onIntroChange)}
            />
            <span>
              [{idx + 1}] {c.text.slice(0, 64)}
              {c.text.length > 64 ? "…" : ""}
            </span>
          </label>
        ))}
      </div>
      <div className="ch-scope-col">
        <h5>结论关联主张范围</h5>
        {claims.map((c, idx) => (
          <label className="ch-scope-option" key={`end-${c.id}`}>
            <input
              type="checkbox"
              checked={conclusionIds.includes(c.id)}
              onChange={() => toggle(conclusionIds, c.id, onConclusionChange)}
            />
            <span>
              [{idx + 1}] {c.text.slice(0, 64)}
              {c.text.length > 64 ? "…" : ""}
            </span>
          </label>
        ))}
      </div>
    </div>
  );
}

export function ChapterDesk(desk: Desk) {
  const { s, navigate, confirmAction, report } = desk;
  const w = asWorkWithPaper(s.work);
  const paper = extractPaper(s.work);

  const [lang, setLang] = useState<ChapterLang>("zh");
  const [selectedId, setSelectedId] = useState<string>("");
  const [subTab, setSubTab] = useState<SubTab>("review");
  const [showScope, setShowScope] = useState(false);
  const [draftMap, setDraftMap] = useState<Record<string, DraftEntry>>({});
  const [conflictHint, setConflictHint] = useState<string>("");
  const [assembleTitles, setAssembleTitles] = useState<
    Record<ChapterLang, string>
  >({
    zh: w?.titles.zh || s.project.name,
    en: w?.titles.en || s.project.name,
  });
  const [reviewForm, setReviewForm] = useState({
    reviewer: "",
    decision: "revise" as "revise" | "accept",
    note: "",
    queue: "",
  });
  const [selectedResearchQueue, setSelectedResearchQueue] = useState("");
  const [termsDraft, setTermsDraft] = useState<PaperTerm[]>(paper?.terms ?? []);
  const [termsDirty, setTermsDirty] = useState(false);
  const [introScope, setIntroScope] = useState<string[]>([]);
  const [conclusionScope, setConclusionScope] = useState<string[]>([]);
  const [termsInputError, setTermsInputError] = useState("");

  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const tocRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const prevServerTitlesRef = useRef<Record<ChapterLang, string>>({
    zh: w?.titles.zh || s.project.name,
    en: w?.titles.en || s.project.name,
  });

  // Sync non-dirty assemble titles when server snapshot changes (e.g. assemble/restore)
  useEffect(() => {
    if (!w) return;
    const nextZh = w.titles.zh || s.project.name;
    const nextEn = w.titles.en || s.project.name;
    const prev = prevServerTitlesRef.current;
    setAssembleTitles((cur) => ({
      zh: cur.zh === prev.zh ? nextZh : cur.zh,
      en: cur.en === prev.en ? nextEn : cur.en,
    }));
    prevServerTitlesRef.current = { zh: nextZh, en: nextEn };
  }, [w?.titles.zh, w?.titles.en, s.project.name]); // eslint-disable-line react-hooks/exhaustive-deps

  // Sync glossary when server snapshot changes and user has no unsaved term edits
  const serverTermsKey = JSON.stringify(paper?.terms ?? []);
  useEffect(() => {
    if (!termsDirty) {
      setTermsDraft(paper?.terms ?? []);
    }
  }, [serverTermsKey, termsDirty]); // eslint-disable-line react-hooks/exhaustive-deps

  // Initialize default scope selections when claims are loaded
  const claimIdsSignature = s.claims.map((c) => c.id).join(",");
  useEffect(() => {
    if (!paper) {
      const allIds = s.claims.map((c) => c.id);
      const distinctRefs = new Set(s.claims.flatMap((c) => c.evidenceIds)).size;
      if (distinctRefs <= 12) {
        setIntroScope(allIds);
        setConclusionScope(allIds);
      } else if (allIds.length > 0) {
        setIntroScope([allIds[0]!]);
        setConclusionScope([allIds[allIds.length - 1]!]);
      }
      return;
    }
    const intro = paper.chapters.find((c) => c.kind === "intro");
    const end = paper.chapters.find((c) => c.kind === "conclusion");
    if (intro) setIntroScope(intro.claimIds);
    if (end) setConclusionScope(end.claimIds);
  }, [Boolean(paper), claimIdsSignature, paper?.chapters.length]); // eslint-disable-line react-hooks/exhaustive-deps

  const chapters = useMemo(() => paper?.chapters ?? [], [paper]);
  const activeChapter = useMemo(() => {
    if (!chapters.length) return null;
    return chapters.find((c) => c.id === selectedId) ?? chapters[0]!;
  }, [chapters, selectedId]);

  const dirtyKeys = useMemo(() => {
    const out = new Set<string>();
    for (const ch of chapters) {
      for (const l of ["zh", "en"] as const) {
        const key = `${ch.id}:${l}`;
        if (isEntryDirty(draftMap[key], ch[l])) out.add(key);
      }
    }
    return out;
  }, [chapters, draftMap]);

  const anyDirty = dirtyKeys.size > 0 || termsDirty;
  const zhDirtyCount = [...dirtyKeys].filter((k) => k.endsWith(":zh")).length;
  const enDirtyCount = [...dirtyKeys].filter((k) => k.endsWith(":en")).length;

  const activeKey = activeChapter ? `${activeChapter.id}:${lang}` : "";
  const activeTrack = activeChapter ? activeChapter[lang] : null;
  const currentEntry: DraftEntry = activeChapter && activeTrack
    ? draftMap[activeKey] ?? emptyDraftFromTrack(activeTrack)
    : { title: "", text: "", author: "", response: "", queue: "" };
  const currentDirty = activeKey ? dirtyKeys.has(activeKey) : false;

  const analysis = useMemo(
    () =>
      activeChapter
        ? analyzeChapterDraft(activeChapter, currentEntry.text)
        : null,
    [activeChapter, currentEntry.text],
  );

  const localTermHits = useMemo(
    () =>
      paper
        ? findLocalTermVariants(
            currentEntry.text,
            currentEntry.title,
            paper.terms,
            lang,
          )
        : [],
    [paper, currentEntry.text, currentEntry.title, lang],
  );

  const researchQueues = useMemo(
    () =>
      activeChapter && w
        ? classifyChapterQueues(s, w, activeChapter, lang, "research")
        : [],
    [s, w, activeChapter, lang],
  );
  const writeQueues = useMemo(
    () =>
      activeChapter && w
        ? classifyChapterQueues(s, w, activeChapter, lang, "write")
        : [],
    [s, w, activeChapter, lang],
  );
  const reviewQueues = useMemo(
    () =>
      activeChapter && w
        ? classifyChapterQueues(s, w, activeChapter, lang, "review")
        : [],
    [s, w, activeChapter, lang],
  );

  // Reset queue selections when switching chapter or language
  useEffect(() => {
    setSelectedResearchQueue("");
    setReviewForm((f) => ({ ...f, queue: "" }));
    setConflictHint("");
  }, [activeKey]);

  const evidenceById = useMemo(
    () => new Map(s.evidence.map((e) => [e.id, e])),
    [s.evidence],
  );
  const sourceById = useMemo(
    () => new Map(s.sources.map((src) => [src.id, src])),
    [s.sources],
  );
  const claimById = useMemo(
    () => new Map(s.claims.map((c) => [c.id, c])),
    [s.claims],
  );

  if (!w) return null;

  function patchDraft(patch: Partial<DraftEntry>) {
    if (!activeChapter || !activeTrack) return;
    setDraftMap((prev) => ({
      ...prev,
      [activeKey]: {
        ...(prev[activeKey] ?? emptyDraftFromTrack(activeTrack)),
        ...patch,
      },
    }));
  }

  function insertIntoEditor(snippet: string) {
    const el = textareaRef.current;
    if (!el) {
      patchDraft({ text: currentEntry.text + snippet });
      return;
    }
    const start = el.selectionStart ?? currentEntry.text.length;
    const end = el.selectionEnd ?? start;
    const nextText =
      currentEntry.text.slice(0, start) +
      snippet +
      currentEntry.text.slice(end);
    patchDraft({ text: nextText });
    requestAnimationFrame(() => {
      el.focus();
      el.setSelectionRange(start + snippet.length, start + snippet.length);
    });
  }

  function jumpToIssue(issue: PaperIssue) {
    if (issue.lang === "zh" || issue.lang === "en") setLang(issue.lang);
    if (issue.id && chapters.some((c) => c.id === issue.id)) {
      setSelectedId(issue.id);
    }
  }

  function onTocKeyDown(e: KeyboardEvent<HTMLButtonElement>, index: number) {
    if (!chapters.length) return;
    let next = index;
    if (e.key === "ArrowDown") next = (index + 1) % chapters.length;
    else if (e.key === "ArrowUp")
      next = (index - 1 + chapters.length) % chapters.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = chapters.length - 1;
    else return;
    e.preventDefault();
    setSelectedId(chapters[next]!.id);
    tocRefs.current[next]?.focus();
  }

  // --- Unenabled Mode ---
  if (!paper) {
    const distinctRefs = new Set(s.claims.flatMap((c) => c.evidenceIds)).size;
    return (
      <section className="ch-desk" aria-label="章节论文工作台">
        <div className="ch-header">
          <div className="ch-header-title">
            <span className="ch-eyebrow">CHAPTER WORKBENCH · 4.0</span>
            <h4>章节论文工作台（尚未启用）</h4>
          </div>
          <span className="badge">全文模式运行中</span>
        </div>
        <div className="ch-callout ch-callout-info">
          <strong>启用前说明（无一键清空）：</strong>
          <span>
            下方既有全文编辑、导出与审批流程保持不变。启用章节模式后，正式定稿须满足：全部章节通过独立审稿、术语变体与依据变更全部处理、且中英文两稿均按章节重新合成为全文，随后继续原有四项审查与人工批准。
          </span>
        </div>
        {s.claims.length > 0 && (
          <div className="ch-scope-box">
            <div className="rt-row">
              <strong>总论章节范围（可选）</strong>
              <span className="badge mono">全篇独立引文 {distinctRefs} 条</span>
              {distinctRefs > 12 && (
                <span className="badge badge-warning">
                  超过 12 条上限 · 建议缩小引言/结论范围
                </span>
              )}
            </div>
            {s.claims.length > 1 && (
              <ScopeSelector
                claims={s.claims}
                introIds={introScope}
                conclusionIds={conclusionScope}
                onIntroChange={setIntroScope}
                onConclusionChange={setConclusionScope}
              />
            )}
          </div>
        )}
        <div className="rt-row">
          <button
            type="button"
            className="btn btn-primary"
            disabled={!s.claims.length}
            onClick={() => {
              const payload: {
                introClaimIds?: string[];
                conclusionClaimIds?: string[];
              } = {};
              if (s.claims.length > 1) {
                if (!introScope.length || !conclusionScope.length) {
                  report("引言与结论至少各需选择一项主张。");
                  return;
                }
                payload.introClaimIds = introScope;
                payload.conclusionClaimIds = conclusionScope;
              }
              void syncOutline(desk, payload);
            }}
          >
            启用章节模式
          </button>
          {!s.claims.length && (
            <small>请先在「证据与论证」建立至少一条有证据的主张。</small>
          )}
        </div>
      </section>
    );
  }

  // --- Enabled Mode ---
  const mustRevise = activeTrack?.review?.decision === "revise";
  const unchangedOnRevise =
    mustRevise && currentEntry.text === activeTrack.text;
  const missingResponseOnRevise =
    mustRevise && !currentEntry.response.trim();
  const writerModelConflict = activeTrack
    ? hasWriterReviewerModelConflict(w, activeTrack)
    : false;
  const selfReviewBlocked = activeTrack
    ? isSelfReview(activeTrack, reviewForm.reviewer)
    : false;
  const canSubmitSave = Boolean(
    activeChapter &&
      analysis?.canSave &&
      currentEntry.title.trim() &&
      currentEntry.author.trim() &&
      !unchangedOnRevise &&
      !missingResponseOnRevise,
  );
  const canSubmitReview = Boolean(
    activeChapter &&
      activeTrack &&
      activeTrack.text.trim() &&
      !activeTrack.stale &&
      !activeTrack.review &&
      !currentDirty &&
      reviewForm.reviewer.trim() &&
      reviewForm.note.trim() &&
      !selfReviewBlocked,
  );

  const activeIssues = activeChapter
    ? paper.issues.filter(
        (iss) =>
          iss.id === activeChapter.id && (!iss.lang || iss.lang === lang),
      )
    : [];

  async function handleSaveChapter() {
    if (!activeChapter || !activeTrack || !analysis) return;
    if (!currentEntry.title.trim() || !currentEntry.author.trim()) {
      report("请填写章节标题与作者署名。");
      return;
    }
    if (!analysis.canSave) {
      report(analysis.errors[0] ?? "请先修正章节段落与引文标记。");
      return;
    }
    if (unchangedOnRevise) {
      report("退修要求必须实质修改正文后再保存。");
      return;
    }
    if (missingResponseOnRevise) {
      report("退修重提时必须填写修订说明（response）。");
      return;
    }
    setConflictHint("");
    const payload: {
      id: string;
      lang: ChapterLang;
      title: string;
      text: string;
      author: string;
      response?: string;
      queue?: string;
    } = {
      id: activeChapter.id,
      lang,
      title: currentEntry.title.trim(),
      text: currentEntry.text,
      author: currentEntry.author.trim(),
    };
    if (mustRevise) payload.response = currentEntry.response.trim();
    if (currentEntry.queue) payload.queue = currentEntry.queue;
    const ok = await saveChapter(desk, payload);
    if (ok) {
      setDraftMap((prev) => {
        const next = { ...prev };
        delete next[activeKey];
        return next;
      });
      setConflictHint("");
    } else {
      setConflictHint(
        "保存未成功（可能是版本冲突 HTTP 409 或校验拒绝）。当前输入已完整保留，请先查看错误提示或刷新项目版本后再重试。",
      );
    }
  }

  async function handleReviewSubmit() {
    if (!activeChapter || !activeTrack) return;
    if (selfReviewBlocked) {
      report("独立审稿人不能与本章作者或历史作者同名。");
      return;
    }
    const payload: {
      id: string;
      lang: ChapterLang;
      reviewer: string;
      decision: "revise" | "accept";
      note: string;
      queue?: string;
    } = {
      id: activeChapter.id,
      lang,
      reviewer: reviewForm.reviewer.trim(),
      decision: reviewForm.decision,
      note: reviewForm.note.trim(),
    };
    if (reviewForm.queue) payload.queue = reviewForm.queue;
    const ok = await reviewChapter(desk, payload);
    if (ok) {
      setReviewForm({
        reviewer: reviewForm.reviewer,
        decision: "revise",
        note: "",
        queue: "",
      });
    }
  }

  async function handlePlan(mode: "research" | "write" | "review") {
    if (!activeChapter) return;
    const payload: {
      id: string;
      lang: ChapterLang;
      mode: "research" | "write" | "review";
      researchQueue?: string;
    } = { id: activeChapter.id, lang, mode };
    if (mode === "write" && selectedResearchQueue) {
      payload.researchQueue = selectedResearchQueue;
    }
    const ok = await planChapterTask(desk, payload);
    if (ok) navigate("discussion");
  }

  async function handleAssemble() {
    const title = (assembleTitles[lang] || s.project.name).trim();
    if (!title) {
      report("请填写合稿总标题。");
      return;
    }
    const overwrite = willAssembleOverwrite(w!, paper!, lang, title);
    if (overwrite) {
      const ok = await confirmAction({
        title: `覆盖${lang === "zh" ? "中文" : "English"}现有全文？`,
        message: `检测到当前${lang === "zh" ? "中文" : "English"}全文或总标题与即将按章节合成的内容不同。确认覆盖后将写入新草稿，并清空原有四审与批准状态。`,
        confirmLabel: "确认覆盖合成",
        cancelLabel: "保留现有全文",
        tone: "danger",
      });
      if (!ok) return;
    }
    await assemblePaper(desk, { lang, title, overwrite });
  }

  async function handleSaveTerms() {
    setTermsInputError("");
    for (const row of termsDraft) {
      if (!row.zh.trim() || !row.en.trim()) {
        setTermsInputError("每条术语必须同时填写中文规范词与英文规范词。");
        return;
      }
    }
    const cleaned = termsDraft.map((t) => ({
      zh: t.zh.trim(),
      en: t.en.trim(),
      zhVariants: t.zhVariants.map((v) => v.trim()).filter(Boolean),
      enVariants: t.enVariants.map((v) => v.trim()).filter(Boolean),
    }));
    const ok = await saveTerms(desk, cleaned);
    if (ok) setTermsDirty(false);
  }

  const allRevisionsReady =
    !paper.issues.length &&
    paper.assembled.zh &&
    paper.assembled.en;

  return (
    <section className="ch-desk" aria-label="章节论文工作台">
      <div className="ch-header">
        <div className="ch-header-title">
          <span className="ch-eyebrow">CHAPTER WORKBENCH · 4.0</span>
          <h4>章节论文工作台</h4>
        </div>
        <div className="ch-header-actions">
          <div className="ch-lang-toggle" role="tablist" aria-label="章节语言">
            {(["zh", "en"] as const).map((l) => {
              const count = l === "zh" ? zhDirtyCount : enDirtyCount;
              return (
                <button
                  type="button"
                  role="tab"
                  key={l}
                  aria-selected={lang === l}
                  className={`ch-lang-btn ${lang === l ? "is-active" : ""}`}
                  onClick={() => setLang(l)}
                >
                  {l === "zh" ? "中文" : "English"}
                  {count > 0 && (
                    <span
                      className="ch-dirty-dot"
                      title={`${count} 章未保存`}
                      aria-label={`${count} 章未保存`}
                    />
                  )}
                </button>
              );
            })}
          </div>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setShowScope((v) => !v)}
          >
            <RefreshCw size={13} aria-hidden="true" />
            目录范围设置
          </button>
        </div>
      </div>

      {/* Global sync & release honesty strip */}
      <div className="ch-status-strip">
        <span
          className={`badge ${paper.assembled.zh ? "badge-matched" : "badge-warning"}`}
        >
          {paper.assembled.zh ? "中文全文已同步" : "中文全文脱节"}
        </span>
        <span
          className={`badge ${paper.assembled.en ? "badge-matched" : "badge-warning"}`}
        >
          {paper.assembled.en ? "English 已同步" : "English 脱节"}
        </span>
        <span
          className={`badge ${
            w.approved
              ? "badge-matched"
              : allRevisionsReady
                ? "badge-pending"
                : "badge-warning"
          }`}
        >
          {w.approved
            ? `已由 ${w.approved.name} 批准`
            : allRevisionsReady
              ? "章节就绪 · 仍待四审与人工批准"
              : `待处理阻塞 ${paper.issues.length} 项`}
        </span>
        {anyDirty && (
          <span className="badge badge-warning">存在未保存编辑</span>
        )}
      </div>

      {(!paper.assembled.zh || !paper.assembled.en) && (
        <div className="ch-callout ch-callout-warning">
          <strong>手工全文与章节版本提示：</strong>
          <span>
            当下方手工全文未由当前章节合成或已另行改动时，会失去同步标识；旧全文仍可导出为草稿，定稿前请将修改回填至对应章节并重新合稿。
          </span>
        </div>
      )}

      {/* Assemble bar */}
      <div className="ch-assemble-bar">
        <span className="mono" style={{ fontSize: 11.5 }}>
          合稿至 {lang === "zh" ? "中文" : "English"} 全文
        </span>
        <input
          aria-label="合稿总标题"
          value={assembleTitles[lang]}
          onChange={(e) =>
            setAssembleTitles((prev) => ({ ...prev, [lang]: e.target.value }))
          }
          placeholder={
            lang === "zh" ? "输入中文总标题" : "Enter English manuscript title"
          }
        />
        <button
          type="button"
          className="btn btn-primary btn-sm"
          disabled={chapters.some((c) => !c[lang].text.trim() || c[lang].stale)}
          onClick={() => void handleAssemble()}
        >
          <GitCompareArrows size={13} aria-hidden="true" />
          合成{lang === "zh" ? "中文" : "英文"}全文
        </button>
      </div>

      {/* Blockers */}
      {paper.issues.length > 0 && (
        <div className="ch-blockers" role="status" aria-label="正式定稿阻塞项">
          <div className="ch-blockers-head">
            <span>
              <ShieldAlert size={13} style={{ verticalAlign: "-2px" }} aria-hidden="true" />{" "}
              当前阻塞 {paper.issues.length} 项（处理完毕后仍须四项审查与人工批准）
            </span>
          </div>
          <ul className="ch-issue-list">
            {paper.issues.map((iss, idx) => {
              const targetCh = chapters.find((c) => c.id === iss.id);
              const prefix = [
                iss.lang ? iss.lang.toUpperCase() : "全篇",
                targetCh ? kindLabel(targetCh.kind) : "",
                iss.paragraph ? `段 ${iss.paragraph.slice(0, 6)}` : "",
              ]
                .filter(Boolean)
                .join(" · ");
              return (
                <li key={`${iss.lang}-${iss.id}-${iss.paragraph}-${idx}`}>
                  <button
                    type="button"
                    className="ch-issue-btn"
                    onClick={() => jumpToIssue(iss)}
                  >
                    <strong className="mono">{prefix}</strong>：{iss.message}
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      )}

      {/* Outline scope sync drawer */}
      {showScope && (
        <div className="ch-scope-box">
          <div className="rt-row">
            <strong>同步章节目录（保留同主张正文）</strong>
            <span className="rt-spacer" />
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setShowScope(false)}
            >
              收起
            </button>
          </div>
          <ScopeSelector
            claims={s.claims}
            introIds={introScope}
            conclusionIds={conclusionScope}
            onIntroChange={setIntroScope}
            onConclusionChange={setConclusionScope}
          />
          <div className="rt-row">
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => {
                if (!introScope.length || !conclusionScope.length) {
                  report("引言与结论至少各需选择一项主张。");
                  return;
                }
                void syncOutline(desk, {
                  introClaimIds: introScope,
                  conclusionClaimIds: conclusionScope,
                });
              }}
            >
              同步章节目录
            </button>
            <small>
              重复同步保留现有正文；若引文边界变动，对应章节将自动标为依据变化。
            </small>
          </div>
        </div>
      )}

      {/* Main 2-column workspace */}
      {activeChapter && activeTrack && analysis && (
        <div className="ch-workspace">
          {/* Ordered Chapter TOC */}
          <nav className="ch-toc" aria-label="章节目录">
            <div className="ch-toc-label">
              目录 · {chapters.length} 章 · {lang === "zh" ? "中文" : "EN"}
            </div>
            {chapters.map((ch, idx) => {
              const t = ch[lang];
              const k = `${ch.id}:${lang}`;
              const isActive = ch.id === activeChapter.id;
              const badge = trackStatusBadge(t, dirtyKeys.has(k));
              const issueCount = paper.issues.filter(
                (i) => i.id === ch.id && (!i.lang || i.lang === lang),
              ).length;
              return (
                <button
                  type="button"
                  key={ch.id}
                  ref={(el) => {
                    tocRefs.current[idx] = el;
                  }}
                  className={`ch-toc-item ${isActive ? "is-active" : ""}`}
                  aria-current={isActive ? "true" : undefined}
                  onClick={() => setSelectedId(ch.id)}
                  onKeyDown={(e) => onTocKeyDown(e, idx)}
                >
                  <div className="ch-toc-item-top">
                    <span className="mono">
                      {String(idx + 1).padStart(2, "0")} · {kindLabel(ch.kind)}
                    </span>
                    <span className={`badge ${badge.cls}`}>{badge.label}</span>
                  </div>
                  <div className="ch-toc-title">
                    {draftMap[k]?.title ?? t.title}
                  </div>
                  <div className="ch-toc-meta">
                    <span>引文 {ch.refs.length}</span>
                    <span>· 主张 {ch.claimIds.length}</span>
                    {issueCount > 0 && (
                      <span style={{ color: "var(--color-cinnabar)" }}>
                        · {issueCount} 问题
                      </span>
                    )}
                  </div>
                </button>
              );
            })}
          </nav>

          {/* Right Editor & Subpanels */}
          <div className="ch-editor-col">
            <div className="ch-goal-bar">
              <strong>
                {kindLabel(activeChapter.kind)}任务目标
                {!activeTrack.text.trim() ? "（当前为空章节，尚未撰写正文）" : ""}
              </strong>
              <span>{activeChapter.goal}</span>
            </div>

            {activeChapter.refs.length > 12 && (
              <div className="ch-callout ch-callout-warning" role="alert">
                <strong>
                  本章关联 {activeChapter.refs.length} 条引文（超过单次模型任务 12 条上限）
                </strong>
                <span>
                  请在「目录范围设置」缩小引言/结论范围，或直接由研究者人工撰写。
                </span>
              </div>
            )}

            {conflictHint && (
              <div className="ch-callout ch-callout-danger" role="alert">
                <strong>保存失败 · 已保留本地输入</strong>
                <span>{conflictHint}</span>
              </div>
            )}

            {mustRevise && (
              <div className="ch-callout ch-callout-danger" role="alert">
                <strong>
                  独立审稿要求退修（审阅人：{activeTrack.review?.reviewer} · r
                  {activeTrack.review?.revision}）
                </strong>
                <span>{activeTrack.review?.note}</span>
                <span>必须实质修改正文并填写修订说明后，方可重新提交审稿。</span>
              </div>
            )}

            {activeTrack.stale && (
              <div className="ch-callout ch-callout-warning" role="alert">
                <strong>本章证据或主张依据已变化</strong>
                <span>
                  请核对最新引文状态与目录范围，重新确认正文并保存后方可审稿与合稿。
                </span>
              </div>
            )}

            <div className="ch-meta-grid">
              <label>
                章节标题（{lang === "zh" ? "中文" : "English"}）
                <input
                  aria-label="章节标题"
                  maxLength={180}
                  value={currentEntry.title}
                  onChange={(e) => patchDraft({ title: e.target.value })}
                />
              </label>
              <label>
                本章作者署名
                <input
                  aria-label="章节作者"
                  maxLength={100}
                  value={currentEntry.author}
                  onChange={(e) => patchDraft({ author: e.target.value })}
                  placeholder="研究者姓名"
                />
              </label>
            </div>

            <textarea
              ref={textareaRef}
              className="ch-textarea"
              aria-label="章节正文"
              lang={lang}
              data-unsaved={anyDirty ? "true" : "false"}
              value={currentEntry.text}
              onChange={(e) => patchDraft({ text: e.target.value })}
              placeholder={
                lang === "zh"
                  ? "使用空行分隔段落。每段须包含至少一个本章 [[16位引文ID]]，全部段落合计须覆盖本章全部证据。模型回答不可作为新原典。"
                  : "Separate paragraphs with blank lines. Each paragraph must include at least one chapter [[16-hex evidence id]], covering all chapter refs."
              }
            />

            {/* Quick insert chapter evidence & figures */}
            <div className="ch-chip-rail">
              <small className="mono">
                本章引文覆盖 {analysis.coveredRefs.length} /{" "}
                {activeChapter.refs.length}
              </small>
              {activeChapter.refs.map((refId, idx) => {
                const ev = evidenceById.get(refId);
                const missing = analysis.missingRefs.includes(refId);
                return (
                  <button
                    type="button"
                    key={refId}
                    className={`btn btn-sm ${missing ? "" : "btn-ghost"}`}
                    title={ev?.quote ?? "引文详情不可用"}
                    onClick={() => insertIntoEditor(`[[${refId}]]`)}
                  >
                    {missing ? "待引 " : "已引 "}[{idx + 1}] {refId.slice(0, 6)}
                  </button>
                );
              })}
              {w.figures
                .filter((f) => f.status !== "stale")
                .map((fig) => (
                  <button
                    type="button"
                    key={fig.id}
                    className="btn btn-sm"
                    onClick={() => insertIntoEditor(`{{fig:${fig.id}}}`)}
                  >
                    插图 · {fig.caption}
                  </button>
                ))}
            </div>

            {/* Optional link to fresh accepted write queue */}
            {writeQueues.length > 0 && (
              <div className="ch-subpanel">
                <div className="rt-row">
                  <label className="ch-field rt-flex">
                    关联已采纳写作队列（可选）
                    <select
                      aria-label="关联写作队列"
                      value={currentEntry.queue}
                      onChange={(e) => patchDraft({ queue: e.target.value })}
                    >
                      <option value="">不关联模型写作任务</option>
                      {writeQueues.map(({ queue, reusable, staleReason }) => (
                        <option
                          key={queue.id}
                          value={queue.id}
                          disabled={!reusable}
                        >
                          {queue.id.slice(0, 8)} · r{queue.revision}
                          {reusable ? "（可关联）" : ` · 不可复用：${staleReason}`}
                        </option>
                      ))}
                    </select>
                  </label>
                  {(() => {
                    const chosen = writeQueues.find(
                      (q) => q.queue.id === currentEntry.queue && q.reusable,
                    );
                    if (!chosen?.opinion) return null;
                    return (
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() =>
                          patchDraft({ text: chosen.opinion!.text })
                        }
                      >
                        载入待编草稿
                      </button>
                    );
                  })()}
                </div>
                <small>
                  模型输出仅作待编建议，不会自动保存；载入后须人工核对双括号引文并点击「保存本章」。
                </small>
              </div>
            )}

            {/* Revision response required when review.decision === "revise" */}
            {mustRevise && (
              <label className="ch-field">
                修订说明（退修重提必填）
                <input
                  aria-label="修订说明"
                  maxLength={2000}
                  value={currentEntry.response}
                  onChange={(e) => patchDraft({ response: e.target.value })}
                  placeholder="说明针对审稿意见所做的实质改动与范围限定"
                />
              </label>
            )}

            {/* Live validation & term hits */}
            {analysis.errors.length > 0 && (
              <ul className="ch-diag-list" role="alert" aria-label="段落校验错误">
                {analysis.errors.map((err, i) => (
                  <li key={i}>{err}</li>
                ))}
              </ul>
            )}

            {localTermHits.length > 0 && (
              <ul className="ch-diag-list is-warn" role="status" aria-label="术语变体提示">
                {localTermHits.map((hit, i) => (
                  <li key={i}>
                    {hit.location === "title"
                      ? "章标题"
                      : `第 ${hit.location} 段`}
                    检测到术语变体「{hit.variant}」，建议核对规范词「
                    {hit.preferred}」（系统不会自动替换正文）
                  </li>
                ))}
              </ul>
            )}

            <div className="rt-row">
              <button
                type="button"
                className="btn btn-primary"
                disabled={!canSubmitSave}
                onClick={() => void handleSaveChapter()}
              >
                {mustRevise ? "保存修订" : "保存本章"}
              </button>
              <button
                type="button"
                className="btn"
                disabled={!currentDirty}
                onClick={() =>
                  setDraftMap((prev) => {
                    const next = { ...prev };
                    delete next[activeKey];
                    return next;
                  })
                }
              >
                放弃本章未保存改动
              </button>
              <span className="rt-spacer" />
              <small className="mono">
                {activeTrack.revision ? `本章 r${activeTrack.revision}` : "尚未保存"}
                {activeTrack.history.length
                  ? ` · 历史 ${activeTrack.history.length}`
                  : ""}
              </small>
            </div>

            {/* Paragraph-by-paragraph evidence & claim traceability */}
            <div className="ch-paragraphs" aria-label="段落证据回查">
              <div className="rt-row">
                <strong>
                  <ListChecks size={14} style={{ verticalAlign: "-2px" }} aria-hidden="true" />{" "}
                  段落主张与原文回查（{analysis.paragraphs.length} 段）
                </strong>
                <span className="rt-spacer" />
                <small>双括号仅引用已核验原典；模型回答不可当作新原典</small>
              </div>
              {!analysis.paragraphs.length ? (
                <div className="rt-empty-inline">
                  尚未撰写正文。可参考上方任务目标编写，或切换到「模型单步排队」安排辅助研究/写作。
                </div>
              ) : (
                analysis.paragraphs.map((para) => {
                  const savedPara =
                    !currentDirty && activeTrack.paragraphs[para.index - 1]
                      ? activeTrack.paragraphs[para.index - 1]
                      : null;
                  const paraIssues = savedPara
                    ? activeIssues.filter((i) => i.paragraph === savedPara.id)
                    : [];
                  const hasProblem =
                    para.errors.length > 0 || paraIssues.length > 0;
                  return (
                    <article
                      key={`${para.index}-${savedPara?.id ?? "draft"}`}
                      className={`ch-para-card ${hasProblem ? "has-issue" : ""}`}
                    >
                      <div className="ch-para-head">
                        <strong className="mono">第 {para.index} 段</strong>
                        {savedPara && (
                          <span className="badge mono">
                            ID {savedPara.id.slice(0, 8)}
                          </span>
                        )}
                        <span className="badge mono">
                          引文 {para.refs.length}
                        </span>
                        <span className="badge mono">
                          主张 {para.claimIds.length}
                        </span>
                        {para.outOfScopeRefs.length > 0 && (
                          <span className="badge badge-stale">引用越界</span>
                        )}
                        {para.malformedToken && (
                          <span className="badge badge-stale">标记畸形</span>
                        )}
                      </div>

                      {para.claimIds.length > 0 && (
                        <div className="ch-para-claims">
                          关联主张：
                          {para.claimIds
                            .map((cid) => claimById.get(cid)?.text ?? cid)
                            .join(" ｜ ")}
                        </div>
                      )}

                      <ParagraphSupport s={s} claims={para.claimIds} refs={para.refs} />
                      {paraIssues.map((iss, idx) => (
                        <div key={idx} className="ch-callout ch-callout-warning">
                          <span>{iss.message}</span>
                        </div>
                      ))}

                      {para.refs.map((refId) => {
                        const ev = evidenceById.get(refId);
                        const src = ev ? sourceById.get(ev.sourceId) : undefined;
                        const isStale = !ev || ev.status !== "matched";
                        return (
                          <div
                            key={refId}
                            className={`ch-quote-card ${isStale ? "is-stale" : ""}`}
                          >
                            <div className="ch-quote-meta">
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
                              {isStale && (
                                <span style={{ color: "var(--color-cinnabar)" }}>
                                  {ev ? "引文已失效" : "未找到对应原典引文"}
                                </span>
                              )}
                            </div>
                            {ev && (
                              <p className="ch-quote-scroll">{ev.quote}</p>
                            )}
                          </div>
                        );
                      })}
                    </article>
                  );
                })
              )}
            </div>

            {/* Sub-tabs: Review/History | Single-Step Queue | Terms */}
            <div className="ch-subtabs" role="tablist" aria-label="章节工作流面板">
              {(
                [
                  ["review", `独立审稿与历史 (${activeTrack.history.length})`],
                  ["plan", "模型单步排队"],
                  ["terms", `双语术语表 (${paper.terms.length})`],
                ] as const
              ).map(([id, label]) => (
                <button
                  type="button"
                  role="tab"
                  key={id}
                  aria-selected={subTab === id}
                  className={`ch-subtab-btn ${subTab === id ? "is-active" : ""}`}
                  onClick={() => setSubTab(id)}
                >
                  {label}
                </button>
              ))}
            </div>

            {/* Sub-panel 1: Independent Review & History */}
            {subTab === "review" && (
              <div className="ch-subpanel">
                <div className="rt-row">
                  <strong>当前审稿状态</strong>
                  {activeTrack.review ? (
                    <span
                      className={`badge ${
                        activeTrack.review.decision === "accept"
                          ? "badge-matched"
                          : "badge-stale"
                      }`}
                    >
                      {activeTrack.review.decision === "accept"
                        ? "已通过独立审稿"
                        : "要求退修"}{" "}
                      · {activeTrack.review.reviewer} · r
                      {activeTrack.review.revision}
                    </span>
                  ) : (
                    <span className="badge badge-pending">待独立审稿</span>
                  )}
                </div>

                {activeTrack.review ? (
                  <div className="ch-callout">
                    <span>审稿意见：{activeTrack.review.note}</span>
                    {activeTrack.review.decision === "revise" ? (
                      <small>
                        存在退修要求：请先修改正文并填写修订说明保存本章，再提交复审。
                      </small>
                    ) : (
                      <small>
                        本章独立审稿已通过；不等同全篇四项审查或正式批准。
                      </small>
                    )}
                  </div>
                ) : (
                  <div className="rt-stack">
                    {currentDirty && (
                      <div className="ch-callout ch-callout-warning">
                        <span>请先保存当前未保存改动，再提交独立审稿。</span>
                      </div>
                    )}
                    <div className="ch-meta-grid">
                      <label>
                        独立审阅人姓名
                        <input
                          aria-label="独立审阅人"
                          maxLength={100}
                          value={reviewForm.reviewer}
                          onChange={(e) =>
                            setReviewForm((f) => ({
                              ...f,
                              reviewer: e.target.value,
                            }))
                          }
                          placeholder="不能与作者同名（仅作署名校验）"
                        />
                      </label>
                      <label>
                        审稿决定
                        <select
                          aria-label="审稿决定"
                          value={reviewForm.decision}
                          onChange={(e) =>
                            setReviewForm((f) => ({
                              ...f,
                              decision: e.target.value as "revise" | "accept",
                            }))
                          }
                        >
                          <option value="revise">要求退修 (revise)</option>
                          <option value="accept">通过独立审稿 (accept)</option>
                        </select>
                      </label>
                    </div>
                    {selfReviewBlocked && (
                      <div className="ch-callout ch-callout-danger" role="alert">
                        <span>
                          本章作者或历史作者不能担任独立审稿人，请更换具名审阅人。
                        </span>
                      </div>
                    )}
                    {reviewQueues.length > 0 && (
                      <label className="ch-field">
                        关联已采纳独立审稿队列（可选）
                        <select
                          aria-label="关联审稿队列"
                          value={reviewForm.queue}
                          onChange={(e) =>
                            setReviewForm((f) => ({
                              ...f,
                              queue: e.target.value,
                            }))
                          }
                        >
                          <option value="">纯人工独立审稿</option>
                          {reviewQueues.map(({ queue, reusable, staleReason }) => (
                            <option
                              key={queue.id}
                              value={queue.id}
                              disabled={!reusable}
                            >
                              {queue.id.slice(0, 8)} · r{queue.revision}
                              {reusable
                                ? "（可关联）"
                                : ` · 不可复用：${staleReason}`}
                            </option>
                          ))}
                        </select>
                      </label>
                    )}
                    <label className="ch-field">
                      审稿意见
                      <textarea
                        aria-label="审稿意见"
                        rows={3}
                        maxLength={4000}
                        value={reviewForm.note}
                        onChange={(e) =>
                          setReviewForm((f) => ({ ...f, note: e.target.value }))
                        }
                        placeholder="按段落核对引证、反例、论证边界与术语问题"
                      />
                    </label>
                    <div className="rt-row">
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        disabled={!canSubmitReview}
                        onClick={() => void handleReviewSubmit()}
                      >
                        提交审稿记录
                      </button>
                      <small>
                        模型意见不可自动通过审稿，须由研究者核实后提交。
                      </small>
                    </div>
                  </div>
                )}

                {activeTrack.history.length > 0 && (
                  <div className="ch-history-list">
                    <strong>修订与审稿历史（{activeTrack.history.length}）</strong>
                    {[...activeTrack.history].reverse().map((h, idx) => (
                      <div key={idx} className="ch-history-item">
                        <div className="rt-row">
                          <span className="badge mono">
                            r{h.revision ?? "?"}
                          </span>
                          <strong>{h.title}</strong>
                          <span className="rt-muted">作者：{h.author}</span>
                          {h.review && (
                            <span
                              className={`badge ${
                                h.review.decision === "accept"
                                  ? "badge-matched"
                                  : "badge-stale"
                              }`}
                            >
                              {h.review.decision} · {h.review.reviewer}
                            </span>
                          )}
                        </div>
                        {h.response && (
                          <small>修订说明：{h.response}</small>
                        )}
                        {h.review && (
                          <small>历史审稿：{h.review.note}</small>
                        )}
                        <div className="ch-history-preview">{h.text}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Sub-panel 2: Single-Step Model Queue */}
            {subTab === "plan" && (
              <div className="ch-subpanel">
                <div className="ch-callout ch-callout-info">
                  <strong>单步队列授权说明：</strong>
                  <span>
                    以下操作仅创建单步任务并跳转「研究讨论」，仍需预览、预留金额、明确授权并采纳。系统绝不会自动应用模型正文或自动通过审稿。
                  </span>
                </div>

                {writerModelConflict && (
                  <div className="ch-callout ch-callout-warning">
                    <AlertTriangle
                      size={13}
                      style={{ verticalAlign: "-2px" }}
                      aria-hidden="true"
                    />{" "}
                    当前「审稿」角色模型与本章写作模型相同，独立审稿会被后端拒绝；请在「模型与费用」另选模型或改用人工审稿。
                  </div>
                )}

                <label className="ch-field">
                  写作时可选转交的已采纳研读队列（仅同章同语种同版本）
                  <select
                    aria-label="选择研读队列"
                    value={selectedResearchQueue}
                    onChange={(e) => setSelectedResearchQueue(e.target.value)}
                  >
                    <option value="">不转交研读意见</option>
                    {researchQueues.map(({ queue, reusable, staleReason }) => (
                      <option
                        key={queue.id}
                        value={queue.id}
                        disabled={!reusable}
                      >
                        {queue.id.slice(0, 8)} · r{queue.revision}
                        {reusable ? "（可转交）" : ` · 不可复用：${staleReason}`}
                      </option>
                    ))}
                  </select>
                </label>

                <div className="rt-row">
                  <button
                    type="button"
                    className="btn btn-sm"
                    disabled={activeChapter.refs.length > 12 || activeTrack.stale}
                    onClick={() => void handlePlan("research")}
                  >
                    <Play size={12} aria-hidden="true" />
                    安排本章研究
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm"
                    disabled={activeChapter.refs.length > 12 || activeTrack.stale}
                    onClick={() => void handlePlan("write")}
                  >
                    <Play size={12} aria-hidden="true" />
                    安排本章写作
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm"
                    disabled={
                      activeChapter.refs.length > 12 ||
                      !activeTrack.text.trim() ||
                      activeTrack.stale ||
                      currentDirty ||
                      Boolean(activeTrack.review) ||
                      writerModelConflict
                    }
                    onClick={() => void handlePlan("review")}
                  >
                    <CheckCircle2 size={12} aria-hidden="true" />
                    安排独立审稿
                  </button>
                </div>

                {/* Display completed queues for this chapter */}
                {(
                  [
                    ["研究", researchQueues],
                    ["写作", writeQueues],
                    ["审稿", reviewQueues],
                  ] as const
                ).map(([label, items]) =>
                  items.map(({ queue, reusable, staleReason, opinion }) => (
                    <div
                      key={queue.id}
                      className={`ch-queue-card ${reusable ? "" : "is-expired"}`}
                    >
                      <div className="rt-row">
                        <strong className="mono">
                          {label} · {queue.id.slice(0, 8)} · r{queue.revision}
                        </strong>
                        <span
                          className={`badge ${reusable ? "badge-matched" : "badge-warning"}`}
                        >
                          {reusable ? "可复用" : "已过期/不可复用"}
                        </span>
                        <span className="badge">模型意见 · 非原典</span>
                      </div>
                      {staleReason && <small>{staleReason}</small>}
                      {opinion && (
                        <div className="ch-opinion-scroll">{opinion.text}</div>
                      )}
                    </div>
                  )),
                )}
              </div>
            )}

            {/* Sub-panel 3: Bilingual Terms Table */}
            {subTab === "terms" && (
              <div className="ch-subpanel">
                <div className="ch-callout">
                  <span>
                    术语变体仅作提示并阻断正式合规检查，绝不自动替换正文。若变体属于原典逐字引文，请调整术语表规则，切勿篡改原典。
                  </span>
                </div>
                {termsInputError && (
                  <div className="ch-callout ch-callout-danger" role="alert">
                    <span>{termsInputError}</span>
                  </div>
                )}
                <div className="ch-terms-table">
                  {termsDraft.map((term, idx) => (
                    <div className="ch-term-row" key={idx}>
                      <input
                        aria-label={`中文规范词 ${idx + 1}`}
                        placeholder="中文规范词"
                        value={term.zh}
                        onChange={(e) => {
                          setTermsDirty(true);
                          setTermsDraft((rows) =>
                            rows.map((r, i) =>
                              i === idx ? { ...r, zh: e.target.value } : r,
                            ),
                          );
                        }}
                      />
                      <input
                        aria-label={`英文规范词 ${idx + 1}`}
                        placeholder="English canonical"
                        value={term.en}
                        onChange={(e) => {
                          setTermsDirty(true);
                          setTermsDraft((rows) =>
                            rows.map((r, i) =>
                              i === idx ? { ...r, en: e.target.value } : r,
                            ),
                          );
                        }}
                      />
                      <input
                        aria-label={`中文变体 ${idx + 1}`}
                        placeholder="中文变体（逗号分隔）"
                        value={term.zhVariants.join(", ")}
                        onChange={(e) => {
                          setTermsDirty(true);
                          setTermsDraft((rows) =>
                            rows.map((r, i) =>
                              i === idx
                                ? {
                                    ...r,
                                    zhVariants: e.target.value
                                      .split(/[,，]/)
                                      .map((v) => v.trim()),
                                  }
                                : r,
                            ),
                          );
                        }}
                      />
                      <input
                        aria-label={`英文变体 ${idx + 1}`}
                        placeholder="EN variants (comma)"
                        value={term.enVariants.join(", ")}
                        onChange={(e) => {
                          setTermsDirty(true);
                          setTermsDraft((rows) =>
                            rows.map((r, i) =>
                              i === idx
                                ? {
                                    ...r,
                                    enVariants: e.target.value
                                      .split(/[,，]/)
                                      .map((v) => v.trim()),
                                  }
                                : r,
                            ),
                          );
                        }}
                      />
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => {
                          setTermsDirty(true);
                          setTermsDraft((rows) =>
                            rows.filter((_, i) => i !== idx),
                          );
                        }}
                      >
                        删除
                      </button>
                    </div>
                  ))}
                </div>
                <div className="rt-row">
                  <button
                    type="button"
                    className="btn btn-sm"
                    disabled={termsDraft.length >= 100}
                    onClick={() => {
                      setTermsDirty(true);
                      setTermsDraft((rows) => [
                        ...rows,
                        { zh: "", en: "", zhVariants: [], enVariants: [] },
                      ]);
                    }}
                  >
                    新增术语
                  </button>
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    disabled={!termsDirty}
                    onClick={() => void handleSaveTerms()}
                  >
                    保存术语表
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
