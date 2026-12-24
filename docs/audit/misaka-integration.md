# P0-E02 · Misaka 接入判定

审计基线为 [Luciole-Studio/Misaka-Agent 0.19.35](https://github.com/Luciole-Studio/Misaka-Agent/tree/37977c8db81b22e116be221cd981eb59db1c8859)，提交 37977c8db81b22e116be221cd981eb59db1c8859。本机已有的 Python 分发包为 0.18.11。两者分开管理，未升级用户安装。以下路径相对固定源码。

| 能力 | 证据 | 审计判断 |
|---|---|---|
| Agent 构造 | misaka/agent/agent.py 的 Agent、AgentOptions、initialState.tools、streamFn、getApiKey | 可注入工具与模型流。必须显式注入，缺失时会使用默认流 |
| 任务和事件 | misaka/agent/agent_loop.py 的 agentLoop(prompts, context, config, signal, streamFn) | 返回事件流。工具调用、上下文转换已有上游测试 |
| 取消和继续 | Agent.abort、continue_、agentLoopContinue | 可见取消信号和上下文续跑路径。未证明断电恢复或计费幂等 |
| 研究调度 | misaka/core/research/workflow.py、serve/research_worker.py、serve/research_store.py | 自有任务与写入路径。首个适配实验只用 Agent 层，避免双重调度 |
| LCM | misaka/extensions/misaka_lcm/native/context_engine.py | 单独评估压缩前后反例与授权撤销。不得成为证据来源 |
| PageIndex | misaka/core/documents/pageindex/ | 可研究目录定位。不能代替版本、原页和人工复核 |

在固定源码根目录执行 python -m pytest -q tests/test_agent_loop.py --tb=short，40 项通过，16.71 秒。上游 conftest 将 MISAKA_HOME 指向临时目录并设为离线。仅验证此测试文件，未跑全套或 Scriptorium Adapter。

## 下一步隔离实验，尚未实施

1. 在独立 Python 3.12 环境固定上述提交及依赖。启动临时工作目录，禁用用户配置、网络和真实密钥。使用 AgentOptions 显式传入一个只读合成片段工具与模拟 streamFn。禁止自动发现其他工具。
2. Rust 为一次任务分配 run_id、step_id 和幂等键。Worker 仅接受限定任务，返回带序号的开始、工具请求、结果、用量与终止事件。验证未知工具和非法参数被拒绝。
3. 在工具结果返回后中断进程，从 Rust 已持久化的快照和事件恢复。已完成工具只执行一次，未知计费状态暂停核对。对照正常路径检查证据 ID、异议及终态。
4. 流取消、子进程失联、重复事件、密钥误写、并发冲突任一不合格，不接入正式项目。保留原 MCP 工具作为独立对照。

## 许可文件

固定仓库 LICENSE 和 NOTICE 标明 Apache-2.0。若分发上游代码或派生部分，审阅并保留相关声明及变更记录。THIRD_PARTY_NOTICES.md 列出 Pi 的 MIT 声明（misaka/LICENSE.pi）和 PageIndex 的 MIT 声明（LICENSE.PageIndex）。agent.py 标注译自 Pi v1.1.0，第三方说明另列 v1.3.0 对照资料，应按实际引入的文件核对。LCM 及传递依赖尚未完成逐项分发审核。
