<p align="center">
  <img src="docs/assets/hero.svg" alt="Scriptorium — Read closely. Argue carefully." width="100%">
</p>

<p align="center">
  <a href="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml"><img src="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <img src="https://img.shields.io/badge/Plugin-v3.6.0-111318?style=flat-square" alt="Plugin v3.6.0">
  <img src="https://img.shields.io/badge/Studio_%26_Runtime-4.0_Local-2558d4?style=flat-square" alt="4.0 Local Studio">
  <img src="https://img.shields.io/badge/Python-3.12%2B-374151?style=flat-square" alt="Python 3.12+">
  <img src="https://img.shields.io/badge/Rust-Workspace-4b5563?style=flat-square" alt="Rust Workspace">
  <img src="https://img.shields.io/badge/Lean-4.19.0_Optional-146c43?style=flat-square" alt="Lean 4.19.0 optional">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-6b7280?style=flat-square" alt="MIT License"></a>
</p>

<p align="center">
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a>
</p>

<h3 align="center">Close reading, auditable arguments, and revisable scholarly manuscripts — inside your Agent or a local-first research studio.</h3>
<p align="center">Primary-source collation · Unicode code-point citations · Formal logic verification · Bilingual PDF / XeLaTeX publishing</p>

<p align="center">
  <a href="#architecture">Architecture</a> ·
  <a href="#studio-40-showcase">Studio Showcase</a> ·
  <a href="#research-workflow">Workflow</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#mcp-tools">MCP Tools</a> ·
  <a href="#verification">Verification</a> ·
  <a href="#current-boundaries">Boundaries</a>
</p>

---

**Scriptorium** is a local-first, evidence-centered research workbench for humanities close reading and scholarly writing. Models assist with analysis and drafting, while deterministic tools enforce immutable source snapshots, **Unicode code-point exact citation verification**, explicit methodological bounds, revision tracking, and human sign-off.

