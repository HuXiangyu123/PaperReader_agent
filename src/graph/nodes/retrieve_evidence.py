from __future__ import annotations

from src.models.paper import EvidenceBundle, RagResult, WebResult


def retrieve_evidence(state: dict) -> dict:
    doc = state.get("normalized_doc")
    if not doc:
        return {"errors": ["retrieve_evidence: no normalized_doc"]}

    query = doc.metadata.abstract or doc.document_text[:2000]
    rag_results: list[RagResult] = []
    web_results: list[WebResult] = []
    warnings: list[str] = []

    try:
        from src.tools.rag_search import rag_search

        raw = rag_search.invoke(query)
        if not raw.startswith("Error") and not raw.startswith("No relevant"):
            for i, chunk in enumerate(raw.split("\n---\n")):
                rag_results.append(
                    RagResult(text=chunk.strip(), doc_id=f"rag-{i}", score=1.0 - i * 0.1)
                )
    except Exception as e:
        warnings.append(f"retrieve_evidence: RAG search failed: {e}")

    try:
        from src.tools.web_fetch import fetch_webpage_text

        title = doc.metadata.title
        if title and title != "Unknown" and title != "Untitled":
            search_url = f"https://scholar.google.com/scholar?q={title.replace(' ', '+')}"
            result = fetch_webpage_text.invoke({"url": search_url, "max_chars": 4000})
            if isinstance(result, dict):
                web_results.append(
                    WebResult(url=result["url"], text=result["text"], status_code=200)
                )
    except Exception as e:
        warnings.append(f"retrieve_evidence: web search failed: {e}")

    evidence = EvidenceBundle(rag_results=rag_results, web_results=web_results)
    result: dict = {"evidence": evidence}
    if warnings:
        result["warnings"] = warnings
    return result
