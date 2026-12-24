<p align="center">
  <img src="docs/assets/hero.svg" alt="Scriptorium 4.0 — Read closely. Argue carefully." width="100%">
</p>

<p align="center">
  <a href="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml"><img src="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <img src="https://img.shields.io/badge/Plugin-v3.6.0-111318?style=flat-square" alt="Plugin v3.6.0">
  <img src="https://img.shields.io/badge/Studio_%26_Desktop-4.0_Local-2558d4?style=flat-square" alt="4.0 Studio 与桌面端">
  <img src="https://img.shields.io/badge/Rust-32_Tests-0f766e?style=flat-square" alt="Rust 32 测试">
  <img src="https://img.shields.io/badge/Python_3.12%2B-85_Tests-374151?style=flat-square" alt="Python 85 测试">
  <img src="https://img.shields.io/badge/Vitest-26_Tests-4b5563?style=flat-square" alt="Vitest 26 测试">
  <img src="https://img.shields.io/badge/Lean-4.19.0_可选-146c43?style=flat-square" alt="Lean 4.19.0 可选">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-6b7280?style=flat-square" alt="MIT License"></a>
</p>

<p align="center">
  <a href="README.md">English</a> · <strong>简体中文</strong>
</p>

<h3 align="center">把原典校读、可审计论证、形式化验证与双语学术排版，收敛进同一本地优先工作台。</h3>
<p align="center">五层文献身份 · Unicode 码点级引文 · 11 动作辩论 · Lean 4.19.0 · Figure IR v2 · 沙盒 Notebook</p>

<p align="center">
  <a href="#三条产品线">产品线</a> ·
  <a href="#架构总览">架构总览</a> ·
  <a href="#核心能力矩阵">核心能力</a> ·
  <a href="#studio-40-实机界面">实机界面</a> ·
  <a href="#研究闭环与工作流">研究闭环</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#验证与实测">验证与实测</a> ·
  <a href="#剩余模块与路线图">路线图</a>
</p>

---

**Scriptorium** 是一套面向人文研究与原典校读的本地优先证据型工作台：模型负责辅助理解与起草，确定性工具层强制保证不可变材料快照、**Unicode 码点级精确引文核验**、方法论边界约束、修订失效追踪与人工审定。

## 三条产品线

| 产品线 | 目录 | 状态 | 适用场景 |
| :--- | :--- | :---: | :--- |
| **`3.6.0` MCP / ACP 纯插件** | `scriptorium/` · `integrations/` | 稳定可用 | 直接接入 Codex、Cursor、Claude Code、VS Code、Zed、Qoder 与 DeepSeek Harness，提供 12 个证据锁定的 MCP 工具与只读 4.0 Bridge，无需额外模型密钥 |
| **`4.0` 本地 Studio 与 Rust 运行时** | `crates/` · `apps/host/` · `apps/studio/` | 本地运行 | 完整 12 模块 React 工作台，经 CSRF 保护的 Python Host 直连单写入 Rust SQLite WAL 工作区（`127.0.0.1:43127`） |
| **`4.0` Tauri 2 Windows 桌面端** | `apps/desktop/` | 本机实编 `.exe` | 通过 `cargo tauri build --no-bundle` 构建独立原生可执行文件（`scriptorium-desktop.exe`，`8.4 MB`）；签名安装包待补 |

---

## 架构总览

<p align="center">
  <img src="docs/assets/architecture-4.0.svg" alt="Scriptorium 4.0 四层系统架构与信任边界" width="100%">
</p>

