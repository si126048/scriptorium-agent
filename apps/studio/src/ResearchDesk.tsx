import { useEffect, useRef, useState } from "react";
import { act } from "./adapters/runtime";
import { Choose, type Desk } from "./ResearchBar";
import { Bibliography } from "./Bibliography";
import { NoteBridge } from "./NoteBridge";
import { FormalArguments } from "./FormalArguments";

export function Manuscript({ s, save, report }: Desk) {
  const w = s.work!;
  const [lang, language] = useState<"zh" | "en">("zh");
  const [drafts, set] = useState(w.drafts);
  const [titles, setTitles] = useState(w.titles);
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
      const blob = await act<Blob>(s, "export", { format, lang });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      const ext =
        (
          {
            figure: "json",
            summary: "zip",
            vault: "zip",
            csl: "json",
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
      <div className="rt-row">
        <h3>独立文稿</h3>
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
        {dirty
          ? "尚未保存"
          : w.approved
            ? "已由 " + w.approved.name + " 批准"
            : "未审草稿"}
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
      <Bibliography s={s} save={save} report={report} />
      <NoteBridge s={s} save={save} report={report} />
      <FormalArguments s={s} save={save} report={report} />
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
      <div className="rt-row">
        <button className="btn" disabled={!claims.length} onClick={outline}>
          插入论证提纲
        </button>
        <small>
          保留论证原语种。引文覆盖 {required.length - missing.length} /{" "}
          {required.length} · 未关联标记 {extra.length}
        </small>
      </div>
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
            className="btn"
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
              className="btn"
              onClick={() => insert("{{fig:" + f.id + "}}")}
            >
              插图 · {f.caption}
            </button>
          ))}
        {w.discussion
          .filter((m) => m.role === (lang === "zh" ? "中文写作" : "英文写作"))
          .slice(-1)
          .map((m) => (
            <button className="btn" key={m.time} onClick={() => insert(m.text)}>
              插入最近写作建议
            </button>
          ))}
      </div>
      <small>
        保留双括号引文标记。导出按首次出现顺序编号，修改正文后需重新审查。私有档案包含原文与研究记录，请勿直接公开。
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
        {(
          [
            ["svg", "证据图 SVG"],
            ["figure", "图形数据"],
            ["csl", "Zotero CSL-JSON"],
            ["vault", "Obsidian 私有笔记"],
            ["graphml", "证据网络 GraphML"],
            ["zip", "私有档案 ZIP"],
            ["summary", "脱敏清单"],
          ] as const
        ).map(([f, label]) => (
          <button
            className="btn"
            key={f}
            disabled={dirty || loading}
            onClick={() => void download(f)}
          >
            {label}
          </button>
        ))}
      </div>
      <h3>人工审查</h3>
      <div className="rt-row">
        {["文献", "方法", "论证", "语言"].map((area) => (
          <span key={area} className="badge" title={w.reviews[area]?.note}>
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
            Object.keys(w.reviews).length !== 4 ||
            !reviewer.trim()
          }
          onClick={() => {
            if (confirm("已人工核实两篇文稿、引文和争议处理，批准当前版本？"))
              void save("approve", { name: reviewer });
          }}
        >
          批准本地定稿
        </button>
        <small>只写入项目，不向外发布。</small>
      </div>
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
  const [limit, amount] = useState("0");
  const [ack, consent] = useState(false);
  const [previewRev, rev] = useState(0);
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
      const reply = await act<{ text: string }>(s, "preview", {
        refs,
        role,
        handoff,
        brief,
      });
      setPreview(reply.text);
      rev(s.run.revision);
      consent(false);
    } catch (e) {
      report(String(e));
    }
  }
  return (
    <div className="rt-stack">
      <h3>角色与模型</h3>
      <div className="rt-row">
        <select
          aria-label="角色"
          value={role}
          onChange={(e) => {
            pickRole(e.target.value);
            selectProvider(w.roles[e.target.value] ?? "Ollama", e.target.value);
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
      <small>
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
        <label>
          本地端口{" "}
          <input
            type="number"
            min="1"
            max="65535"
            value={port}
            onChange={(e) => {
              setPort(e.target.value);
              reset();
            }}
          />
        </label>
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
        项目预算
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
          className="btn"
          disabled={
            !model.trim() ||
            (meta.local && (!port || Number(port) < 1 || Number(port) > 65535))
          }
        >
          保存配置
        </button>
      </form>
      <h3>单次请求</h3>
      <button
        className="btn"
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
        <details>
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
      <button
        className="btn"
        disabled={
          !active || !refs.length || blocked || s.run.phase !== "Running"
        }
        onClick={() => void inspect()}
      >
        预览完整请求文本
      </button>
      {preview && previewRev === s.run.revision && (
        <>
          <pre>{preview}</pre>
          <div className="rt-row">
            本次预留金额{" "}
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
            {s.run.currency}
          </div>
          <small>
            预算按预留金额检查。供应商的真实账单可能更高。费用未知时，下一次请求会暂停等待对账。
          </small>
          <label>
            <input
              type="checkbox"
              checked={ack}
              onChange={(e) => consent(e.target.checked)}
            />
            我确认有权将以上内容发送至 {provider} 的 {model}
            ，同意本次调用及其费用。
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
        </>
      )}
      <h3>调用与对账</h3>
      {!w.calls.length && <small>还没有调用记录。</small>}
      {[...w.calls].reverse().map((c) => (
        <div key={c.id} className="rt-item">
          <b>
            {c.role} · {c.provider} / {c.model}
            {c.probe &&
              " · 连通性检查 " +
                (c.probeResult === "ok"
                  ? "通过"
                  : c.probeResult
                    ? "回复不符"
                    : c.state === "failed" || c.previous === "failed"
                      ? "失败"
                      : "待确认")}
          </b>
          <p>
            {c.state} · 输入 {c.input ?? "未知"} / 输出 {c.output ?? "未知"} ·
            预留 {c.limit / 1e6} {s.run.currency}
          </p>
          {c.cost === null ? (
            <form
              className="rt-row"
              onSubmit={(e) => {
                e.preventDefault();
                void save("settle", {
                  id: c.id,
                  cost: Math.round(
                    Number(new FormData(e.currentTarget).get("actual")) * 1e6,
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
              <button className="btn">确认实际金额</button>
            </form>
          ) : (
            <small>
              已记账 {c.cost / 1e6} {s.run.currency}
            </small>
          )}
        </div>
      ))}
    </div>
  );
}
