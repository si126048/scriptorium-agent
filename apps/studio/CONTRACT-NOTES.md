# StudioPort 契约联调建议（CONTRACT-NOTES）

> 本文档供 **Gemini（Studio 前端）** 与 **Codex（Rust 运行时 / Tauri 桥接）** 在联调前共同确认。第一轮实现严格遵循 `docs/handoff/studio-contract.ts` v0.1，未改动契约签名。

## 1. 错误回执（`Reply`）建议补充诊断信息

当前失败回执仅含枚举码：

```ts
| { ok: false; code: "CONFLICT" | "DENIED" | "BUSY" | "OFFLINE" | "INVALID_STATE" }
```

**联调建议**（向后兼容扩展可选字段）：

- `currentRevision?: number` — 在 `CONFLICT` 时直接告知最新 `run.revision`，减少一次往返并便于明确提示“任务版本已从 vX 变为 vY”。
- `message?: string` — 适合直接展示给研究者的脱敏中文说明（禁止包含密钥、本地绝对路径或原始堆栈）。
- `retryable?: boolean` — 供 UI 准确判断 `BUSY` / `OFFLINE` 是否提供重试入口。

## 2. `source.revision` 与 `run.revision` 的事件推送与增量同步

第一轮已经严格区分两者：
- `run.revision` 管任务控制命令（`Pause` / `Resume`）的乐观并发。
- `source.revision` 管稿本内容与证据字符偏移（`[start, end)`）的有效性。

**联调建议**：
- 在 Tauri 2 桌面端补充事件订阅通道（例如 `subscribe(projectId, handler): () => void`），当后端检测到资料库稿本更新、任务状态从 `InFlight` 变为 `Paused`/`Finished`/`NeedsReview` 时推送轻量通知或新 `Snapshot`。
- 若希望审计稿本修订历史，可在 `events` 中增加可选 `scope: "run" | "source"` 字段，避免与任务控制版本号混淆。

## 3. 大体量原典文本的分段投影与定位契约

当前样例为单节短文，`Source.text` 全量传输并在前端用 `Array.from(source.text)` 按 Unicode 码点切片。

**联调建议**：
- 对整章/整部哲学原典（数万字以上），建议运行时支持按段落/窗口分段投影（保留该段起始全局码点偏移 `baseOffset`）或保留当前节级投影并补充前后翻节指针（`prevLocator` / `nextLocator`）。
- 明确约束后端输出的 `start`/`end` 始终基于**未 trim、未换行转换、未 NFC/NFD 规范化**的同一份 `source.text` 字符串，避免前后端 Unicode 规范化差异导致偏移。

## 4. `AbortSignal` 与 Tauri 2 命令桥接语义

- 桌面桥接层可通过 `invoke("studio_load_snapshot", { projectId })` 与 `invoke("studio_send_command", { command })` 替换 `FixtureStudioPort`。
- 明确前端 `AbortSignal` 取消时仅放弃等待回执，**不代表后端已撤销或回滚任务**；界面已按此文案提示，联调时请后端确保通过 `commandId` 幂等去重。

## 5. 后续轮次：学术审核与异议裁定命令

第一轮遵循最小边界，只暴露 `Pause` / `Resume`。后续引入人工审核流程时，建议新增独立命令类型（例如 `ApproveSource`、`RejectSource`、`ResolveClaim`、`AddObjection`），且同样携带 `expectedRevision` 与 `commandId`，继续保证 `Finished`（执行结束）与 `approved`（学术核准）严格分离。
