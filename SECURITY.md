**English** · [简体中文](SECURITY.zh-CN.md)

# Security Policy

## Trust Model & Design Boundaries

- **Loopback-Only Runtime:** Scriptorium 4.0 Studio binds strictly to `127.0.0.1:43127`, enforces per-session CSRF tokens (`X-Studio`), validates `Origin` and `Host` headers, and serves a strict Content Security Policy (`default-src 'self'`). **Never expose this port to the public internet or an untrusted LAN.**
- **Environment-Only Credentials:** Model and connector API keys are read solely from startup environment variables (see [.env.example](.env.example)). They are never written to SQLite, logs, export manifests, or screenshots.
- **Unencrypted Single-User Storage:** Local SQLite workspaces and exported private archive ZIPs are **unencrypted files** that may contain excerpts and personal research notes. Protect them with local disk security and never publish raw private archives.
- **Advisory Models & Sandboxed Compute:** Model outputs can never modify primary sources or approve formal releases without human sign-off. Research Notebook cells use an AST allowlist plus code-hash approval and execute inside isolated `python -I` subprocesses.

## Reporting a Vulnerability

If you discover a security issue (such as a CSRF/SSRF bypass, path traversal, credential leak, or sandbox escape), **do not open a public Issue with exploit details**.

1. Prefer GitHub **Security → Report a vulnerability** (Private Vulnerability Reporting).
2. If that option is unavailable, open a minimal Issue without reproduction details requesting a private contact channel.

Please include the affected version or commit, reproduction prerequisites (local runtime / plugin / script), potential impact, and any suggested mitigation.
