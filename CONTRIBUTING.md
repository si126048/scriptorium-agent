# 参与贡献 · Contributing to Scriptorium

欢迎人文/哲学研究者、前后端/桌面端工程师、以及关注可验证 AI 工具的同好一起共建 **Scriptorium**！

> **English Summary:** Welcome humanities researchers, frontend/desktop developers, and AI tool builders! Read our scope freeze ([ADR-015](docs/adr/ADRs.md)) before opening large PRs, run local offline checks before submitting, and never commit private libraries, copyrighted editions, or API keys.

---

## 1. 目前最欢迎的三类贡献者

| 方向 | 可直接认领的任务 | 无需背景 |
| :--- | :--- | :--- |
| **人文 / 哲学与方法论同好** | 参与 Phase 0 研读卡（M07/M03）、文本异文校核、编写或盲评 Stage 3 评测题（L1/L2） | 无需写代码，使用 [学术与方法建议模板](.github/ISSUE_TEMPLATE/scholarly_method.yml) |
| **前端 / 桌面端开发者** | PDF.js 原生划词层设计、无障碍与键盘焦点打磨、macOS/Linux 启动与 Tauri 跨平台打包验证 | 熟悉 React + TypeScript / Tauri 2 即可 |
| **后端 / 生态开发者** | Zotero 7 / Obsidian 工作流体验改进、`eval_v0_runner.py` 扩展、CI 与文档维护 | 熟悉 Python 3.12+ 或 Rust 即可 |

想加入协作？欢迎直接提交一个 [「加入共建 / 认领任务」Issue](.github/ISSUE_TEMPLATE/collaborator_join.yml) 自我介绍。

---

## 2. 开始前请先了解范围冻结（ADR-015）

为了先把**首例真实双语研究**（《关于费尔巴哈的提纲》1845/1888 异文）走通，我们按 [2027H1 修订计划](docs/roadmap/development-plan-2027H1.md) 冻结了以下方向的 PR，**请勿直接提交大改动，建议先开 Issue 讨论**：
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
# 1. Rust
cargo fmt --all --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked

# 2. Python & 安全审计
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

1. **严禁提交**：API 密钥、`.env`、个人书库/版权原典、未脱敏截图、`output/` 或 `.scriptorium/`。
2. **明确区分证据级别**：合成样例、回环 Mock、自动化工程门禁**不等同于**真实学术同行评审或实网模型验收。
3. **小步提交**：每个 PR 尽量聚焦一个明确目标，并附上实际运行过的测试命令与结果。
