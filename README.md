<p align="center">
  <img src="docs/assets/hero.svg" alt="Scriptorium 4.0 — Read closely. Argue carefully." width="100%">
</p>

<p align="center">
  <a href="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml"><img src="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <img src="https://img.shields.io/badge/Plugin-v3.6.0-111318?style=flat-square" alt="Plugin v3.6.0">
  <img src="https://img.shields.io/badge/Studio_%26_Desktop-4.0_Local-2558d4?style=flat-square" alt="4.0 Local Studio and Desktop">
  <img src="https://img.shields.io/badge/Rust-32_Tests-0f766e?style=flat-square" alt="Rust 32 Tests">
  <img src="https://img.shields.io/badge/Python_3.12%2B-85_Tests-374151?style=flat-square" alt="Python 85 Tests">
  <img src="https://img.shields.io/badge/Vitest-26_Tests-4b5563?style=flat-square" alt="Vitest 26 Tests">
  <img src="https://img.shields.io/badge/Lean-4.19.0_Optional-146c43?style=flat-square" alt="Lean 4.19.0 optional">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-6b7280?style=flat-square" alt="MIT License"></a>
</p>

<p align="center">
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a>
</p>

<h3 align="center">Close reading, auditable arguments, formal verification, and bilingual scholarly publishing — in one local-first workbench.</h3>
<p align="center">5-layer source identity · Unicode code-point citations · 11-action dialectic · Lean 4.19.0 · Figure IR v2 · Sandboxed Notebook</p>

<p align="center">
  <a href="#three-tracks">Tracks</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#core-capabilities">Capabilities</a> ·
  <a href="#studio-40-showcase">Showcase</a> ·
  <a href="#research-workflow">Workflow</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#verification">Verification</a> ·
  <a href="#remaining-roadmap">Roadmap</a>
</p>

---

**Scriptorium** is a local-first, evidence-centered research workbench for humanities close reading and scholarly writing. Models assist with reading and drafting, while deterministic tools enforce immutable source snapshots, **Unicode code-point exact citation verification**, explicit methodological bounds, revision invalidation, and human sign-off.

## Three Tracks

| Track | Path | Status | Best For |
| :--- | :--- | :---: | :--- |
| **`3.6.0` MCP / ACP Plugin** | `scriptorium/` · `integrations/` | Stable | Using 12 evidence-locked MCP tools + read-only 4.0 Bridge directly inside Codex, Cursor, Claude Code, VS Code, Zed, Qoder, or DeepSeek Harness — zero extra API keys |
| **`4.0` Local Studio & Rust Runtime** | `crates/` · `apps/host/` · `apps/studio/` | Local Runtime | Full 12-module React workbench backed by a CSRF-protected Python host and single-writer Rust SQLite WAL workspace (`127.0.0.1:43127`) |
| **`4.0` Tauri 2 Windows Desktop** | `apps/desktop/` | Local Release `.exe` | Standalone native shell built via `cargo tauri build --no-bundle` (`scriptorium-desktop.exe`, `8.4 MB`); signed installers pending |

---

## Architecture

<p align="center">
  <img src="docs/assets/architecture-4.0.svg" alt="Scriptorium 4.0 four-tier system architecture and trust boundaries" width="100%">
</p>

| Layer | Path | Core Responsibility |
| :--- | :--- | :--- |
| **3.6.0 Plugin & 4.0 Bridge** | `scriptorium/` · `integrations/` | 12 MCP tools, ACP v1 context subset, isolated workspace SQLite store, and strictly `?mode=ro` read-only 4.0 Studio Bridge |
| **4.0 Rust Core Authority** | `crates/` | SQLite WAL event journal, task leases & cooperative cancellation, idempotent receipts, framed NDJSON IPC bridge, 4-protocol gateway contracts, retry/circuit-breaker, and pure-Rust loopback HTTP/SSE executor |
| **4.0 Governed Python Host** | `apps/host/` | Loopback CSRF/CSP API, 5-layer TEI-XML & PDF page viewer, FTS5 search, LCS collation, `C0–C6` Context Compiler, `B01–B10` MethodSpec, 11-action dialectic, Figure IR v2, CSL/GB/T 7714, Lean 4.19.0, AST-gated Notebook, and publishing |
| **4.0 Studio Frontend** | `apps/studio/` | Optical gallery-light (`LAB`) & high-contrast dark (`INK`) 12-module workbench (`#F6F7F9` × `#FFFFFF` × `#111318` × `#2558D4`), accessible dialogs, Vitest, and Playwright E2E |
| **Tauri 2 Desktop Shell** | `apps/desktop/` | Isolated Tauri 2 crate launching the bundled Studio dist over the local runtime without external bundlers |
| **Obsidian Bridge** | `apps/obsidian/` | Optional desktop plugin exporting selected notes as `ScriptoriumNotes/1` 3-way merge proposals |
| **Verification & Audits** | `scripts/` · `tests/` | Offline `G01–G10` gate, release/SBOM/secret scanner, opt-in live Bailian/Crossref/OpenAlex runners, and out-of-repo C01 corpus acceptance |

