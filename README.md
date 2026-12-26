<p align="center">
  <img src="docs/assets/hero.svg" alt="Scriptorium 4.2 — Read closely. Argue carefully." width="100%">
</p>

<p align="center">
  <a href="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml"><img src="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <a href="https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1"><img src="https://img.shields.io/badge/Release-v4.2.0--beta.1-2558d4?style=flat-square" alt="Release v4.2.0-beta.1"></a>
  <img src="https://img.shields.io/badge/Desktop-Win_%2F_macOS_%2F_Linux_(x64%2FARM64)-0f766e?style=flat-square" alt="Windows, macOS, and Linux x64 and ARM64">
  <img src="https://img.shields.io/badge/Swarm-Textology_10K-111318?style=flat-square" alt="Textology 10K Swarm">
  <img src="https://img.shields.io/badge/Offline_Gate-G01–G10-0f766e?style=flat-square" alt="Offline Gate G01–G10">
  <img src="https://img.shields.io/badge/License-MIT-6b7280?style=flat-square" alt="MIT License">
</p>

<p align="center">
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a>
</p>

<h3 align="center">A local-first, evidence-locked multi-agent research swarm &amp; textological studio for humanities and social sciences.</h3>
<p align="center">Swarms read, diff, debate, and draft in parallel. Code locks every quote to exact Unicode offsets. Humans steer and decide.</p>

<p align="center">
  <a href="#download-scriptorium-desktop-no-setup-required">Download</a> ·
  <a href="#core-features-in-depth">Features</a> ·
  <a href="#live-18109-char-textology-swarm-showcase">18K Showcase</a> ·
  <a href="#studio-42-real-material-preview">Preview</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#run-from-source">From Source</a> ·
  <a href="#join-us--contribute">Join Us</a>
</p>

---

## Download Scriptorium Desktop (No Setup Required)

No Python, Node.js, or Rust required — download the native package for your OS and CPU from [`v4.2.0-beta.1`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1). Every bundle includes the keyless offline *Theses on Feuerbach* research case so you can explore collation, editing, and bilingual draft exports before entering any API key.

