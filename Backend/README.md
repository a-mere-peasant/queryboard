# QueryBoard Backend

FastAPI service for uploading PDF, DOCX, and PPTX documents, organizing them into workspaces, and answering grounded questions with stable citations.

The implementation follows [`../backend_implementation_spec_v4.md`](../backend_implementation_spec_v4.md) and the interface plan in [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md).

## Stack

- Python 3.12, FastAPI, Pydantic v2
- SQLAlchemy 2.0 (sync), psycopg 3, Alembic
- PostgreSQL 16 with pgvector
- Redis 7 and Celery
- LangChain with OpenAI `text-embedding-3-small` and `gpt-4o`

## Quick Start

```bash
cp .env.example .env
# Put a real key in OPENAI_API_KEY inside .env
docker compose up --build -d
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/ready
```

OpenAPI docs are available at `http://127.0.0.1:8000/docs` while `DOCS_ENABLED=true`.

The `migrate` service runs once and must finish successfully before the API and worker start. The API and worker run as non-root users in separate containers.

## API

| Method | Path | Description |
|---|---|---|
| `POST` | `/v1/documents` | Upload a PDF, DOCX, or PPTX; `202` new, `200` duplicate |
| `GET` | `/v1/documents` | List documents |
| `GET` | `/v1/documents/{id}` | Get document |
| `GET` | `/v1/documents/{id}/file` | Stream the original document inline |
| `POST` | `/v1/documents/{id}/reprocess` | Requeue a failed or uploaded document |
| `DELETE` | `/v1/documents/{id}` | Permanently delete a document |
| `POST` | `/v1/groups` | Create group |
| `GET` | `/v1/groups` | List groups |
| `GET` | `/v1/groups/{id}` | Get group |
| `DELETE` | `/v1/groups/{id}` | Delete group |
| `POST` | `/v1/groups/{id}/documents` | Add document to group |
| `DELETE` | `/v1/groups/{id}/documents/{document_id}` | Remove document from group |
| `GET` | `/v1/groups/{id}/documents` | List documents in group |
| `POST` | `/v1/groups/{id}/workspace/{workspace_id}` | Link group to workspace |
| `DELETE` | `/v1/groups/{id}/workspace/{workspace_id}` | Unlink group from workspace |
| `GET` | `/v1/groups/workspace/{workspace_id}` | List groups linked to workspace |
| `GET` | `/v1/groups/workspace/{workspace_id}/with-documents` | List workspace groups with their documents |
| `GET` | `/v1/groups/{id}/workspace/{workspace_id}/linked` | Check if group is linked to workspace |
| `GET` | `/v1/groups/{id}/workspaces` | List workspaces a group is linked to |
| `POST` | `/v1/workspaces` | Create workspace |
| `GET` | `/v1/workspaces` | List workspaces |
| `GET` | `/v1/workspaces/{id}` | Get workspace |
| `POST` | `/v1/workspaces/{id}/documents` | Add document; `201` new, `200` already present |
| `DELETE` | `/v1/workspaces/{id}/documents/{document_id}` | Remove document from workspace |
| `GET` | `/v1/workspaces/{id}/documents` | List workspace documents |
| `POST` | `/v1/workspaces/{id}/chat-sessions` | Create chat session |
| `GET` | `/v1/workspaces/{id}/chat-sessions` | List chat sessions |
| `GET` | `/v1/chat-sessions/{id}` | Get chat session |
| `GET` | `/v1/chat-sessions/{id}/messages` | List messages |
| `POST` | `/v1/chat-sessions/{id}/messages` | Ask a question |
| `GET` | `/v1/ops/stats` | Operational metrics |
| `GET` | `/health` | Liveness |
| `GET` | `/ready` | Postgres and Redis readiness |

List responses use:

```json
{"items": [], "total": 0, "limit": 50, "offset": 0}
```

Errors use:

```json
{
  "error": {
    "code": "document_not_found",
    "message": "Document ... does not exist",
    "details": null
  },
  "request_id": "..."
}
```

## Supported Formats

| Format | MIME type | Citation location |
|---|---|---|
| PDF | `application/pdf` | Physical page number |
| DOCX | `application/vnd.openxmlformats-officedocument.wordprocessingml.document` | Logical page `1` |
| PPTX | `application/vnd.openxmlformats-officedocument.presentationml.presentation` | Slide number |

DOCX files are treated as one logical page because Word page layout is not available reliably from the file itself. PPTX slides map directly to the existing `page` field. Legacy `.doc` and `.ppt` files are not supported.

Uploads are validated by MIME type and package structure before being stored. DOCX and PPTX files must be valid OOXML packages. Encrypted or legacy binary Office files are rejected.

## Document Files