---

## Core Capabilities

| Domain | Verified Capabilities |
| :--- | :--- |
| **Primary-Source Identity & Collation** | 5-layer deterministic identity (`Work → Expression → Witness → Artifact`, `SourceIdentity/1`), safe TEI-XML `<pb>` parsing (rejects `<!DOCTYPE`/`<!ENTITY`), content-addressed SHA-256 PDF page viewer distinguishing `printedPage` vs `filePage`, FTS5 trigram search, and verbatim LCS witness collation |
| **Argumentation & Method Guardrails** | Evidence-aware `C0–C6` Context Compiler with content-addressed `cache_key` (retains `C3` counter-evidence & `C4` excerpts), mandatory `B01–B10` rules + experimental `M01–M07` MethodSpecs, and 11-action dialectic protocol (`propose` → `synthesize`) with branch caps & preserved divergences |
| **Formal Proof & Sandboxed Compute** | Bounded propositional logic checked by local **Lean 4.19.0** (`axioms: []`, counterexample & inconsistent-premise detection, auto-stale on claim edit); NetworkX topology & revision diffs; **AST-whitelisted, code-hash-approved** Research Notebook cells running in isolated `python -I` workers |
| **Reproducible Figures & Publishing** | **Figure IR v2** (`argument_graph` & `version_timeline`) with fail-closed SVG sanitizer, allowlisted TikZ source, and SHA-256 review gate; Matplotlib charts with byte-exact `render.py` rebuild; **GB/T 7714 / Chicago / APA** formatting, BibTeX/RIS export, **Typst PDF**, **DOCX**, **XeLaTeX** ZIP projects, 4-review release gate, and private archive restore |
| **Academic Ecosystem Connectors** | Live-verified **Crossref** (`bibFetch`/`bibApply`/`bibBind` + SDK search/metadata) and **OpenAlex** single-work DOI lookup; SSRF-guarded 6-method Connector SDK with explicit rights manifests (`training`/`publicDistribution` default `false`); Zotero local/web protocol; Obsidian 3-way conflict merge; read-only 4.0 MCP Bridge |
| **Model Gateway, Budget & Security** | Normalized SSE/JSON streaming across 4 protocols (`chat`, `responses`, `messages`, `gemini`), Rust `RetryPolicy` / `CircuitBreaker` / `http_loopback` SSE executor, per-call prompt preview & authorization, `cost=null` reconciliation block (never fakes free), CSRF/Origin/Host 403 guards, and CI-enforced SBOM + secret scanning |

---

## Studio 4.0 Showcase

All runtime screenshots below were captured locally from the live **Rust + Python + React** stack using synthetic Chinese/English collation data (zero personal libraries, zero private paths, zero external CDN requests).

<p align="center">
  <img src="apps/studio/screenshots/runtime-reader-compare.png" alt="Scriptorium 4.0 Studio live dual-edition collation reader" width="96%">
  <br>
  <sub><b>Dual-Edition Collation Reader (1440×900, live runtime):</b> Independent scroll positions per witness · exact Unicode code-point highlight <code>引文命中 · 甲稿</code> · explicit separation of <code>literal match ≠ scholarly approval</code>, task revision, witness revision, and budget state.</sub>
</p>

| Formal Arguments · Local Lean 4.19.0 | Research Topology Graph |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-formal-lean.png" alt="Formal Arguments panel with Lean 4.19.0 verified proof, counterexample, and inconsistent premises" width="100%"> | <img src="apps/studio/screenshots/runtime-research-graph.png" alt="Research topology graph showing neighborhood focus, metrics, and directed claim relations" width="100%"> |
| <sub>Propositional checking (`!`, `&`, `|`, `->`): real <b>Lean 4.19.0</b> verification with empty axiom list, truth-table counterexample witness, and inconsistent-premise detection.</sub> | <sub>3-column neighborhood focus across versions, citations, claims, objections, and replies; directed shortest path, betweenness centrality, communities, bridges, and revision diffs.</sub> |

