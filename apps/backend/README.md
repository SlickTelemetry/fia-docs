# Backend Service

FastAPI-based service that powers ingestion, profiling, schema synthesis, and extraction workflows for the AI document intelligence platform.

## Environment Setup
1. Copy the example environment file and populate credentials:
   ```bash
   cp .env.example .env
   ```
   Required values include database and Redis URLs, object storage credentials (MinIO or S3), and any LLM provider keys. Refer to comments inside `.env.example` for guidance. If you plan to ingest “server-side” documents, make sure `SERVER_SOURCE_DIRECTORY` points to the folder where files will be staged (defaults to `apps/backend/server_docs`).
2. Apply database migrations against your target Postgres instance:
   ```bash
   poetry run alembic upgrade head
   ```

## Running with Docker Compose
The repository’s Compose file builds the backend image and provides shared services (Postgres, Redis, MinIO).

```bash
# From repo root
docker compose -f infra/docker-compose.yml up backend worker postgres redis minio -d
```

Key endpoints:
- API: `http://localhost:8000`
- OpenAPI docs: `http://localhost:8000/docs`
- MinIO console: `http://localhost:9001` (`minioadmin/minioadmin`)

To watch logs or run ad-hoc commands:
```bash
docker compose -f infra/docker-compose.yml logs -f backend
docker compose -f infra/docker-compose.yml exec backend poetry run alembic upgrade head
```

### Server-Staged Document Ingestion
Alongside traditional uploads, the backend can ingest files already present on disk:
- Drop documents into the directory referenced by `SERVER_SOURCE_DIRECTORY` (default `apps/backend/server_docs/`).
- Browse staged files with `GET /api/v1/storage/server-docs`.
- Ingest a staged file into a batch via `POST /api/v1/batches/{batch_id}/documents/from-server`.
This flow is useful for large documents or automated pipelines where files land on the server through other mechanisms.

## Running the Backend Locally (without containers)
1. Install dependencies from the repo root:
   ```bash
   ./scripts/bootstrap.sh
   ```
2. Start infrastructure locally (or reuse Docker services):
   ```bash
   docker compose -f infra/docker-compose.yml up postgres redis minio -d
   ```
3. Launch the API with hot reload:
   ```bash
   poetry run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
4. Start the Celery worker in a separate shell:
   ```bash
   poetry run celery -A app.workers.celery_app.celery_app worker --loglevel=info
   ```

## Python (NiceGUI) Frontend

The backend now exposes a NiceGUI-powered operations console that mirrors the React SPA. It runs inside the FastAPI process and is enabled by default (`ENABLE_NICEGUI=true`).

1. Launch the API as usual (`uvicorn app.main:app --reload --port 8000`).
2. Navigate to `http://localhost:8000/ui` to access the NiceGUI frontend.
3. Use the same workflows as the React app: upload files, monitor progress, enqueue server-staged documents, inspect summaries/workflows, and select schemas.

To disable the embedded UI in environments where it is not needed, set `ENABLE_NICEGUI=false` in `.env`.

## Testing & Tooling
- Run unit/integration tests: `poetry run pytest`
- Format/lint (if configured): `poetry run ruff check .` and `poetry run ruff format .`
- Regenerate database revisions: `poetry run alembic revision -m "summary"`

## Project Structure
```text
apps/backend/
├─ app/
│  ├─ api/                # FastAPI routers, request/response schemas
│  ├─ core/               # Settings, logging, dependency wiring
│  ├─ models/
│  │  ├─ entities.py      # SQLModel ORM tables
│  │  ├─ schemas.py       # Pydantic schemas returned by the API
│  │  └─ database.py      # Engine/session helpers
│  ├─ services/           # Domain services (ingestion pipeline, schema synthesis, extraction)
│  ├─ workflows/          # LangGraph orchestration for document analysis
│  ├─ workers/            # Celery tasks and shared task utilities
│  └─ main.py             # FastAPI entrypoint and WebSocket wiring
├─ alembic/               # Database migrations and env script
├─ server_docs/           # Optional drop folder for server-side ingestion
├─ tests/                 # Pytest suites and fixtures
├─ pyproject.toml         # Poetry project configuration
└─ poetry.lock            # Resolved dependency lockfile
```

## LLM Configuration Notes
Set `LLM_PROVIDER` in `.env` to switch between OpenLM and OpenAI-compatible providers. For local OpenLM/LM Studio instances running on the host, use `http://127.0.0.1:<port>` when running the API directly, or `http://host.docker.internal:<port>` when the API runs inside Docker. Provide optional `OPENLM_VISION_*` variables to enable multimodal summarization. Leave `OPENAI_API_KEY` empty to rely solely on OpenLM.
