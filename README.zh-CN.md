<p align="center">
  <img src="docs/assets/hero.svg" alt="Scriptorium 4.0 — 精读原典，审慎论证" width="100%">
</p>

<p align="center">
  <a href="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml"><img src="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml/badge.svg" alt="CI 状态"></a>
  <img src="https://img.shields.io/badge/预览版-v4.0.0--alpha.1-2558d4?style=flat-square" alt="预览版 v4.0.0-alpha.1">
  <img src="https://img.shields.io/badge/纯插件-v3.6.0-111318?style=flat-square" alt="纯插件 v3.6.0">
  <img src="https://img.shields.io/badge/离线门禁-G01–G10-0f766e?style=flat-square" alt="离线门禁 G01–G10">
  <img src="https://img.shields.io/badge/许可-MIT-6b7280?style=flat-square" alt="MIT 许可">
</p>

<p align="center">
  <a href="README.md">English</a> · <strong>简体中文</strong>
</p>

<h3 align="center">面向人文原典精读与严谨写作的本地优先证据型工作台。</h3>
<p align="center">模型辅助阅读与起草 · 确定性工具核验 · 最终裁定留给人。</p>

<p align="center">
  <a href="#为什么做-scriptorium">初衷</a> ·
  <a href="#按你的身份开始">快速分流</a> ·
  <a href="#真实学术范例与多模型实测">真实范例</a> ·
  <a href="#studio-40-真实素材实机预览">实机预览</a> ·
  <a href="#5-分钟上手体验">上手体验</a> ·
  <a href="#招募同好与参与共建">招募共建</a> ·
  <a href="#架构总览">架构</a>
</p>

---

## 为什么做 Scriptorium？

通用 AI 对话框很擅长写出流畅的段落，却不擅长守住学术底线：面对多版本、多语种原典时，它经常**编造引文**、**混用版本**、**漏掉反证**，还会把真实的学术分歧“润色”成光滑结论。

**Scriptorium** 用 **4 道本地确定性硬护栏** 把研究过程锁回原文：

1. **精确引文锁定** — 每份导入见证都记录原始字节与清洗正文双 SHA-256 哈希，所有摘录按 **Unicode 码点左闭右开区间** `[start, end)` 锚定；原件被改动立即报警并停用旧引文。
2. **显式支持判定（`SupportAssessment/1`）** — 证据与主张之间不再只是 ID 列表。模型只能“提议”，必须由独立复核人（禁止主张作者、关联章节作者与人类提出者自审）“确认”或“提出异议”；反证（`weakens`）必须记录回应或保留分歧。
3. **中英文独立章节（`ChapterDesk`）** — 中文与英文稿件独立撰写、共用同一套已核验原典证据，支持段落级主张/引文回查、退修说明闭环与后端精确 `reusable`/`fingerprintMatch` 队列复用门禁。
4. **统一定稿指纹与非破坏恢复** — 批准前随时可导出带「未审草稿」标记的文稿；正式定稿必须通过 `check_release`（支持判定已确认、反证已处理、四项人工审查完成、内容指纹一致）。此后任何实质改动或历史恢复都会自动撤销批准。

> **诚实状态（`v4.0.0-alpha.1` 预览版）：** 核心工程闭环已通过离线 `G01–G10`、`runtime-smoke.mjs`、`runtime-e2e.mjs` 与远端 CI，并已完成百炼 4 模型实测与真实 1845/1888 双语草稿范例。正式人工同行评审与 OpenAI 实网烟测仍在推进中。

---

## 按你的身份开始

