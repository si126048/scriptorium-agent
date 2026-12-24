import demoJson from "../fixtures/studio-demo.json";
import type {
  Command,
  Reply,
  Snapshot,
  StudioPort,
} from "../contracts/studio-contract";

export type FixtureScenario =
  | "default"
  | "empty-library"
  | "missing-evidence"
  | "finished-unreviewed"
  | "in-flight"
  | "needs-review"
  | "zero-cost-unknown-currency";

export type InjectableErrorCode = "CONFLICT" | "DENIED" | "BUSY" | null;

export class OfflinePortError extends Error {
  constructor(message = "模拟端口当前处于断开状态，无法读取项目数据。") {
    super(message);
    this.name = "OfflinePortError";
  }
}

export interface FixtureDebugState {
  scenario: FixtureScenario;
  offline: boolean;
  queuedError: InjectableErrorCode;
  sourceBRevised: boolean;
  latencyMs: number;
  commandCount: number;
}

export interface FixtureController {
  reviseSourceB(): Snapshot;
  resetDemo(): Snapshot;
  setOffline(offline: boolean): void;
  isOffline(): boolean;
  queueNextCommandError(code: InjectableErrorCode): void;
  setScenario(scenario: FixtureScenario): Snapshot;
  setLatencyMs(ms: number): void;
  getDebugState(): FixtureDebugState;
  subscribe(listener: () => void): () => void;
}

interface RecordedCommand {
  projectId: string;
  runId: string;
  expectedRevision: number;
  kind: Command["kind"];
}

const BASE_DEMO = demoJson as Snapshot;

function cloneSnapshot(snapshot: Snapshot): Snapshot {
  return JSON.parse(JSON.stringify(snapshot)) as Snapshot;
}

function buildScenarioSnapshot(scenario: FixtureScenario): Snapshot {
  const base = cloneSnapshot(BASE_DEMO);

  switch (scenario) {
    case "default":
      return base;
    case "empty-library":
      return {
        ...base,
        sources: [],
        evidence: [],
        claims: [],
      };
    case "missing-evidence":
      return {
        ...base,
        evidence: base.evidence.map((ev) =>
          ev.id === "ev-b" ? { ...ev, status: "missing" } : ev
        ),
        claims: base.claims.map((claim) => ({
          ...claim,
          status: "stale",
        })),
      };
    case "finished-unreviewed":
      return {
        ...base,
        run: {
          ...base.run,
          phase: "Finished",
          revision: 3,
          spentMicros: 120000,
        },
        events: [
          ...base.events,
          { revision: 3, kind: "Finish", label: "合成执行结束（尚未学术审核）" },
        ],
      };
    case "in-flight":
      return {
        ...base,
        run: {
          ...base.run,
          phase: "InFlight",
          revision: 3,
          pending: "req-demo-003",
        },
        events: [
          ...base.events,
          { revision: 3, kind: "InFlight", label: "等待运行时回执" },
        ],
      };
    case "needs-review":
      return {
        ...base,
        run: {
          ...base.run,
          phase: "NeedsReview",
          revision: 3,
          pending: null,
        },
        claims: base.claims.map((claim) => ({ ...claim, status: "stale" })),
        events: [
          ...base.events,
          { revision: 3, kind: "NeedsReview", label: "异议升级，等待人工核查" },
        ],
      };
    case "zero-cost-unknown-currency":
      return {
        ...base,
        run: {
          ...base.run,
          spentMicros: 0,
          budgetMicros: 500000,
          currency: null,
        },
      };
  }
}

