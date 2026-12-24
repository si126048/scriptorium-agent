<p align="center">
  <img src="docs/assets/hero.svg" alt="Scriptorium — Read closely. Argue carefully." width="100%">
</p>

<p align="center">
  <a href="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml"><img src="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <img src="https://img.shields.io/badge/Plugin-v3.6.0-111318?style=flat-square" alt="Plugin v3.6.0">
  <img src="https://img.shields.io/badge/Studio_%26_Runtime-4.0_Local-2558d4?style=flat-square" alt="4.0 Local Studio">
  <img src="https://img.shields.io/badge/Python-3.12%2B-374151?style=flat-square" alt="Python 3.12+">
  <img src="https://img.shields.io/badge/Rust-Workspace-4b5563?style=flat-square" alt="Rust Workspace">
  <img src="https://img.shields.io/badge/Lean-4.19.0_可选-146c43?style=flat-square" alt="Lean 4.19.0 optional">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-6b7280?style=flat-square" alt="MIT License"></a>
</p>

<p align="center">
  <a href="README.md">English</a> · <strong>简体中文</strong>
</p>

<h3 align="center">把精读、可审计论证与可修订论文写作，带进你的 Agent 与本地研究工作台。</h3>
<p align="center">原典双稿校读 · Unicode 码点级引文 · 形式化逻辑验证 · 中英文 PDF / XeLaTeX 排版</p>

<p align="center">
  <a href="#架构总览">架构总览</a> ·
  <a href="#studio-40-实机界面">实机界面</a> ·
  <a href="#研究闭环与工作流">研究闭环</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#mcp-工具一览">MCP 工具</a> ·
  <a href="#验证与实测">验证与实测</a> ·
  <a href="#当前边界与限制">当前边界</a>
</p>

---

**Scriptorium** 是一套面向人文研究与原典校读的本地优先证据型工作台：模型负责理解与起草，确定性工具层负责不可变材料快照、**Unicode 码点级精确引文核验**、方法论边界约束、修订追溯与人工审查定稿。

