**English** · [简体中文](CHANGELOG.zh-CN.md)

# Changelog

All notable changes are documented in this file. Versioning follows Semantic Versioning; tags with `-alpha` or `-beta` suffixes are public pre-releases.

## [v4.2.0-beta.1] - 2026-12-26 (Public Beta)

- Open an offline Feuerbach case, locate source passages, edit and export drafts, and save local feedback. The bundled witnesses retain source and translator credits.
- Swarm runs and rewrites preserve budget settings. Hard budgets restrict swarms to local models. Cloud calls use individual reservations. Reruns of existing manuscripts produce candidates for comparison or saving in a separate project.
- Build Windows, macOS and Linux packages for x64 and ARM64 with checks for target, checksums and case consistency. See the [desktop acceptance guide](docs/guides/beta-acceptance.zh-CN.md).

## [v4.1.0-alpha.1] - 2026-12-25 (Pre-release)

> **Scope:** Major usability, multi-agent swarm, and standalone Windows desktop release. Researchers can now install and run Scriptorium with **zero Python / Node / Rust setup**, configure API keys locally in `.env.local`, and run streaming concurrent research swarms producing 10K–18K-word anchored drafts ready for post-hoc human editing.

### Added
- **Concurrent Multi-Agent Swarm Engine (`apps/host/swarm.py`, `agent_runner.py`, `swarm_tools.py`):** 3-stage concurrent DAG (`Archaeology & Lexicon` → `Contextualization, M03/M07 & Anti-Cliche Critique` → `Parallel Section Writing & Citation Repair`) with 3 built-in presets (`quick`, `deep_adversarial`, and flagship **`textology_10k`**).
- **Native Streaming Tool Loop & Pluggable Misaka Hook:** `NativeSwarmRunner` supports OpenAI native function calling with inline `<tool_call>` fallback, bounded exponential-backoff retries, optional fallback model switching, and `MisakaAgentRunner` detection hook.
- **Deterministic Academic Toolbox:** Activated `diff_passages` (word-level edition alignment), `lexicon_register` (shared terminology register), `verify_citations` (automatic repair + hard strip of unknown IDs), `upsert_claim_and_assessment`, `record_debate`, `save_m07_card`, and auto-generated `FigureIR/2` argument graphs.
- **Live SSE Streaming, Interactive Checkpoints & Steering (`SwarmDesk.tsx`):** Authenticated `POST /api/swarm/stream` SSE broker with replay and heartbeats; switch seamlessly between `Autopilot` and `Interactive Checkpoints`; inject mid-run `Live Steer` instructions; rewrite any individual section post-hoc; export `.md`/`.docx` anytime with explicit AI draft notices.
- **Dual-Mode Governance & Soft Budget:** Added `governanceMode = "autopilot" | "strict"` and `budgetPolicy = "soft" | "hard"` with one-click `configureQuick` setup in `ModelDesk` and `SwarmDesk` (preserving 100% legacy strict tests).
- **Local `.env.local` Credential Vault (`saveApiKey`):** Save/clear provider API keys inside your local workspace without ever storing keys in SQLite, snapshots, exports, or responses.
- **Standalone Windows Desktop Packaging:** Updated Tauri 2 shell (`apps/desktop/`) with bundled runtime discovery, `CREATE_NO_WINDOW`, and `--verify-install` self-check; added `scripts/build-desktop-bundle.py`, `scripts/host_entry.py`, and `scripts/installer.nsi` (proactive `*S-1-15-2-1:(OI)(CI)(RX)` ACL guard) producing both **`Scriptorium-Studio-4.1.0-windows-x64-Setup.exe`** and **`scriptorium-desktop-4.1.0-windows-x64-portable.zip`**.
- **Live 18,109-Character `textology_10k` Showcase:** Verified on real 1845/1888 German + 2007 English witnesses with `deepseek-v4.1-flash-1214` + `glm-5.4` (`strictOk: true`, `0` unknown IDs, `36` anchors, `28` native tool calls, `5,346` SSE frames).

