import type { Snapshot, StudioPort } from "../contracts/studio-contract";
import { createCommandId } from "../domain/runState";

export type Dict = Record<string, unknown>;
export interface Home {
  projects: { id: string; title: string; rev: number; time: number }[];
  catalog: {
    id: string;
    title: string;
    author: string;
    topic: string;
    edition: string;
    lang: string;
    status: string;
  }[];
  roles: string[];
  swarmPresets?: import("./swarm").SwarmPreset[];
  misakaAvailable?: boolean;
  demoAvailable?: boolean;
  providers: Record<
    string,
    {
      env: string;
      configured: boolean | null;
      url: string;
      protocol: string;
      local: boolean;
      capabilities: string[];
    }
  >;
}
type Language = "zh" | "en";
export type ResearchSuggestion = {
  summary: string;
  queries: string[];
  experts: { role: string; brief: string }[];
};
export type Task = {
  planning?: boolean;
  suggestion?: ResearchSuggestion;
  planError?: string;
  url?: string;
  role: string;
  brief: string;
  passPrevious: boolean;
  passResearch?: boolean;
  provider: string;
  model: string;
  status: string;
  result?: number;
  reason?: string;
};
export type ChapterQueueMeta = {
  id: string;
  lang: Language;
  mode: "research" | "write" | "review";
  fingerprint: string;
  researchQueue?: string;
  fingerprintMatch?: boolean;
  reusable?: boolean;
  staleReason?: string | null;
};
export type ChapterQueue = Queue & { chapter?: ChapterQueueMeta };
export type Queue = {
  question?: string;
  parent?: string;
  id: string;
  revision: number;
  refs: string[];
  steps: Task[];
  cursor: number;
  status?: string;
  chapter?: ChapterQueueMeta;
};
export interface Work {
  demo?: {
    guide: string[];
    longTitle: string;
    longText: string;
    feedback?: string;
    sources: { title: string; author: string; url: string; license: string; hash: string }[];
  } | null;
  swarms?: import("./swarm").SwarmRun[];
  lexicon?: import("./swarm").LexiconEntry[];
  governanceMode?: "autopilot" | "strict";
  budgetPolicy?: "soft" | "hard";
  researchLog?: { id: string; revision: number; kind: string; call?: string; author: string; reason: string }[];
  support?: import("../SupportDesk").SupportReport;
  paper?: import("./chapters").PaperState | null;
  readingCards?: import("./readings").ReadingCard[];
  readingSearches?: import("./readings").ReadingSearchRecord[];
  progress?: {
    ready: boolean;
    reasons: string[];
    cards: {
      id: string;
      revision: number;
      kind: string;
      text: string;
      refs: string[];
      state: "active" | "closed" | "stale" | "other";
      question: string;
      resolution?: string;
      queue?: string;
      step?: number;
    }[];
  };
  proofs: {
    id: string;
    claim: string;
    revision: number;
    status: string;
    mapping?: Record<string, string>;
    premises?: string[];
    conclusion?: string;
    review: { reviewer: string; note: string };
    snapshot: { text: string };
    result: { diagnostic?: string; compiler?: string };
    argument?: {
      code: string;
      assignments: number;
      satisfying: number;
      counterexample: Record<string, boolean> | null;
    };
  }[];
  openChallengeIds?: string[];
  debateEvents?: {
    id: string;
    action: string;
    actor: string;
    via: string;
    claimId: string | null;
    branchId: string | null;
    refs: string[];
    text: string;
    independentWarning: boolean;
    diff: { before: string; after: string; reason: string } | null;
    revision: number;
    time: number;
  }[];
  branches?: {
    id: string;
    premise: string;
    scope: string;
    status: string;
    refs: string[];
    createdRev: number;
  }[];
  divergences?: {
    id: string;
    kind: string;
    note: string;
    revision: number;
  }[];
  figureIrs?: {
    id: string;
    revision: number;
    snapshot_id: string;
    figure_type: "argument_graph" | "version_timeline";
    data_class: string;
    caption: string;
    alt_text: string;
    data_hash: string;
    status: "stale" | "draft" | "reviewed";
    nodes: unknown[];
    edges: unknown[];
    review: { name: string; note: string } | null;
  }[];
  annotations: Record<string, string>;
  noteProposals: {
    id: string;
    key: string;
    revision: number;
    current: string;
    base: string;
    incoming: string;
    conflict: boolean;
    status: "pending" | "accepted" | "rejected" | "superseded";
    applied?: string;
  }[];
  bibliography: BibliographyItem[];
  bibHistory: {
    library: string;
    version: number | null;
    revision: number;
    records: number;
    deleted: number;
  }[];
  bibConflicts: Record<string, BibliographyItem>;
  bibBindings: Record<string, string>;
  figures: {
    id: string;
    revision: number;
    term: string;
    caption: string;
    alt: string;
    metric: "matches" | "per10000";
    status: "stale" | "draft" | "reviewed";
    rows: {
      source: string;
      edition: string;
      characters: number;
      matches: number;
      per10000: number;
    }[];
    review: { name: string; note: string } | null;
  }[];
  searches: {
    id: string;
    revision: number;
    phrase: string;
    source: string;
    first: number;
    last: number;
    offset: number;
    total: number;
    hits: {
      sourceId: string;
      start: number;
      end: number;
      line: number;
      page: number | null;
    }[];
  }[];
  accesses: {
    search: string;
    index: number;
    action: string;
    evidence?: string;
  }[];
  queue: ChapterQueue | null;
  completedQueues: ChapterQueue[];
  alerts: {
    id: string;
    title: string;
    edition: string;
    reason: string;
    hash: string;
  }[];
  method: string;
  discussion: {
    text: string;
    role: string;
    via: string;
    time: number;
    refs?: string[];
  }[];
  drafts: Record<Language, string>;
  titles: Record<Language, string>;
  approved: { name: string; time: number } | null;
  reviews: Record<string, { name: string; note: string; time: number }>;
  roles: Record<string, string>;
  roleProfiles: Record<string, { model: string; url: string }>;
  profiles: Record<string, { model: string }>;
  calls: {
    elapsedMs?: number;
    retryCount?: number;
    errorKind?: string;
    completion?: string;
    refs?: string[];
    probe?: boolean;
    probeResult?: string;
    previous?: string;
    url?: string;
    id: string;
    provider: string;
    model: string;
    role: string;
    state: string;
    cost: number | null;
    limit: number;
    input?: number;
    output?: number;
  }[];
}
export type BibliographyItem = {
  removed?: boolean;
  id: string;
  title: string;
  author: string;
  edition: string;
  library: string;
  key: string;
  version: string;
  doi: string;
  date: string;
  publisher: string;
  container: string;
  url: string;
};
export const session = document.querySelector<HTMLMetaElement>(
  "meta[name=studio-session]",
)?.content;
export class Failure extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}
export async function request<T>(
  op: string,
  args: Dict = {},
  signal?: AbortSignal,
): Promise<T> {
  const token =
    session ||
    document.querySelector<HTMLMetaElement>("meta[name=studio-session]")
      ?.content;
  if (!token) throw new Error("需要使用本地启动程序");
  const r = await fetch("/api", {
    method: "POST",
    signal,
    headers: { "Content-Type": "application/json", "X-Studio": token },
    body: JSON.stringify({ op, ...args }),
  });
  if (!r.ok)
    throw new Failure(
      (await r.json()).error || "本地连接已失效，请刷新",
      r.status,
    );
  if (op === "export") return (await r.blob()) as T;
  return (await r.json()) as T;
}
export function act<T>(s: Snapshot, op: string, data: Dict = {}) {
  return request<T>(op, {
    id: s.project.id,
    expected: s.run.revision,
    command: createCommandId(),
    data,
  });
}
export const runtime: StudioPort = {
  load(id, signal) {
    return request<Snapshot>("load", { id }, signal);
  },
  async send(cmd, signal) {
    try {
      const snapshot = await request<Snapshot & { duplicate?: boolean }>(
        cmd.kind.toLowerCase(),
        {
          id: cmd.projectId,
          expected: cmd.expectedRevision,
          command: cmd.commandId,
        },
        signal,
      );
      return { ok: true, applied: !snapshot.duplicate, snapshot };
    } catch (e) {
      if (e instanceof Failure)
        return { ok: false, code: e.status === 409 ? "CONFLICT" : "DENIED" };
      throw e;
    }
  },
};
