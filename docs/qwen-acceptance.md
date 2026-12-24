# Qwen / DeepSeek（阿里云百炼）真实研究验收指南

本指南用于在你**自行提供 API Key 与明确预算上限**后，在本机独立完成 **Scriptorium 4.0 Studio + 阿里云百炼（DashScope OpenAI-compatible 端点，如 `qwen-plus` 或 `deepseek-v4.1-flash-1214`）** 的真实工程与研究流程验收。

> **安全与诚实边界：**
> - 本仓库**绝不**保存、记录或提交任何真实 `DASHSCOPE_API_KEY`。
> - 所有自动化 CI 与 `verify-studio-gate.py` 仅使用合成文本与本机回环 Mock 服务；实机验收脚本 `scripts/verify-bailian-acceptance.py` 必须显式传入 `--confirm-paid` 才会联网调用。
> - **工程通过 ≠ 学术核准**：模型输出仅为待审材料，不能代替原典核查或正式同行评审。
> - **最新实机记录（2026-12-24）：** 已用合成短文完成阿里云百炼 `deepseek-v4.1-flash-1214` 全链路工程烟测（5 次流式调用，共 `1990` input / `2906` output tokens，4/4 研究与写作角色 `2/2` 引文标记完整保留，`costBeforeSettle=null` 阻断对账、Lean 4.19.0 `verified`、中英 8 项导出及 `render.py` 重建、`restore` 全部通过）。其余云端供应商与 C01 正式学术审查仍未验证。

---

## 1. 端点与环境变量约定

| 项目 | 仓库配置（`apps/host/providers.py`） |
| :--- | :--- |
| 供应商名称 | `Qwen` |
| 协议 | `chat`（OpenAI-compatible Chat Completions，启用 SSE 流式与 `stream_options.include_usage`） |
| 默认端点 | `https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions` |
| 密钥环境变量 | `DASHSCOPE_API_KEY`（仅在启动当前终端会话时临时注入） |
| 费用结算策略 | **云端调用返回后 `cost` 强制保持 `null`（费用未知），暂停后续请求直至人工核对百炼账单并点击「确认实际金额」** |

---

## 2. 启动前准备（仅当前 PowerShell 会话生效）

```powershell
# 1. 在当前终端会话临时设置密钥（切勿写入脚本、配置文件、截图或 Git）
$env:DASHSCOPE_API_KEY = "<你的百炼 API Key>"

# 2A. 方式一：一键运行受控全链路实测脚本（隔离临时目录、仅合成短文、默认上限 5.00 CNY）
python scripts/verify-bailian-acceptance.py --confirm-paid --model deepseek-v4.1-flash-1214 --budget-cny 5.0

# 2B. 方式二：启动交互式 Studio 工作台自行验收（建议独立测试目录）
.\studio.ps1 -HomeDirectory ".\.scriptorium\qwen-acceptance" -NoBrowser
```

> 启动后在浏览器打开终端打印的 `http://127.0.0.1:43127/` 地址。结束后直接关闭终端即可自动清除该会话环境变量。**提示：** 阿里云百炼同时托管 Qwen 与 DeepSeek 系列兼容模型（如 `deepseek-v4.1-flash-1214`）；如使用思考模式模型，百炼返回的 `completion_tokens` 会包含思考 token，而 Scriptorium 按规范仅保存与展示可见 `content`，不保留私有思考内容。

---

## 3. 分步实测流程（从 64-token 探针到档案恢复）

1. **新建验收项目**：选择你拥有合法使用权限的短文本或公版文献（至少 2 个版本以便体验双稿对读；切勿上传未经授权或敏感材料）。
2. **模型与预算配置**：进入「模型与费用」：
   - 角色选 `主研`，供应商选 `Qwen`，填写你的百炼可用模型 ID（例如 `qwen-plus` 或账户已开通型号）；
   - 设置保守的项目预算（例如 `1.00 CNY`），点击「保存配置」。
3. **64-token 连通性探针**：
   - 点击「预览连通性检查 · 仅发送固定短句」，确认预览内容仅为 `Reply with the single word OK.`；
   - 填写较小预留金额（例如 `0.02 CNY`），勾选授权并执行；
   - 检查「调用与对账」是否显示 `returned`、`连通性检查 通过`、`requestId` 及输入/输出 token 数；
   - 登录百炼控制台核对实际账单金额，填入「账单实付」并点击「确认实际金额」以解除下一轮调用阻塞。
4. **单轮证据受控分析**：
   - 在阅读器中选中原文并「选文摘录」，建立主张与异议；
   - 在「模型与费用」勾选 1–2 条有效引文、填写本轮任务，点击「预览完整请求文本」并确认无敏感信息后单次发送；
   - 核查返回内容是否保留 `[[证据编号]]` 标记，随后在账目中完成对账。
5. **全链路收尾验收**：
   - 「科研图形」生成术语频次图并预览 PNG / 审查哈希；
   - 「文稿与出版」保存中英文独立文稿，检查未审草稿标识，完成 4 项人工审查后批准本地定稿并导出 MD / DOCX / Typst PDF / LaTeX ZIP / 私有档案 ZIP；
   - 「修订历史」恢复至早先修订，确认审查状态已清空重置、但历史 `calls` 与预算完整保留。

---

## 4. 验收后反馈清单（脱敏，勿贴密钥或全文）

如发现异常，请只回传以下脱敏信息以便我定位修复：
- 所用模型 ID、发生步骤（探针 / 单轮 / 队列 / 导出 / 恢复）
- `state`、`completion`、`errorKind`、`usageKnown`、`streamed`、`requestId`
- 实际耗时、界面提示文案、与百炼账单的 token / 金额偏差（如有）
- 复现所需的最小脱敏步骤（**严禁粘贴 API Key、完整响应体或私人原典**）
