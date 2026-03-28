# Literature Report Agent v2 — Architecture Design Spec

**Date:** 2026-03-29
**Status:** Draft
**Author:** brainstorming session

---

## 1. Problem Statement

The current agent uses `langgraph.prebuilt.create_react_agent`, a black-box wrapper that prevents:
- Inserting verification/abstention nodes into the execution graph
- Emitting per-node status events for real-time visualization
- Capturing structured per-step traces for regression evaluation

Three launch-blocking capabilities require explicit control over the graph:
1. **Citation verification** with claim-evidence provenance and abstention
2. **Automated regression evaluation** with a three-layer scoring architecture
3. **Task state visualization** via a React frontend connected to FastAPI SSE

## 2. Architecture Overview

### 2.1 Core Change: Migrate to Custom StateGraph

Replace `create_react_agent(llm, tools)` with a hand-built `StateGraph` where every node is named, typed, and individually testable.

### 2.2 Graph Topology

```
                          ┌──[arxiv]──→ retrieve_metadata → download_pdf ─┐
input_parse ──┤                                                           ├──→ retrieve_evidence → generate_report → verify_claims → apply_abstention → format_output
                          └──[pdf]──→ extract_pdf_metadata ───────────────┘
```

Nodes:

| Node | Input | Output | Tools Used |
|------|-------|--------|------------|
| `input_parse` | Raw user input (arXiv URL/ID or PDF bytes) | `ParsedInput(source_type, arxiv_id?, pdf_text?)` | `extract_text_from_pdf_bytes` (if PDF) |
| `retrieve_metadata` | `arxiv_id` | `PaperMetadata(title, authors, abstract, pdf_url, published)` | `get_arxiv_paper_info` |
| `download_pdf` | `metadata.pdf_url` | Populates `pdf_text` from arXiv PDF | `extract_text_from_pdf_bytes` via HTTP download |
| `extract_pdf_metadata` | `pdf_text` | Partial `PaperMetadata(title, authors)` extracted from PDF header text via LLM | LLM call |
| `retrieve_evidence` | `PaperMetadata` + `pdf_text` | `EvidenceBundle(rag_results[], web_results[])` | `rag_search`, `fetch_webpage_text` (parallel) |
| `generate_report` | `PaperMetadata` + `EvidenceBundle` | `DraftReport(sections{}, claims[], citations[])` | LLM call with structured output |
| `verify_claims` | `DraftReport` | `VerifiedReport(claims[] with grounding_status, source_tier)` | LLM judge + HTTP HEAD for URL reachability |
| `apply_abstention` | `VerifiedReport` | `FinalReport(claims[] with abstention markers)` | Rule-based: ungrounded claims get uncertainty label |
| `format_output` | `FinalReport` | Markdown string with citation list | Pure formatting; includes internal structure repair if sections missing |

**Note on `generate_report` node:** If the LLM output lacks a citations section on first pass, the node internally retries once with a repair prompt (preserving the existing repair logic from `report.py`). This is an internal retry, not a graph-level loop.

### 2.3 State Schema

```python
from typing import Annotated
import operator

class AgentState(TypedDict):
    raw_input: str                                              # Original user input for tracing
    source_type: Literal["arxiv", "pdf"]
    arxiv_id: str | None
    pdf_text: str | None
    metadata: PaperMetadata | None
    evidence: EvidenceBundle | None
    draft_report: DraftReport | None
    verified_report: VerifiedReport | None
    final_report: FinalReport | None
    tokens_used: Annotated[int, operator.add]                   # Accumulated token count across nodes
    errors: Annotated[list[str], operator.add]                  # Per-node errors, appended not overwritten
```

**Note:** `messages: list[BaseMessage]` is removed from shared state. LLM conversation history is scoped per-node (each node builds its own message list for its LLM call). This avoids cross-node message pollution and simplifies the state schema.

### 2.4 Conditional Edges

- `input_parse` → if `source_type == "arxiv"`: `retrieve_metadata` → `download_pdf`; if `source_type == "pdf"`: `extract_pdf_metadata`
- Both branches converge at `retrieve_evidence`
- `verify_claims` → if all claims grounded: skip `apply_abstention`; else: `apply_abstention`
- Any node error → append to `errors` (keyed by node name, e.g. `"retrieve_metadata: arXiv API timeout"`), continue to next node (graceful degradation, not hard fail)
- **Per-node timeouts:** LLM calls default 120s; HTTP fetches 30s; overall graph execution 300s. Exceeded timeout → append error + continue

