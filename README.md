<p align="center">
  <img src="docs/assets/hero.svg" alt="Scriptorium — Read closely. Argue carefully." width="100%">
</p>

<p align="center">
  <a href="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml"><img src="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <img src="https://img.shields.io/badge/Plugin-v3.6.0-b64b27?style=flat-square" alt="Plugin v3.6.0">
  <img src="https://img.shields.io/badge/Studio_%26_Runtime-4.0_Preview-1f333b?style=flat-square" alt="4.0 Preview">
  <img src="https://img.shields.io/badge/Python-3.12%2B-45574b?style=flat-square" alt="Python 3.12+">
  <img src="https://img.shields.io/badge/Rust-Workspace-7b4b32?style=flat-square" alt="Rust Workspace">
  <img src="https://img.shields.io/badge/Studio-React_%2B_TS-2c4a52?style=flat-square" alt="React + TypeScript Studio">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-59534b?style=flat-square" alt="MIT License"></a>
</p>

<h3 align="center">把精读、论证与可修订论文写作，带进你的 Agent 与研究工作台。</h3>
<p align="center">人文原典工具 · MCP 原生工具调用 · ACP 上下文适配 · Rust 离线事件日志 · Studio 双稿对照预览</p>

<p align="center">
  <a href="#架构总览">架构总览</a> ·
  <a href="#scriptorium-40-studio-界面预览">Studio 预览</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#mcp-工具一览">MCP 工具</a> ·
  <a href="#兼容与实际边界">边界说明</a> ·
  <a href="docs/writing.md">论文写作</a> ·
  <a href="docs/roadmap/status.md">4.0 进度</a>
</p>

---

**Scriptorium** 是一套面向人文研究与原典校读的证据型工具体系：宿主模型负责理解与撰写，工具层负责不可变材料管理、**Unicode 码点级精确引文核验**、方法论边界约束以及可持续修订的论文文稿。

> **当前仓库包含两条并行演进的能力线**——请在开始前区分其状态：
> - **✅ 立即可用（`3.6.0` 纯插件）**：Python 编写的 MCP / ACP 工具插件，直接接入 Codex、Cursor、Claude Code、VS Code、Zed 等宿主完成从读原文到导出带脚注论文的完整闭环。
> - **🚧 预览演进（`4.0` 离线运行时与 Studio）**：`crates/` 离线 Rust 运行时（模型网关策略 + SQLite WAL 事件日志 + 本地稿本核对 CLI）与 `apps/studio/` 首轮前端工作台（当前使用合成演示数据 `studio-demo.json`，尚未直连 Rust/Tauri 后端）。

---

## 架构总览

```mermaid
flowchart LR
    subgraph Host["宿主 Agent / 开发者"]
        A["Codex · Cursor · Claude · VS Code · Zed · DSH"]
    end

    subgraph Plugin["✅ 3.6.0 稳定插件（Python）"]
        MCP["MCP stdio / ACP v1"]
        CORE["材料索引 · Unicode 引文核验 · 方法契约 · 文稿修订"]
        DB[(".scriptorium/research.sqlite3")]
        MCP --> CORE --> DB
    end

    subgraph Runtime["🚧 4.0 离线运行时预览（Rust）"]
        GW["crates/model-gateway<br/>离线策略与路由"]
        ST["crates/storage<br/>SQLite WAL 事件日志"]
        CLI["crates/cli<br/>demo / check / research"]
        CLI --> GW
        CLI --> ST
    end

    subgraph Studio["🚧 4.0 Studio 前端预览（React + TS）"]
        UI["三栏校读工作台<br/>双稿对照 · 证据回查 · 失效提示"]
        FX["FixtureStudioPort<br/>(studio-demo.json 合成数据)"]
        UI --> FX
    end

    A <--> MCP
    UI -. 契约待联调 .-> CLI
```

| 层级 | 目录 | 当前状态 | 说明 |
| :--- | :--- | :--- | :--- |
| **3.6.0 插件层** | `scriptorium/` · `integrations/` | ✅ 可直接使用 | 12 个 MCP 工具 + ACP v1 上下文子集，工作区隔离、空库启动、无需第二份模型密钥 |
| **4.0 运行时层** | `crates/` · `apps/host/` | 🚧 离线预览 | Rust 模型网关策略、SQLite WAL 事件重放/幂等预留、本地稿本核对 CLI（当前仅执行 Mock） |
| **4.0 Studio 前端** | `apps/studio/` | 🚧 首轮交接 | 「青宣 · 墨石」低眩光学术工作台，23 项 Vitest 单元测试 + Playwright 验收截图 |

---

## Scriptorium 4.0 Studio 界面预览

面向未来 Tauri 2 桌面端的中文原典精读与校读工作台，采用低眩光 **「青宣 · 墨石」** 学术视觉体系。以下截图均来自仓库内 Playwright 实测输出（当前运行于内存 `FixtureStudioPort` 合成数据）。

