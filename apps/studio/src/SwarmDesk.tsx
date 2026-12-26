import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowRight,
  Download,
  Play,
  RefreshCw,
  Send,
  Square,
} from "lucide-react";
import { act, request } from "./adapters/runtime";
import {
  cancelSwarm,
  continueSwarm,
  getSwarmStatus,
  rewriteSwarmSection,
  startSwarm,
  steerSwarm,
  streamSwarm,
  type SwarmAgentState,
  type SwarmEvent,
  type SwarmPreset,
  type SwarmRun,
} from "./adapters/swarm";
import type { Desk } from "./ResearchBar";
import "./SwarmDesk.css";

const FALLBACK_PRESETS: SwarmPreset[] = [
  {
    id: "textology_10k",
    label: "万字文本学辨析 (Textology 10K)",
    description:
      "三层版本显微 diff、原语词谱系、M03 症候阅读、M07 竞争解释与反套话审校，7 节并发深写，目标 10,000–12,500 字。",
    sections: 7,
    targetCharsPerSection: 1650,
    targetTotalChars: 11500,
    maxCalls: 45,
    maxToolTurns: 6,
    enableLexicon: true,
    enableDiffs: true,
    enableM07: true,
    enableAntiCliche: true,
  },
  {
    id: "deep_adversarial",
    label: "跨模型深度对抗",
    description: "5 节深度论证 + 独立反方挑刺 + M07 竞争解释 + 论证图。",
    sections: 5,
    targetCharsPerSection: 1250,
    targetTotalChars: 6200,
    maxCalls: 30,
    maxToolTurns: 6,
    enableLexicon: true,
    enableDiffs: true,
    enableM07: true,
    enableAntiCliche: true,
  },
  {
    id: "quick",
    label: "快速论文",
    description: "4 节并发写作，约 3,000–4,500 字，适合快速验证原典脉络。",
    sections: 4,
    targetCharsPerSection: 950,
    targetTotalChars: 3800,
    maxCalls: 20,
    maxToolTurns: 5,
    enableLexicon: false,
    enableDiffs: true,
    enableM07: false,
    enableAntiCliche: false,
  },
];

const STAGES = [
  { id: "archaeology", label: "1. 显微考古与词源" },
  { id: "debate", label: "2. 构境对抗与大纲" },
  { id: "writing", label: "3. 并发深写与统稿" },
] as const;

