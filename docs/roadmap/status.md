# Scriptorium 4.0 开发进度

## 本地 Studio 联调

使用 [本地启动入口](../../apps/studio/README.md) 连接 React、Python 和 Rust 项目快照。已有项目创建、馆藏与个人导入、摘录和证据回查、主张及回应、规则对读、角色配置、文稿编辑、审批记录、导出和历史恢复。浏览器联调用合成文本走通两种语言、下载和重开。真实云端、C01 学术验收、外部连接器和模型训练未据此判定通过。下方保留各轮历史。

## Studio 首轮前端交付

Gemini 的 [Studio 工作台](../../apps/studio/README.md) 已加入本地工作树，使用合成数据和 FixturePort。前端支持双稿对照、证据回查、模拟修订及运行状态操作。真实数据桥接尚未完成，见 [契约联调建议](../../apps/studio/CONTRACT-NOTES.md)。

Rust 工作区快照命令和 apps/host 内的研究、模型与出版模块为开发中的基础代码，尚未接到 Studio。下方各轮记录反映当时的状态。

## P1 第二轮 · 本地稿本核对

Rust CLI 经本地网关策略检查，按 PhiloForge 目录读取指定条目并校验来源和正文哈希。使用稿本首尾标识限定检索区间，按词句生成待核位置，通过临时目录内的独立 Python 进程驱动固定版本 Misaka，用模拟流调用引文工具。Rust 对返回的位置与哈希再校验，保存独立的 verified.json 和 note.md。文件仅在本地生成。

在仓库根目录用 PowerShell 复现。首次运行可依次执行 prepare、verify、run、replay。后续直接执行 run 或 replay。演示配置引用本机已有的资料库编号，不包含整篇阅读稿。

```powershell
cargo build --locked
foreach ($topic in 'theses','theses-1888') {
  $a = @('research',"examples/$topic.json",'../PhiloForge-Library','../Scriptorium-P0/reference/Misaka-Agent','output/theses')
  .\target\debug\scriptorium-cli.exe @a run
  .\target\debug\scriptorium-cli.exe @a replay
}
```

- 两份稿本各核对 3 句。prepare 后状态暂停，verify 后版本 5，run 后版本 6，replay 只读检查已生成笔记。verify 之后的两步均未启动 Worker。37 项本地测试通过，其中 Rust 15 项、Python 22 项。
- 这是明确边界与关键词下的字面核验。尚无自主研究、语义判断、联网模型、正式页码或学术批准。仅离线只读工具允许在未保存结果时重试。尚未验证强制断电、付费调用恢复与操作系统级沙箱。
- 前端未实现。[Studio 交接说明](../handoff/README.md) 含合成数据和提议契约。下一项是确定只读项目快照与稿本定位映射，随后再接入受控运行命令。

## P1 第一轮 · 离线验证

在 [P0 审计基线](../audit/overview.md) 上增量开发。现有 3.6 插件仍可使用。下表仅涵盖本地 Windows 测试，未验证真实供应商或完整 C01 案例。

| 工作包 | 通过的检查 | 下一项验收 |
|---|---|---|
| [P1-M01 模型网关](../../crates/model-gateway/src/lib.rs) | 配置往返、别名冲突、角色默认与覆盖、端点授权、拒绝缺失能力和超限请求、模拟调用 | 实现消息块、工具事件与用量协议。补齐七系列与本地端点的离线契约样例 |
| [P1-R01 事件存储](../../crates/storage/src/lib.rs) | SQLite WAL、事务快照、项目与运行分区、版本冲突、并发去重、失败回滚、重启重放、未知费用暂停、备份重开 | 进程意外退出测试、持久化待发队列、执行权限与产物引用 |
| [命令行演示](../../crates/cli/src/main.rs) | 启动、暂停、关库重开、恢复、预留、结算、结束。相同数据库执行两次，模拟调用次数为 1 和 0，版本均为 6 | 用 Rust 调度受控 Python Worker，做中断恢复演练 |
| [Misaka 实验](../../scripts/verify-misaka-offline.py) | 固定上游版本，模拟两轮模型输出，Agent 调用 Scriptorium 引文工具，接受正文并拒绝标题 | 当前为独立 Python 测试。需经 Rust 网关、进程隔离、取消和超时验证 |
| [资料库引文](../../tests/test_front_matter.py) | 引文定位排除开头 YAML 区域，保留原字符偏移。使用《提纲》候选稿临时复测，正文通过，篡改句和标题被拒 | 搜索和阅读仍保留原文件内容。继续区分编者注、正文、译本和纸本页码。安全拦截的 1 篇仍待核查 |

## 本地复现

在仓库根目录运行。首次构建需要 Rust 工具链、C 编译器与依赖下载。Python 使用已有开发环境。示例仅处理合成数据，请给演示使用独立的新文件名。

```powershell
cargo fmt --all --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
cargo run -p scriptorium-cli -- check crates/model-gateway/examples/offline.json
cargo run -p scriptorium-cli -- demo demo-local.sqlite3
cargo run -p scriptorium-cli -- demo demo-local.sqlite3
python -m ruff check scriptorium tests scripts
python -m pytest -q --tb=short
python scripts/verify-plugin.py
python scripts/verify-misaka-offline.py ../Scriptorium-P0/reference/Misaka-Agent
```

本轮 11 项 Rust 测试、22 项 Python 测试及两个独立联调脚本通过。最后一条需要 [固定提交的干净 Misaka 源码](../audit/misaka-integration.md) 和相应依赖。CI 增加了 Rust 工作区检查，远程 CI 尚未运行。

## 边界与下一步

- 当前只执行 Mock。配置用环境变量名引用密钥，不可将密钥写入端点或标识符。联网前需验证地址解析、禁用未授权重定向、检查各供应商凭据及项目外发政策。
- 运行日志每次追加前全量重放并核对快照，适用于短演示。预算使用同一币种的百万分之一单位，示例预算为零。运行中只允许一笔待结算请求。中断后遇到已预留但未确认的调用禁止自动重试，后续需补人工对账入口。
- 下一轮先把两个独立验证接成一条流程。用合成片段驱动 Rust 任务、Python 单工具与引文核验，在工具结果返回前后中断，确认能够恢复或明确暂停，且不会重复执行。
- 学术线同步补齐 1844 手稿、1857《导言》与《资本论》卷一第一章第四节，核定《提纲》版本。原典使用、外发范围、API 预算及评审安排仍按 P0 清单落实。