<p align="center">
  <img src="apps/studio/screenshots/desktop-1440x900-evidence-highlight.png" alt="Scriptorium 4.0 Studio 双稿并排对照与精确引文高亮" width="96%">
  <br>
  <sub><b>桌面三栏校读视图（1440×900）</b>：双稿并排独立滚动对照 · Unicode 码点精确高亮 <code>引文命中 · 甲稿</code> · 显式区分 <code>字面吻合 ≠ 学术核准</code> 与 <code>费用未知 ≠ ¥0</code>。</sub>
</p>

| 修订失效检测（稿本升级后标记「需复核」） | 紧凑桌面适配（1024×768） |
| :---: | :---: |
| <img src="apps/studio/screenshots/desktop-1440x900-revised-stale.png" alt="稿本修订后旧证据自动标为需复核" width="100%"> | <img src="apps/studio/screenshots/compact-1024x768.png" alt="1024x768 紧凑桌面布局" width="100%"> |
| <sub>乙稿升级为 <code>v2</code> 后，依赖 <code>v1</code> 的证据与主张自动提示「需复核」，避免引用过期版本。</sub> | <sub>无横向溢出、核心操作完整可达；支持 <code>Alt+C / 1 / 2 / 3</code> 键盘快捷键与 <code>≤ 900px</code> 标签页布局。</sub> |

更多交互细节与待联调契约见 [apps/studio/README.md](apps/studio/README.md) · [CONTRACT-NOTES.md](apps/studio/CONTRACT-NOTES.md) · [4.0 开发进度](docs/roadmap/status.md)。

---

## 从原典材料到可修订论文

| 阅读 | 论证 | 写作 |
| :--- | :--- | :--- |
| 主动导入自己选定的原文或节选 | 明确研究问题、主张与自身尺度 | 创建文稿、分章节保存正文 |
| 全文检索、按 Unicode 码点窗口精读 | 区分证据、推论、反例与限制 | 核验引文、保留修订历史与恢复 |
| 书目元数据与实际正文分开记录 | 构境 · 内在批判 · 视差按需调用 | 固定版本导出 Markdown 与脚注证据 |

实际写作闭环：`manuscript_create → manuscript_write_section → manuscript_read / restore → manuscript_export`。每次修订都必须携带当前修订号，防止覆盖并发编辑。

### 方法有边界，论证有依据

- **构境**：还原文本位置、问题关系、概念配置、话语来源、实践条件与阅读者位置；允许竞争性解释。
- **内在批判**：先确立立场自身尺度，再区分事实错误、经验反例、外部批评与内在困难；无有效困难时可以停止。
- **视差**：先排除术语、事实与时期差异，再讨论位置变动和对象位移，保留反驳条件。

方法契约交由宿主模型执行，`research_prepare` 会明确返回「等待宿主推理」。**引文字面精确匹配只代表可定位，不自动证明观点成立。**

---

## 快速开始

### 路径 A：安装 3.6.0 MCP / ACP 插件（立即可用）

需要 Python 3.12+ 与 Git，建议使用独立虚拟环境。首次启动资料库为空，不附带示例论文、推荐书目或密钥。

```sh
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS / Linux: source .venv/bin/activate
python -m pip install "git+https://github.com/si126048/scriptorium-agent.git"
python -m scriptorium doctor
```

生成当前机器的宿主配置片段并合并到对应客户端（`--workspace` 指向已存在的研究目录）：

```sh
python -m scriptorium config --host codex --workspace "D:/Research/my-paper"
```

支持的 `--host`：`codex`、`cursor`、`claude`、`qoder`、`vscode`、`zed`、`dsh`（静态模板见 [integrations](integrations)）。通用 MCP JSON 配置如下，请替换为本机绝对路径：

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

> 插件不需要第二份模型密钥，也不启动 PostgreSQL、Elasticsearch 或常驻后台服务。宿主以 stdio 子进程方式调用，stdout 仅用于协议通信。

#### 让 Agent 开始写作

将原文放入研究目录后，可直接向宿主发出指令：

> 用 Scriptorium 导入我选定的材料，先明确研究问题并检索证据。围绕这些材料写一篇论文：给出摘要、引言、分节论证、反方意见与结论。不要只停在提纲；用文稿工具保存完整章节，引用必须绑定可定位原文。缺失材料和待核实书目明确列出，最后导出 Markdown。

正文使用 `[[cite:1]]` 等标记绑定实际来源，保存时自动核验，导出时转为脚注。重复引文必须提供位置；仅凭书目、未读原文或不存在的引文均会被拒绝保存。详见 [论文写作完整流程与参数](docs/writing.md) · [宿主接入指南](docs/plugin-integration.md) · [从旧版迁移](docs/migration.md)。

<details>
<summary><b>路径 B：体验 4.0 Studio 前端预览与 Rust 离线运行时</b>（点击展开）</summary>

#### 1. 启动 Studio 工作台预览（合成数据）

Windows PowerShell 下使用 `npm.cmd`，macOS / Linux 使用 `npm`：

```powershell
cd apps/studio
npm.cmd ci
npm.cmd run dev        # 启动本地预览
npm.cmd run test       # 运行 23 项 Vitest 单元测试
npm.cmd run build      # 类型检查 + Vite 生产构建
```

