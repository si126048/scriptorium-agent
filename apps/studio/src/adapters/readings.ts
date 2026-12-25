import type { Snapshot } from "../contracts/studio-contract";
import type { Desk } from "../ResearchBar";
import { act, type Work } from "./runtime";

export type ClaimItem = Snapshot["claims"][number];

export type EvidenceCategory =
  | "primary"
  | "translation"
  | "editorial"
  | "secondary";
export type DraftEvidenceCategory = "" | EvidenceCategory;
export type InterpretationLevel =
  | "paraphrase"
  | "reconstruction"
  | "hypothesis";
export type AnchorMode = "catalog" | "snapshot" | "frozen";
export type ReadingCardState = "needsEvidence" | "eligible" | "stale";
export type ReadingSearchOutcome =
  | "candidates"
  | "incomplete"
  | "noMatchInScope";

export interface ReadingAnchor {
  source: string;
  work: string;
  expression: string;
  edition: string;
  witness: string;
  artifact: string;
  original: string;
  textHash: string;
  normalizedHash: string;
  catalog: string | null;
  offset: number;
  mode: AnchorMode;
  start: number;
  end: number;
  quoteHash: string;
  line: number;
}

export interface ReadingPosition {
  claimId: string;
  claimText: string;
  claimHash: string;
  level: InterpretationLevel;
  supportRefs: string[];
  counterRefs: string[];
  reason: string;
  challenge: string;
  queries: string[];
}

export interface ReadingCard {
  schema: string;
  id: string;
  methodId: "M07";
  version: string;
  revision: number;
  question: string;
  method: string;
  refs: string[];
  scope: string;
  categories: Record<string, EvidenceCategory>;
  positions: ReadingPosition[];
  anchors: Record<string, ReadingAnchor>;
  previous?: string;
  state: ReadingCardState;
  validated: false;
  refuseReasons: string[];
  gaps: string[];
}

export interface ReadingCandidateHit {
  doc: string;
  title: string;
  edition: string;
  hash: string;
  original: string;
  bodyHash: string;
  start: number;
  quote: string;
  line: number;
  score: number;
  matched: string[];
  newText: boolean;
}

export interface ReadingSearchResultSummary
  extends Omit<ReadingCandidateHit, "quote"> {
  digest: string;
  evidence?: string;
  extractedRevision?: number;
}

export interface ReadingSearchRecord {
  id: string;
  cardId: string;
  claimId: string;
  revision: number;
  terms: string[];
  scope: {
    id?: string;
    sha256?: string;
    body_sha256?: string;
    edition?: string;
  }[];
  scopeHash: string;
  unavailable: string[];
  complete: boolean;
  verifiedDocs: number;
  matchedVersions: number;
  algorithm: string;
  outcome: ReadingSearchOutcome;
  results: ReadingSearchResultSummary[];
}

export interface ReadingCandidates {
  searchId: string;
  hits: ReadingCandidateHit[];
}

export type ReadingSearchResponse = Snapshot & {
  readingCandidates?: ReadingCandidates;
};

export interface MethodCheckResult {
  allowed: boolean;
  methodId: string;
  versions?: Record<string, string>;
  enforcedMethodIds?: string[];
  activeMethodIds: string[];
  cardId?: string | null;
  academicReview?: string;
  status: string;
  validated: boolean;
  mandatoryRules: string[];
  refuseReasons: string[];
  limits: string[];
  experimentalWarning?: string | null;
}

export interface ContextPreviewResult {
  schemaVersion: number;
  projectId: string;
  revision: number;
  permissionProfile: string;
  role: string;
  methodCheck: MethodCheckResult;
  cacheKey: string;
  tokenEstimate: number;
  maxTokens: number;
  omitted: { layer: string; reason: string }[];
  layerCounts: Record<string, number>;
  text: string;
}

export type WorkWithReadings = Work & {
  readingCards?: ReadingCard[];
  readingSearches?: ReadingSearchRecord[];
};

export interface ReadingPositionDraft {
  claimId: string;
  level: InterpretationLevel;
  counterRefs: string[];
  reason: string;
  challenge: string;
  queriesText: string;
}

