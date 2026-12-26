**English** · [简体中文](ROADMAP.zh-CN.md)

# Scriptorium Roadmap (4.2+)

This document is the single active roadmap for contributors and researchers. Superseded draft plans, historical reviews, and internal multi-agent handoff memos were pruned in December 2026 to keep the repository clean and readable.

---

## Shipped in `v4.1.0-alpha.1` (2026-12-25)

- **Standalone Windows Desktop Deliverables:** One-click NSIS installer (`Scriptorium-Studio-4.1.0-windows-x64-Setup.exe`, ~53 MB) and portable archive (~71 MB) bundling Tauri 2, standalone PyInstaller host, Rust SQLite WAL runtime, and built Studio UI — zero Python / Node / Rust setup required.
- **Concurrent Multi-Agent Swarm Engine (`SwarmDesk`):** 3-stage concurrent DAG (`Archaeology & Lexicon` → `Contextualization, M03/M07 & Anti-Cliche Critique` → `Parallel Section Drafting & Citation Repair`) with 3 presets: `quick`, `deep_adversarial`, and flagship **`textology_10k`**.
- **Live SSE Streaming, Interactive Checkpoints & Steering:** Authenticated `POST /api/swarm/stream`, seamless switching between `Autopilot` and `Interactive Checkpoints`, mid-run live steering instructions, and per-section post-hoc rewrites.
- **Deterministic Academic Toolbox:** `diff_passages`, `lexicon_register`, `verify_citations` (auto-repair + hard unknown-ID strip), `SupportAssessment/1`, M07 reading cards (`validated: false`), and auto-generated `FigureIR/2` argument graphs.
- **Dual-Mode Governance & Local `.env.local` Vault:** Default `Autopilot + Soft Budget` for fluid swarm drafting and post-hoc human editing (switchable to `Strict Audit + Hard Gate`), plus UI-managed local provider API keys stored exclusively in `<workspace>/.env.local`.
- **Live 18,109-Char `textology_10k` Showcase:** Real 1845/1888 German + 2007 English witnesses with `deepseek-v4.1-flash-1214` + `glm-5.4` cross-model critic (`strictOk: true`, `0` unknown IDs, `36` anchors, `28` native tool calls, `5,346` SSE frames).

---

## Shipped in `v4.2.0-beta.1` (2026-12-26)

[Release `v4.2.0-beta.1`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) · [Beta Acceptance Guide (ZH)](guides/beta-acceptance.zh-CN.md)

- **Six Native Desktop Targets + Plugin:** Published Windows, macOS, and Linux packages for both x64 and ARM64 (`Setup.exe` / `.app.zip` / `.deb` + portable archives), standalone `3.6.0` MCP/ACP plugin, per-target `SHA256SUMS.txt`, and unified `desktop-manifest.json` verified by `collect-desktop` (`Release artifacts #6`, `Main CI #86`).
- **Keyless Offline *Theses on Feuerbach* Case:** Bundles both German witnesses (1845 / 1888) and the 2007 Carl Manchester English translation (Wikisource revision `14794076`) with source attribution, body SHA-256 hashes, reconstructed guide links, longer Chinese draft, bilingual editing/restart persistence, 4-file draft export, and local feedback.
- **Budget & Bilingual Safeguards:** Hard budgets restrict swarms to local models while cloud calls use individual reservations and unknown costs block further runs until reconciled. Single-language reruns yield forkable candidates, and single-section rewrites archive prior text/reviews while keeping the other language and its reviews intact.
- **Windows x64 Local Verification:** Completed keyless UI walkthrough, 4-file export inspection, and isolated 4.1→4.2 upgrade/uninstall data-retention checks. Physical desktop verification on the remaining five targets remains open for beta testers.

## Subsequent milestones

1. **4.3 Personal research.** Import PDFs and Zotero records, anchor page-level citations and return to the original page. Run local OCR first on scanned/mixed PDFs, compare engines on difficult pages (cloud calls require explicit authorization specifying pages, provider, and cost), preserve original images/initial OCR/manual corrections, and flag only affected citations for review. Verify bilingual export.
2. **4.4 Evaluation and peer review.** Lock at least two mutually invisible independent blind ratings before peer review of the same materials. Retain disagreements, replies and revisions. Recompute location accuracy, 95% Wilson CI, and agreement — including fixing `scripts/eval_v0_runner.py` (`evaluate_l2`) so undefined Cohen's κ when `1 - pe == 0` is reported explicitly instead of `1.0`. The project lead organizes academic validation.
3. **4.5–5.0 Proposed direction.** Use the Feuerbach case for the first bilingual review, then develop recoverable research archives, method documentation, public cases and contributor guidance.

## Intentionally Parked / Experimental

Kept working and tested in the repository (collapsed by default in Studio) without blocking the core research workflow:

- Lean 4.19.0 first-order logic expansion
- Dedicated Research Notebook UI
- PGFPlots / Graphviz / Pandoc journal-specific style engines
- Multi-user PostgreSQL server deployment
- LoRA / fine-tuning pipelines (pending Stage 3 benchmark completion)