#### 2. 运行 Rust 离线工作区与演示

```powershell
cargo fmt --all --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
cargo run -p scriptorium-cli -- check crates/model-gateway/examples/offline.json
cargo run -p scriptorium-cli -- demo demo-local.sqlite3
```

示例仅使用合成数据，默认运行 Mock，不调用任何付费模型接口。完整步骤见 [4.0 开发进度](docs/roadmap/status.md)。

</details>

---

## MCP 工具一览

| 阶段 | 工具 | 用途 |
| :--- | :--- | :--- |
| **状态与材料** | `research_status` | 查看当前工作区、材料数量、已存文稿与执行边界 |
| | `source_import` / `sources_list` | 主动导入并查看不可变原文材料 |
| **检索与核验** | `source_search` / `source_read` | 全文检索、按 Unicode code point 读取文本窗口 |
| | `quote_verify` | 精确摘录、重复消歧与内容散列核验 |
| **方法约束** | `research_prepare` | 返回研究方法契约、写作规范与已覆盖 / 未覆盖材料 |
| **论文文稿** | `manuscript_create` | 创建空白、可修订论文文稿 |
| | `manuscript_write_section` | 保存章节内容，同时校验引文合法性与修订冲突 |
| | `manuscript_read` / `manuscript_restore_section` | 读取章节、查看历史修订、恢复为新修订 |
| **导出** | `manuscript_export` | 导出固定修订号的 Markdown、脚注与证据追踪记录 |

---

## 兼容与实际边界

| 模块 / 接入 | 当前实测状态 |
| :--- | :--- |
| **MCP stdio（Python）** | 主要写作入口，已通过真实 SDK 子进程调用验证 |
| **Codex / Cursor / Claude Code / Qoder / VS Code** | 已提供配置片段与生成器；各宿主的原生加载须在对应客户端内复核 |
| **DeepSeek Harness** | 通过官方 `@deepseek-ai/dsh-mcp-client` 桥接；已提供配置，原生宿主未实测 |
| **ACP v1 / Zed** | 提供上下文 Agent 子集与协议验证；不自带推理模型，不宣称独立完成论文 |
| **4.0 Rust 运行时** | 离线策略路由与 SQLite WAL 事件日志已通过测试；目前仅执行 Mock，尚未接入真实供应商联网与断点断电沙箱 |
| **4.0 Studio 工作台** | 基于合成演示数据 `studio-demo.json` 验收；尚未接入真实 Rust/Tauri 后端、PDF.js、论文编辑器与 DOCX 导出 |

- **材料格式边界**：当前支持 UTF-8 TXT、Markdown、主动提供的文本节选及书目；PDF/OCR、联网发现与 DOCX 转换由宿主已授权工具先行处理后再导入。书目、URI、作者与页码均为使用者提供的元数据，不冒充独立核验。
- **成果定位**：导出论文为**可编辑待审稿**，学术归属、观点支持关系与目标期刊格式仍需人工复核。

---

## 仓库结构与开发校验

```text
scriptorium-agent/
├── scriptorium/          # 3.6.0 MCP / ACP 纯插件与 SQLite 工作区
├── integrations/         # 7 种宿主静态配置模板
├── crates/               # 4.0 离线 Rust 工作区（model-gateway / storage / cli）
├── apps/
│   ├── studio/           # 4.0 前端工作台预览（React + TS + Vitest + Playwright）
│   └── host/             # 开发中的宿主域模块
├── docs/                 # 写作指南、接入文档、路线图、验收记录与品牌资产
├── scripts/              # 打包、插件验证与离线核验脚本
└── tests/                # Python 单元测试与边界校验
```

### 数据与安全

研究材料、正文与历史修订保存在工作区目录下的 `.scriptorium/research.sqlite3`（默认被 `.gitignore` 忽略，不随包分发）。工作区严格隔离，拒绝路径越界，不扫描仓库也不读取旧桌面库。备份时请先停止插件进程，再完整复制 `.scriptorium/` 目录（含可能存在的 WAL 文件）。

### 本地 CI 校验命令

默认校验仅使用临时合成材料，不调用付费 API（与 `.github/workflows/ci.yml` 对齐）：

```sh
# Rust 离线工作区
cargo fmt --all --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked

# Python 3.6.0 插件
python -m pip install -e ".[dev,build]"
ruff check scriptorium tests scripts
python -m pytest -q
python scripts/verify-plugin.py
python scripts/build-plugin.py
```

更多记录：[交付记录](docs/acceptance/plugin-3.6-20261027.md) · [剩余边界](docs/status/remaining-tasks.md) · [4.0 进度](docs/roadmap/status.md)。

---

## 许可与致谢

- 当前代码采用 [MIT](LICENSE) 许可。历史改编来源与版权声明保留于 [NOTICE](NOTICE) 与 [LICENSE-MISAKA](LICENSE-MISAKA)；旧版工作台可从 Git 历史查阅。
- 研究方法受张一兵「构境」、黑格尔「内在批判」与齐泽克「视差」启发；工具实现不构成对相关理论的最终解释。
