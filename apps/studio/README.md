# Scriptorium 4.0 Studio

## 本地研究工作台

在仓库根目录准备 Python 3.12+、Rust 稳定版、Node.js 22.12+ 与 npm。Windows 下运行以下命令。首次构建需要下载依赖。

```powershell
python -m pip install -r apps/host/requirements.txt
.\studio.ps1 -Rebuild
```

以后用 `.\studio.ps1` 启动。可指定 `-Library`、`-HomeDirectory`、`-Port` 和 `-NoBrowser`。在其他系统上依次运行 `cargo build --locked -p scriptorium-cli`、`npm --prefix apps/studio ci`、`npm --prefix apps/studio run build`、`python -m apps.host.server`。默认仅监听 127.0.0.1:43127，按 Ctrl+C 停止。

- 启动后可直接创建项目。若同级目录有 PhiloForge-Library，将只读查询馆藏目录。导入时检查原件和正文哈希，项目保留本地快照，不跟随源文件自动更新。TXT、Markdown、PDF 文字层、DOCX 正文段落也可导入。
- 选中文本后点“选文摘录”，绑定主张、提出异议并记录回应。“研究讨论”可做离线字面比较。暂停会阻止新的研究调用，阅读和手动编辑仍可用。
- “模型与费用”按角色选择模型。供应商凭据只从启动环境读取，每次手工确认请求预览。预算采用预留和人工对账，无法限制供应商最终账单。当前仅接入文本 HTTP 调用，真实账户可用性待实测。
- 在“文稿与出版”分别保存中英文稿，点击引文按钮插入出处。导出 MD、DOCX、TeX 和 Typst 源文件、SVG 或研究档案。导出留在本地，审批记录为个人工作流。私有 ZIP 中含原文、手记和账目，解压后可在可信环境中用 Python 执行 render.py 重建图形。
- Rust 通过 workspace 命令在 `.scriptorium/studio/studio.sqlite3` 中按项目保存修订。恢复历史内容会创建新版本，保留当前预算和费用。数据未加密，仅供单用户可信本机使用。请勿开放端口或将私人目录提交到 Git。

## 从异文到文稿

1. 在“证据与论证”勾选两段文字。系统按 Unicode 码点和最长公共子序列标出增删，可将单处差异写入主张。重复字可能有多种对齐方式，甲乙顺序不代表历史先后。
2. 在“模型与费用”填写当轮任务，按需转交至多六条讨论记录。转交记录关联的引文需要一并选择。每轮预览包含问题、方法、所选引文、对应主张和选中的讨论。模型不会自动接收全部历史。
3. 在“文稿与出版”分开设置中英文标题和正文。插入提纲会保留主张、异议和回应的原始语言。需要完整英文稿时，可配置英文写作角色，在讨论中取得草稿，切回 English 插入最近写作建议，再逐条复核。
4. Markdown 使用脚注，DOCX 使用 Word 脚注。出处带版本、行号、引文 ID 和从零起算的正文码点区间，区间不含右端。PDF 另带文件页码。
5. 可导出 Zotero 可导入的 CSL-JSON 书目、Obsidian 笔记压缩包和 GraphML 有向图。解压笔记后从 Index.md 开始。网络沿主张、引文、文献方向连接，保留失效标记。笔记和图中含研究内容，均应按私有材料保管。

重新打开项目或提交操作时会核对馆藏原件与阅读稿。发现变化可恢复文件，也可在“项目与馆藏”填写理由，保留已核对的历史快照。冻结后不再跟踪该版本，之后的引用会注明快照身份。手工上传的文件始终是独立副本。

## 研究队列

每个角色独立设置模型 ID。旧项目沿用已有供应商配置，重新保存后按角色分别记录。队列保存模型与端点，变更后需重新建立队列。支持本地 Ollama、vLLM、llama.cpp、LM Studio 的文本接口，端口可调，地址限定为 127.0.0.1。

