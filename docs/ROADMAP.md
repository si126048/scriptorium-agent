**English** · [简体中文](ROADMAP.zh-CN.md)

# Scriptorium Roadmap (4.1+)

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

## 4.2 public beta preparation

The project lead coordinates development with AI assistance. Release the six Windows, macOS and Linux x64 and ARM64 packages together after internal acceptance on physical machines or matching cloud desktops. Publish the Bilibili walkthrough and invite testers and contributors at launch.

- Verify hard budget enforcement, preservation of bilingual manuscripts and reviews, and saving a rerun as a separate project. Hard budgets allow local swarms. Cloud calls use individual reservations.
- The offline Feuerbach case includes both German witnesses, the complete Carl Manchester translation, bilingual drafts and the longer Chinese draft. The guide and evidence links are reconstructed from showcase materials.
- Record the package version and checksum, installation, keyless walkthrough, source lookup, editing, restart, four draft exports and feedback for each target. Track build and browser results separately.

## Subsequent milestones

1. **4.3 Personal research.** Import PDFs and Zotero records, anchor citations and return to the source page. Run local OCR first, compare engines on difficult pages and retain corrections. Flag affected citations for review.
2. **4.4 Evaluation and peer review.** Lock independent blind ratings before peer review of the same materials. Retain disagreements, replies and revisions. The project lead organizes academic validation.
3. **4.5–5.0 Proposed direction.** Use the Feuerbach case for the first bilingual review, then develop recoverable research archives, method documentation, public cases and contributor guidance.

## Intentionally Parked / Experimental

Kept working and tested in the repository (collapsed by default in Studio) without blocking the core research workflow:

- Lean 4.19.0 first-order logic expansion
- Dedicated Research Notebook UI
- PGFPlots / Graphviz / Pandoc journal-specific style engines
- Multi-user PostgreSQL server deployment
- LoRA / fine-tuning pipelines (pending Stage 3 benchmark completion)
