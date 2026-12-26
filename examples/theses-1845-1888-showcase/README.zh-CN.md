[English](README.md) · **简体中文**

# 真实学术范例：《关于费尔巴哈的提纲》1845 / 1888 异文辨析

> **状态声明：** `AI_DRAFT_PENDING_HUMAN_REVIEW` —— 本目录展示的是 **2026-12-25** 在 Scriptorium Studio 真实运行时内，使用公版见证文本与阿里云百炼真实模型调用生成的 **AI 辅助未审草稿**。**不构成人工同行评审或已批准定稿。**

---

## 原典见证与许可声明

- **1845 年德文手稿（公版）**：*Thesen über Feuerbach (1845 Notizbuch-Fassung)* — Karl Marx（Marxists.org HTML，`sha256: e4f2b35b673e…`）
- **1888 年恩格斯刊本（公版）**：*Thesen über Feuerbach (1888 Engels-Ausgabe)* — Karl Marx, ed. Friedrich Engels（德文维基文库，`sha256: 1e9ccf682ddf…`）
- **2007 年英译本（参考见证）**：*Theses on Feuerbach* — Carl Manchester 译（[英文维基文库固定版本](https://en.wikisource.org/w/index.php?title=Theses_on_Feuerbach&oldid=14794076)标注为权利人释放至公版）

## 范例 A — Scriptorium 4.1 `textology_10k` 并发蜂群实跑（18,109 字）

由全新 3 阶段并发蜂群端到端生成（`deepseek-v4.1-flash-1214` 负责考古、词源、构境与 7 节并发深写，`glm-5.4` 负责跨模型独立反套话审稿），总耗时 **`300.1 秒`**：

- **文件**：[`textology-10k-zh.md`](textology-10k-zh.md) · [`textology-10k-zh.docx`](textology-10k-zh.docx) · [`textology-10k-report.json`](textology-10k-report.json)
- **实测篇幅**：**`18,109` 纯正文字**（原始草稿 `19,682` 字符），共 **7 个微距论证节**（每节 `2,144–3,125` 字）
- **引文与工具核验**：`strictOk: true`、**`0` 未知 ID**、**`0` 格式错误**、**`36` 次真实原典锚点引用**、**`28` 次原生工具调用**、**`5,346` 帧 SSE `token` 流**，`0` 重试、`0` 降级
- **自动联动产物**：`5` 证据锚点、`5` 主张、`9` 条 `SupportAssessment/1`（`proposed`）、`1` 张 M07 研读卡（`validated: false`）、`1` 张 `FigureIR/2` 论证关系图
- **研究亮点**：蜂群严格依据实际导入的 1845 德文见证文本，**主动纠偏了我们输入假说中的预设**——指出 `Selbstveränderung` 与 `revolutionäre Praxis` 在该 1845 稿本中已原样出现，1888 刊本真正的症候在于句法重排、修饰语压缩与显题化，而非从无到有的词项增补。
- **如实记录**：本次实跑中语词谱系员把全部 6 轮用在了查读原典上（`lexiconCount: 0`）；后续已更新系统提示引导尽早调用 `lexicon_register`。

## 范例 B — 百炼 4 模型实测与双语工作草稿

- [`paper-zh-draft.md`](paper-zh-draft.md) 与 [`paper-zh-draft.docx`](paper-zh-draft.docx) — 由 **`deepseek-v4.1-flash-1214`** 分章独立撰写的纯中文未审草稿
- [`paper-en-draft.md`](paper-en-draft.md) 与 [`paper-en-draft.docx`](paper-en-draft.docx) — 由 **`deepseek-v4.1-flash-1214`** 分章独立撰写的纯英文未审草稿（零中文混杂）
- [`model-benchmark-20261225.json`](model-benchmark-20261225.json) — 脱敏后的百炼 4 模型实测指标与 13 次范例调用账目（不含任何 API 密钥）

| 模型 ID | 协议 | 结果 | 引文标记保留 | 输入 / 输出 tokens | 耗时 | 备注 |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `deepseek-v4.1-flash-1214` | Chat SSE | 通过 | `2 / 2` | `406 / 624` | `9.6 s` | 两组范例主研与写作模型 |
| `qwen3.8-flash` | Chat SSE | 通过 | `2 / 2` | `451 / 2136` | `25.9 s` | `2048` 上限下即完整通过 |
| `glm-5.4` | Chat SSE | 通过 | `2 / 2` | `385 / 1712` | `29.4 s` | 跨模型独立审稿人 |
| `kimi-k3.1-pro` | Chat SSE | 通过 | `2 / 2` | `476 / 2208` | `47.8 s` | 暴露并修复 `providers.py` 的 `2048` 截断上限（现为 `8192`） |

## 诚实边界说明

- 范例工作区中所有 `SupportAssessment/1` 记录均保持 **`proposed`（待独立人工复核）**，未伪造任何人工确认。
- 所有 M07 研读卡保持 **`validated: false`**。
- 正式学术发表前仍需核对 MEGA² 校勘装置、恩格斯书信与具名人工同行评审。
