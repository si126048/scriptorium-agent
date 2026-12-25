# 外部模型与学术工具联调参考（配置模板）

更新：2026-12-25

> **诚实状态声明：** 本文按常见开源项目的标准接入方式整理配置模板与环境变量。**除标注「已实网验证」的条目外，其余条目当前仅完成离线 Mock 或协议层实现，尚未逐一进行真实账号实网联调**；使用者可按需自行填入环境变量启用。

---

## 1. 联调状态总览

| 服务 / 协议 | 环境变量 / 本地地址 | 当前验证状态 | 说明 |
| :--- | :--- | :---: | :--- |
| 阿里云百炼 / DashScope（`deepseek-v4.1-flash-1214`） | `DASHSCOPE_API_KEY` | **已实网验证** | 2026-12-24 完成 5 次合成短文流式调用烟测 |
| Crossref 元数据查询 | 无需密钥（只读 REST） | **已实网验证** | `bibFetch`/`bibApply`/`bibBind`、`csl`/`bibtex`/`ris` 导出通过 |
| OpenAlex 单条 DOI 查询 | 无需密钥（可选 `OPENALEX_API_KEY`） | **已实网验证** | 单条 DOI 正常；未认证关键词检索受 `daily_budget` 限制 |
| OpenAI Responses API（`store: false`） | `OPENAI_API_KEY` | **参考模板 / 离线 Mock** | 见 `scripts/verify-openai-acceptance.py`；ChatGPT 订阅 ≠ API 额度 |
| OpenRouter / Anthropic / Gemini | `OPENROUTER_API_KEY` / `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` | **参考模板 / 离线 Mock** | 已对齐协议适配层与流式归一化，不新增供应商代码 |
| Zotero 7 本地 / Web API | `http://127.0.0.1:23119` 或 `ZOTERO_API_KEY` | **参考模板 / 离线 Mock** | 本机需开启 Zotero 桌面端本地 API 或配置只读密钥 |
| Obsidian Bridge | `apps/obsidian/` | **本地合成验证** | 导入 `ScriptoriumNotes/1` 三方合并审阅提案 |
| 3.6 MCP 宿主（Qoder / DSH / Zed） | `integrations/` 模板 | **参考模板** | 已验证 MCP stdio 协议与 Codex 配置片段 |

---

## 2. 常用环境变量注入方式

密钥**只通过当前终端会话注入**，严禁写入 Git 仓库、截图或日志：

**Windows PowerShell：**
```powershell
$env:OPENAI_API_KEY = "<YOUR_API_KEY>"
$env:OPENALEX_API_KEY = "<YOUR_API_KEY>"
$env:ZOTERO_API_KEY = "<YOUR_READONLY_KEY>"
.\studio.ps1
```

**macOS / Linux：**
```sh
export OPENAI_API_KEY="<YOUR_API_KEY>"
export OPENALEX_API_KEY="<YOUR_API_KEY>"
export ZOTERO_API_KEY="<YOUR_READONLY_KEY>"
./studio.sh
```

---

## 3. 各接入点参考步骤

### 3.1 OpenAI Responses API（ChatGPT 系列模型）
- 前往 `platform.openai.com` 创建 API 项目与密钥（与 Plus/Pro 网页订阅计费独立）。
- 本地默认离线自检：`python scripts/verify-openai-acceptance.py`
- 自行付费验证：`python scripts/verify-openai-acceptance.py --confirm-paid --model <model_id> --reserve-micros <usd_micros>`
- 协议默认设置 `store: false`，不保存云端会话状态。

### 3.2 阿里云百炼 / DashScope
- 配置 `DASHSCOPE_API_KEY` 后，在 Studio「模型与费用」中为对应角色绑定百炼与模型 ID。
- 可复跑脚本：`python scripts/verify-bailian-acceptance.py --confirm-paid --model deepseek-v4.1-flash-1214`

### 3.3 Zotero 7（本地优先 / 只读同步）
- **桌面端本地 API**：在 Zotero 7 设置 → 高级中启用「允许本机其他应用程序与 Zotero 通信」（默认 `127.0.0.1:23119`）。
- **Web API**：在 Zotero 设置创建**仅只读** API 密钥，通过 `ZOTERO_API_KEY` 注入。
- 导入后以 CSL-JSON 形式进入「书目管理」，冲突条目须人工裁决，绝不覆盖原文快照。

### 3.4 Crossref 与 OpenAlex
- Crossref 默认无需密钥即可只读查询 DOI 与书目字段。
- OpenAlex 无密钥仅适合单条 DOI 查验；如需高频关键词检索，建议申请免费或按需密钥并设置 `OPENALEX_API_KEY`。

### 3.5 Obsidian Bridge
- 可选桌面插件源码位于 `apps/obsidian/`，将选中笔记导出为 `ScriptoriumNotes/1` 提案包。
- 在 Studio「Obsidian 笔记」导入后，按 **base / current / incoming** 三方对比并人工确认冲突项。

### 3.6 MCP / ACP 宿主（3.6.0 插件）
```sh
python -m scriptorium config --host codex --workspace "/ABS/PATH/TO/RESEARCH"
```
支持 `codex`、`cursor`、`claude`、`vscode`、`zed`、`qoder`、`dsh` 静态片段模板（见 `integrations/`）。将生成片段手动合并至对应宿主配置文件后重启宿主会话即可看到 12 个证据锁定工具。