| Obsidian 3-Way Note Merge | Obsidian Ink Dark Mode (`LAB` ⇄ `INK`) |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-obsidian-threeway.png" alt="Obsidian three-way merge conflict review card" width="100%"> | <img src="apps/studio/screenshots/runtime-obsidian-dark.png" alt="Scriptorium 4.0 Studio Obsidian Ink high-contrast dark mode" width="100%"> |
| <sub>Imports edited Markdown or Bridge JSON proposals, diffs <b>base / current / incoming</b> revisions, and enforces explicit conflict acknowledgment before revising claims.</sub> | <sub>Architectural `1px` hairline grid, `2px` prismatic spectral focal crown, 4-corner viewfinder ticks, and reduced-motion-safe curtain contrast toggle.</sub> |

<details>
<summary><b>View term-frequency chart &amp; standalone fixture screenshots</b></summary>

| Term-Frequency Figures (Matplotlib) | Stale-Revision Detection (Fixture) |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-figures-png.png" alt="Matplotlib term-frequency chart rendered inside Studio" width="100%"> | <img src="apps/studio/screenshots/desktop-1440x900-revised-stale.png" alt="Fixture mode stale revision alert" width="100%"> |

</details>

---

## Research Workflow

<p align="center">
  <img src="docs/assets/evidence-compare.svg" alt="Unverified AI drafting vs Scriptorium evidence-linked workflow" width="98%">
</p>

| Stage | Studio 4.0 Modules | Core Guarantees |
| :--- | :--- | :--- |
| **1. Foundation** | Collection & Library · Full-Text Search (FTS5) · Research Graph | Immutable dual SHA-256 snapshots (raw bytes + normalized body) for TXT, MD, DOCX, TEI-XML, and PDF text layers; trigram prefiltering + exact character match |
| **2. Evidence & Proof** | Arguments & LCS Collation · 11-Action Dialectic · Formal Proofs · Notebook | Half-open Unicode spans `[start, end)`; LCS character collation; bounded Lean 4.19.0 proofs tied to claim snapshots; AST-gated `python -I` statistical cells |
| **3. Figures & Press** | Figure IR v2 · Bilingual Manuscript · CSL / Bibliography · Obsidian Merge | Sanitized SVG & allowlisted TikZ; independent `zh` / `en` drafts with `[[id]]` citation coverage; GB/T 7714 / Chicago / APA; Typst PDF, DOCX, and XeLaTeX projects |
| **4. Governance & Audit** | Model & Cost Desk · 4-Review Gate · Revision History | Role-specific model profiles, prompt preview & per-call consent, `cost=null` reconciliation block, immutable event log, and non-destructive history restore |

> **Methodological discipline:** Scriptorium encodes explicit prompt contracts inspired by *contextualization*, *immanent critique*, and *parallax*, but **never equates literal quote matching with scholarly truth**. Every formal proof applies only to the stated premises and conclusion; final approval remains a human decision.

---

## Quick Start

### Option A — Launch Scriptorium 4.0 Local Studio

Requirements: **Python 3.12+**, **Rust stable**, **Node.js 22.12+ & npm**. Optional: **Lean 4.19.0** (`SCRIPTORIUM_LEAN` or `.scriptorium/tools/`) and **XeLaTeX** (`ctex`, `graphicx`, `geometry`) for compiling exported LaTeX ZIPs.

**Windows PowerShell:**

```powershell
python -m pip install -r apps/host/requirements.txt
.\studio.ps1 -Rebuild   # first run; later just .\studio.ps1
```

**macOS / Linux:**

```sh
python -m pip install -r apps/host/requirements.txt
cargo build --locked -p scriptorium-cli
npm --prefix apps/studio ci && npm --prefix apps/studio run build
python -m apps.host.server
```

Binds strictly to `127.0.0.1:43127` with per-session CSRF token (`X-Studio`) and strict CSP (`default-src 'self'`). Credentials are read solely from environment variables (`DASHSCOPE_API_KEY`, `OPENALEX_API_KEY`, `MINIMAX_API_KEY`, `ARK_API_KEY`, `SILICONFLOW_API_KEY`, `OPENROUTER_API_KEY`, `ZOTERO_API_KEY`). See [apps/studio/README.md](apps/studio/README.md) and [docs/qwen-acceptance.md](docs/qwen-acceptance.md).

### Option B — Build the Standalone Tauri 2 Desktop (Windows)

```powershell
cd apps/desktop
cargo tauri build --no-bundle
# Output (local, gitignored): src-tauri\target\release\scriptorium-desktop.exe
```

See [apps/desktop/README.md](apps/desktop/README.md) for prerequisites and platform notes.

