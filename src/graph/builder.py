from __future__ import annotations

from langgraph.graph import END, StateGraph

from src.graph.nodes.apply_policy import apply_policy
from src.graph.nodes.draft_report import draft_report
from src.graph.nodes.extract_document_text import extract_document_text
from src.graph.nodes.format_output import format_output
from src.graph.nodes.ingest_source import ingest_source
from src.graph.nodes.input_parse import input_parse
from src.graph.nodes.normalize_metadata import normalize_metadata
from src.graph.nodes.repair_report import repair_report
from src.graph.nodes.resolve_citations import resolve_citations
from src.graph.nodes.retrieve_evidence import retrieve_evidence
from src.graph.nodes.verify_claims import verify_claims
from src.graph.state import AgentState


def _should_abort(state: dict) -> str:
    if state.get("degradation_mode") == "safe_abort":
        return "format_output"
    return "continue"


def build_report_graph():
    g = StateGraph(AgentState)

    g.add_node("input_parse", input_parse)
    g.add_node("ingest_source", ingest_source)
    g.add_node("extract_document_text", extract_document_text)
    g.add_node("normalize_metadata", normalize_metadata)
    g.add_node("retrieve_evidence", retrieve_evidence)
    g.add_node("draft_report", draft_report)
    g.add_node("repair_report", repair_report)
    g.add_node("resolve_citations", resolve_citations)
    g.add_node("verify_claims", verify_claims)
    g.add_node("apply_policy", apply_policy)
    g.add_node("format_output", format_output)

    g.set_entry_point("input_parse")
    g.add_edge("input_parse", "ingest_source")
    g.add_edge("ingest_source", "extract_document_text")
    g.add_edge("extract_document_text", "normalize_metadata")

    g.add_conditional_edges(
        "normalize_metadata",
        _should_abort,
        {"continue": "retrieve_evidence", "format_output": "format_output"},
    )
    g.add_edge("retrieve_evidence", "draft_report")
    g.add_edge("draft_report", "repair_report")
    g.add_edge("repair_report", "resolve_citations")
    g.add_edge("resolve_citations", "verify_claims")
    g.add_edge("verify_claims", "apply_policy")
    g.add_edge("apply_policy", "format_output")
    g.add_edge("format_output", END)

    return g.compile()