export interface ReadingDraftPayload {
  methodId: "M07";
  scope: string;
  categories: Record<string, EvidenceCategory>;
  positions: {
    claimId: string;
    level: InterpretationLevel;
    reason: string;
    challenge: string;
    counterRefs: string[];
    queries: string[];
  }[];
  previous?: string;
}

export const CATEGORIES: readonly EvidenceCategory[] = [
  "primary",
  "translation",
  "editorial",
  "secondary",
];

export const LEVELS: readonly InterpretationLevel[] = [
  "paraphrase",
  "reconstruction",
  "hypothesis",
];

export const CATEGORY_LABELS: Record<EvidenceCategory, string> = {
  primary: "原文 (primary)",
  translation: "译文 (translation)",
  editorial: "编校 (editorial)",
  secondary: "二手研究 (secondary)",
};

export const LEVEL_LABELS: Record<InterpretationLevel, string> = {
  paraphrase: "转述 (paraphrase)",
  reconstruction: "重建 (reconstruction)",
  hypothesis: "假说 (hypothesis)",
};

export const ANCHOR_MODE_LABELS: Record<AnchorMode, string> = {
  catalog: "馆藏双核验",
  snapshot: "仅导入快照（未认证原件）",
  frozen: "历史冻结快照（不可作本轮新核验）",
};

export const STATE_LABELS: Record<ReadingCardState, string> = {
  needsEvidence: "待补证 (needsEvidence)",
  eligible: "可探索对照 (eligible)",
  stale: "已失效 (stale)",
};

export function extractReadingCards(work: Work | undefined): ReadingCard[] {
  if (!work) return [];
  const cards = (work as WorkWithReadings).readingCards;
  return Array.isArray(cards) ? cards : [];
}

export function extractReadingSearches(
  work: Work | undefined,
): ReadingSearchRecord[] {
  if (!work) return [];
  const records = (work as WorkWithReadings).readingSearches;
  return Array.isArray(records) ? records : [];
}

export function isLatestReadingCard(
  cards: ReadingCard[],
  cardId: string,
): boolean {
  return !cards.some((c) => c.previous === cardId);
}

export function parseQueries(raw: string): string[] {
  const items = raw
    .split(/[\n,，]+/)
    .map((s) => s.trim())
    .filter(Boolean);
  return [...new Set(items)];
}

export function collectUnionRefs(
  claimA: ClaimItem | undefined,
  claimB: ClaimItem | undefined,
  counterA: string[],
  counterB: string[],
): string[] {
  return [
    ...new Set([
      ...(claimA?.evidenceIds ?? []),
      ...counterA,
      ...(claimB?.evidenceIds ?? []),
      ...counterB,
    ]),
  ];
}

function normalizeClaimText(text: string): string {
  return text.normalize("NFKC").toLocaleLowerCase().replace(/\s+/g, "");
}

