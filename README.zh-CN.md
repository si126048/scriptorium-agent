<p align="center">
  <img src="docs/assets/hero.svg" alt="Scriptorium 4.2 — 精读原典，审慎论证" width="100%">
</p>

<p align="center">
  <a href="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml"><img src="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml/badge.svg" alt="CI 状态"></a>
  <a href="https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1"><img src="https://img.shields.io/badge/发行版-v4.2.0--beta.1-2558d4?style=flat-square" alt="发行版 v4.2.0-beta.1"></a>
  <img src="https://img.shields.io/badge/桌面端-Win_%2F_macOS_%2F_Linux_(x64%2FARM64)-0f766e?style=flat-square" alt="Windows、macOS、Linux x64 与 ARM64 原生包">
  <img src="https://img.shields.io/badge/蜂群-万字文本学_10K-111318?style=flat-square" alt="万字文本学 10K 蜂群">
  <img src="https://img.shields.io/badge/离线门禁-G01–G10-0f766e?style=flat-square" alt="离线门禁 G01–G10">
  <img src="https://img.shields.io/badge/许可-MIT-6b7280?style=flat-square" alt="MIT 许可">
</p>

<p align="center">
  <a href="README.md">English</a> · <strong>简体中文</strong>
</p>

<h3 align="center">面向人文社科的本地优先、证据锚定多 Agent 研究蜂群与文本学工作台。</h3>
<p align="center">蜂群并发查书、对齐异文、对抗立论与深写 · 代码锁定每处引文偏移 · 纠偏与定稿权留给人。</p>

<p align="center">
  <a href="#直接下载桌面版免配环境">下载桌面版</a> ·
  <a href="#核心功能详解">核心功能</a> ·
  <a href="#18109-字万字文本学蜂群实跑展示">万字实跑范例</a> ·
  <a href="#studio-42-真实素材实机预览">实机预览</a> ·
  <a href="#系统架构">系统架构</a> ·
  <a href="#源码启动与构建">源码构建</a> ·
  <a href="#招募同好与参与共建">招募共建</a>
</p>

---

## 直接下载桌面版（免配环境）

无需安装 Python、Node.js 或 Rust —— 前往 [`v4.2.0-beta.1`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) 下载对应系统与 CPU 架构的原生安装包或便携包。所有发行包均内置零密钥《关于费尔巴哈的提纲》离线案例，无需先填 API Key 即可直接体验对读、编辑与双语草稿导出。