---

## 3. Citation Verification System

### 3.1 Source Tier Classification

| Tier | Domains / Patterns | Trust Level |
|------|---------------------|-------------|
| Tier 1 | `arxiv.org`, `doi.org`, `github.com/<org>`, `openreview.net`, publisher domains (ACM, IEEE, Springer, Nature, Science) | High |
| Tier 2 | Official docs, university pages, `huggingface.co` | Medium |
| Tier 3 | Blog posts, forums, Wikipedia, unknown domains | Low |

Classification: URL domain regex matching, stored as a configurable YAML/JSON map.

### 3.2 Claim-Evidence Provenance

Each claim in the generated report must be structured as:

All domain models use Pydantic `BaseModel` (not `@dataclass`) for JSON serialization, validation, and FastAPI integration. `TypedDict` is reserved for `AgentState` (LangGraph requirement).

```python
class Citation(BaseModel):
    label: str                        # e.g. "[1]"
    url: str
    reason: str                       # Why this source is cited
    source_tier: Literal[1, 2, 3] | None = None   # Populated by verify_claims
    reachable: bool | None = None                  # Populated by verify_claims

class Claim(BaseModel):
    text: str                         # The claim statement
    citation_labels: list[str]        # Which citations support it
    grounding_status: Literal["grounded", "partial", "ungrounded", "abstained"] = "ungrounded"
    evidence_excerpt: str | None = None  # Excerpt from source that supports the claim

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

class GroundingStats(BaseModel):
    total_claims: int
    grounded: int
    partial: int
    ungrounded: int
    abstained: int
    tier1_ratio: float

class DraftReport(BaseModel):
    sections: dict[str, str]          # heading → content
    claims: list[Claim]
    citations: list[Citation]

class VerifiedReport(BaseModel):
    sections: dict[str, str]
    claims: list[Claim]               # with grounding_status populated
    citations: list[Citation]         # with source_tier + reachable populated

class FinalReport(BaseModel):
    sections: dict[str, str]
    claims: list[Claim]               # with abstention markers applied
    citations: list[Citation]
    grounding_stats: GroundingStats
```

The existing `src/retrieval/citations.py` `Citation` dataclass is superseded by the Pydantic `Citation` model above; the old module will be removed during Phase 1 migration.
The existing `src/validators/citations_validator.py` `has_citations_section()` is absorbed into `format_output` node and Layer 1 eval checks; the old module will be removed.

**Verification process (in `verify_claims` node):**
1. For each claim, retrieve the cited source content (from evidence bundle or HTTP fetch)
2. LLM judge prompt: "Does the source contain information that supports this claim? Quote the relevant passage."
3. If judge says yes with excerpt → `grounded`
4. If judge says partially → `partial`
5. If judge says no or source unreachable → `ungrounded`

### 3.3 Abstention Policy (in `apply_abstention` node)

- Any claim with `grounding_status == "ungrounded"` gets rewritten with explicit uncertainty marker: `「⚠️ 未找到充分证据支撑」`
- Any claim with `grounding_status == "partial"` gets: `「⚡ 部分证据支撑，需进一步核实」`
- Report summary includes a grounding statistics block:
  ```
  ## 引用可信度
  - Grounded: 12/15 (80%)
  - Partial: 2/15 (13%)
  - Abstained: 1/15 (7%)
  - Tier 1 来源占比: 60%
  ```

### 3.4 URL Reachability

- HTTP HEAD (timeout 5s, 3 retries) for each citation URL
- Unreachable URLs marked with `「🔗 链接不可达」`
- Run as async batch in `verify_claims` node alongside LLM judge (parallel)

---

## 4. Evaluation Pipeline

### 4.1 Eval Set: 20 Cases

| Task Type | Count | Notes |
|-----------|-------|-------|
| Single paper (arXiv URL) | 8 | CS×2, Bio×2, Physics×2, Math×2; includes 1 long paper (>30 pages) |
| Single paper (PDF upload) | 4 | 1 scanned PDF (expect graceful fail), 1 non-English |
| Sequential multi-paper (loop) | 3 | Run the single-paper pipeline 2–3 times and concatenate; no cross-paper synthesis in v2 |
| Claim-evidence gold | 3 | Pre-annotated claims with known grounding status |
| Boundary/error | 2 | Non-existent arXiv ID, unreachable URL |

