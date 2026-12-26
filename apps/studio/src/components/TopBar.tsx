import { useEffect, useRef, useState } from "react";
import {
  FlaskConical,
  PanelLeft,
  PanelRight,
  Pause,
  Play,
  RotateCcw,
  SlidersHorizontal,
  Wifi,
  WifiOff,
} from "lucide-react";
import type { Snapshot } from "../contracts/studio-contract";
import type {
  FixtureController,
  FixtureDebugState,
  FixtureScenario,
} from "../adapters/fixturePort";
import { PHASE_META } from "../domain/runState";
import { BrandMark } from "./BrandMark";
import { ContrastToggle } from "./ContrastToggle";

interface TopBarProps {
  snapshot: Snapshot;
  isCommandInFlight: boolean;
  showLibrary: boolean;
  showClaims: boolean;
  onToggleLibrary: () => void;
  onToggleClaims: () => void;
  onRunCommand: (kind: "Pause" | "Resume") => void;
  fixtureController?: FixtureController;
  onDemoReviseSourceB: () => void;
  onDemoReset: () => void;
  onDemoSelectScenario: (scenario: FixtureScenario) => void;
  onDemoToggleOffline: () => void;
  onDemoQueueError: (code: "CONFLICT" | "DENIED" | "BUSY") => void;
}

const SCENARIO_OPTIONS: Array<{ id: FixtureScenario; label: string }> = [
  { id: "default", label: "默认演示" },
  { id: "empty-library", label: "空资料库" },
  { id: "missing-evidence", label: "未找到证据" },
  { id: "finished-unreviewed", label: "执行已结束" },
  { id: "in-flight", label: "执行中在途" },
  { id: "needs-review", label: "待人工复核" },
  { id: "zero-cost-unknown-currency", label: "零费用/未知币种" },
];

