import { useCallback, useEffect, useRef, useState } from "react";
import { RefreshCw, WifiOff } from "lucide-react";
import { useStudioPort } from "./adapters/studioPortContext";
import type { FixtureScenario } from "./adapters/fixturePort";
import type { Command, Evidence, Snapshot } from "./contracts/studio-contract";
import {
  describeLoadError,
  describeReplyError,
  type ErrorNotice,
} from "./domain/errorMessages";
import { createCommandId } from "./domain/runState";
import { ClaimsPanel } from "./components/ClaimsPanel";
import { LibrarySidebar } from "./components/LibrarySidebar";
import { RunLedger } from "./components/RunLedger";
import { SourceReader } from "./components/SourceReader";
import { TopBar } from "./components/TopBar";
import { ResearchBar } from "./ResearchBar";
import type { Home } from "./adapters/runtime";

const DEFAULT_PROJECT_ID = "demo-project";

type MobileTab = "reader" | "library" | "claims";

export function App({projectId=DEFAULT_PROJECT_ID,home,onHome}:{projectId?:string;home?:Home;onHome?:()=>void}={}) {
  const { port, fixtureController } = useStudioPort();

  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<ErrorNotice | null>(null);
  const [commandError, setCommandError] = useState<ErrorNotice | null>(null);
  const [isCommandInFlight, setIsCommandInFlight] = useState(false);
  const [editing,setEditing]=useState(false);

  const [activeSourceId, setActiveSourceId] = useState<string | null>(null);
  const [selectedClaimId, setSelectedClaimId] = useState<string | null>(null);
  const [activeEvidenceId, setActiveEvidenceId] = useState<string | null>(null);
  const [searchHit,setSearchHit]=useState<Evidence|null>(null);
  const [highlightToken, setHighlightToken] = useState(0);
  const [compareMode, setCompareMode] = useState(true);

  const [showLibrary, setShowLibrary] = useState(true);
  const [showClaims, setShowClaims] = useState(true);
  const [eventsExpanded, setEventsExpanded] = useState(false);
  const [mobileTab, setMobileTab] = useState<MobileTab>("reader");
  const [liveAnnouncement, setLiveAnnouncement] = useState("");

  const commandInFlightRef = useRef(false);
  const lastCommandKindRef = useRef<"Pause" | "Resume" | null>(null);

  const syncSelection = useCallback((next: Snapshot) => {
    setSearchHit(null);
    setActiveSourceId((prev) =>
      prev && next.sources.some((s) => s.id === prev)
        ? prev
        : (next.sources[0]?.id ?? null)
    );
    setSelectedClaimId((prev) =>
      prev && next.claims.some((c) => c.id === prev)
        ? prev
        : (next.claims[0]?.id ?? null)
    );
    setActiveEvidenceId((prev) =>
      prev && next.evidence.some((e) => e.id === prev) ? prev : null
    );
  }, []);

  const loadSnapshot = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setLoadError(null);
      try {
        const next = await port.load(projectId, signal);
        if (signal?.aborted) return;
        setSnapshot(next);
        syncSelection(next);
        setCommandError(null);
      } catch (err) {
        if (signal?.aborted) return;
        setLoadError(describeLoadError(err));
      } finally {
        if (!signal?.aborted) {
          setLoading(false);
        }
      }
    },
    [port, syncSelection,projectId]
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadSnapshot(controller.signal);
    return () => {
      controller.abort();
    };
  }, [loadSnapshot]);

  // Global keyboard shortcuts (ignored while typing inside form controls).
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (!event.altKey) return;
      const target = event.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.isContentEditable)
      ) {
        return;
      }

      if (event.key === "1") {
        event.preventDefault();
        setShowLibrary((prev) => !prev);
      } else if (event.key === "2") {
        event.preventDefault();
        setShowClaims((prev) => !prev);
      } else if (event.key === "3") {
        event.preventDefault();
        setEventsExpanded((prev) => !prev);
      } else if (event.key.toLowerCase() === "c") {
        event.preventDefault();
        setCompareMode((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const handleRunCommand = useCallback(
    async (kind: "Pause" | "Resume") => {
      if (!snapshot || commandInFlightRef.current || editing) return;

      commandInFlightRef.current = true;
      lastCommandKindRef.current = kind;
      setIsCommandInFlight(true);
      setCommandError(null);

      const command: Command = {
        projectId: snapshot.project.id,
        runId: snapshot.run.id,
        expectedRevision: snapshot.run.revision,
        commandId: createCommandId(kind.toLowerCase()),
        kind,
      };

      try {
        const reply = await port.send(command);
        if (reply.ok) {
          setSnapshot(reply.snapshot);
          syncSelection(reply.snapshot);
          setLiveAnnouncement(
            reply.applied
              ? `任务已${kind === "Resume" ? "继续" : "暂停"}，当前任务版本 v${reply.snapshot.run.revision}`
              : "重复命令已幂等忽略，状态未变更"
          );
        } else {
          setCommandError(describeReplyError(reply.code));
          if (reply.code === "CONFLICT") {
            // Contract rule: reload latest snapshot on CONFLICT and notify user.
            try {
              const latest = await port.load(snapshot.project.id);
              setSnapshot(latest);
              syncSelection(latest);
            } catch {
              // Keep conflict banner visible; user can click reload.
            }
          }
        }
      } catch (err) {
        setCommandError(describeLoadError(err));
      } finally {
        commandInFlightRef.current = false;
        setIsCommandInFlight(false);
      }
    },
    [snapshot, port, syncSelection,editing]
  );

  const handleLocateEvidence = useCallback(
    (evidence: Evidence) => {
      setActiveSourceId(evidence.sourceId);
      setSearchHit(evidence.id.startsWith("search-") ? evidence : null);
      setActiveEvidenceId(evidence.id);
      setHighlightToken((n) => n + 1);
      setMobileTab("reader");
      setLiveAnnouncement(`已定位到引文「${evidence.quote}」`);
    },
    []
  );

  const handleDemoReviseSourceB = useCallback(() => {
    if (!fixtureController) return;
    const next = fixtureController.reviseSourceB();
    setSnapshot(next);
    syncSelection(next);
    setLiveAnnouncement("乙稿已修订为新版本，旧乙稿引文定位已失效，主张需复核");
  }, [fixtureController, syncSelection]);

  const handleDemoReset = useCallback(() => {
    if (!fixtureController) return;
    const next = fixtureController.resetDemo();
    setSnapshot(next);
    setActiveSourceId(next.sources[0]?.id ?? null);
    setSelectedClaimId(next.claims[0]?.id ?? null);
    setActiveEvidenceId(null);
    setCompareMode(true);
    setCommandError(null);
    setLoadError(null);
    setLiveAnnouncement("演示数据已重置");
  }, [fixtureController]);

  const handleDemoSelectScenario = useCallback(
    (scenario: FixtureScenario) => {
      if (!fixtureController) return;
      fixtureController.setOffline(false);
      const next = fixtureController.setScenario(scenario);
      setSnapshot(next);
      setActiveSourceId(next.sources[0]?.id ?? null);
      setSelectedClaimId(next.claims[0]?.id ?? null);
      setActiveEvidenceId(null);
      setCommandError(null);
      setLoadError(null);
    },
    [fixtureController]
  );

  const handleDemoToggleOffline = useCallback(() => {
    if (!fixtureController) return;
    const nextOffline = !fixtureController.isOffline();
    fixtureController.setOffline(nextOffline);
    if (nextOffline) {
      // Trigger a real reload so the UI surfaces the true disconnected failure state.
      void loadSnapshot();
    } else {
      void loadSnapshot();
    }
  }, [fixtureController, loadSnapshot]);

  const handleDemoQueueError = useCallback(
    (code: "CONFLICT" | "DENIED" | "BUSY") => {
      fixtureController?.queueNextCommandError(code);
      setLiveAnnouncement(`已设定下一次任务命令返回 ${code}`);
    },
    [fixtureController]
  );

  // Explicit initial loading state
  if (loading && !snapshot && !loadError) {
    return (
      <div className="fatal-state-shell" role="status" aria-live="polite">
        <div className="fatal-card">
          <div className="brand-mark" style={{ margin: "0 auto 14px" }} aria-hidden="true">
            S
          </div>
          <h1 className="fatal-title">正在载入研究工作台…</h1>
          <p className="fatal-desc">正在通过 StudioPort 读取项目快照，请稍候。</p>
        </div>
      </div>
    );
  }

  // Explicit disconnected / load error state — NEVER fall back to demo data silently.
  if (loadError) {
    return (
      <div className="fatal-state-shell" data-testid="offline-screen">
        <div className="fatal-card" role="alert">
          <div className="fatal-icon" aria-hidden="true">
            <WifiOff size={22} />
          </div>
          <h1 className="fatal-title">{loadError.title}</h1>
          <p className="fatal-desc">
            {loadError.message}
            <br />
            {loadError.recoveryHint}
          </p>
          <div className="fatal-actions">
            {fixtureController?.isOffline() && (
              <button
                type="button"
                className="btn"
                onClick={handleDemoToggleOffline}
                data-testid="reconnect-demo-port-btn"
              >
                恢复模拟端口连接
              </button>
            )}
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => void loadSnapshot()}
              data-testid="retry-load-btn"
            >
              <RefreshCw size={13} aria-hidden="true" />
              重试连接
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (!snapshot) {
    return null;
  }

  const activeEvidence =
    snapshot.evidence.find((e) => e.id === activeEvidenceId) ?? searchHit;

  return (
    <div className="studio-shell">
      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {liveAnnouncement}
      </div>

      <TopBar
        snapshot={snapshot}
        isCommandInFlight={isCommandInFlight||editing}
        showLibrary={showLibrary}
        showClaims={showClaims}
        onToggleLibrary={() => setShowLibrary((prev) => !prev)}
        onToggleClaims={() => setShowClaims((prev) => !prev)}
        onRunCommand={(kind) => void handleRunCommand(kind)}
        fixtureController={fixtureController}
        onDemoReviseSourceB={handleDemoReviseSourceB}
        onDemoReset={handleDemoReset}
        onDemoSelectScenario={handleDemoSelectScenario}
        onDemoToggleOffline={handleDemoToggleOffline}
        onDemoQueueError={handleDemoQueueError}
      />

      {snapshot.work && home && onHome && <ResearchBar home={home} onHome={onHome} snapshot={snapshot} locked={isCommandInFlight} onBusy={setEditing}
        onChange={next=>{setSnapshot(next);syncSelection(next)}}
        onLocate={handleLocateEvidence} />}
      <nav className="mobile-tabs" role="tablist" aria-label="工作区视图切换">
        <button
          type="button"
          role="tab"
          aria-selected={mobileTab === "reader"}
          className="mobile-tab"
          onClick={() => setMobileTab("reader")}
        >
          原典阅读
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mobileTab === "library"}
          className="mobile-tab"
          onClick={() => setMobileTab("library")}
        >
          资料库 ({snapshot.sources.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mobileTab === "claims"}
          className="mobile-tab"
          onClick={() => setMobileTab("claims")}
        >
          主张与异议 ({snapshot.claims.length})
        </button>
      </nav>

      <div className="workspace-body" data-mobile-tab={mobileTab}>
        {showLibrary ? (
          <LibrarySidebar
            sources={snapshot.sources}
            activeSourceId={activeSourceId}
            compareMode={compareMode}
            onSelectSource={(sourceId) => {
              setActiveSourceId(sourceId);
              setMobileTab("reader");
            }}
          />
        ) : (
          <div />
        )}

        <SourceReader
          sources={snapshot.sources}
          compareMode={compareMode}
          activeSourceId={activeSourceId}
          activeEvidence={activeEvidence}
          highlightToken={highlightToken}
          onChangeCompareMode={setCompareMode}
          onSelectSource={setActiveSourceId}
        />

        {showClaims ? (
          <ClaimsPanel
            snapshot={snapshot}
            selectedClaimId={selectedClaimId}
            activeEvidenceId={activeEvidenceId}
            onSelectClaim={setSelectedClaimId}
            onLocateEvidence={handleLocateEvidence}
          />
        ) : (
          <div />
        )}
      </div>

      <RunLedger
        snapshot={snapshot}
        expanded={eventsExpanded}
        onToggleExpanded={() => setEventsExpanded((prev) => !prev)}
        commandError={commandError}
        onDismissError={() => setCommandError(null)}
        onReload={() => void loadSnapshot()}
        onRetryLastCommand={
          lastCommandKindRef.current
            ? () => void handleRunCommand(lastCommandKindRef.current!)
            : null
        }
      />
    </div>
  );
}
