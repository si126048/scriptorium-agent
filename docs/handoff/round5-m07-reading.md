# 第五轮交接 · M07 多版本竞争解释与补证

## 工作边界

本轮只接入 Python Host、测试及离线脚本。沿用原有 MethodSpec、Claim、Evidence、五层文献身份、馆藏核验、摘录、历史恢复和上下文预算。没有修改 ChapterDesk、paper/chapter 协议、前端、根 README 或 Rust 存储协议。现有文稿可照常使用。ReadingCard 只提供实验性研究记录，不颁发方法认证，也不替代人工四审。

审计发现原有 M07 显式检查只要求两个来源 ID 和两条引文。仓库中 ReadingCard 此前仅在规划中出现。现在显式 M07 需选择当前项目内的卡。仅在研究问题的自由文本中出现“竞争”等关键词时，仍只执行 baseline；请根据 enforcedMethodIds 判断实际执行过的规则，不要把 activeMethodIds 当成门禁通过。

## 建议前端范围

由前端独占方单独新增 ReadingCardDesk.tsx、adapters/readings.ts 和对应测试，在研究讨论面板挂载。不要复用章节编辑器存储卡片，不要修改模型调用逻辑。先选两项既有主张，分栏显示各自主张、支持引文、反证、解释层级和补证短语。每条证据可回查原文，优先展示旧版、冻结或失效警告。不得预选“原典”或自动将候选登记为反证。建议在独立本地面板显示卡片检查与上下文预览，不提供直接发送到模型的按钮。

## 运行时契约

仍使用 id、expected、command 和 data。写入返回新 snapshot，冲突时刷新版本并保留用户输入。work.readingCards、work.readingSearches 为数组。方法检查及上下文预览只读。readingSearch 是写操作，额外返回**顶层** readingCandidates。原有 desk.save 只返回布尔值，前端请在其现有响应处理流程内获取一次性候选，或使用 act 并将返回的 snapshot 交给现有刷新逻辑，切勿重复发送两个写请求。

### 保存研读卡

向 readingSave 提交下列结构，占位编号换成当前项目的真实编号。

```json
{
  "methodId": "M07",
  "scope": "限定两份见证的同一段落，暂不判断编者意图",
  "categories": {"e1": "primary", "e2": "primary"},
  "positions": [
    {"claimId":"c1","level":"hypothesis","reason":"甲稿措辞支持此读法","challenge":"乙稿能否推翻此读法","counterRefs":[],"queries":["Praxis","Materialismus"]},
    {"claimId":"c2","level":"reconstruction","reason":"乙稿措辞提供另一解释","challenge":"甲稿存在不同措辞","counterRefs":["e1"],"queries":[]}
  ]
}
```

- 正证自动取自两项主张，不能手填覆盖。例中 c1、c2 分别绑定 e1、e2。categories 必须正好覆盖正反证并集，最多 12 条。引文类型为 primary 原文、translation 译文、editorial 编校、secondary 二手研究。解释层级可选 paraphrase 转述、reconstruction 重建、hypothesis 假说。类别由研究者声明，软件不保证其真实性。
- 每项无反证时须填写查找方向。每项最多五条查询，每条最多 80 字。scope 限 800 字，reason、challenge 各限 1600 字。保存产生新 ID。修订时增加 previous 指向最新旧卡，旧卡保留并标为 stale。不接受 validated、review 或 status 输入。
- state 为 needsEvidence、eligible 或 stale。eligible 只表示可做探索性对照，validated 恒为 false。展示 gaps 和 refuseReasons。anchors 按引文 ID 提供来源、版本、哈希、行和码点。catalog 依赖馆藏原件和阅读稿双重核验。snapshot 仅核验已有导入快照，不认证原件。frozen 不能作为本轮新核验依据。
- methodCheck 传 {methodId:"M07",cardId,refs}，refs 必须恰好为卡片的全部引文。contextPreview 同样参数另加 role，按原有预算处理。反证不得被裁掉。仅用于本机查看，不能把卡片塞进 invoke、step 或队列。角色、模型、付费授权均未扩展。

### 检索与摘录

1. readingSearch 传 {cardId,claimId,docs?}。docs 是用户指定的馆藏目录 ID 数组，省略则扫描本地目录，须在检索前告知范围。只使用该项已登记的精确短语。录入后可查看 readingCandidates 的 searchId、hits。每版本保留一个最佳段落，最多十条，短语每命中一种加 10 分，内容不同于卡内既有全文加 1 分，同分按目录 ID 和起点排序。得分不证明反驳关系。
2. work.readingSearches 保存范围指纹、源哈希、算法、命中的版本数、未能核验的目录 ID 及候选摘要。complete=false 即使有结果仍需醒目标记范围不完整。outcome 为 candidates、incomplete 或 noMatchInScope。禁止将检索未命中表述成原文缺席。未确认正文仅随本次响应返回，刷新后须重新检索。
3. readingExtract 传 {searchId,index,hit}，index 从 0 开始，hit 是未经编辑的完整候选对象。需要明确确认导入对应版本并摘录。校验失败不得自动降级为复制粘贴。成功后 results[index].evidence 提供新引文 ID。研究者核对后修订卡片并明确指定类别及其论证作用。摘录本身不会改变卡片的适用性，也不会发起模型调用。

## 验收与限制

- 后端回归命令为 `python -m pytest tests/test_reading_cases.py tests/test_context_and_methods.py tests/test_library_passages.py tests/test_chapter_workflow.py -q -rs`。Rust CLI 尚未构建时含持久化的测试会跳过。
- 本地 C01 工程检查使用 `python scripts/verify-m07-local.py --corpus D:/ai/scriptorium-c01-public-domain`，不下载原典、不保存稿件、不调用模型。以第一条中的原文词序定位两份德文见证；对立假说是测试输入，未作校勘裁定。
- 前端验收覆盖缺反证、版本改名副本、失效/冻结、改题、手工修订、检索部分失败、候选篡改、摘录后重新选证、恢复历史项目。不得修改第四轮章节任务载荷。
- 工程状态 partial。精确匹配对词形、拼写和跨行变体敏感；长馆藏仍同步扫描。分类、译本可比性、竞争解释是否真的对立、材料能否构成反证及方法学独立复核均未验证。学术状态 blocked。下一轮优先补文献类型与译本传承关系核对、检索误差样本、原典精读卡和人工复核记录。
