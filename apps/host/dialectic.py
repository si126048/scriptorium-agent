"""Structured 11-action scholarly debate protocol and research branches (P2-D01).

Discipline invariants (Whitepaper §10):
- Bounded object-level actions instead of open-ended chat.
- Every challenge, revision diff, and unresolved divergence stays auditable.
- Same-model / same-author agreement without new evidence sets `independentWarning`.
- Branches require explicit premise/scope; synthesis refuses unresolved challenges
  unless `preserveDivergence=True` is explicitly passed.
"""

from __future__ import annotations

from time import time
from typing import Any

from . import domain as dom

ACTIONS: tuple[str, ...] = (
    "propose",
    "support",
    "challenge",
    "clarify",
    "request_evidence",
    "revise",
    "concede",
    "distinguish",
    "defer",
    "branch",
    "synthesize",
)
MAX_BRANCHES = 4
MAX_ROUNDS = 12
STALL_WINDOW = 3


def _validated_refs(p: dict[str, Any], raw_refs: Any) -> list[str]:
    refs = list(dict.fromkeys(raw_refs or []))
    for ref in refs:
        ev = dom.pick(p["evidence"], ref)
        dom.require(dom.current(p, ev), f"引文 {ref} 已失效或不可用")
    return refs


def _active_branches(p: dict[str, Any]) -> list[dict[str, Any]]:
    return [b for b in p.get("branches", []) if b.get("status") == "active"]


def _open_challenges(p: dict[str, Any], *, claim_id: str | None = None) -> list[dict[str, Any]]:
    events = p.get("debateEvents", [])
    responded = {
        e.get("challengeId")
        for e in events
        if e.get("action") in ("concede", "distinguish", "clarify", "revise")
        and e.get("challengeId")
    }
    out = []
    for e in events:
        if (
            e.get("action") == "challenge"
            and e.get("id") not in responded
            and (claim_id is None or e.get("claimId") == claim_id)
        ):
            out.append(e)
    return out