function waitWithSignal(ms: number, signal?: AbortSignal): Promise<void> {
  if (signal?.aborted) {
    return Promise.reject(new DOMException("请求已被中止", "AbortError"));
  }
  if (ms <= 0) {
    return Promise.resolve();
  }
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    const onAbort = () => {
      clearTimeout(timer);
      reject(new DOMException("请求已被中止", "AbortError"));
    };
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

function commandsEqual(a: RecordedCommand, b: Command): boolean {
  return (
    a.projectId === b.projectId &&
    a.runId === b.runId &&
    a.expectedRevision === b.expectedRevision &&
    a.kind === b.kind
  );
}

export interface FixtureAdapterBundle {
  port: StudioPort;
  controller: FixtureController;
}

export function createFixtureAdapter(
  initialOptions?: { latencyMs?: number }
): FixtureAdapterBundle {
  let snapshot: Snapshot = cloneSnapshot(BASE_DEMO);
  let scenario: FixtureScenario = "default";
  let offline = false;
  let queuedError: InjectableErrorCode = null;
  let sourceBRevised = false;
  let latencyMs = initialOptions?.latencyMs ?? 0;
  const commandHistory = new Map<string, RecordedCommand>();
  const listeners = new Set<() => void>();

  const emit = () => {
    for (const listener of listeners) {
      listener();
    }
  };

  const port: StudioPort = {
    async load(projectId: string, signal?: AbortSignal): Promise<Snapshot> {
      await waitWithSignal(latencyMs, signal);

      if (offline) {
        throw new OfflinePortError();
      }
      if (projectId !== snapshot.project.id) {
        throw new Error(`未找到项目「${projectId}」`);
      }
      return cloneSnapshot(snapshot);
    },

    async send(command: Command, signal?: AbortSignal): Promise<Reply> {
      await waitWithSignal(latencyMs, signal);

      if (offline) {
        return { ok: false, code: "OFFLINE" };
      }

      if (queuedError !== null) {
        const errorToReturn = queuedError;
        queuedError = null;
        emit();
        return { ok: false, code: errorToReturn };
      }

      const previous = commandHistory.get(command.commandId);
      if (previous) {
        if (commandsEqual(previous, command)) {
          return {
            ok: true,
            applied: false,
            snapshot: cloneSnapshot(snapshot),
          };
        }
        return { ok: false, code: "CONFLICT" };
      }

      if (
        command.projectId !== snapshot.project.id ||
        command.runId !== snapshot.run.id
      ) {
        return { ok: false, code: "INVALID_STATE" };
      }

      if (command.expectedRevision !== snapshot.run.revision) {
        return { ok: false, code: "CONFLICT" };
      }

      if (command.kind === "Pause" && snapshot.run.phase !== "Running") {
        return { ok: false, code: "INVALID_STATE" };
      }

      if (command.kind === "Resume" && snapshot.run.phase !== "Paused") {
        return { ok: false, code: "INVALID_STATE" };
      }

      const nextRevision = snapshot.run.revision + 1;
      const nextPhase = command.kind === "Resume" ? "Running" : "Paused";
      const label =
        command.kind === "Resume" ? "恢复模拟研究任务" : "暂停模拟研究任务";

      snapshot = {
        ...snapshot,
        run: {
          ...snapshot.run,
          phase: nextPhase,
          revision: nextRevision,
          pending: null,
        },
        events: [
          ...snapshot.events,
          { revision: nextRevision, kind: command.kind, label },
        ],
      };

      commandHistory.set(command.commandId, {
        projectId: command.projectId,
        runId: command.runId,
        expectedRevision: command.expectedRevision,
        kind: command.kind,
      });

      emit();
      return {
        ok: true,
        applied: true,
        snapshot: cloneSnapshot(snapshot),
      };
    },
  };

  const controller: FixtureController = {
    reviseSourceB(): Snapshot {
      const targetSource = snapshot.sources.find((s) => s.id === "src-b");
      if (!targetSource) {
        return cloneSnapshot(snapshot);
      }

      const nextSourceRevision = targetSource.revision + 1;
      const prefix = "🌿 ";
      const insertText = "【校订增补】";
      const nextText = targetSource.text.startsWith(prefix)
        ? `${prefix}${insertText}${targetSource.text.slice(prefix.length)}`
        : `${insertText}${targetSource.text}`;

      const staleEvidenceIds = new Set<string>();
      const nextEvidence = snapshot.evidence.map((ev) => {
        if (ev.sourceId === "src-b" && ev.sourceRevision < nextSourceRevision) {
          staleEvidenceIds.add(ev.id);
          return { ...ev, status: "stale" as const };
        }
        return ev;
      });

      const nextClaims = snapshot.claims.map((claim) => {
        if (claim.evidenceIds.some((id) => staleEvidenceIds.has(id))) {
          return { ...claim, status: "stale" as const };
        }
        return claim;
      });

      // Only mutate src-b and its dependent evidence/claims. Do NOT change src-a or run.revision.
      snapshot = {
        ...snapshot,
        sources: snapshot.sources.map((src) =>
          src.id === "src-b"
            ? {
                ...src,
                text: nextText,
                revision: nextSourceRevision,
              }
            : src
        ),
        evidence: nextEvidence,
        claims: nextClaims,
      };
      sourceBRevised = true;
      emit();
      return cloneSnapshot(snapshot);
    },

    resetDemo(): Snapshot {
      snapshot = cloneSnapshot(BASE_DEMO);
      scenario = "default";
      offline = false;
      queuedError = null;
      sourceBRevised = false;
      commandHistory.clear();
      emit();
      return cloneSnapshot(snapshot);
    },

    setOffline(nextOffline: boolean): void {
      offline = nextOffline;
      emit();
    },

    isOffline(): boolean {
      return offline;
    },

    queueNextCommandError(code: InjectableErrorCode): void {
      queuedError = code;
      emit();
    },

    setScenario(nextScenario: FixtureScenario): Snapshot {
      scenario = nextScenario;
      sourceBRevised = false;
      queuedError = null;
      commandHistory.clear();
      snapshot = buildScenarioSnapshot(nextScenario);
      emit();
      return cloneSnapshot(snapshot);
    },

    setLatencyMs(ms: number): void {
      latencyMs = Math.max(0, ms);
      emit();
    },

    getDebugState(): FixtureDebugState {
      return {
        scenario,
        offline,
        queuedError,
        sourceBRevised,
        latencyMs,
        commandCount: commandHistory.size,
      };
    },

    subscribe(listener: () => void): () => void {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
  };

  return { port, controller };
}