Cases stored in `eval/cases.jsonl`. Standard case:
```json
{
  "id": "cs-transformer-01",
  "task_type": "single_arxiv",
  "input": {"arxiv_url_or_id": "1706.03762"},
  "expected_sections": ["标题", "核心贡献", "方法概述", "关键实验", "局限性", "引用"],
  "expected_min_citations": 3,
  "expected_min_tier1_ratio": 0.5,
  "known_claims": null
}
```

Gold claim-evidence case (for the 3 specialized eval cases):
```json
{
  "id": "gold-claim-attention-01",
  "task_type": "claim_evidence_gold",
  "input": {"arxiv_url_or_id": "1706.03762"},
  "expected_sections": ["标题", "核心贡献", "方法概述", "关键实验", "局限性", "引用"],
  "expected_min_citations": 3,
  "expected_min_tier1_ratio": 0.5,
  "known_claims": [
    {
      "text": "Transformer 完全摒弃了循环和卷积结构，仅依赖注意力机制",
      "expected_grounding": "grounded",
      "source_excerpt": "dispensing with recurrence and convolutions entirely",
      "source_url": "https://arxiv.org/abs/1706.03762"
    },
    {
      "text": "Transformer 在 WMT 2014 英德翻译任务上达到 28.4 BLEU",
      "expected_grounding": "grounded",
      "source_excerpt": "28.4 BLEU on the WMT 2014 English-to-German translation task",
      "source_url": "https://arxiv.org/abs/1706.03762"
    }
  ]
}
```

### 4.2 Three-Layer Scoring

**Layer 1: Hard-Rule Checks (zero-cost, code assertions)**

| Check | Method | Pass Condition |
|-------|--------|----------------|
| Structure completeness | Regex match required headings | All present |
| Citation format | Each citation has label + url + reason | 100% |
| URL reachability | HTTP HEAD | ≥ 90% return 2xx/3xx |
| Source tier ratio | Domain classification | ≥ 50% Tier 1 |
| Boundary handling | Error cases return explicit error, not fake report | 100% |
| Cost guard | Token count per case | < 50k tokens |

**Layer 2: Grounding Checks (LLM-as-judge, primary signal)**

| Check | Method | Pass Condition |
|-------|--------|----------------|
| Claim-evidence alignment | LLM judge per claim | ≥ 80% grounded |
| Abstention compliance | Ungrounded claims must be marked | 0 unmarked ungrounded |
| Factual consistency | NLI-style comparison: report summary vs abstract | Entailment ≥ 85% |

Judge prompts are version-controlled in `eval/prompts/`.

**Layer 3: Open-Ended Quality (human only, release gate)**

| Dimension | Scale |
|-----------|-------|
| Readability | 1–5 |
| Insight depth | 1–5 |
| Critical omission | yes/no + note |

### 4.3 Per-Run Artifacts

Saved to `eval/runs/YYYY-MM-DD-HHmmss/`:

| File | Content |
|------|---------|
| `meta.json` | Git commit, model, prompt version hash, runtime, total tokens |
| `results.jsonl` | Per-case three-layer scores + pass/fail |
| `reports/<case_id>.md` | Generated report |
| `traces/<case_id>.json` | LangGraph node sequence, tool calls, tokens per node |
| `diffs.md` | Auto-generated comparison with previous run |

### 4.4 Release Gate

All must pass:

```
Layer 1:
  structure_pass_rate     == 100%  (non-boundary cases)
  citation_reachable      >= 90%
  citation_tier1_ratio    >= 50%
  boundary_case_handled   == 100%

Layer 2:
  claim_evidence_aligned  >= 80%
  ungrounded_unmarked     == 0
  entailment_rate         >= 85%

Regression:
  layer2_pass_rate_delta  >= -2%   (vs previous release)

Layer 3:
  human_reviewed          >= 3 cases
  human_avg_readability   >= 3.0
  human_critical_miss     == 0
```

### 4.5 Trigger Strategy

| Scenario | What Runs | Expected Time |
|----------|-----------|---------------|
| Daily dev (post prompt/tool/graph change) | Layer 1 full + Layer 2 sample (5 cases) | < 10 min |
| Pre-release | Layer 1 + Layer 2 full + Layer 3 human (3 cases) | < 40 min |
| CI (added later) | Push/PR: L1 full + L2 sample; Release tag: full | per above |

CLI entry:
```bash
python -m eval.run --layer 1                # fast
python -m eval.run --layer 1,2 --sample 5   # daily with grounding
python -m eval.run --layer 1,2 --full       # pre-release
```

---

## 5. Task State Visualization