| 你是… | 推荐入口 | 首次跑通耗时 |
| :--- | :--- | :--- |
| **人文 / 哲学研究者** | 先看 [1845/1888 真实学术范例](examples/theses-1845-1888-showcase/README.zh-CN.md)，启动本地 `4.0` Studio（`.\studio.ps1` / `./studio.sh`） | 约 5 分钟 |
| **MCP / IDE 重度用户** | 直接安装 **`3.6.0` MCP/ACP 纯插件** 接入 Codex、Cursor、Claude Code、VS Code 或 Zed，零额外 API 密钥 | 约 3 分钟 |
| **前后端 / 桌面 / AI 工程师** | 直达 [架构总览](#架构总览)、[CONTRIBUTING.zh-CN.md](CONTRIBUTING.zh-CN.md) 与 [招募共建](#招募同好与参与共建) 方向表 | 约 10 分钟 |

---

## 真实学术范例与多模型实测

**2026-12-25**，我们使用阿里云百炼实测了国内研究者常用的 4 款主流模型（输入材料为合法公版《关于费尔巴哈的提纲》1845 年手稿与 1888 年恩格斯刊本第 3 条真实德文原句），并由 **`deepseek-v4.1-flash-1214`** 分章独立撰写中英双语工作草稿，由 **`glm-5.4`** 担任跨模型独立审稿人。

| 模型 ID | 协议 | 结果 | 引文标记保留 | 输入 / 输出 tokens | 耗时 | 备注 |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `deepseek-v4.1-flash-1214` | Chat SSE | 通过 | `2 / 2` | `406 / 624` | `9.6 s` | 范例主研与双语写作模型 |
| `qwen3.8-flash` | Chat SSE | 通过 | `2 / 2` | `451 / 2136` | `25.9 s` | `2048` 上限下即完整通过 |
| `glm-5.4` | Chat SSE | 通过 | `2 / 2` | `385 / 1712` | `29.4 s` | 担任跨模型独立审稿人 |
| `kimi-k3.1-pro` | Chat SSE | 通过 | `2 / 2` | `476 / 2208` | `47.8 s` | 暴露并修复 `providers.py` 的 `2048` 截断上限（现为 `8192`） |

**直接查看真实生成的双语草稿**（全部诚实标注为**未审草稿**，待人工同行评审；6 条模型提议的 `SupportAssessment/1` 均保持 `proposed`）：

- [范例说明](examples/theses-1845-1888-showcase/README.zh-CN.md) · [中文草稿（`.md`）](examples/theses-1845-1888-showcase/paper-zh-draft.md) · [中文草稿（`.docx`）](examples/theses-1845-1888-showcase/paper-zh-draft.docx) · [纯英文草稿（`.md`）](examples/theses-1845-1888-showcase/paper-en-draft.md) · [脱敏实测账目 JSON](examples/theses-1845-1888-showcase/model-benchmark-20261225.json)

---

## Studio 4.0 真实素材实机预览

以下 4 张主界面截图均来自本机 **Rust + Python + React** 真实栈，加载的是**真实公版 1845 / 1888 德文见证**与**真实调用 `deepseek-v4.1-flash-1214` 的返回结果**（无 Mock 回复、无 API 密钥、无私人书库）。

<p align="center">
  <img src="apps/studio/screenshots/runtime-reader-compare.png" alt="Scriptorium 4.0 双稿并排对照阅读器展示真实 1845 与 1888 德文见证" width="96%">
  <br>
  <sub><b>双稿并排对照视图（1440×900，真实见证）：</b>1845 年手稿与 1888 年恩格斯刊本并排校读，第 3 条精确 Unicode 码点锚点高亮，显式区分 <code>字面吻合 ≠ 学术核准</code>。</sub>
</p>

| 真实模型提议的支持判定（`SupportDesk`） | 真实 DeepSeek 生成章节（`ChapterDesk`） |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-support-desk.png" alt="SupportDesk 展示真实 deepseek-v4.1-flash-1214 提议的待复核支持判定" width="100%"> | <img src="apps/studio/screenshots/runtime-chapter-desk.png" alt="ChapterDesk 展示真实 deepseek-v4.1-flash-1214 生成的第 3 条异文章节与德文引文追踪" width="100%"> |
| <sub>真实 <code>deepseek-v4.1-flash-1214</code> 提议严格停留在<b>待独立人工复核</b>状态，支持筛选、有界滚动、禁自审拦截，左侧「实验模块」默认收起。</sub> | <sub>由 <code>deepseek-v4.1-flash-1214</code> 真实生成的独立章节，内置段落级德文引文与主张回查、引文覆盖计数及未审草稿门禁。</sub> |

<p align="center">
  <img src="apps/studio/screenshots/runtime-obsidian-dark.png" alt="Scriptorium 4.0 深墨高对比模式高亮真实 1845 年德文第 3 条原句" width="92%">
  <br>
  <sub><b>深墨高对比模式（<code>LAB</code> ⇄ <code>INK</code>）：</b>精确高亮 1845 年德文第 3 条包含 <code>oder Selbstveränderung</code> 与 <code>revolutionäre Praxis</code> 的原句。</sub>
</p>

<details>
<summary><b>展开查看实验模块与辅助界面截图（按 ADR-015 在 Studio 默认收起）</b></summary>

| 形式化推理 · Lean 4.19.0 | 研究图谱与拓扑分析 |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-formal-lean.png" alt="形式化推理面板" width="100%"> | <img src="apps/studio/screenshots/runtime-research-graph.png" alt="研究图谱" width="100%"> |

| 科研图形（Matplotlib） | Obsidian 三方笔记合并 |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-figures-png.png" alt="Matplotlib 术语频次图" width="100%"> | <img src="apps/studio/screenshots/runtime-obsidian-threeway.png" alt="Obsidian 三方合并冲突卡片" width="100%"> |

</details>

---

## 5 分钟上手体验

### 启动 `4.0` 本地 Studio

环境要求：**Python 3.12+**、**Rust 稳定版**、**Node.js 22.12+ 与 npm**。可选：**Lean 4.19.0**（`SCRIPTORIUM_LEAN`）与 **XeLaTeX**（用于编译导出的 LaTeX ZIP）。

**Windows PowerShell：**
```powershell
python -m pip install -r apps/host/requirements.txt
.\studio.ps1 -Rebuild   # 首次或更新后；平时直接 .\studio.ps1
```

**macOS / Linux：**
```sh
python3 -m pip install -r apps/host/requirements.txt
./studio.sh --rebuild   # 首次或更新后；平时直接 ./studio.sh
```

服务仅监听 **`http://127.0.0.1:43127/`**（带每会话随机 CSRF 令牌与严格 CSP）。API 密钥为可选项，仅从终端环境变量读取——见 [.env.example](.env.example) 与 [外部联调参考指南](docs/guides/integrations-reference.md)。

### 第一次打开推荐走完这 4 步

1. **导入并对读** — 新建项目，导入两份 TXT/MD/DOCX/TEI-XML/PDF 见证，切换到双稿并排对照阅读。
2. **摘录与支持判定** — 划词锁定 Unicode 精确引文并登记主张，进入 **证据与论证 → `SupportDesk`** 提议关系、体验禁自审拦截，以及用顶部筛选条按「待复核 / 反证待处理 / 已确认」过滤。
3. **章节写作与追踪** — 进入 **文稿与出版 → `ChapterDesk`**，撰写带 `[[引文ID]]` 的独立中英段落，查看段落级主张/证据回查与退修闭环。
4. **草稿导出与定稿门禁** — 随时导出带草稿标记的 Markdown/DOCX/LaTeX；完成支持判定确认与四审后批准定稿，再试试历史恢复自动清除批准。

> 想先在现有 AI 编辑器里试用？前往 [GitHub Releases](https://github.com/si126048/scriptorium-agent/releases) 下载 `scriptorium-3.6.0-py3-none-any.whl`，执行 `python -m pip install scriptorium-3.6.0-py3-none-any.whl`，然后运行 `python -m scriptorium doctor` 与 `python -m scriptorium config --host codex --workspace "/ABS/PATH"`。

---

## 招募同好与参与共建

我们正在寻找真正关心**“可核验人文 AI”**的同好与从业者！欢迎直接提交[「加入共建 / 认领任务」Issue](https://github.com/si126048/scriptorium-agent/issues/new?template=collaborator_join.yml)，或阅读 [CONTRIBUTING.zh-CN.md](CONTRIBUTING.zh-CN.md)。

| 共建方向 | 立即可认领的任务 | 适合背景 |
| :--- | :--- | :--- |
| **人文 / 哲学与方法论同好** | 编写 Phase 0 研读卡（M07/M03）、核对 1845/1888 异文、参与 Stage 3 L1/L2 评分细则与双人盲评 | 哲学、历史、文献学、比较文学（无需写代码） |
| **前端 / 桌面端开发者** | 原生 PDF.js 文本划词层、无障碍与键盘焦点打磨、macOS/Linux 实测与 Tauri 2 打包反馈 | React + TypeScript、Vite、Playwright、Tauri 2 |
| **后端 / 生态开发者** | Zotero 7 / Obsidian 工作流改进、`eval_v0_runner.py` 扩展、CI 稳定性与文档维护 | Python 3.12+、Rust、SQLite |

> **范围纪律（[ADR-015](docs/adr/ADRs.md)）：** 在首例真实双语研究跑通之前，我们刻意**冻结** Lean 一阶逻辑、Notebook 专用 UI、PGFPlots/Graphviz/Pandoc 期刊样式、Rust 云端 TLS 迁移、常驻 IPC 池、PostgreSQL 多用户与 P5 训练/LoRA。

---

## 架构总览

<p align="center">
  <img src="docs/assets/architecture-4.0.svg" alt="Scriptorium 4.0 四层系统架构与信任边界" width="100%">
</p>

<p align="center">
  <img src="docs/assets/evidence-compare.svg" alt="普通 AI 自由发挥 vs Scriptorium 证据链闭环对比" width="96%">
</p>

| 层级 | 目录 | 核心职责 |
| :--- | :--- | :--- |
| **受控 Python Host**（研究语义权威） | `apps/host/` | 领域规则、`SupportAssessment/1`、统一 `check_release`、`ChapterDesk`、M07 研读卡、FTS5、LCS 对读、`C0–C6` 上下文编译器、Lean 4.19.0、出版与 CSRF API |
| **Rust 持久化与并发权威层** | `crates/` | SQLite WAL 事件日志、幂等回执、任务租约、分帧 NDJSON IPC 探针、四协议网关契约、重试/熔断、纯 Rust 回环 HTTP/SSE 执行器 |
| **Studio 前端** | `apps/studio/` | 光学画廊（`LAB` / `INK`）React + TS 工作台，内置 `SupportDesk`、`ChapterDesk`、`ReadingCardDesk` 与默认收起实验模块 |
| **桌面与生态** | `apps/desktop/` · `apps/obsidian/` · `scriptorium/` | 隔离的 Tauri 2 桌面壳（`--no-bundle`）、可选 Obsidian 桥接插件与独立 `3.6.0` MCP/ACP 插件及只读 `?mode=ro` 4.0 Bridge |

<details>
<summary><b>展开查看 <code>3.6.0</code> 插件 12 个 MCP 工具与离线校验命令</b></summary>

| 阶段 | 工具 | 用途 |
| :--- | :--- | :--- |
| **状态与材料** | `research_status` / `source_import` / `sources_list` | 查看工作区边界、导入并列出不可变原典快照 |
| **检索与核验** | `source_search` / `source_read` / `quote_verify` | 全文检索、Unicode 窗口精读与精确引文散列校验 |
| **方法约束** | `research_prepare` | 返回方法契约、写作规范与材料覆盖情况 |
| **论文文稿** | `manuscript_create` / `manuscript_write_section` / `manuscript_read` / `manuscript_restore_section` | 带修订历史与内联引文校验的草稿读写恢复 |
| **导出** | `manuscript_export` | 导出固定修订号 Markdown（含脚注与引文审计） |

```sh
cargo fmt --all --check && cargo clippy --workspace --all-targets --locked -- -D warnings && cargo test --workspace --locked
ruff check scriptorium tests scripts apps/host && python -m scriptorium doctor && python -m pytest -q
python scripts/verify-plugin.py && python scripts/verify-release-audit.py && python scripts/eval_v0_runner.py --self-test && python scripts/verify-studio-gate.py
cd apps/studio && npm run typecheck && npm run lint && npm test && npm run build && node runtime-smoke.mjs && node runtime-e2e.mjs
```

</details>

## 文档导航

- **路线图与治理：** [2027H1 修订计划](docs/roadmap/development-plan-2027H1.md) · [验收矩阵](docs/roadmap/status.md) · [ADRs（001–015）](docs/adr/ADRs.md) · [工程收口记录](docs/acceptance/4.0-engineering-closure-20261225.md) · [更新日志](CHANGELOG.zh-CN.md)
- **实操指南与范例：** [1845/1888 真实学术范例](examples/theses-1845-1888-showcase/README.zh-CN.md) · [《提纲》1845/1888 研究指南](docs/guides/theses-1845-1888-study-guide.md) · [外部联调参考](docs/guides/integrations-reference.md) · [评测集 v0 指南](docs/guides/eval-v0-harness.md) · [Tauri 桌面壳](apps/desktop/README.md)
- **协作与安全：** [CONTRIBUTING.zh-CN.md](CONTRIBUTING.zh-CN.md) · [SECURITY.zh-CN.md](SECURITY.zh-CN.md)

## 许可与隐私

- 代码采用 [MIT](LICENSE) 许可，历史来源声明保留于 [NOTICE](NOTICE) 与 [LICENSE-MISAKA](LICENSE-MISAKA)。
- 本地 SQLite 工作区与私有档案为**未加密单用户文件**——切勿对外暴露 `43127` 端口，严禁提交私人书库、研究档案或 API 密钥。
- 方法契约受张一兵「构境」、黑格尔「内在批判」与齐泽克「视差」启发；工具检查绝不替代人工学术判断。
