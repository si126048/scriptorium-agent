# 安全策略 · Security Policy

## 信任模型与设计边界

- **本地回环架构**：Scriptorium 4.0 Studio 默认仅绑定 `127.0.0.1:43127`，启用每会话随机 CSRF 令牌（`X-Studio`）、`Origin`/`Host` 校验与严格 CSP（`default-src 'self'`）。**切勿将此端口直接暴露到公网或不可信局域网。**
- **凭据不落盘**：模型与学术 API 密钥仅从启动环境变量读取（参见 [.env.example](.env.example)），不会写入 SQLite、日志、导出清单或截图。
- **未加密单用户数据库**：本地 SQLite 工作区与私有档案 ZIP 为**未加密文件**，可能包含你导入的原文摘录与笔记；请自行做好本机磁盘保护，切勿直接公开上传私有档案。
- **模型建议与隔离**：模型建议不能绕开人工确认直接修改原典或发布定稿；Research Notebook 单元采用 AST 白名单与代码哈希审批后在隔离的 `python -I` 子进程运行。

## 报告安全漏洞

如发现安全漏洞（例如 CSRF/SSRF 绕过、路径穿越、凭据泄露或沙盒逃逸），**请勿直接提交公开 Issue**。请优先通过以下方式私密报告：

1. GitHub 仓库的 **Security → Report a vulnerability**（Private Vulnerability Reporting）。
2. 如该入口未开启，请先发一个不含复现细节的空标题 Issue 请求私密联系方式。

请在报告中说明：受影响版本/提交、复现前提（本地/插件/脚本）、潜在影响与建议修复思路。
