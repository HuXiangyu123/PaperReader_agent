from src.graph.nodes.format_output import format_output
from src.models.report import (
    Claim,
    Citation,
    ClaimSupport,
    DraftReport,
    VerifiedReport,
)


def test_format_output_no_report():
    result = format_output({})
    assert "errors" in result


def test_format_output_basic():
    report = DraftReport(
        sections={"标题": "Test", "核心贡献": "Something new"},
        claims=[Claim(id="c1", text="a claim", citation_labels=["[1]"])],
        citations=[Citation(label="[1]", url="https://example.com", reason="src")],
    )
    result = format_output({"draft_report": report})
    assert "final_report" in result
    final = result["final_report"]
    assert final.sections["标题"] == "Test"
    assert final.report_confidence == "high"
    assert final.grounding_stats.total_claims == 1


def test_format_output_limited():
    report = DraftReport(sections={"标题": "T"}, claims=[], citations=[])
    result = format_output({"draft_report": report, "degradation_mode": "limited"})
    assert result["final_report"].report_confidence == "limited"


def test_format_output_safe_abort():
    report = DraftReport(sections={"标题": "T"}, claims=[], citations=[])
    result = format_output({"draft_report": report, "degradation_mode": "safe_abort"})
    assert result["final_report"].report_confidence == "low"


def test_format_from_verified_report():
    claims = [
        Claim(
            id="c1",
            text="claim 1",
            citation_labels=["[1]"],
            overall_status="grounded",
            supports=[
                ClaimSupport(
                    claim_id="c1",
                    citation_label="[1]",
                    support_status="supported",
                )
            ],
        ),
        Claim(
            id="c2",
            text="claim 2",
            citation_labels=["[2]"],
            overall_status="ungrounded",
        ),
    ]
    citations = [
        Citation(
            label="[1]",
            url="https://arxiv.org/abs/1",
            reason="r",
            source_tier="A",
            reachable=True,
        ),
        Citation(
            label="[2]",
            url="https://github.com/x",
            reason="r",
            source_tier="B",
            reachable=True,
        ),
    ]
    verified = VerifiedReport(
        sections={"标题": "Test"}, claims=claims, citations=citations
    )

    result = format_output({"verified_report": verified})

    final = result["final_report"]
    assert final.grounding_stats.total_claims == 2
    assert final.grounding_stats.grounded == 1
    assert final.grounding_stats.ungrounded == 1
    assert final.grounding_stats.tier_a_ratio == 0.5
    assert final.grounding_stats.tier_b_ratio == 0.5


def test_format_prefers_verified_over_draft():
    draft = DraftReport(sections={"标题": "Draft"}, claims=[], citations=[])
    verified = VerifiedReport(sections={"标题": "Verified"}, claims=[], citations=[])

    result = format_output({"draft_report": draft, "verified_report": verified})
    assert result["final_report"].sections["标题"] == "Verified"
