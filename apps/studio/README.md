# Scriptorium 4.0 Studio（第一轮前端交接实现）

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
