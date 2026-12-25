**English** · [简体中文](CONTRIBUTING.zh-CN.md)

# Contributing to Scriptorium

Thank you for your interest in **Scriptorium**. We welcome humanities researchers, frontend and desktop engineers, and builders who care about auditable, local-first scholarly tools.

---

## 1. Open Contributor Tracks

| Track | Ready-to-Claim Tasks | Background Needed |
| :--- | :--- | :--- |
| **Humanities & Philosophy Fellows** | Author Phase 0 ReadingCards (M07/M03), verify 1845/1888 witness collations, design and blind-rate Stage 3 L1/L2 rubrics | Philosophy, history, philology, comparative lit (no coding required — use the [Scholarly & Method template](.github/ISSUE_TEMPLATE/scholarly_method.yml)) |
| **Frontend & Desktop Engineers** | Native PDF.js text-selection overlay, accessibility and keyboard focus polish, macOS/Linux testing, Tauri 2 packaging feedback | React + TypeScript, Vite, Playwright, Tauri 2 |
| **Backend & Ecosystem Engineers** | Zotero 7 / Obsidian workflows, `eval_v0_runner.py` extensions, CI stability, and documentation | Python 3.12+, Rust, SQLite |

Want to join? Open a [Join & Collaborate Issue](.github/ISSUE_TEMPLATE/collaborator_join.yml) to introduce yourself and pick a track.

---

## 2. Scope Freeze Notice (ADR-015)

To finish our first real human-peer-reviewed bilingual study (*Theses on Feuerbach*, 1845 vs 1888) without spreading thin, the following areas are **frozen** per the [2027H1 Revised Plan](docs/roadmap/development-plan-2027H1.md). Please open an Issue before submitting large PRs in these areas:

- Lean first-order logic expansion, dedicated Research Notebook UI, PGFPlots, Graphviz auto-layout, and Pandoc journal styles
- Moving cloud TLS sockets into the Rust gateway, persistent Python IPC worker pools, and the Misaka adapter
- Hardcoded templates for new model providers (config templates only)
- Multi-user PostgreSQL servers, P5 training datasets, and LoRA fine-tuning

---

## 3. Local Development Setup

**Windows PowerShell:**
```powershell
python -m pip install -r apps/host/requirements.txt
.\studio.ps1 -Rebuild
```

**macOS / Linux:**
```sh
python3 -m pip install -r apps/host/requirements.txt
./studio.sh --rebuild
```

---

## 4. Verification Before Opening a PR

All changes must pass the same offline checks run by GitHub Actions CI:

```sh
# 1. Rust core workspace
cargo fmt --all --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked

# 2. Python plugin, host, security audit & evaluation self-test
ruff check scriptorium/ tests/ scripts/ apps/host/
python -m scriptorium doctor
python -m pytest -q
python scripts/verify-plugin.py
python scripts/verify-release-audit.py
python scripts/eval_v0_runner.py --self-test

# 3. Studio frontend
npm --prefix apps/studio run typecheck
npm --prefix apps/studio run lint
npm --prefix apps/studio test
npm --prefix apps/studio run build
node apps/studio/runtime-smoke.mjs
node apps/studio/runtime-e2e.mjs
```

> On Windows PowerShell 5.1, replace `npm` with `npm.cmd`.

---

## 5. Privacy & Honesty Ground Rules

1. **Never commit:** API keys, `.env` files, personal libraries, copyrighted primary sources, unredacted screenshots, `output/`, or `.scriptorium/`.
2. **Keep evidence tiers distinct:** Synthetic fixtures, loopback mocks, and automated engineering gates are **never** equivalent to human peer review or live model validation.
3. **Keep PRs focused:** One clear goal per pull request, with the exact commands and outputs you ran.
