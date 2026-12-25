[English](CONTRIBUTING.md) · **简体中文**

# 参与贡献

欢迎人文与哲学研究者、前后端与桌面端工程师，以及关注可核验本地优先工具的同好一起共建 **Scriptorium**。

---

## 1. 目前最欢迎的三类贡献者

| 方向 | 可直接认领的任务 | 所需背景 |
| :--- | :--- | :--- |
| **人文 / 哲学与方法论同好** | 编写 Phase 0 研读卡（M07/M03）、核对 1845/1888 见证异文、参与 Stage 3 L1/L2 评分细则与双人盲评 | 哲学、历史、文献学、比较文学（无需写代码，请使用[学术与方法建议模板](.github/ISSUE_TEMPLATE/scholarly_method.yml)） |
| **前端 / 桌面端开发者** | 原生 PDF.js 文本划词层设计、无障碍与键盘焦点打磨、macOS/Linux 启动验证与 Tauri 2 打包反馈 | 熟悉 React + TypeScript、Vite、Playwright、Tauri 2 |
| **后端 / 生态开发者** | Zotero 7 / Obsidian 真实工作流改进、`eval_v0_runner.py` 扩展、CI 稳定性与文档维护 | 熟悉 Python 3.12+、Rust、SQLite |

想加入协作？欢迎直接提交一个[「加入共建 / 认领任务」Issue](.github/ISSUE_TEMPLATE/collaborator_join.yml) 自我介绍并认领方向。

---

## 2. 范围冻结说明（ADR-015）

为了先把**首例真实双语研究**（《关于费尔巴哈的提纲》1845/1888 异文）完整走通，我们按 [2027H1 修订计划](docs/roadmap/development-plan-2027H1.md) 冻结了以下方向的 PR；如确需推进，请先开 Issue 讨论：

- Lean 一阶逻辑扩展、Research Notebook 专用 UI、PGFPlots、Graphviz 自动布局、Pandoc 期刊样式
- 将云端 TLS 迁入 Rust 网关、常驻 Python IPC Worker 池、Misaka Adapter
- 新增模型供应商硬编码模板（仅接受配置模板方式）
- PostgreSQL 多用户服务端、P5 训练数据集与 LoRA 微调

---

## 3. 本地开发环境启动

**Windows PowerShell：**
```powershell
python -m pip install -r apps/host/requirements.txt
.\studio.ps1 -Rebuild
```

**macOS / Linux：**
```sh
python3 -m pip install -r apps/host/requirements.txt
./studio.sh --rebuild
```

---

## 4. 提交 PR 前的本地校验命令

所有修改均需通过与 GitHub Actions CI 等价的离线检查：

```sh
# 1. Rust 核心工作区
cargo fmt --all --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked

# 2. Python 插件、Host、安全审计与评测自检
ruff check scriptorium/ tests/ scripts/ apps/host/
python -m scriptorium doctor
python -m pytest -q
python scripts/verify-plugin.py
python scripts/verify-release-audit.py
python scripts/eval_v0_runner.py --self-test

# 3. Studio 前端
npm --prefix apps/studio run typecheck
npm --prefix apps/studio run lint
npm --prefix apps/studio test
npm --prefix apps/studio run build
node apps/studio/runtime-smoke.mjs
node apps/studio/runtime-e2e.mjs
```

> Windows PowerShell 5.1 请将 `npm` 替换为 `npm.cmd`。

---

## 5. 隐私与诚实底线

1. **严禁提交**：API 密钥、`.env`、个人书库、版权原典、未脱敏截图、`output/` 或 `.scriptorium/`。
2. **明确区分证据级别**：合成样例、回环 Mock 与自动化工程门禁**不等同于**人工同行评审或实网模型验收。
3. **小步聚焦提交**：每个 PR 尽量围绕一个明确目标，并附上实际运行过的测试命令与结果。