新增云端配置包括 [MiniMax](https://platform.minimax.io/docs/guides/text-generation)、[火山方舟](https://docs.volcengine.com/docs/ark/chat-api?lang=en)、[硅基流动](https://docs.siliconflow.cn/docs/usercases/use-siliconcloud-in-hougong-fushenglu) 和 [OpenRouter](https://learn.openrouter.ai/courses/first-request/make-a-request)。依次从启动环境读取 MINIMAX_API_KEY、ARK_API_KEY、SILICONFLOW_API_KEY 和 OPENROUTER_API_KEY。

在“模型与费用”中可单独预览并授权连通性检查。请求只发送固定短句，最多生成 64 个 token。检查结果记录在调用账目中。云端请求需要预留预算，费用待核对时暂停后续调用。连通性检查只覆盖文本回复。

在“模型与费用”配置各角色后，进入“研究讨论”安排最多八步任务。每步默认独立阅读同一组引文。勾选“转交上一步意见”后，该步的请求预览会包含上一条已采纳的回答。每次发送都需要单独确认，费用待核对时请先对账。采纳只推进队列，要将意见写入论证，请在讨论记录中提取主张并保留引文标记。

队列进度随项目修订保存。中断后若显示请求已发出，可结束队列并核对账单。重新安排任务需要重新授权。恢复历史内容会结束当前队列，保留已记录的调用和队列历史。

## Obsidian 笔记

在“文稿与出版”导出 Obsidian 私有笔记，解压到独立笔记库。Index.md 是入口，Research.canvas 展示主张、引文和版本，Research.graph.json 保留完整关系及状态。请保留笔记头和编辑区标记，修改两条标记之间的文字。文件名和目录可变。

在“Obsidian 笔记”选择修改过的 Markdown 文件，或导入插件生成的 scriptorium-review.json。每批最多 100 个笔记、共 4 MB。系统根据对象标识和原始修订核对基线。审阅时可合并三方内容、采纳或驳回。主张修订保留原有证据引用，重置审查。原文和引文仅接受独立批注。清空已有批注可提出删除，移除笔记文件不会删除研究对象。历史修订保留修改前的内容。

可选桌面插件位于 apps/obsidian。将 manifest.json 和 main.js 放入笔记库的 .obsidian/plugins/scriptorium-bridge 目录，启用 Scriptorium Bridge。在命令面板导出当前笔记，或在文件列表多选笔记后使用 Export for Scriptorium review。插件只读取所选文件，生成本地提案文件。

## 全文检索

在“全文检索”输入连续原文，按版本和正文行号限定范围。选定版本后，可用 Markdown 标题自动填入章节行号。三字及以上使用 SQLite FTS5 三元组索引筛选文献，再逐字定位。短词直接匹配。每页显示 30 处，支持重叠命中。点击“回查原文”在阅读器高亮定位，点击“摘录为证据”将命中原句写入证据簿。

检索范围、结果定位和回查操作随项目保存，面板展示最近 30 次检索。私有档案包含完整记录。馆藏失效时，相关版本暂停检索和摘录。

## 科研图形

在“科研图形”选取最多 20 个版本，输入术语、图题与替代文本。频次按不重叠的逐字匹配计算。每万字符频次以正文码点总数为分母，包含空格和换行。绘图使用 Matplotlib，中文图题需本机安装支持所需字形的字体，例如 Windows 的 NotoSansSC-VF.ttf。

预览 PNG 后填写审查意见。图形与原文快照绑定，来源失效时暂停导出。私有复现包包含所选正文、统计表、参数、渲染程序及输出校验值。解压后在可信环境安装包内指定的 Matplotlib 版本，使用 Python 将 input.json 的字节传给 worker.py 的标准输入，标准输出为重建的 ZIP。

在“文稿与出版”插入图形引用，按首次出现顺序编号。定稿前须完成所引图形的审查。DOCX 内嵌图片，Markdown、TeX、Typst 与图片一并打包。图形统一置于文末。

## 论文排版

### 形式化推理

在“文稿与出版”选择主张，逐行列出前提并写明结论，填写每个符号的含义与核对意见。不适合命题逻辑的主张可记录原因。支持最多六个大写命题符号和八条前提。按优先级从高到低使用 !、&、|、->，蕴含右结合。系统枚举布尔赋值，报告矛盾前提或反例，满足条件时生成 Lean 定理并检查公理依赖。只有编译成功且公理清单为空才标为已证明。

使用 [Lean 4.19.0](https://github.com/leanprover/lean4/releases/tag/v4.19.0) 的独立可执行文件，启动前将 SCRIPTORIUM_LEAN 指向它。Windows 也可将发行包解压到仓库内的 .scriptorium/tools。未安装时仍可保存形式化记录，配置后重试。报告和私有档案包含原始主张、证据版本、映射、源码与结果。原主张或证据变更时，原报告标为失效。

在“书目管理”中打开“读取外部书目”。[Zotero 桌面版](https://www.zotero.org/support/dev/web_api/v3/basics)需要开启本地 API，个人库可填写 0。在线库使用数字用户或群组 ID，启动前在环境变量 ZOTERO_API_KEY 中配置只读密钥。在线库按[版本号增量读取](https://www.zotero.org/support/dev/web_api/v3/syncing)，桌面版读取当前书目列表。单次最多 2000 条，每页最多 4 MB。远端删除会标记本地记录，已绑定的删除项需解除绑定或改绑后才能定稿。

[Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)按 DOI 查询单项出版信息。预览与项目修订绑定，十分钟内确认导入。查询只读取元数据，项目正文、引文和讨论不参与请求。外部书目服务的实机联调待安排。

“文稿与出版”中的书目管理可导入 Zotero JSON 或 CSL-JSON。输入书目库名称以区分不同来源，同一书目库请沿用原名称。每次最多 2000 条、4 MB。附件、批注和笔记会跳过。按库内标识和 DOI 检查重复，冲突记录可逐条对照。绑定原文后，脚注和 LaTeX 工程采用书目中的出版信息，保留原文版本、定位与哈希。书目变更会重置相关审查，已绑定的冲突需处理后才能定稿。CSL-JSON 导出包含项目书目及未绑定的文献。

PDF 由 Typst 0.14.2 在独立进程中按 A4 模板生成，包含页码、审查状态、版本号、脚注和文末插图。使用一级至三级 Markdown 标题，其余正文按纯文本处理。编译时检查字体嵌入、页面边界和编译警告。中文排版需要 Noto Sans SC 或宋体。私有档案导出时若 PDF 生成失败，会在 manifest.json 的 skipped 字段列出缺失文件。

LaTeX 工程包含 main.tex、章节、书目、引用图片和构建说明。用 XeLaTeX 编译，脚注已展开，书目可单独编辑。独立的 Typst 源文件可用于修改 PDF 模板。

## 研究图谱

从“研究图谱”选择主张、异议、回应、引文、版本或作者，沿关系逐层查看上下游。选择引文可回查原文。作者节点按文献署名原文归并。主张间的支持、反驳、依赖和区分关系由研究者填写依据。修改主张或方法后，失效关系需移除并重新建立才能定稿。

选择关系类型、路径终点或历史修订后点击“计算”。分析使用当前项目中有效节点及所选关系，最多 1000 个节点和 5000 条边。入度、出度、中介中心性、最短路径和强连通分量基于有向简单图。社区使用无向图的 Louvain 算法，种子为 0。桥接边也按无向图计算。中心性描述连接结构，哲学解释需另行论证。

分析 JSON 保存范围、参数、结果和修订差异。私有档案内的 network.json 与 GraphML 保存包含失效关系的完整图谱。
- 构建后在 apps/studio 执行 `node runtime-smoke.mjs`，可用临时项目和合成文本联调。需要 Playwright 的 Chromium 或指定 PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH。

## 独立演示模式

`npm run dev` 仅提供合成样例。下面为原始演示交接记录，与本地启动入口分开。

面向未来 **Tauri 2** 桌面应用的中文原典精读与哲学研究 IDE 式工作台。第一轮严格限定在 `apps/studio/` 内独立实现，使用交接包提供的合成数据 `studio-demo.json` 与 `StudioPort` 契约适配器，**不改动任何后端文件、不读取本地数据库、不持有任何供应商密钥、不依赖外部 CDN 资源**。

## 界面设计

- 视觉体系：**「青宣 · 墨石」** 低眩光暖宣纸与青灰石板学术工作台，采用本地系统中文字体栈（宋体正文 / 无衬线 UI / 等宽版本号与码点坐标）。
- 桌面三栏布局（`1440×900` 与 `1024×768`）：
  - **顶栏与研究问题条**：项目名、研究问题、显眼「模拟数据」标记、任务阶段徽标、`继续 / 暂停` 主按钮、面板折叠开关与「演示控制」弹出菜单。
  - **左侧资料库**：作品分组、甲/乙稿本列表、实时过滤、稿本版本与文件页、待核对状态。
  - **中间原典阅读器**：支持「单稿阅读 / 并排对照」切换，保留各稿本独立滚动位置；标题相同时仍醒目区分稿本名与定位；`文件页` 与 `印刷页` 分列（`null` 显示「未核定」）；安全文本节点渲染；引文高亮带显式文字标签（`引文命中 · 甲稿`），不只靠颜色区分。
  - **右侧主张 / 证据 / 异议**：显示主张状态、引文片段、Unicode 码点区间与版本校验结论（`字面吻合 ≠ 学术核准`）、键盘可达的回查按钮以及异议待裁定卡片。
  - **底部运行记录**：显示事件列表开关与计数、`任务版本 vN`（与 `稿本版本` 严格分离）、`运行状态` 与独立的 `学术审核` 汇总徽标、费用与预算（`null` 显示「费用未知」，`0` 显式显示零，未指定币种不猜符号）。
- 窄窗口适配（`≤ 900px`）：切换为顶部标签页（`原典阅读` / `资料库` / `主张与异议`），防止侧栏永久遮挡正文。
- 键盘快捷键：`Alt+C` 对照切换、`Alt+1` 资料库、`Alt+2` 主张、`Alt+3` 事件日志；全局 `:focus-visible` 高对比焦点轮廓。

## 目录结构

```text
apps/studio/
├── src/
│   ├── contracts/studio-contract.ts   # 原样复制自 docs/handoff/studio-contract.ts
│   ├── fixtures/studio-demo.json      # 原样复制自 docs/handoff/studio-demo.json
│   ├── domain/
│   │   ├── evidence.ts                # Unicode 码点切片与引文失效判定（禁止全文搜索猜测）
│   │   ├── currency.ts                # 百万分之一货币格式化（null ≠ 0，缺币种不猜符号）
│   │   ├── runState.ts                # 运行状态机、学术审核汇总、commandId 生成
│   │   └── errorMessages.ts           # 错误码与取消语义中文恢复指引
│   ├── adapters/
│   │   ├── fixturePort.ts             # 内存 FixtureStudioPort（幂等/冲突/离线/修订/场景）
│   │   └── studioPortContext.tsx      # React Context 注入 StudioPort
│   ├── components/                    # TopBar, LibrarySidebar, SourceReader, SourceColumn, ClaimsPanel, RunLedger
│   ├── styles/                        # tokens.css, studio.css
│   └── __tests__/                     # Vitest 单元测试（23 用例）
├── e2e/studio.spec.ts                 # Playwright 浏览器端到端验收与截图脚本
├── screenshots/                       # 1440×900 与 1024×768 验收截图
├── CONTRACT-NOTES.md                  # 面向 Codex 联调的契约补充建议
├── package-lock.json
└── README.md
```

## 运行与验证命令

在 Windows PowerShell 中请使用 `npm.cmd`（macOS / Linux 使用 `npm`）：

```powershell
cd apps/studio
npm.cmd ci
npm.cmd run dev        # 启动本地开发服务器
npm.cmd run typecheck  # TypeScript 严格类型检查
npm.cmd run lint       # ESLint 检查
npm.cmd test           # Vitest 单元测试（Unicode / 失效规则 / 命令幂等 / 金额 / UI）
npm.cmd run build      # 类型检查 + Vite 生产构建
npm.cmd run test:e2e   # Playwright 浏览器验收并生成 screenshots/*.png
```

## 验收截图

- `screenshots/desktop-1440x900-initial.png` — 首次打开「桥东札记校读」（模拟数据、已暂停、费用未知、预算 ¥1.00、印刷页未核定）
- `screenshots/desktop-1440x900-evidence-highlight.png` — 点击「回查甲稿」后精确高亮「三道刻痕」并显示文字标签 `引文命中 · 甲稿`
- `screenshots/desktop-1440x900-revised-stale.png` — 点击「模拟乙稿修订」后乙稿升级为 v2，乙证据与主张显示「需复核」，甲证据仍可回查
- `screenshots/compact-1024x768.png` — 1024×768 紧凑桌面布局无横向溢出、核心操作完整可达

## 第一轮边界与待联调事项

- **未纳入本轮（按交接文档边界保留）**：真实 Rust/SQLite 运行时、Tauri 2 `invoke` 适配器、PDF.js、论文编辑器（Tiptap/ProseMirror）、图谱（Cytoscape.js）、模型配置及 Markdown/DOCX 导出。未放置任何空按钮冒充完成。
- **契约联调建议**：详见 [CONTRACT-NOTES.md](./CONTRACT-NOTES.md)（错误码诊断字段、订阅推送、长原典分段偏移、`AbortSignal` 取消语义与人工审核命令）。
