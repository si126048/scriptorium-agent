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
  <a href="#live-academic-showcase--multi-model-test">Live Showcase</a> ·
  <a href="#studio-40-real-material-preview">Preview</a> ·
  <a href="#5-minute-walkthrough">Walkthrough</a> ·
  <a href="#join-us--contribute">Join Us</a> ·
  <a href="#architecture">Architecture</a>
</p>

---

## Why Scriptorium?

General-purpose AI chats excel at fluent prose — and fail badly at scholarly rigor. When reading primary sources across editions and languages, they routinely **invent quotes**, **mix up editions**, **skip counter-evidence**, and **smooth over real disagreements**.

**Scriptorium** enforces **4 deterministic hard guardrails** locally on your machine:

1. **Exact Quote Locks** — Every imported witness gets dual SHA-256 hashes (raw bytes + normalized body), and every excerpt is anchored by half-open **Unicode code-point offsets** `[start, end)`. Modified sources trigger immediate tamper warnings.
2. **Explicit Support Assessments (`SupportAssessment/1`)** — Links between evidence and claims are no longer bare IDs. Models may only *propose*; an independent human reviewer (never the author or human proposer) must *confirm* or *dispute*, and every weakening counter-evidence must be answered or explicitly preserved.
3. **Bilingual Independent Chapters (`ChapterDesk`)** — Write standalone English and Chinese chapters sharing the same verified evidence, with paragraph-level claim traceability, self-review blocking, revision-response loops, and exact backend `reusable`/`fingerprintMatch` queue gating.
4. **Unified Release Gate & Revision Safety** — Draft exports stay available at all times (`DRAFT`), while formal release requires passing `check_release` (confirmed support, addressed counter-evidence, 4 human reviews, and unchanged snapshot fingerprint). Any later edit or history restore invalidates approval automatically.

> **Honest Status (`v4.0.0-alpha.1` Preview):** The core engineering loop is verified end-to-end (`G01–G10`, `runtime-smoke.mjs`, `runtime-e2e.mjs`, and green CI), and live 4-model Alibaba Cloud Bailian testing plus a draft 1845/1888 showcase are now included. Formal human peer review and live OpenAI API verification remain in progress.

---

## Choose Your Path

