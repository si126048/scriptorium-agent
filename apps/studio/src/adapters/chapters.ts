import type { Snapshot } from "../contracts/studio-contract";
import type { Desk } from "../ResearchBar";
import type { Queue, Work } from "./runtime";

export type ChapterLang = "zh" | "en";
export type ChapterKind = "intro" | "argument" | "conclusion";
export type ChapterPlanMode = "research" | "write" | "review";

export interface ChapterParagraph {
  id: string;
  text: string;
  refs: string[];
  claimIds: string[];
}

export interface ChapterReviewRecord {
  decision: "revise" | "accept";
  reviewer: string;
  note: string;
  revision: number;
  queue?: string | null;
  call?: string | null;
}

export interface ChapterHistoryEntry {
  title: string;
  text: string;
  author: string;
  paragraphs: ChapterParagraph[];
  review: ChapterReviewRecord | null;
  basis: string;
  queue?: string | null;
  response?: string;
  revision?: number;
  writer?: [string, string] | null;
}

export interface ChapterTrack extends ChapterHistoryEntry {
  history: ChapterHistoryEntry[];
  stale: boolean;
}

export interface ChapterItem {
  id: string;
  kind: ChapterKind;
  claimIds: string[];
  refs: string[];
  claimRefs: Record<string, string[]>;
  goal: string;
  zh: ChapterTrack;
  en: ChapterTrack;
}

export interface PaperTerm {
  zh: string;
  en: string;
  zhVariants: string[];
  enVariants: string[];
}

export interface PaperIssue {
  lang: "" | ChapterLang;
  id: string;
  paragraph: string;
  message: string;
}

export interface PaperState {
  chapters: ChapterItem[];
  terms: PaperTerm[];
  issues: PaperIssue[];
  assembled: Record<ChapterLang, boolean>;
}

export interface ChapterQueueMeta {
  id: string;
  lang: ChapterLang;
  mode: ChapterPlanMode;
  fingerprint: string;
  researchQueue?: string;
  fingerprintMatch?: boolean;
  reusable?: boolean;
  staleReason?: string | null;
}

export type ChapterQueue = Queue & { chapter?: ChapterQueueMeta };

export type WorkWithPaper = Omit<Work, "queue" | "completedQueues"> & {
  paper?: PaperState | null;
  queue: ChapterQueue | null;
  completedQueues: ChapterQueue[];
};

export interface AnalyzedParagraph {
  index: number;
  text: string;
  refs: string[];
  outOfScopeRefs: string[];
  claimIds: string[];
  malformedToken: boolean;
  missingProse: boolean;
  hasHeading: boolean;
  errors: string[];
}

export interface DraftAnalysis {
  paragraphs: AnalyzedParagraph[];
  coveredRefs: string[];
  missingRefs: string[];
  outOfScopeRefs: string[];
  hasTokenError: boolean;
  errors: string[];
  canSave: boolean;
}

export interface LocalTermHit {
  variant: string;
  preferred: string;
  location: "title" | number;
}

export interface ClassifiedChapterQueue {
  queue: ChapterQueue;
  reusable: boolean;
  staleReason: string | null;
  opinion: { text: string; role: string; via: string; time: number } | null;
}

const TOKEN_GLOBAL = /\[\[([a-f0-9]{16})\]\]/g;
const FIG_TOKEN_GLOBAL = /\{\{fig:[^}]*\}\}/g;
const HEADING_RE = /^#{1,6}\s/m;
const LETTER_RE = /\p{L}/u;

const GLOBAL_INVALIDATING_KINDS = new Set([
  "paperTerms",
  "paperOutline",
  "revise",
  "revoke",
  "question",
  "restore",
]);

function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

export function extractPaper(work: Work | undefined): PaperState | null {
  if (!work) return null;
  const candidate = (work as WorkWithPaper).paper;
  if (!candidate || !Array.isArray(candidate.chapters)) return null;
  return candidate;
}

export function asWorkWithPaper(work: Work | undefined): WorkWithPaper | null {
  if (!work) return null;
  return work as WorkWithPaper;
}

