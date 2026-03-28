from src.graph.nodes.format_output import format_output
from src.models.report import Claim, Citation, DraftReport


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