| You Are… | Recommended Entry | Time to First Result |
| :--- | :--- | :--- |
| **Humanities / Philosophy Researcher** | Read the [Live 1845/1888 Showcase](examples/theses-1845-1888-showcase/README.md) & launch `4.0` Local Studio (`.\studio.ps1` / `./studio.sh`) | ~5 min (local) |
| **MCP / IDE Power User** | Install the standalone **`3.6.0` MCP/ACP Plugin** into Codex, Cursor, Claude Code, VS Code, or Zed — zero extra API keys | ~3 min |
| **Frontend / Desktop / AI Engineer** | Jump to [Architecture](#architecture), [CONTRIBUTING.md](CONTRIBUTING.md), and the [Join Us](#join-us--contribute) tracks | ~10 min |

---

## Live Academic Showcase & Multi-Model Test

On **2026-12-25**, we ran all four popular Chinese-ecosystem models on Alibaba Cloud Bailian against real Public Domain German excerpts from Marx's *Thesen über Feuerbach* (1845 notebook vs 1888 Engels edition, Thesis III), then drafted a full bilingual working paper using **`deepseek-v4.1-flash-1214`** with **`glm-5.4`** as independent cross-model reviewer.

| Model ID | Protocol | Result | Citation Retention | Input / Output Tokens | Latency | Notes |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `deepseek-v4.1-flash-1214` | Chat SSE | Pass | `2 / 2` | `406 / 624` | `9.6 s` | Primary writer in showcase |
| `qwen3.8-flash` | Chat SSE | Pass | `2 / 2` | `451 / 2136` | `25.9 s` | Passed at `max_tokens=2048` |
| `glm-5.4` | Chat SSE | Pass | `2 / 2` | `385 / 1712` | `29.4 s` | Independent cross-model reviewer |
| `kimi-k3.1-pro` | Chat SSE | Pass | `2 / 2` | `476 / 2208` | `47.8 s` | Exposed & fixed `2048` token cap (now `8192`) |

**Explore the real draft outputs** (clearly marked **`DRAFT`**, awaiting human peer review; all 6 model-proposed `SupportAssessment/1` links remain `proposed`):

- [Showcase Overview](examples/theses-1845-1888-showcase/README.md) · [English Draft (`.md`)](examples/theses-1845-1888-showcase/paper-en-draft.md) · [English Draft (`.docx`)](examples/theses-1845-1888-showcase/paper-en-draft.docx) · [Chinese Draft (`.md`)](examples/theses-1845-1888-showcase/paper-zh-draft.md) · [Sanitized Metrics JSON](examples/theses-1845-1888-showcase/model-benchmark-20261225.json)

---

## Studio 4.0 Real-Material Preview

All four primary screenshots below were captured locally from the live **Rust + Python + React** stack running on **real Public Domain Marx witnesses (1845 DE & 1888 DE)** and **live `deepseek-v4.1-flash-1214` outputs** (zero mock LLM responses, zero credentials, zero private libraries).

<p align="center">
  <img src="apps/studio/screenshots/runtime-reader-compare.png" alt="Scriptorium 4.0 live side-by-side collation reader showing 1845 and 1888 German witnesses" width="96%">
  <br>
  <sub><b>Dual-Edition Collation Reader (1440×900, real witnesses):</b> 1845 Notebook DE vs 1888 Engels DE side-by-side with Thesis III exact Unicode code-point anchors and explicit <code>literal match ≠ scholarly approval</code> separation.</sub>
</p>

| Live Model-Proposed `SupportDesk` | Live DeepSeek `ChapterDesk` (Thesis III) |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-support-desk.png" alt="SupportDesk showing real deepseek-v4.1-flash-1214 model-proposed assessments awaiting human confirmation" width="100%"> | <img src="apps/studio/screenshots/runtime-chapter-desk.png" alt="ChapterDesk showing real deepseek-v4.1-flash-1214 generated chapter with German evidence traceability" width="100%"> |
| <sub>Real <code>deepseek-v4.1-flash-1214</code> proposals stay strictly <b>pending independent human review</b>. Includes status filters, bounded quote scroll, self-review blocking, and collapsed experimental rail.</sub> | <sub>Standalone chapter drafted live by <code>deepseek-v4.1-flash-1214</code> with paragraph-level German evidence traceability, coverage counters, and unreviewed draft gating.</sub> |

<p align="center">
  <img src="apps/studio/screenshots/runtime-obsidian-dark.png" alt="Scriptorium 4.0 Obsidian Ink dark mode highlighting real 1845 German Thesis III excerpt" width="92%">
  <br>
  <sub><b>High-Contrast Dark Mode (<code>LAB</code> ⇄ <code>INK</code>):</b> Exact Unicode highlight on the real 1845 Thesis III passage containing <code>oder Selbstveränderung</code> and <code>revolutionäre Praxis</code>.</sub>
</p>

<details>
<summary><b>Expand secondary &amp; experimental module screenshots (collapsed by default per ADR-015)</b></summary>

| Formal Arguments · Lean 4.19.0 | Research Topology Graph |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-formal-lean.png" alt="Formal Arguments panel with Lean 4.19.0" width="100%"> | <img src="apps/studio/screenshots/runtime-research-graph.png" alt="Research topology graph" width="100%"> |

| Term-Frequency Figures (Matplotlib) | Obsidian 3-Way Note Merge |
| :---: | :---: |
| <img src="apps/studio/screenshots/runtime-figures-png.png" alt="Matplotlib term-frequency chart" width="100%"> | <img src="apps/studio/screenshots/runtime-obsidian-threeway.png" alt="Obsidian three-way merge conflict review card" width="100%"> |

</details>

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

1. **Import & Read** — Create a project, import two TXT/MD/DOCX/TEI-XML/PDF witnesses, and open side-by-side comparison.
2. **Quote & Assess** — Highlight text to lock exact Unicode excerpts, register a claim, then open **Evidence & Arguments → `SupportDesk`** to propose a relation, test self-review blocking, and filter by pending/counter-evidence.
3. **Draft & Trace** — Open **Manuscript & Press → `ChapterDesk`**, write standalone English / Chinese paragraphs citing `[[evidence_id]]`, inspect paragraph-level claim traceability, and run an independent review/revise loop.
4. **Export Draft vs Formal** — Export `DRAFT` Markdown/DOCX/LaTeX anytime; complete 4 reviews + confirmed support assessments to unlock formal approval, then test non-destructive history restore.

> Prefer using your existing AI host? Grab `scriptorium-3.6.0-py3-none-any.whl` from [GitHub Releases](https://github.com/si126048/scriptorium-agent/releases), run `python -m pip install scriptorium-3.6.0-py3-none-any.whl`, verify with `python -m scriptorium doctor`, and generate config with `python -m scriptorium config --host codex --workspace "/ABS/PATH"`.

---

## Join Us & Contribute

We are actively looking for fellow builders and scholars who care about **verifiable humanities AI** rather than hype. Open a [Join & Collaborate Issue](https://github.com/si126048/scriptorium-agent/issues/new?template=collaborator_join.yml) or read [CONTRIBUTING.md](CONTRIBUTING.md).

| Track | What You Can Own Right Away | Ideal Background |
| :--- | :--- | :--- |
| **Humanities & Philosophy Fellows** | Author Phase 0 ReadingCards (M07/M03), verify 1845/1888 witness collations, help design & blind-rate Stage 3 L1/L2 rubrics | Philosophy, history, philology, comparative lit (no coding needed) |
| **Frontend & Desktop Engineers** | Native PDF.js text-selection overlay, accessibility/keyboard refinements, macOS/Linux testing & Tauri 2 packaging feedback | React + TypeScript, Vite, Playwright, Tauri 2 |
| **Backend & Ecosystem Engineers** | Zotero 7 / Obsidian live workflows, `eval_v0_runner.py` extensions, CI stability & documentation polish | Python 3.12+, Rust, SQLite |

> **Scope Discipline ([ADR-015](docs/adr/ADRs.md)):** Until our first real bilingual study completes, we intentionally **freeze** Lean FOL expansion, dedicated Notebook UI, PGFPlots/Graphviz/Pandoc journal styles, moving cloud TLS into Rust, persistent IPC pools, PostgreSQL multi-user servers, and P5 LoRA training.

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
<summary><b>Expand all 12 MCP tools &amp; offline verification commands</b></summary>

| Stage | Tool | Purpose |
| :--- | :--- | :--- |
| **Status & Sources** | `research_status` / `source_import` / `sources_list` | Inspect workspace bounds and import/list immutable snapshots |
| **Search & Verify** | `source_search` / `source_read` / `quote_verify` | Full-text search, Unicode window reading, and exact quote digest checks |
| **Methodology** | `research_prepare` | Return method contract, writing spec, and source coverage |
| **Manuscripts** | `manuscript_create` / `manuscript_write_section` / `manuscript_read` / `manuscript_restore_section` | Revision-tracked drafts with inline citation validation |
| **Export** | `manuscript_export` | Export pinned revision Markdown with footnotes & citation audit |

```sh
cargo fmt --all --check && cargo clippy --workspace --all-targets --locked -- -D warnings && cargo test --workspace --locked
ruff check scriptorium tests scripts apps/host && python -m scriptorium doctor && python -m pytest -q
python scripts/verify-plugin.py && python scripts/verify-release-audit.py && python scripts/eval_v0_runner.py --self-test && python scripts/verify-studio-gate.py
cd apps/studio && npm run typecheck && npm run lint && npm test && npm run build && node runtime-smoke.mjs && node runtime-e2e.mjs
```

</details>

## Documentation Map

- **Roadmap & Governance:** [2027H1 Revised Plan](docs/roadmap/development-plan-2027H1.md) · [Status Matrix](docs/roadmap/status.md) · [ADRs (001–015)](docs/adr/ADRs.md) · [Closure Report](docs/acceptance/4.0-engineering-closure-20261225.md) · [CHANGELOG](CHANGELOG.md)
- **Guides & Showcase:** [Live 1845/1888 Showcase](examples/theses-1845-1888-showcase/README.md) · [1845/1888 Study Guide](docs/guides/theses-1845-1888-study-guide.md) · [Integrations Reference](docs/guides/integrations-reference.md) · [Eval v0 Harness](docs/guides/eval-v0-harness.md) · [Tauri Desktop](apps/desktop/README.md)
- **Community & Security:** [CONTRIBUTING](CONTRIBUTING.md) · [SECURITY](SECURITY.md)

## License & Privacy

- Code is licensed under [MIT](LICENSE). Attribution notices remain in [NOTICE](NOTICE) and [LICENSE-MISAKA](LICENSE-MISAKA).
- Local SQLite workspaces are **unencrypted single-user files** — never expose port `43127` externally or commit private libraries, archives, or API keys.
- Methodological contracts are inspired by contextualization (Zhang Yibing), immanent critique (Hegel), and parallax (Žižek); software checks never substitute for human scholarly judgment.