> **本仓库同时维护两条互补能力线：**
> - **Scriptorium `3.6.0` 纯插件（稳定可用）：** Python 编写的 **MCP / ACP** 工具插件，直接接入 Codex、Cursor、Claude Code、VS Code、Zed、Qoder 与 DeepSeek Harness，无需第二份模型密钥或常驻数据库。
> - **Scriptorium `4.0` 本地 Studio 与运行时（本地已联调）：** **React + TypeScript 工作台**经回环 **Python Host**（`apps/host/`）直连 **Rust SQLite WAL 工作区**（`crates/`），集成双稿对读、FTS5 全文检索、Matplotlib 术语频次图、NetworkX 研究图谱、Zotero / Crossref 书目同步、Obsidian 三方合并、多角色计费队列、可选 **Lean 4.19.0** 命题逻辑校验，以及中英文 Markdown / DOCX / Typst PDF / XeLaTeX 排版导出。*（独立 Tauri 桌面安装包与付费云端实调待后续完成，见[当前边界与限制](#当前边界与限制)。）*

---

## 架构总览

```mermaid
flowchart LR
    subgraph Clients["客户端与入口"]
        IDE["Codex · Cursor · Claude Code<br/>VS Code · Zed · Qoder · DSH"]
        BR["本机浏览器<br/>http://127.0.0.1:43127"]
    end

    subgraph Plugin["3.6.0 稳定插件（Python · stdio）"]
        MCP["MCP stdio / ACP v1"]
        PCORE["材料索引 · Unicode 引文核验<br/>方法契约 · 文稿修订"]
        PDB[(".scriptorium/research.sqlite3")]
        MCP --> PCORE --> PDB
    end

    subgraph Studio["4.0 Studio 工作台（React + TS）"]
        UI["极简现代三栏精读器<br/>+ 12 模块侧栏工作台"]
        FX["独立演示模式（npm run dev）<br/>studio-demo.json"]
    end

    subgraph Host["4.0 本机 Host（Python 3.12+）"]
        API["apps/host/server.py<br/>CSRF 令牌回环 API"]
        MODS["LCS 对读 · FTS5 · NetworkX 图谱<br/>Matplotlib · Zotero/Crossref · Obsidian<br/>Lean 4.19.0 · Typst PDF / XeLaTeX"]
        API --> MODS
    end

    subgraph Runtime["4.0 核心运行时（Rust）"]
        CLI["crates/cli（scriptorium-cli）<br/>workspace · check · research · demo"]
        STORE["crates/storage<br/>SQLite WAL 事件日志"]
        GW["crates/model-gateway<br/>离线策略与路由"]
        CLI --> STORE
        CLI --> GW
    end

    IDE <--> MCP
    BR --> UI
    UI <--> API
    API <--> CLI
    UI -. 合成演示 .-> FX
```

| 层级 | 目录 | 当前状态 | 核心职责 |
| :--- | :--- | :--- | :--- |
| **3.6.0 MCP / ACP 插件** | `scriptorium/` · `integrations/` | 稳定可用 | 12 个 MCP 工具 + ACP v1 上下文子集；按工作区隔离的 SQLite 存储 |
| **4.0 Rust 核心运行时** | `crates/` | 本地运行时 | SQLite WAL 事件日志、幂等命令回执、FTS5 三元组索引与网关策略 |
| **4.0 Python Host** | `apps/host/` | 本地运行时 | 本机回环桥接、哈希校验、LCS 异文对读、图谱分析、图形绘制、Lean 4.19.0、书目、Obsidian 合并与出版 |
| **4.0 Studio 前端** | `apps/studio/` | 本地运行时 / 演示 | 极简画廊白现代主义视觉（`#F6F7F9` × `#FFFFFF` × `#111318` × `#2558D4`）、无障碍确认对话框与 12 分组研究模块 |
| **Obsidian 桥接插件** | `apps/obsidian/` | 可选桌面插件 | 将所选 Markdown 笔记导出为 `ScriptoriumNotes/1` 审阅提案包 |

---

## Studio 4.0 实机界面

以下运行态截图均由本机 **Rust + Python + React** 真实栈使用合成中英文校读数据采集（不含私人书库、个人路径或任何外部 CDN 请求）。

<p align="center">
  <img src="apps/studio/screenshots/runtime-reader-compare.png" alt="Scriptorium 4.0 Studio 实机双稿并排对照阅读器" width="96%">
  <br>
  <sub><b>双稿并排对照视图（1440×900，实时运行时）</b>：保留各稿本独立滚动位置 · Unicode 码点级高亮 <code>引文命中 · 甲稿</code> · 显式区分 <code>字面吻合 ≠ 学术核准</code>、任务版本、稿本版本与费用状态。</sub>
</p>

| 形式化推理 · 本地 Lean 4.19.0 | 研究图谱与拓扑分析 |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-formal-lean.png" alt="形式化推理面板：Lean 4.19.0 已证明、反例与矛盾前提" width="100%"> | <img src="apps/studio/screenshots/runtime-research-graph.png" alt="研究图谱三栏邻域与有向主张关系" width="100%"> |
| <sub>命题逻辑检查（`!`、`&`、`|`、`->`）：接入真实 <b>Lean 4.19.0</b> 校验空公理依赖，自动给出反例真值赋值与前提矛盾提示。</sub> | <sub>按版本、引文、主张、异议与回应逐层追溯；支持有向最短路径、中介中心性、社区划分、桥接边与修订差异对比。</sub> |

| **Obsidian 三方笔记合并** | **深墨高对比模式（`LAB` ⇄ `INK`）** |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-obsidian-threeway.png" alt="Obsidian 三方冲突合并审阅卡片" width="100%"> | <img src="apps/studio/screenshots/runtime-obsidian-dark.png" alt="Scriptorium 4.0 Studio 深墨高对比模式" width="100%"> |
| <sub>导入外部编辑的 Markdown 或 Bridge 提案包，并排展示<b>导出时 / 当前内容 / 外部修改</b>，冲突项须人工确认后方可合并。</sub> | <sub>`1px` 建筑细线网格、`2px` 棱镜色散顶冠、四角光学取景框与尊重减弱动效的双对比度幕布切换。</sub> |

<details>
<summary><b>展开查看科研图形与独立演示模式截图</b></summary>

| 科研图形与术语频次（Matplotlib） | 修订失效检测（演示模式） |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-figures-png.png" alt="Matplotlib 术语频次柱状图预览" width="100%"> | <img src="apps/studio/screenshots/desktop-1440x900-revised-stale.png" alt="演示模式稿本修订后自动标为需复核" width="100%"> |

</details>

---

## 研究闭环与工作流

<p align="center">
  <img src="docs/assets/evidence-compare.svg" alt="普通 AI 自由发挥 vs Scriptorium 证据链闭环对比" width="98%">
</p>

| 阶段 | Studio 4.0 模块 | 关键保障 |
| :--- | :--- | :--- |
| **1. 研究基础** | 项目与馆藏 · 全文检索（FTS5） · 研究图谱 | TXT、Markdown、DOCX、PDF 文字层不可变 SHA-256 快照；三元组粗筛 + 逐字精确命中；修订级拓扑分析 |
| **2. 论证与检验** | 证据与论证（LCS 对读） · 形式化推理（Lean 4.19.0） · 科研图形 · 研究讨论与队列 | 左闭右开 Unicode 码点区间 `[start, end)`；LCS 逐字异文标红/标绿；证明严格绑定主张与证据快照；可复现 Matplotlib 图表 |
| **3. 出版与协作** | 中英文独立文稿 · 书目管理（Zotero / Crossref） · Obsidian 三方合并 | `zh` / `en` 独立保存与引文覆盖率统计；`[[id]]` 标记自动展开为 Markdown、DOCX、Typst PDF 与模块化 XeLaTeX 脚注 |
| **4. 治理与审计** | 模型与费用 · 修订历史 · 无障碍自定义确认框 | 分角色模型配置、请求全文预览与逐次授权、预留/对账账本、不可变事件日志及非破坏性历史恢复 |

> **学术边界声明：** 方法契约受「构境」「内在批判」「视差」启发，但**引文字面精确匹配不等于观点成立**；形式化证明仅针对所填前提与结论，最终学术裁定与定稿始终由研究者人工完成。

---

## 快速开始

### 路径 A — 启动 Scriptorium 4.0 本地 Studio

环境要求：**Python 3.12+**、**Rust 稳定版**、**Node.js 22.12+ 与 npm**。可选：**Lean 4.19.0**（通过 `SCRIPTORIUM_LEAN` 或仓库内 `.scriptorium/tools/` 配置）用于形式化证明编译；**XeLaTeX**（含 `ctex`、`graphicx`、`geometry`）用于编译导出的 LaTeX 工程 ZIP。

**Windows PowerShell：**

```powershell
python -m pip install -r apps/host/requirements.txt
.\studio.ps1 -Rebuild
```

后续启动：

```powershell
.\studio.ps1
# 常用参数：-Library <路径> -HomeDirectory <路径> -Port 43127 -NoBrowser
```

**macOS / Linux：**

```sh
python -m pip install -r apps/host/requirements.txt
cargo build --locked -p scriptorium-cli
npm --prefix apps/studio ci
npm --prefix apps/studio run build
python -m apps.host.server
```

服务默认仅监听 `127.0.0.1:43127`，启用会话令牌（`X-Studio`）与严格 CSP（`default-src 'self'`），按 `Ctrl+C` 停止。供应商凭据仅从启动环境变量读取（`MINIMAX_API_KEY`、`ARK_API_KEY`、`SILICONFLOW_API_KEY`、`OPENROUTER_API_KEY`、`ZOTERO_API_KEY`）。

各面板完整操作说明、Obsidian Bridge 插件安装与 Lean 4.19.0 配置请参见 [apps/studio/README.md](apps/studio/README.md)。自行配置密钥并执行真实 **Qwen / 百炼**研究验收请参见 [docs/qwen-acceptance.md](docs/qwen-acceptance.md)。

### 路径 B — 安装 3.6.0 MCP / ACP 纯插件

需要 **Python 3.12+** 与 **Git**：

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate
python -m pip install "git+https://github.com/si126048/scriptorium-agent.git"
python -m scriptorium doctor
```

为已有研究目录生成宿主配置（支持 `codex`、`cursor`、`claude`、`qoder`、`vscode`、`zed`、`dsh`）：

```sh
python -m scriptorium config --host codex --workspace "D:/Research/my-paper"
```

通用 MCP JSON 片段（请替换为本机绝对路径）：

```json
{
  "mcpServers": {
    "scriptorium": {
      "command": "/ABSOLUTE/PATH/TO/python",
      "args": ["-m", "scriptorium.plugin", "mcp", "--workspace", "/ABSOLUTE/PATH/TO/RESEARCH"]
    }
  }
}
```

进阶指南：[论文写作流程](docs/writing.md) · [宿主接入指南](docs/plugin-integration.md) · [从旧版迁移](docs/migration.md)

---

## MCP 工具一览

| 阶段 | 工具 | 用途 |
| :--- | :--- | :--- |
| **状态与材料** | `research_status` | 查看工作区状态、材料数量、已存文稿与执行边界 |
| | `source_import` / `sources_list` | 导入并查看不可变原典快照 |
| **检索与核验** | `source_search` / `source_read` | 全文检索、按 Unicode 码点窗口精读 |
| | `quote_verify` | 精确摘录、重复消歧与内容散列核验 |
| **方法约束** | `research_prepare` | 返回方法契约、写作规范与材料覆盖情况 |
| **论文文稿** | `manuscript_create` | 创建空白、可修订论文文稿 |
| | `manuscript_write_section` | 保存章节内容并同时校验引文合法性与修订冲突 |
| | `manuscript_read` / `manuscript_restore_section` | 读取章节、查看历史修订与恢复为新修订 |
| **导出** | `manuscript_export` | 导出固定修订号的 Markdown、脚注与证据追踪记录 |

---

## 验证与实测

以下命令均仅使用临时合成数据，不调用任何付费 API：

```sh
# 1. Studio 前端（类型检查、ESLint、单测、构建、演示 E2E 与真实栈冒烟）
cd apps/studio
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
npm.cmd run test:e2e
node runtime-smoke.mjs

# 2. Python 插件、Host 与可复跑工程门禁（仓库根目录）
ruff check scriptorium tests scripts apps/host
python -m scriptorium doctor
python -m pytest -q
python scripts/verify-plugin.py
python scripts/verify-studio-gate.py

# 3. Rust 核心工作区（仓库根目录）
cargo fmt --all --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
```

### 最近本机实测摘要

> 完整 **P0–P6 工作包状态**与 **T01–T22 测试矩阵**（`verified` / `partial` / `blocked`）见 [docs/roadmap/status.md](docs/roadmap/status.md)。**所有合成数据与本地回环 Mock 验证均不可替代 C01 正式学术审查。**

- **前端（`apps/studio`）：** `typecheck` 通过 · `eslint` 通过 · **Vitest 26/26** 通过 · Vite 生产构建通过 · **Playwright E2E 2/2** 通过 · `runtime-smoke.mjs` 真实栈联调通过 · **20/20 双主题实机截图**（`LAB` 画廊白 + `INK` 深墨，`1440×900` 与 `1024×768`）零溢出、零控制台报错、零页面异常。
- **Python 与插件：** `ruff` 全量通过（`scriptorium`、`tests`、`scripts`、`apps/host`） · `doctor` 通过 · **pytest 85/85** 通过（含四协议 SSE/百炼、IPC Worker、Context/MethodSpec、11 动作辩论、Figure IR v2 SVG/TikZ、五层 TEI-XML、PDF 逐页渲染、CSL/GB/T 7714 与 Connector SDK 实包归一化测试、只读 4.0 MCP Bridge、P6 发布/SBOM 审计与沙盒 Notebook 计算单元测试） · `scripts/verify-plugin.py` 通过 · `scripts/verify-release-audit.py` 通过。
- **工程门禁（`scripts/verify-studio-gate.py`）：** **G01–G10 全部通过**（隔离临时目录、合成文本与本机回环 Mock SSE/JSON 模型服务），覆盖 YAML 头排除、源篡改/冻结/撤销、Unicode 码点切片、伪造引用拦截、未决争议/书目冲突/Obsidian 三方冲突门禁、超预算/未授权/篡改预览拦截、分块 SSE `streamed`/`requestId` 溯源、断流 `partial`/`cost=None` 阻断后续调用直到人工 `settle`、暂停/恢复幂等与 HTTP 409 冲突、跨项目隔离与 CSRF/Origin/Host 403 防护、私有档案 `render.py` 逐字节重建、非破坏性恢复及本地 Lean 4.19.0 校验。
- **形式化与出版实编译：** 本机 **Lean 4.19.0** 实测通过（`verified` 空公理依赖、`counterexample` 反例、`inconsistent` 矛盾前提、修改主张后自动 `stale`、ZIP 导出）；中英文 **Typst PDF**、**DOCX** 以及 **MiKTeX XeLaTeX**（`xelatex -no-shell-escape -interaction=nonstopmode -halt-on-error main.tex`）均实编译生成 PDF。
- **Rust 工作区：** `cargo fmt --all --check` 通过 · `cargo clippy --workspace --all-targets --locked -- -D warnings` 通过 · **cargo test 32/32** 通过（含 `protocol.rs` 6、`reliability.rs` 3、`http_loopback.rs` 3 真实 TCP SSE/429/401/302/熔断、`leases.rs` 3 与 `ipc.rs` 2）；独立 Tauri 2 桌面端（`apps/desktop`）已实编 `scriptorium-desktop.exe`（8.4 MB）并通过 `cargo test --lib`（**2/2**）。
- **真实云端烟测（1 家供应商，显式 Opt-in）：** `scripts/verify-bailian-acceptance.py --confirm-paid --model deepseek-v4.1-flash-1214` 使用合成中英文校读短文在阿里云百炼（DashScope OpenAI-compatible）全链路通过：5/5 流式调用（`1990` input / `2906` output tokens）、`probeResult=ok`、全部 4 个研究/写作角色 `2/2` 保留引文标记、`cost=null` 阻断续调直到人工对账、`leanCheck=verified`、中英 8 项导出及 `render.py` 逐字节重建、非破坏性 `restore`。
- **真实书目连接器与 C01 公版原典工程验收（显式 Opt-in）：** `scripts/verify-connectors-live.py --confirm-network` 已实网通过 Crossref（Host `bibFetch`/`bibApply`/`bibBind`、`csl`/`bibtex`/`ris` 导出及 SDK 检索/元数据）与 OpenAlex 单条 DOI 查询（未认证 OpenAlex 关键词检索受 `daily_budget` 限制；本机 Zotero 7 端口 `23119` 未开启故跳过）。`scripts/fetch-c01-public-domain.py` 将 6 份合法 C01 马克思见证强制下载至仓库外（5 份 Public Domain + 1 份 CC BY-SA 4.0 / GFDL 英译，共 `143,591` 字符），`scripts/verify-c01-public-domain.py` 离线全链路验收通过（FTS5、1845 vs 1888 德文异文对读、Crossref CSL/BibTeX/RIS 绑定、`methodCheck`、`contextPreview`、11 动作辩论、Figure IR v2、Lean 4.19.0 `verified`、沙盒 Notebook 统计、中英 Typst/DOCX/LaTeX/ZIP 导出、四审门禁与非破坏性恢复）。
- **CI 工作流状态：** `.github/workflows/ci.yml` 已包含无密钥、无付费联网的 `studio` 任务（覆盖 typecheck、lint、单测、构建、Playwright E2E、`runtime-smoke.mjs`、`test_transport_protocol.py` 与 `verify-studio-gate.py`）。远端 GitHub Actions Run [`51590338665`](https://github.com/si126048/scriptorium-agent/actions/runs/51590338665)（`da5b192`）**3/3 全绿通过**：`offline-runtime`（26s）、`plugin`（25s）、`studio`（9m41s）。

---

## 当前边界与限制

以下事项需在正式投入生产或对外宣称前明确区分：

- **P1 统一网关与付费云端模型：** 已在 `crates/model-gateway/src/protocol.rs` 与 `apps/host/transport.py` 完成四协议（`chat`/`responses`/`messages`/`gemini`）离线/回环 SSE 与 JSON 归一化及只读 `ToolProposal` / `partial` / 未知费用门禁验证；已完成 1 家供应商（阿里云百炼 `deepseek-v4.1-flash-1214`）合成短文实机烟测；但实时 HTTP 套接字目前仍位于 Python Host（见 [ADR-004](docs/adr/ADRs.md)），其余云端供应商仍未实测。
- **外部书目实时联调：** 本地 CSL-JSON / Zotero JSON 导入、冲突拦截、Crossref 实网（Host + SDK）与 OpenAlex 单条 DOI 实网查询已验证；OpenAlex 未认证关键词检索需配置 `OPENALEX_API_KEY`（受 `daily_budget` 限制）；Zotero 桌面端/在线库与 NCPSSD 真实联调待用户开启端口或授权账号。
- **桌面安装包（P6）：** 当前可通过本机回环服务与浏览器使用，也可通过 `cargo tauri build --no-bundle` 本机实编独立 Windows `.exe`（`scriptorium-desktop.exe`）；签名的 NSIS/WiX/DMG/AppImage 安装包尚未发布。
- **C01 授权原典与正式评审（P0-R / P3 / P6）：** 已在仓库外核验 6 份合法德/英 C01 公版及 CC BY-SA 4.0 见证并完成工程闭环验收；现代版权中文核定本、12–18 张 ReadingCard、36 条微测、`validated` 方法卡及正式人工学术同行评审仍待人工完成。
- **文件格式限制：** 支持 TXT、Markdown、DOCX 正文段落与 PDF 文字层；扫描版 PDF 需先完成 OCR。
- **学术与隐私边界：** 导出文稿为可编辑待审稿，学术论证质量与目标期刊规范须人工复核；工作区 SQLite 文件未加密，仅供单用户可信本机使用，切勿对外开放端口或将私人书库/档案提交到 Git。
- **排版工具链说明：** 未安装 TeX 发行版的机器无法直接运行 XeLaTeX，但仓库依赖内置 `typst` 可直接生成 PDF。

---

## 仓库结构

```text
scriptorium-agent/
├── scriptorium/          # 3.6.0 MCP / ACP 插件与 SQLite 工作区
├── integrations/         # 7 种宿主静态配置模板
├── crates/               # 4.0 Rust 工作区（cli / storage / model-gateway）
├── apps/
│   ├── host/             # 4.0 Python 回环 Host（Lean / Typst / XeLaTeX / NetworkX 等）
│   ├── studio/           # 4.0 React + TS 工作台、单测、E2E 与实机截图
│   └── obsidian/         # 可选 Obsidian Bridge 桌面插件
├── docs/                 # 指南、ADR、路线图、交接契约与品牌资产
├── scripts/              # 打包与离线校验脚本
└── tests/                # Python 单元测试与边界校验
```

## 许可与致谢

- 代码采用 [MIT](LICENSE) 许可。历史改编来源与版权声明保留于 [NOTICE](NOTICE) 与 [LICENSE-MISAKA](LICENSE-MISAKA)。
- 方法契约受张一兵「构境」、黑格尔「内在批判」与齐泽克「视差」启发；工具实现不构成对相关理论的最终解释。
