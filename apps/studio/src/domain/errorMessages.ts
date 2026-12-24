import type { Reply } from "../contracts/studio-contract";

export type ReplyErrorCode = Extract<Reply, { ok: false }>["code"];

export interface ErrorNotice {
  code: ReplyErrorCode | "ABORTED" | "UNKNOWN";
  title: string;
  message: string;
  recoveryHint: string;
  canReload: boolean;
  canRetry: boolean;
}

export function describeReplyError(code: ReplyErrorCode): ErrorNotice {
  switch (code) {
    case "CONFLICT":
      return {
        code,
        title: "版本冲突（CONFLICT）",
        message: "任务状态已更新或命令标识与内容不一致，本次操作未被应用。",
        recoveryHint: "系统已尝试拉取最新快照，请核对当前任务版本后再决定是否操作。",
        canReload: true,
        canRetry: false,
      };
    case "DENIED":
      return {
        code,
        title: "权限拒绝（DENIED）",
        message: "当前研究会话未被授予执行该命令的权限。",
        recoveryHint: "请检查工作区权限设置或联系运行时维护者后重新加载。",
        canReload: true,
        canRetry: false,
      };
    case "BUSY":
      return {
        code,
        title: "运行时繁忙（BUSY）",
        message: "后端正在处理其他命令，暂时无法接收本次请求。",
        recoveryHint: "请稍候重试，或刷新当前任务状态确认是否已完成变更。",
        canReload: true,
        canRetry: true,
      };
    case "OFFLINE":
      return {
        code,
        title: "端口已断开（OFFLINE）",
        message: "无法连接到研究运行时端口，界面不会悄悄回退到演示数据。",
        recoveryHint: "请恢复连接后点击“重新加载”或“重试”。",
        canReload: true,
        canRetry: true,
      };
    case "INVALID_STATE":
      return {
        code,
        title: "当前状态不允许此操作（INVALID_STATE）",
        message: "仅“运行中”可暂停，仅“已暂停”可继续；执行中与待人工复核状态不提供强制重试。",
        recoveryHint: "请刷新任务状态确认当前阶段。",
        canReload: true,
        canRetry: false,
      };
  }
}

export function describeLoadError(error: unknown): ErrorNotice {
  if (error instanceof DOMException && error.name === "AbortError") {
    return {
      code: "ABORTED",
      title: "请求已取消",
      message: "前端已中止本次请求，但这不代表后端已撤销或回滚任务。",
      recoveryHint: "请重新加载以核对后端真实状态。",
      canReload: true,
      canRetry: true,
    };
  }

  if (error instanceof Error && error.name === "OfflinePortError") {
    return describeReplyError("OFFLINE");
  }

  if (error instanceof Error && error.message) {
    return {
      code: "UNKNOWN",
      title: "读取项目快照失败",
      message: error.message,
      recoveryHint: "请确认运行时状态后重试。不会自动回退到模拟数据。",
      canReload: true,
      canRetry: true,
    };
  }

  return {
    code: "UNKNOWN",
    title: "读取项目快照失败",
    message: "端口返回了未知错误。",
    recoveryHint: "请点击重试。",
    canReload: true,
    canRetry: true,
  };
}
