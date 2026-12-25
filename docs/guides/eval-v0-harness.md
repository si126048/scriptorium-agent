# 阶段 3 评测集 v0 工程入口指南

更新：2026-12-25 ｜ 对应脚本：[scripts/eval_v0_runner.py](../../scripts/eval_v0_runner.py) ｜ 单测：[tests/test_eval_v0_runner.py](../../tests/test_eval_v0_runner.py)。

> 本脚本仅提供**离线、可复跑的确定性计分工具**（L1 Unicode 码点锚点校验 + L2 双人盲评 Cohen's κ）。不生成综合总分排行榜，不内置或捏造任何真实学术评测题与人工评分。

---

## 1. 自检命令

```powershell
python scripts/eval_v0_runner.py --self-test
```

使用内置合成样例校验安装与输出格式（显式标注 `"synthetic": true, "academicReview": false`）。

---

## 2. L1 定位准确率与伪造引文检测

按 [2027H1 修订计划](../roadmap/development-plan-2027H1.md) 阶段 3：
- 规模目标：36 题（`24 dev` / `12 holdout`；**holdout 严格隔离，开发阶段不可读取**）
- 门槛：`fakeCitations == 0` 且 `accuracy >= 0.95`（同时报告 Wilson 95% 置信区间 `ci95` 与分母 `total`）

### 输入 JSONL 格式

`cases.jsonl`（每行一题）：
```json
{"id": "q01", "witnessId": "1845-de", "start": 12, "end": 48}
```

`predictions.jsonl`（模型或对照系统输出）：
```json
{"id": "q01", "witnessId": "1845-de", "start": 12, "end": 48, "quote": "原文逐字摘录", "sha256": "可选正文SHA256"}
```

### 执行命令

```powershell
python scripts/eval_v0_runner.py l1 `
  --cases path\to\cases.jsonl `
  --predictions path\to\predictions.jsonl `
  --corpus D:\ai\scriptorium-c01-public-domain
```

`--corpus` 自动支持包含 `00 文献总目录/manifest.json` 的馆藏目录或普通 `.txt`/`.md` 目录；严格按 Unicode 码点切片 `[start, end)` 比对，禁止模糊匹配。

---

## 3. L2 双人盲评一致性（Cohen's κ）

`rater_a.jsonl` / `rater_b.jsonl`（两名评审独立完成，ID 集合必须完全一致，至少 2 题）：
```json
{"id": "q01", "label": "supports"}
{"id": "q02", "label": "weakens"}
```

### 执行命令

```powershell
python scripts/eval_v0_runner.py l2 `
  --rater-a path\to\rater_a.jsonl `
  --rater-b path\to\rater_b.jsonl
```

当 `kappa < 0.6` 时，输出 `"rubricRevisionRequired": true`；须先修订评分细则再正式计分。

---

## 4. 消融对照约定（阶段 3）

同一模型、同一预算下分别记录以下四组单项指标（不报总分）：
- **A**：裸模型
- **B**：+ 检索
- **D**：+ 完整证据约束（引文核验 + 支持判定 + 上下文编译）
- **D'**：D + 结构化研讨协议（对照「D + 单轮自我批评」；若无增益则在 Studio 降为可选）