### 5.1 Backend: FastAPI SSE Endpoints

New endpoints added to the existing FastAPI app:

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `POST /tasks` | POST | Submit a report task, returns `task_id` |
| `GET /tasks/{task_id}/status` | SSE | Stream node events in real-time |
| `GET /tasks/{task_id}/result` | GET | Final report + verification stats |
| `GET /tasks` | GET | List recent tasks with status |

SSE event payload per node transition:
```json
{
  "event": "node_enter",
  "node": "verify_claims",
  "timestamp": "2026-03-29T10:05:32Z",
  "progress": 5,
  "total_nodes": 7,
  "tool_calls": [],
  "tokens_so_far": 12340
}
```

Additional events: `node_exit` (with duration, tool results), `error`, `complete`.

### 5.2 Task Execution Model

- Tasks run as `asyncio.Task` within the FastAPI process (MVP, same process)
- State stored in an in-memory dict `{task_id: TaskState}` (upgrade to Redis/SQLite later if needed)
- Graph nodes emit events via a callback that writes to an `asyncio.Queue` per task
- SSE endpoint reads from the queue and streams to the client

### 5.3 Frontend: React + React Flow

Directory: `frontend/` (separate `package.json`, dev proxy to FastAPI)

| Component | Responsibility |
|-----------|---------------|
| `TaskSubmitForm` | Input arXiv URL or upload PDF, submit to `POST /tasks` |
| `GraphView` (React Flow) | Render the 7-node DAG; highlight current node; green = done, yellow = running, gray = pending, red = error |
| `ToolLogPanel` | Right sidebar: real-time tool call log (node name, tool, input, output, duration) |
| `ProgressBar` | Top bar: `N/7 nodes complete`, elapsed time, token count |
| `ReportPreview` | On completion: rendered Markdown report + grounding statistics badge |
| `TaskHistory` | List of past tasks with status, click to view result |

Tech stack:
- React 18+ with TypeScript
- React Flow for node graph
- Tailwind CSS for styling
- EventSource (native) for SSE consumption
- Vite for build tooling

### 5.4 Development Workflow

```bash
# Terminal 1: backend
uvicorn src.api.app:app --reload --port 8000

# Terminal 2: frontend
cd frontend && npm run dev   # Vite dev server on :5173, proxy /api → :8000
```

Production: `npm run build` → static files served by FastAPI (`StaticFiles`) or Nginx.

---

## 6. Directory Structure (Post-Migration)

```
PaperReader_agent/
├── src/
│   ├── api/
│   │   ├── app.py              # FastAPI: mount routes
│   │   ├── routes/
│   │   │   ├── report.py       # POST /report (legacy sync)
│   │   │   ├── tasks.py        # POST /tasks, GET /tasks, GET /tasks/{id}/status (SSE), GET /tasks/{id}/result
│   │   └── schemas.py          # Pydantic request/response models
│   ├── graph/
│   │   ├── state.py            # AgentState TypedDict
│   │   ├── builder.py          # build_report_graph() → CompiledGraph
│   │   ├── nodes/
│   │   │   ├── input_parse.py
│   │   │   ├── retrieve_metadata.py
│   │   │   ├── retrieve_evidence.py
│   │   │   ├── generate_report.py
│   │   │   ├── verify_claims.py
│   │   │   ├── apply_abstention.py
│   │   │   └── format_output.py
│   │   └── callbacks.py        # Node event emitter for SSE
│   ├── models/
│   │   ├── paper.py            # PaperMetadata, EvidenceBundle
│   │   ├── report.py           # DraftReport, Claim, Citation, FinalReport
│   │   └── task.py             # TaskState, TaskStatus enum
│   ├── verification/
│   │   ├── source_tiers.py     # Tier classification config + logic
│   │   ├── claim_judge.py      # LLM-based claim-evidence verification
│   │   ├── reachability.py     # Async URL HEAD checks
│   │   └── abstention.py       # Abstention marker rules
│   ├── tools/                  # (existing, unchanged)
│   ├── ingest/                 # (existing, unchanged)
│   ├── retrieval/              # (existing, unchanged)
│   ├── memory/                 # (existing, unchanged)
│   ├── corpus/                 # (existing, unchanged)
│   └── agent/
│       ├── cli.py              # (existing, updated to use new graph)
│       ├── llm.py              # (existing, unchanged)
│       ├── settings.py         # (existing, unchanged)
│       └── prompts.py          # (updated: structured claim output instructions)
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── src/
│   │   ├── App.tsx
│   │   ├── components/
│   │   │   ├── TaskSubmitForm.tsx
│   │   │   ├── GraphView.tsx
│   │   │   ├── ToolLogPanel.tsx
│   │   │   ├── ProgressBar.tsx
│   │   │   ├── ReportPreview.tsx
│   │   │   └── TaskHistory.tsx
│   │   ├── hooks/
│   │   │   └── useTaskSSE.ts
│   │   └── types/
│   │       └── task.ts
│   └── tailwind.config.js
├── eval/
│   ├── cases.jsonl             # 20 eval cases
│   ├── prompts/
│   │   ├── claim_evidence_judge.txt
│   │   └── entailment_judge.txt
│   ├── runs/                   # Auto-generated per run
│   ├── __main__.py             # python -m eval.run entrypoint
│   ├── runner.py               # Orchestrates eval pipeline
│   ├── layers/
│   │   ├── hard_rules.py       # Layer 1 assertions
│   │   ├── grounding.py        # Layer 2 LLM judge
│   │   └── human.py            # Layer 3 human review I/O
│   └── diff.py                 # Cross-run comparison
├── docs/
│   ├── specs/
│   │   └── 2026-03-29-v2-architecture-design.md  # (this file)
│   └── ...
└── ...
```