### Option C — Install the 3.6.0 MCP / ACP Plugin & Read-Only 4.0 Bridge

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate
python -m pip install "git+https://github.com/si126048/scriptorium-agent.git"
python -m scriptorium doctor
python -m scriptorium config --host codex --workspace "/ABSOLUTE/PATH/TO/RESEARCH"
```

Read-only inspection of a 4.0 Studio workspace via MCP (`?mode=ro`):

```sh
python -m scriptorium studio-bridge --db "/ABSOLUTE/PATH/TO/studio.db"
```

More guides: [Writing Workflow](docs/writing.md) · [Plugin Integration](docs/plugin-integration.md) · [Migration](docs/migration.md)

---

## MCP Tools

| Stage | Tool | Purpose |
| :--- | :--- | :--- |
| **Status & Sources** | `research_status` | Inspect workspace state, source count, saved manuscripts, and bounds |
| | `source_import` / `sources_list` | Import and list immutable primary-source snapshots |
| **Search & Verify** | `source_search` / `source_read` | Full-text search and Unicode code-point window reading |
| | `quote_verify` | Exact excerpt matching, duplicate disambiguation, and digest check |
| **Methodology** | `research_prepare` | Return method contract, writing spec, and source coverage report |
| **Manuscripts** | `manuscript_create` | Create an empty, revision-tracked manuscript |
| | `manuscript_write_section` | Save a section while validating citations and revision concurrency |
| | `manuscript_read` / `manuscript_restore_section` | Read sections, inspect history, and restore as a new revision |
| **Export** | `manuscript_export` | Export a pinned revision as Markdown with footnotes and citation audit |

---

## Verification

### Default Offline Checks (Zero Secrets, Zero Paid Calls)

```sh
# 1. Rust core workspace
cargo fmt --all --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked

# 2. Python plugin, host, release/SBOM audit & G01–G10 gate
ruff check scriptorium tests scripts apps/host
python -m scriptorium doctor
python -m pytest -q
python scripts/verify-plugin.py
python scripts/verify-release-audit.py
python scripts/verify-studio-gate.py

