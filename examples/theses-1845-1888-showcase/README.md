**English** · [简体中文](README.zh-CN.md)

# Live Academic Showcase: *Theses on Feuerbach* (1845 vs 1888)

> **Status:** `AI_DRAFT_PENDING_HUMAN_REVIEW` — This folder is a **live, unreviewed engineering & drafting showcase** produced inside Scriptorium 4.0 Studio on **2026-12-25** using legal Public Domain / CC BY-SA 4.0 primary sources and real Alibaba Cloud Bailian API calls. **It is NOT a human-peer-reviewed or approved publication.**

---

## Primary Sources & Attribution

- **1845 Notebook Original (DE):** *Thesen über Feuerbach (1845 Notizbuch-Fassung)* — Karl Marx (Public Domain; Marxists.org HTML, `sha256: e4f2b35b673e…`)
- **1888 Published Edition (DE):** *Thesen über Feuerbach (1888 Engels-Ausgabe)* — Karl Marx, ed. Friedrich Engels (Public Domain; German Wikisource, `sha256: 1e9ccf682ddf…`)
- **2007 English Translation (Reference Witness):** *Theses on Feuerbach* — trans. Carl Manchester, 2007 (CC BY-SA 4.0 / GFDL; English Wikisource)

## Files in This Showcase

- [`paper-en-draft.md`](paper-en-draft.md) & [`paper-en-draft.docx`](paper-en-draft.docx) — Standalone English draft written chapter-by-chapter by **`deepseek-v4.1-flash-1214`** (zero Chinese characters; preserves original German terms and exact Unicode evidence footnote anchors)
- [`paper-zh-draft.md`](paper-zh-draft.md) & [`paper-zh-draft.docx`](paper-zh-draft.docx) — Standalone Chinese draft written independently by **`deepseek-v4.1-flash-1214`**
- [`model-benchmark-20261225.json`](model-benchmark-20261225.json) — Sanitized metrics for the 4-model live Bailian test and the 13-call showcase ledger (zero API keys)

## Live 4-Model Bailian Test (Real 1845/1888 Thesis III Excerpts)

| Model ID | Protocol | Result | Citation Retention | Input / Output Tokens | Latency | Notes |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `deepseek-v4.1-flash-1214` | Chat SSE | Pass | `2 / 2` | `406 / 624` | `9.6 s` | Fastest complete response |
| `qwen3.8-flash` | Chat SSE | Pass | `2 / 2` | `451 / 2136` | `25.9 s` | Passed at `max_tokens=2048` |
| `glm-5.4` | Chat SSE | Pass | `2 / 2` | `385 / 1712` | `29.4 s` | Used as independent cross-model reviewer |
| `kimi-k3.1-pro` | Chat SSE | Pass | `2 / 2` | `476 / 2208` | `47.8 s` | Truncated at `2048`; passed after raising `providers.py` cap to `8192` |

## Honest Caveats

- All 6 `SupportAssessment/1` links in the showcase workspace remain strictly **`proposed`** (`assessor.kind: "model"`), awaiting independent human confirmation.
- Minor language-purity cleanup replaced two stray Chinese parenthetical glosses in the English draft with the original German term `umwälzende Praxis`. No citations or quotes were added or altered.
- Authoritative MEGA² apparatus, Engels correspondence, and human peer review are still required before any scholarly citation.
