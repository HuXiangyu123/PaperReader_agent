from __future__ import annotations

import operator
from typing import Annotated, Literal, TypedDict

from pydantic import BaseModel, Field

from src.models.paper import EvidenceBundle, NormalizedDocument
from src.models.report import DraftReport, FinalReport, ResolvedReport, VerifiedReport


class NodeStatus(BaseModel):
    node: str
    status: Literal["pending", "running", "done", "limited", "failed", "skipped"]
    started_at: str | None = None
    ended_at: str | None = None
    duration_ms: int | None = None
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None
    tokens_delta: int = 0
    repair_triggered: bool = False


class AgentState(TypedDict):
    raw_input: str
    source_type: Literal["arxiv", "pdf"]
    arxiv_id: str | None
    pdf_text: str | None
    source_manifest: dict | None
    normalized_doc: NormalizedDocument | None
    evidence: EvidenceBundle | None
    draft_report: DraftReport | None
    resolved_report: ResolvedReport | None
    verified_report: VerifiedReport | None
    final_report: FinalReport | None
    tokens_used: Annotated[int, operator.add]
    warnings: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]
    degradation_mode: Literal["normal", "limited", "safe_abort"]
    node_statuses: dict[str, NodeStatus]
