[English](CHANGELOG.md) · **简体中文**

# 更新日志

所有重要版本变动均记录于此。版本号遵循语义化规范；带 `-alpha` / `-beta` 后缀的为公开预览版。

## [v4.2.0-beta.1] - 2026-12-26（公开测试版）

- 提供《提纲》离线案例、原文定位、待审稿编辑导出和本地反馈。三份公开见证随包提供，保留来源和译者署名。
- 蜂群启动与局部重写遵守现有预算策略。硬预算限制蜂群使用本机模型，云端逐次预留金额。已有文稿时，重跑生成可对照及另存的候选稿。
- 增加 Windows、macOS 和 Linux 的 x64、ARM64 构建矩阵，统一校验包名、原生架构、校验值及案例版本。实机验收步骤见[公测验收指南](docs/guides/beta-acceptance.zh-CN.md)。

## [v4.1.0-alpha.1] - 2026-12-25（预览版）

> **定位：** 面向所有人文研究者的重大可用性与桌面打包版本。现在无需安装 Python / Node / Rust 即可直接双击安装或解压使用，支持本机 `.env.local` 密钥金库、并发流式研究蜂群，以及面向《回到列宁》式历史文本学的万字级深研工作台。

### 新增
- **并发多 Agent 研究蜂群引擎（`apps/host/swarm.py`、`agent_runner.py`、`swarm_tools.py`）**：3 阶段并发 DAG（显微考古与词源建档 → 构境论/M03/M07 与反套话对抗 → 并发分节深写与引文自修），内置 `quick`、`deep_adversarial` 与旗舰预设 **`textology_10k`**。
- **原生流式工具循环与 Misaka 可插拔接口**：`NativeSwarmRunner` 支持 OpenAI 原生 function calling 与 `<tool_call>` 容错回退、指数退避重试、备用模型自动降级，以及 `MisakaAgentRunner` 检测钩子。
- **确定性学术工具箱**：激活 `diff_passages`（逐词异文对齐）、`lexicon_register`（原语词谱系表）、`verify_citations`（引文自动修复 + 硬剔除未知 ID）、`upsert_claim_and_assessment`、`record_debate`、`save_m07_card` 与自动生成 `FigureIR/2` 论证图。
- **实时 SSE 流式推送、阶段交互推进与随时插话（`SwarmDesk.tsx`）**：鉴权 `POST /api/swarm/stream` 环形缓冲 SSE（支持断线重放与心跳）；一键切换「一路跑到底 / 阶段交互推进」；运行中常驻底部实时插话纠偏输入框；支持单节局部重写与随时导出 `.md`/`.docx`（诚实标明 AI 蜂群初稿）。
- **双模式治理与软预算**：新增 `governanceMode = "autopilot" | "strict"` 与 `budgetPolicy = "soft" | "hard"`，在 `ModelDesk` 与 `SwarmDesk` 提供一键全配，完整保留旧版严格门禁测试兼容。
- **本机 `.env.local` 密钥金库（`saveApiKey`）**：在界面内保存/清除供应商 API Key，绝不写入 SQLite、快照、导出或接口回显。
- **零依赖 Windows 桌面安装包与便携包**：升级 Tauri 2 桌面壳（`apps/desktop/`），支持独立打包目录发现、`CREATE_NO_WINDOW` 无黑窗启动与 `--verify-install` 自检；新增 `scripts/build-desktop-bundle.py`、`scripts/host_entry.py` 与 `scripts/installer.nsi`（内置 `*S-1-15-2-1:(OI)(CI)(RX)` ACL 防护），产出 **`Scriptorium-Studio-4.1.0-windows-x64-Setup.exe`** 与 **`scriptorium-desktop-4.1.0-windows-x64-portable.zip`**。
- **18,109 字真实 `textology_10k` 实跑范例**：基于 1845/1888 德语双稿 + 2007 英译实跑 `deepseek-v4.1-flash-1214` + `glm-5.4`（`strictOk: true`、`0` 未知 ID、`36` 次锚点引用、`28` 次原生工具调用、`5,346` 帧 SSE 流）。