| 平台 | 安装包 / 应用包 | 便携免安装包 |
| :--- | :--- | :--- |
| **Windows x64** | [`Scriptorium-Studio-4.2.0-windows-x64-Setup.exe`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (70.6 MB) | [`scriptorium-desktop-4.2.0-windows-x64-portable.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (99.3 MB) |
| **Windows ARM64** | [`Scriptorium-Studio-4.2.0-windows-arm64-Setup.exe`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (63.8 MB) | [`scriptorium-desktop-4.2.0-windows-arm64-portable.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (90.5 MB) |
| **macOS x64（Intel）** | [`scriptorium-desktop-4.2.0-macos-x64.app.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (100.3 MB) | [`scriptorium-desktop-4.2.0-macos-x64-portable.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (100.2 MB) |
| **macOS ARM64（Apple Silicon）** | [`scriptorium-desktop-4.2.0-macos-arm64.app.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (94.9 MB) | [`scriptorium-desktop-4.2.0-macos-arm64-portable.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (94.8 MB) |
| **Linux x64** | [`scriptorium-desktop-4.2.0-linux-x64.deb`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (104.5 MB) | [`scriptorium-desktop-4.2.0-linux-x64-portable.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (132.8 MB) |
| **Linux ARM64** | [`scriptorium-desktop-4.2.0-linux-arm64.deb`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (101.6 MB) | [`scriptorium-desktop-4.2.0-linux-arm64-portable.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (131.0 MB) |
| **独立 MCP / ACP 插件（跨平台）** | [`scriptorium-3.6.0-py3-none-any.whl`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (38.9 KB) | [`scriptorium-3.6.0-plugin.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (224.8 KB) |

各目标均附带对应 `*-SHA256SUMS.txt`，`desktop-manifest.json` 锁定了六平台完全一致的内置离线案例校验值。

> **验证与诚实声明：** 六个原生架构均已通过 CI 构建、原生架构头校验、`--verify-install` 与 `collect-desktop` 校验汇总（`Release artifacts #6`）；Windows x64 已完成本机无密钥 UI 导览、四件草稿导出实查及隔离 4.1→4.2 升级/卸载数据保留测试。其余五平台的实机桌面体验欢迎社区试用反馈，步骤见[公测验收指南](docs/guides/beta-acceptance.zh-CN.md)。所有项目数据库与 API 密钥仅保存在你的本机（仅监听 `127.0.0.1` 回环地址；密钥只写入工作区 `.env.local`，绝不进入项目文件、导出文档或 Git）。蜂群产物均显式标注为**「AI 蜂群初稿 · 待人工审改」**——软件核验绝不替代学术同行评审。

---

## 为什么做 Scriptorium 4.2？

通用 AI 对话框写得流畅却极易失真：面对多版本、多语种原典时会**编造引文**、**混用稿本**、**隐匿反证**、**滑向教科书套话**。而过于繁琐的逐步骤前置审批又会打断研究者的写作心流。

**Scriptorium 4.2** 把两种优势融为一体——**默认开放流畅的并发多 Agent 研究蜂群**，底层由**确定性文献学代码工具**死守原典锚点，内置**零密钥《提纲》离线案例**（1845 德文手稿、1888 恩格斯刊本与 2007 年 Carl Manchester 英译本 PD-release 修订号 `14794076`，导览与证据绑定根据展示材料重建），并保留**可一键切换的严格审稿门禁**：

- **零密钥开箱即用**：在空工作区直接打开《提纲》离线案例，逐条定位第三条三版原文、查看中文长稿、编辑保存、导出中英文 Markdown / DOCX 草稿并保存本地反馈。
- **默认「自由蜂群模式 + 软预算」**：一键启动，实时流式看多个 Agent 并发查原典、跑异文 diff、互相挑刺、分节深写万字稿；中途随时插话纠偏，写完直接事后修改、单节重写并导出 `.md` / `.docx`。
- **按需切换「严格审计模式 + 硬门禁」**：硬预算限制蜂群仅使用本机模型，云端逐次预留金额且未知费用须先对账；单语重跑生成候选稿供对照或另存为独立项目，单节局部重写归档旧版与旧审稿记录并完整保留另一语种稿件及审稿状态。

---

## 核心功能详解

### 1. 原典精确锚定与多版本校读
- 支持导入 **PDF、TEI-XML、DOCX、TXT、Markdown**，自动生成原始字节与清洗正文双 SHA-256 散列与五层 `SourceIdentity/1` 身份卡（`Work → Expression → Witness → Artifact`）。
- 每条摘录按 **Unicode 码点左闭右开区间** `[start, end)` 锚定，区分印刷页与 PDF 文件页双标；原件改动立即触发篡改警报并停用依赖引文。
- 双稿并排对照阅读器（例如 1845 年手稿 vs 1888 年恩格斯刊本），任意脚注一键回跳原典精确句段。

### 2. 并发多 Agent 研究蜂群（`SwarmDesk`）
- **内置 3 套研究预设**：
  - **`quick`（快速论文）**：4 节并发写作，约 3,000–4,500 字，适合快速验题。
  - **`deep_adversarial`（跨模型深度对抗）**：5 节深度论证 + 独立反方模型挑刺 + M07 竞争解释 + 自动论证图，约 5,000–7,000 字。
  - **`textology_10k`（万字文本学辨析 · 旗舰预设）**：面向《回到列宁》式历史文本学深研——三层版本显微 diff、原语词谱系表、构境论/M03 症候阅读、反套话审校，分 **7 个微距论证节并发深写**，目标 10,000–12,500+ 字。
- **3 阶段并发 DAG 流水线**：
  1. **显微考古与词源建档**：并发 `文本考古员` 与 `语词谱系员` 自主调用 `list_sources`、`search_sources`、`read_passage`、`diff_passages`、`extract_evidence` 与 `lexicon_register`。
  2. **构境对抗与大纲规划**：并发 `构境与症候分析员`（M03）与跨模型 `反套话审稿人`（如 `deepseek-v4.1-flash-1214` 对抗 `glm-5.4`）生成主张、质疑、M07 研读卡（`validated: false`）、`SupportAssessment/1` 提议、`FigureIR/2` 论证图与章节大纲。
  3. **并发分节深写与引文自修**：按节并发撰写中文、英文或中英双语全文；每节自动过 `verify_citations` 核验，发现异常引文 ID 自动修复或硬剔除。
- **实时 SSE 流式推送、阶段交互推进与随时插话**：通过鉴权 `POST /api/swarm/stream` 环形缓冲流推送每个 Agent 的逐字输出与工具调用徽标；支持「一路跑到底」与「阶段交互推进（第 1/2 阶段后自动驻停确认）」自由切换；运行中随时通过底部输入框**插话纠偏**，完成后支持**单节局部重写**与断点续跑。
- **容错执行器与 Misaka 钩子**：`NativeSwarmRunner` 支持原生 OpenAI function calling 与 `<tool_call>` 容错回退、指数退避重试及备用模型自动切换；预留 `MisakaAgentRunner` 可插拔接口。

### 3. 确定性学术工具箱
- **`diff_passages`**：Python 精确计算两版本间的 `[-删-]` / `{+增+}` 逐词异文与相似度，杜绝模型肉眼猜异文。
- **`lexicon_register`**：维护全篇共享原语词谱系表，统一核心术语与中英译法。
- **`verify_citations`**：保障最终稿件零编造 `[[16位ID]]` 引文标记。
- **`SupportAssessment/1`（`SupportDesk`）**：显式管理 `supports / weakens / qualifies / contextualizes / irrelevant` 支持/削弱关系与独立复核。
- **`ReadingCard/1`（M07 `ReadingCardDesk`）**：竞争解释与反证缺口对照矩阵，手动声明证据类别（`validated` 恒为 `false`）。
- **`FigureIR/2`**：自动生成净化 SVG / 白名单 TikZ 论证关系图。

### 4. 双模式治理与软预算控制
- **默认「自由蜂群 + 软预算」**：支持单模型一键全包（可选覆盖反方审稿模型），取消单步弹窗确认与未知单价锁死，实时展示 Token 与调用统计，随时导出 `.md` / `.docx`。
- **可选「严格审计 + 硬门禁」**：保留逐次授权、预算预留上限、`check_release` 指纹绑定、四项人工审查与历史恢复失效机制。

### 5. 中英文独立章节与学术出版直出
- 中文与英文独立撰写（`ChapterDesk`），共用同一套已核验原典证据池，提供段落级引文追踪、退修闭环与后端精确 `reusable` / `fingerprintMatch` 校验。
- 一键导出 **Markdown、DOCX、LaTeX、Typst、BibTeX、RIS、CSL-JSON（`GB/T 7714`、`Chicago`、`APA`）、Obsidian 笔记包与 GraphML**，自动生成连续脚注并支持 `Crossref` / `OpenAlex` / `Zotero` 连接器。

### 6. 本地隐私、`.env.local` 密钥金库与 15 家模型生态
- 内置 **15 家主流供应商**、统一 4 协议流式底层（`chat` / `responses` / `messages` / `gemini`），开箱支持 DeepSeek、阿里云百炼/Qwen、GLM、Kimi、MiniMax、豆包 Ark、硅基流动、OpenRouter、OpenAI、Anthropic、Gemini 及本机 Ollama / vLLM / llama.cpp / LM Studio。
- 界面内直配 API Key，仅写入 `<workspace>/.env.local`，绝不进入项目库、导出稿或 Git。
- 提供 **Tauri 2 桌面壳**（无黑窗、`--verify-install` 自检）与独立 **`3.6.0` MCP/ACP 纯插件**（12 个工具）。

---

## 18,109 字万字文本学蜂群实跑展示

**2026-12-25**，我们在**真实公版见证文本**（马克思《关于费尔巴哈的提纲》1845 德语稿本、1888 恩格斯刊本、2007 英译本）上实跑 `textology_10k` 蜂群（`deepseek-v4.1-flash-1214` 主研/考古/深写 + `glm-5.4` 跨模型反套话审稿）：

| 实测指标 | 真实结果 |
| :--- | :--- |
| 完成状态与总耗时 | `completed` · **`300.1 秒`**（`0` 重试 / `0` 降级 / `0` 未知用量） |
| 产出篇幅 | **`18,109` 纯正文字**（原始草稿 `19,682` 字符，共 **7 节**，每节 `2,144–3,125` 字） |
| 引文核验 | **`strictOk: true`** · `0` 未知 ID · `0` 格式错误 · **`36` 次真实原典锚点引用** |
| 实时流与工具调用 | **`5,346` 帧 SSE `token` 流** · **`28` 次原生 `tool_call / tool_result`** |
| 自动联动产物 | `5` 证据锚点 · `5` 主张 · `9` 条 `SupportAssessment (proposed)` · `1` 张 M07 研读卡 · `1` 张 `FigureIR/2` 论证图 |
| Token 用量 | `125,245` 输入 / `52,834` 输出（`12` 次调用） |

> **亮点发现**：蜂群并没有盲从我们输入的假说，而是直接回到 1845 年德文见证原句，**主动纠偏了预设假说**——指出 `Selbstveränderung` 与 `revolutionäre Praxis` 在该 1845 稿本中已原样存在，1888 刊本真正的症候在于句法重排、修饰语压缩与显题化，而非从无到有的词项增加。

**直接查看真实生成成果**（`AI_DRAFT_PENDING_HUMAN_REVIEW`）：
- [范例总览](examples/theses-1845-1888-showcase/README.zh-CN.md) · [`textology-10k-zh.md`](examples/theses-1845-1888-showcase/textology-10k-zh.md) · [`textology-10k-zh.docx`](examples/theses-1845-1888-showcase/textology-10k-zh.docx) · [`textology-10k-report.json`](examples/theses-1845-1888-showcase/textology-10k-report.json)
- 此前百炼 4 模型对比（`deepseek-v4.1-flash-1214`、`qwen3.8-flash`、`glm-5.4`、`kimi-k3.1-pro`）与双语工作草稿：[`paper-zh-draft.md`](examples/theses-1845-1888-showcase/paper-zh-draft.md) · [`paper-en-draft.md`](examples/theses-1845-1888-showcase/paper-en-draft.md) · [`model-benchmark-20261225.json`](examples/theses-1845-1888-showcase/model-benchmark-20261225.json)

---

## Studio 4.2 真实素材实机预览

以下截图全部采集自本机 **Rust + Python + React** 真实栈，加载的是**真实公版马克思德文见证**与**真实百炼模型返回结果**（无 Mock、无密钥、无私人书库）。

| 并发研究蜂群工作台（`textology_10k`） | 18,109 字成稿列表与局部重写 |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-swarm-desk.png" alt="Scriptorium 4.1 蜂群启动台、预设选择、本机密钥金库与已完成三阶段流水线" width="100%"> | <img src="apps/studio/screenshots/runtime-swarm-results.png" alt="Scriptorium 4.1 蜂群并发写作卡片、一键导出与单节局部重写" width="100%"> |
| <sub>三套预设（快速 / 深度对抗 / 万字文本学）、单模型一键全配、可选跨模型反方审稿、本机 <code>.env.local</code> 密钥金库，以及清爽的软预算侧栏状态。</sub> | <sub>并发 DeepSeek 写作节卡片（单节 2,100–3,100 字）、一键导出 MD/DOCX 与事后单节局部重写入口。</sub> |

<p align="center">
  <img src="apps/studio/screenshots/runtime-reader-compare.png" alt="Scriptorium 双稿并排对照阅读器展示真实 1845 与 1888 德文见证" width="96%">
  <br>
  <sub><b>双稿并排对照阅读器（1440×900）：</b>1845 年手稿与 1888 年恩格斯刊本并排校读，精确 Unicode 码点锚点高亮，显式区分 <code>字面吻合 ≠ 学术核准</code>。</sub>
</p>

| 真实模型提议的 `SupportDesk` | 真实 DeepSeek `ChapterDesk` |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-support-desk.png" alt="SupportDesk 展示真实模型提议的支持判定" width="100%"> | <img src="apps/studio/screenshots/runtime-chapter-desk.png" alt="ChapterDesk 展示德文引文追踪" width="100%"> |

<details>
<summary><b>展开查看深墨暗色模式与实验模块截图</b></summary>

<p align="center">
  <img src="apps/studio/screenshots/runtime-obsidian-dark.png" alt="深墨模式高亮真实 1845 德文第 3 条" width="92%">
</p>

| 形式化推理 · Lean 4.19.0 | 研究图谱与拓扑分析 |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-formal-lean.png" alt="形式化推理面板" width="100%"> | <img src="apps/studio/screenshots/runtime-research-graph.png" alt="研究图谱" width="100%"> |

| 科研图形（Matplotlib） | Obsidian 三方笔记合并 |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-figures-png.png" alt="Matplotlib 术语频次图" width="100%"> | <img src="apps/studio/screenshots/runtime-obsidian-threeway.png" alt="Obsidian 三方合并卡片" width="100%"> |

</details>

---

## 系统架构

<p align="center">
  <img src="docs/assets/architecture-4.0.svg" alt="Scriptorium 系统架构与信任边界" width="100%">
</p>

<p align="center">
  <img src="docs/assets/evidence-compare.svg" alt="普通 AI 自由发挥 vs Scriptorium 证据链闭环对比" width="96%">
</p>

| 层级 | 目录 | 核心职责 |
| :--- | :--- | :--- |
| **蜂群与受控 Python Host** | `apps/host/` | `swarm.py` 并发 DAG 与 SSE 广播、`agent_runner.py`（原生工具循环 + Misaka 钩子）、`swarm_tools.py`（`diff_passages` / `lexicon_register` / `verify_citations`）、`SupportAssessment/1`、`ChapterDesk`、M07 研读卡、FTS5、出版与 `.env.local` 金库 |
| **Rust 持久化与运行时** | `crates/` | SQLite WAL 事件日志、幂等回执、任务租约、分帧 NDJSON IPC 探针、四协议网关契约、重试/熔断、纯 Rust 回环 SSE 执行器 |
| **Studio 前端** | `apps/studio/` | 光学画廊（`LAB` / `INK`）React + TS 工作台，内置 `SwarmDesk`、`SupportDesk`、`ChapterDesk`、`ReadingCardDesk` 与默认收起实验模块 |
| **桌面端与生态** | `apps/desktop/` · `scripts/` · `scriptorium/` | Tauri 2 桌面壳（`--verify-install`、`CREATE_NO_WINDOW`）、PyInstaller + NSIS 打包器（`build-desktop-bundle.py`）、可选 Obsidian 插件与独立 `3.6.0` MCP/ACP 纯插件 |

---

## 源码启动与构建

环境要求：**Python 3.12+**、**Rust 稳定版**、**Node.js 22.12+ 与 npm**。可选：**NSIS**（打 `Setup.exe`）、**PyInstaller**（打便携包）、**Lean 4.19.0**、**XeLaTeX**。

```powershell
# Windows PowerShell — 从源码启动 Studio
python -m pip install -r apps/host/requirements.txt
.\studio.ps1 -Rebuild

# 按当前系统与 CPU 架构构建原生桌面包与便携包（例如 windows-x64 / macos-arm64 / linux-x64）
python scripts/build-desktop-bundle.py --target windows-x64
node apps/studio/demo-smoke.mjs output/scriptorium-desktop-4.2.0-windows-x64
```

```sh
# macOS / Linux — 从源码启动 Studio
python3 -m pip install -r apps/host/requirements.txt
./studio.sh --rebuild
```

```sh
# 全量离线校验命令
cargo fmt --all --check && cargo clippy --workspace --all-targets --locked -- -D warnings && cargo test --workspace --locked
cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml
ruff check scriptorium tests scripts apps/host && python -m scriptorium doctor && python -m pytest -q
python scripts/verify-plugin.py && python scripts/verify-release-audit.py && python scripts/eval_v0_runner.py --self-test && python scripts/verify-studio-gate.py
cd apps/studio && npm run typecheck && npm run lint && npm test && npm run build && node runtime-smoke.mjs && node runtime-e2e.mjs
```

---

## 招募同好与参与共建

诚邀关心**“可核验人文 AI”**的同好与从业者加入！欢迎提交[「加入共建 / 认领任务」Issue](https://github.com/si126048/scriptorium-agent/issues/new?template=collaborator_join.yml)，或先读 [CONTRIBUTING.zh-CN.md](CONTRIBUTING.zh-CN.md)。

| 共建方向 | 立即可认领的任务 | 适合背景 |
| :--- | :--- | :--- |
| **人文 / 文本学同好** | 审读万字蜂群样稿、编写 M07/M03 研读卡、核对多版本异文与参与 L1/L2 盲评细则 | 哲学、历史、文献学、比较文学（无需写代码） |
| **前端 / 桌面端工程师** | 打磨 `SwarmDesk` 实时可视化、PDF.js 划词锚定、macOS/Linux 桌面构建与无障碍优化 | React + TypeScript、Vite、Playwright、Tauri 2 |
| **Agent / 后端工程师** | 优化 `lexicon_register` 调度、可选 Misaka-Agent 接入、Zotero 7 / Obsidian 真实工作流与 CI | Python 3.12+、Rust、SQLite |

## 文档导航与社区

- **规划与记录**：[路线图（4.2+）](docs/ROADMAP.zh-CN.md) · [ADRs（001–016）](docs/adr/ADRs.md) · [更新日志](CHANGELOG.zh-CN.md)
- **指南与范例**：[公测验收指南](docs/guides/beta-acceptance.zh-CN.md) · [1845/1888 实跑范例](examples/theses-1845-1888-showcase/README.zh-CN.md) · [《提纲》1845/1888 研究指南](docs/guides/theses-1845-1888-study-guide.md) · [外部联调参考](docs/guides/integrations-reference.md) · [评测集 v0 指南](docs/guides/eval-v0-harness.md) · [Tauri 桌面壳](apps/desktop/README.md)
- **协作与安全**：[CONTRIBUTING.zh-CN.md](CONTRIBUTING.zh-CN.md) · [SECURITY.zh-CN.md](SECURITY.zh-CN.md)

## 许可与隐私

- 代码采用 [MIT](LICENSE) 许可，历史来源声明见 [NOTICE](NOTICE) 与 [LICENSE-MISAKA](LICENSE-MISAKA)。
- 本地 SQLite 工作区与 `.env.local` 为**未加密单用户文件**——切勿对外暴露 `43127` 端口，严禁提交私人书库、研究档案或 API 密钥。
- 方法契约受张一兵「构境」、黑格尔「内在批判」与齐泽克「视差」启发；工具检查绝不替代人工学术判断。
