import { AlertTriangle, CheckCircle2, Crosshair, Scale } from "lucide-react";
import type { Evidence, Snapshot } from "../contracts/studio-contract";
import { evaluateEvidence } from "../domain/evidence";
import { CLAIM_STATUS_META } from "../domain/runState";

interface ClaimsPanelProps {
  snapshot: Snapshot;
  selectedClaimId: string | null;
  activeEvidenceId: string | null;
  onSelectClaim: (claimId: string) => void;
  onLocateEvidence: (evidence: Evidence) => void;
}

export function ClaimsPanel({
  snapshot,
  selectedClaimId,
  activeEvidenceId,
  onSelectClaim,
  onLocateEvidence,
}: ClaimsPanelProps) {
  const { claims, evidence, sources } = snapshot;
  const selectedClaim =
    claims.find((c) => c.id === selectedClaimId) ?? claims[0] ?? null;

  const linkedEvidence = selectedClaim
    ? selectedClaim.evidenceIds.map((id) => ({
        id,
        item: evidence.find((ev) => ev.id === id) ?? null,
      }))
    : [];

  return (
    <aside className="sidebar-right" aria-label="主张、证据与异议">
      <div className="panel-header">
        <h2 className="panel-title">
          <Scale size={13} aria-hidden="true" />
          主张 / 证据 / 异议
        </h2>
        <span className="badge">{claims.length} 条主张</span>
      </div>

      <div className="claims-scroll">
        {!selectedClaim ? (
          <div className="empty-state" data-testid="empty-claims-state">
            <p className="empty-state-title">暂无研究主张</p>
            <p className="empty-state-desc">
              当前项目尚未生成或录入可核查的主张、证据与异议记录。
            </p>
          </div>
        ) : (
          <>
            {claims.length > 1 && (
              <div className="edition-switcher" role="tablist" aria-label="主张列表">
                {claims.map((claim, idx) => (
                  <button
                    key={claim.id}
                    type="button"
                    role="tab"
                    aria-selected={claim.id === selectedClaim.id}
                    className="edition-pill"
                    aria-pressed={claim.id === selectedClaim.id}
                    onClick={() => onSelectClaim(claim.id)}
                  >
                    主张 {idx + 1}
                  </button>
                ))}
              </div>
            )}

            <section
              className={`claim-card ${
                selectedClaim.status === "stale" ? "stale" : ""
              }`}
              data-testid={`claim-card-${selectedClaim.id}`}
            >
              <div className="claim-header">
                <span className="claim-id">主张 {selectedClaim.id}</span>
                <span
                  className={`badge badge-${CLAIM_STATUS_META[selectedClaim.status].tone}`}
                  data-testid={`claim-status-${selectedClaim.id}`}
                >
                  {CLAIM_STATUS_META[selectedClaim.status].label}
                </span>
              </div>
              <p className="claim-text">{selectedClaim.text}</p>
            </section>

            <section aria-label="关联证据">
              <div className="section-heading">
                <span>证据回查（{linkedEvidence.length}）</span>
                <span>字面匹配 ≠ 学术核准</span>
              </div>

              <div className="evidence-list">
                {linkedEvidence.map(({ id, item }) => {
                  if (!item) {
                    return (
                      <div
                        key={id}
                        className="evidence-card missing"
                        data-testid={`evidence-card-${id}`}
                      >
                        <div className="evidence-card-top">
                          <span className="evidence-source-label">
                            证据 {id}
                          </span>
                          <span className="badge badge-stale">未找到证据</span>
                        </div>
                        <p className="evidence-detail">
                          当前快照中未包含该证据记录，无法定位。
                        </p>
                      </div>
                    );
                  }

                  const evaluation = evaluateEvidence(sources, item);
                  const isActive = activeEvidenceId === item.id;
                  const targetEdition = evaluation.source?.edition ?? item.sourceId;

                  const locateLabel = evaluation.canLocate
                    ? `回查${targetEdition}`
                    : evaluation.verdict === "stale"
                      ? `${targetEdition}定位已失效`
                      : "无法定位证据";
                  return (
                    <div
                      key={item.id}
                      className={`evidence-card ${evaluation.verdict} ${
                        isActive ? "active" : ""
                      }`}
                      data-testid={`evidence-card-${item.id}`}
                    >
                      <div className="evidence-card-top">
                        <span className="evidence-source-label">
                          {evaluation.source
                            ? `${evaluation.source.title} · ${evaluation.source.edition}`
                            : item.sourceId}
                        </span>
                        <span
                          className={`badge badge-${
                            evaluation.verdict === "matched"
                              ? "matched"
                              : "stale"
                          }`}
                          data-testid={`evidence-status-${item.id}`}
                        >
                          {evaluation.verdict === "matched" ? (
                            <CheckCircle2 size={11} aria-hidden="true" />
                          ) : (
                            <AlertTriangle size={11} aria-hidden="true" />
                          )}
                          {evaluation.shortLabel}
                        </span>
                      </div>

                      <blockquote className="evidence-quote">
                        「{item.quote}」
                      </blockquote>

                      <div className="evidence-coords">
                        码点 [{item.start}, {item.end}) · 依据稿本 v
                        {item.sourceRevision}
                        {evaluation.source
                          ? `（当前 v${evaluation.source.revision}）`
                          : ""}
                      </div>

                      <p className="evidence-detail">{evaluation.detail}</p>

                      <button
                        type="button"
                        className={`btn btn-sm ${
                          isActive && evaluation.canLocate ? "btn-primary" : ""
                        }`}
                        style={{ width: "100%" }}
                        title={locateLabel}
                        disabled={!evaluation.canLocate}
                        onClick={() => onLocateEvidence(item)}
                        data-testid={`locate-evidence-${item.id}`}
                      >
                        <Crosshair size={12} aria-hidden="true" />
                        <span className="evidence-locate-label">
                          {locateLabel}
                        </span>
                      </button>
                    </div>
                  );
                })}
              </div>
            </section>

            <section className="objection-box" aria-label="异议与待裁定">
              <h3 className="objection-title">
                <AlertTriangle size={13} aria-hidden="true" />
                异议与待裁定
              </h3>
              <p className="objection-text" data-testid="claim-objection">
                {selectedClaim.objection ?? "当前主张暂无登记异议。"}
              </p>
              {selectedClaim.reply && <p className="objection-text">回应 · {selectedClaim.reply}</p>}
              <div className="objection-foot">
                状态：{CLAIM_STATUS_META[selectedClaim.status].label} ·
                模型不代替研究者做学术裁定。
              </div>
            </section>
          </>
        )}
      </div>
    </aside>
  );
}
