# 4.0 架构决策草案

状态为提议。依据为 [3.6 源码审计](../audit/overview.md)、[Misaka 适配审计](../audit/misaka-integration.md)、[资料库试读](../audit/overview.md#资料库试读) 和 [模型接口清单](../audit/providers.md)。以下技术细节需要验证，产品验收标准沿用已批准的规划。

| 编号 | 背景和拟议取舍 | 代价与通过条件 |
|---|---|---|
| 001 迁移 | 保留 3.6 插件及协议测试，新建独立 4.0 数据库。避免就地改旧库 | 需要导入映射。旧库哈希不变，重复导入无重复文献 |
| 002 进程 | Rust 独占调度，Python Worker 走带版本号的 stdio JSONL，避免同时启用 Misaka 研究调度。P1-R02 与 P1-A01 已在 `crates/storage` 落地耐久任务租约/心跳/超时重租/协同取消事件，在 `crates/cli/src/ipc.rs` 与 `apps/host/ipc_worker.py` 落地 `schema_version=1` NDJSON 只读 Worker 握手、心跳、`stderr` 日志隔离及密钥环境变量全擦除 | 仍待将研究循环全部迁移到统一 Rust 调度器并接入可选 Misaka 固定提交 Adapter |
| 003 存储 | SQLite 单写入，追加事件和定期快照，先不引入数据库服务 | 测试重复事件、断电、恢复、备份还原与跨项目隔离 |
| 004 网关 | 统一任务与语义事件协议，保留原生适配差异。配置只保存凭据引用。已对齐四协议 SSE/JSON 归一化、只读 `ToolProposal`、`partial`/`cost=None` 语义；在 `crates/model-gateway` 落地 `RetryPolicy`、`CircuitBreaker`、`embedding::IndexSpec` 校验及纯 Rust 回环 HTTP/1.1 SSE 执行器 `http_loopback.rs`（禁 `3xx` 重定向与非回环地址，直接对接 `StreamAccumulator`） | 云端 TLS 套接字仍位于 Python Host；7 大云端实机限流采样待授权 |
| 005 原典 | 原始字节和清理后正文分开哈希，版本、页码和 Unicode 码点建立映射。P2-L01 已在 `apps/host/sources.py` 落地五层确定性身份卡（`Work → Expression → Witness → Artifact`、`SourceIdentity/1`）、印刷页与 PDF 文件页双标（`printedPage` / `page`），以及拦截 `<!DOCTYPE`/`<!ENTITY` 的安全 TEI-XML 导入（解析 `<pb n="..."/>` 偏移） | 仍待补扫描版 OCR 校正映射与多译本段级人工对齐界面 |
| 006 研讨 | 主张、证据、异议和修订独立保存，方法未经学术核验保持候选。P2-ME01 已在 `apps/host/methods.py` 落地 `B01–B10` 强制护栏与 `M01–M07` 实验性 `MethodSpec`；P2-D01 已在 `apps/host/dialectic.py` 落地 11 动作结构化研讨协议（`propose` 至 `synthesize`）、研究分支上限、`no_increment` 停止判据、同模型非独立赞同警示及保留未决分歧 | 改题与发布需人审；Phase 0 研读卡与人工核验完成前方法不得标 `validated` |
| 007 上下文 | 按授权和证据依赖取片段，缓存键包含版本与权限。P1-C01/P2-C02 已在 `apps/host/context_compiler.py` 落地 `C0–C6` 分层 `ContextPack`、内容寻址 `cache_key`、仅裁剪 `C5` 待审意见并保留 `C3` 反证/`C4` 原文、以及 `contextPreview` 只读接口 | 预算低于必选层 `C0–C4` 时 fail closed；LCM 分层历史摘要与撤权自动清外部缓存仍待扩展 |
| 008 图形 | 由 Figure IR 和受控 Worker 输出真实数据矢量图。P3-F01–F03 已在 `apps/host/figure_ir.py` 落地统一 `FigureIR/2`（`argument_graph` 论证关系图 + `version_timeline` 版本时间轴）、fail-closed SVG 净化器、白名单 TikZ 源码生成（禁 `\write18`/`\input` 等）、SHA-256 审查哈希门禁、失效阻断与含清单的 `figureIrZip` | 仍待补 Graphviz 自动布局后端、PGFPlots 统计图与沙盒 XeLaTeX TikZ 实编译 |
| 009 出版 | 中英文独立 Manuscript IR 共享证据，每稿导出 Markdown 与 DOCX。P3-P02 已在 `apps/host/csl_format.py` 落地 `gbt7714` / `chicago-note` / `apa` 确定性引文格式化（严禁杜撰 DOI/页码，区分印刷页与 PDF 页）、BibTeX/RIS 导出与引文双射核验 | 两篇共四份样稿，分别校对脚注和交叉引用。缺审查只允许标记草稿；Pandoc/citeproc 完整期刊样式待补 |
| 010 外部工具 | 维持 ACP/MCP 兼容，P4 再接 Obsidian/Zotero。P4-S01 已在 `apps/host/academic_connectors.py` 落地 6 方法 Connector SDK（HTTPS/白名单 SSRF 防护、`default_http_transport()`、真实 Crossref/OpenAlex JSON 归一化与权利清单，`training`/`publicDistribution` 默认 `false`），`apps/host/csl_format.py` 兼容标准 CSL-JSON 大写 `DOI`/`URL`/`issued`；P4-X01 已在 `scriptorium/plugin/studio_bridge.py` 落地严格 `?mode=ro` 只读 4.0 MCP Bridge。2026-12-24 已通过 `scripts/verify-connectors-live.py --confirm-network` 实网验证 Crossref（Host + SDK）与 OpenAlex 单条 DOI（OpenAlex 未认证检索受 `daily_budget` 限制时显式报错引导配置 `OPENALEX_API_KEY`） | 不允许外部同步覆盖原典或绕过 Rust 写权限；Zotero 桌面/Web 与 NCPSSD 真实远端联调待用户开启端口或授权账号 |
| 011 训练 | 许可与人工复核前禁止入训练集，按作品和版本族分组 | 保留集不入训练或检索，训练前审计近重复 |
| 012 发布 | 锁定依赖、许可与构建环境，私有数据和公开产物分离。已落地独立 Tauri 2 桌面壳（并本机实编 `scriptorium-desktop.exe` 8.4 MB）、沙盒化 Research Notebook 计算单元（AST 白名单 + 代码哈希人工审批 + `python -I` Worker）及 CI 接入的 `scripts/verify-release-audit.py`（NOTICE/锁文件/密钥扫描/离线 SBOM） | 跨平台签发安装包（NSIS/WiX/DMG/AppImage）与多用户服务端仍待目标环境验收 |
| 013 公版原典边界 | C01 合法公版/CC BY-SA 见证由 `scripts/fetch-c01-public-domain.py` 强制落盘至仓库外目录（如 `D:\ai\scriptorium-c01-public-domain`），严禁写入 Git 仓库；生成双 SHA-256 `00 文献总目录/manifest.json` 与 `RIGHTS-MANIFEST.md`（5 份 Public Domain + 1 份 Carl Manchester 2007 CC BY-SA 4.0/GFDL 英译），由 `scripts/verify-c01-public-domain.py` 离线复跑端到端工程验收 | 不包含现代版权中文核定本或 MEGA² 校勘装置；工程验收不替代人工学术同行评审 |
