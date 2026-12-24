import {
  isExact,
  type Evidence,
  type Source,
} from "../contracts/studio-contract";

export type EvidenceVerdict = "matched" | "stale" | "missing" | "invalid";

export interface EvidenceEvaluation {
  verdict: EvidenceVerdict;
  label: string;
  shortLabel: string;
  detail: string;
  source: Source | null;
  canLocate: boolean;
  /** Unicode code-point count of source.text when available. */
  sourceCodePointLength: number | null;
}

export interface ExactSlice {
  before: string;
  match: string;
  after: string;
}

export function evaluateEvidence(
  sources: Source[],
  evidence: Evidence
): EvidenceEvaluation {
  const source = sources.find((item) => item.id === evidence.sourceId) ?? null;

  if (!source) {
    return {
      verdict: "missing",
      label: "未找到对应稿本",
      shortLabel: "未找到证据",
      detail: `引文引用的稿本「${evidence.sourceId}」不在当前项目中，已停止定位。`,
      source: null,
      canLocate: false,
      sourceCodePointLength: null,
    };
  }

  const codePointLength = Array.from(source.text).length;

  if (evidence.status === "missing") {
    return {
      verdict: "missing",
      label: "未找到证据",
      shortLabel: "未找到证据",
      detail: `证据「${evidence.id}」在当前稿本版本中已无法找到，需人工重新核查。`,
      source,
      canLocate: false,
      sourceCodePointLength: codePointLength,
    };
  }

  if (evidence.status === "stale" || source.revision !== evidence.sourceRevision) {
    return {
      verdict: "stale",
      label: "定位失效 · 需复核",
      shortLabel: "需复核",
      detail: `原定位依据稿本 v${evidence.sourceRevision}，当前稿本已更新至 v${source.revision}。为避免误引，界面禁止自动搜索猜测新位置。`,
      source,
      canLocate: false,
      sourceCodePointLength: codePointLength,
    };
  }

  if (!isExact(source, evidence)) {
    return {
      verdict: "invalid",
      label: "校验未通过 · 需复核",
      shortLabel: "校验异常",
      detail: `码点区间 [${evidence.start}, ${evidence.end}) 与记录引文「${evidence.quote}」不一致或越界（稿本共 ${codePointLength} 个码点）。`,
      source,
      canLocate: false,
      sourceCodePointLength: codePointLength,
    };
  }

  return {
    verdict: "matched",
    label: "字面吻合",
    shortLabel: "字面吻合",
    detail: "仅表示字面字符与当前稿本版本精确匹配，不等同于作者或审稿人已核准。",
    source,
    canLocate: true,
    sourceCodePointLength: codePointLength,
  };
}

/**
 * Slices source.text strictly by Unicode code points using Array.from(text),
 * half-open interval [start, end). Never trims, normalizes, or rewrites newlines.
 * Returns null unless contract isExact() succeeds.
 */
export function sliceSourceForEvidence(
  source: Source,
  evidence: Evidence
): ExactSlice | null {
  if (!isExact(source, evidence)) {
    return null;
  }

  const chars = Array.from(source.text);
  return {
    before: chars.slice(0, evidence.start).join(""),
    match: chars.slice(evidence.start, evidence.end).join(""),
    after: chars.slice(evidence.end).join(""),
  };
}

export function formatPageMeta(source: Source): {
  filePageLabel: string;
  printedPageLabel: string;
} {
  return {
    filePageLabel:
      source.filePage !== null && Number.isFinite(source.filePage)
        ? `文件页 ${source.filePage}`
        : "未标注",
    printedPageLabel:
      source.printedPage !== null && source.printedPage.trim().length > 0
        ? `印刷页 ${source.printedPage}`
        : "未核定",
  };
}
