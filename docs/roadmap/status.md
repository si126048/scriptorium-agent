# Scriptorium 4.0 开发进度与 Gate 验收状态

更新：2026-12-24（本机 Windows 验证 + **远端 GitHub Actions CI 已通过**：Run [`51590338665`](https://github.com/si126048/scriptorium-agent/actions/runs/51590338665) @ `da5b192`，`offline-runtime` / `plugin` / `studio` 3/3 全绿）。

> **数据与范围声明：** 下表所有 `verified` 结论均仅覆盖**本机临时目录中的合成文本 / 明确公版短文本与本地回环 Mock 模型服务**，不含私人书库读取、付费云端 API 调用或正式学术同行评审。**局部工程通过不等于阶段全面通过。** C01 指定四份原典（《1844 年经济学哲学手稿》《关于费尔巴哈的提纲》核定本、《1857 年导言》《资本论》卷一第一章第四节）的完整授权版本与人工学术评审仍处于 **blocked** 状态。

---

## P0–P6 工作包状态总览

| 阶段 | 工作包 | 状态 | 已验证证据 / 命令 | 尚缺项与阻塞原因 |
| :--- | :--- | :---: | :--- | :--- |
| **P0** | P0-E01–E04 工程审计与 ADR | `verified` | [审计摘要](../audit/overview.md)、[ADR 草案](../adr/ADRs.md)、[插件 3.6 验收](../acceptance/plugin-3.6-20261027.md) | 仅为技术基线审计，不含授权原典准备 |
| **P0** | P0-R C01 授权原典与方法卡 | `partial` | 已通过 `scripts/fetch-c01-public-domain.py` 在仓库外 `D:\ai\scriptorium-c01-public-domain` 拉取 4 部 C01 著作共 6 份合法见证（5 份 Public Domain + 1 份 CC BY-SA 4.0/GFDL 英译，`143,591` 字符，双 SHA-256 与 `RIGHTS-MANIFEST.md`），并由 `scripts/verify-c01-public-domain.py` 完成全链路工程验收（FTS5 / 1845 vs 1888 异文对读 / Crossref 绑定 / 辩论 / FigureIR / Lean 4.19.0 / Notebook / 中英导出与恢复） | 现代版权中文核定本（中央编译局《文集》/《全集》）、MEGA² 校勘装置、12–18 张 ReadingCard、36 条微测与人工 `validated` 方法卡仍待研究者提供与人工完成 |
| **P1** | 事件存储、幂等回执、任务租约、熔断重试、Embedding 与 Rust 回环 SSE（P1-R01/R02/M02/M03） | `verified` | `cargo test --workspace --locked`（**32/32**，含 `protocol.rs` 6、`reliability.rs` 3、`http_loopback.rs` 3 真实 TCP SSE/429/401/302/熔断、`leases.rs` 3、`ipc.rs` 2）；`verify-studio-gate.py` `G06` / `G07` | 云端 TLS 套接字仍位于 Python Host；其余云端供应商实测待授权 |
| **P1** | 版本化 Rust↔Python 只读 IPC（P1-A01） | `partial` | `crates/cli/src/ipc.rs` + `apps/host/ipc_worker.py`；`cargo test --test ipc`（2/2 密钥擦除/`stderr` 隔离/坏帧 fail-closed）+ `pytest test_runtime_ipc.py`（3/3 握手/心跳/取消） | 尚未将全部 Host 操作切至常驻 IPC 池，亦未接入外部固定提交 Misaka Adapter |
| **P1** | 证据感知上下文编译器（P1-C01 / P2-C02） | `partial` | `apps/host/context_compiler.py` + `contextPreview` 接口；`pytest test_context_and_methods.py`（`cache_key` 命中/失效、仅裁剪 C5、保留 C3 反证/C4 原文、超预算拒绝） | LCM 分层历史摘要与大规模语料成本消融仍待扩展 |
| **P1** | 统一流式协议、Mock 可靠性、预算与队列（P1-M02/M03） | `partial` | `pytest`（**59/59**，含 17 项 `test_transport_protocol.py` + 3 项 IPC + 3 项 Context/Method + 2 项辩论 + 12 项 Figure IR/安全校验）；`verify-studio-gate.py` `G05` | **待办**：统一由 Rust 网关承担网络执行（见 [ADR-004](../adr/ADRs.md)）、其余云端供应商限流与异常处理采样 |
| **P1** | 真实云端模型联网验收 | `partial` | 2026-12-24 经授权执行 `scripts/verify-bailian-acceptance.py --confirm-paid --model deepseek-v4.1-flash-1214`（阿里云百炼 DashScope 兼容端点，合成短文）：**5 次流式调用全通**（`1990` input / `2906` output tokens，`probeResult=ok`，`主研`/`审稿`/`中文写作`/`英文写作` 均 `2/2` 保留引文标记，未知费用阻断续调直到人工 `settle`，Lean 4.19.0 `verified`，中英 8 项导出及 `render.py` 重建、`restore` 通过） | 仅完成 **1 家供应商 / 1 个模型**（百炼 `deepseek-v4.1-flash-1214`）工程烟测；其余供应商、真实长文及 C01 正式学术审查仍待验证 |
| **P2** | 原典五层身份、TEI-XML、PDF 制品仓、Unicode 引文与失效检测（P2-L01 / P3-UI02） | `verified` | `sources.py` + `artifacts.py`（内容寻址 SHA-256 PDF 仓与按页渲染，阅读器支持原版 PDF 翻页预览及 `printedPage`/`filePage` 实值）；`pytest`（**74/74**） | 扫描版 OCR 校正映射与 C01 正式底本仍待补齐 |
| **P2** | FTS5 三元组检索、LCS 逐字对读、MethodSpec、11 动作辩论与工作台 | `partial` | `methods.py` + `dialectic.py` + Studio 前端接线（11 动作研讨面板、Figure IR v2 SVG/TikZ 审查面板、`contextPreview` `cacheKey`/方法警示条）；`Vitest`（26/26）/ `test:e2e`（2/2）/ `runtime-smoke.mjs` | PDF.js 原生版面渲染、ProseMirror 富文本编辑器与 Phase 0 `validated` 方法核验待补 |
| **P3** | 科研图形与可复现导出（Figure IR v2） | `verified` | `verify-studio-gate.py` `G04` / `G10`（Matplotlib PNG + `render.py` 逐字节重建 SVG）；`apps/host/figure_ir.py`（`argument_graph` + `version_timeline`、SVG 净化器、白名单 TikZ、SHA-256 审查门禁与 `figureIrZip` 清单） | 仍待补 Graphviz 自动布局、PGFPlots 与沙盒 XeLaTeX TikZ 实编译及人工目检 |
| **P3** | 中英文稿件、CSL/GB/T 7714 格式化、四项审查门禁、实编译与恢复 | `partial` | `verify-studio-gate.py` `G10` + `apps/host/csl_format.py`（`gbt7714` / `chicago-note` / `apa` + BibTeX/RIS + 双射核验）；本机 MiKTeX `xelatex` 中英实编译 exit 0 | **阻塞**：C01 真实双语长篇样稿及外部人工学术审校尚未进行；Tauri 2 与 PDF.js 原生版面渲染待补 |
| **P4** | 研究图谱、书目冲突、Connector SDK、Obsidian 与只读 4.0 MCP Bridge | `partial` | `G03` / `G08`；`academic_connectors.py`（6 方法 + `default_http_transport()` + Crossref/OpenAlex 实包归一化 + SSRF 防护）；2026-12-24 经授权执行 `scripts/verify-connectors-live.py --confirm-network`：Crossref 实网 `bibFetch`/`bibApply`/`bibBind` 及 `csl`/`bibtex`/`ris` 导出、SDK `search`/`get_metadata` 与 OpenAlex 单条 DOI 实网查询均通过（修复 `csl_format.py` 大写 `DOI`/`URL`/`issued` 导出遗漏） | OpenAlex 未认证关键词检索受 `daily_budget` 额度限制（需 `OPENALEX_API_KEY`）；本机 Zotero 7 (`127.0.0.1:23119`) 未运行故跳过；NCPSSD 与 Zotero 在线库仍待用户账号联调 |
| **P4** | 形式化推理（命题逻辑 + Lean 4.19.0） | `verified` | `verify-studio-gate.py` `G09` + 独立复测（本机 Lean 4.19.0：`verified` 空公理依赖、`counterexample`、`inconsistent`、改主张自动 `stale`、ZIP 导出） | 仅限最多 6 个命题符号与 8 条前提的受限命题逻辑；不含一阶逻辑或历史事实认证 |
| **P5** | 训练数据集与许可治理 | `blocked` | 未启动 | 需先具备明确训练许可与人工复核数据；未建训练流水线 |
| **P6** | Studio CI、Tauri 2 桌面实编、安全/SBOM 审计与沙盒 Notebook | `partial` | 远端 CI 3/3 全绿；`cargo tauri build --no-bundle` 实编 `scriptorium-desktop.exe`（8,826,368 B）；`apps/host/notebook.py`（AST 白名单 + 代码哈希人工审批 + `python -I` 隔离执行）；`verify-release-audit.py` 接入 CI | **外部/人工阻塞**：签发 NSIS/WiX/DMG 安装包、C01 授权原典与正式学术评审、PostgreSQL 多用户服务 |

---

## T01–T22 工程与学术测试矩阵

| 编号 | 验收项 | 状态 | 实测命令 / 证据 | 局限与待补 |
| :--- | :--- | :---: | :--- | :--- |
| **T01** | 插件 3.6 MCP 协议与空库启动 | `verified` | `python -m scriptorium doctor`、`python scripts/verify-plugin.py` | 不涵盖未安装的 Qoder / DSH / Zed 原生宿主实测 |
| **T02** | 原典原始文件与正文双哈希 + YAML 头排除 | `verified` | `verify-studio-gate.py` `G01`、`pytest` `test_front_matter.py` | 仅在临时合成 Markdown 验证 |
| **T03** | 馆藏源篡改 / 错版警报与禁止引证/审查 | `verified` | `verify-studio-gate.py` `G01`（篡改后触发 alert、主张 `stale`、阻断 `quote` 与 `review`、`freeze` 恢复） | 未覆盖外部文件系统并发写入压测 |
| **T04** | Unicode 码点切片（含非 BMP emoji 与 CJK） | `verified` | `verify-studio-gate.py` `G02`（`idx_a == 8`）、`apps/studio` `evidence.test.ts` | 未覆盖长卷（>4 MB）分段偏移 |
| **T05** | 伪造引文 / 错误偏移 / 幻觉标记拦截 | `verified` | `verify-studio-gate.py` `G02` / `G10`（拒绝伪造 `quote`、不存在证据 ID 与 `[[0000000000000000]]`） | 不自动判定学术意义上的误引或断章取义 |
| **T06** | 竞争主张、异议与未决争议阻断定稿 | `verified` | `verify-studio-gate.py` `G03`（`disputed` 状态阻断 `approve`） | 异议质量须研究者人工判断 |
| **T07** | 撤销证据自动使关联主张与审查失效 | `verified` | `verify-studio-gate.py` `G01`（`revoke` 后依赖主张标为 `stale`）、`App.test.tsx` | 待补充多级图谱关系与形式化记录连锁失效回归用例 |
| **T08** | 逐字 LCS 异文对读与主张回写 | `verified` | `apps/studio` 实机截图 `06-arguments-collation.png` | 重复字可能存在多种合法对齐 |
| **T09** | FTS5 三元组全文检索与精确高亮 | `verified` | `apps/studio` 实机截图 `04-fulltext.png`、`runtime-smoke.mjs` 链路 | 未做百万字级性能基准 |
| **T10** | Matplotlib 术语频次图与 SHA-256 审查门禁 | `verified` | `verify-studio-gate.py` `G04`（错误哈希被拒，精确哈希通过）、截图 `runtime-figures-png.png` | 尚需在 CI Linux 环境确认中文字体安装与字形覆盖 |
| **T11** | 中英文稿件未审草稿标识与缺语种阻断 | `verified` | `verify-studio-gate.py` `G10`（`未审草稿` / `DRAFT`；缺英文阻断 `approve`） | — |
| **T12** | 四项人工审查（文献/方法/论证/语言）门禁 | `verified` | `verify-studio-gate.py` `G10`（3/4 阻断 `approve`，4/4 通过） | **不可**替代真实人工学术审校 |
| **T13** | Typst PDF、DOCX 与 MiKTeX XeLaTeX 实编译 | `verified` | `verify-studio-gate.py` `G10` + 本机 `xelatex -no-shell-escape -interaction=nonstopmode -halt-on-error main.tex`（中英均 exit 0） | 无 TeX 发行版环境仅可用内置 Typst 生成 PDF |
| **T14** | 私有档案导出、脱敏清单与 `render.py` 离线重建 | `verified` | `verify-studio-gate.py` `G10`（`redacted: true` 清单；`rebuilt.svg == figure.svg`） | 私有档案未加密，禁止公开分发 |
| **T15** | 非破坏性历史恢复（重置审查、保留账目） | `verified` | `verify-studio-gate.py` `G10`（恢复新建修订、`approved=None`、`calls` 与预算保留） | — |
| **T16** | 预算超限、未授权、篡改预览拦截、四协议流式归一化与断流对账 | `partial` | `pytest` `test_transport_protocol.py`（17 项，含 DashScope `reasoning_content`/SSE `id`/截断 `finishReason` 回归）；`cargo test` `protocol.rs`（6/6）；`verify-studio-gate.py` `G05`；**2026-12-24 百炼 `deepseek-v4.1-flash-1214` 实机流式烟测 5/5 通过** | **未覆盖**其余云端供应商在线限流行为、真实账单自动同步与 Rust 原生 HTTP 传输 |
| **T17** | 暂停/恢复幂等回执与 HTTP 409 并发冲突 | `verified` | `verify-studio-gate.py` `G06`、`crates/storage/tests/journal.rs`、`crates/cli/tests/restart.rs` | 未做强制断电与进程强杀压测 |
| **T18** | 跨项目隔离与 CSRF / Origin / Host 403 防护 | `verified` | `verify-studio-gate.py` `G07`（跨项目引用返回 400；非法令牌/Origin/Host 返回 403） | 单用户可信本机模型，不含多租户鉴权 |
| **T19** | 书目冲突拦截与 Obsidian 三方冲突门禁 | `partial` | `verify-studio-gate.py` `G08`（CSL-JSON 冲突阻断 `approve`；Obsidian 冲突未确认返回 400）；2026-12-24 `scripts/verify-connectors-live.py --confirm-network` 实网通过 Crossref（Host + SDK）与 OpenAlex 单条 DOI（`csl`/`bibtex`/`ris` 均含真实 DOI） | OpenAlex 关键词检索需 `OPENALEX_API_KEY`；Zotero 桌面/Web 真实联调待用户开启端口或配置只读密钥 |
| **T20** | 研究图谱拓扑分析、最短路径与修订差异 | `verified` | `verify-studio-gate.py` `G03`、截图 `runtime-research-graph.png` | 中心性仅描述连接结构，不构成学术判断 |
| **T21** | 形式化推理与 Lean 4.19.0 零公理校验 | `verified` | `verify-studio-gate.py` `G09`（`verified`/`counterexample`/`inconsistent` + ZIP） | 无 Lean 的机器优雅降级为 `unavailable` |
| **T22** | Studio 远端 CI、Tauri 打包与 C01 正式学术验收 | `partial` | 远端 GitHub Actions CI 3/3 全绿；Tauri 2 Windows Release `scriptorium-desktop.exe` 已本机实编；C01 6 份公版/CC BY-SA 见证全链路工程验收（`scripts/verify-c01-public-domain.py`）通过（含 Lean 4.19.0 `verified`、Notebook 与中英导出） | 签发 NSIS/WiX/DMG 安装包、现代中文核定本与正式人工学术同行评审仍待完成 |

---

## 本机等价 CI 执行记录（2026-12-24）

```text
# Rust 离线核心
cargo fmt --all --check                                         # PASS (exit 0)
cargo clippy --workspace --all-targets --locked -- -D warnings  # PASS (exit 0)
cargo test --workspace --locked                                 # PASS (21/21, incl. 6 protocol)

# Python 插件、Host 与工程门禁
ruff check scriptorium tests scripts apps/host                  # PASS (0 errors)
python -m scriptorium doctor                                    # PASS (3.6.0, mcp_available=true)
python -m pytest -q                                             # PASS (38/38, incl. 16 transport/SSE/Qwen)
python scripts/verify-plugin.py                                 # PASS (qwen_requested=false)
python scripts/verify-studio-gate.py                            # PASS (G01–G10, synthetic + loopback SSE mock + Lean 4.19.0)

# Studio 前端（apps/studio）
npm.cmd run typecheck                                           # PASS (0 errors)
npm.cmd run lint                                                # PASS (0 warnings)
npm.cmd test                                                    # PASS (26/26)
npm.cmd run build                                               # PASS
npm.cmd run test:e2e                                            # PASS (2/2)
node runtime-smoke.mjs                                          # PASS

# 出版实编译（独立临时目录）
MiKTeX xelatex -no-shell-escape -interaction=nonstopmode -halt-on-error main.tex  # zh/en PASS (1 page each)
```

---

## 历史轮次摘要

- **本地 Studio 联调**：打通 React、Python Host 与 Rust 快照，完成项目创建、馆藏与上传导入、Unicode 摘录、主张回应、规则对读、文稿编辑、导出与历史恢复。
- **Studio 首轮前端交付**：基于合成数据 `studio-demo.json` 与 `FixtureStudioPort` 建立三栏精读界面、失效提示与契约建议（见 [CONTRACT-NOTES.md](../../apps/studio/CONTRACT-NOTES.md)）。
- **P1 第二轮 · 本地稿本核对**：Rust CLI 经本地网关策略与临时 Python 进程核对样本稿本并校验双哈希。
- **P1 第一轮 · 离线验证**：落地 `crates/model-gateway`、`crates/storage` SQLite WAL 事件日志与 `crates/cli` 演示命令。
