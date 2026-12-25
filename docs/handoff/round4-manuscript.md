# 第四轮论文工作台交接

## 文件边界

本轮 Codex 负责 apps/host、tests、scripts 下的后端与本地测试，以及本交接文件。不会编辑 apps/studio。Antigravity 可独立新增 apps/studio/src/ChapterDesk.tsx、ChapterDesk.css、__tests__/ChapterDesk.test.tsx 和 adapters/chapters.ts。确认前端独占后由前端一侧在 ResearchDesk.tsx 的 Manuscript 内挂载，复用 ResearchBar.tsx 导出的 Desk 和 adapters/runtime.ts 的 act。不要覆盖尚未提交的修改，特别是 ResearchDesk.tsx、Queue.tsx、adapters/runtime.ts 和截图。不要重写 ResearchMemory、队列授权、预算、发布、现有文稿或截图。

## 交互问题与验收

1. 现有全文编辑没有章节导航。提供中英文切换、目录、正文与审稿记录。切换时保留未保存编辑，保存失败或 409 时保留输入并提示刷新。章节模式未启用时保留既有全文流程，清楚说明启用后正式定稿要求两稿皆按章节合成。
2. 段落缺少证据回查。按段显示主张、引文、原文和失效提示，使用既有 s.claims、s.evidence、s.sources，标记必须保留双括号。禁止把模型回答当成新的原典。空章节显示任务目标，不伪造已生成的正文。
3. 中文与英文分别编辑和合稿。仅在用户确认时覆盖选中语言的全文。术语变体定位到语言、章节与段落。展示所有阻塞项，显示手工全文与章节版本脱节提示。不得把可写作、章节复核通过或四项审查完成显示为正式批准。
4. 区分研究、写作、独立审稿、回应修订。排队只负责创建单步队列，跳转研究讨论后仍须预览、预留金额、授权、采纳。模型意见不得自动应用或自动通过审稿。实机检查 1024×768、1440×900、双主题、键盘操作和长引文滚动。

## Studio 运行时契约

沿用当前项目 id、expected 和 command。通过 desk.save(op,data) 发写请求，成功返回新 snapshot。新增可选 work.paper，未启用为 null。所有 ID 均为字符串，lang 为 zh 或 en。前端可先在新文件内用 Work 的交叉类型，不需要并发改适配器。不要从前端直接调用模型。

- paperOutline {introClaimIds?:string[],conclusionClaimIds?:string[]} 按当前主张创建或同步引言、逐项论证与结论。重复同步保留同一主张的正文。仅首次启用时需说明正式定稿条件变化。
- paperTerms {terms:[{zh,en,zhVariants:string[],enVariants:string[]}]} 整表替换。变体只提示并阻断正式合规检查，不自动替换原文。
- chapterSave {id,lang,title,text,author,response?,queue?} 保存指定章节。普通段落用空行分隔，每段有正文和至少一个本章 [[16位小写十六进制引文ID]]，合计覆盖本章 refs。queue 可选，指已采纳的写作队列。被要求修订时必须修改正文并填写 response。
- chapterReview {id,lang,reviewer,decision,note,queue?} decision 为 revise 或 accept。具名审阅人不能是作者。queue 可选，关联已采纳的独立审稿意见。请求修改后必须重新保存、复审。
- chapterPlan {id,lang,mode,researchQueue?} mode 为 research、write 或 review。使用现有 stepPreview、step、decide。队列增加 chapter 对象，内含 id、lang、mode、fingerprint。关联结果用已完成队列的 id，原始意见在 work.discussion[step.result]。
- paperAssemble {lang,title,overwrite:boolean} 将该语种章节合成为草稿。已有不同正文或标题时显式确认覆盖。继续通过原有 export、review、approve 操作导出和人工批准。
- work.paper 提供 chapters、terms、issues、assembled。每章含 id、kind、claimIds、refs、goal、zh、en。各语言含 title、text、author、paragraphs、review、history、stale。paragraphs 元素含 id、text、refs、claimIds。issues 为 {lang,id,paragraph,message}[]，无单一定位时 id 或 paragraph 为空字符串。assembled 为 {zh:boolean,en:boolean}，只代表与当前全文同步。

## 数据与审核细节

- 目录顺序是 intro、每项主张一个 argument、conclusion。总论章节默认涵盖所有主张。全篇超过 12 条不同引文时，引言先取第一项主张、结论先取最后一项；前端应提供明确的范围选择，并在再次同步时传回用户的选择。单个模型任务最多 12 条引文，超过时应提示缩小范围或人工撰写。章节的 claimRefs 将主张 ID 映射到引文 ID 数组。
- work.paper.chapters[i][lang].history 保存先前正文、段落、审稿和回应记录。当前 review 为 null 或 {reviewer,decision,note,revision,queue,call}。有修改要求时不得直接重新通过，需修改正文和填写修订说明。模型辅助审稿需要另一组已配置的供应商与模型 ID。人工姓名比较仅排除同名署名，不进行身份认证。
- 带入研究结果时在 write 的 chapterPlan 传 researchQueue。只能引用同章、同语种、同版本、已采纳的 research 队列。write 结果经编辑后在 chapterSave 的 queue 填写来源；review 结果在 chapterReview 的 queue 填写来源。输入框仍需研究者明确确认。重开历史项目后若原始意见不可定位，需要重新研究。
- 章节写作只接收当前语种正文及当前语言的规范术语。另一语言的原始研究材料可能仍在共用证据中。独立审稿接收当前段落编号与正文，不传递研读队列回答或上轮审稿意见。单次输入仍遵守上下文和敏感数据限制。超限应明确标出，可改为人工审稿。
- 术语检查只针对已登记的变体，中文按字面，英文不区分大小写并检查单词边界。变体可能属于原典逐字引文，需人工调整术语登记规则，不能据此篡改引文。段落关联通过本章主张与标记引文的交集建立，不验证语义蕴含关系。
- 合稿后手改全文会失去同步标识。旧全文仍可按草稿导出；要定稿须将修改回填到章节并重新合成。章节修改会清空全篇四审与批准。只有本章独立审稿通过、两语种正文齐备且与章节同步、没有术语或过期问题后，才继续原有四项审查与批准。章节模式没有一键清空，先说明再启用。
- 私有档案增加 chapters.json，同步合成的 zh/manuscript.json 与 en/manuscript.json 增加 chapters 段落索引。公开摘要不附带该文件。
- 仅后端在本轮接入，章编辑器和前端样式待独立协作。项目当前有未提交改动，先对比再局部合入。请保留普通全文编辑器在未启用章节模式下的行为。

## 本地复核

运行 `python -m pytest tests/test_chapter_workflow.py -q -rs`。其中端到端用例使用临时工作区、Rust CLI 和内存模拟模型。缺少 target/debug/scriptorium-cli 时会跳过，需先构建该二进制再认定通过。不读取私人资料、不配置付费模型。修改前端后增加独立交互测试，至少覆盖跨语种编辑、拒绝覆盖、错误标记、退修、旧任务不可复用和历史恢复。