export function analyzeChapterDraft(
  chapter: ChapterItem,
  text: string,
): DraftAnalysis {
  const allowed = new Set(chapter.refs);
  const normalized = text.replace(/\r\n/g, "\n").trim();
  if (!normalized) {
    return {
      paragraphs: [],
      coveredRefs: [],
      missingRefs: [...chapter.refs],
      outOfScopeRefs: [],
      hasTokenError: false,
      errors: ["章节正文为空，请至少撰写一个含本章证据标记的段落。"],
      canSave: false,
    };
  }

  const blocks = normalized.split(/\n[ \t]*\n+/);
  const used = new Set<string>();
  const globalOut = new Set<string>();
  let hasTokenError = false;
  const paragraphs: AnalyzedParagraph[] = [];
  const errors: string[] = [];

  blocks.forEach((rawBlock, idx) => {
    const body = rawBlock.trim();
    const index = idx + 1;
    const refs = [...new Set(Array.from(body.matchAll(TOKEN_GLOBAL), (m) => m[1]!))];
    const withoutTokens = body.replace(TOKEN_GLOBAL, "");
    const malformedToken =
      withoutTokens.includes("[[") || withoutTokens.includes("]]");
    const outOfScopeRefs = refs.filter((r) => !allowed.has(r));
    const proseWithoutFig = withoutTokens.replace(FIG_TOKEN_GLOBAL, "");
    const missingProse = !LETTER_RE.test(proseWithoutFig);
    const hasHeading = HEADING_RE.test(body);
    const paraErrors: string[] = [];

    if (malformedToken) {
      hasTokenError = true;
      paraErrors.push(`第 ${index} 段存在畸形或未闭合的双括号引文标记`);
    }
    if (!refs.length) {
      paraErrors.push(`第 ${index} 段缺少本章 [[16位小写十六进制引文ID]]`);
    }
    if (outOfScopeRefs.length > 0) {
      outOfScopeRefs.forEach((r) => globalOut.add(r));
      paraErrors.push(
        `第 ${index} 段引用越界：${outOfScopeRefs.join("、")} 不属于本章证据`,
      );
    }
    if (missingProse) {
      paraErrors.push(`第 ${index} 段须包含正文文字，不能只有引文或图标记`);
    }
    if (hasHeading) {
      paraErrors.push(`第 ${index} 段包含 Markdown 标题，请将章节标题单独填写`);
    }

    refs.forEach((r) => {
      if (allowed.has(r)) used.add(r);
    });

    const refSet = new Set(refs);
    const claimIds = Object.entries(chapter.claimRefs ?? {})
      .filter(([, linked]) => linked.some((id) => refSet.has(id)))
      .map(([cid]) => cid);

    errors.push(...paraErrors);
    paragraphs.push({
      index,
      text: body,
      refs,
      outOfScopeRefs,
      claimIds,
      malformedToken,
      missingProse,
      hasHeading,
      errors: paraErrors,
    });
  });

  const missingRefs = chapter.refs.filter((r) => !used.has(r));
  if (missingRefs.length > 0) {
    errors.push(`正文尚未覆盖本章全部引文（缺 ${missingRefs.length} 条）`);
  }

  return {
    paragraphs,
    coveredRefs: [...used],
    missingRefs,
    outOfScopeRefs: [...globalOut],
    hasTokenError,
    errors,
    canSave: errors.length === 0,
  };
}

export function findLocalTermVariants(
  text: string,
  title: string,
  terms: PaperTerm[],
  lang: ChapterLang,
): LocalTermHit[] {
  const hits: LocalTermHit[] = [];
  if (!terms.length) return hits;

  const blocks = text.replace(/\r\n/g, "\n").trim()
    ? text.replace(/\r\n/g, "\n").trim().split(/\n[ \t]*\n+/)
    : [];

  for (const term of terms) {
    const preferred = term[lang];
    const variants = term[lang === "zh" ? "zhVariants" : "enVariants"] ?? [];
    for (const variant of variants) {
      if (!variant.trim()) continue;
      const escaped = escapeRegExp(variant);
      const pattern =
        lang === "en"
          ? new RegExp(`(?<!\\w)${escaped}(?!\\w)`, "i")
          : new RegExp(escaped, "i");

      if (preferred && pattern.test(title.replaceAll(preferred, ""))) {
        hits.push({ variant, preferred, location: "title" });
      }
      blocks.forEach((blk, idx) => {
        const cleaned = blk.replace(TOKEN_GLOBAL, "").replaceAll(preferred, "");
        if (pattern.test(cleaned)) {
          hits.push({ variant, preferred, location: idx + 1 });
        }
      });
    }
  }
  return hits;
}

