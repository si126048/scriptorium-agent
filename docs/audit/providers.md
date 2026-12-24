# P0-E03 · 模型接入与实测边界

下表是适配目标。资料来源为各家接口文档，当前仓库由宿主调用模型。此次未调用模型，所有真实端点、价格和账号可用性均为未验证。

| 系列与依据 | 首选接口与凭据 | 优先测试 |
|---|---|---|
| [GPT](https://developers.openai.com/api/reference/resources/responses/methods/create) | Responses，API Key | 流事件、工具结果回填、用量 |
| [Claude](https://platform.claude.com/docs/en/api/messages/create) | Messages，[开发者密钥](https://platform.claude.com/docs/en/api/overview) | 内容块、工具调用 ID、版本头 |
| [Gemini](https://ai.google.dev/gemini-api/docs/generate-content) | generateContent，项目密钥 | parts、函数应答、拒绝原因 |
| [DeepSeek](https://api-docs.deepseek.com/) | OpenAI 兼容，Bearer | 兼容字段、流中断与用量 |
| [Qwen](https://help.aliyun.com/zh/model-studio/compatibility-of-openai-with-dashscope) | 百炼兼容接口，分地域密钥 | 地域与端点对应、结构化输出 |
| [GLM](https://docs.bigmodel.cn/cn/guide/develop/openai/introduction) | 智谱兼容接口，API Key | 独立 base URL、工具参数 |
| [Kimi](https://platform.moonshot.cn/docs/api/chat) | Chat Completions，Bearer | 区分部署地址、上下文与错误返回 |
| [本地候选 Ollama](https://docs.ollama.com/openai) | 本机回环兼容接口，按部署配置鉴权 | 离线运行、禁用云端回退 |

## 验收记录

1. 七个系列与本地接口各自保存脱敏协议样例。验证流式结束、工具参数不全、取消、限流和错误分类。兼容协议不能推定某模型具备全部功能。
2. 在项目许可、地域、账号与预算明确后，各选一个国内、国外真实端点。用同一组获准的中英文片段做定位、反例、结构化输出及修订，人工核对来源。至少一个完成 C01。模拟与实测分栏。
3. 每次记录供应商、端点地域、模型 ID、日期、输入和输出用量、缓存、重试、时延、账单及失败原因。定价按实际模型和部署合同登记币种、生效日及每百万 token 单价。未知费用不能记零。预算未定时只跑离线测试。
4. 本次未取得可核验的账号清单、地区授权、预算和结算价。运行环境中未见所查常用供应商密钥变量，未读取凭据文件。实测前由项目负责人确认。不得用更换端点绕过原文使用限制。
