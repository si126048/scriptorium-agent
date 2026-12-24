import { AlertCircle, ChevronDown, ChevronUp, RefreshCw } from "lucide-react";
import type { Snapshot } from "../contracts/studio-contract";
import { formatMicros } from "../domain/currency";
import type { ErrorNotice } from "../domain/errorMessages";
import {
  EVENT_KIND_LABEL,
  PHASE_META,
  summarizeAcademicReview,
} from "../domain/runState";

interface RunLedgerProps {
  snapshot: Snapshot;
  expanded: boolean;
  onToggleExpanded: () => void;
  commandError: ErrorNotice | null;
  onDismissError: () => void;
  onReload: () => void;
  onRetryLastCommand?: (() => void) | null;
}

export function RunLedger({
  snapshot,
  expanded,
  onToggleExpanded,
  commandError,
  onDismissError,
  onReload,
  onRetryLastCommand,
}: RunLedgerProps) {
  const { run, events } = snapshot;
  const phaseMeta = PHASE_META[run.phase];
  const reviewSummary = summarizeAcademicReview(snapshot);

  const spentLabel = formatMicros(run.spentMicros, run.currency, "费用未知");
  const budgetLabel = formatMicros(run.budgetMicros, run.currency, "未设预算");

  return (
    <footer className="run-ledger" aria-label="运行记录与预算">
      {commandError && (
        <div
          className="command-error-banner"
          role="alert"
          data-testid="command-error-banner"
        >
          <div className="command-error-text">
            <AlertCircle
              size={15}
              style={{ flexShrink: 0, marginTop: 1 }}
              aria-hidden="true"
            />
            <div>
              <strong>{commandError.title}</strong> — {commandError.message}{" "}
              {commandError.recoveryHint}
            </div>
          </div>
          <div className="command-error-actions">
            {commandError.canReload && (
              <button
                type="button"
                className="btn btn-sm"
                onClick={onReload}
                data-testid="error-reload-btn"
              >
                <RefreshCw size={12} aria-hidden="true" />
                刷新最新状态
              </button>
            )}
            {commandError.canRetry && onRetryLastCommand && (
              <button
                type="button"
                className="btn btn-sm btn-primary"
                onClick={onRetryLastCommand}
              >
                重试
              </button>
            )}
            <button
              type="button"
              className="btn btn-sm btn-ghost"
              onClick={onDismissError}
            >
              关闭
            </button>
          </div>
        </div>
      )}

      <div className="ledger-bar">
        <div className="ledger-left">
          <button
            type="button"
            className="btn btn-sm"
            aria-expanded={expanded}
            aria-controls="run-events-panel"
            onClick={onToggleExpanded}
            data-testid="toggle-events-btn"
          >
            {expanded ? (
              <ChevronDown size={13} aria-hidden="true" />
            ) : (
              <ChevronUp size={13} aria-hidden="true" />
            )}
            {expanded ? "收起事件" : "展开事件"}
            <span className="mono">({events.length})</span>
          </button>

          <span className="ledger-metric" data-testid="run-revision">
            <span>任务版本</span>
            <strong className="mono">v{run.revision}</strong>
          </span>

          <span className="ledger-metric">
            <span>运行状态</span>
            <strong data-testid="ledger-phase">{phaseMeta.label}</strong>
          </span>

          <span
            className={`badge badge-${reviewSummary.tone}`}
            data-testid="academic-review-badge"
          >
            {reviewSummary.label}
          </span>
        </div>

        <div className="ledger-right">
          <span className="ledger-metric" data-testid="cost-summary">
            <strong data-testid="spent-label">{spentLabel}</strong>
            <span>/</span>
            <span>
              预算 <strong data-testid="budget-label">{budgetLabel}</strong>
            </span>
          </span>
        </div>
      </div>

      {expanded && (
        <div
          id="run-events-panel"
          className="ledger-events"
          data-testid="events-panel"
        >
          {events.length === 0 ? (
            <p style={{ margin: 0, fontSize: 12, color: "var(--color-ink-muted)" }}>
              暂无运行事件记录。
            </p>
          ) : (
            <ol className="event-list" aria-label="运行事件顺序">
              {events.map((ev) => (
                <li
                  className="event-row"
                  key={`${ev.revision}-${ev.kind}`}
                  data-testid={`event-row-${ev.revision}`}
                >
                  <span className="event-rev">#{ev.revision}</span>
                  <span className="event-kind">
                    {EVENT_KIND_LABEL[ev.kind] ?? ev.kind}
                  </span>
                  <span className="event-label">{ev.label}</span>
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </footer>
  );
}
