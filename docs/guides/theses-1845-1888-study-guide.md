# 首例真实研究操作指南：《关于费尔巴哈的提纲》1845 / 1888 异文

更新：2026-12-25 ｜ 对应阶段：[2027H1 修订计划](../roadmap/development-plan-2027H1.md) 阶段 2。

> **职责边界**：本指南只提供工程操作步骤与核验清单。**所有文本解释、译法选择、支持判定确认、反证取舍、独立审稿、四审签名与最终定稿均由研究者本人及具名人工评审完成**；系统不代作学术裁决。

---

## 1. 准备工作（语料保持在仓库外）

### 1.1 获取合法公版 / CC BY-SA 见证

```powershell
# 拉取至仓库外目录（严禁提交到 Git）
python scripts/fetch-c01-public-domain.py --confirm-network --out D:\ai\scriptorium-c01-public-domain

# 离线核验双 SHA-256 与工程全链路
python scripts/verify-c01-public-domain.py --corpus D:\ai\scriptorium-c01-public-domain
python scripts/verify-m07-local.py --corpus D:\ai\scriptorium-c01-public-domain
```

该目录包含：
- `1845` 德文手稿公版见证、`1888` 恩格斯刊本公版见证等 6 份见证与 `00 文献总目录/manifest.json`
- `RIGHTS-MANIFEST.md`（5 份 Public Domain + 1 份 Carl Manchester 2007 CC BY-SA 4.0 / GFDL 英译）
- **注意**：中文引文若无授权核定本，由研究者自译并在 M07 研读卡中如实标为 `translation`，不冒充核定本。

### 1.2 双模型环境配置（仅通过环境变量注入密钥）

| 角色推荐 | 供应商 / 协议 | 环境变量 | 离线/实网验证入口 |
| :--- | :--- | :--- | :--- |
| 国内模型 | 阿里云百炼（`deepseek-v4.1-flash-1214`，OpenAI-compatible Chat） | `DASHSCOPE_API_KEY` | `python scripts/verify-bailian-acceptance.py --confirm-paid --model deepseek-v4.1-flash-1214` |
| 海外模型 | OpenAI（Responses 原生协议，`store: false`） | `OPENAI_API_KEY` | 默认离线：`python scripts/verify-openai-acceptance.py`<br>实网需显式授权：`python scripts/verify-openai-acceptance.py --confirm-paid --model <model_id> --reserve-micros <usd_micros>` |

> **重要提醒**：ChatGPT 订阅（Plus/Pro）**不包含** API 权限，需在 `platform.openai.com` 单独开通 API 账户、充值并创建项目密钥。建议一家任主研、另一家任审稿，完成后再互换一次；审稿模型不得与该章写作模型相同。严禁把密钥写入仓库、截图、日志或命令行历史文件。

---

## 2. 启动本地 Studio 工作台

```powershell
# 在仓库根目录 D:\ai\scriptorium-agent 执行
.\studio.ps1 -Rebuild   # 首次或更新代码后；后续直接运行 .\studio.ps1
```

默认打开 `http://127.0.0.1:43127/`（仅本机回环，带会话 CSRF 令牌）。若需指定仓库外馆藏目录，使用：

```powershell
python -m apps.host.server --library D:\ai\scriptorium-c01-public-domain
```

---

## 3. 研究闭环操作步骤（Studio 4.0）

1. **新建项目与锁定语料（项目与馆藏）**
   - 填写研究问题：*《关于费尔巴哈的提纲》1845 手稿与 1888 恩格斯刊本的异文，对“实践”概念解释有何影响？*
   - 从「PhiloForge 馆藏」导入 `1845` 与 `1888` 见证（保留双 SHA-256 哈希快照）。
2. **精读与精确摘录（原典阅读 / 全文检索）**
   - 在双稿对照视图分别选中德文原句并点击「选文摘录」，建立 Unicode 码点级 `[start, end)` 锚点。
   - 若涉及多版本检索，使用「全文检索」（FTS5 三元组 + 精确回查）。
