<p align="center">
  <img src="docs/assets/hero.svg" alt="Scriptorium 4.0 — Read closely. Argue carefully." width="100%">
</p>

<p align="center">
  <a href="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml"><img src="https://github.com/si126048/scriptorium-agent/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <img src="https://img.shields.io/badge/Preview-v4.0.0--alpha.1-2558d4?style=flat-square" alt="Preview v4.0.0-alpha.1">
  <img src="https://img.shields.io/badge/Plugin-v3.6.0-111318?style=flat-square" alt="Plugin v3.6.0">
  <img src="https://img.shields.io/badge/Offline_Gate-G01–G10-0f766e?style=flat-square" alt="Offline Gate G01–G10">
  <img src="https://img.shields.io/badge/License-MIT-6b7280?style=flat-square" alt="MIT License">
</p>

<p align="center">
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a>
</p>

<h3 align="center">An evidence-locked, local-first research workbench for close reading and scholarly writing.</h3>
<p align="center">Models assist. Deterministic tools verify. Humans decide.</p>

<p align="center">
  <a href="#why-scriptorium">Why</a> ·
  <a href="#choose-your-path">Start Here</a> ·
  <a href="#5-minute-walkthrough">Walkthrough</a> ·
  <a href="#studio-40-preview">Preview</a> ·
  <a href="#join-us--contribute">Join Us</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#verification">Verification</a>
</p>

---

## Why Scriptorium?

General-purpose AI chats are great at drafting fluent prose — and terrible at scholarly rigor. When reading primary sources across editions and languages, they routinely **invent quotes**, **mix up editions**, **skip counter-evidence**, and **smooth over real disagreements**.

**Scriptorium** flips the workflow with **4 deterministic hard guardrails** that run locally on your machine:

1. **Exact Quote Locks** — Every imported witness gets dual SHA-256 hashes (raw bytes + normalized body), and every excerpt is anchored by half-open **Unicode code-point offsets** `[start, end)`. Modified sources trigger immediate tamper warnings.
2. **Explicit Support Assessments (`SupportAssessment/1`)** — Links between evidence and claims are no longer bare IDs. Models may only *propose*; an independent human reviewer (never the author or human proposer) must *confirm* or *dispute*, and every weakening counter-evidence must be answered or explicitly preserved.
3. **Bilingual Independent Chapters (`ChapterDesk`)** — Write standalone Chinese and English chapters sharing the same verified evidence, with paragraph-level claim traceability, self-review blocking, revision-response loops, and exact backend `reusable`/`fingerprintMatch` queue gating.
4. **Unified Release Gate & Revision Safety** — Draft exports stay available at all times (`未审草稿` / `DRAFT`), while formal release requires passing `check_release` (confirmed support, addressed counter-evidence, 4 human reviews, and unchanged snapshot fingerprint). Any later edit or history restore invalidates approval automatically.

> **Honest Status (`v4.0.0-alpha.1` Preview):** The core engineering loop is verified end-to-end offline (`G01–G10`, `runtime-smoke.mjs`, `runtime-e2e.mjs`, and green CI). Our first full human-peer-reviewed real study (*Theses on Feuerbach* 1845 vs 1888) and live OpenAI API verification are still in progress.

---

## Choose Your Path