| 层级 | 目录 | 核心职责 |
| :--- | :--- | :--- |
| **3.6.0 插件与 4.0 桥接** | `scriptorium/` · `integrations/` | 12 个 MCP 工具、ACP v1 上下文子集、按工作区隔离的 SQLite 库及严格 `?mode=ro` 只读 4.0 Studio Bridge |
| **4.0 Rust 单写入权威层** | `crates/` | SQLite WAL 事件日志、任务租约与协同取消、幂等回执、分帧 NDJSON IPC 桥接、四协议网关契约、重试/熔断与纯 Rust 回环 HTTP/SSE 执行器 |
| **4.0 受控 Python Host** | `apps/host/` | 回环 CSRF/CSP API、五层 TEI-XML 与 PDF 逐页渲染、FTS5 检索、LCS 对读、`C0–C6` 上下文编译器、`B01–B10` MethodSpec、11 动作辩论、Figure IR v2、CSL/GB/T 7714、Lean 4.19.0、AST 沙盒 Notebook 与出版导出 |
| **4.0 Studio 前端** | `apps/studio/` | 画廊白（`LAB`）与深墨高对比（`INK`）12 模块工作台（`#F6F7F9` × `#FFFFFF` × `#111318` × `#2558D4`）、无障碍确认弹窗、Vitest 与 Playwright E2E |
| **Tauri 2 桌面壳** | `apps/desktop/` | 独立隔离的 Tauri 2 crate，免第三方打包器直接构建桌面外壳 |
| **Obsidian 桥接插件** | `apps/obsidian/` | 可选桌面插件，将所选笔记导出为 `ScriptoriumNotes/1` 三方合并审阅提案 |
| **验证与审计脚本** | `scripts/` · `tests/` | 离线 `G01–G10` 门禁、发布/SBOM/密钥扫描、百炼/Crossref/OpenAlex 实网验收与仓库外 C01 公版原典验收 |

---

## 核心能力矩阵

| 领域 | 已验证能力 |
| :--- | :--- |
| **原典身份与版本校读** | 五层确定性身份卡（`Work → Expression → Witness → Artifact`，`SourceIdentity/1`）、安全 TEI-XML `<pb>` 解析（拦截 `<!DOCTYPE`/`<!ENTITY`）、内容寻址 SHA-256 PDF 逐页预览（区分 `printedPage` 与 `filePage`）、FTS5 三元组检索及逐字 LCS 异文对读 |
| **结构化论证与方法护栏** | 证据感知 `C0–C6` 上下文编译器与内容寻址 `cache_key`（保留 `C3` 反证与 `C4` 原文）、强制 `B01–B10` 护栏 + 实验性 `M01–M07` 方法卡、11 动作结构化辩论协议（`propose` → `synthesize`），支持分支上限与保留未决分歧 |
| **形式化证明与沙盒计算** | 接入本机 **Lean 4.19.0** 的受限命题逻辑验证（`axioms: []`、反例与矛盾前提检出、改主张自动 `stale`）；NetworkX 研究拓扑与修订差异；**AST 白名单 + 代码哈希人工审批**的隔离 `python -I` Research Notebook 计算单元 |
| **可复现图形与双语出版** | **Figure IR v2**（`argument_graph` 与 `version_timeline`），内置 fail-closed SVG 净化器、白名单 TikZ 源码与 SHA-256 审查门禁；Matplotlib 图表与 `render.py` 逐字节重建；**GB/T 7714 / Chicago / APA** 格式化、BibTeX/RIS 导出、**Typst PDF**、**DOCX**、**XeLaTeX** ZIP 工程、四审门禁及私有档案恢复 |
| **学术生态连接器** | 实网验证 **Crossref**（`bibFetch`/`bibApply`/`bibBind` + SDK 检索/元数据）与 **OpenAlex** 单条 DOI 查询；带 SSRF 防护与权利清单（`training`/`publicDistribution` 默认 `false`）的 6 方法 Connector SDK；Zotero 本地/在线协议；Obsidian 三方合并；只读 4.0 MCP Bridge |
| **模型网关、预算与安全** | 四协议（`chat`/`responses`/`messages`/`gemini`）SSE/JSON 归一化、Rust `RetryPolicy` / `CircuitBreaker` / `http_loopback` 执行器、逐次预览授权、`cost=null` 强制对账阻断、CSRF/Origin/Host 403 防护及 CI 集成的 SBOM 与密钥扫描 |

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

