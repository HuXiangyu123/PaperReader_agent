"""Domain models for the literature report agent."""

from src.models.paper import (
    EvidenceBundle,
    NormalizedDocument,
    PaperMetadata,
    RagResult,
    WebResult,
)
from src.models.report import (
    Citation,
    Claim,
    ClaimSupport,
    DraftReport,
    FinalReport,
    GroundingStats,
    ResolvedReport,
    VerifiedReport,
)
from src.models.task import TaskStatus

__all__ = [
    "Citation",
    "Claim",
    "ClaimSupport",
    "DraftReport",
    "EvidenceBundle",
    "FinalReport",
    "GroundingStats",
    "NormalizedDocument",
    "PaperMetadata",
    "RagResult",
    "ResolvedReport",
    "TaskStatus",
    "VerifiedReport",
    "WebResult",
]
