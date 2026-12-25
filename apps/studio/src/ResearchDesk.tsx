import { useEffect, useRef, useState } from "react";
import { ArrowRight, BookText, NotebookPen, Sigma } from "lucide-react";
import { act, request } from "./adapters/runtime";
import { ChapterDesk } from "./ChapterDesk";
import { Choose, type Desk } from "./ResearchBar";

export function Manuscript({
  s,
  home,
  save,
  report,
  navigate,
  confirmAction,
}: Desk) {
  const w = s.work!;
  const [lang, language] = useState<"zh" | "en">("zh");
  const [citeStyle, setCiteStyle] = useState<
    "default" | "gbt7714" | "chicago-note" | "apa"
  >("default");
  const [drafts, set] = useState(w.drafts);
  const [titles, setTitles] = useState(w.titles);
  const prevServerRef = useRef({ drafts: w.drafts, titles: w.titles });
  useEffect(() => {
    const prev = prevServerRef.current;
    set((cur) => ({
      zh: cur.zh === prev.drafts.zh ? w.drafts.zh : cur.zh,
      en: cur.en === prev.drafts.en ? w.drafts.en : cur.en,
    }));
    setTitles((cur) => ({
      zh: cur.zh === prev.titles.zh ? w.titles.zh : cur.zh,
      en: cur.en === prev.titles.en ? w.titles.en : cur.en,
    }));
    prevServerRef.current = { drafts: w.drafts, titles: w.titles };
  }, [w.drafts, w.titles]);
  const [loading, wait] = useState(false);
  const editor = useRef<HTMLTextAreaElement>(null);
  const dirty =
    drafts[lang] !== w.drafts[lang] || titles[lang] !== w.titles[lang];
  useEffect(() => {
    if (!dirty) return;
    const guard = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", guard);
    return () => window.removeEventListener("beforeunload", guard);
  }, [dirty]);
  function write(text: string) {
    set({ ...drafts, [lang]: text });
  }
  function insert(text: string) {
    const el = editor.current!;
    const start = el.selectionStart;
    write(
      drafts[lang].slice(0, start) + text + drafts[lang].slice(el.selectionEnd),
    );
    requestAnimationFrame(() => {
      el.focus();
      el.setSelectionRange(start + text.length, start + text.length);
    });
  }
  async function download(format: string) {
    wait(true);
    report("");
    try {
      const blob = await act<Blob>(s, "export", {
        format,
        lang,
        style: citeStyle,
      });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      const ext =
        (
          {
            figure: "json",
            summary: "zip",
            vault: "zip",
            csl: "json",
            bibtex: "bib",
            ris: "ris",
            mdZip: "zip",
            texZip: "zip",
            typZip: "zip",
          } as Record<string, string>
        )[format] ?? format;
      a.download =
        "Scriptorium-" +
        s.project.id +
        "-r" +
        s.run.revision +
        "-" +
        lang +
        "-" +
        format +
        "." +
        ext;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 30000);
    } catch (e) {
      report(String(e));
    } finally {
      wait(false);
    }
  }
  const [reviewer, name] = useState("");
  const matched = s.evidence.filter((e) => e.status === "matched");
  const claims = s.claims.filter((c) => c.status !== "stale");
  const required = [...new Set(claims.flatMap((c) => c.evidenceIds))];
  const cited = new Set(
    Array.from(drafts[lang].matchAll(/\[\[([a-f0-9]{16})\]\]/g), (m) => m[1]!),
  );
  const missing = required.filter((id) => !cited.has(id));
  const extra = [...cited].filter((id) => !required.includes(id));
  const bibConflicts = Object.keys(w.bibConflicts).length;
  const pendingNotes = w.noteProposals.filter((p) => p.status === "pending").length;
  const verifiedProofs = w.proofs.filter((p) => p.status === "verified").length;

  function outline() {
    const en = lang === "en";
    const lines = [
      en ? "## Research question" : "## 研究问题",
      s.project.question,
      en ? "## Method" : "## 研究方法",
      w.method,
    ];
    claims.forEach((c, i) => {
      lines.push(
        (en ? "## Argument " : "## 论证 ") + (i + 1),
        c.text + c.evidenceIds.map((id) => "[[" + id + "]]").join(""),
        (en ? "Objection — " : "异议　") +
          (c.objection || (en ? "Pending" : "待补充")),
        (en ? "Response — " : "回应　") +
          (c.reply || (en ? "Pending" : "待补充")),
      );
    });
    lines.push(en ? "## Conclusions and limitations" : "## 结论与局限");
    insert("\n\n" + lines.join("\n\n") + "\n");
  }
  return (
    <div className="rt-stack">
      <div className="rt-intro">
        <div>
          <h3 className="rt-section-title">独立文稿与出版</h3>
          <p className="rt-section-desc">
            分别撰写中英文独立文稿，按首次出现顺序自动生成脚注编号与多格式排版工程。
          </p>
        </div>
        <span
          className={`badge ${
            dirty
              ? "badge-warning"
              : w.approved
                ? "badge-matched"
                : "badge-pending"
          }`}
        >
          {dirty
            ? "尚未保存"
            : w.approved
              ? "已由 " + w.approved.name + " 批准"
              : "未审草稿"}
        </span>
      </div>

      <div className="rt-link-strip" aria-label="关联模块">
        <button
          type="button"
          className="rt-link-card"
          onClick={() => navigate("bibliography")}
        >
          <BookText size={15} aria-hidden="true" />
          <div className="rt-link-copy">
            <strong>书目管理</strong>
            <small className="mono">
              {w.bibliography.length} 条
              {bibConflicts > 0 ? ` · ${bibConflicts} 冲突` : ""}
            </small>
          </div>
          <ArrowRight size={14} aria-hidden="true" />
        </button>
        <button
          type="button"
          className="rt-link-card"
          onClick={() => navigate("notes")}
        >
          <NotebookPen size={15} aria-hidden="true" />
          <div className="rt-link-copy">
            <strong>Obsidian 笔记</strong>
            <small className="mono">
              {pendingNotes > 0
                ? `${pendingNotes} 条待审`
                : `${Object.keys(w.annotations).length} 条批注`}
            </small>
          </div>
          <ArrowRight size={14} aria-hidden="true" />
        </button>
        <button
          type="button"
          className="rt-link-card"
          onClick={() => navigate("formal")}
        >
          <Sigma size={15} aria-hidden="true" />
          <div className="rt-link-copy">
            <strong>形式化推理（实验）</strong>
            <small className="mono">
              {w.proofs.length} 条 · 已证明 {verifiedProofs}
            </small>
          </div>
          <ArrowRight size={14} aria-hidden="true" />
        </button>
      </div>

      <ChapterDesk
        s={s}
        home={home}
        save={save}
        report={report}
        navigate={navigate}
        confirmAction={confirmAction}
      />

      <section className="rt-card rt-stack">
        <div className="rt-row">
          {(["zh", "en"] as const).map((l) => (
            <button
              className={"btn " + (lang === l ? "btn-primary" : "")}
              key={l}
              disabled={dirty && lang !== l}
              onClick={() => language(l)}
            >
              {l === "zh" ? "中文" : "English"}
            </button>
          ))}
          <span className="rt-spacer" />
          <button
            className="btn"
            disabled={!claims.length}
            onClick={outline}
          >
            插入论证提纲
          </button>
          <button
            className="btn btn-primary"
            disabled={!dirty}
            onClick={() =>
              void save("draft", {
                lang,
                text: drafts[lang],
                title: titles[lang],
              })
            }
          >
            保存文稿
          </button>
        </div>

        <input
          aria-label="独立稿件标题"
          maxLength={200}
          value={titles[lang]}
          onChange={(e) => setTitles({ ...titles, [lang]: e.target.value })}
          placeholder={
            lang === "zh"
              ? "中文标题 · 留空沿用项目名"
              : "English title · defaults to project name"
          }
        />
        <small className="mono">
          保留论证原语种。引文覆盖 {required.length - missing.length} /{" "}
          {required.length} · 未关联标记 {extra.length}
        </small>
        <textarea
          className="rt-paper"
          data-unsaved={dirty}
          ref={editor}
          lang={lang}
          value={drafts[lang]}
          onChange={(e) => write(e.target.value)}
          placeholder={
            lang === "zh"
              ? "撰写中文正文。使用下方按钮插入证据编号。"
              : "Write your English manuscript here."
          }
        />
        <div className="rt-row">
          <small>插入出处</small>
          {matched.map((e, i) => (
            <button
              className="btn btn-sm"
              key={e.id}
              title={e.quote}
              onClick={() => insert("[[" + e.id + "]]")}
            >
              {missing.includes(e.id) ? "待引 " : ""}[{i + 1}]{" "}
              {s.sources.find((x) => x.id === e.sourceId)?.edition} · 行 {e.line}
            </button>
          ))}
          {w.figures
            .filter((f) => f.status !== "stale")
            .map((f) => (
              <button
                key={f.id}
                className="btn btn-sm"
                onClick={() => insert("{{fig:" + f.id + "}}")}
              >
                插图 · {f.caption}
              </button>
            ))}
          {w.discussion
            .filter((m) => m.role === (lang === "zh" ? "中文写作" : "英文写作"))
            .slice(-1)
            .map((m) => (
              <button
                className="btn btn-sm"
                key={m.time}
                onClick={() => insert(m.text)}
              >
                插入最近写作建议
              </button>
            ))}
        </div>
        <small>
          保留双括号引文标记。导出按首次出现顺序编号，修改正文后需重新审查。私有档案包含原文与研究记录，请勿直接公开。
        </small>
      </section>

      <section className="rt-card rt-stack">
        <div className="rt-card-head">
          <h4>导出与交换</h4>
          <div className="rt-row">
            <span
              className={`badge ${w.approved ? "badge-matched" : "badge-warning"}`}
            >
              {w.approved ? "已批准定稿导出" : "未审草稿导出"}
            </span>
            <select
              aria-label="引文格式"
              value={citeStyle}
              onChange={(e) =>
                setCiteStyle(
                  e.target.value as "default" | "gbt7714" | "chicago-note" | "apa",
                )
              }
            >
              <option value="default">默认核验格式</option>
              <option value="gbt7714">GB/T 7714-2015</option>
              <option value="chicago-note">Chicago Note</option>
              <option value="apa">APA</option>
            </select>
          </div>
        </div>
        <small>
          批准前仍可正常导出草稿（标记为「未审草稿」/「DRAFT」）。正式定稿导出需完成证据支持判定、反证处理、四项人工审查与版本批准。
        </small>
        <div className="rt-row">
          {["md", "docx", "pdf", "tex", "typ"].map((f) => (
            <button
              className="btn"
              disabled={dirty || loading || !drafts[lang].trim()}
              key={f}
              onClick={() =>
                void download(
                  f === "tex" ||
                    (!["docx", "pdf"].includes(f) &&
                      drafts[lang].includes("{{fig:"))
                    ? f + "Zip"
                    : f,
                )
              }
            >
              {f === "tex"
                ? "LaTeX 工程 ZIP"
                : !["docx", "pdf"].includes(f) && drafts[lang].includes("{{fig:")
                  ? f.toUpperCase() + " + 图片 ZIP"
                  : f.toUpperCase()}
            </button>
          ))}
        </div>
        <div className="rt-row">
          {(
            [
              ["svg", "证据图 SVG"],
              ["figure", "图形数据"],
              ["csl", "Zotero CSL-JSON"],
              ["bibtex", "BibTeX (.bib)"],
              ["ris", "RIS (.ris)"],
              ["vault", "Obsidian 私有笔记"],
              ["graphml", "证据网络 GraphML"],
              ["zip", "私有档案 ZIP"],
              ["summary", "脱敏清单"],
            ] as const
          ).map(([f, label]) => (
            <button
              className="btn btn-sm"
              key={f}
              disabled={dirty || loading}
              onClick={() => void download(f)}
            >
              {label}
            </button>
          ))}
        </div>
      </section>

      <section className="rt-card rt-stack">
        <div className="rt-card-head">
          <h4>人工审查与本地定稿</h4>
          <span className="badge mono">
            {Object.keys(w.reviews).length} / 4 项通过
          </span>
        </div>
        <div className="rt-row">
          {["文献", "方法", "论证", "语言"].map((area) => (
            <span
              key={area}
              className={`badge ${w.reviews[area] ? "badge-matched" : ""}`}
              title={w.reviews[area]?.note}
            >
              {area} · {w.reviews[area]?.name ?? "待审"}
            </span>
          ))}
        </div>
        <input
          value={reviewer}
          onChange={(e) => name(e.target.value)}
          placeholder="审查人姓名"
        />
        <form
          className="rt-row"
          onSubmit={async (e) => {
            e.preventDefault();
            const f = e.currentTarget;
            if (
              await save("review", {
                name: reviewer,
                ...Object.fromEntries(new FormData(f)),
              })
            )
              f.reset();
          }}
        >
          <select name="area">
            {["文献", "方法", "论证", "语言"].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
          <input
            className="rt-flex"
            name="note"
            required
            placeholder="核对依据、范围与结论"
          />
          {!!w.support?.issues.length && <p className="rt-alert-card">
            证据支持判定尚有 {w.support.issues.length} 项待处理。请先到「证据与论证」复核。
          </p>}
          {!!w.openChallengeIds?.length && (
            <p role="status">有 {w.openChallengeIds.length} 条未回应的质疑。请先在结构化研讨中逐条回应，再复核主张并重审。</p>
          )}
          <button className="btn" disabled={dirty || !reviewer.trim()}>
            记录通过
          </button>
        </form>
        <div className="rt-row">
          <button
            className="btn btn-primary"
            disabled={
              dirty ||
              !!w.approved ||
              !!w.openChallengeIds?.length ||
              !!w.support?.issues.length ||
              Object.keys(w.reviews).length !== 4 ||
              !reviewer.trim()
            }
            onClick={async () => {
              const ok = await confirmAction({
                title: "批准当前本地定稿？",
                message:
                  "请确认已人工核实中英文文稿、引文锚点、书目绑定与未决争议处理。批准记录仅写入本地项目，不会向外发布。",
                confirmLabel: "批准定稿",
                tone: "primary",
              });
              if (ok) void save("approve", { name: reviewer });
            }}
          >
            批准本地定稿
          </button>
          <small>只写入项目，不向外发布。</small>
        </div>
      </section>
    </div>
  );
}