| Platform | Installer / App Package | Portable Archive |
| :--- | :--- | :--- |
| **Windows x64** | [`Scriptorium-Studio-4.2.0-windows-x64-Setup.exe`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (70.6 MB) | [`scriptorium-desktop-4.2.0-windows-x64-portable.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (99.3 MB) |
| **Windows ARM64** | [`Scriptorium-Studio-4.2.0-windows-arm64-Setup.exe`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (63.8 MB) | [`scriptorium-desktop-4.2.0-windows-arm64-portable.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (90.5 MB) |
| **macOS x64 (Intel)** | [`scriptorium-desktop-4.2.0-macos-x64.app.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (100.3 MB) | [`scriptorium-desktop-4.2.0-macos-x64-portable.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (100.2 MB) |
| **macOS ARM64 (Apple Silicon)** | [`scriptorium-desktop-4.2.0-macos-arm64.app.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (94.9 MB) | [`scriptorium-desktop-4.2.0-macos-arm64-portable.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (94.8 MB) |
| **Linux x64** | [`scriptorium-desktop-4.2.0-linux-x64.deb`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (104.5 MB) | [`scriptorium-desktop-4.2.0-linux-x64-portable.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (132.8 MB) |
| **Linux ARM64** | [`scriptorium-desktop-4.2.0-linux-arm64.deb`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (101.6 MB) | [`scriptorium-desktop-4.2.0-linux-arm64-portable.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (131.0 MB) |
| **MCP / ACP Plugin (Cross-platform)** | [`scriptorium-3.6.0-py3-none-any.whl`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (38.9 KB) | [`scriptorium-3.6.0-plugin.zip`](https://github.com/si126048/scriptorium-agent/releases/tag/v4.2.0-beta.1) (224.8 KB) |

Each target includes a matching `*-SHA256SUMS.txt`, and `desktop-manifest.json` pins the uniform offline case digest across all six native builds.

> **Verification & Honesty Note:** All six native targets pass CI build, native-architecture header checks, `--verify-install`, and `collect-desktop` checksum verification (`Release artifacts #6`), and Windows x64 has completed local keyless UI walkthroughs, 4-file draft export inspection, and isolated 4.1→4.2 upgrade/uninstall data-retention checks. Physical desktop walkthroughs on the remaining five targets remain community-testable — see the [Beta Acceptance Guide](docs/guides/beta-acceptance.zh-CN.md). All project databases and API keys stay strictly on your machine (`127.0.0.1` loopback-only; keys live only in workspace `.env.local` and are never written to project files, exports, or Git). Swarm outputs are clearly labeled as **AI drafts pending human revision** — software checks never substitute for peer review.

---

## Why Scriptorium 4.2?

General AI chats write smoothly and fail academically: across editions and languages they **fabricate quotes**, **blend drafts**, **hide counter-evidence**, and **collapse into cliché summaries**. Conversely, overly rigid pre-gated workflows stall creativity by forcing approval clicks on every single step.

**Scriptorium 4.2** unites **both worlds** — an autonomous concurrent multi-agent swarm backed by **deterministic philological tools**, a **keyless offline *Theses on Feuerbach* case** (1845 DE, 1888 DE, and Carl Manchester's 2007 EN translation from Wikisource revision `14794076` with reconstructed guide and evidence links), and optional post-hoc human audit gates:

- **Try Immediately Without API Keys** — Open the built-in offline Feuerbach case in an empty workspace, jump directly to Thesis 3 passages across all three witnesses, inspect the longer Chinese draft, edit and save manuscripts, export draft Markdown/DOCX files, and store local feedback.
- **Free Swarm Drafting by Default (`Autopilot + Soft Budget`)** — Launch one run, watch concurrent agents search, diff, argue, and draft via live SSE streaming, steer mid-flight, rewrite any section individually, and export `.md`/`.docx` anytime for human editing.
- **Strict Publication Mode on Demand (`Strict Audit + Hard Gate`)** — Hard budgets restrict swarms to local models while cloud calls use individual reservations and unknown costs block further runs until reconciled. Single-language reruns produce candidate drafts to compare or fork into separate projects, and single-section rewrites archive prior text/reviews while leaving the other language and its reviews untouched.

---

## Core Features in Depth

### 1. Exact Quote Locks & Multi-Edition Collation
- Imports **PDF, TEI-XML, DOCX, TXT, and Markdown** into immutable local snapshots with dual SHA-256 hashes (raw bytes + normalized body) and 5-layer `SourceIdentity/1` provenance (`Work → Expression → Witness → Artifact`).
- Every excerpt is locked by half-open **Unicode code-point offsets** `[start, end)` with dual printed/file page labels. Silent edits to source files immediately trigger tamper warnings and mark dependent citations stale.
- Side-by-side reader compares multiple editions (e.g., 1845 manuscript vs 1888 published witness) and jumps straight from any footnote back to its exact character span.

### 2. Concurrent Multi-Agent Swarm Engine (`SwarmDesk`)
- **3 Built-In Presets:**
  - **`quick`** — 4 parallel sections (~3,000–4,500 chars) for rapid hypothesis checks.
  - **`deep_adversarial`** — 5 sections (~5,000–7,000 chars) with independent cross-model critic, M07 competing interpretations, and auto-generated argument graph.
  - **`textology_10k`** *(Flagship)* — Inspired by deep historical-textological close reading: deterministic edition diffing, shared source-term lexicon, M03 symptomatic & contextual analysis, anti-cliché critic, and **7 concurrent micro-depth sections** targeting 10,000–12,500+ chars.
- **3-Stage Concurrent DAG:**
  1. **Archaeology & Lexicon** — Parallel `Archivist` & `Philologist` agents call `list_sources`, `search_sources`, `read_passage`, `diff_passages`, `extract_evidence`, and `lexicon_register`.
  2. **Contextualization, Critique & Outline** — Parallel M03 symptomatic analyst and cross-model anti-cliché critic (e.g., `deepseek-v4.1-flash-1214` vs `glm-5.4`) produce claims, objections, M07 reading cards (`validated: false`), proposed `SupportAssessment/1` rows, `FigureIR/2` graphs, and the section plan.
  3. **Parallel Section Drafting & Citation Auto-Repair** — Concurrent section writers draft in Chinese, English, or both; every section passes deterministic `verify_citations`, automatically repairing or stripping any unknown IDs before assembly.
- **Live SSE Streaming, Interactive Checkpoints & Steering:** Powered by authenticated `POST /api/swarm/stream` (token in `X-Studio` header, replayable ring buffer, heartbeats). Run continuously (`Autopilot`) or pause after Stages 1 and 2 (`Interactive Checkpoints`), send live mid-run **steering instructions**, rewrite any single section post-hoc, and resume safely from SQLite checkpoints.
- **Resilient Runner & Misaka Hook:** `NativeSwarmRunner` combines OpenAI native function calling with inline `<tool_call>` fallback, bounded exponential-backoff retries, and automatic fallback model switching. Includes a pluggable `MisakaAgentRunner` interface (uses `NativeSwarmRunner` out of the box when `misaka` is absent).

### 3. Deterministic Academic Toolbox
- **`diff_passages`** — Exact word-level `[-deleted-]` / `{+inserted+}` alignment between witnesses with similarity scoring so models analyze real textual shifts instead of guessing.
- **`lexicon_register`** — Shared original-language terminology table keeping translations consistent across long multi-section drafts.
- **`verify_citations`** — Guarantees zero fabricated `[[16-hex-id]]` tokens in final drafts.
- **`SupportAssessment/1` (`SupportDesk`)** — Explicit `supports / weakens / qualifies / contextualizes / irrelevant` relations with independent review and counter-evidence tracking.
- **`ReadingCard/1` (M07 `ReadingCardDesk`)** — Competing-interpretation matrix with manual evidence category declaration (`validated` always stays `false`).
- **`FigureIR/2`** — Auto-generated, sanitized SVG / allowlisted TikZ argument relationship graphs.

### 4. Dual-Mode Governance & Soft Budget
- **Default `Autopilot + Soft Budget`:** One-click launch, single-model quick setup (optional cross-model critic override), no per-step consent popups, no unknown-pricing lockouts, live token/call telemetry, and immediate `.md`/`.docx` draft export.
- **Optional `Strict Audit + Hard Gate`:** Full per-request consent, budget reservation caps, `check_release` fingerprint binding, 4-review human sign-off, and non-destructive history restore invalidation.

### 5. Bilingual Independent Chapters & Academic Publishing
- Standalone Chinese and English manuscripts (`ChapterDesk`) sharing the exact same verified evidence pool, with paragraph-level traceability, review/revise loops, and backend `reusable`/`fingerprintMatch` checks.
- One-click export to **Markdown, DOCX, LaTeX, Typst, BibTeX, RIS, CSL-JSON (`GB/T 7714`, `Chicago`, `APA`), Obsidian Vault ZIP, and GraphML** — with automatic sequential footnotes and `Crossref` / `OpenAlex` / `Zotero` connector support.

### 6. Local-First Privacy, `.env.local` Key Vault & 15 Providers
- Supports **15 providers** across 4 normalized streaming protocols (`chat`, `responses`, `messages`, `gemini`), including DeepSeek, Qwen/Bailian, GLM, Kimi, MiniMax, Ark, SiliconFlow, OpenRouter, OpenAI, Anthropic, Gemini, Ollama, vLLM, llama.cpp, and LM Studio.
- Configure API keys right inside the Desktop/Studio UI — stored solely in `<workspace>/.env.local` (never echoed, exported, logged, or committed to Git).
- Packaged with **Tauri 2** (strict loopback-only guard, `CREATE_NO_WINDOW`, `--verify-install` self-check) plus a standalone **`3.6.0` MCP/ACP plugin** (12 tools).

---

## Live 18,109-Char `textology_10k` Swarm Showcase

On **2026-12-25**, we ran Scriptorium's `textology_10k` swarm live on **real Public Domain witnesses** of Marx's *Thesen über Feuerbach* (1845 notebook DE, 1888 Engels DE, 2007 EN) using **`deepseek-v4.1-flash-1214`** + **`glm-5.4`** (cross-model anti-cliché critic):

| Metric | Live Result |
| :--- | :--- |
| Completion & Wall Time | `completed` · **`300.1 s`** (`0` retries / `0` fallbacks / `0` unknown usages) |
| Total Prose Length | **`18,109` pure prose characters** (`19,682` raw draft chars across **7 sections**, `2,144–3,125` chars each) |
| Citation Integrity | **`strictOk: true`** · `0` unknown IDs · `0` malformed tokens · **`36` verified anchor occurrences** |
| Streaming & Native Tool Use | **`5,346` SSE `token` frames** · **`28` native `tool_call` / `tool_result` pairs** |
| Auto-Populated Structures | `5` evidence anchors · `5` claims · `9` proposed `SupportAssessment/1` · `1` M07 card · `1` `FigureIR/2` graph |
| Token Usage | `125,245` input / `52,834` output (`12` calls) |

> **Notable Finding:** Rather than blindly confirming our input hypothesis, the swarm checked the actual 1845 German witness verbatim and **self-corrected the hypothesis** — showing that `Selbstveränderung` and `revolutionäre Praxis` already appear in the 1845 notebook edition, and reframing the 1888 shift around syntactic rearrangement, compression, and thematic foregrounding.

**Inspect the live outputs** (`AI_DRAFT_PENDING_HUMAN_REVIEW`):
- [Showcase Overview](examples/theses-1845-1888-showcase/README.md) · [`textology-10k-zh.md`](examples/theses-1845-1888-showcase/textology-10k-zh.md) · [`textology-10k-zh.docx`](examples/theses-1845-1888-showcase/textology-10k-zh.docx) · [`textology-10k-report.json`](examples/theses-1845-1888-showcase/textology-10k-report.json)
- Earlier 4-model Bailian test (`deepseek-v4.1-flash-1214`, `qwen3.8-flash`, `glm-5.4`, `kimi-k3.1-pro`) + bilingual drafts: [`paper-en-draft.md`](examples/theses-1845-1888-showcase/paper-en-draft.md) · [`paper-zh-draft.md`](examples/theses-1845-1888-showcase/paper-zh-draft.md) · [`model-benchmark-20261225.json`](examples/theses-1845-1888-showcase/model-benchmark-20261225.json)

---

## Studio 4.2 Real-Material Preview

Every screenshot below comes directly from the live **Rust + Python + React** stack running on **real Public Domain Marx witnesses** and **live Bailian model outputs** (zero mock responses, zero API keys, zero private libraries).

| Concurrent Swarm Desk (`textology_10k`) | 18,109-Char Completed Sections & Rewrite Controls |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-swarm-desk.png" alt="Scriptorium 4.1 SwarmDesk launch bar, presets, local key vault, and completed 3-stage pipeline" width="100%"> | <img src="apps/studio/screenshots/runtime-swarm-results.png" alt="Scriptorium 4.1 SwarmDesk live completed section cards, export buttons, and per-section rewrite controls" width="100%"> |
| <sub>Preset picker (<code>quick</code> / <code>deep_adversarial</code> / <code>textology_10k</code>), single-model quick setup, optional cross-model critic, local <code>.env.local</code> key vault, and clean soft-budget rail.</sub> | <sub>Parallel DeepSeek writers producing 2,100–3,100-char micro-depth chapters, one-click MD/DOCX export, and post-hoc per-section rewrite controls.</sub> |

<p align="center">
  <img src="apps/studio/screenshots/runtime-reader-compare.png" alt="Scriptorium dual-edition collation reader comparing 1845 and 1888 German witnesses" width="96%">
  <br>
  <sub><b>Dual-Edition Collation Reader (1440×900):</b> 1845 Notebook DE vs 1888 Engels DE side-by-side with exact Unicode anchors and explicit <code>literal match ≠ scholarly approval</code> separation.</sub>
</p>

| Live Model-Proposed `SupportDesk` | Live DeepSeek `ChapterDesk` |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-support-desk.png" alt="SupportDesk showing model-proposed assessments awaiting human review" width="100%"> | <img src="apps/studio/screenshots/runtime-chapter-desk.png" alt="ChapterDesk showing German evidence traceability" width="100%"> |

<details>
<summary><b>Expand dark mode &amp; experimental module screenshots</b></summary>

<p align="center">
  <img src="apps/studio/screenshots/runtime-obsidian-dark.png" alt="Obsidian Ink dark mode highlighting 1845 German Thesis III" width="92%">
</p>

| Formal Arguments · Lean 4.19.0 | Research Topology Graph |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-formal-lean.png" alt="Formal Arguments panel" width="100%"> | <img src="apps/studio/screenshots/runtime-research-graph.png" alt="Research topology graph" width="100%"> |

| Term-Frequency Figures | Obsidian 3-Way Merge |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-figures-png.png" alt="Matplotlib term-frequency chart" width="100%"> | <img src="apps/studio/screenshots/runtime-obsidian-threeway.png" alt="Obsidian three-way merge card" width="100%"> |

</details>

---

## Architecture

<p align="center">
  <img src="docs/assets/architecture-4.0.svg" alt="Scriptorium system architecture and trust boundaries" width="100%">
</p>

<p align="center">
  <img src="docs/assets/evidence-compare.svg" alt="Unverified AI drafting vs Scriptorium evidence-linked workflow" width="96%">
</p>

| Layer | Path | Responsibility |
| :--- | :--- | :--- |
| **Swarm & Governed Python Host** | `apps/host/` | `swarm.py` DAG & SSE broker, `agent_runner.py` (native tool loop + Misaka hook), `swarm_tools.py` (`diff_passages`, `lexicon_register`, `verify_citations`), `SupportAssessment/1`, `ChapterDesk`, M07 cards, FTS5, publishing & `.env.local` vault |
| **Rust Persistence & Runtime** | `crates/` | SQLite WAL event journal, idempotent receipts, task leases, framed NDJSON IPC probe, 4-protocol gateway contracts, retry/circuit breaker, pure-Rust loopback SSE executor |
| **Studio Frontend** | `apps/studio/` | Optical gallery (`LAB` / `INK`) React + TS workbench with `SwarmDesk`, `SupportDesk`, `ChapterDesk`, `ReadingCardDesk`, and collapsed-by-default experimental modules |
| **Desktop & Ecosystem** | `apps/desktop/` · `scripts/` · `scriptorium/` | Tauri 2 shell (`--verify-install`, `CREATE_NO_WINDOW`), PyInstaller + NSIS packager (`build-desktop-bundle.py`), optional Obsidian plugin, and standalone `3.6.0` MCP/ACP plugin |

---

## Run from Source

Requirements: **Python 3.12+**, **Rust stable**, **Node.js 22.12+ & npm**. Optional: **NSIS** (for `Setup.exe`), **PyInstaller** (for standalone bundle), **Lean 4.19.0**, **XeLaTeX**.

```powershell
# Windows PowerShell — Launch Studio from source
python -m pip install -r apps/host/requirements.txt
.\studio.ps1 -Rebuild

# Build native desktop package + portable ZIP for your host OS/CPU (e.g., windows-x64, macos-arm64, linux-x64)
python scripts/build-desktop-bundle.py --target windows-x64
node apps/studio/demo-smoke.mjs output/scriptorium-desktop-4.2.0-windows-x64
```

```sh
# macOS / Linux — Launch Studio from source
python3 -m pip install -r apps/host/requirements.txt
./studio.sh --rebuild
```

```sh
# Verification suite
cargo fmt --all --check && cargo clippy --workspace --all-targets --locked -- -D warnings && cargo test --workspace --locked
cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml
ruff check scriptorium tests scripts apps/host && python -m scriptorium doctor && python -m pytest -q
python scripts/verify-plugin.py && python scripts/verify-release-audit.py && python scripts/eval_v0_runner.py --self-test && python scripts/verify-studio-gate.py
cd apps/studio && npm run typecheck && npm run lint && npm test && npm run build && node runtime-smoke.mjs && node runtime-e2e.mjs
```

---

## Join Us & Contribute

We are actively welcoming fellow builders and humanities researchers! Open a [Join & Collaborate Issue](https://github.com/si126048/scriptorium-agent/issues/new?template=collaborator_join.yml) or read [CONTRIBUTING.md](CONTRIBUTING.md).

| Track | What You Can Own Right Away | Ideal Background |
| :--- | :--- | :--- |
| **Humanities & Textology Fellows** | Evaluate 18K swarm drafts, author M07/M03 ReadingCards, verify multi-edition collations & blind-rate L1/L2 rubrics | Philosophy, history, philology, comparative lit (no coding needed) |
| **Frontend & Desktop Engineers** | Polish `SwarmDesk` real-time visualization, PDF.js text-selection overlay, macOS/Linux desktop builds & accessibility | React + TypeScript, Vite, Playwright, Tauri 2 |
| **Agent & Backend Engineers** | Strengthen `lexicon_register` scheduling, optional Misaka-Agent runtime integration, Zotero 7 / Obsidian live workflows & CI | Python 3.12+, Rust, SQLite |

## Documentation & Community

- **Plans & Records:** [Roadmap (4.2+)](docs/ROADMAP.md) · [ADRs (001–016)](docs/adr/ADRs.md) · [CHANGELOG](CHANGELOG.md)
- **Guides & Showcases:** [Beta Acceptance Guide (ZH)](docs/guides/beta-acceptance.zh-CN.md) · [1845/1888 Showcases](examples/theses-1845-1888-showcase/README.md) · [Study Guide](docs/guides/theses-1845-1888-study-guide.md) · [Integrations Reference](docs/guides/integrations-reference.md) · [Eval v0 Harness](docs/guides/eval-v0-harness.md) · [Tauri Desktop](apps/desktop/README.md)
- **Community & Security:** [CONTRIBUTING](CONTRIBUTING.md) · [SECURITY](SECURITY.md)

## License & Privacy

- Licensed under [MIT](LICENSE). Attribution notices in [NOTICE](NOTICE) and [LICENSE-MISAKA](LICENSE-MISAKA).
- Local SQLite workspaces and `.env.local` are **unencrypted single-user files** — never expose port `43127` externally or commit private libraries, archives, or API keys.
- Methodological design draws inspiration from contextualization (Zhang Yibing), immanent critique (Hegel), and parallax (Žižek). Software checks never replace human scholarly judgment.