---

## 7. Migration Path

Phase order (each phase is a branch → PR → merge):

| Phase | Scope | Depends On |
|-------|-------|------------|
| **Phase 1** | `src/graph/` + `src/models/`: StateGraph with 7 nodes, same LLM & tools, CLI works | — |
| **Phase 2** | `src/verification/`: claim-evidence judge, source tiers, abstention | Phase 1 |
| **Phase 3** | `eval/`: 20 cases, Layer 1+2 runner, CLI trigger | Phase 1+2 |
| **Phase 4** | `src/api/routes/tasks.py` + SSE: async task execution with node events | Phase 1 |
| **Phase 5** | `frontend/`: React + React Flow + SSE consumer | Phase 4 |
| **Phase 6** | Integration: release gate, CI workflow, deployment config | Phase 3+5 |

---

## 8. Backward Compatibility & Deprecation

| Existing Feature | Disposition |
|------------------|------------|
| `create_react_agent` in `react_agent.py` | Replaced by `src/graph/builder.py`. Old module kept temporarily with deprecation warning during Phase 1; removed after CLI + API both confirmed working. |
| `generate_literature_report()` in `report.py` | Refactored to call the new graph internally, preserving the function signature so existing API routes work unchanged until Phase 4. |
| Chat/multi-turn REPL mode in `cli.py` | Deferred to post-v2. The CLI is updated to use the new graph for single-shot reports. `ConversationStore` / `LongTermMemory` remain in codebase but are not wired into the new graph. |
| `src/validators/citations_validator.py` | Absorbed into `format_output` node + Layer 1 eval. Module removed in Phase 1. |
| `src/retrieval/citations.py` (`Citation` dataclass) | Superseded by `src/models/report.py` Pydantic `Citation`. Module removed in Phase 1. |

## 9. Observability & Token Tracking

- Each graph node extracts `token_usage` from `LLMResult.llm_output` (when available) and adds to `AgentState.tokens_used` via the `operator.add` reducer.
- The `callbacks.py` emitter captures `(node_name, start_time, end_time, tool_calls, tokens_delta)` per node and writes them to both the SSE stream (for frontend) and the trace JSON (for eval).
- `diffs.md` auto-comparison: a table of per-case pass/fail deltas for L1 and L2 across the two runs, plus aggregate rate changes.
- Layer 3 human review UX: CLI script (`eval/layers/human.py`) prints each report, prompts for 1–5 ratings per dimension, stores results in `eval/runs/<run>/human_review.jsonl`.
- SSE reconnection (MVP limitation): no event replay on reconnect. Clients that disconnect will miss intermediate events but can poll `GET /tasks/{id}/result` for the final state. Replay via `last_event_id` deferred to post-MVP.

## 10. Out of Scope (Deferred)

- Multi-paper cross-paper synthesis/survey (post-v2; v2 supports sequential single-paper runs only)
- Multi-tenant / auth (post-v2)
- Idea generation workflow (post-v2)
- Self-built skills framework (post-v2)
- Chat/multi-turn conversational mode (post-v2)
- Docker / cloud deployment (Phase 6 or later)
- Prompt injection defense (post-v2, before public deployment)
- SSE event replay on reconnect (post-MVP)