3. **主张、反例与支持判定（证据与论证 → SupportDesk）**
   - 登记 6–10 个可反驳的候选主张。
   - 对每条主张关联的证据逐一提出 `SupportAssessment`（关系：`supports` / `weakens` / `qualifies` / `contextualizes` / `irrelevant`；类型：`author_explicit` / `paraphrase` / `reconstruction` / `inference` / `hypothesis`）。
   - **独立复核**：由非主张/章节作者、非人工提出者署名提交 `confirmed` 或 `disputed`。
   - **反证处理**：凡标为 `weakens` 的记录，必须记录 `answered`（回应反证）或 `preserved`（保留分歧）。
4. **竞争解释研读卡（研究讨论 → ReadingCardDesk / M07）**
   - 至少建立 2 张 M07 竞争解释卡，手动声明全部引文类别（系统绝不预选 `primary`）。
   - 若需在馆藏中补证，使用单次写入的「馆藏正文补证」检索，确认候选后原样摘录；`validated` 在完成 Phase 0 独立复核签名前始终保持 `false`。
5. **结构化研讨与单步模型任务（研究讨论 / 模型与费用）**
   - 在「模型与费用」中分别为 `主研`、`审稿`、`中文写作`、`英文写作` 绑定不同模型并设置预算。
   - 每次调用均需人工核对完整请求预览与本次上限；若出现 `cost=null`（费用未知），需先人工对账后才能继续调用。
   - 遇到异议时在「结构化研讨」使用 `challenge` / `distinguish` / `clarify` / `concede` / `revise` 逐条绑定回应；普通回应不会静默关闭结构化质疑。
6. **中英文独立章节写作与审稿（文稿与出版 → ChapterDesk）**
   - 启用章节模式后，按引言 / 各论证章 / 结论分别撰写**独立的**中文与英文稿（不要机械逐句直译）。
   - 可通过「模型单步排队」发起 `research` / `write` / `review` 任务；系统在后端精确校验 `reusable` / `fingerprintMatch`，章节修订或术语变更后旧任务自动标为不可复用。
   - 退修（`revise`）后必须实质改动正文并填写修订说明；审稿人不能与作者同名或使用本章写作模型。
   - 两侧章节均通过独立审稿后，执行显式确认的「合成中文全文」/「合成英文全文」。
7. **四审、定稿与导出（文稿与出版）**
   - 批准前仍可正常导出带「未审草稿」/「DRAFT」标记的 Markdown / DOCX / LaTeX 等文件。
   - 依次完成「文献」「方法」「论证」「语言」四项人工审查并核对证据支持判定全部通过后，点击「批准本地定稿」。
   - 导出正式定稿（Markdown + DOCX + 私有档案 ZIP + 脱敏清单）；若此后改动稿件、主张、证据、图形、关系、书目或执行历史恢复，批准自动失效并回退为草稿导出。
8. **研究日志与失败分类（修订历史 → 研究日志）**
   - 记录每次人工修改模型产出的原因，以及失败分类：`定位错误` / `版本混用` / `转述失真` / `论证跳步` / `漏掉反证` / `编造内容` / `工具故障`。
   - 这份分类与调用用量日志直接作为阶段 3 评测集 v0 的真实题目来源。

---

## 4. 首例研究硬门槛自查表

- [ ] 零虚构引文与伪造锚点（全部 `[[id]]` 精确回查原文）
- [ ] 核心主张 100% 具有独立复核的 `confirmed` 支持判定
- [ ] 全部 `weakens` 反证与结构化 `challenge` 均已回应或明确 `preserved`
- [ ] 至少 2 张 M07 竞争解释研读卡（手工声明证据类别）
- [ ] 中英文两份独立全文分别通过人工打开审读（无排版事故、脚注编号准确）
- [ ] 具名人工评审意见、作者回应、私有 bundle 与模型用量/失败日志完整存档