export function TopBar({
  snapshot,
  isCommandInFlight,
  showLibrary,
  showClaims,
  onToggleLibrary,
  onToggleClaims,
  onRunCommand,
  fixtureController,
  onDemoReviseSourceB,
  onDemoReset,
  onDemoSelectScenario,
  onDemoToggleOffline,
  onDemoQueueError,
}: TopBarProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [debugState, setDebugState] = useState<FixtureDebugState | null>(() =>
    fixtureController ? fixtureController.getDebugState() : null
  );
  const popoverRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!fixtureController) return;
    setDebugState(fixtureController.getDebugState());
    return fixtureController.subscribe(() => {
      setDebugState(fixtureController.getDebugState());
    });
  }, [fixtureController]);

  useEffect(() => {
    if (!menuOpen) return;
    const onPointerDown = (event: MouseEvent) => {
      if (
        popoverRef.current &&
        !popoverRef.current.contains(event.target as Node)
      ) {
        setMenuOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [menuOpen]);

  const phaseMeta = PHASE_META[snapshot.run.phase];
  const commandKind: "Pause" | "Resume" | null = phaseMeta.canPause
    ? "Pause"
    : phaseMeta.canResume
      ? "Resume"
      : null;

  return (
    <>
      <header className="topbar">
        <div className="topbar-left">
          <BrandMark size={26} />
          <span className="brand-text">Scriptorium 4.2</span>
          <span className="topbar-divider" aria-hidden="true" />
          <h1 className="project-title" title={snapshot.project.name}>
            {snapshot.project.name}
          </h1>
        </div>

        <div className="topbar-right">
          <span
            className={`badge ${
              snapshot.mode === "fixture" ? "badge-fixture" : "badge-runtime"
            }`}
            data-testid="mode-badge"
          >
            {snapshot.mode === "fixture" ? "模拟数据" : "运行时连接"}
          </span>

          <span
            className={`badge badge-${phaseMeta.tone}`}
            data-testid="run-phase-badge"
            title={phaseMeta.hint}
          >
            {phaseMeta.label}
          </span>

          {commandKind === "Resume" && (
            <button
              type="button"
              className="btn btn-primary"
              disabled={isCommandInFlight}
              onClick={() => onRunCommand("Resume")}
              data-testid="run-command-btn"
              title={phaseMeta.hint}
            >
              <Play size={13} aria-hidden="true" />
              {isCommandInFlight ? "提交中…" : "继续"}
            </button>
          )}

          {commandKind === "Pause" && (
            <button
              type="button"
              className="btn btn-primary"
              disabled={isCommandInFlight}
              onClick={() => onRunCommand("Pause")}
              data-testid="run-command-btn"
              title={phaseMeta.hint}
            >
              <Pause size={13} aria-hidden="true" />
              {isCommandInFlight ? "提交中…" : "暂停"}
            </button>
          )}

          {commandKind === null && (
            <button
              type="button"
              className="btn"
              disabled
              data-testid="run-command-btn"
              title={phaseMeta.hint}
            >
              {phaseMeta.label}
            </button>
          )}

          <ContrastToggle />

          <button
            type="button"
            className="btn btn-ghost desktop-panel-toggle"
            aria-pressed={showLibrary}
            onClick={onToggleLibrary}
            title="切换左侧资料库 (Alt+1)"
            aria-label="切换资料库面板"
          >
            <PanelLeft size={15} aria-hidden="true" />
          </button>

          <button
            type="button"
            className="btn btn-ghost desktop-panel-toggle"
            aria-pressed={showClaims}
            onClick={onToggleClaims}
            title="切换右侧主张面板 (Alt+2)"
            aria-label="切换主张与异议面板"
          >
            <PanelRight size={15} aria-hidden="true" />
          </button>

          {fixtureController && (
            <div className="popover-anchor" ref={popoverRef}>
              <button
                type="button"
                className="btn"
                aria-expanded={menuOpen}
                aria-haspopup="menu"
                onClick={() => setMenuOpen((prev) => !prev)}
                data-testid="demo-controls-trigger"
              >
                <SlidersHorizontal size={13} aria-hidden="true" />
                演示控制
              </button>

              {menuOpen && (
                <div
                  className="demo-popover"
                  role="dialog"
                  aria-label="演示控制与异常场景"
                >
                  <div className="demo-popover-header">
                    <span style={{ display: "inline-flex", gap: 5, alignItems: "center" }}>
                      <FlaskConical size={13} aria-hidden="true" />
                      内存合成演示控制
                    </span>
                    <span className="badge badge-fixture">仅前端</span>
                  </div>

                  <div className="demo-section">
                    <span className="demo-section-title">稿本修订与重置</span>
                    <button
                      type="button"
                      className="btn btn-danger demo-btn"
                      onClick={() => {
                        onDemoReviseSourceB();
                        setMenuOpen(false);
                      }}
                      data-testid="demo-revise-b-btn"
                    >
                      <span>模拟乙稿修订</span>
                      <span className="mono" style={{ fontSize: 11 }}>
                        src-b v+1
                      </span>
                    </button>
                    <button
                      type="button"
                      className="btn demo-btn"
                      onClick={() => {
                        onDemoReset();
                        setMenuOpen(false);
                      }}
                      data-testid="demo-reset-btn"
                    >
                      <span style={{ display: "inline-flex", gap: 4, alignItems: "center" }}>
                        <RotateCcw size={12} aria-hidden="true" />
                        重置演示
                      </span>
                      <span className="mono" style={{ fontSize: 11 }}>
                        v2 / 初始态
                      </span>
                    </button>
                    <p className="demo-note">
                      仅变更内存中的乙稿文本与版本，不搜索猜测新引文位置。
                    </p>
                  </div>

                  <div className="demo-section">
                    <span className="demo-section-title">故障与端口模拟</span>
                    <button
                      type="button"
                      className="btn demo-btn"
                      onClick={() => {
                        onDemoToggleOffline();
                        setMenuOpen(false);
                      }}
                      data-testid="demo-toggle-offline-btn"
                    >
                      <span style={{ display: "inline-flex", gap: 5, alignItems: "center" }}>
                        {debugState?.offline ? (
                          <Wifi size={12} aria-hidden="true" />
                        ) : (
                          <WifiOff size={12} aria-hidden="true" />
                        )}
                        {debugState?.offline ? "恢复端口连接" : "断开端口（模拟离线）"}
                      </span>
                    </button>
                    <div className="demo-scenario-grid">
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => {
                          onDemoQueueError("CONFLICT");
                          setMenuOpen(false);
                        }}
                      >
                        下次返回 CONFLICT
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => {
                          onDemoQueueError("DENIED");
                          setMenuOpen(false);
                        }}
                      >
                        下次返回 DENIED
                      </button>
                    </div>
                  </div>

                  <div className="demo-section">
                    <span className="demo-section-title">边界场景切换</span>
                    <div className="demo-scenario-grid">
                      {SCENARIO_OPTIONS.map((item) => (
                        <button
                          key={item.id}
                          type="button"
                          className={`btn btn-sm ${
                            debugState?.scenario === item.id ? "btn-primary" : ""
                          }`}
                          onClick={() => {
                            onDemoSelectScenario(item.id);
                            setMenuOpen(false);
                          }}
                          data-testid={`demo-scenario-${item.id}`}
                        >
                          {item.label}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </header>

      <div className="question-bar">
        <div className="question-content">
          <span className="question-label">+ 研究问题</span>
          <p className="question-text">{snapshot.project.question}</p>
        </div>
        <div className="shortcut-hints" aria-hidden="true">
          <span className="ag-micro-spec">UTF-32 · CP // LOCAL</span>
          <span>
            <kbd className="kbd">Alt+C</kbd> 对照切换
          </span>
          <span>
            <kbd className="kbd">Alt+1</kbd> 资料库
          </span>
          <span>
            <kbd className="kbd">Alt+2</kbd> 主张
          </span>
          <span>
            <kbd className="kbd">Alt+3</kbd> 事件
          </span>
        </div>
      </div>
    </>
  );
}
