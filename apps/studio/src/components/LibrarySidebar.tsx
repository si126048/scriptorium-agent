import { useMemo, useState } from "react";
import { BookOpen, FileText, Search } from "lucide-react";
import type { Source } from "../contracts/studio-contract";
import { formatPageMeta } from "../domain/evidence";
import { REVIEW_STATUS_META } from "../domain/runState";

interface LibrarySidebarProps {
  sources: Source[];
  activeSourceId: string | null;
  compareMode: boolean;
  onSelectSource: (sourceId: string) => void;
}

export function LibrarySidebar({
  sources,
  activeSourceId,
  compareMode,
  onSelectSource,
}: LibrarySidebarProps) {
  const [query, setQuery] = useState("");

  const grouped = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    const filtered = normalized
      ? sources.filter(
          (src) =>
            src.title.toLowerCase().includes(normalized) ||
            src.edition.toLowerCase().includes(normalized) ||
            src.locator.toLowerCase().includes(normalized)
        )
      : sources;

    const map = new Map<string, Source[]>();
    for (const src of filtered) {
      const list = map.get(src.title) ?? [];
      list.push(src);
      map.set(src.title, list);
    }
    return Array.from(map.entries());
  }, [sources, query]);

  return (
    <aside className="sidebar-left" aria-label="资料库">
      <div className="panel-header">
        <h2 className="panel-title">
          <BookOpen size={13} aria-hidden="true" />
          资料库
        </h2>
        <span className="badge">{sources.length} 份稿本</span>
      </div>

      <div className="library-filter-wrap">
        <Search
          size={13}
          className="library-filter-icon"
          aria-hidden="true"
        />
        <input
          type="search"
          className="library-filter-input"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="过滤作品或稿本…"
          aria-label="过滤作品或稿本"
          data-testid="library-filter-input"
        />
      </div>

      <div className="library-list">
        {sources.length === 0 ? (
          <div className="empty-state" data-testid="empty-library-state">
            <p className="empty-state-title">当前资料库为空</p>
            <p className="empty-state-desc">
              该项目尚未导入任何稿本投影。请通过后端运行时加载资料，或切换演示场景。
            </p>
          </div>
        ) : grouped.length === 0 ? (
          <div className="empty-state">
            <p className="empty-state-title">无匹配稿本</p>
            <p className="empty-state-desc">
              没有找到符合「{query}」的作品或稿本。
            </p>
          </div>
        ) : (
          grouped.map(([title, items]) => (
            <div className="work-group" key={title}>
              <div className="work-group-title">
                <FileText size={13} aria-hidden="true" />
                <span>{title}</span>
              </div>

              <div role="list" aria-label={`${title} 稿本列表`}>
                {items.map((src) => {
                  const reviewMeta = REVIEW_STATUS_META[src.review];
                  const pageMeta = formatPageMeta(src);
                  const isActive = src.id === activeSourceId;
                  return (
                    <div role="listitem" key={src.id}>
                      <button
                        type="button"
                        className="source-item"
                        aria-current={isActive ? "true" : undefined}
                        onClick={() => onSelectSource(src.id)}
                        data-testid={`library-source-${src.id}`}
                        title={
                          compareMode
                            ? `聚焦 ${src.edition}`
                            : `切换阅读 ${src.edition}`
                        }
                      >
                        <div className="source-item-top">
                          <span className="source-edition-name">
                            {src.edition}
                          </span>
                          <span className={`badge badge-${reviewMeta.tone}`}>
                            {src.review === "pending"
                              ? "待核对"
                              : reviewMeta.label}
                          </span>
                        </div>
                        <div className="source-item-meta">
                          <span>{src.locator}</span>
                          <span className="mono">v{src.revision}</span>
                          <span>{pageMeta.filePageLabel}</span>
                        </div>
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          ))
        )}
      </div>
    </aside>
  );
}
