**English** · [简体中文](CHANGELOG.zh-CN.md)

# Changelog

All notable changes are documented in this file. Versioning follows Semantic Versioning; tags with `-alpha` or `-beta` suffixes are public pre-releases.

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
