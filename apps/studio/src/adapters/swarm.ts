import type { Snapshot } from "../contracts/studio-contract";
import { act, type Dict } from "./runtime";

export type SwarmPreset = {
  id: "quick" | "deep_adversarial" | "textology_10k" | string;
  label: string;
  description: string;
  sections: number;
  targetCharsPerSection: number;
  targetTotalChars: number;
  maxCalls: number;
  maxToolTurns: number;
  enableLexicon: boolean;
  enableDiffs: boolean;
  enableM07: boolean;
  enableAntiCliche: boolean;
};

export type SwarmToolTrace = {
  name?: string;
  args?: Dict;
  ok: boolean | null;
  summary?: string;
};

export type SwarmAgentState = {
  id: string;
  role: string;
  status: "queued" | "running" | "retrying" | "done" | "failed" | "cancelled";
  provider?: string;
  model?: string;
  text: string;
  tools: SwarmToolTrace[];
  retries: number;
  usedFallback?: boolean;
  error?: string | null;
  chars: number;
};

export type SwarmSection = {
  id: string;
  kind: "intro" | "argument" | "conclusion";
  title: string;
  goal: string;
  refs: string[];
  diffFocus?: string;
  chars: Record<string, number>;
  status: "queued" | "done" | "failed";
  citationReport?: Record<
    string,
    {
      ok?: boolean;
      validCount?: number;
      unknownIds?: string[];
      malformedCount?: number;
      charCount?: number;
      citationDensityPer600?: number;
    }
  >;
};

export type SwarmDiff = {
  query: string;
  editionA: string;
  editionB: string;
  similarity: number;
  inlineDiff: string;
};

export type SwarmSteering = {
  id: string;
  message: string;
  stage: string;
  time: number;
};

export type SwarmRun = {
  id: string;
  preset: string;
  status: "running" | "awaiting_continue" | "completed" | "failed" | "cancelled";
  stage: "archaeology" | "debate" | "writing" | "done" | string;
  interactionMode: "autopilot" | "interactive";
  languages: ("zh" | "en")[];
  question: string;
  hypothesis?: string;
  runner?: string;
  primary?: { provider: string; model: string; url?: string | null };
  critic?: { provider: string; model: string; url?: string | null };
  createdAt: number;
  updatedAt: number;
  totalChars: number;
  targetTotalChars: number;
  evidenceCount: number;
  lexiconCount: number;
  callCount: number;
  maxCalls: number;
  inputTokens: number;
  outputTokens: number;
  usageUnknownCount: number;
  steerings: SwarmSteering[];
  agents: Record<string, SwarmAgentState>;
  sections: SwarmSection[];
  diffs: SwarmDiff[];
  notes?: {
    title?: string;
    archaeology?: string;
    lexicon?: string;
    symptomatic?: string;
    critic?: string;
    bannedCliches?: string[];
    warnings?: string[];
  };
  error?: string | null;
  awaitingStage?: string | null;
  figureId?: string | null;
  m07CardId?: string | null;
  candidate?: { title: string; drafts: Partial<Record<"zh" | "en", string>> } | null;
};

export type LexiconEntry = {
  id: string;
  term: string;
  originalLang: string;
  variants: string[];
  preferredZh: string;
  preferredEn: string;
  note: string;
  refs: string[];
};

export type SwarmEvent = {
  seq: number;
  type: string;
  runId: string;
  time: number;
  data: Dict;
};

function studioSessionToken(): string {
  return (
    document
      .querySelector('meta[name="studio-session"]')
      ?.getAttribute("content") ?? ""
  );
}

/**
 * Subscribe to the authenticated POST /api/swarm/stream SSE endpoint.
 * Token is sent strictly in the `X-Studio` header (never in the URL).
 */
export async function streamSwarm(
  runId: string,
  onEvent: (event: SwarmEvent) => void,
  signal: AbortSignal,
  afterSeq = 0,
): Promise<void> {
  const res = await fetch("/api/swarm/stream", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Studio": studioSessionToken(),
    },
    body: JSON.stringify({ runId, afterSeq }),
    signal,
  });
  if (!res.ok || !res.body) {
    throw new Error(`流式连接失败 (HTTP ${res.status})`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const flushBlock = (block: string) => {
    const lines = block.split(/\r?\n/);
    const dataLines: string[] = [];
    for (const line of lines) {
      if (!line || line.startsWith(":")) continue;
      if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trimStart());
      }
    }
    if (!dataLines.length) return;
    try {
      const parsed = JSON.parse(dataLines.join("\n")) as SwarmEvent;
      onEvent(parsed);
    } catch {
      // Ignore malformed partial comment/frame
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let idx = buffer.search(/\r?\n\r?\n/);
    while (idx !== -1) {
      const sepMatch = buffer.slice(idx).match(/^\r?\n\r?\n/);
      const sepLen = sepMatch ? sepMatch[0].length : 2;
      const block = buffer.slice(0, idx);
      buffer = buffer.slice(idx + sepLen);
      flushBlock(block);
      idx = buffer.search(/\r?\n\r?\n/);
    }
  }
  buffer += decoder.decode();
  if (buffer.trim()) flushBlock(buffer);
}

export function startSwarm(s: Snapshot, data: Dict) {
  return act<{ run: SwarmRun }>(s, "swarmStart", data);
}

export function getSwarmStatus(s: Snapshot, runId?: string) {
  return act<{ run: SwarmRun }>(s, "swarmStatus", runId ? { runId } : {});
}

export function steerSwarm(s: Snapshot, runId: string, message: string) {
  return act<{ run: SwarmRun }>(s, "swarmSteer", { runId, message });
}

export function continueSwarm(
  s: Snapshot,
  runId: string,
  instruction = "",
) {
  return act<{ run: SwarmRun }>(s, "swarmContinue", { runId, instruction });
}

export function cancelSwarm(s: Snapshot, runId: string) {
  return act<{ run: SwarmRun }>(s, "swarmCancel", { runId });
}

export function rewriteSwarmSection(
  s: Snapshot,
  sectionId: string,
  lang: "zh" | "en",
  instruction: string,
) {
  return act<{
    sectionId: string;
    lang: "zh" | "en";
    chars: number;
    snapshot: Snapshot;
  }>(s, "swarmRewrite", { sectionId, lang, instruction });
}