def record_action(p: dict[str, Any], d: dict[str, Any]) -> dict[str, Any]:
    """Validate and apply one structured debate action to project state `p`."""
    action = d.get("action")
    dom.require(action in ACTIONS, "不支持的研讨动作")
    actor = dom.field(d, "actor", 80)
    via = dom.field(d, "via", 120)
    text = dom.field(d, "text", 2000)
    refs = _validated_refs(p, d.get("refs"))
    branch_id = d.get("branchId")
    if branch_id:
        dom.pick(p.get("branches", []), branch_id)

    claim_id = d.get("claimId")
    challenge_id = d.get("challengeId")
    diff: dict[str, Any] | None = None
    independent_warning = False
    new_evidence = False
    target_claim: dict[str, Any] | None = None

    prior_refs = {r for e in p.get("debateEvents", []) for r in e.get("refs", [])}
    if any(r not in prior_refs for r in refs):
        new_evidence = True

    if action == "propose":
        dom.require(bool(refs), "propose 动作必须附带有效证据")
        claim = {
            "id": dom.uid(),
            "text": text,
            "refs": refs,
            "state": "pending",
            "objection": "",
            "reply": "",
            "author": f"{actor} ({via})",
        }
        if branch_id:
            claim["branchId"] = branch_id
        p["claims"].append(claim)
        claim_id = claim["id"]
        new_evidence = True
    elif action == "branch":
        dom.require(
            len(_active_branches(p)) < MAX_BRANCHES,
            f"活跃研究分支已达上限（{MAX_BRANCHES}）",
        )
        premise = dom.field(d, "premise", 400)
        scope = dom.field(d, "scope", 400)
        dom.require(bool(refs), "创建研究分支必须绑定有效证据")
        branch = {
            "id": dom.uid(),
            "parent": d.get("parentBranchId") or branch_id,
            "premise": premise,
            "scope": scope,
            "refs": refs,
            "status": "active",
            "budgetMicros": int(d.get("budgetMicros", 0)),
            "createdRev": p["rev"],
            "author": actor,
        }
        p.setdefault("branches", []).append(branch)
        branch_id = branch["id"]
    elif action == "synthesize":
        source_ids = list(dict.fromkeys(d.get("sourceBranches") or []))
        dom.require(len(source_ids) >= 2, "synthesize 至少需要两个活跃分支")
        branches = [dom.pick(p.get("branches", []), bid) for bid in source_ids]
        dom.require(
            all(b.get("status") == "active" for b in branches),
            "参与综合的分支必须处于活跃状态",
        )
        reconcile_note = dom.field(d, "reconcileNote", 1200)
        needed_refs = {r for b in branches for r in b.get("refs", [])}
        dom.require(needed_refs <= set(refs), "synthesize 必须涵盖参与分支的全部有效证据")
        branch_claims = {
            c["id"] for c in p["claims"] if c.get("branchId") in set(source_ids)
        }
        unresolved = [
            c for c in _open_challenges(p) if c.get("claimId") in branch_claims
        ]
        preserve = bool(d.get("preserveDivergence"))
        dom.require(
            not unresolved or preserve,
            "分支存在未决异议，请先回应或显式勾选 preserveDivergence 保留分歧",
        )
        for b in branches:
            b["status"] = "synthesized"
            b["reconcileNote"] = reconcile_note
        if preserve and unresolved:
            p.setdefault("divergences", []).append(
                {
                    "id": dom.uid(),
                    "kind": "synthesis_preserved",
                    "branches": source_ids,
                    "challengeIds": [c["id"] for c in unresolved],
                    "note": reconcile_note,
                    "revision": p["rev"],
                }
            )
    else:
        dom.require(bool(claim_id), f"{action} 动作必须指定 claimId")
        target_claim = dom.pick(p["claims"], claim_id)
        if action == "challenge":
            if target_claim["state"] != "stale":
                target_claim["state"] = "disputed"
                target_claim["objection"] = text[:1200]
        elif action == "support":
            claim_author = str(target_claim.get("author", ""))
            added_new_ref = bool(set(refs) - set(target_claim.get("refs", [])))
            if (via in claim_author or actor in claim_author) and not added_new_ref:
                independent_warning = True
            new_evidence = added_new_ref or new_evidence
        elif action == "defer":
            p.setdefault("divergences", []).append(
                {
                    "id": dom.uid(),
                    "kind": "deferred",
                    "claimId": claim_id,
                    "branchId": branch_id,
                    "note": text,
                    "actor": actor,
                    "via": via,
                    "revision": p["rev"],
                    "time": int(time()),
                }
            )
        elif action == "revise":
            reason = str(d.get("reason") or text)[:600]
            old_text = target_claim["text"]
            diff = {
                "before": old_text,
                "after": text,
                "reason": reason,
                "actor": actor,
                "revision": p["rev"],
            }
            target_claim["text"] = text
            target_claim.setdefault("history", []).append(diff)
            if refs:
                target_claim["refs"] = list(dict.fromkeys([*target_claim["refs"], *refs]))
            if target_claim["state"] != "stale":
                target_claim["state"] = "pending"
            dom.invalidate(p)
        elif action in ("concede", "distinguish", "clarify"):
            if challenge_id:
                dom.pick(_open_challenges(p, claim_id=claim_id), challenge_id)
            target_claim["reply"] = text[:1200]
            remaining_open = [
                c for c in _open_challenges(p, claim_id=claim_id) if c["id"] != challenge_id
            ]
            if not remaining_open and target_claim["state"] == "disputed":
                target_claim["state"] = "pending"
            if action == "concede" and d.get("withdrawClaim"):
                target_claim["state"] = "rejected"
                dom.invalidate(p)

    event: dict[str, Any] = {
        "id": dom.uid(),
        "action": action,
        "actor": actor,
        "via": via,
        "claimId": claim_id,
        "branchId": branch_id,
        "challengeId": challenge_id,
        "refs": refs,
        "text": text,
        "newEvidence": new_evidence,
        "independentWarning": independent_warning,
        "diff": diff,
        "revision": p["rev"],
        "time": int(time()),
    }
    p.setdefault("debateEvents", []).append(event)
    return event


def status(p: dict[str, Any]) -> dict[str, Any]:
    """Summarize structured debate progress, open challenges, and stop criteria."""
    events = p.get("debateEvents", [])
    rounds = len(events)
    open_ch = _open_challenges(p)
    divergences = p.get("divergences", [])
    active_br = _active_branches(p)

    tail = events[-STALL_WINDOW:] if len(events) >= STALL_WINDOW else []
    stalled = bool(
        tail
        and all(
            not e.get("newEvidence") and e.get("action") not in ("challenge", "revise", "propose")
            for e in tail
        )
    )
    budget = int(p.get("budget") or 0)
    calls = p.get("calls", [])
    spent = sum(c["cost"] for c in calls if isinstance(c.get("cost"), int))
    budget_exhausted = budget > 0 and spent >= budget

    stop_reason: str | None = None
    if rounds >= MAX_ROUNDS:
        stop_reason = "max_rounds"
    elif budget_exhausted:
        stop_reason = "budget_exhausted"
    elif stalled:
        stop_reason = "no_increment"

    return {
        "totalEvents": rounds,
        "rounds": rounds,
        "maxRounds": MAX_ROUNDS,
        "openChallenges": len(open_ch),
        "openChallengeIds": [c["id"] for c in open_ch],
        "unresolvedDivergences": len(divergences),
        "activeBranches": len(active_br),
        "maxBranches": MAX_BRANCHES,
        "stalled": stalled,
        "budgetExhausted": budget_exhausted,
        "canContinue": stop_reason is None,
        "stopReason": stop_reason,
    }