| Obsidian 三方笔记合并 | 深墨高对比模式（`LAB` ⇄ `INK`） |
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
| **1. 研究基础** | 项目与馆藏 · 全文检索（FTS5） · 研究图谱 | TXT、MD、DOCX、TEI-XML 与 PDF 文字层双 SHA-256 不可变快照（原始字节 + 清洗正文）；三元组粗筛 + 逐字精确命中 |
| **2. 论证与检验** | 证据与 LCS 对读 · 11 动作辩论 · 形式化证明 · Notebook | 左闭右开 Unicode 区间 `[start, end)`；LCS 逐字异文标色；绑定主张快照的 Lean 4.19.0 证明；AST 门禁 `python -I` 统计单元 |
| **3. 图形与出版** | Figure IR v2 · 中英文独立文稿 · CSL 书目 · Obsidian 合并 | 净化 SVG 与白名单 TikZ；`zh`/`en` 独立保存与 `[[id]]` 覆盖率检查；GB/T 7714 / Chicago / APA；Typst PDF、DOCX 与 XeLaTeX 工程 |
| **4. 治理与审计** | 模型与费用 · 四审门禁 · 修订历史 | 分角色模型配置、预览与逐次授权、`cost=null` 对账阻断、不可变事件日志与非破坏性历史恢复 |

> **学术边界声明：** 方法契约受「构境」「内在批判」「视差」启发，但**引文字面精确匹配不等于观点成立**；形式化证明仅针对所填前提与结论，最终学术裁定与定稿始终由研究者人工完成。

---

## 快速开始

### 路径 A — 启动 Scriptorium 4.0 本地 Studio

环境要求：**Python 3.12+**、**Rust 稳定版**、**Node.js 22.12+ 与 npm**。可选：**Lean 4.19.0**（通过 `SCRIPTORIUM_LEAN` 或 `.scriptorium/tools/` 配置）与 **XeLaTeX**（含 `ctex`、`graphicx`、`geometry`）用于编译导出的 LaTeX ZIP。

**Windows PowerShell：**

```powershell
python -m pip install -r apps/host/requirements.txt
.\studio.ps1 -Rebuild   # 首次构建；之后直接运行 .\studio.ps1
```

**macOS / Linux：**

```sh
python -m pip install -r apps/host/requirements.txt
cargo build --locked -p scriptorium-cli
npm --prefix apps/studio ci && npm --prefix apps/studio run build
python -m apps.host.server
```

服务默认仅监听 `127.0.0.1:43127`，启用会话令牌（`X-Studio`）与严格 CSP（`default-src 'self'`）。凭据仅从启动环境变量读取（`DASHSCOPE_API_KEY`、`OPENALEX_API_KEY`、`MINIMAX_API_KEY`、`ARK_API_KEY`、`SILICONFLOW_API_KEY`、`OPENROUTER_API_KEY`、`ZOTERO_API_KEY`）。详情见 [apps/studio/README.md](apps/studio/README.md) 与 [docs/qwen-acceptance.md](docs/qwen-acceptance.md)。

### 路径 B — 构建独立 Tauri 2 桌面端（Windows）

```powershell
cd apps/desktop
cargo tauri build --no-bundle
# 本机产物（不入库）：src-tauri\target\release\scriptorium-desktop.exe
```

前置依赖与跨平台说明见 [apps/desktop/README.md](apps/desktop/README.md)。

### 路径 C — 安装 3.6.0 MCP / ACP 插件与只读 4.0 Bridge

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate
python -m pip install "git+https://github.com/si126048/scriptorium-agent.git"
python -m scriptorium doctor
python -m scriptorium config --host codex --workspace "D:/Research/my-paper"
```

通过 MCP 只读访问 4.0 Studio 数据库（`?mode=ro`）：

```sh
python -m scriptorium studio-bridge --db "/ABSOLUTE/PATH/TO/studio.db"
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

### 默认离线检查（零密钥、零付费调用）

