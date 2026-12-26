[English](ROADMAP.md) · **简体中文**

# Scriptorium 路线图（4.2+）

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

## `v4.2.0-beta.1` 已发布（2026-12-26）

[`v4.2.0-beta.1` 发布页](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) · [公测验收指南](guides/beta-acceptance.zh-CN.md)

- **六平台原生桌面发行包与插件**：发布 Windows、macOS、Linux 各 x64 与 ARM64 安装包/便携包（`Setup.exe` / `.app.zip` / `.deb` + `portable.zip`）、独立 `3.6.0` MCP/ACP 插件、各平台 `SHA256SUMS.txt` 与 `collect-desktop` 汇总的 `desktop-manifest.json`（`Release artifacts #6` 全绿，`Main CI #86` 全绿）。
- **零密钥《提纲》离线案例**：随包提供 1845/1888 两份德文见证与 2007 年 Carl Manchester 英译本（Wikisource 修订号 `14794076`），保留来源、译者署名与正文哈希；导览和证据绑定按展示材料重建，支持原文回查、中文长稿、编辑保存重启恢复、四件草稿导出与本地反馈。
- **预算与双语保护**：硬预算限制蜂群仅使用本机模型，云端逐次预留金额且未知费用须先对账；单语重跑生成可对照及另存独立项目的候选稿；单节重写归档旧版与旧审稿记录，完整保留另一语种稿件及审稿状态。
- **实机验证状态**：Windows x64 已完成本机无密钥 UI 验收、四件导出实查与隔离 4.1→4.2 升级/卸载数据保留验证；其余五平台实机桌面复核开放社区试用反馈。

## 后续交付顺序

1. **4.3 个人文献研究**。从 PDF 或 Zotero 导入，页级绑定引文并回查原页。扫描/混合 PDF 默认本地全书识别，疑难页支持手动选择与多引擎比对（云端需显式授权并写明页码、服务与费用）。保留原图、初始识别与人工校订历史及按页版本，校订仅将受影响引文标为待复核，未变页保持可定位，并验证双语导出。
2. **4.4 学术评测与审稿**。同一批材料先匿名盲评（至少两位独立评分，锁定前互不可见），锁定独立评分后再交同行审稿、分歧裁决与修订回应。工程侧维护可复算定位准确率、95% 置信区间与一致性工具——已排入修复 `scripts/eval_v0_runner.py`（`evaluate_l2`）在全员同选单一类别（`1 - pe == 0`）时将无定义 Cohen's κ 记为 `1.0` 的边界问题及回归测试。学术判断由项目负责人及同行本人完成。
3. **4.5–5.0 建议方向**。以《提纲》为首个双语审稿案例，逐步完善可恢复的研究档案、方法说明、公开案例和贡献指南。

## 暂缓 / 实验性保留模块

保留现有代码与测试（在 Studio 左侧「实验模块」默认收起），暂不投入主线排期：

- Lean 4.19.0 一阶逻辑扩展
- 独立 Research Notebook 前端界面
- PGFPlots / Graphviz / Pandoc 特定期刊排版引擎
- PostgreSQL 多用户服务端部署
- LoRA / 微调训练管线（待阶段 3 基准评测完成后再评估）
