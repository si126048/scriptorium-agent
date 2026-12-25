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

## Active Next Priorities

1. **First Human-Peer-Reviewed Bilingual Study:** Complete scholarly peer review and MEGA² cross-checking on the *Theses on Feuerbach* (1845 vs 1888) case study.
2. **Philologist Lexicon Scheduling:** Ensure `stage1-philologist` invokes `lexicon_register` early on every `textology_10k` run so the shared terminology table is populated before drafting.
3. **Cross-Platform Desktop Packaging:** Extend `scripts/build-desktop-bundle.py` to macOS (Apple Silicon / Intel) and Linux AppImage/DEB builds.
4. **PDF.js Native Text-Selection Overlay:** Replace raw offset entry with visual PDF page highlight and direct excerpt locking.
5. **Live Ecosystem Workflows:** End-to-end verification and polish for Zotero 7, Obsidian note bridge, and OpenAI Responses native API.
6. **Stage 3 Evaluation (`eval_v0_runner.py`):** Double-blind L1/L2 rating (Cohen's kappa) comparing bare prompting vs evidence-locked swarm runs.

---

## Intentionally Parked / Experimental

Kept working and tested in the repository (collapsed by default in Studio) without blocking the core research workflow:

- Lean 4.19.0 first-order logic expansion
- Dedicated Research Notebook UI
- PGFPlots / Graphviz / Pandoc journal-specific style engines
- Multi-user PostgreSQL server deployment
- LoRA / fine-tuning pipelines (pending Stage 3 benchmark completion)