```sh
# 1. Rust 核心工作区
cargo fmt --all --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked

# 2. Python 插件、Host、发布/SBOM 审计与 G01–G10 门禁
ruff check scriptorium tests scripts apps/host
python -m scriptorium doctor
python -m pytest -q
python scripts/verify-plugin.py
python scripts/verify-release-audit.py
python scripts/verify-studio-gate.py

# 3. Studio 前端
cd apps/studio
npm.cmd run typecheck && npm.cmd run lint && npm.cmd test && npm.cmd run build
npm.cmd run test:e2e && node runtime-smoke.mjs
```

### 显式 Opt-in 实网与外部原典验收脚本

| 脚本 | 开关参数 | 用途与边界 |
| :--- | :--- | :--- |
| `scripts/verify-bailian-acceptance.py` | `--confirm-paid --model <id>` | 使用合成短文对阿里云百炼 DashScope 进行流式实测（需临时环境变量 `DASHSCOPE_API_KEY`） |
| `scripts/verify-connectors-live.py` | `--confirm-network` | 只读实网验证 Crossref 与 OpenAlex DOI，并检测本机 Zotero 7 (`23119`)；零正文外发 |
| `scripts/fetch-c01-public-domain.py` | `--confirm-network --out <dir>` | 将 6 份合法 C01 马克思见证强制下载至 **Git 仓库外**，生成双 SHA-256 `manifest.json` 与 `RIGHTS-MANIFEST.md` |
| `scripts/verify-c01-public-domain.py` | `--corpus <dir>` | 对仓库外合法语料跑通离线 C01 工程验收（FTS5、1845 vs 1888 对读、Lean 4.19、Notebook、导出） |

### 最新实测证据

> 完整 **P0–P6 工作包状态**与 **T01–T22 矩阵**：[docs/roadmap/status.md](docs/roadmap/status.md)。架构决策：[docs/adr/ADRs.md](docs/adr/ADRs.md)。

