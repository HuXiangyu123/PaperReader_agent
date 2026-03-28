"""End-to-end test: POST /tasks -> poll until complete -> verify report."""
from __future__ import annotations

import json
import time
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from src.api.app import app
from src.api.routes.tasks import clear_tasks_store


def _mock_graph_execution():
    """Create mocks for all external dependencies in the graph pipeline."""
    mock_entry = MagicMock()
    mock_entry.title = "Attention Is All You Need"
    mock_entry.summary = "We propose a new simple network architecture"
    mock_entry.published = "2017-06-12"
    author = MagicMock()
    author.name = "Vaswani"
    mock_entry.authors = [author]
    link = MagicMock()
    link.type = "application/pdf"
    link.href = "http://arxiv.org/pdf/1706.03762v7"
    mock_entry.links = [link]
    mock_feed = MagicMock()
    mock_feed.entries = [mock_entry]

    draft_json = json.dumps(
        {
            "sections": {
                "标题": "Attention Is All You Need",
                "核心贡献": "Transformer architecture",
                "方法概述": "Self-attention mechanism",
                "关键实验": "BLEU improvements",
                "局限性": "Compute cost",
            },
            "claims": [
                {"id": "c1", "text": "achieves SOTA", "citation_labels": ["[1]"]}
            ],
            "citations": [
                {
                    "label": "[1]",
                    "url": "https://arxiv.org/abs/1706.03762",
                    "reason": "paper",
                }
            ],
        }
    )
    mock_llm_resp = MagicMock()
    mock_llm_resp.content = draft_json
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = mock_llm_resp

    mock_resp = MagicMock()
    mock_resp.content = b"%PDF-fake"
    mock_resp.raise_for_status = MagicMock()
    mock_http_client = MagicMock()
    mock_http_client.get.return_value = mock_resp
    mock_http_client.__enter__ = MagicMock(return_value=mock_http_client)
    mock_http_client.__exit__ = MagicMock(return_value=False)

    # Settings and build_deepseek_chat are late-bound imports inside function
    # bodies (draft_report, repair_report, verify_claims), so we must patch
    # them at the *source* module rather than the node module.
    return {
        "feedparser": patch(
            "src.graph.nodes.ingest_source.feedparser.parse",
            return_value=mock_feed,
        ),
        "httpx_client": patch(
            "src.graph.nodes.extract_document_text.httpx.Client",
            return_value=mock_http_client,
        ),
        "pdf_extract": patch(
            "src.graph.nodes.extract_document_text.extract_text_from_pdf_bytes",
            return_value="Full paper text about transformers and self-attention",
        ),
        "settings": patch("src.agent.settings.Settings"),
        "llm": patch(
            "src.agent.llm.build_deepseek_chat", return_value=mock_llm
        ),
        "reachability": patch(
            "src.graph.nodes.resolve_citations.check_url_reachable_sync",
            return_value=True,
        ),
        "fetch_content": patch(
            "src.graph.nodes.resolve_citations._fetch_content_snippet",
            return_value="content",
        ),
    }


def test_e2e_arxiv_report():
    """Full pipeline: POST /tasks -> poll -> verify report markdown."""
    clear_tasks_store()
    mocks = _mock_graph_execution()

    started = []
    for m in mocks.values():
        started.append(m.start())

    try:
        # Context manager keeps the event loop alive so the background
        # asyncio.create_task inside create_task() can actually run.
        with TestClient(app) as c:
            resp = c.post(
                "/tasks",
                json={"input_type": "arxiv", "input_value": "1706.03762"},
            )
            assert resp.status_code == 200
            task_id = resp.json()["task_id"]

            status = "pending"
            for _ in range(60):
                resp = c.get(f"/tasks/{task_id}")
                status = resp.json()["status"]
                if status in ("completed", "failed"):
                    break
                time.sleep(0.5)

            assert status == "completed", (
                f"Task ended with status: {status}, "
                f"error: {resp.json().get('error')}"
            )
            result = resp.json()
            assert result["result_markdown"] is not None
            assert len(result["result_markdown"]) > 50
    finally:
        for m in mocks.values():
            m.stop()
        clear_tasks_store()


def test_e2e_invalid_input():
    """Invalid arXiv ID should fail or complete gracefully."""
    clear_tasks_store()

    try:
        with TestClient(app) as c:
            resp = c.post(
                "/tasks",
                json={"input_type": "arxiv", "input_value": "invalid_not_an_id"},
            )
            assert resp.status_code == 200
            task_id = resp.json()["task_id"]

            status = "pending"
            for _ in range(30):
                resp = c.get(f"/tasks/{task_id}")
                status = resp.json()["status"]
                if status in ("completed", "failed"):
                    break
                time.sleep(0.5)

            assert status in ("completed", "failed")
    finally:
        clear_tasks_store()