### 修复
- 移除 AI 蜂群初稿声明中的字面双中括号，确保导出 `.md`/`.docx` 恒通过引用校验。
- 软预算模式下隐藏左侧栏红色「待对账」误报徽标。
- 排除 `scipy / pandas / numba / llvmlite` 等无关重依赖，便携包体积瘦身至约 **71 MB**。

### 随附制品
- `Scriptorium-Studio-4.1.0-windows-x64-Setup.exe`、`scriptorium-desktop-4.1.0-windows-x64-portable.zip`、`scriptorium-desktop-4.1.0-windows-x64-SHA256SUMS.txt`
- `scriptorium-3.6.0-py3-none-any.whl`、`scriptorium-3.6.0-plugin.zip`、`manifest.json`

---

## [v4.0.0-alpha.1] - 2026-12-25（预览版）

> **定位：** 面向早期试用与同好招募的首个 4.0 公开预览版。核心工程流程已通过离线 `G01–G10`、`runtime-smoke.mjs`、`runtime-e2e.mjs` 与远端 CI；已补充百炼 4 模型实测与 1845/1888 真实公版语料草稿范例，**正式人工同行评审仍待完成。**

### 新增
- **证据支持判定（`SupportAssessment/1`，ADR-014）**：显式建模 `supports` / `weakens` / `qualifies` / `contextualizes` / `irrelevant` 五类关系与五类主张类型；独立人工复核（禁主张作者、关联章节作者与人类提出者自审）；反证须回应或保留分歧；新增状态筛选条（全部 / 待复核 / 反证待处理 / 已确认）与一键展开/收起。
- **统一定稿指纹门禁**：`domain.check_release(p)` 成为批准、正式导出与历史恢复复审的唯一入口；任何实质改动或历史恢复均自动清除批准，同时保留草稿导出能力。
- **双语章节工作台（`ChapterDesk`）**：中英独立章节编辑、段落级主张与引文回查、后端只读返回精确 `reusable` / `fingerprintMatch` / `staleReason`、退修说明闭环与显式覆盖确认合稿。
- **M07 竞争解释研读卡（`ReadingCardDesk`）**：手动声明证据类别（不预选 `primary`）、单次写入馆藏补证检索、摘要核验摘录（`validated` 恒为 `false`）。
- **范围冻结与实验模块收起（ADR-015）**：研究图谱、形式化推理（Lean 4.19.0）、科研图形移入左侧栏默认收起的「实验模块」分组。
- **端到端验证与阶段 3 评测入口**：新增 `apps/studio/runtime-e2e.mjs` 与离线评测工具 `scripts/eval_v0_runner.py`（L1 Unicode 锚点 + Wilson 95% 置信区间、L2 双人盲评 Cohen's κ）。
- **跨平台启动与纯双语协作文件**：新增 `studio.sh`，拆分纯英文与纯简体中文双版 `README`、`CONTRIBUTING`、`SECURITY`、`CHANGELOG`，补充 Issue/PR 模板、`.github/workflows/release.yml` 与联调/研究指南。

### 变更
- **CI 升级**：GitHub Actions 升级至 Node 24 原生的 `v7` 系列，并将 `runtime-e2e.mjs` 与 `eval_v0_runner.py --self-test` 纳入远端 CI。
- **ADR 修订**：如实更新 ADR-002（Python Host 为研究语义权威、Rust 负责持久化/并发与网关协议）、ADR-004 与 ADR-006。

### 随附制品
- `scriptorium-3.6.0-py3-none-any.whl`、`scriptorium-3.6.0-plugin.zip`、`manifest.json` 与 `SHA256SUMS.txt`。
- 4.0 Studio 与桌面壳本版以源码预览方式提供；签名安装包暂按 ADR-015 延后。

---

## [v3.6.0] - 2026-10-27

- 独立 MCP / ACP 纯插件（12 个证据锁定工具）、专用 SQLite 存储与 7 种宿主静态配置模板。
- 详见 [docs/acceptance/plugin-3.6-20261027.md](docs/acceptance/plugin-3.6-20261027.md)。