### Fixed
- Removed literal double brackets from AI draft notice headers so exported `.md`/`.docx` files always pass citation bracket validation.
- Hid the red `Pending Reconciliation` sidebar badge when `budgetPolicy === "soft"`.
- Excluded heavy unused libraries (`scipy`, `pandas`, `numba`, `llvmlite`, etc.) from PyInstaller builds, shrinking the portable bundle to **~71 MB**.

### Included Artifacts
- `Scriptorium-Studio-4.1.0-windows-x64-Setup.exe`, `scriptorium-desktop-4.1.0-windows-x64-portable.zip`, `scriptorium-desktop-4.1.0-windows-x64-SHA256SUMS.txt`
- `scriptorium-3.6.0-py3-none-any.whl`, `scriptorium-3.6.0-plugin.zip`, `manifest.json`

---

## [v4.0.0-alpha.1] - 2026-12-25 (Pre-release)

> **Scope:** First public preview of Scriptorium 4.0 for early adopters and prospective collaborators. Core engineering workflows pass offline `G01–G10`, `runtime-smoke.mjs`, `runtime-e2e.mjs`, and remote CI. Live 4-model Alibaba Cloud Bailian checks and a draft 1845/1888 showcase have been added; **formal human peer review remains pending.**

### Added
- **Evidence-to-Claim Support Assessments (`SupportAssessment/1`, ADR-014):** Explicit `supports` / `weakens` / `qualifies` / `contextualizes` / `irrelevant` relations with 5 claim types; independent human confirmation (blocks claim authors, chapter authors, and human proposers); required responses for weakening counter-evidence; status filter bar (`All / Pending / Counter / Confirmed`) and one-click expand/collapse.
- **Unified Release Gate:** `domain.check_release(p)` is the single gate for approval, formal export, and post-restore re-verification. Any substantive change or history restore clears approval while preserving draft exports.
- **Bilingual Chapter Workbench (`ChapterDesk`):** Standalone Chinese and English chapters, paragraph-level claim and evidence traceability, exact backend `reusable` / `fingerprintMatch` / `staleReason` queue gating, revision-response loops, and explicit overwrite confirmation.
- **M07 Competing Explanations (`ReadingCardDesk`):** Manual evidence category declaration (never pre-selects `primary`), single-write catalog search, and digest-verified excerpt import (`validated` remains `false`).
- **Scope Freeze & Default-Collapsed Experimental Modules (ADR-015):** `Research Graph`, `Formal Arguments (Lean 4.19.0)`, and `Figures` live inside the collapsed-by-default Experimental rail group.
- **End-to-End Runtime Tests & Stage 3 Evaluation Harness:** Added `apps/studio/runtime-e2e.mjs` and offline `scripts/eval_v0_runner.py` (L1 Unicode anchor check + Wilson 95% CI, L2 Cohen's kappa).
- **Cross-Platform Launcher & Pure Bilingual Community Docs:** Added `studio.sh`, separated pure English / pure Simplified Chinese `README`, `CONTRIBUTING`, `SECURITY`, `CHANGELOG`, Issue/PR templates, `.github/workflows/release.yml`, and reference integration/study guides.

### Changed
- **CI Upgrade:** Upgraded GitHub Actions workflows to Node 24-native `v7` actions and wired `runtime-e2e.mjs` and `eval_v0_runner.py --self-test` into CI.
- **ADR Revisions:** Updated ADR-002 (Python Host as semantic authority; Rust for persistence, concurrency, and gateway protocols), ADR-004, and ADR-006.

### Included Artifacts
- `scriptorium-3.6.0-py3-none-any.whl`, `scriptorium-3.6.0-plugin.zip`, `manifest.json`, and `SHA256SUMS.txt`.
- 4.0 Studio and Tauri 2 desktop are distributed as source previews in this alpha; signed installers are deferred per ADR-015.

---

## [v3.6.0] - 2026-10-27

- Standalone MCP / ACP plugin (12 evidence-locked tools), isolated SQLite store, and static config templates for 7 hosts.
- See [docs/acceptance/plugin-3.6-20261027.md](docs/acceptance/plugin-3.6-20261027.md).