export function classifyChapterQueues(
  s: Snapshot,
  work: WorkWithPaper,
  chapter: ChapterItem,
  lang: ChapterLang,
  mode: ChapterPlanMode,
): ClassifiedChapterQueue[] {
  const track = chapter[lang];
  const lastInvalidatingRev = s.events.reduce((maxRev, ev) => {
    if (GLOBAL_INVALIDATING_KINDS.has(ev.kind) && ev.revision > maxRev) {
      return ev.revision;
    }
    return maxRev;
  }, -1);

  return (work.completedQueues ?? [])
    .filter((q) => {
      const meta = q.chapter;
      return (
        q.status === "completed" &&
        meta?.id === chapter.id &&
        meta?.lang === lang &&
        meta?.mode === mode &&
        q.steps[0]?.status === "accepted"
      );
    })
    .map((q) => {
      const step = q.steps[0];
      const opinion =
        typeof step?.result === "number"
          ? work.discussion[step.result] ?? null
          : null;

      let staleReason: string | null = null;
      if (typeof q.chapter?.reusable === "boolean") {
        if (!q.chapter.reusable) {
          staleReason =
            q.chapter.staleReason ??
            (q.chapter.fingerprintMatch === false
              ? "章节指纹已变化，旧任务不可复用"
              : "任务结果不可复用");
        }
      } else if (track.stale) {
        staleReason = "本章证据依据已变化，旧任务不可复用";
      } else if (typeof track.revision === "number" && q.revision < track.revision) {
        staleReason = `任务形成于 r${q.revision}，早于本章修订 r${track.revision}`;
      } else if (track.review && q.revision < track.review.revision) {
        staleReason = `任务形成于 r${q.revision}，早于审稿记录 r${track.review.revision}`;
      } else if (lastInvalidatingRev > q.revision) {
        staleReason = `任务后发生目录/术语/证据变更（r${lastInvalidatingRev}），请重新安排`;
      } else if (mode === "research" && !opinion) {
        staleReason = "原始研读意见不可定位（可能来自历史恢复），请重新研究";
      } else if (mode !== "research" && typeof step?.result === "number" && !opinion) {
        staleReason = "原始讨论记录不可定位，请重新安排任务";
      }

      return {
        queue: q,
        reusable: staleReason === null,
        staleReason,
        opinion,
      };
    });
}

export function computeComposedDraft(
  paper: PaperState,
  lang: ChapterLang,
): string {
  return paper.chapters
    .map((ch) => `## ${ch[lang].title}\n\n${ch[lang].text}`)
    .join("\n\n");
}

export function willAssembleOverwrite(
  work: Work,
  paper: PaperState,
  lang: ChapterLang,
  targetTitle: string,
): boolean {
  const composed = computeComposedDraft(paper, lang);
  const draftDiff = Boolean(work.drafts[lang]) && work.drafts[lang] !== composed;
  const titleDiff = Boolean(work.titles[lang]) && work.titles[lang] !== targetTitle;
  return draftDiff || titleDiff;
}

export function isSelfReview(track: ChapterTrack, reviewer: string): boolean {
  const cleaned = reviewer.trim().toLocaleLowerCase();
  if (!cleaned) return false;
  const authors = [track, ...(track.history ?? [])]
    .map((entry) => entry.author.trim().toLocaleLowerCase())
    .filter(Boolean);
  return authors.includes(cleaned);
}

export function hasWriterReviewerModelConflict(
  work: Work,
  track: ChapterTrack,
): boolean {
  const reviewerRole = work.roles?.["审稿"];
  const reviewerProfile = work.roleProfiles?.["审稿"];
  if (!reviewerRole || !reviewerProfile?.model) return false;
  return [track, ...(track.history ?? [])].some(
    (entry) =>
      Array.isArray(entry.writer) &&
      entry.writer[0] === reviewerRole &&
      entry.writer[1] === reviewerProfile.model,
  );
}

export function syncOutline(
  desk: Desk,
  data?: { introClaimIds?: string[]; conclusionClaimIds?: string[] },
) {
  return desk.save("paperOutline", data ?? {});
}

export function saveTerms(desk: Desk, terms: PaperTerm[]) {
  return desk.save("paperTerms", { terms });
}

export function saveChapter(
  desk: Desk,
  data: {
    id: string;
    lang: ChapterLang;
    title: string;
    text: string;
    author: string;
    response?: string;
    queue?: string;
  },
) {
  return desk.save("chapterSave", data);
}

export function reviewChapter(
  desk: Desk,
  data: {
    id: string;
    lang: ChapterLang;
    reviewer: string;
    decision: "revise" | "accept";
    note: string;
    queue?: string;
  },
) {
  return desk.save("chapterReview", data);
}

export function planChapterTask(
  desk: Desk,
  data: {
    id: string;
    lang: ChapterLang;
    mode: ChapterPlanMode;
    researchQueue?: string;
  },
) {
  return desk.save("chapterPlan", data);
}

export function assemblePaper(
  desk: Desk,
  data: { lang: ChapterLang; title: string; overwrite: boolean },
) {
  return desk.save("paperAssemble", data);
}
