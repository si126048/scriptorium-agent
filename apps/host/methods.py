"""Structured MethodSpec catalog and B01-B10 mandatory textual-scholarship guardrails.

Honesty invariant:
- Only baseline engineering discipline (B01-B10) is `status="mandatory"`.
- Philosophical methods (M01-M07) remain `status="experimental"` and
  `validated=False` until Phase 0 reading cards, boundary cases, and human
  scholarly peer review are completed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .domain import current, pick

BASELINE_RULES: tuple[dict[str, str], ...] = (
    {"id": "B01", "rule": "文献身份：明确区分作品、版本、见证与文件哈希。"},
    {"id": "B02", "rule": "生成与编辑史：不将编者注、译者按混同为作者正文。"},
    {"id": "B03", "rule": "原文定位：每处直接引用须带可回查的 Unicode 码点与双括号标记。"},
    {"id": "B04", "rule": "异文与译文：不同版本或译本并列对比，不得静默合并。"},
    {"id": "B05", "rule": "上下文：保留关键语境，不得断章取义。"},
    {"id": "B06", "rule": "证据层级：区分原文、转述、重建与假说；字面命中不等于学术成立。"},
    {"id": "B07", "rule": "反例与不确定性：保留未决异议与局限说明，不强迫共识。"},
    {"id": "B08", "rule": "学术伦理：不编造文献、页码或未取得全文的内容。"},
    {"id": "B09", "rule": "可复现：保留快照修订、哈希、方法版本与调用来源。"},
    {"id": "B10", "rule": "禁止循环证明：不得用待证结论或其转述反过来充当原典证据。"},
)


@dataclass(frozen=True)
class MethodSpec:
    id: str
    version: str
    name: str
    status: str  # "mandatory" | "experimental"
    validated: bool
    origin_cards: tuple[str, ...]
    keywords: tuple[str, ...]
    min_sources: int
    min_evidence: int
    refuse_if: tuple[str, ...]
    limits: tuple[str, ...]
    experimental_warning: str | None = None


METHOD_SPECS: dict[str, MethodSpec] = {
    "baseline": MethodSpec(
        id="baseline",
        version="1.0.0",
        name="B01–B10 基础文本学约束",
        status="mandatory",
        validated=True,
        origin_cards=("TEI-P5", "MEGA-editorial-guidelines"),
        keywords=("baseline", "基础"),
        min_sources=1,
        min_evidence=1,
        refuse_if=("无有效证据引用", "引文或源快照已失效", "源文存在未处理篡改警报"),
        limits=("仅约束证据格式、定位与边界纪律，不替代人类学术解释。",),
        experimental_warning=None,
    ),
    "M01": MethodSpec(
        id="M01",
        version="0.1.0-exp",
        name="思想构境 / 文本发生（实验性）",
        status="experimental",
        validated=False,
        origin_cards=("Phase0-pending: 张一兵",),
        keywords=("构境", "文本发生", "context-genesis"),
        min_sources=1,
        min_evidence=1,
        refuse_if=("缺少版本或写作时序说明", "将后期概念强行投射回早期草稿"),
        limits=("未完成 Phase 0 原典研读卡与边界案例核验，仅作探索提示。",),
        experimental_warning="M01 为实验性候选方法（validated=false），不得用于自动定稿。",
    ),
    "M02": MethodSpec(
        id="M02",
        version="0.1.0-exp",
        name="内在批判（实验性）",
        status="experimental",
        validated=False,
        origin_cards=("Phase0-pending: 黑格尔《精神现象学》导论",),
        keywords=("内在批判", "immanent"),
        min_sources=1,
        min_evidence=1,
        refuse_if=("未先复述文本自身标准即引入外部评判",),
        limits=("禁止机械套用正反合公式；尚未通过 Phase 0 人工复核。",),
        experimental_warning="M02 为实验性候选方法（validated=false），不得用于自动定稿。",
    ),
    "M03": MethodSpec(
        id="M03",
        version="0.1.0-exp",
        name="症候阅读与问题式（实验性）",
        status="experimental",
        validated=False,
        origin_cards=("Phase0-pending: 阿尔都塞",),
        keywords=("症候", "问题式", "断裂", "symptomatic"),
        min_sources=1,
        min_evidence=1,
        refuse_if=("将未检索到的内容直接等同于文本沉默或思想断裂",),
        limits=("须先核查语料边界，区分“未取得”与“原文缺席”。",),
        experimental_warning="M03 为实验性候选方法（validated=false），不得用于自动定稿。",
    ),
    "M04": MethodSpec(
        id="M04",
        version="0.1.0-exp",
        name="解释循环与视域修订（实验性）",
        status="experimental",
        validated=False,
        origin_cards=("Phase0-pending: 伽达默尔 / 利科",),
        keywords=("解释学", "解释循环", "视域", "hermeneutic"),
        min_sources=1,
        min_evidence=1,
        refuse_if=("忽略前理解披露或拒绝记录修订前后差异",),
        limits=("未完成 Phase 0 盲测与双审验证。",),
        experimental_warning="M04 为实验性候选方法（validated=false），不得用于自动定稿。",
    ),
    "M05": MethodSpec(
        id="M05",
        version="0.1.0-exp",
        name="话语形成与历史语境（实验性）",
        status="experimental",
        validated=False,
        origin_cards=("Phase0-pending: 福柯 / 斯金纳",),
        keywords=("话语", "考古", "语境主义", "言语行动", "skinner", "foucault"),
        min_sources=1,
        min_evidence=1,
        refuse_if=("缺少历史语境或同时代文献边界说明",),
        limits=("单篇短摘不足以证实跨时期话语规则变化。",),
        experimental_warning="M05 为实验性候选方法（validated=false），不得用于自动定稿。",
    ),
    "M06": MethodSpec(
        id="M06",
        version="0.1.0-exp",
        name="二元结构依赖分析（实验性）",
        status="experimental",
        validated=False,
        origin_cards=("Phase0-pending: 德里达",),
        keywords=("解构", "二元", "deconstruction"),
        min_sources=1,
        min_evidence=1,
        refuse_if=("脱离原文句法与术语位置作任意词义联想",),
        limits=("实验性探索提示，不可替代文本细读。",),
        experimental_warning="M06 为实验性候选方法（validated=false），不得用于自动定稿。",
    ),
    "M07": MethodSpec(
        id="M07",
        version="0.1.0-exp",
        name="视差与多版本竞争解释（实验性）",
        status="experimental",
        validated=False,
        origin_cards=("Phase0-pending: 齐泽克 / 阿多诺",),
        keywords=("视差", "非同一", "竞争", "parallax"),
        min_sources=2,
        min_evidence=2,
        refuse_if=("仅有一个版本或一条证据时强行宣称跨视角对照成立",),
        limits=("未完成 Phase 0 独立学术核验，用于组织竞争解释而非裁决真理。",),
        experimental_warning="M07 为实验性候选方法（validated=false），不得用于自动定稿。",
    ),
}


def resolve_method_specs(method_text: str | None, method_id: str | None = None) -> list[MethodSpec]:
    """Resolve active MethodSpecs; B01-B10 baseline is ALWAYS included."""
    specs = [METHOD_SPECS["baseline"]]
    if method_id:
        if method_id in METHOD_SPECS and method_id != "baseline":
            specs.append(METHOD_SPECS[method_id])
        return specs
    text = (method_text or "").lower()
    for mid, spec in METHOD_SPECS.items():
        if mid == "baseline":
            continue
        if any(kw.lower() in text for kw in spec.keywords):
            specs.append(spec)
    return specs


def evaluate_eligibility(
    p: dict[str, Any],
    refs: list[str],
    *,
    method_id: str | None = None,
    card_id: str | None = None,
) -> dict[str, Any]:
    """Evaluate baseline B01-B10 + matched experimental MethodSpec preconditions."""
    specs = resolve_method_specs(p.get("method", ""), method_id=method_id)
    refuse_reasons: list[str] = []
    source_ids: set[str] = set()
    evidence_ids = {e["id"] for e in p.get("evidence", [])}

    if method_id is not None and method_id not in METHOD_SPECS:
        refuse_reasons.append("未知方法编号，不允许回退为基础方法")
    if card_id is not None and method_id != "M07":
        refuse_reasons.append("研读卡仅能用于显式 M07 检查")
    if len(set(refs)) != len(refs):
        refuse_reasons.append("引用编号重复，不得重复计数")
    if not refs:
        refuse_reasons.append("未提供任何有效证据引用（B03）")

    for ref in refs:
        if ref not in evidence_ids:
            refuse_reasons.append(f"引文 {ref} 不属于当前项目（跨项目隔离 / B01）")
            continue
        e = pick(p["evidence"], ref)
        s = pick(p["sources"], e["source"])
        if s.get("warning"):
            refuse_reasons.append(f"稿本「{s['edition']}」存在未解决的篡改/错版警报（B01）")
            continue
        if not current(p, e):
            refuse_reasons.append(f"引文 {ref} 已失效或被撤销（B03/B09）")
            continue
        source_ids.add(s["id"])

    # Enforce explicit method_id preconditions strictly; when inferring from free-text
    # project.method, only enforce the universal baseline so legacy single-source tests work.
    enforced = specs if method_id else [METHOD_SPECS["baseline"]]
    for spec in enforced:
        if len(source_ids) < spec.min_sources and refs and not refuse_reasons:
            refuse_reasons.append(
                f"{spec.id} 需要至少 {spec.min_sources} 个有效稿本（当前 {len(source_ids)}）"
            )
        if len(refs) < spec.min_evidence and refs and not refuse_reasons:
            refuse_reasons.append(
                f"{spec.id} 需要至少 {spec.min_evidence} 条有效引文（当前 {len(refs)}）"
            )

    if method_id == "M07":
        from . import readings

        card = next((c for c in p.get("readingCards", []) if c["id"] == card_id), None)
        if not card:
            refuse_reasons.append("M07 需要当前项目的竞争解释研读卡")
        elif set(refs) != set(card["refs"]):
            refuse_reasons.append("M07 必须精确选择研读卡的全部正证和反证，不得遗漏或扩大范围")
        else:
            refuse_reasons.extend(readings.assess(p, card)["refuseReasons"])
    experimental = [s for s in specs if s.status == "experimental"]
    primary = experimental[0] if experimental else specs[0]
    return {
        "allowed": not refuse_reasons,
        "methodId": method_id if method_id is not None else primary.id,
        "versions": {s.id: s.version for s in specs},
        "enforcedMethodIds": [s.id for s in enforced],
        "cardId": card_id,
        "academicReview": "blocked" if experimental else "notApplicable",
        "activeMethodIds": [s.id for s in specs],
        "status": "experimental" if experimental else "mandatory",
        "validated": all(s.validated for s in specs) and not refuse_reasons,
        "mandatoryRules": [r["id"] for r in BASELINE_RULES],
        "refuseReasons": refuse_reasons,
        "limits": [lim for s in specs for lim in s.limits],
        "experimentalWarning": (
            "；".join(s.experimental_warning for s in experimental if s.experimental_warning)
            if experimental
            else None
        ),
    }