- **远端 GitHub Actions CI（`34eff65`）：** Run [`51619342319`](https://github.com/si126048/scriptorium-agent/actions/runs/51619342319) — **3/3 全绿**（`plugin` 27s · `offline-runtime` 22s · `studio` 1m39s）。
- **Rust 工作区：** `fmt` / `clippy -D warnings` 通过 · **32/32 测试**通过（含 `http_loopback` 3、`protocol` 6、`reliability` 3、`leases` 3、`ipc` 2）；独立 Tauri 2 crate：`cargo test --lib` **2/2**，已实编 Windows Release `scriptorium-desktop.exe`（`8.4 MB`）。
- **Python 与安全审计：** `ruff` 全绿 · `doctor` 通过 · **85/85 pytest** 通过 · `verify-plugin.py` 通过 · `verify-release-audit.py` 通过（扫描 **211** 个追踪文件，**0** 泄露，自动生成 SBOM）· `verify-studio-gate.py` **G01–G10** 全过（Lean 4.19.0 `verified`）。
- **Studio 前端：** `typecheck` / `lint` / **26/26 Vitest** / `build` / **2/2 Playwright E2E** / `runtime-smoke.mjs` 全过 · **20/20** 双主题（`LAB`/`INK`）截图零溢出、零报错。
- **真实云端烟测（1 家供应商）：** 百炼 `deepseek-v4.1-flash-1214` — **5/5** 流式调用（`1990` in / `2906` out tokens）、4 角色 `2/2` 保留引文标记、`leanCheck=verified`、中英 8 项导出及 `render.py` 逐字节重建。
- **实网书目连接器：** Crossref（`bibFetch`/`bibApply`/`bibBind`、`csl`/`bibtex`/`ris`、SDK 检索/元数据）与 OpenAlex 单条 DOI 查询已**实网验证**；OpenAlex 未认证关键词检索诚实受限于 `daily_budget`（需 `OPENALEX_API_KEY`）；本机 Zotero 7 未开启 `23119` 故跳过。
- **C01 合法语料工程验收：** 仓库外 6 份见证（5 份 Public Domain + 1 份 Carl Manchester 2007 CC BY-SA 4.0 / GFDL 英译，共 `143,591` 字符）全链路通过，含 1845 vs 1888 德文《提纲》真实异文对读、Lean 4.19.0 `verified`、沙盒 Notebook（`6/6`）、四审门禁、中英 PDF/DOCX/LaTeX/ZIP 导出与非破坏性恢复。

---

## 剩余模块与路线图

为保持诚实边界，尚未完成项按**本地工程模块**与**外部 / 人工阻塞项**分列：

### 1. 尚待深化的本地工程模块
- **P1 运行时与网关：** 将云端 TLS 套接字从 Python Host 迁移至 `crates/model-gateway`（回环 SSE 已纯 Rust 实现）；将分帧 IPC Worker 池从探针扩展至完整研究循环；按需接入固定提交 Misaka Adapter。
- **P2 / P3 Studio 体验：** 原生 PDF.js 文本划词高亮层（当前为内容寻址逐页 PNG 预览）；ProseMirror 富文本编辑器；Graphviz 自动布局、PGFPlots 与 Pandoc/citeproc 期刊样式后端；沙盒 Research Notebook 专用 UI 面板。
- **P4 扩展能力：** Lean 一阶逻辑扩展（当前为最多 6 个命题符号 / 8 条前提的受限命题逻辑）；Obsidian Canvas 双向 sidecar；多译本段级人工对齐界面。
- **P6 多用户架构：** PostgreSQL 与对象存储多租户服务端（当前为单用户本机 SQLite）。

### 2. 外部资源与人工门禁项
- **P0-R / P3 学术验证：** 现代版权中文 C01 核定本（《文集》/《全集》）、MEGA² 校勘装置、12–18 张 ReadingCard、36 条微测、人工 `validated` 方法卡及正式人工同行评审。
- **P1 / P4 外部服务：** 除百炼外的其余云端模型供应商实测；OpenAlex 关键词检索（需 `OPENALEX_API_KEY`）；本机 Zotero 7（开启 `127.0.0.1:23119`）/ Web API 与 NCPSSD 真实联调。
- **P3 / P6 安装包签发：** 签名的跨平台 NSIS / WiX / DMG / AppImage 安装包（Windows `.exe` 当前通过 `--no-bundle` 本机实编）。
- **P5 数据集与 LoRA 训练（0%，按计划延后）：** 合规语料治理、双人标注复核、保留集隔离与 GPU LoRA/QLoRA 训练。

> **隐私与安全：** 工作区 SQLite 为未加密的单用户本机文件——切勿对外暴露 `43127` 端口，也严禁将私人书库、研究档案或 API 密钥提交到 Git。

---

## 仓库结构

```text
scriptorium-agent/
├── scriptorium/          # 3.6.0 MCP / ACP 插件与只读 4.0 Studio Bridge
├── integrations/         # 7 种宿主静态配置模板
├── crates/               # 4.0 Rust 工作区（cli / storage / model-gateway）
├── apps/
│   ├── host/             # 4.0 Python 回环 Host（Lean / Notebook / Figure IR / CSL 等）
│   ├── studio/           # 4.0 React + TS 工作台、单测、E2E 与实机截图
│   ├── desktop/          # 独立 Tauri 2 桌面壳（scriptorium-desktop.exe）
│   └── obsidian/         # 可选 Obsidian Bridge 桌面插件
├── docs/                 # 指南、ADR（001–013）、路线图与 SVG 品牌视觉
├── scripts/              # 打包、离线 G01–G10 门禁、审计与实网验收脚本
└── tests/                # 85 个 Python 单元测试与边界校验
```

## 许可与致谢

- 代码采用 [MIT](LICENSE) 许可。历史改编来源与版权声明保留于 [NOTICE](NOTICE) 与 [LICENSE-MISAKA](LICENSE-MISAKA)。
- 方法契约受张一兵「构境」、黑格尔「内在批判」与齐泽克「视差」启发；工具实现不构成对相关理论的最终解释。