export function SwarmDesk({ s, home, report, navigate }: Desk) {
  const w = s.work!;
  const presets = useMemo(
    () => (home.swarmPresets?.length ? home.swarmPresets : FALLBACK_PRESETS),
    [home.swarmPresets],
  );
  const providerNames = useMemo(() => Object.keys(home.providers), [home.providers]);
  const defaultProv = w.roles?.["主研"] || providerNames[0] || "Qwen";
  const defaultModel =
    w.roleProfiles?.["主研"]?.model ||
    (defaultProv === "Qwen" ? "deepseek-v4.1-flash-1214" : "");
  const defaultCriticProv = w.roles?.["审稿"] || defaultProv;
  const defaultCriticModel =
    w.roleProfiles?.["审稿"]?.model &&
    w.roleProfiles?.["审稿"]?.model !== defaultModel
      ? w.roleProfiles["审稿"].model
      : "";

  const [preset, setPreset] = useState<string>("textology_10k");
  const [question, setQuestion] = useState(s.project.question);
  const [hypothesis, setHypothesis] = useState("");
  const [langChoice, setLangChoice] = useState<"zh" | "en" | "both">("zh");
  const [interactionMode, setInteractionMode] = useState<"autopilot" | "interactive">(
    "autopilot",
  );
  const [provider, setProvider] = useState(defaultProv);
  const [model, setModel] = useState(defaultModel);
  const [showCritic, setShowCritic] = useState(Boolean(defaultCriticModel));
  const [criticProvider, setCriticProvider] = useState(defaultCriticProv);
  const [criticModel, setCriticModel] = useState(defaultCriticModel);
  const [quickKey, setQuickKey] = useState("");
  const [keyStatus, setKeyStatus] = useState("");
  const [keyOverride, setKeyOverride] = useState<Record<string, boolean>>({});
  const activeProvMeta = home.providers[provider];
  const activeProvReady =
    activeProvMeta?.local ||
    (keyOverride[provider] ?? Boolean(activeProvMeta?.configured));

  const initialLatest = w.swarms?.length ? w.swarms[w.swarms.length - 1] : null;
  const [run, setRun] = useState<SwarmRun | null>(initialLatest ?? null);
  const [busy, setBusy] = useState(false);
  const [forkTitle, setForkTitle] = useState("");
  const hardBudget = w.budgetPolicy !== "soft";
  const cloudRun = !activeProvMeta?.local ||
    (showCritic && criticModel.trim() && !home.providers[criticProvider]?.local);
  const [steerInput, setSteerInput] = useState("");
  const [checkpointNote, setCheckpointNote] = useState("");
  const [subTab, setSubTab] = useState<"sections" | "lexicon" | "audit">("sections");
  const [rewriteTarget, setRewriteTarget] = useState<string>("");
  const [rewritePrompt, setRewritePrompt] = useState("");
  const [rewriteLang, setRewriteLang] = useState<"zh" | "en">("zh");
  const [streamError, setStreamError] = useState("");

  const streamAbort = useRef<AbortController | null>(null);
  const activeRunId = run?.id;
  const activeStatus = run?.status;

  const applyEvent = useCallback((ev: SwarmEvent) => {
    setRun((prev) => {
      if (!prev || prev.id !== ev.runId) return prev;
      const next: SwarmRun = {
        ...prev,
        agents: { ...prev.agents },
        sections: [...prev.sections],
        steerings: [...prev.steerings],
      };
      const d = ev.data;
      if (ev.type === "stage_change") {
        next.stage = String(d.stage || next.stage);
      } else if (ev.type === "agent_start") {
        const aid = String(d.agentId || "");
        next.agents[aid] = {
          id: aid,
          role: String(d.role || aid),
          status: "running",
          provider: String(d.provider || ""),
          model: String(d.model || ""),
          text: "",
          tools: [],
          retries: 0,
          chars: 0,
        };
      } else if (ev.type === "token") {
        const aid = String(d.agentId || "");
        const delta = String(d.delta || "");
        const cur: SwarmAgentState = next.agents[aid] ?? {
          id: aid,
          role: String(d.role || aid),
          status: "running",
          text: "",
          tools: [],
          retries: 0,
          chars: 0,
        };
        next.agents[aid] = {
          ...cur,
          text: (cur.text + delta).slice(-12000),
          chars: cur.chars + delta.length,
        };
      } else if (ev.type === "tool_call") {
        const aid = String(d.agentId || "");
        const cur = next.agents[aid];
        if (cur) {
          next.agents[aid] = {
            ...cur,
            tools: [
              ...cur.tools,
              { name: String(d.name || ""), args: d.args as Record<string, unknown>, ok: null, summary: "" },
            ].slice(-24),
          };
        }
      } else if (ev.type === "tool_result") {
        const aid = String(d.agentId || "");
        const cur = next.agents[aid];
        if (cur) {
          const tools = [...cur.tools];
          for (let i = tools.length - 1; i >= 0; i--) {
            if (tools[i]!.name === d.name && tools[i]!.ok === null) {
              tools[i] = {
                ...tools[i]!,
                ok: Boolean(d.ok),
                summary: String(d.summary || ""),
              };
              break;
            }
          }
          next.agents[aid] = { ...cur, tools };
        }
      } else if (ev.type === "retry") {
        const aid = String(d.agentId || "");
        const cur = next.agents[aid];
        if (cur) {
          next.agents[aid] = { ...cur, status: "retrying", retries: cur.retries + 1 };
        }
      } else if (ev.type === "fallback") {
        const aid = String(d.agentId || "");
        const cur = next.agents[aid];
        if (cur) {
          next.agents[aid] = {
            ...cur,
            usedFallback: true,
            provider: String(d.toProvider || cur.provider || ""),
            model: String(d.toModel || cur.model || ""),
          };
        }
      } else if (ev.type === "agent_done") {
        const aid = String(d.agentId || "");
        const cur = next.agents[aid];
        if (cur) {
          next.agents[aid] = {
            ...cur,
            status: d.ok ? "done" : d.error === "cancelled" ? "cancelled" : "failed",
            chars: Number(d.chars ?? cur.chars),
            error: d.error ? String(d.error) : null,
          };
        }
      } else if (ev.type === "steering") {
        next.steerings.push({
          id: String(d.id || Date.now()),
          message: String(d.message || ""),
          stage: String(d.stage || next.stage),
          time: Number(d.time || Math.floor(Date.now() / 1000)),
        });
      } else if (ev.type === "awaiting_continue") {
        if (d.run) return d.run as SwarmRun;
        next.status = "awaiting_continue";
        next.awaitingStage = String(d.nextStage || "");
      } else if (ev.type === "resumed") {
        next.status = "running";
        next.awaitingStage = null;
      } else if (ev.type === "section_done") {
        next.totalChars = Number(d.totalChars ?? next.totalChars);
        const sid = String(d.sectionId || "");
        const lang = String(d.lang || "zh");
        next.sections = next.sections.map((sec) =>
          sec.id === sid
            ? {
                ...sec,
                status: "done",
                chars: { ...sec.chars, [lang]: Number(d.chars ?? 0) },
                citationReport: {
                  ...sec.citationReport,
                  [lang]: (d.citations as Record<string, unknown>) || {},
                },
              }
            : sec,
        );
      } else if (ev.type === "run_done" && d.run) {
        return d.run as SwarmRun;
      } else if (ev.type === "cancelled") {
        next.status = "cancelled";
      } else if (ev.type === "run_error") {
        next.status = "failed";
        next.error = String(d.error || "蜂群异常终止");
      }
      return next;
    });
  }, []);

  useEffect(() => {
    if (
      !activeRunId ||
      (activeStatus !== "running" && activeStatus !== "awaiting_continue")
    ) {
      return;
    }
    const ctrl = new AbortController();
    streamAbort.current?.abort();
    streamAbort.current = ctrl;
    setStreamError("");

    void streamSwarm(activeRunId, applyEvent, ctrl.signal).catch((err) => {
      if (ctrl.signal.aborted) return;
      setStreamError(String(err));
    });

    // Periodic status reconciliation for counters persisted by checkpoints.
    const timer = window.setInterval(() => {
      void getSwarmStatus(s, activeRunId)
        .then((res) => {
          if (res.run?.id) setRun(res.run);
        })
        .catch(() => {
          // Keep streaming state visible on transient read errors.
        });
    }, 6000);

    return () => {
      ctrl.abort();
      window.clearInterval(timer);
    };
  }, [activeRunId, activeStatus, applyEvent, s]);

  async function handleStart() {
    if (!model.trim()) {
      report("请先填写主力模型 ID（例如 deepseek-v4.1-flash-1214）");
      return;
    }
    setBusy(true);
    report("");
    try {
      const languages = langChoice === "both" ? ["zh", "en"] : [langChoice];
      const res = await startSwarm(s, {
        preset,
        question,
        hypothesis,
        languages,
        interactionMode,
        provider,
        model: model.trim(),
        criticProvider: showCritic && criticModel.trim() ? criticProvider : undefined,
        criticModel: showCritic && criticModel.trim() ? criticModel.trim() : undefined,
      });
      setRun(res.run);
      setForkTitle("");
      setSubTab("sections");
    } catch (err) {
      report(String(err));
    } finally {
      setBusy(false);
    }
  }

  async function handleSteer() {
    if (!run || !steerInput.trim()) return;
    try {
      const res = await steerSwarm(s, run.id, steerInput.trim());
      setRun(res.run);
      setSteerInput("");
    } catch (err) {
      report(String(err));
    }
  }

  async function handleContinue() {
    if (!run) return;
    setBusy(true);
    try {
      const res = await continueSwarm(s, run.id, checkpointNote.trim());
      setRun(res.run);
      setCheckpointNote("");
    } catch (err) {
      report(String(err));
    } finally {
      setBusy(false);
    }
  }

  async function handleCancel() {
    if (!run) return;
    try {
      const res = await cancelSwarm(s, run.id);
      setRun(res.run);
    } catch (err) {
      report(String(err));
    }
  }

  async function handleRewrite(sectionId: string, lang: "zh" | "en") {
    if (!rewritePrompt.trim()) {
      report("请输入本节的重写或深挖指令");
      return;
    }
    setBusy(true);
    report("");
    try {
      const res = await rewriteSwarmSection(s, sectionId, lang, rewritePrompt.trim());
      setRewriteTarget("");
      setRewritePrompt("");
      const latest = res.snapshot.work?.swarms?.find((x) => x.id === run?.id);
      if (latest) setRun(latest);
      else if (run) {
        setRun({
          ...run,
          sections: run.sections.map((sec) =>
            sec.id === sectionId
              ? { ...sec, chars: { ...sec.chars, [lang]: res.chars } }
              : sec,
          ),
        });
      }
    } catch (err) {
      report(String(err));
    } finally {
      setBusy(false);
    }
  }

  async function saveCandidate() {
    if (!run?.candidate) return;
    setBusy(true);
    try {
      const latest = await request<typeof s>("load", { id: s.project.id });
      const project = await act<{ title: string }>(latest, "swarmFork", { runId: run.id });
      setForkTitle(project.title);
    } catch (err) {
      report(String(err));
    } finally {
      setBusy(false);
    }
  }

  async function handleExport(format: "md" | "docx", lang: "zh" | "en") {
    try {
      const blob = await act<Blob>(s, "export", { format, lang });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `Scriptorium-Swarm-${s.project.id}-${lang}.${format}`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 30000);
    } catch (err) {
      report(String(err));
    }
  }

  const isRunning = run?.status === "running" || run?.status === "awaiting_continue";
  const agentList = Object.values(run?.agents || {});
  const stageIdx =
    run?.stage === "done"
      ? 3
      : STAGES.findIndex((st) => st.id === run?.stage);

  return (
    <div className="sw-desk">
      <div className="rt-intro">
        <div>
          <h3 className="rt-section-title">并发研究蜂群（Swarm）</h3>
          <p className="rt-section-desc">
            一键跑通「显微考古 → 构境对抗 → 并发分节深写」，实时流式输出并支持随时插话纠偏；所有引文保持原典锚点核验，成稿留待人工审改。
          </p>
        </div>
        <span className={`badge ${run?.status === "completed" ? "badge-matched" : isRunning ? "badge-warning" : "badge-pending"}`}>
          {run ? `${run.status}` : "待启动"}
        </span>
      </div>

      {/* Launch Panel */}
      <section className="sw-launch" aria-label="蜂群启动配置">
        <p className="rt-section-desc">
          {hardBudget
            ? "硬预算只允许本机模型。云端调用请在「模型与费用」中逐次预留金额。"
            : "软预算记录实际用量，云端调用可能产生费用。"}
          {w.paper?.chapters.length || w.drafts.zh || w.drafts.en
            ? " 本次结果将保存为候选稿，原稿和审稿记录保留。"
            : ""}
        </p>
        <div className="sw-preset-row">
          {presets.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`sw-preset-btn ${preset === item.id ? "is-active" : ""}`}
              onClick={() => setPreset(item.id)}
              disabled={isRunning}
            >
              <strong>{item.label}</strong>
              <small>{item.description}</small>
            </button>
          ))}
        </div>

        <label className="sw-field">
          研究问题
          <textarea
            rows={2}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="例如：《关于费尔巴哈的提纲》1845 手稿与 1888 恩格斯刊本的实践概念文本学辨析"
          />
        </label>

        <label className="sw-field">
          核心文本学假说（可选，用于给蜂群一个锐利切口）
          <input
            value={hypothesis}
            onChange={(e) => setHypothesis(e.target.value)}
            placeholder="例如：1888年改写并非纯编辑润色，而是将实践本体论维度收窄为显性政治革命语义"
          />
        </label>

        <div className="sw-grid-3">
          <label className="sw-field">
            主力供应商
            <select value={provider} onChange={(e) => setProvider(e.target.value)}>
              {providerNames.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <label className="sw-field">
            主力模型 ID（单模型一键全包）
            <input
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder="deepseek-v4.1-flash-1214"
            />
          </label>
          <label className="sw-field">
            推进与输出语言
            <div className="rt-row" style={{ gap: 6 }}>
              <select
                aria-label="输出语言"
                value={langChoice}
                onChange={(e) => setLangChoice(e.target.value as "zh" | "en" | "both")}
              >
                <option value="zh">中文全文</option>
                <option value="en">英文全文</option>
                <option value="both">中英双语</option>
              </select>
              <select
                aria-label="交互模式"
                value={interactionMode}
                onChange={(e) =>
                  setInteractionMode(e.target.value as "autopilot" | "interactive")
                }
              >
                <option value="autopilot">一路跑到底</option>
                <option value="interactive">阶段交互推进</option>
              </select>
            </div>
          </label>
        </div>

        <div className="rt-row" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
          <label className="rt-row" style={{ fontSize: 12, gap: 6, cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={showCritic}
              onChange={(e) => setShowCritic(e.target.checked)}
            />
            单独指定跨模型反方审稿人（Anti-Cliche Critic）
          </label>
          <div className="rt-row" style={{ gap: 8 }}>
            {isRunning ? (
              <button type="button" className="btn" onClick={() => void handleCancel()}>
                <Square size={14} aria-hidden="true" />
                终止蜂群
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-primary"
                disabled={busy || !s.sources.length || (hardBudget && Boolean(cloudRun))}
                onClick={() => void handleStart()}
              >
                <Play size={14} aria-hidden="true" />
                启动蜂群
              </button>
            )}
          </div>
        </div>

        {showCritic && (
          <div className="sw-grid">
            <label className="sw-field">
              反方供应商
              <select
                value={criticProvider}
                onChange={(e) => setCriticProvider(e.target.value)}
              >
                {providerNames.map((name) => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <label className="sw-field">
              反方模型 ID
              <input
                value={criticModel}
                onChange={(e) => setCriticModel(e.target.value)}
                placeholder="glm-5.4 或 qwen3.8-flash"
              />
            </label>
          </div>
        )}

        {activeProvMeta && !activeProvMeta.local && (
          <details className="rt-disclosure" open={!activeProvReady}>
            <summary>
              本机密钥：{activeProvMeta.env}（{activeProvReady ? "已就绪" : "未配置"}）
              {keyStatus ? ` · ${keyStatus}` : ""}
            </summary>
            <div className="rt-row" style={{ gap: 8, marginTop: 6 }}>
              <input
                type="password"
                className="rt-flex"
                autoComplete="off"
                aria-label="供应商 API Key"
                placeholder="粘贴 API Key（仅存本机 .env.local，不进项目或导出）"
                value={quickKey}
                onChange={(e) => setQuickKey(e.target.value)}
              />
              <button
                type="button"
                className="btn"
                disabled={!quickKey.trim()}
                onClick={async () => {
                  try {
                    const res = await request<{ configured: boolean; env: string }>(
                      "saveApiKey",
                      { data: { provider, apiKey: quickKey.trim() } },
                    );
                    setKeyOverride((prev) => ({ ...prev, [provider]: res.configured }));
                    setQuickKey("");
                    setKeyStatus(`已保存 ${res.env}`);
                  } catch (err) {
                    report(String(err));
                  }
                }}
              >
                保存密钥
              </button>
            </div>
          </details>
        )}
      </section>

      {/* Active / Latest Run Board */}
      {run && (
        <>
          <div className="sw-stage-bar" role="status" aria-live="polite">
            {STAGES.map((st, idx) => (
              <div
                key={st.id}
                className={`sw-stage-pill ${
                  idx < stageIdx || run.status === "completed"
                    ? "is-done"
                    : idx === stageIdx
                      ? "is-active"
                      : ""
                }`}
              >
                <span>{st.label}</span>
                <span className="mono">
                  {idx < stageIdx || run.status === "completed"
                    ? "DONE"
                    : idx === stageIdx && isRunning
                      ? "LIVE"
                      : "—"}
                </span>
              </div>
            ))}
          </div>

          <div className="sw-telemetry mono">
            <span>字数：{run.totalChars} / {run.targetTotalChars}</span>
            <span>原典锚点：{run.evidenceCount}</span>
            <span>术语谱系：{run.lexiconCount}</span>
            <span>调用：{run.callCount}/{run.maxCalls}</span>
            <span>Tokens：{run.inputTokens} in / {run.outputTokens} out</span>
            {run.usageUnknownCount > 0 && (
              <span>未知用量：{run.usageUnknownCount}</span>
            )}
            {streamError && <span style={{ color: "var(--color-danger)" }}>{streamError}</span>}
          </div>

          {run.status === "awaiting_continue" && (
            <div className="sw-checkpoint">
              <strong>
                阶段已完成，等待你确认推进下一阶段（{run.awaitingStage || "next"}）
              </strong>
              <p className="rt-section-desc" style={{ margin: 0 }}>
                你可以先查看下方已流式生成的异文/术语/大纲结果；如要调整方向，可在下方输入纠偏说明。
              </p>
              <div className="rt-row" style={{ gap: 8 }}>
                <input
                  style={{ flex: 1 }}
                  value={checkpointNote}
                  onChange={(e) => setCheckpointNote(e.target.value)}
                  placeholder="可选：给下一阶段补充一句方向调整指令……"
                />
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={busy}
                  onClick={() => void handleContinue()}
                >
                  继续推进下一阶段 <ArrowRight size={14} aria-hidden="true" />
                </button>
              </div>
            </div>
          )}

          {agentList.length > 0 && (
            <div className="sw-agents">
              {agentList.map((ag) => (
                <article key={ag.id} className="sw-agent-card">
                  <div className="sw-agent-head">
                    <strong>{ag.role}</strong>
                    <span className="badge badge-pending">
                      {ag.status}
                      {ag.retries > 0 ? ` · retry ${ag.retries}` : ""}
                      {ag.usedFallback ? " · fallback" : ""}
                    </span>
                  </div>
                  <div className="sd-meta-line mono">
                    {ag.provider}/{ag.model} · {ag.chars} chars
                  </div>
                  {ag.tools.length > 0 && (
                    <div className="sw-agent-tools">
                      {ag.tools.slice(-6).map((t, i) => (
                        <span
                          key={`${ag.id}-t-${i}`}
                          className={`sw-tool-pill ${t.ok ? "is-ok" : ""}`}
                          title={t.summary || ""}
                        >
                          {t.name}
                          {t.summary ? ` · ${t.summary.slice(0, 28)}` : ""}
                        </span>
                      ))}
                    </div>
                  )}
                  <pre className="sw-agent-stream">
                    {ag.text || (ag.status === "running" ? "正在流式思考与调用工具…" : ag.error || "（无输出）")}
                  </pre>
                </article>
              ))}
            </div>
          )}

          {/* Persistent Live Steering Bar */}
          {isRunning && (
            <form
              className="sw-steer-bar"
              onSubmit={(e) => {
                e.preventDefault();
                void handleSteer();
              }}
            >
              <input
                aria-label="实时插话纠偏指令"
                value={steerInput}
                onChange={(e) => setSteerInput(e.target.value)}
                placeholder="随时插话纠偏：例如“第 3 节重点拉开 umwälzende 与直观唯物主义的对比”"
              />
              <button type="submit" className="btn btn-primary" disabled={!steerInput.trim()}>
                <Send size={13} aria-hidden="true" />
                插话纠偏
              </button>
            </form>
          )}

          {run.steerings.length > 0 && (
            <div className="sd-meta-line">
              已注入纠偏：{run.steerings.map((x) => `「${x.message}」`).join("；")}
            </div>
          )}

          {run.error && (
            <div role="alert" className="rt-error">
              蜂群运行异常：{run.error}
            </div>
          )}

          {/* Post-Hoc Results & Section Rewrite Panel */}
          <div className="sw-subtabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={subTab === "sections"}
              className={`btn ${subTab === "sections" ? "btn-primary" : "btn-ghost"}`}
              onClick={() => setSubTab("sections")}
            >
              成稿与单节重写 ({run.sections.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={subTab === "lexicon"}
              className={`btn ${subTab === "lexicon" ? "btn-primary" : "btn-ghost"}`}
              onClick={() => setSubTab("lexicon")}
            >
              异文与术语谱系 ({w.lexicon?.length ?? 0})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={subTab === "audit"}
              className={`btn ${subTab === "audit" ? "btn-primary" : "btn-ghost"}`}
              onClick={() => setSubTab("audit")}
            >
              对抗与证据体检
            </button>
          </div>

          {subTab === "sections" && (
            <div className="sw-section-list">
              {run.candidate && (
                <section className="rt-card rt-stack">
                  <h4>候选稿 · {run.candidate.title}</h4>
                  {run.languages.map((lang) => (
                    <details key={lang} className="rt-disclosure">
                      <summary>对照{lang === "zh" ? "中文" : "英文"}稿件</summary>
                      <strong>原稿</strong>
                      <pre className="sw-agent-stream">{w.drafts[lang] || "尚无原稿"}</pre>
                      <strong>本次候选稿</strong>
                      <pre className="sw-agent-stream">{run.candidate?.drafts[lang]}</pre>
                    </details>
                  ))}
                  {forkTitle ? (
                    <p role="status">已保存为「{forkTitle}」，可从项目列表打开。</p>
                  ) : (
                    <button type="button" className="btn" disabled={busy} onClick={() => void saveCandidate()}>
                      候选稿另存为新项目
                    </button>
                  )}
                </section>
              )}
              {run.status === "completed" && !run.candidate && (
                <div className="rt-row" style={{ flexWrap: "wrap", gap: 8 }}>
                  {run.languages.map((l) => (
                    <span key={l} className="rt-row" style={{ gap: 6 }}>
                      <button
                        type="button"
                        className="btn"
                        onClick={() => void handleExport("md", l)}
                      >
                        <Download size={13} aria-hidden="true" />
                        导出 {l === "zh" ? "中文" : "英文"} MD
                      </button>
                      <button
                        type="button"
                        className="btn"
                        onClick={() => void handleExport("docx", l)}
                      >
                        <Download size={13} aria-hidden="true" />
                        导出 {l === "zh" ? "中文" : "英文"} DOCX
                      </button>
                    </span>
                  ))}
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => navigate("manuscript")}
                  >
                    进入文稿审改台 <ArrowRight size={13} aria-hidden="true" />
                  </button>
                </div>
              )}

              {run.sections.map((sec) => (
                <div key={sec.id} className="sw-section-card">
                  <div className="sw-agent-head">
                    <strong>{sec.title}</strong>
                    <span className="mono sd-meta-line">
                      {sec.status} ·{" "}
                      {Object.entries(sec.chars || {})
                        .map(([l, n]) => `${l}:${n}`)
                        .join(" / ") || "待写"}
                    </span>
                  </div>
                  <div className="sd-meta-line">{sec.goal}</div>
                  {rewriteTarget === sec.id ? (
                    <div className="rt-row" style={{ gap: 6 }}>
                      <select aria-label="重写语种" value={rewriteLang}
                        onChange={(event) => setRewriteLang(event.target.value as "zh" | "en")}>
                        {run.languages.map((lang) => (
                          <option key={lang} value={lang}>{lang === "zh" ? "中文" : "英文"}</option>
                        ))}
                      </select>
                      <input
                        style={{ flex: 1 }}
                        value={rewritePrompt}
                        onChange={(e) => setRewritePrompt(e.target.value)}
                        placeholder="输入本节修改/深挖指令……"
                      />
                      <button
                        type="button"
                        className="btn btn-primary"
                        disabled={busy}
                        onClick={() =>
                          void handleRewrite(sec.id, rewriteLang)
                        }
                      >
                        确认重写
                      </button>
                      <button
                        type="button"
                        className="btn"
                        onClick={() => setRewriteTarget("")}
                      >
                        取消
                      </button>
                    </div>
                  ) : (
                    run.status === "completed" && !run.candidate && (
                      <div>
                        <button
                          type="button"
                          className="btn btn-ghost"
                          onClick={() => {
                            setRewriteLang(run.languages[0] || "zh");
                            setRewriteTarget(sec.id);
                            setRewritePrompt("");
                          }}
                        >
                          <RefreshCw size={12} aria-hidden="true" />
                          局部重写 / 深挖本节
                        </button>
                      </div>
                    )
                  )}
                </div>
              ))}
            </div>
          )}

          {subTab === "lexicon" && (
            <div className="rt-stack">
              {(w.lexicon?.length ?? 0) > 0 && (
                <table className="sw-lex-table">
                  <thead>
                    <tr>
                      <th>原语词</th>
                      <th>异文变体</th>
                      <th>约定译法（中/英）</th>
                      <th>语义说明</th>
                    </tr>
                  </thead>
                  <tbody>
                    {w.lexicon!.map((entry) => (
                      <tr key={entry.id}>
                        <td className="mono">{entry.term}</td>
                        <td>{entry.variants.join(" / ")}</td>
                        <td>
                          {entry.preferredZh} / {entry.preferredEn}
                        </td>
                        <td>{entry.note}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              {run.diffs.map((df, i) => (
                <div key={`diff-${i}`} className="sw-section-card">
                  <div className="sd-meta-line mono">
                    {df.editionA} vs {df.editionB} · query={df.query} · sim={df.similarity}
                  </div>
                  <pre className="sw-diff-pre">{df.inlineDiff}</pre>
                </div>
              ))}
            </div>
          )}

          {subTab === "audit" && (
            <div className="rt-stack">
              <div className="sw-section-card">
                <strong>构境与症候笔记</strong>
                <pre className="sw-agent-stream">{run.notes?.symptomatic || "（尚无）"}</pre>
              </div>
              <div className="sw-section-card">
                <strong>跨模型反套话审稿意见</strong>
                <pre className="sw-agent-stream">{run.notes?.critic || "（尚无）"}</pre>
              </div>
              <div className="rt-row" style={{ gap: 8 }}>
                <button
                  type="button"
                  className="btn"
                  onClick={() => navigate("arguments")}
                >
                  查看支持判定与 M07 研读卡
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={() => navigate("discussion")}
                >
                  查看辩论记录
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