# 3. Studio frontend
cd apps/studio
npm.cmd run typecheck && npm.cmd run lint && npm.cmd test && npm.cmd run build
npm.cmd run test:e2e && node runtime-smoke.mjs
```

### Opt-in Live & External-Corpus Acceptance Scripts

| Script | Flag | Purpose & Scope |
| :--- | :--- | :--- |
| `scripts/verify-bailian-acceptance.py` | `--confirm-paid --model <id>` | Live DashScope / Bailian streaming smoke on synthetic short texts (requires transient `DASHSCOPE_API_KEY`) |
| `scripts/verify-connectors-live.py` | `--confirm-network` | Live read-only Crossref & OpenAlex DOI checks + local Zotero 7 (`23119`) detection; sends zero body text |
| `scripts/fetch-c01-public-domain.py` | `--confirm-network --out <dir>` | Fetches 6 legal C01 Marx witnesses strictly **outside Git** with dual SHA-256 `manifest.json` & `RIGHTS-MANIFEST.md` |
| `scripts/verify-c01-public-domain.py` | `--corpus <dir>` | Runs full offline C01 engineering acceptance against the external corpus (FTS5, 1845 vs 1888 collation, Lean 4.19, Notebook, exports) |

### Latest Verified Evidence

> Full **P0–P6 work-package status** and **T01–T22 matrix**: [docs/roadmap/status.md](docs/roadmap/status.md). Architecture decisions: [docs/adr/ADRs.md](docs/adr/ADRs.md).

- **Remote GitHub Actions CI (`34eff65`):** Run [`51619342319`](https://github.com/si126048/scriptorium-agent/actions/runs/51619342319) — **3/3 GREEN** (`plugin` 27s · `offline-runtime` 22s · `studio` 1m39s).
- **Rust Workspace:** `fmt` / `clippy -D warnings` pass · **32/32 tests** pass (incl. `http_loopback` 3, `protocol` 6, `reliability` 3, `leases` 3, `ipc` 2). Tauri 2 crate: `cargo test --lib` **2/2**, Windows Release `scriptorium-desktop.exe` (`8.4 MB`).
- **Python & Audits:** `ruff` clean · `doctor` pass · **85/85 pytest** pass · `verify-plugin.py` pass · `verify-release-audit.py` pass (**211** tracked files scanned, **0** leaks, SBOM generated) · `verify-studio-gate.py` **G01–G10** pass (Lean 4.19.0 `verified`).
- **Studio Frontend:** `typecheck` / `lint` / **26/26 Vitest** / `build` / **2/2 Playwright E2E** / `runtime-smoke.mjs` pass · **20/20** dual-theme screenshots (`LAB`/`INK`) with zero overflow or console errors.
- **Live Cloud Smoke (1 Provider):** Bailian `deepseek-v4.1-flash-1214` — **5/5** streamed calls (`1990` in / `2906` out tokens), `2/2` citations retained across 4 roles, `leanCheck=verified`, 8/8 exports + `render.py` exact rebuild.
- **Live Connectors:** Crossref (`bibFetch`/`bibApply`/`bibBind`, `csl`/`bibtex`/`ris`, SDK search/metadata) & OpenAlex single-work DOI lookup **verified**; OpenAlex unauthenticated keyword search honestly gated (`daily_budget`, requires `OPENALEX_API_KEY`); local Zotero 7 skipped when port `23119` is closed.
- **C01 Legal Corpus Engineering Acceptance:** 6 witnesses outside Git (5 Public Domain + 1 Carl Manchester 2007 CC BY-SA 4.0 / GFDL translation, `143,591` chars) passed full pipeline incl. 1845 vs 1888 German collation, Lean 4.19.0 `verified`, sandboxed Notebook (`6/6`), 4-review gate, bilingual PDF/DOCX/LaTeX/ZIP exports, and non-destructive restore.

---

## Remaining Roadmap

To keep claims strictly honest, unfinished work is split into **local engineering modules** and **external / human-gated items**:

### 1. Remaining Local Engineering Modules
- **P1 Runtime & Gateway:** Move cloud TLS sockets from Python Host into `crates/model-gateway` (loopback SSE is already in Rust); expand the framed IPC worker pool beyond read-only probes; add optional pinned Misaka adapter.
- **P2 / P3 Studio Depth:** Native PDF.js text-selection overlay (beyond current page-rendered PNG viewer); ProseMirror rich manuscript editor; Graphviz auto-layout, PGFPlots, and Pandoc/citeproc journal backends; dedicated UI panel for sandboxed Research Notebook cells.
- **P4 Extensions:** Lean first-order logic beyond bounded propositional arguments (currently max 6 symbols / 8 premises); Obsidian Canvas sidecar; automated multi-translator paragraph alignment UI.
- **P6 Scale:** Multi-user server mode with PostgreSQL and object storage (currently single-user local SQLite).

### 2. External & Human-Gated Items
- **P0-R / P3 Scholarly Validation:** Copyrighted modern Chinese C01 editions (e.g.,《文集》/《全集》), MEGA² apparatus, 12–18 ReadingCards, 36 micro-tests, human `validated` MethodSpecs, and formal human peer review of C01 drafts.
- **P1 / P4 Live Services:** Additional cloud LLM providers beyond Bailian; OpenAlex keyword search (`OPENALEX_API_KEY`); live Zotero 7 (`127.0.0.1:23119`) / Web API and NCPSSD testing.
- **P3 / P6 Installers:** Signed cross-platform NSIS / WiX / DMG / AppImage installers (Windows `.exe` currently builds locally with `--no-bundle`).
- **P5 Datasets & LoRA Training (0%, deferred):** Licensed corpus curation, dual human annotation, holdout isolation, and GPU LoRA/QLoRA runs.

> **Privacy & Safety:** SQLite workspaces are unencrypted single-user local files — never expose port `43127` externally or commit private libraries, archives, or API keys.

---

## Repository Structure

```text
scriptorium-agent/
├── scriptorium/          # 3.6.0 MCP / ACP plugin & read-only 4.0 Studio Bridge
├── integrations/         # 7 host integration config templates
├── crates/               # 4.0 Rust workspace (cli / storage / model-gateway)
├── apps/
│   ├── host/             # 4.0 Python loopback host (Lean, Notebook, Figure IR, CSL, etc.)
│   ├── studio/           # 4.0 React + TS workbench, Vitest, Playwright & screenshots
│   ├── desktop/          # Isolated Tauri 2 desktop shell (scriptorium-desktop.exe)
│   └── obsidian/         # Optional Obsidian Bridge desktop plugin
├── docs/                 # Guides, ADRs (001–013), roadmap status & SVG brand assets
├── scripts/              # Packaging, offline G01–G10 gate, audits & opt-in live runners
└── tests/                # 85 Python unit and boundary tests
```

## License & Acknowledgments

- Code is licensed under [MIT](LICENSE). Historical attribution notices remain in [NOTICE](NOTICE) and [LICENSE-MISAKA](LICENSE-MISAKA).
- Methodological contracts are inspired by contextualization (Zhang Yibing), immanent critique (Hegel), and parallax (Žižek). Tool implementations do not claim definitive interpretations of these theories.
