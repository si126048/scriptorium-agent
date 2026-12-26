**English** · [简体中文](README.zh-CN.md)

# Live Academic Showcase: *Theses on Feuerbach* (1845 vs 1888)

> **Status:** `AI_DRAFT_PENDING_HUMAN_REVIEW` — This folder contains **live, unreviewed engineering and drafting outputs** produced inside Scriptorium Studio on **2026-12-25** using public-domain primary sources and real Alibaba Cloud Bailian API calls. **None of these files constitute a human-peer-reviewed or approved publication.**

---

## Primary Sources & Attribution

- **1845 Notebook Original (DE):** *Thesen über Feuerbach (1845 Notizbuch-Fassung)* — Karl Marx (Public Domain; Marxists.org HTML, `sha256: e4f2b35b673e…`)
- **1888 Published Edition (DE):** *Thesen über Feuerbach (1888 Engels-Ausgabe)* — Karl Marx, ed. Friedrich Engels (Public Domain; German Wikisource, `sha256: 1e9ccf682ddf…`)
- **2007 English Translation (Reference Witness):** *Theses on Feuerbach* — trans. Carl Manchester, 2007 (public domain release per [English Wikisource revision 14794076](https://en.wikisource.org/w/index.php?title=Theses_on_Feuerbach&oldid=14794076))

## Showcase A — Scriptorium 4.1 Live `textology_10k` Concurrent Swarm

Generated end-to-end by the new 3-stage concurrent swarm (`deepseek-v4.1-flash-1214` for archaeology, philology, contextualization, and 7-section parallel drafting; `glm-5.4` for independent cross-model anti-cliche critique) in **`300.1 s`**:

- **Files:** [`textology-10k-zh.md`](textology-10k-zh.md) · [`textology-10k-zh.docx`](textology-10k-zh.docx) · [`textology-10k-report.json`](textology-10k-report.json)
- **Measured Output:** **`18,109` pure prose characters** (`19,682` raw draft chars) across **7 micro-depth sections** (`2,144–3,125` chars each)
- **Citation & Tool Verification:** `strictOk: true`, **`0` unknown IDs**, **`0` malformed tokens**, **`36` verified evidence anchor occurrences**, **`28` native tool calls**, **`5,346` streamed SSE token frames**, `0` retries, `0` fallbacks
- **Auto-Generated Artifacts:** `5` evidence anchors, `5` claims, `9` proposed `SupportAssessment/1` records, `1` M07 `ReadingCard` (`validated: false`), `1` `FigureIR/2` argument graph
- **Key Philological Highlight:** The swarm checked the actual imported 1845 German witness and **self-corrected the user's starting hypothesis**, pointing out that `Selbstveränderung` and `revolutionäre Praxis` already appear verbatim in the 1845 notebook witness — the real shift in the 1888 edition is syntactic rearrangement, compression, and thematic foregrounding rather than lexical invention.
- **Known Observation:** In this run the philologist agent spent all 6 turns reading/diffing sources before invoking `lexicon_register` (`lexiconCount: 0`); the prompt has since been updated to trigger early registration.

## Showcase B — 4-Model Bailian Test & Bilingual Working Drafts

- [`paper-en-draft.md`](paper-en-draft.md) & [`paper-en-draft.docx`](paper-en-draft.docx) — Standalone English draft by **`deepseek-v4.1-flash-1214`** (zero Chinese characters; preserves original German terms and Unicode footnote anchors)
- [`paper-zh-draft.md`](paper-zh-draft.md) & [`paper-zh-draft.docx`](paper-zh-draft.docx) — Standalone Chinese draft by **`deepseek-v4.1-flash-1214`**
- [`model-benchmark-20261225.json`](model-benchmark-20261225.json) — Sanitized metrics for the 4-model live Bailian test and 13-call ledger (zero API keys)

| Model ID | Protocol | Result | Citation Retention | Input / Output Tokens | Latency | Notes |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `deepseek-v4.1-flash-1214` | Chat SSE | Pass | `2 / 2` | `406 / 624` | `9.6 s` | Primary writer in both showcases |
| `qwen3.8-flash` | Chat SSE | Pass | `2 / 2` | `451 / 2136` | `25.9 s` | Passed at `max_tokens=2048` |
| `glm-5.4` | Chat SSE | Pass | `2 / 2` | `385 / 1712` | `29.4 s` | Independent cross-model reviewer |
| `kimi-k3.1-pro` | Chat SSE | Pass | `2 / 2` | `476 / 2208` | `47.8 s` | Exposed & fixed `2048` token cap (now `8192`) |

## Honest Caveats

- All `SupportAssessment/1` links remain strictly **`proposed`** (`assessor.kind: "model"`), awaiting independent human confirmation.
- All M07 reading cards remain strictly **`validated: false`**.
- Authoritative MEGA² apparatus, Engels correspondence, and human peer review are still required before any formal scholarly citation.
