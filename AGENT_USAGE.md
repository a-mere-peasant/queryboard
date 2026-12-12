# Agent Instructions & Conventions: Document QueryBoard Backend

This document defines the structural patterns, architectural boundaries, and coding standards for the Document QueryBoard backend. All generated code must adhere strictly to these guidelines.

---

## 1. Core Engineering Mandates

- **Self-Documenting Code (No Comments):** Write clean, expressive code. **Do not write comments** (`#`) unless it is a mathematically complex formula (e.g., RRF scoring) or an unavoidable third-party integration hack. Let clear variable names, typed signatures, and small functions explain the code.
- **Naming Conventions:** Use `snake_case` for functions, variables, methods, file names, and database columns. Use `PascalCase` for classes and Pydantic models. Use `UPPER_SNAKE_CASE` for global constants.
- **Type Safety:** Use explicit Python type hints on all functions, methods, and class attributes. Use Pydantic v2 for data validation and schema definitions.
- **Layer Separation:** 
  - FastAPI routers (`app/api/`) must remain extremely thin (parsing inputs, calling services, returning responses).
  - Business logic belongs strictly in `app/services/` or pure functions.
  - `app/services/`, `app/ingestion.py`, and `app/retrieval.py` **must never import FastAPI**.

---

## 2. Project Directory Structure

```text
app/
  main.py              # FastAPI app factory, OpenAPI setup, exception handlers
  config.py            # pydantic-settings with conditional provider validation
  db.py                # SQLAlchemy engine, session dependency generator
  models.py            # SQLAlchemy 2.0 ORM models
  schemas.py           # Pydantic v2 request/response schemas with constraints
  errors.py            # Global exception handlers and error response mapping
  middleware.py        # Request ID propagation middleware
  api/                 # FastAPI routers (documents.py, workspaces.py, chat.py, health.py)
  services/            # Business logic (documents.py, workspaces.py, rag.py)
  storage/             # Storage protocol, local implementation, factory
  parsers/             # Parser registry and PDF parser
  embeddings.py        # OpenAI embedding client
  llm.py               # OpenAI chat model factory
  retrieval.py         # Hybrid retriever (vector + FTS, RRF fusion, tie-breaking)
  ingestion.py         # Ingestion pipeline logic (pure functions)
  worker.py            # Celery app, logging bindings, process_document task
alembic/               # Database migrations
tests/                 # Pytest test suite
openapi.json           # Committed schema artifact
Dockerfile
docker-compose.yml
.env.example
Makefile
```
DOs

    Push Down Workspace Filters: Always push workspace document filters (document_id IN (SELECT document_id FROM workspace_documents WHERE workspace_id = :workspace_id)) directly into both vector search and full-text search SQL queries.

    Use Atomic State Transitions: When picking up tasks or updating states (e.g., uploaded to processing), use conditional SQL updates (UPDATE documents SET status='processing' WHERE id=:id AND status IN ('uploaded', 'failed')) and check affected row counts.

    Ensure Safe Temp-File Cleanup: Always use try...finally blocks or context managers (like tempfile) when working with temporary storage files during PDF parsing to prevent disk leaks.

    Implement Deterministic Tie-Breaking: In hybrid retrieval RRF fusion, sort results by score descending, then by chunk ID (id) ascending.

    Propagate Trace Context: Bind request IDs (via middleware) and Celery task/document IDs to structured JSON logs.

DON'Ts

    NO COMMENTS: Never explain code with inline or block comments unless it is an explicitly permitted mathematical algorithm or compliance quirk. If code feels complex, refactor it into smaller, self-explanatory functions instead.

    No Direct File System Access outside Storage: Never instantiate file paths manually outside app/storage/. All storage operations must go through the Storage protocol.

    No Business Logic in Routers: Do not write raw SQL, OpenAI calls, or chunking algorithms inside FastAPI route files.

    No Floating Database States: Never write partial chunks before finalizing an ingestion transaction. Delete old chunks and insert new ones inside a single atomic transaction block right before marking a document ready.

    No Latest Tags: Never use latest in Docker images or dependency selectors.