`GET /v1/documents/{id}/file` returns the original uploaded document with `Content-Disposition: inline`, so it can be displayed directly in a browser viewer. The response supports HTTP range requests, allowing the viewer to seek within large files. The file is available as soon as the upload succeeds, even while ingestion is still processing.

## Operations Metrics

`GET /v1/ops/stats` returns real-time document and processing metrics:

```json
{
  "documents": {
    "total": 12,
    "by_status": {
      "uploaded": 1,
      "processing": 2,
      "ready": 8,
      "failed": 1
    },
    "total_pages": 84,
    "total_chunks": 420
  },
  "processing_metrics": {
    "active_jobs": 3,
    "all_time_processed": 15,
    "all_time_failed": 2,
    "failure_rate": 11.76
  }
}
```

`failure_rate` is a percentage from `0` to `100`, rounded to two decimals. Each worker attempt, including each retry, is recorded in the `processing_runs` ledger and counts toward all-time success/failure metrics. Deleting a document keeps its historical run counts while clearing the document reference.

## Ingestion

Uploads are staged and hashed before being promoted into storage. The API commits the document row and enqueues Celery work. The worker:

1. Atomically transitions `uploaded`/`failed` to `processing`.
2. Parses the PDF, DOCX, or PPTX, rejecting invalid or textless files as terminal failures.
3. Splits each parsed page or slide with `RecursiveCharacterTextSplitter`.
4. Batches OpenAI embeddings and validates every vector has 1536 dimensions.
5. Locks the document row and replaces its chunks in one transaction.

Transient failures mark the document `failed` before a bounded Celery retry so the retry can transition back to `processing`. Hard deletes are race-safe because finalization locks the document row and the chunks foreign key cascades.

## Retrieval and Chat

Retrieval runs two SQL legs with the workspace and `status='ready'` filter pushed into both:

- pgvector cosine distance with deterministic id tie-breaking.
- PostgreSQL full-text search over a generated `tsv` column.

The ready-document filter covers documents linked to the workspace directly
**and** documents reachable through a doc group linked to the workspace. Results
are fused with reciprocal rank fusion. Citations are assigned after final
ordering, starting at `1`, and are deduplicated by chunk id. Chat messages in
one session serialize through `SELECT ... FOR UPDATE`; a lock timeout returns
`chat_session_busy`.

A chat can be started in a workspace as long as it has at least one ready
document, either linked directly to the workspace or reachable through a linked
doc group that has at least one linked ready document. If a workspace has no
ready documents (directly or via linked groups), chat returns `409 no_ready_documents`.
If retrieval returns nothing, the fixed no-context answer is stored without calling the LLM.

## Evaluation

A small end-to-end evaluation CLI runs the real chat pipeline against an existing
workspace. It reports answer correctness, route accuracy, and latency; retrieval
metrics are intentionally out of scope.

```bash
uv run python -m scripts.evaluate_chat \
  --dataset eval/golden.example.jsonl \
  --workspace-id <workspace-uuid> \
  --correctness both
```

The dataset is JSONL with required `question` and `answer`, plus optional `id`
and `expected_route` (`query`, `chitchat`, or `unsafe`):

```json
{"id": "q1", "question": "What is the capital of France?", "answer": "Paris.", "expected_route": "query"}
```

`--correctness` supports `cosine`, `llm`, or `both`. The LLM judge uses
`EVAL_JUDGE_MODEL`. Results are written to `eval/results/<timestamp>/` as
`results.jsonl` and `summary.json`. Evaluation-created chat sessions are deleted
after the run.

## Local Development


```bash
uv sync --python 3.12
uv run pytest
```

The test suite starts disposable pgvector and Redis containers through Testcontainers, runs Alembic, and uses deterministic fake embeddings plus a fake chat model. Docker must be running.

Regenerate the committed OpenAPI artifact with:

```bash
make openapi
```

## Configuration

Copy `.env.example` to `.env` and adjust values. Important settings:

- `OPENAI_API_KEY` is required.
- `OPENAI_BASE_URL` can point at a fake OpenAI-compatible server for integration testing.
- `EMBEDDING_DIM` is fixed at `1536`.
- `FTS_CONFIG` must match the value stored in `system_meta`; startup refuses a mismatch.
- `READINESS_TIMEOUT_SECONDS` is capped at `2`.
- `STORAGE_BACKEND=s3` is rejected in v1; only local storage is implemented.

## Layout

```text
app/
  api/          HTTP routers
  parsers/      PDF, DOCX, and PPTX parsing
  services/     transactions and business logic
  storage/      staged local storage abstraction
  config.py     validated settings
  db.py         engine, sessions, system metadata guard
  ingestion.py  chunking and embedding batches
  retrieval.py  hybrid SQL retrieval and RRF
  worker.py     Celery ingestion task
alembic/        schema migration
tests/          API, ingestion, retrieval, locking tests
scripts/        OpenAPI generation
```
