from __future__ import annotations

from src.models.report import FinalReport, GroundingStats


def format_output(state: dict) -> dict:
    draft = state.get("draft_report")
    if not draft:
        return {"errors": ["format_output: no report to format"]}

    degradation = state.get("degradation_mode", "normal")
    if degradation == "limited":
        confidence = "limited"
    elif degradation == "safe_abort":
        confidence = "low"
    else:
        confidence = "high"

    grounding = GroundingStats(
        total_claims=len(draft.claims),
        grounded=0,
        partial=0,
        ungrounded=len(draft.claims),
        abstained=0,
        tier_a_ratio=0.0,
        tier_b_ratio=0.0,
    )

    final = FinalReport(
        sections=dict(draft.sections),
        claims=list(draft.claims),
        citations=list(draft.citations),
        grounding_stats=grounding,
        report_confidence=confidence,
    )
    return {"final_report": final}
