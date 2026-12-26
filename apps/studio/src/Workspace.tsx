import { useEffect, useState } from "react";
import {
  BookOpen,
  ArrowUpRight,
  LibraryBig,
  Plus,
  ArrowRight,
  RefreshCw,
} from "lucide-react";
import { request, type Home } from "./adapters/runtime";
import type { Snapshot } from "./contracts/studio-contract";
import { App } from "./App";
import { BrandMark } from "./components/BrandMark";
import { ContrastToggle } from "./components/ContrastToggle";

export function Workspace() {
  const [data, setData] = useState<Home>();
  const [id, select] = useState("");
  const [guide, setGuide] = useState(false);
  const [error, fail] = useState("");
  const [busy, wait] = useState(false);
  const [newForm, show] = useState(false);
  function load() {
    fail("");
    wait(true);
    request<Home>("bootstrap")
      .then(setData)
      .catch((e) => fail(e.message))
      .finally(() => wait(false));
  }
  useEffect(() => {
    load();
  }, []);
  async function create(op: string, form?: FormData, showGuide = false) {
    wait(true);
    fail("");
    try {
      const s = await request<Snapshot>(op, {
        data: form ? Object.fromEntries(form) : {},
      });
      setGuide(showGuide);
      select(s.project.id);
      show(false);
    } catch (e) {
      fail(String(e));
    } finally {
      wait(false);
    }
  }
  if (data && id)
    return (
      <App
        key={id}
        projectId={id}
        startGuide={guide}
        home={data}
        onHome={() => {
          setGuide(false);
          select("");
          load();
        }}
      />
    );
  return (
    <main className="folio">
      <div className="shelf">
        <header>
          <BrandMark size={28} />
          <span className="shelf-brand">Scriptorium</span>
          <small>4.2 / STUDIO</small>
          <span className="shelf-end">
            <LibraryBig size={15} /> {data?.catalog.length ?? "—"} 篇本地馆藏
          </span>
          <ContrastToggle />
        </header>
        <div className="ag-telemetry-strip" aria-hidden="true">
          <span>+ SCRIPTORIUM 4.2 // OPTICAL COLLATION</span>
          <span>MODE: LOCAL LOOPBACK</span>
          <span>TRACE: UNICODE CODE-POINT</span>
        </div>
        <section className="shelf-title">
          <div>
            <small>RESEARCH PROJECTS</small>
            <h1>研究项目</h1>
          </div>
          <button
            className="btn btn-primary"
            disabled={busy || !data}
            onClick={() => show(!newForm)}
          >
            <Plus size={16} />
            新建项目
          </button>
        </section>
        {error && (
          <div role="alert" className="rt-error">
            {error}{" "}
            <button className="btn" onClick={load}>
              重新连接
            </button>
          </div>
        )}
        {newForm && (
          <form
            className="rt-stack shelf-new"
            onSubmit={(e) => {
              e.preventDefault();
              void create("new", new FormData(e.currentTarget));
            }}
          >
            <label>
              项目名称
              <input
                name="title"
                required
                maxLength={150}
                placeholder="例如：实践概念的版本差异"
              />
            </label>
            <label>
              研究问题
              <textarea name="question" required maxLength={1200} rows={3} />
            </label>
            <div className="rt-row">
              <button className="btn btn-primary" disabled={busy}>
                创建并打开
              </button>
              <button type="button" className="btn" onClick={() => show(false)}>
                取消
              </button>
            </div>
          </form>
        )}
        {data?.demoAvailable && (
          <section className="pilot ag-viewfinder">
            <small>离线研究案例 · 无需模型密钥</small>
            <h2>《关于费尔巴哈的提纲》</h2>
            <p>对照两份德文文本与 2007 年英译本。每次打开都会创建可编辑的独立项目。</p>
            <div className="rt-row">
              <button className="btn btn-primary" disabled={busy} onClick={() => void create("thesesDemo", undefined, true)}>
                快速导览
              </button>
              <button className="btn" disabled={busy} onClick={() => void create("thesesDemo")}>
                打开完整案例
              </button>
            </div>
          </section>
        )}
        {data?.projects.map((p) => (
          <button
            className="project-line"
            key={p.id}
            onClick={() => select(p.id)}
          >
            <BookOpen size={19} />
            <strong>{p.title}</strong>
            <span>
              r{p.rev} · {new Date(p.time * 1000).toLocaleDateString()}
            </span>
            <ArrowUpRight size={18} />
          </button>
        ))}
        {busy && <p>正在读取本地工作区…</p>}
        {data && !data.demoAvailable && !data.projects.length && !busy && (
          <p>从一份文献开始，或打开下方双稿对读案例。</p>
        )}
        {data?.catalog.some((e) => e.id === "94143b9fa738473c") && (
          <section className="pilot ag-viewfinder">
            <small>PHILOFORGE / 原典校读</small>
            <h2>《关于费尔巴哈的提纲》</h2>
            <p>对照 1845 年稿本与 1888 年发表稿，回查第三条中的“自我改变”。</p>
            <button
              className="btn"
              disabled={busy}
              onClick={() => void create("pilot")}
            >
              从馆藏新建双稿案例 <ArrowRight size={15} />
            </button>
          </section>
        )}
        <footer className="rt-row">
          仅在本机保存 · 模型请求需逐次确认
          <button className="btn btn-ghost" disabled={busy} onClick={load}>
            <RefreshCw size={13} />
            刷新馆藏
          </button>
        </footer>
      </div>
    </main>
  );
}
