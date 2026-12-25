# Scriptorium 4.0 开发进度与 Gate 验收状态

更新：2026-12-25（本机工程收口完成，改动保留本地待审；此前远端 GitHub Actions CI 已通过：Run [`51620239913`](https://github.com/si126048/scriptorium-agent/actions/runs/51620239913) @ `61eeece`）。

- **修订计划与冻结清单**：[Scriptorium 开发计划 · 2027 上半年（修订版）](development-plan-2027H1.md)
- **最新工程收口验收记录**：[docs/acceptance/4.0-engineering-closure-20261225.md](../acceptance/4.0-engineering-closure-20261225.md)
- **首例真实研究操作指南**：[docs/guides/theses-1845-1888-study-guide.md](../guides/theses-1845-1888-study-guide.md)
- **阶段 3 评测集 v0 指南**：[docs/guides/eval-v0-harness.md](../guides/eval-v0-harness.md)

> **数据与范围声明：** 下表所有 `verified` 结论均仅覆盖**本机临时目录中的合成文本 / 仓库外合法公版及 CC BY-SA 短文本与本地回环 Mock 模型服务**，不含私人书库读取、付费云端 API 调用或正式学术同行评审。**局部工程通过不等于学术阶段全面通过。** C01 现代版权中文核定本、具名人工评审、M07/SupportAssessment 学术复核及 OpenAI 实网调用仍处于 **partial / blocked** 状态。

---

## 本轮工程收口摘要（2026-12-25）

- **`SupportAssessment/1` 与统一定稿门禁（阶段 1a/1b，ADR-014）**：显式建模证据→主张判定（`supports`/`weakens`/`qualifies`/`contextualizes`/`irrelevant` × 5 类主张类型）；模型仅可 `proposed`，独立人工复核方可 `confirmed`（禁主张作者、关联章节作者及人类提出者自审）；`weakens` 反证须 `answered` 或 `preserved`。`domain.check_release(p)` 成为批准、正式导出与历史恢复复审唯一入口；图/书目/关系/问题/冻结/原件篡改/修订均自动失效批准，草稿仍可导出。
- **双语章节工作台 `ChapterDesk` 与精确队列复用**：已完成章节队列由 `chapters.annotate_completed_queues(p)` 在快照只读返回精确 `fingerprintMatch` / `reusable` / `staleReason`；前端优先信任后端字段，通过完整 `runtime-e2e.mjs`（`chapterPlan → ResearchDiscussion → stepPreview/step/decide → chapterSave(queue) → 精确失效 → revise/review → assemble`）。
- **M07 竞争解释研读卡 `ReadingCardDesk`**：手动声明证据类别（不预选 `primary`）、单次写入 `readingSearch`、`readingExtract` 原样传 `hit` 校验摘要、`validated` 恒为 `false`。
- **范围冻结与实验模块默认收起（ADR-015）**：`研究图谱`、`形式化推理`、`科研图形` 从 Studio 顶栏移至左侧栏默认收起的「实验模块」分组（代码与测试保留，跳转自动展开）。
- **文档与评测入口**：修订 ADR-002/004/006、新增 ADR-014/015、清除 `docs/status/remaining-tasks.md` 过期内容、移除 README 硬编码测试计数徽章；新增 `scripts/eval_v0_runner.py`（L1 Unicode 锚点校验 + Wilson 95% CI + L2 Cohen's κ）与《提纲》1845/1888 操作指南。

---

## P0–P6 工作包状态总览

| 阶段 | 工作包 | 状态 | 已验证证据 / 命令 | 尚缺项与阻塞原因 |
| :--- | :--- | :---: | :--- | :--- |
| **P0** | P0-E01–E04 工程审计、ADR-001–015 与文档收口 | `verified` | [审计摘要](../audit/overview.md)、[ADRs](../adr/ADRs.md)、[2026-12-25 收口记录](../acceptance/4.0-engineering-closure-20261225.md) | 本轮未提交推送，远端 CI 待审后跑 |
| **P0** | P0-R C01 授权原典与方法卡 | `partial` | 仓库外 `D:\ai\scriptorium-c01-public-domain` 6 份合法见证（5 PD + 1 CC BY-SA 4.0/GFDL，`143,591` 字符）通过 `verify-c01-public-domain.py` 与 `verify-m07-local.py`（`validated: false`） | 现代版权中文核定本、MEGA² 校勘装置、12–18 张人工研读卡、具名人工复核仍待研究者落实 |
| **P1** | 事件存储、幂等回执、租约、熔断重试与回环 SSE | `verified` | `cargo test --workspace --locked`（`32/32`）、`verify-studio-gate.py` `G06`/`G07` | 云端 TLS 迁入 Rust 已按 [ADR-004](../adr/ADRs.md) 冻结 |
| **P1** | 版本化 Rust↔Python 只读 IPC 探针 | `partial` | `cargo test --test ipc` + `pytest test_runtime_ipc.py` | 按 [ADR-002](../adr/ADRs.md) 不再扩张常驻 IPC 池与 Misaka Adapter |
| **P1** | 上下文编译器、四协议归一化与 OpenAI Responses 入口 | `partial` | `pytest`（`120/120`）；`verify-studio-gate.py` `G05`；`verify-openai-acceptance.py` 离线 Mock 通过；2026-12-24 百炼 `deepseek-v4.1-flash-1214` 5 次流式实测通过 | OpenAI Responses **实网**烟测待用户配置 `OPENAI_API_KEY` 并显式带 `--confirm-paid` 执行 |
| **P2** | 原典五层身份、TEI-XML、PDF 制品仓与 Unicode 引文 | `verified` | `verify-studio-gate.py` `G01`/`G02`、`pytest` | 扫描件 OCR 校正映射与 C01 现代底本待研究者补齐 |
| **P2** | `SupportAssessment/1`、`ReadingCardDesk` (M07) 与 11 动作辩论 | `partial` | `pytest test_support_assessments.py test_reading_cases.py test_dialectic.py`、`SupportDesk.test.tsx`、`ReadingCardDesk.test.tsx`、`runtime-e2e.mjs`、`verify-m07-local.py` | 工程闭环已完成；真实学术证据判定、M07 人工卡片与 `validated` 签名待 Phase 0 完成 |
| **P3** | `ChapterDesk` 双语独立章节、四审与统一定稿导出 | `partial` | `pytest test_chapter_workflow.py`（精确 `reusable`/`fingerprintMatch`）、`ChapterDesk.test.tsx`、`runtime-e2e.mjs`（正反例 + 历史恢复）、`verify-studio-gate.py` `G10` | **阻塞**：首例真实《提纲》1845/1888 双语全文、具名人工评审与打开成品人工排版审读 |
| **P3** | 科研图形与 Figure IR v2（实验模块，默认收起） | `verified` | `verify-studio-gate.py` `G04`/`G10`、`figure_ir.py` / `figures.py` 失效一致性回归 | Graphviz/PGFPlots/Pandoc 期刊样式已按 [ADR-015](../adr/ADRs.md) 冻结 |
| **P4** | 研究图谱、书目冲突、Connector SDK 与 Obsidian 合并（图谱已收起） | `partial` | `G03`/`G08`；2026-12-24 实网验证 Crossref 与 OpenAlex 单条 DOI | OpenAlex 关键词检索需 `OPENALEX_API_KEY`；Zotero 7 本机端口与在线库待用户联调 |
| **P4** | 形式化推理（Lean 4.19.0，实验模块，默认收起） | `verified` | `verify-studio-gate.py` `G09` | 一阶逻辑扩展已按 [ADR-015](../adr/ADRs.md) 冻结 |
| **P5** | 评测集 v0 工程入口 / 训练数据集与 LoRA | `partial` / `blocked` | `scripts/eval_v0_runner.py`（`--self-test`、`pytest test_eval_v0_runner.py` `3/3`） | 真实 36 题（`24 dev / 12 holdout`）与双人盲评待阶段 2 后执行；训练与 LoRA 冻结 |
| **P6** | Studio CI、Tauri 2 本地实编与安全/SBOM 审计 | `partial` | `verify-release-audit.py`（`215` 文件、`0` 泄露）；Tauri 2 本地 `scriptorium-desktop.exe`；`runtime-smoke.mjs` + `runtime-e2e.mjs` | 签名安装包与 PostgreSQL 多用户按修订计划冻结 |

---

## T01–T22 工程与学术测试矩阵

| 编号 | 验收项 | 状态 | 实测命令 / 证据 | 局限与待补 |
| :--- | :--- | :---: | :--- | :--- |
| **T01** | 插件 3.6 MCP 协议与空库启动 | `verified` | `python -m scriptorium doctor`、`python scripts/verify-plugin.py` | 未测 Qoder/DSH/Zed 原生宿主 |
| **T02** | 原典双哈希 + YAML 头排除 | `verified` | `G01`、`pytest test_front_matter.py` | 合成文本验证 |
| **T03** | 篡改/错版警报、阻断与冻结后判定失效 | `verified` | `G01`、`test_support_assessments.py`（`warning`/`freeze` 均失效） | 未做并发写盘压测 |
| **T04** | Unicode 码点切片（含 emoji 与 CJK） | `verified` | `G02`、`evidence.test.ts`、`SupportDesk.test.tsx` | 未做 >4 MB 分段压测 |
| **T05** | 伪造引文 / 错误偏移 / 幻觉标记拦截 | `verified` | `G02`/`G10`、`eval_v0_runner.py` | 不自动判定学术意义误引 |
| **T06** | 竞争主张、结构化质疑与 `weakens` 反证阻断定稿 | `verified` | `G03`、`test_dialectic.py`、`test_support_assessments.py`、`runtime-e2e.mjs` | 论证质量须人工判断 |
| **T07** | 撤销证据 / 修订主张 / 图 / 书目 / 关系 / 章节作者冲突连锁失效 | `verified` | `G01`、`test_support_assessments.py` | 已覆盖全部核心失效路径 |
| **T08** | 逐字 LCS 异文对读（含 1845 vs 1888） | `verified` | `verify-c01-public-domain.py`、`Collation.tsx` | 多重对齐需人工辨析 |
| **T09** | FTS5 三元组全文检索与精确高亮 | `verified` | `verify-c01-public-domain.py`、`runtime-smoke.mjs` | 未做百万字基准 |
| **T10** | 图形 SHA-256 审查门禁与未审图阻断正式导出 | `verified` | `G04`、`test_support_assessments.py`（`formal=True` 阻断） | 人工目检待真实研究完成 |
| **T11** | 中英文稿件草稿标识、独立章节与缺语种阻断 | `verified` | `G10`、`test_chapter_workflow.py`、`runtime-e2e.mjs` | — |
| **T12** | 支持判定 + 四项人工审查 + 统一定稿门禁 | `verified` | `G10`、`test_support_assessments.py`、`runtime-e2e.mjs`（正反例） | **不可**替代真人学术审校 |
| **T13** | Typst PDF、DOCX 与 XeLaTeX 工程导出 | `verified` | `G10`、`verify-c01-public-domain.py` | 无 TeX 环境仅用内置 Typst |
| **T14** | 私有档案导出（含支持判定/章节/研究日志）与脱敏清单 | `verified` | `G10`、`test_chapter_workflow.py`（`summary` 排除私密 JSON） | 私有档案未加密，禁公开 |
| **T15** | 非破坏性历史恢复（清除批准、阻断正式导出、保留草稿导出） | `verified` | `G10`、`test_support_assessments.py`、`runtime-e2e.mjs` | — |
| **T16** | 预算超限、未授权、四协议归一化与 OpenAI Responses 入口 | `partial` | `G05`、`test_transport_protocol.py`、`verify-openai-acceptance.py`（Mock）、百炼 5/5 实测 | OpenAI 实网待用户配置密钥 |
| **T17** | 暂停/恢复幂等回执与 HTTP 409 并发冲突保留输入 | `verified` | `G06`、`SupportDesk.test.tsx`、`ChapterDesk.test.tsx`、`ReadingCardDesk.test.tsx` | 未做强杀断电压测 |
| **T18** | 跨项目隔离与 CSRF / Origin / Host 403 防护 | `verified` | `G07` | 单用户可信本机模型 |
| **T19** | 书目冲突拦截与 Obsidian 三方合并门禁 | `partial` | `G08`、Crossref/OpenAlex DOI 实网历史验证 | Zotero/OpenAlex 关键词待用户配置 |
| **T20** | 研究图谱拓扑分析与关系变更失效批准 | `verified` | `G03`、`test_support_assessments.py` | 中心性不构成学术判断 |
| **T21** | 形式化推理与 Lean 4.19.0 零公理校验 | `verified` | `G09`、`verify-c01-public-domain.py` | 已按 ADR-015 冻结在命题逻辑 |
| **T22** | 完整运行时 E2E、评测入口与 C01 真实学术验收 | `partial` | `runtime-e2e.mjs`、`eval_v0_runner.py`、`verify-c01-public-domain.py` | 真实《提纲》研究、具名人工评审、36 题盲评及本轮提交待完成 |

---

## 本轮收口验证快照（2026-12-25，详见[验收记录](../acceptance/4.0-engineering-closure-20261225.md)）

- Rust：`cargo fmt --all --check`、`cargo clippy --workspace --all-targets --locked -- -D warnings`、`cargo test --workspace --locked`（`32/32`）均 exit `0`。
- Python：`ruff`、`doctor`、`pytest -q`（`120/120`）、`verify-plugin.py`、`verify-release-audit.py`（`215` 文件、`0` 泄露）、`verify-openai-acceptance.py`（离线 Mock）、`verify-m07-local.py`、`eval_v0_runner.py --self-test`、`verify-c01-public-domain.py`、`verify-studio-gate.py`（`G01–G10`）均 exit `0`。
- Studio：`typecheck`、`lint`、`vitest`（`10/10` 文件、`44/44` 用例）、`build`、`runtime-smoke.mjs`、`runtime-e2e.mjs` 及 4 态视觉 QA 均 exit `0`。
