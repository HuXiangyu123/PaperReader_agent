from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from src.models.task import TaskRecord, TaskStatus

router = APIRouter(prefix="/tasks", tags=["tasks"])

_tasks: dict[str, TaskRecord] = {}


class CreateTaskRequest(BaseModel):
    input_type: str = Field(default="arxiv", description="'arxiv' or 'pdf'")
    input_value: str = Field(..., description="arXiv ID/URL or PDF text")


class CreateTaskResponse(BaseModel):
    task_id: str
    status: str


@router.post("", response_model=CreateTaskResponse)
async def create_task(req: CreateTaskRequest) -> CreateTaskResponse:
    task = TaskRecord(input_type=req.input_type, input_value=req.input_value)
    _tasks[task.task_id] = task

    asyncio.create_task(_run_graph(task.task_id))

    return CreateTaskResponse(task_id=task.task_id, status=task.status.value)


@router.get("")
async def list_tasks():
    return [
        {"task_id": t.task_id, "status": t.status.value, "created_at": t.created_at}
        for t in _tasks.values()
    ]


@router.get("/{task_id}")
async def get_task(task_id: str):
    task = _tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return {
        "task_id": task.task_id,
        "status": task.status.value,
        "created_at": task.created_at,
        "completed_at": task.completed_at,
        "result_markdown": task.result_markdown,
        "error": task.error,
    }


@router.get("/{task_id}/events")
async def task_events_sse(task_id: str):
    task = _tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    async def event_stream():
        last_idx = 0
        while True:
            while last_idx < len(task.node_events):
                event = task.node_events[last_idx]
                yield f"data: {json.dumps(event)}\n\n"
                last_idx += 1

            if task.status in (TaskStatus.COMPLETED, TaskStatus.FAILED):
                yield f"data: {json.dumps({'type': 'done', 'status': task.status.value})}\n\n"
                break

            await asyncio.sleep(0.3)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


def _run_graph_sync(initial_state: dict, node_events: list) -> dict | None:
    """Run graph in a thread, streaming node events in real time."""
    from datetime import datetime, timezone

    from src.graph.builder import build_report_graph

    graph = build_report_graph()
    final_report = None
    collected_errors: list[str] = []

    for chunk in graph.stream(initial_state):
        for node_name, output in chunk.items():
            if node_name.startswith("__"):
                continue
            ts = datetime.now(timezone.utc).isoformat()
            node_events.append({"type": "node_start", "node": node_name, "timestamp": ts})
            warnings = output.get("warnings", []) if isinstance(output, dict) else []
            node_events.append({
                "type": "node_end",
                "node": node_name,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "warnings": warnings,
            })
            if isinstance(output, dict):
                if "final_report" in output:
                    final_report = output["final_report"]
                if "errors" in output:
                    collected_errors.extend(output["errors"])

    return {"final_report": final_report, "errors": collected_errors}


async def _run_graph(task_id: str):
    """Background coroutine that runs the report graph and updates task state."""
    from datetime import datetime, timezone

    task = _tasks.get(task_id)
    if not task:
        return

    task.status = TaskStatus.RUNNING
    task.node_events.append({"type": "status_change", "status": "running"})

    try:
        import functools

        _state_template: dict = {
            "raw_input": "",
            "source_type": "arxiv",
            "arxiv_id": None,
            "pdf_text": None,
            "source_manifest": None,
            "normalized_doc": None,
            "evidence": None,
            "draft_report": None,
            "resolved_report": None,
            "verified_report": None,
            "final_report": None,
            "tokens_used": 0,
            "warnings": [],
            "errors": [],
            "degradation_mode": "normal",
            "node_statuses": {},
        }

        if task.input_type == "pdf":
            initial_state = {**_state_template, "source_type": "pdf", "pdf_text": task.input_value}
        else:
            initial_state = {**_state_template, "raw_input": task.input_value}

        loop = asyncio.get_running_loop()
        result = await loop.run_in_executor(
            None,
            functools.partial(_run_graph_sync, initial_state, task.node_events),
        )

        final = result.get("final_report") if result else None
        if final:
            from src.agent.report import _final_report_to_markdown

            task.result_markdown = _final_report_to_markdown(final)
            task.status = TaskStatus.COMPLETED
        else:
            errors = result.get("errors", []) if result else []
            task.error = "; ".join(errors) if errors else "No report generated"
            task.status = TaskStatus.FAILED

    except Exception as e:
        task.error = str(e)
        task.status = TaskStatus.FAILED

    task.completed_at = datetime.now(timezone.utc).isoformat()
    task.node_events.append({"type": "status_change", "status": task.status.value})


def get_tasks_store():
    """Expose store for testing."""
    return _tasks


def clear_tasks_store():
    """Clear store (for testing)."""
    _tasks.clear()
