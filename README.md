# Document QueryBoard

Document QueryBoard is a document understanding application: upload PDF, DOCX, and PPTX files, organize them into workspaces, and ask natural-language questions answered from your documents with stable, clickable citations.

The project is a monorepo:

- `Backend/` — FastAPI service with PostgreSQL (pgvector), Redis + Celery ingestion worker, and OpenAI embeddings/LLM.
- `Frontend/` — Next.js web client for uploading documents, managing workspaces, and chatting with citations.

## Documentation

- **Backend:** see [`Backend/README.md`](Backend/README.md) — full backend API reference, architecture, configuration, and local development workflow.
- **Backend spec:** [`backend_implementation_spec_v4.md`](backend_implementation_spec_v4.md) — normative build specification.
- **Frontend spec:** [`frontend_implementation_spec_v2.md`](frontend_implementation_spec_v2.md) — frontend build specification.

## Architecture

```
Client (Next.js) ──HTTP──▶ api (FastAPI) ──▶ postgres (pgvector + full-text)
                   │  │                     ▲
              uploads file └─enqueue─▶ redis ─▶ worker (Celery)
                   ▼                       │ parses, chunks, embeds, writes
       Storage (local volume) ◀─────────────┘ chunks + status
   api, worker ──▶ OpenAI API (embeddings + chat)
```

- **api** — HTTP server: uploads, workspaces, chat, retrieval, answer generation.
- **worker** — Celery ingestion task (`process_document`) backed by Redis.
- **migrate** — runs Alembic migrations once and exits; API and worker start only after it completes.
- **postgres** — Postgres 16 with pgvector; stores documents, chunks, workspaces, chat sessions/messages.
- **redis** — Celery broker.

## Prerequisites

- Docker and Docker Compose (v2)
- An OpenAI API key (required for embeddings and chat answers)

## Setup

1. Clone the repository:

   ```bash
   git clone <repo>
   cd outmarket-case-study
   ```

2. Configure the backend environment:

   ```bash
   cp Backend/.env.example Backend/.env
   ```

   Edit `Backend/.env` and set `OPENAI_API_KEY` to a real key. All other values have sensible defaults.

   > **Note:** The API will refuse to start without a non-empty `OPENAI_API_KEY`.

3. (Optional) The frontend proxies API requests to `http://api:8000` inside Docker and to `http://localhost:8000` when run locally. No frontend `.env` changes are required for the standard Docker setup.

## Start the application

From the repository root:

```bash
docker compose up --build -d
```

This starts:

- `postgres` — database
- `redis` — Celery broker
- `migrate` — runs database migrations (one-shot, must complete before api/worker start)
- `api` — FastAPI backend on port 8000
- `worker` — Celery ingestion worker
- `frontend` — Next.js frontend on port 3000

Verify the services are healthy:

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/ready
```

Open the frontend at `http://localhost:3000`.

OpenAPI docs are available at `http://localhost:8000/docs` (while `DOCS_ENABLED=true`).
redoc and openapi.json is also available
## Stop the application

```bash
docker compose down
```

Named volumes (`pgdata`, `redisdata`, `uploads`) are preserved by `down`. To wipe all data and start fresh:

```bash
docker compose down -v
```

## Backend details

For the complete backend API reference, configuration reference, local development commands (`uv sync`, `pytest`, `make openapi`), data model, and acceptance criteria, see [`Backend/README.md`](Backend/README.md).

## Backend quick reference

From `Backend/`:

```bash
cp .env.example .env
# set OPENAI_API_KEY in .env
docker compose up --build -d
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/ready
```

The API has **no authentication** in v1 and must not be exposed publicly.

