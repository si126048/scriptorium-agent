[English](README.md) · **简体中文**

# 真实学术范例：《关于费尔巴哈的提纲》1845 / 1888 异文辨析

> **状态声明：** `AI_DRAFT_PENDING_HUMAN_REVIEW` —— 本目录展示的是 **2026-12-25** 在 Scriptorium 4.0 Studio 真实运行时内，使用合法公版 / CC BY-SA 4.0 见证文本与阿里云百炼真实模型调用生成的 **AI 辅助未审草稿**。**不构成人工同行评审或已批准定稿。**

---

## 原典见证与许可声明

- **1845 年德文手稿（公版）**：*Thesen über Feuerbach (1845 Notizbuch-Fassung)* — Karl Marx（Marxists.org HTML，`sha256: e4f2b35b673e…`）
- **1888 年恩格斯刊本（公版）**：*Thesen über Feuerbach (1888 Engels-Ausgabe)* — Karl Marx, ed. Friedrich Engels（德文维基文库，`sha256: 1e9ccf682ddf…`）
- **2007 年英译本（参考见证）**：*Theses on Feuerbach* — Carl Manchester 译（CC BY-SA 4.0 / GFDL，英文维基文库）

## 本目录文件

- [`paper-zh-draft.md`](paper-zh-draft.md) 与 [`paper-zh-draft.docx`](paper-zh-draft.docx) — 由 **`deepseek-v4.1-flash-1214`** 分章独立撰写的纯中文未审草稿（保留德文原词与精确 Unicode 脚注锚点）
- [`paper-en-draft.md`](paper-en-draft.md) 与 [`paper-en-draft.docx`](paper-en-draft.docx) — 由 **`deepseek-v4.1-flash-1214`** 分章独立撰写的纯英文未审草稿（零中文混杂）
- [`model-benchmark-20261225.json`](model-benchmark-20261225.json) — 脱敏后的百炼 4 模型实测指标与 13 次范例调用账目（不含任何 API 密钥）

## 百炼 4 模型实测（真实 1845/1888 第 3 条德文原句）

| 模型 ID | 协议 | 结果 | 引文标记保留 | 输入 / 输出 tokens | 耗时 | 备注 |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `deepseek-v4.1-flash-1214` | Chat SSE | 通过 | `2 / 2` | `406 / 624` | `9.6 s` | 响应最快 |
| `qwen3.8-flash` | Chat SSE | 通过 | `2 / 2` | `451 / 2136` | `25.9 s` | `2048` 上限下即完整通过 |
| `glm-5.4` | Chat SSE | 通过 | `2 / 2` | `385 / 1712` | `29.4 s` | 担任跨模型独立审稿人 |
| `kimi-k3.1-pro` | Chat SSE | 通过 | `2 / 2` | `476 / 2208` | `47.8 s` | `2048` 下因思考耗尽截断；`providers.py` 提至 `8192` 后通过 |

## 诚实边界说明

- 范例工作区中的 6 条 `SupportAssessment/1` 记录全部保持为 **`proposed`（待独立人工复核）**，未伪造任何人工确认。
- 英文草稿仅清理了两处模型误带入的中文括注（替换为德文原词 `umwälzende Praxis`），未增删或篡改任何引文与脚注。
- 正式学术发表前仍需核对 MEGA² 校勘装置、恩格斯书信与具名人工同行评审。