export function ModelDesk({ s, home, save, report }: Desk) {
  const w = s.work!;
  const [role, pickRole] = useState("主研");
  const [provider, pickProvider] = useState(w.roles[role] ?? "Ollama");
  const [model, setModel] = useState(w.roleProfiles[role]?.model ?? "");
  const [port, setPort] = useState(
    new URL(w.roleProfiles[role]?.url ?? home.providers[provider]!.url).port,
  );
  const [probe, setProbe] = useState(false);
  const [refs, choose] = useState<string[]>([]);
  const [preview, setPreview] = useState("");
  const [contextMeta, setContextMeta] = useState<{
    cacheKey: string;
    tokenEstimate: number;
    maxTokens: number;
    omitted: { layer: string; index: number; reason: string }[];
    methodCheck: {
      methodId: string;
      status: string;
      validated: boolean;
      experimentalWarning: string | null;
    };
  } | null>(null);
  const [limit, amount] = useState("0");
  const [ack, consent] = useState(false);
  const [previewRev, rev] = useState(0);
  const [quickProv, setQuickProv] = useState(w.roles["主研"] ?? "Qwen");
  const [quickModel, setQuickModel] = useState(
    w.roleProfiles["主研"]?.model ?? "deepseek-v4.1-flash-1214",
  );
  const [quickCriticModel, setQuickCriticModel] = useState(
    w.roleProfiles["审稿"]?.model &&
      w.roleProfiles["审稿"]?.model !== w.roleProfiles["主研"]?.model
      ? w.roleProfiles["审稿"].model
      : "",
  );
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [keyStatusMsg, setKeyStatusMsg] = useState("");
  const [keyConfiguredOverride, setKeyConfiguredOverride] = useState<
    Record<string, boolean>
  >({});
  const govMode = w.governanceMode ?? "strict";
  const budPolicy = w.budgetPolicy ?? "hard";
  const quickMeta = home.providers[quickProv];
  const quickConfigured =
    keyConfiguredOverride[quickProv] ?? Boolean(quickMeta?.configured);
  const meta = home.providers[provider]!;
  const url = meta.local
    ? "http://127.0.0.1:" + port + "/v1/chat/completions"
    : meta.url;
  const active =
    w.roles[role] === provider &&
    w.roleProfiles[role]?.model === model &&
    w.roleProfiles[role]?.url === url;
  const recent = [...w.calls]
    .reverse()
    .find((c) => c.provider === provider && c.model === model && c.url === url);
  function reset() {
    setProbe(false);
    setPreview("");
    setContextMeta(null);
    consent(false);
  }
  function selectProvider(v: string, nextRole = role) {
    pickProvider(v);
    const saved =
      w.roles[nextRole] === v ? w.roleProfiles[nextRole] : undefined;
    setModel(saved?.model ?? "");
    setPort(new URL(saved?.url ?? home.providers[v]!.url).port);
    reset();
  }
  const blocked = w.calls.some((c) => c.cost === null);
  const [handoff, pass] = useState<number[]>([]);
  const [brief, instruct] = useState("");
  async function inspect() {
    reset();
    try {
      const reply = await act<{
        text: string;
        cacheKey: string;
        tokenEstimate: number;
        maxTokens: number;
        omitted: { layer: string; index: number; reason: string }[];
        methodCheck: {
          methodId: string;
          status: string;
          validated: boolean;
          experimentalWarning: string | null;
        };
      }>(s, "contextPreview", {
        refs,
        role,
        handoff,
        brief,
      });
      setPreview(reply.text);
      setContextMeta({
        cacheKey: reply.cacheKey,
        tokenEstimate: reply.tokenEstimate,
        maxTokens: reply.maxTokens,
        omitted: reply.omitted,
        methodCheck: reply.methodCheck,
      });
      rev(s.run.revision);
      consent(false);
    } catch (e) {
      report(String(e));
    }
  }
  return (
    <div className="rt-stack">
      <div className="rt-intro">
        <div>
          <h3 className="rt-section-title">模型与费用</h3>
          <p className="rt-section-desc">
            按角色独立绑定本机或云端文本模型。凭据仅从启动环境变量读取，每次调用均需手工确认预览与预留预算。
          </p>
        </div>
        {blocked && budPolicy !== "soft" && (
          <span className="badge badge-stale">有待对账调用</span>
        )}
      </div>

      <section className="rt-card rt-stack" aria-label="一键快捷配置与运行模式">
        <div className="rt-card-head">
          <h4>一键快捷配置与运行模式</h4>
          <span className={`badge ${govMode === "autopilot" ? "badge-matched" : "badge-pending"}`}>
            {govMode === "autopilot" ? "自由蜂群模式" : "严格审计模式"} ·{" "}
            {budPolicy === "soft" ? "软预算" : "硬预算"}
          </span>
        </div>
        <div className="rt-row" style={{ flexWrap: "wrap", gap: 8 }}>
          <select
            aria-label="快捷主力供应商"
            value={quickProv}
            onChange={(e) => setQuickProv(e.target.value)}
          >
            {Object.keys(home.providers).map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
          <input
            className="rt-flex"
            aria-label="快捷主力模型"
            placeholder="主力模型 ID（如 deepseek-v4.1-flash-1214）"
            value={quickModel}
            onChange={(e) => setQuickModel(e.target.value)}
          />
          <input
            aria-label="可选审稿反方模型"
            placeholder="可选反方审稿模型（如 glm-5.4）"
            value={quickCriticModel}
            onChange={(e) => setQuickCriticModel(e.target.value)}
          />
          <button
            type="button"
            className="btn btn-primary"
            disabled={!quickModel.trim()}
            onClick={() =>
              void save("configureQuick", {
                provider: quickProv,
                model: quickModel.trim(),
                criticProvider: quickProv,
                criticModel: quickCriticModel.trim() || undefined,
                governanceMode: "autopilot",
                budgetPolicy: "soft",
              })
            }
          >
            一键全配（自由模式）
          </button>
          <button
            type="button"
            className="btn"
            onClick={() =>
              void save("setPolicy", {
                governanceMode: govMode === "autopilot" ? "strict" : "autopilot",
                budgetPolicy: budPolicy === "soft" ? "hard" : "soft",
              })
            }
          >
            切换为{govMode === "autopilot" ? "严格审计" : "自由蜂群"}
          </button>
        </div>
        {quickMeta && !quickMeta.local && (
          <div className="rt-row" style={{ flexWrap: "wrap", gap: 8 }}>
            <input
              type="password"
              className="rt-flex"
              aria-label="本机 API Key"
              autoComplete="off"
              placeholder={`${quickMeta.env}（仅存本机 .env.local，不进项目或导出）`}
              value={apiKeyInput}
              onChange={(e) => setApiKeyInput(e.target.value)}
            />
            <button
              type="button"
              className="btn"
              disabled={!apiKeyInput.trim()}
              onClick={async () => {
                setKeyStatusMsg("");
                try {
                  const res = await request<{ configured: boolean; env: string }>(
                    "saveApiKey",
                    { data: { provider: quickProv, apiKey: apiKeyInput.trim() } },
                  );
                  setKeyConfiguredOverride((prev) => ({
                    ...prev,
                    [quickProv]: res.configured,
                  }));
                  setApiKeyInput("");
                  setKeyStatusMsg(`已保存 ${res.env} 到本机工作区`);
                } catch (err) {
                  report(String(err));
                }
              }}
            >
              保存本机密钥
            </button>
            {quickConfigured && (
              <button
                type="button"
                className="btn btn-ghost"
                onClick={async () => {
                  try {
                    await request("saveApiKey", {
                      data: { provider: quickProv, clear: true },
                    });
                    setKeyConfiguredOverride((prev) => ({
                      ...prev,
                      [quickProv]: false,
                    }));
                    setKeyStatusMsg("已清除本机密钥");
                  } catch (err) {
                    report(String(err));
                  }
                }}
              >
                清除密钥
              </button>
            )}
            <small className="rt-muted">
              {keyStatusMsg || (quickConfigured ? `${quickMeta.env} 已就绪` : `${quickMeta.env} 未配置`)}
            </small>
          </div>
        )}
      </section>

      <section className="rt-card rt-stack">
        <div className="rt-card-head">
          <h4>角色与模型配置</h4>
          <span
            className={`badge ${
              meta.local
                ? "badge-runtime"
                : meta.configured
                  ? "badge-matched"
                  : "badge-pending"
            }`}
          >
            {meta.local
              ? "本机回环"
              : meta.configured
                ? "密钥已配置"
                : "未配置密钥"}
          </span>
        </div>
        <div className="rt-row">
          <select
            aria-label="角色"
            value={role}
            onChange={(e) => {
              pickRole(e.target.value);
              selectProvider(
                w.roles[e.target.value] ?? "Ollama",
                e.target.value,
              );
            }}
          >
            {home.roles.map((r) => (
              <option key={r}>{r}</option>
            ))}
          </select>
          <select
            aria-label="供应商"
            value={provider}
            onChange={(e) => selectProvider(e.target.value)}
          >
            {Object.keys(home.providers).map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
          <input
            className="rt-flex"
            placeholder="模型 ID，勿输入密钥"
            value={model}
            onChange={(e) => {
              setModel(e.target.value);
              reset();
            }}
          />
        </div>
        <small className="mono">
          {meta.protocol} · {url}
          <br />
          {meta.env
            ? meta.env +
              (meta.configured
                ? " 已配置，未探测"
                : " 未配置，请在启动前设置环境变量")
            : "本机回环服务"}
          。{meta.capabilities.join("、")} ·{" "}
          {recent ? "最近调用 " + recent.state : "尚无调用记录"}
        </small>
        {meta.local && (
          <div className="rt-row">
            <label className="rt-inline-label">
              <span>本地端口</span>
              <input
                type="number"
                min="1"
                max="65535"
                style={{ width: 112 }}
                value={port}
                onChange={(e) => {
                  setPort(e.target.value);
                  reset();
                }}
              />
            </label>
          </div>
        )}
        <form
          className="rt-row"
          onSubmit={async (e) => {
            e.preventDefault();
            const d = new FormData(e.currentTarget);
            reset();
            await save("configure", {
              role,
              provider,
              model,
              port: meta.local ? port : undefined,
              currency: d.get("currency"),
              budget: Math.round(Number(d.get("budget")) * 1e6),
            });
          }}
        >
          <span>项目预算</span>
          <input
            type="number"
            name="budget"
            min="0"
            step="0.000001"
            required
            defaultValue={(s.run.budgetMicros ?? 0) / 1e6}
          />
          <select name="currency" defaultValue={s.run.currency ?? "CNY"}>
            <option>CNY</option>
            <option>USD</option>
          </select>
          <button
            className="btn btn-primary"
            disabled={
              !model.trim() ||
              (meta.local &&
                (!port || Number(port) < 1 || Number(port) > 65535))
            }
          >
            保存配置
          </button>
        </form>
      </section>

      <section className="rt-card rt-stack">
        <div className="rt-card-head">
          <h4>单次请求与预览授权</h4>
          <button
            className="btn btn-sm"
            disabled={!active || blocked || s.run.phase !== "Running"}
            onClick={() => {
              reset();
              setProbe(true);
              setPreview("Reply with the single word OK.");
              rev(s.run.revision);
            }}
          >
            预览连通性检查 · 仅发送固定短句
          </button>
        </div>
        <textarea
          value={brief}
          maxLength={1200}
          placeholder="本轮研究任务，例如逐条回应审稿意见，指出哪些结论需要缩小范围"
          onChange={(e) => {
            instruct(e.target.value);
            reset();
          }}
        />
        {!!w.discussion.length && (
          <details className="rt-disclosure">
            <summary>转交讨论记录 · 已选 {handoff.length} / 6</summary>
            <p>
              仅转交勾选的记录。模型意见作为待审材料，不能代替原典。涉及的引文需在下方一并勾选。
            </p>
            <div className="rt-choices">
              {w.discussion.map((m, i) => (
                <label key={i}>
                  <input
                    type="checkbox"
                    checked={handoff.includes(i)}
                    disabled={!handoff.includes(i) && handoff.length >= 6}
                    onChange={(e) => {
                      reset();
                      pass(
                        e.target.checked
                          ? [...handoff, i]
                          : handoff.filter((n) => n !== i),
                      );
                    }}
                  />
                  <span>
                    {m.role} · {m.via} · {m.text.slice(0, 150)}
                  </span>
                </label>
              ))}
            </div>
          </details>
        )}
        <Choose
          s={s}
          refs={refs}
          change={(r) => {
            reset();
            choose(r);
          }}
        />
        <div className="rt-row">
          <button
            className="btn"
            disabled={
              !active || !refs.length || blocked || s.run.phase !== "Running"
            }
            onClick={() => void inspect()}
          >
            预览完整请求文本
          </button>
        </div>
        {preview && previewRev === s.run.revision && (
          <div className="rt-item-card rt-stack">
            {contextMeta && (
              <div className="rt-row">
                <span className="badge mono">
                  cache:{contextMeta.cacheKey.slice(0, 12)}
                </span>
                <span className="badge mono">
                  {contextMeta.tokenEstimate}/{contextMeta.maxTokens} tok
                </span>
                <span
                  className={`badge ${
                    contextMeta.methodCheck.validated
                      ? "badge-matched"
                      : "badge-warning"
                  }`}
                >
                  {contextMeta.methodCheck.methodId} ·{" "}
                  {contextMeta.methodCheck.validated
                    ? "B01–B10 强制护栏"
                    : "实验性方法（待 Phase 0 核验）"}
                </span>
                {contextMeta.omitted.length > 0 && (
                  <span className="badge badge-pending">
                    已裁剪 {contextMeta.omitted.length} 条 C5 意见
                  </span>
                )}
              </div>
            )}
            <pre className="rt-code">{preview}</pre>
            <div className="rt-row">
              <span>本次预留金额</span>
              <input
                type="number"
                min={meta.local ? "0" : "0.000001"}
                step="0.000001"
                value={limit}
                onChange={(e) => {
                  amount(e.target.value);
                  consent(false);
                }}
              />
              <span className="mono">{s.run.currency}</span>
            </div>
            <small>
              预算按预留金额检查。供应商的真实账单可能更高。费用未知时，下一次请求会暂停等待对账。
            </small>
            <label className="rt-checkbox-row">
              <input
                type="checkbox"
                checked={ack}
                onChange={(e) => consent(e.target.checked)}
              />
              <span>
                我确认有权将以上内容发送至 {provider} 的 {model}
                ，同意本次调用及其费用。
              </span>
            </label>
            <button
              className="btn btn-primary"
              disabled={
                !ack ||
                meta.configured === false ||
                !active ||
                blocked ||
                (!meta.local && Number(limit) <= 0)
              }
              onClick={async () => {
                consent(false);
                await save(probe ? "probe" : "invoke", {
                  provider,
                  role,
                  refs,
                  preview,
                  handoff,
                  brief,
                  consent: true,
                  limit: Math.round(Number(limit) * 1e6),
                });
                reset();
              }}
            >
              {probe ? "执行连通性检查" : "发送一次 · 结果写入研究讨论"}
            </button>
          </div>
        )}
      </section>

      <section className="rt-card rt-stack">
        <div className="rt-card-head">
          <h4>调用与对账</h4>
          <span className="badge mono">{w.calls.length} 笔</span>
        </div>
        {!w.calls.length ? (
          <div className="rt-empty-inline">还没有调用记录。</div>
        ) : (
          <div className="rt-list">
            {[...w.calls].reverse().map((c) => (
              <div key={c.id} className="rt-item-card rt-stack">
                <div className="rt-row">
                  <b>
                    {c.role} · {c.provider} / {c.model}
                  </b>
                  <span
                    className={`badge mono ${
                      c.cost === null ? "badge-stale" : "badge-matched"
                    }`}
                  >
                    {c.state}
                  </span>
                  {c.probe && (
                    <span className="badge">
                      连通性检查{" "}
                      {c.probeResult === "ok"
                        ? "通过"
                        : c.probeResult
                          ? "回复不符"
                          : c.state === "failed" || c.previous === "failed"
                            ? "失败"
                            : "待确认"}
                    </span>
                  )}
                </div>
                <small className="mono">
                  输入 {c.input ?? "未知"} / 输出 {c.output ?? "未知"} · 预留{" "}
                  {c.limit / 1e6} {s.run.currency}
                </small>
                {c.cost === null ? (
                  <form
                    className="rt-row"
                    onSubmit={(e) => {
                      e.preventDefault();
                      void save("settle", {
                        id: c.id,
                        cost: Math.round(
                          Number(new FormData(e.currentTarget).get("actual")) *
                            1e6,
                        ),
                      });
                    }}
                  >
                    <input
                      type="number"
                      name="actual"
                      required
                      min="0"
                      step="0.000001"
                      placeholder="账单实付"
                    />
                    <button className="btn btn-primary btn-sm">
                      确认实际金额
                    </button>
                  </form>
                ) : (
                  <small className="mono">
                    已记账 {c.cost / 1e6} {s.run.currency}
                  </small>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
