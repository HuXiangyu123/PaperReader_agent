from __future__ import annotations

import urllib.parse

import feedparser


def ingest_source(state: dict) -> dict:
    source_type = state.get("source_type")

    if source_type == "pdf":
        return {"source_manifest": {"origin": "pdf"}}

    arxiv_id = state.get("arxiv_id")
    if not arxiv_id:
        return {"errors": ["ingest_source: missing arxiv_id"]}

    base_url = "http://export.arxiv.org/api/query"
    params = {"search_query": f"id:{arxiv_id}", "start": 0, "max_results": 1}
    api_url = f"{base_url}?{urllib.parse.urlencode(params)}"

    try:
        feed = feedparser.parse(api_url)
        if not feed.entries:
            return {"errors": [f"ingest_source: no arXiv entry for {arxiv_id}"]}
        entry = feed.entries[0]
        title = entry.title.replace("\n", " ").strip()
        abstract = entry.summary.replace("\n", " ").strip()
        authors = [a.name for a in entry.authors]
        published = getattr(entry, "published", None)
        pdf_url = None
        for link in getattr(entry, "links", []):
            if getattr(link, "type", "") == "application/pdf" or getattr(link, "title", "") == "pdf":
                pdf_url = link.href
                break
        return {
            "source_manifest": {
                "origin": "arxiv",
                "arxiv_id": arxiv_id,
                "title": title,
                "authors": authors,
                "abstract": abstract,
                "published": published,
                "pdf_url": pdf_url,
            }
        }
    except Exception as e:
        return {"errors": [f"ingest_source: {e}"]}
