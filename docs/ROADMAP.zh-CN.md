[English](ROADMAP.md) · **简体中文**

# Scriptorium 路线图（4.1+）

本文是面向贡献者与研究者的唯一活跃路线图。2026 年 12 月已清理过时的旧阶段草稿、历史审查记录及内部代理交接文档，保持仓库结构清爽可读。

---

## `v4.1.0-alpha.1` 已交付（2026-12-25）

- **零依赖 Windows 桌面安装包与便携包**：一键 NSIS 安装器（`Scriptorium-Studio-4.1.0-windows-x64-Setup.exe`，约 53 MB）与免安装便携包（约 71 MB），内置 Tauri 2 壳、PyInstaller 独立后端、Rust SQLite WAL 运行时与 Studio 前端，无需安装 Python / Node / Rust。
- **并发多 Agent 研究蜂群引擎（`SwarmDesk`）**：3 阶段并发 DAG（显微考古与词源建档 → 构境论/M03/M07 与反套话对抗 → 并发分节深写与引文自修），内置 `quick`、`deep_adversarial` 与旗舰 **`textology_10k`** 预设。
- **实时 SSE 流式推送、阶段交互推进与随时插话**：鉴权 `POST /api/swarm/stream`，支持「一路跑到底 / 阶段交互推进」切换、运行中插话纠偏与事后单节局部重写。
- **确定性学术工具箱**：`diff_passages`（逐词异文对齐）、`lexicon_register`（共享术语谱系）、`verify_citations`（自动修复 + 硬剔除未知 ID）、`SupportAssessment/1`、M07 研读卡（`validated: false`）与自动生成 `FigureIR/2` 论证图。
- **双模式治理与本机 `.env.local` 密钥金库**：默认「自由蜂群 + 软预算」（可一键切回「严格审计 + 硬门禁」），界面内直配供应商 API Key，仅写入 `<workspace>/.env.local`。
- **18,109 字真实 `textology_10k` 实跑范例**：基于 1845/1888 德语双稿 + 2007 英译实跑 `deepseek-v4.1-flash-1214` + `glm-5.4`（`strictOk: true`、`0` 未知 ID、`36` 次锚点引用、`28` 次原生工具调用、`5,346` 帧 SSE 流）。

---

## 近期优先事项

1. **首例具名人工同行评审双语研究**：结合 MEGA² 校勘装置完成《关于费尔巴哈的提纲》（1845 / 1888）正式学术评审。
2. **语词谱系员调度优化**：保证 `stage1-philologist` 在 `textology_10k` 中尽早调用 `lexicon_register`，让共享术语谱系表在写作前稳定落盘。
3. **跨平台桌面打包**：将 `scripts/build-desktop-bundle.py` 扩展至 macOS 与 Linux（AppImage / DEB）。
4. **PDF.js 原生划词锚定层**：支持直接在 PDF 页面上划词高亮并一键锁定精确引文。
5. **外部生态工作流深化**：完善 Zotero 7、Obsidian 笔记桥接与 OpenAI Responses 原生接口的实网联调体验。
6. **阶段 3 评测（`eval_v0_runner.py`）**：开展 L1/L2 双人盲评（Cohen's κ），量化对比裸模型与证据锚定蜂群的表现。

---

## 暂缓 / 实验性保留模块

保留现有代码与测试（在 Studio 左侧「实验模块」默认收起），暂不投入主线排期：

- Lean 4.19.0 一阶逻辑扩展
- 独立 Research Notebook 前端界面
- PGFPlots / Graphviz / Pandoc 特定期刊排版引擎
- PostgreSQL 多用户服务端部署
- LoRA / 微调训练管线（待阶段 3 基准评测完成后再评估）
