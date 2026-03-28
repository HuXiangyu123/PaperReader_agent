from __future__ import annotations

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from src.api.app import app
from src.api.routes.tasks import clear_tasks_store


@pytest.fixture(autouse=True)
def clean_store():
    clear_tasks_store()
    yield
    clear_tasks_store()


client = TestClient(app)


def test_list_tasks_empty():
    resp = client.get("/tasks")
    assert resp.status_code == 200
    assert resp.json() == []


def test_create_task():
    with patch("src.api.routes.tasks._run_graph"):
        resp = client.post("/tasks", json={"input_type": "arxiv", "input_value": "1706.03762"})
    assert resp.status_code == 200
    data = resp.json()
    assert "task_id" in data
    assert data["status"] == "pending"


def test_get_task():
    with patch("src.api.routes.tasks._run_graph"):
        resp = client.post("/tasks", json={"input_value": "1706.03762"})
    task_id = resp.json()["task_id"]

    resp = client.get(f"/tasks/{task_id}")
    assert resp.status_code == 200
    assert resp.json()["task_id"] == task_id


def test_get_task_not_found():
    resp = client.get("/tasks/nonexistent")
    assert resp.status_code == 404


def test_list_tasks_after_create():
    with patch("src.api.routes.tasks._run_graph"):
        client.post("/tasks", json={"input_value": "1706.03762"})
        client.post("/tasks", json={"input_value": "1810.04805"})

    resp = client.get("/tasks")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_existing_report_endpoint_still_works():
    """Verify backward compatibility of the old /report endpoint."""
    with patch("src.api.app._build_react_agent"), \
         patch("src.api.app.generate_literature_report", return_value="## Title\n\nTest report"):
        resp = client.post("/report", json={"arxiv_url_or_id": "1706.03762"})
    assert resp.status_code == 200
    assert "report" in resp.json()
