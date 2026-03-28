from __future__ import annotations

from src.models.report import FinalReport, GroundingStats


def _compute_grounding_stats(claims, citations) -> GroundingStats:
    total = len(claims)
    if total == 0:
        return GroundingStats(
            total_claims=0,
            grounded=0,
            partial=0,
            ungrounded=0,
            abstained=0,
            tier_a_ratio=0.0,
            tier_b_ratio=0.0,
        )

    grounded = sum(1 for c in claims if c.overall_status == "grounded")
    partial = sum(1 for c in claims if c.overall_status == "partial")
    ungrounded = sum(1 for c in claims if c.overall_status == "ungrounded")
    abstained = sum(1 for c in claims if c.overall_status == "abstained")

    total_cits = len(citations) or 1
    tier_a = sum(1 for c in citations if getattr(c, "source_tier", None) == "A")
    tier_b = sum(1 for c in citations if getattr(c, "source_tier", None) == "B")

    return GroundingStats(
        total_claims=total,
        grounded=grounded,
        partial=partial,
        ungrounded=ungrounded,
        abstained=abstained,
        tier_a_ratio=tier_a / total_cits,
        tier_b_ratio=tier_b / total_cits,
    )


def format_output(state: dict) -> dict:
    verified = state.get("verified_report")
    draft = state.get("draft_report")

    source = verified or draft
    if not source:
        return {"errors": ["format_output: no report to format"]}

    degradation = state.get("degradation_mode", "normal")
    if degradation == "limited":
        confidence = "limited"
    elif degradation == "safe_abort":
        confidence = "low"
    else:
        confidence = "high"

    grounding = _compute_grounding_stats(source.claims, source.citations)

    final = FinalReport(
        sections=dict(source.sections),
        claims=list(source.claims),
        citations=list(source.citations),
        grounding_stats=grounding,
        report_confidence=confidence,
    )
    return {"final_report": final}
