import { useEffect, useLayoutEffect, useRef } from "react";
import { AlertTriangle } from "lucide-react";
import type { Evidence, Source } from "../contracts/studio-contract";
import {
  evaluateEvidence,
  formatPageMeta,
  sliceSourceForEvidence,
} from "../domain/evidence";
import { REVIEW_STATUS_META } from "../domain/runState";

interface SourceColumnProps {
  source: Source;
  focused: boolean;
  /** Evidence explicitly targeted at this source, if any. */
  activeEvidence: Evidence | null;
  highlightToken: number;
  scrollPositionsRef: React.MutableRefObject<Map<string, number>>;
  onFocus: () => void;
}

export function SourceColumn({
  source,
  focused,
  activeEvidence,
  highlightToken,
  scrollPositionsRef,
  onFocus,
}: SourceColumnProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const markRef = useRef<HTMLElement>(null);

  const pageMeta = formatPageMeta(source);
  const reviewMeta = REVIEW_STATUS_META[source.review];

  const evidenceForSource =
    activeEvidence && activeEvidence.sourceId === source.id
      ? activeEvidence
      : null;

  const evaluation = evidenceForSource
    ? evaluateEvidence([source], evidenceForSource)
    : null;

  const slice =
    evidenceForSource && evaluation?.verdict === "matched"
      ? sliceSourceForEvidence(source, evidenceForSource)
      : null;

  const codePointCount = Array.from(source.text).length;

  // Restore saved scroll position when switching editions / view modes.
  useLayoutEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const saved = scrollPositionsRef.current.get(source.id);
    if (typeof saved === "number") {
      el.scrollTop = saved;
    }
  }, [source.id, scrollPositionsRef]);

  // Scroll highlighted evidence span into view when explicitly located.
  useEffect(() => {
    if (markRef.current && typeof markRef.current.scrollIntoView === "function") {
      markRef.current.scrollIntoView({
        behavior: "smooth",
        block: "center",
      });
    }
  }, [highlightToken, evidenceForSource?.id]);

  return (
    <article
      className={`source-column ${focused ? "focused ag-viewfinder" : ""}`}
      data-testid={`source-column-${source.id}`}
      onClick={onFocus}
      aria-label={`${source.title} ${source.edition} ${source.locator}`}
    >
      <header className="source-column-header">
        <div className="source-col-title-row">
          <div className="source-col-identity">
            <h3 className="source-col-title">{source.title}</h3>
            <span className="edition-tag">{source.edition}</span>
            <span className="source-col-locator">· {source.locator}</span>
          </div>
          <span className={`badge badge-${reviewMeta.tone}`}>
            {reviewMeta.label}
          </span>
        </div>

        <div className="source-col-meta">
          <span className="meta-pair">
            <span>稿本版本</span>
            <strong className="mono">v{source.revision}</strong>
          </span>
          <span className="meta-pair" data-testid={`file-page-${source.id}`}>
            <span>文件页：</span>
            <strong>{source.filePage !== null ? `第 ${source.filePage} 页` : "未标注"}</strong>
          </span>
          <span className="meta-pair" data-testid={`printed-page-${source.id}`}>
            <span>印刷页：</span>
            <strong>{pageMeta.printedPageLabel}</strong>
          </span>
          <span className="meta-pair">
            <span>语言：</span>
            <strong>
              {source.language === "zh"
                ? "中文"
                : source.language || "未标注"}
            </strong>
          </span>
        </div>
      </header>

      {evidenceForSource && evaluation && evaluation.verdict !== "matched" && (
        <div
          className="source-col-alert"
          role="alert"
          data-testid={`source-stale-alert-${source.id}`}
        >
          <AlertTriangle size={15} style={{ flexShrink: 0, marginTop: 1 }} aria-hidden="true" />
          <div>
            <strong>{evaluation.label}</strong>
            <div>{evaluation.detail}</div>
            <div className="mono" style={{ marginTop: 3, fontSize: 11 }}>
              原码点区间 [{evidenceForSource.start}, {evidenceForSource.end}) ·
              原引文「{evidenceForSource.quote}」
            </div>
          </div>
        </div>
      )}

      <div
        className="source-col-scroll"
        ref={scrollRef}
        onScroll={(e) => {
          scrollPositionsRef.current.set(source.id, e.currentTarget.scrollTop);
        }}
        data-testid={`source-scroll-${source.id}`}
      >
        <div className="manuscript-paper">
          <p className="manuscript-text" data-source={source.id} data-testid={`source-text-${source.id}`}>
            {slice && evidenceForSource ? (
              <>
                {slice.before}
                <mark
                  key={`${evidenceForSource.id}-${highlightToken}`}
                  ref={markRef}
                  className={`evidence-highlight ag-reticle-lock ${
                    Array.from(slice.match).length <= 6 ? "keep-together" : ""
                  }`}
                  data-testid={`evidence-highlight-${evidenceForSource.id}`}
                  aria-label={`引文命中，${source.edition}：${slice.match}`}
                >
                  <span className="evidence-highlight-tag">
                    {evidenceForSource.id.startsWith("search-")?"检索命中":"引文命中"} · {source.edition}
                  </span>
                  <span data-testid={`evidence-match-text-${evidenceForSource.id}`}>
                    {slice.match}
                  </span>
                </mark>
                {slice.after}
              </>
            ) : (
              source.text
            )}
          </p>

          <footer className="manuscript-footer">
            <span>
              正文码点长度：{codePointCount}（按 Unicode 码点左闭右开计数）
            </span>
            <span>仅安全文本渲染</span>
          </footer>
        </div>
      </div>
    </article>
  );
}