> **Two complementary tracks live in this repository:**
> - **Scriptorium `3.6.0` Plugin (Stable, ready now):** Pure-Python **MCP / ACP** plugin for Codex, Cursor, Claude Code, VS Code, Zed, Qoder, and DeepSeek Harness — zero extra model API key, zero background database server.
> - **Scriptorium `4.0` Local Studio & Runtime (Working locally):** **React + TypeScript Studio** connected through a loopback **Python host** (`apps/host/`) to a **Rust SQLite WAL workspace** (`crates/`), integrating collation, FTS5 full-text search, Matplotlib figures, NetworkX research graphs, Zotero/Crossref bibliography sync, Obsidian 3-way note merge, metered multi-role model queues, optional **Lean 4.19.0** propositional checking, and bilingual Markdown / DOCX / Typst PDF / XeLaTeX export. *(Standalone Tauri packaging and live cloud-provider acceptance remain pending — see [Current Boundaries](#current-boundaries).)*

---

## Architecture

```mermaid
flowchart LR
    subgraph Clients["Clients & Research Entry"]
        IDE["Codex · Cursor · Claude Code<br/>VS Code · Zed · Qoder · DSH"]
        BR["Local Browser<br/>http://127.0.0.1:43127"]
    end

    subgraph Plugin["3.6.0 Plugin (Python · stdio)"]
        MCP["MCP stdio / ACP v1"]
        PCORE["Source Indexing · Unicode Citations<br/>Method Contracts · Manuscript Revisions"]
        PDB[(".scriptorium/research.sqlite3")]
        MCP --> PCORE --> PDB
    end

    subgraph Studio["4.0 Local Studio (React + TS)"]
        UI["Minimalist Three-Pane Reader<br/>+ 12-Module Workbench Shell"]
        FX["Fixture Mode (npm run dev)<br/>studio-demo.json"]
    end

    subgraph Host["4.0 Loopback Host (Python 3.12+)"]
        API["apps/host/server.py<br/>CSRF-Token Loopback API"]
        MODS["Collation · FTS5 · NetworkX Graph<br/>Matplotlib · Zotero/Crossref · Obsidian<br/>Lean 4.19.0 · Typst PDF / XeLaTeX"]
        API --> MODS
    end

    subgraph Runtime["4.0 Core Runtime (Rust)"]
        CLI["crates/cli (scriptorium-cli)<br/>workspace · check · research · demo"]
        STORE["crates/storage<br/>SQLite WAL Event Journal"]
        GW["crates/model-gateway<br/>Offline Policy & Routing"]
        CLI --> STORE
        CLI --> GW
    end

    IDE <--> MCP
    BR --> UI
    UI <--> API
    API <--> CLI
    UI -. isolated demo .-> FX
```

| Layer | Path | Status | Responsibility |
| :--- | :--- | :--- | :--- |
| **3.6.0 MCP / ACP Plugin** | `scriptorium/` · `integrations/` | Stable | 12 MCP tools + ACP v1 context subset; isolated per-workspace SQLite store |
| **4.0 Rust Core** | `crates/` | Local runtime | SQLite WAL event journal, idempotent command receipts, FTS5 trigram search, gateway policy |
| **4.0 Python Host** | `apps/host/` | Local runtime | Loopback HTTP bridge, source hashing, LCS collation, graph topology, figures, Lean 4.19.0, bibliography, Obsidian merge, publishing |
| **4.0 Studio Frontend** | `apps/studio/` | Local runtime & demo | Minimalist gallery-light workbench (`#F6F7F9` × `#FFFFFF` × `#111318` × `#2558D4`) with accessible confirmation dialogs and 12 grouped modules |
| **Obsidian Bridge** | `apps/obsidian/` | Optional plugin | Exports selected Markdown notes into `ScriptoriumNotes/1` review proposals |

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
| <sub>Proposition-logic checking (`!`, `&`, `|`, `->`): real <b>Lean 4.19.0</b> verification with empty axiom list, truth-table counterexample witness, and inconsistent-premise detection.</sub> | <sub>3-column neighborhood focus across versions, citations, claims, objections, and replies; directed shortest path, betweenness centrality, communities, bridges, and revision diffs.</sub> |

| **Obsidian 3-Way Note Merge** | **Obsidian Ink Dark Mode (`LAB` ⇄ `INK`)** |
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
| **1. Foundation** | Collection & Library · Full-Text Search (FTS5) · Research Graph | Immutable SHA-256 snapshots for TXT, Markdown, DOCX, and PDF text layers; trigram prefiltering + exact character match; revision-aware graph metrics |
| **2. Evidence & Proof** | Arguments & LCS Collation · Formal Arguments (Lean 4.19.0) · Figures · Discussion & Queue | Half-open Unicode code-point spans `[start, end)`; LCS character collation; bounded propositional proofs tied to exact claim/evidence snapshots; reproducible Matplotlib charts |
| **3. Publishing & Notes** | Bilingual Manuscript · Bibliography (Zotero / Crossref) · Obsidian 3-Way Bridge | Independent `zh` / `en` drafts with citation coverage tracking; `[[id]]` anchors rendered as footnotes in Markdown, DOCX, Typst PDF, and modular XeLaTeX projects |
| **4. Governance & Audit** | Model & Cost Desk · Revision History · Custom Confirmation Dialogs | Role-specific model profiles, explicit prompt preview & per-call authorization, reservation/reconciliation ledger, immutable event log, and non-destructive history restore |

> **Methodological discipline:** Scriptorium implements explicit prompt contracts inspired by *contextualization*, *immanent critique*, and *parallax*, but **never equates literal quote matching with scholarly truth**. Every formal proof applies only to the stated premises and conclusion; final approval remains a human decision.

---

## Quick Start

### Option A — Launch Scriptorium 4.0 Local Studio

Requirements: **Python 3.12+**, **Rust stable**, **Node.js 22.12+ & npm**. Optional: **Lean 4.19.0** (`SCRIPTORIUM_LEAN` or `.scriptorium/tools/`) for formal proof compilation, and **XeLaTeX** (`ctex`, `graphicx`, `geometry`) to compile exported LaTeX project ZIPs.

On **Windows PowerShell**:

```powershell
python -m pip install -r apps/host/requirements.txt
.\studio.ps1 -Rebuild
```

Subsequent launches:

```powershell
.\studio.ps1
# Useful flags: -Library <path> -HomeDirectory <path> -Port 43127 -NoBrowser
```

On **macOS / Linux**:

```sh
python -m pip install -r apps/host/requirements.txt
cargo build --locked -p scriptorium-cli
npm --prefix apps/studio ci
npm --prefix apps/studio run build
python -m apps.host.server
```

The host binds strictly to `127.0.0.1:43127` with a per-session CSRF token (`X-Studio`) and strict CSP (`default-src 'self'`). Press `Ctrl+C` to stop. Provider credentials are read solely from environment variables at launch (`MINIMAX_API_KEY`, `ARK_API_KEY`, `SILICONFLOW_API_KEY`, `OPENROUTER_API_KEY`, `ZOTERO_API_KEY`).

See [apps/studio/README.md](apps/studio/README.md) for full details on every Studio panel, Obsidian Bridge setup, Lean 4.19.0 configuration, and standalone fixture demo mode. For running your own live **Qwen / DashScope** research acceptance safely, follow [docs/qwen-acceptance.md](docs/qwen-acceptance.md).

### Option B — Install the 3.6.0 MCP / ACP Plugin

Requires **Python 3.12+** and **Git**:

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate
python -m pip install "git+https://github.com/si126048/scriptorium-agent.git"
python -m scriptorium doctor
```

Generate host configuration for an existing research workspace (`codex`, `cursor`, `claude`, `qoder`, `vscode`, `zed`, or `dsh`):

```sh
python -m scriptorium config --host codex --workspace "/ABSOLUTE/PATH/TO/RESEARCH"
```

Generic MCP JSON template (replace paths with your local Python executable and research folder):

```json
{
  "mcpServers": {
    "scriptorium": {
      "command": "/ABSOLUTE/PATH/TO/python",
      "args": ["-m", "scriptorium.plugin", "mcp", "--workspace", "/ABSOLUTE/PATH/TO/RESEARCH"]
    }
  }
}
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

All checks below run locally with synthetic data and zero paid API calls:

```sh
# 1. Studio frontend (typecheck, lint, unit tests, build, fixture E2E, live runtime smoke)
cd apps/studio
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
npm.cmd run test:e2e
node runtime-smoke.mjs

# 2. Python plugin, host & repeatable engineering gate (repo root)
ruff check scriptorium tests scripts apps/host
python -m scriptorium doctor
python -m pytest -q
python scripts/verify-plugin.py
python scripts/verify-studio-gate.py

# 3. Rust core workspace (repo root)
cargo fmt --all --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
```

### Latest Local Verification Summary

> See [docs/roadmap/status.md](docs/roadmap/status.md) for the full **P0–P6 work-package status** and **T01–T22 test matrix** (`verified` / `partial` / `blocked`). **Synthetic / loopback-mock checks never replace C01 human scholarly review.**

- **Frontend (`apps/studio`):** `typecheck` pass · `eslint` pass · **26/26 Vitest** tests pass · Vite production build pass · **2/2 Playwright E2E** fixture tests pass · `runtime-smoke.mjs` live Rust+Python+React flow pass · **20/20 live dual-theme screenshots** (`LAB` Gallery Light + `INK` Obsidian Dark at `1440×900` & `1024×768`) with zero overflow, zero console errors, and zero page errors.
- **Python & Plugin:** `ruff` clean (`scriptorium`, `tests`, `scripts`, `apps/host`) · `doctor` pass · **85/85 pytest** pass (incl. transport/SSE/Bailian, IPC worker, Context/MethodSpec, 11-action dialectic, Figure IR v2 SVG/TikZ, 5-layer TEI-XML, PDF page artifacts, CSL/GB/T 7714 & Connector SDK live envelope tests, read-only 4.0 MCP Bridge, P6 release/SBOM audit, and sandboxed Notebook cells) · `scripts/verify-plugin.py` pass · `scripts/verify-release-audit.py` pass.
- **Engineering Gate (`scripts/verify-studio-gate.py`):** **G01–G10 pass** using isolated temp directories, synthetic texts, and an ephemeral loopback mock LLM server (SSE + JSON) — covering YAML header exclusion, source tamper/freeze/revoke, Unicode code-point slicing, fabricated-citation blocking, disputed-claim/unreviewed-figure/bib-conflict/Obsidian-conflict gates, over-budget/consent/preview enforcement, chunked SSE `streamed` + `requestId` provenance, truncated-stream `partial`/`cost=None` blocking until manual `settle`, pause/resume idempotency & HTTP 409 conflict, cross-project isolation & CSRF/Origin/Host 403 guards, private archive `render.py` rebuild, non-destructive restore, and local Lean 4.19.0 checking.
- **Formal Proofs & Publishing:** Verified locally against **Lean 4.19.0** (`verified` with `axioms: []`, `counterexample`, `inconsistent`, stale invalidation after claim edit, ZIP archive export). Bilingual **Typst PDF**, **DOCX**, and **MiKTeX XeLaTeX** (`xelatex -no-shell-escape -interaction=nonstopmode -halt-on-error main.tex`) all compiled cleanly to PDF.
- **Rust Workspace:** `cargo fmt --all --check` pass · `cargo clippy --workspace --all-targets --locked -- -D warnings` pass · **32/32 cargo tests** pass (incl. `protocol.rs` 6, `reliability.rs` 3, `http_loopback.rs` 3 real TCP SSE/429/401/302/breaker, `leases.rs` 3, and `ipc.rs` 2). Standalone Tauri 2 desktop (`apps/desktop`) built via `cargo tauri build --no-bundle` (`scriptorium-desktop.exe`, 8.4 MB) with `cargo test --lib` (**2/2**).
- **Live Cloud Smoke (1 Provider, Opt-in):** `scripts/verify-bailian-acceptance.py --confirm-paid --model deepseek-v4.1-flash-1214` passed end-to-end on synthetic short Chinese/English collation texts against Alibaba Cloud Bailian (DashScope OpenAI-compatible): 5/5 streamed calls (`1990` input / `2906` output tokens), `probeResult=ok`, `2/2` cite tokens retained across all 4 roles, `cost=null` blocked follow-up calls until reconciliation, `leanCheck=verified`, 8/8 bilingual exports + byte-exact `render.py` rebuild, and non-destructive `restore`.
- **Live Connectors & C01 Public-Domain Engineering Acceptance (Opt-in):** `scripts/verify-connectors-live.py --confirm-network` verified live Crossref (`bibFetch`/`bibApply`/`bibBind`, `csl`/`bibtex`/`ris` exports, SDK search/metadata) and live OpenAlex single-work DOI lookup (OpenAlex unauthenticated keyword search is credit-gated via `daily_budget`; local Zotero 7 skipped when port `23119` is closed). `scripts/fetch-c01-public-domain.py` fetches 6 legal C01 Marx witnesses strictly **outside the Git repository** (5 Public Domain + 1 CC BY-SA 4.0 / GFDL translation, `143,591` chars), and `scripts/verify-c01-public-domain.py` passed end-to-end offline verification (FTS5 search, 1845 vs 1888 German collation, Crossref CSL/BibTeX/RIS binding, `methodCheck`, `contextPreview`, 11-action dialectic, Figure IR v2, Lean 4.19.0 `verified`, sandboxed Notebook stats, bilingual Typst/DOCX/LaTeX/ZIP exports, 4-review gate, and non-destructive restore).
- **CI Workflow Status:** `.github/workflows/ci.yml` includes a zero-secret `studio` job (typecheck, lint, unit tests, build, Playwright fixture E2E, `runtime-smoke.mjs`, `test_transport_protocol.py`, and `verify-studio-gate.py`). Remote GitHub Actions Run [`51590338665`](https://github.com/si126048/scriptorium-agent/actions/runs/51590338665) at `da5b192` passed **3/3 jobs**: `offline-runtime` (26s), `plugin` (25s), and `studio` (9m41s).

---

## Current Boundaries

Be explicit about what **is not yet verified or included**:

- **P1 unified gateway & live cloud model APIs:** Offline/loopback SSE & JSON normalization (`chat`, `responses`, `messages`, `gemini`) and fail-closed `ToolProposal` / `partial` / unknown-cost handling are tested locally across `crates/model-gateway/src/protocol.rs` and `apps/host/transport.py`. One live opt-in smoke passed on Alibaba Cloud Bailian (`deepseek-v4.1-flash-1214`, synthetic short texts); however, live HTTP sockets still run in Python (see [ADR-004](docs/adr/ADRs.md)), and all other cloud providers remain unverified.
- **Remote bibliography sync:** Local CSL-JSON / Zotero JSON import, conflict gating, live Crossref (`bibFetch`/`bibApply`/`bibBind` + SDK search/metadata), and live OpenAlex single-work DOI lookup are verified. OpenAlex unauthenticated keyword search requires `OPENALEX_API_KEY` (`daily_budget`), and live Zotero Desktop / Web API and NCPSSD sync remain user-account dependent.
- **Standalone desktop installer (P6):** Studio runs via the local loopback host and browser, and a standalone Windows Tauri 2 binary (`scriptorium-desktop.exe`) builds locally via `cargo tauri build --no-bundle`; signed NSIS/WiX/DMG/AppImage installers are not yet shipped.
- **C01 authorized editions & formal review (P0-R / P3 / P6):** Six legal Public Domain / CC BY-SA 4.0 German & English C01 witnesses are verified outside the repo for engineering acceptance; copyrighted modern Chinese authoritative editions, 12–18 ReadingCards, 36 micro-tests, `validated` MethodSpecs, and formal human scholarly peer review remain **human-gated**.
- **Document formats:** TXT, Markdown, DOCX paragraphs, and PDF text layers are supported; scanned PDFs require prior OCR.
- **Scholarly judgment & privacy:** All exported manuscripts are editable drafts requiring human peer review. Workspace SQLite databases are unencrypted single-user local files — never expose the loopback port or commit private libraries/archives.
- **External CLI note:** On systems without MiKTeX / TeX Live, XeLaTeX compilation requires installing a local TeX distribution; the bundled Python `typst` package handles PDF generation directly.

---

## Repository Structure

```text
scriptorium-agent/
├── scriptorium/          # 3.6.0 MCP / ACP plugin and SQLite store
├── integrations/         # 7 host integration config templates
├── crates/               # 4.0 Rust workspace (cli / storage / model-gateway)
├── apps/
│   ├── host/             # 4.0 Python loopback host (Lean, Typst, XeLaTeX, NetworkX, etc.)
│   ├── studio/           # 4.0 React + TS workbench, Vitest, Playwright & screenshots
│   └── obsidian/         # Optional Obsidian Bridge desktop plugin
├── docs/                 # Guides, ADRs, roadmap, handoff contracts & brand assets
├── scripts/              # Packaging and offline verification scripts
└── tests/                # Python unit and boundary tests
```

## License & Acknowledgments

- Code is licensed under [MIT](LICENSE). Historical attribution notices remain in [NOTICE](NOTICE) and [LICENSE-MISAKA](LICENSE-MISAKA).
- Methodological contracts are inspired by contextualization (Zhang Yibing), immanent critique (Hegel), and parallax (Žižek). Tool implementations do not claim definitive interpretations of these theories.
