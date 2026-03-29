from __future__ import annotations

from pydantic import BaseModel


class PaperMetadata(BaseModel):
    title: str
    authors: list[str]
    abstract: str
    pdf_url: str | None = None
    published: str | None = None


class RagResult(BaseModel):
    text: str
    doc_id: str
    score: float


class WebResult(BaseModel):
    url: str
    text: str
    status_code: int


class EvidenceBundle(BaseModel):
    rag_results: list[RagResult]
    web_results: list[WebResult]


class NormalizedDocument(BaseModel):
    metadata: PaperMetadata
    document_text: str
    document_sections: dict[str, str]
    source_manifest: dict