| You Are… | Recommended Entry | Time to First Result |
| :--- | :--- | :--- |
| **Humanities / Philosophy Researcher** | Follow the [1845/1888 Study Guide](docs/guides/theses-1845-1888-study-guide.md) & try `4.0` Local Studio (`.\studio.ps1` / `./studio.sh`) | ~5 min (local) |
| **MCP / IDE Power User** | Install the standalone **`3.6.0` MCP/ACP Plugin** into Codex, Cursor, Claude Code, VS Code, or Zed — zero extra API keys | ~3 min |
| **Frontend / Desktop / AI Engineer** | Jump to [Architecture](#architecture), [CONTRIBUTING.md](CONTRIBUTING.md), and the [Join Us](#join-us--contribute) tracks | ~10 min |

---

## 5-Minute Walkthrough

### Launch `4.0` Local Studio

Requirements: **Python 3.12+**, **Rust stable**, **Node.js 22.12+ & npm**. Optional: **Lean 4.19.0** (`SCRIPTORIUM_LEAN`) and **XeLaTeX** for LaTeX ZIP compilation.

**Windows PowerShell:**
```powershell
python -m pip install -r apps/host/requirements.txt
.\studio.ps1 -Rebuild   # first run; later just .\studio.ps1
```

**macOS / Linux:**
```sh
python3 -m pip install -r apps/host/requirements.txt
./studio.sh --rebuild   # first run; later just ./studio.sh
```

The workbench opens at **`http://127.0.0.1:43127/`** (loopback-only, per-session CSRF token, strict CSP). API keys are optional and read **solely** from shell environment variables — see [.env.example](.env.example) and [Integrations Reference](docs/guides/integrations-reference.md).

### What to Try First (4 Steps)

1. **Import & Read** — Create a project (or open the demo), import two TXT/MD/DOCX/TEI-XML/PDF witnesses, and open side-by-side comparison.
2. **Quote & Assess** — Highlight text to lock exact Unicode excerpts, register a claim, then open **`证据与论证 → SupportDesk`** to propose a relation, test self-review blocking, and filter by pending/counter-evidence.
3. **Draft & Trace** — Open **`文稿与出版 → ChapterDesk`**, write standalone `zh` / `en` paragraphs citing `[[evidence_id]]`, inspect paragraph-level claim traceability, and run an independent review/revise loop.
4. **Export Draft vs Formal** — Export `DRAFT` Markdown/DOCX/LaTeX anytime; complete 4 reviews + confirmed support assessments to unlock formal approval, then test non-destructive history restore.

> Prefer using your existing AI host? Grab `scriptorium-3.6.0-py3-none-any.whl` from the [GitHub Releases](https://github.com/si126048/scriptorium-agent/releases) page, run `python -m pip install scriptorium-3.6.0-py3-none-any.whl`, check `python -m scriptorium doctor`, and generate your host config with `python -m scriptorium config --host codex --workspace "/ABS/PATH"`.

---

## Studio 4.0 Preview

All screenshots below were captured locally from the live **Rust + Python + React** stack using **100% synthetic data** (zero private libraries, zero credentials, zero external CDN requests).

<p align="center">
  <img src="apps/studio/screenshots/runtime-reader-compare.png" alt="Scriptorium 4.0 dual-edition collation reader" width="96%">
  <br>
  <sub><b>Dual-Edition Collation Reader (1440×900):</b> Independent witness scroll positions · exact Unicode code-point highlight · explicit <code>literal match ≠ scholarly approval</code> separation.</sub>
</p>

| SupportAssessment Desk (`SupportDesk`) | Bilingual Chapter Workbench (`ChapterDesk`) |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-support-desk.png" alt="SupportAssessment panel with status filters, confirmed support, counter-evidence, and collapsed experimental rail" width="100%"> | <img src="apps/studio/screenshots/runtime-chapter-desk.png" alt="ChapterDesk with ordered TOC, paragraph-level evidence traceability, and independent review workflow" width="100%"> |
| <sub>Filter bar (<code>All / Pending / Counter / Confirmed</code>), one-click expand/collapse, bounded quote scroll, self-review blocking, and collapsed experimental rail on the left.</sub> | <sub>Independent <code>zh</code>/<code>en</code> chapters, paragraph-level claim &amp; evidence links, exact backend <code>reusable</code>/<code>fingerprintMatch</code> queue gating, and explicit overwrite confirmation.</sub> |

<p align="center">
  <img src="apps/studio/screenshots/runtime-obsidian-dark.png" alt="Scriptorium 4.0 Obsidian Ink dark mode" width="92%">
  <br>
  <sub><b>High-Contrast Dark Mode (<code>LAB</code> ⇄ <code>INK</code>):</b> Architectural 1px hairline grid, 2px prismatic focal crown, and reduced-motion-safe contrast toggle.</sub>
</p>

<details>
<summary><b>Expand experimental &amp; secondary module screenshots (collapsed by default in Studio per ADR-015)</b></summary>

| Formal Arguments · Lean 4.19.0 | Research Topology Graph |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-formal-lean.png" alt="Formal Arguments panel with Lean 4.19.0" width="100%"> | <img src="apps/studio/screenshots/runtime-research-graph.png" alt="Research topology graph" width="100%"> |

| Term-Frequency Figures (Matplotlib) | Obsidian 3-Way Note Merge |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-figures-png.png" alt="Matplotlib term-frequency chart" width="100%"> | <img src="apps/studio/screenshots/runtime-obsidian-threeway.png" alt="Obsidian three-way merge conflict review card" width="100%"> |

</details>

---

## Join Us & Contribute

We are actively looking for fellow builders and scholars who care about **verifiable humanities AI** rather than hype. Start with a [Join & Collaborate Issue](https://github.com/si126048/scriptorium-agent/issues/new?template=collaborator_join.yml) or read [CONTRIBUTING.md](CONTRIBUTING.md).

| Track | What You Can Own Right Away | Ideal Background |
| :--- | :--- | :--- |
| **Humanities & Philosophy Fellows** | Author Phase 0 ReadingCards (M07/M03), verify 1845/1888 witness collations, help design & blind-rate Stage 3 L1/L2 rubrics | Philosophy, history, philology, comparative lit (no coding needed) |
| **Frontend & Desktop Engineers** | Native PDF.js text-selection overlay, accessibility/keyboard refinements, macOS/Linux testing & Tauri 2 packaging feedback | React + TypeScript, Vite, Playwright, Tauri 2 |
| **Backend & Ecosystem Engineers** | Zotero 7 / Obsidian live workflows, `eval_v0_runner.py` extensions, CI stability & documentation polish | Python 3.12+, Rust, SQLite |

> **Scope Discipline ([ADR-015](docs/adr/ADRs.md)):** Until our first real bilingual study completes, we intentionally **freeze** Lean FOL expansion, dedicated Notebook UI, PGFPlots/Graphviz/Pandoc journal styles, moving cloud TLS into Rust, persistent IPC pools, PostgreSQL multi-user servers, and P5 LoRA training. Check [development-plan-2027H1.md](docs/roadmap/development-plan-2027H1.md) before opening large PRs.

---

## Architecture

<p align="center">
  <img src="docs/assets/architecture-4.0.svg" alt="Scriptorium 4.0 four-tier system architecture and trust boundaries" width="100%">
</p>

<p align="center">
  <img src="docs/assets/evidence-compare.svg" alt="Unverified AI drafting vs Scriptorium evidence-linked workflow" width="96%">
</p>

| Layer | Path | Responsibility |
| :--- | :--- | :--- |
| **Governed Python Host** *(Semantic Authority)* | `apps/host/` | Domain rules, `SupportAssessment/1`, unified `check_release`, `ChapterDesk`, M07 `ReadingCardDesk`, FTS5, LCS collation, `C0–C6` Context Compiler, Lean 4.19.0, publishing & CSRF API |
| **Rust Core Authority** | `crates/` | SQLite WAL event journal, idempotent receipts, task leases, framed NDJSON IPC probe, 4-protocol gateway contracts, retry/circuit breaker, pure-Rust loopback HTTP/SSE executor |
| **Studio Frontend** | `apps/studio/` | Optical gallery (`LAB` / `INK`) React + TS workbench with `SupportDesk`, `ChapterDesk`, `ReadingCardDesk`, and default-collapsed experimental modules |
| **Desktop & Ecosystem** | `apps/desktop/` · `apps/obsidian/` · `scriptorium/` | Isolated Tauri 2 Windows shell (`--no-bundle`), optional Obsidian Bridge plugin, and standalone `3.6.0` MCP/ACP plugin + read-only `?mode=ro` 4.0 Bridge |

<details>
<summary><b>Expand all 12 MCP tools in the <code>3.6.0</code> Plugin</b></summary>

| Stage | Tool | Purpose |
| :--- | :--- | :--- |
| **Status & Sources** | `research_status` / `source_import` / `sources_list` | Inspect workspace bounds and import/list immutable snapshots |
| **Search & Verify** | `source_search` / `source_read` / `quote_verify` | Full-text search, Unicode window reading, and exact quote digest checks |
| **Methodology** | `research_prepare` | Return method contract, writing spec, and source coverage |
| **Manuscripts** | `manuscript_create` / `manuscript_write_section` / `manuscript_read` / `manuscript_restore_section` | Revision-tracked drafts with inline citation validation |
| **Export** | `manuscript_export` | Export pinned revision Markdown with footnotes & citation audit |

</details>

---

## Verification

Exact test counts live in CI logs and [docs/acceptance/4.0-engineering-closure-20261225.md](docs/acceptance/4.0-engineering-closure-20261225.md) rather than hardcoded README badges. Full P0–P6 / T01–T22 matrix: [docs/roadmap/status.md](docs/roadmap/status.md).

<details>
<summary><b>Expand default offline &amp; opt-in verification commands</b></summary>

```sh
# Rust core workspace
cargo fmt --all --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked

# Python plugin, host, security/SBOM audit, eval self-test & G01–G10 gate
ruff check scriptorium tests scripts apps/host
python -m scriptorium doctor
python -m pytest -q
python scripts/verify-plugin.py
python scripts/verify-release-audit.py
python scripts/eval_v0_runner.py --self-test
python scripts/verify-studio-gate.py

# Studio frontend
cd apps/studio
npm run typecheck && npm run lint && npm test && npm run build
node runtime-smoke.mjs && node runtime-e2e.mjs
```

Opt-in runners: `scripts/verify-openai-acceptance.py` (offline mock by default), `scripts/verify-bailian-acceptance.py`, `scripts/verify-connectors-live.py`, `scripts/fetch-c01-public-domain.py`, `scripts/verify-c01-public-domain.py`, `scripts/verify-m07-local.py`. See [Integrations Reference](docs/guides/integrations-reference.md) and [Eval v0 Harness](docs/guides/eval-v0-harness.md).

</details>

## Documentation Map

- **Roadmap & Governance:** [2027H1 Revised Plan](docs/roadmap/development-plan-2027H1.md) · [Status Matrix](docs/roadmap/status.md) · [ADRs (001–015)](docs/adr/ADRs.md) · [Closure Report](docs/acceptance/4.0-engineering-closure-20261225.md) · [CHANGELOG](CHANGELOG.md)
- **Guides:** [1845/1888 Study Guide](docs/guides/theses-1845-1888-study-guide.md) · [Integrations Reference](docs/guides/integrations-reference.md) · [Eval v0 Harness](docs/guides/eval-v0-harness.md) · [Writing Workflow](docs/writing.md) · [Plugin Integration](docs/plugin-integration.md) · [Tauri Desktop](apps/desktop/README.md)
- **Community & Security:** [CONTRIBUTING](CONTRIBUTING.md) · [SECURITY](SECURITY.md)

## License & Privacy

- Code is licensed under [MIT](LICENSE). Attribution notices remain in [NOTICE](NOTICE) and [LICENSE-MISAKA](LICENSE-MISAKA).
- Local SQLite workspaces are **unencrypted single-user files** — never expose port `43127` externally or commit private libraries, archives, or API keys.
- Methodological contracts are inspired by contextualization (Zhang Yibing), immanent critique (Hegel), and parallax (Žižek); software checks never substitute for human scholarly judgment.
