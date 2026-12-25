# 更新日志 · Changelog

所有重要版本变动均记录于此。版本号遵循语义化规范；带 `-alpha` / `-beta` 后缀的为公开预览版（Pre-release）。

## [v4.0.0-alpha.1] - 2026-12-25 (Pre-release)

> **定位：** 面向早期试用与同好招募的首个 4.0 公开预览版。核心研究工程闭环已通过离线 `G01–G10`、`runtime-smoke.mjs`、`runtime-e2e.mjs` 与远端 CI；**首例真实《提纲》1845/1888 学术研究、具名人工评审与 OpenAI 实网烟测仍在推进中。**

### Added
- **证据支持判定（`SupportAssessment/1`，ADR-014）**：显式建模证据→主张关系（`supports`/`weakens`/`qualifies`/`contextualizes`/`irrelevant`）与 5 类主张类型；独立人工复核（禁作者/章节作者/人类提出者自审）；`weakens` 反证回应或保留分歧；支持判定状态筛选条（`全部` / `待复核` / `反证待处理` / `已确认`）与一键展开/收起。
- **统一定稿指纹门禁**：`domain.check_release(p)` 成为批准、正式导出与历史恢复复审的唯一入口；稿件、主张、证据、图形、关系、书目、判定或原件哈希任一变更即失效批准，批准前仍保留草稿导出。
- **双语章节工作台（`ChapterDesk`）**：中英独立章节编辑、段落级引文与主张回查、后端只读返回精确 `reusable` / `fingerprintMatch` / `staleReason`、退修说明闭环、显式覆盖确认合稿。
- **M07 竞争解释研读卡（`ReadingCardDesk`）**：手动声明证据类别（不预选 `primary`）、单次写入馆藏补证检索、原样 `hit` 摘录摘要核验（`validated` 恒为 `false`）。
- **范围冻结与实验模块收起（ADR-015）**：`研究图谱`、`形式化推理`、`科研图形` 移入左侧栏默认收起的「实验模块」分组。
- **端到端验证与评测入口**：新增 `apps/studio/runtime-e2e.mjs` 与阶段 3 离线评测工具 `scripts/eval_v0_runner.py`（L1 Unicode 锚点 + Wilson 95% CI、L2 双人盲评 Cohen's κ）。
- **跨平台启动与开源协作套件**：新增 macOS/Linux 启动脚本 `studio.sh`、`CONTRIBUTING.md`、`SECURITY.md`、`CHANGELOG.md`、Issue/PR 模板、`.github/workflows/release.yml`、外部联调参考指南（`docs/guides/integrations-reference.md`）与《提纲》1845/1888 研究操作指南（`docs/guides/theses-1845-1888-study-guide.md`）。

### Changed
- **CI 升级**：GitHub Actions 升级至 Node 24 原生的 `v7` 系列，并将 `runtime-e2e.mjs` 与 `eval_v0_runner.py --self-test` 纳入远端 CI。
- **文档与 README 重写**：升级面向招募与早期用户的中英文双语 README，补齐脱敏 `SupportDesk` / `ChapterDesk` 截图，移除硬编码测试计数徽章。
- **ADR 修订**：如实更新 ADR-002（Python Host 为研究语义权威、Rust 负责持久化/并发与网关协议）、ADR-004 与 ADR-006。

### Included Artifacts
- `scriptorium-3.6.0-py3-none-any.whl`、`scriptorium-3.6.0-plugin.zip` 与 `manifest.json`（3.6.0 MCP/ACP 纯插件安装制品）。
- 4.0 Studio 与桌面壳本版以源码预览方式提供；签名安装包暂按 ADR-015 延后。

---

## [v3.6.0] - 2026-10-27

- 独立 MCP / ACP 纯插件（12 个证据锁定工具）、专用 SQLite 存储、工作区隔离与 7 种宿主静态配置模板。
- 详见 [docs/acceptance/plugin-3.6-20261027.md](docs/acceptance/plugin-3.6-20261027.md)。