export function validateReadingDraft(params: {
  scope: string;
  positions: [ReadingPositionDraft, ReadingPositionDraft];
  claims: ClaimItem[];
  categories: Record<string, DraftEvidenceCategory>;
  previous?: string;
}): {
  errors: string[];
  unionRefs: string[];
  payload: ReadingDraftPayload | null;
} {
  const errors: string[] = [];
  const claimMap = new Map(params.claims.map((c) => [c.id, c]));
  const [posA, posB] = params.positions;
  const claimA = claimMap.get(posA.claimId);
  const claimB = claimMap.get(posB.claimId);

  if (!claimA || !claimB) {
    errors.push("请选择两项有效的既有主张作为竞争解释。");
  } else {
    if (claimA.id === claimB.id) {
      errors.push("两项竞争解释必须对应不同的主张。");
    } else if (
      normalizeClaimText(claimA.text) === normalizeClaimText(claimB.text)
    ) {
      errors.push("竞争解释不能是同一主张文字的重复。");
    }
    for (const [idx, c] of [
      [1, claimA],
      [2, claimB],
    ] as const) {
      if (c.state === "stale" || c.state === "rejected" || c.status === "stale") {
        errors.push(`解释 ${idx} 所选主张已失效或撤回，请先修订主张。`);
      }
    }
  }

  const scope = params.scope.trim();
  if (!scope) errors.push("请填写本研读卡的适用范围（scope）。");
  if (scope.length > 800) errors.push("适用范围最多 800 字。");

  const builtPositions: ReadingDraftPayload["positions"] = [];
  params.positions.forEach((pos, idx) => {
    const num = idx + 1;
    const claim = claimMap.get(pos.claimId);
    const supportSet = new Set(claim?.evidenceIds ?? []);
    const queries = parseQueries(pos.queriesText);
    const reason = pos.reason.trim();
    const challenge = pos.challenge.trim();

    if (!reason) errors.push(`解释 ${num} 请填写论证理由（reason）。`);
    if (reason.length > 1600) errors.push(`解释 ${num} 理由最多 1600 字。`);
    if (!challenge) errors.push(`解释 ${num} 请填写待反驳/质疑点（challenge）。`);
    if (challenge.length > 1600) errors.push(`解释 ${num} 质疑最多 1600 字。`);

    const overlap = pos.counterRefs.filter((r) => supportSet.has(r));
    if (overlap.length > 0) {
      errors.push(`解释 ${num} 不可用同一引文同时支持和反驳同一主张。`);
    }
    if (queries.length > 5) {
      errors.push(`解释 ${num} 最多登记 5 条补证短语。`);
    }
    if (queries.some((q) => q.length > 80)) {
      errors.push(`解释 ${num} 每条补证短语最多 80 字。`);
    }
    if (!pos.counterRefs.length && !queries.length) {
      errors.push(`解释 ${num} 缺少反证时，必须填写至少 1 条补证短语。`);
    }

    builtPositions.push({
      claimId: pos.claimId,
      level: pos.level,
      reason,
      challenge,
      counterRefs: [...new Set(pos.counterRefs)],
      queries,
    });
  });

  const unionRefs = collectUnionRefs(
    claimA,
    claimB,
    posA.counterRefs,
    posB.counterRefs,
  );
  if (unionRefs.length < 1 || unionRefs.length > 12) {
    errors.push(`单张研读卡需 1–12 条引文（当前 ${unionRefs.length} 条）。`);
  }

  const declaredCategories: Record<string, EvidenceCategory> = {};
  const missingCategories: string[] = [];
  for (const ref of unionRefs) {
    const val = params.categories[ref] ?? "";
    if (!CATEGORIES.includes(val as EvidenceCategory)) {
      missingCategories.push(ref);
    } else {
      declaredCategories[ref] = val as EvidenceCategory;
    }
  }
  if (missingCategories.length > 0) {
    errors.push(
      `请手动声明全部引文的证据类别（未声明 ${missingCategories.length} 条；系统不预选「原文」）。`,
    );
  }

  if (errors.length > 0) {
    return { errors, unionRefs, payload: null };
  }

  const payload: ReadingDraftPayload = {
    methodId: "M07",
    scope,
    categories: declaredCategories,
    positions: builtPositions,
  };
  if (params.previous) payload.previous = params.previous;
  return { errors: [], unionRefs, payload };
}

export function saveReadingCard(desk: Desk, payload: ReadingDraftPayload) {
  return desk.save("readingSave", { ...payload });
}

export async function searchReadingCandidates(
  desk: Desk,
  payload: { cardId: string; claimId: string; docs?: string[] },
): Promise<ReadingCandidates | null> {
  // Single write request: never issue a second fallback write call.
  const res = desk.saveWithResult
    ? await desk.saveWithResult<ReadingSearchResponse>("readingSearch", payload)
    : await act<ReadingSearchResponse>(desk.s, "readingSearch", payload);
  return res?.readingCandidates ?? null;
}

export function extractReadingCandidate(
  desk: Desk,
  payload: { searchId: string; index: number; hit: ReadingCandidateHit },
) {
  // Pass `hit` untouched so backend digest verification remains intact.
  return desk.save("readingExtract", {
    searchId: payload.searchId,
    index: payload.index,
    hit: payload.hit,
  });
}

export function inspectMethodCheck(
  s: Snapshot,
  payload: { methodId: "M07"; cardId: string; refs: string[] },
): Promise<MethodCheckResult> {
  return act<MethodCheckResult>(s, "methodCheck", payload);
}

export function inspectContextPreview(
  s: Snapshot,
  payload: { methodId: "M07"; cardId: string; refs: string[]; role: string },
): Promise<ContextPreviewResult> {
  return act<ContextPreviewResult>(s, "contextPreview", payload);
}
