[English](CHANGELOG.md) · **简体中文**

# 更新日志

所有重要版本变动均记录于此。版本号遵循语义化规范；带 `-alpha` / `-beta` 后缀的为公开预览版。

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
