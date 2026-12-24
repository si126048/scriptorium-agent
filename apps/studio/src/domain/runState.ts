import type { Phase, Snapshot, Source } from "../contracts/studio-contract";

export type ClaimStatus = Snapshot["claims"][number]["status"];
export type ReviewStatus = Source["review"];

export interface PhaseMeta {
  label: string;
  tone: "neutral" | "active" | "paused" | "warning" | "done";
  canPause: boolean;
  canResume: boolean;
  hint: string;
}

export const PHASE_META: Record<Phase, PhaseMeta> = {
  New: {
    label: "新建",
    tone: "neutral",
    canPause: false,
    canResume: false,
    hint: "任务尚未启动，暂不支持暂停或继续。",
  },
  Running: {
    label: "运行中",
    tone: "active",
    canPause: true,
    canResume: false,
    hint: "当前可暂停任务。",
  },
  Paused: {
    label: "已暂停",
    tone: "paused",
    canPause: false,
    canResume: true,
    hint: "当前可恢复执行。",
  },
  InFlight: {
    label: "执行中（等待回执）",
    tone: "warning",
    canPause: false,
    canResume: false,
    hint: "请求正在执行，暂不提供强制重试，请等待运行时回执。",
  },
  NeedsReview: {
    label: "待人工复核",
    tone: "warning",
    canPause: false,
    canResume: false,
    hint: "需要人工核对材料，当前不提供直接继续或强制重试。",
  },
  Finished: {
    label: "执行已结束",
    tone: "done",
    canPause: false,
    canResume: false,
    hint: "执行流程已结束，学术审核状态需单独查看。",
  },
};

export const REVIEW_STATUS_META: Record<
  ReviewStatus,
  { label: string; tone: "pending" | "approved" | "rejected" }
> = {
  pending: { label: "待人工核对", tone: "pending" },
  approved: { label: "已核准", tone: "approved" },
  rejected: { label: "已驳回", tone: "rejected" },
};

export const CLAIM_STATUS_META: Record<
  ClaimStatus,
  { label: string; tone: "pending" | "approved" | "stale" }
> = {
  pending: { label: "待人工核对", tone: "pending" },
  approved: { label: "已核准", tone: "approved" },
  stale: { label: "需复核", tone: "stale" },
};

export const EVENT_KIND_LABEL: Record<string, string> = {
  Start: "建立任务",
  Pause: "暂停",
  Resume: "继续",
  Review: "审核记录",
  Finish: "执行结束",
  InFlight: "调用在途",
  NeedsReview: "转入复核",
};

let commandCounter = 0;

export function createCommandId(prefix = "cmd"): string {
  commandCounter += 1;
  const randomPart =
    typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
      ? crypto.randomUUID().slice(0, 8)
      : Math.random().toString(36).slice(2, 10);
  return `${prefix}-${Date.now()}-${commandCounter}-${randomPart}`;
}

export function summarizeAcademicReview(snapshot: Snapshot): {
  label: string;
  tone: "pending" | "approved" | "stale";
} {
  if (snapshot.claims.some((c) => c.status === "stale")) {
    return { label: "学术审核：需复核", tone: "stale" };
  }
  const hasPendingClaim = snapshot.claims.some((c) => c.status === "pending");
  const hasPendingSource = snapshot.sources.some((s) => s.review === "pending");
  const hasRejectedSource = snapshot.sources.some((s) => s.review === "rejected");

  if (hasRejectedSource) {
    return { label: "学术审核：含驳回稿本", tone: "stale" };
  }
  if (hasPendingClaim || hasPendingSource) {
    return { label: "学术审核：待人工核对", tone: "pending" };
  }
  if (snapshot.claims.length === 0 && snapshot.sources.length === 0) {
    return { label: "学术审核：无待审内容", tone: "pending" };
  }
  return { label: "学术审核：已核准", tone: "approved" };
}
