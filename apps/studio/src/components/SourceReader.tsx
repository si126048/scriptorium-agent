import { useRef, useState } from "react";
import { Columns2, FileText } from "lucide-react";
import type { Evidence, Source } from "../contracts/studio-contract";
import { SourceColumn } from "./SourceColumn";

interface SourceReaderProps {
  sources: Source[];
  compareMode: boolean;
  activeSourceId: string | null;
  activeEvidence: Evidence | null;
  highlightToken: number;
  onChangeCompareMode: (compare: boolean) => void;
  onSelectSource: (sourceId: string) => void;
}

export function SourceReader({
  sources,
  compareMode,
  activeSourceId,
  activeEvidence,
  highlightToken,
  onChangeCompareMode,
  onSelectSource,
}: SourceReaderProps) {
  const scrollPositionsRef = useRef<Map<string, number>>(new Map());

  const primarySource =
    sources.find((s) => s.id === activeSourceId) ?? sources[0] ?? null;

  const canCompare = sources.length >= 2;
  const effectiveCompare = compareMode && canCompare;

  const [pair, setPair] = useState<string[]>([]);
  const ids =
    pair.length === 2 && pair.every((id) => sources.some((s) => s.id === id))
      ? pair
      : sources.slice(0, 2).map((s) => s.id);
  if (primarySource && !ids.includes(primarySource.id))
    ids.splice(1, 1, primarySource.id);
  const displayedSources = effectiveCompare
    ? ids.flatMap((id) => sources.filter((s) => s.id === id))
    : primarySource
      ? [primarySource]
      : [];

  return (
    <main className="reader-pane" aria-label="原典阅读">
      <div className="reader-toolbar">
        <div className="reader-toolbar-left">
          <div className="segmented" role="group" aria-label="阅读模式">
            <button
              type="button"
              className="segmented-btn"
              aria-pressed={!effectiveCompare}
              onClick={() => onChangeCompareMode(false)}
              data-testid="mode-single-btn"
            >
              <span
                style={{ display: "inline-flex", gap: 4, alignItems: "center" }}
              >
                <FileText size={12} aria-hidden="true" />
                单稿阅读
              </span>
            </button>
            <button
              type="button"
              className="segmented-btn"
              aria-pressed={effectiveCompare}
              disabled={!canCompare}
              onClick={() => onChangeCompareMode(true)}
              data-testid="mode-compare-btn"
              title={
                canCompare
                  ? "并排对照两份稿本 (Alt+C)"
                  : "至少需要两份稿本才能对照"
              }
            >
              <span
                style={{ display: "inline-flex", gap: 4, alignItems: "center" }}
              >
                <Columns2 size={12} aria-hidden="true" />
                并排对照
              </span>
            </button>
          </div>

          {sources.length > 2 &&
            (effectiveCompare
              ? displayedSources
              : primarySource
                ? [primarySource]
                : []
            ).map((s, i) => (
              <select
                className="version-picker"
                aria-label={i ? "右稿" : "左稿"}
                key={i}
                value={s.id}
                onChange={(e) => {
                  const next = ids.slice();
                  next[i] = e.target.value;
                  setPair(next);
                  onSelectSource(e.target.value);
                }}
              >
                {sources.map((v) => (
                  <option
                    key={v.id}
                    value={v.id}
                    disabled={effectiveCompare && v.id === ids[1 - i]}
                  >
                    {v.title} · {v.edition}
                  </option>
                ))}
              </select>
            ))}
          {sources.length > 0 && sources.length <= 2 && !effectiveCompare && (
            <div
              className="edition-switcher"
              role="group"
              aria-label="切换稿本"
            >
              {sources.map((src) => (
                <button
                  key={src.id}
                  type="button"
                  className="edition-pill"
                  aria-pressed={primarySource?.id === src.id}
                  onClick={() => onSelectSource(src.id)}
                  data-testid={`edition-pill-${src.id}`}
                >
                  {src.edition}
                </button>
              ))}
            </div>
          )}
        </div>

        <span style={{ fontSize: 11, color: "var(--color-ink-muted)" }}>
          {effectiveCompare
            ? "并排核对中 · 保留各稿本独立滚动位置"
            : primarySource
              ? `当前阅读：${primarySource.title} · ${primarySource.edition}`
              : "暂无稿本"}
        </span>
      </div>

      {sources.length === 0 ? (
        <div className="empty-state">
          <p className="empty-state-title">尚无可供精读的原典稿本</p>
          <p className="empty-state-desc">
            当前项目资料库为空。载入作品投影后，可在此进行单稿精读或双稿并排对照。
          </p>
        </div>
      ) : (
        <div className={`reader-columns ${effectiveCompare ? "compare" : ""}`}>
          {displayedSources.map((src) => (
            <SourceColumn
              key={src.id}
              source={src}
              focused={src.id === primarySource?.id}
              activeEvidence={activeEvidence}
              highlightToken={highlightToken}
              scrollPositionsRef={scrollPositionsRef}
              onFocus={() => {
                setPair(ids.slice());
                onSelectSource(src.id);
              }}
            />
          ))}
        </div>
      )}
    </main>
  );
}
