"""Temporary engineering fixtures only. Never treat these records as human scholarship."""


def exercise_support_gate(client, snap):
    for claim in snap["claims"]:
        for ref in claim["evidenceIds"]:
            snap = client.call(
                "supportPropose",
                project_id=snap["run"]["id"],
                expected=snap["run"]["revision"],
                data={
                    "claim": claim["id"],
                    "evidence": ref,
                    "relation": "supports",
                    "claimType": "hypothesis",
                    "assessor": "TEST fixture",
                    "rationale": "Synthetic relation to exercise the release gate only.",
                },
            )
            row = next(
                x
                for x in snap["work"]["support"]["items"]
                if x["claim"] == claim["id"] and x["evidence"] == ref
            )
            snap = client.call(
                "supportReview",
                project_id=snap["run"]["id"],
                expected=snap["run"]["revision"],
                data={
                    "id": row["id"],
                    "reviewer": "TEST simulation",
                    "decision": "confirmed",
                    "note": "Synthetic review state, not human confirmation or academic acceptance.",
                },
            )
    return snap
