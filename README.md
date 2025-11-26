# AI Extractor Monorepo

Document intelligence platform that ingests source files, generates human-friendly summaries, and orchestrates downstream schema synthesis and extraction workflows. The repository is organized as a monorepo containing the FastAPI backend, a React/Vite frontend, shared packages, and infrastructure assets.

## Tech Stack
- **Backend:** FastAPI, SQLModel, Celery, PostgreSQL, Redis, MinIO
- **Frontend:** React, Vite, Tailwind CSS, React Query
- **Python UI:** NiceGUI console mounted at `/ui` for operations teams
- **Tooling:** Poetry, pnpm, Docker Compose, Alembic, LangChain

## Quick Start (Docker Compose)
The fastest way to run the full stack is via the provided Compose file, which provisions the API, Celery worker, frontend, and required services (Postgres, Redis, MinIO).

1. Create environment files from the examples:
   ```bash
   cp apps/backend/.env.example apps/backend/.env
   cp apps/frontend/.env.example apps/frontend/.env
   ```
   Update the backend `.env` with API keys or storage credentials as needed.

2. Build and start the stack from the repository root:
   ```bash
   docker compose -f infra/docker-compose.yml up backend worker frontend postgres redis minio -d
   ```

   - (DEV Stack): For logs and watch files
      ```bash 
      docker compose -f infra/docker-compose.yml -f infra/docker-compose.dev.yml up --build
      ```
   The backend is available at `http://localhost:8000`, the frontend at `http://localhost:5173`, and the MinIO console at `http://localhost:9001` (user/pass `minioadmin`).
   The Python NiceGUI console mirrors the React app and is reachable at `http://localhost:8000/ui` whenever the backend is running with `ENABLE_NICEGUI=true` (default).

3. Apply database migrations (once the containers are up):
   ```bash
   docker compose -f infra/docker-compose.yml exec backend poetry run alembic upgrade head
   ```
   - If issues with above: Once backend container up run 'exec' command
      ```bash
      poetry run alembic upgrade head
      ```
4. Tail logs or stop services when needed:
   ```bash
   docker compose -f infra/docker-compose.yml logs -f backend worker
   docker compose -f infra/docker-compose.yml down
   ```

### Staging Documents on the Server
Instead of uploading through the UI, you can drop files directly into `apps/backend/server_docs/` (or any directory configured via `SERVER_SOURCE_DIRECTORY`). The backend exposes API routes to browse `GET /api/v1/storage/server-docs` and ingest files `POST /api/v1/batches/{batch_id}/documents/from-server` so large batches can be onboarded without re-uploading.

## Running Services Independently
Compose can still supply infrastructure (Postgres/Redis/MinIO) while you run application processes directly on your machine.

### 1. Prerequisites
- Node.js 18+ and pnpm 8+
- Python 3.11 with Poetry 1.7+
- Docker Desktop (or compatible Docker Engine)

### 2. Start Infrastructure Services
```bash
docker compose -f infra/docker-compose.yml up postgres redis minio -d
```

### 3. Install Project Dependencies
```bash
./scripts/bootstrap.sh
```

### 4. Configure Environment Files
Populate `apps/backend/.env` and `apps/frontend/.env` using the `.env.example` templates. When running the backend directly on macOS/Linux, point the database and redis hosts to `localhost`, and set `OPENLM_*` endpoints to `http://127.0.0.1:<port>` if the LLM runs locally.
If you plan to ingest server-side documents, ensure `SERVER_SOURCE_DIRECTORY` points to a real folder and place files there before calling the “from server” ingestion endpoint.

### 5. Run the Backend API
```bash
cd apps/backend
poetry run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 6. Run the Celery Worker
```bash
cd apps/backend
poetry run celery -A app.workers.celery_app.celery_app worker --loglevel=info
```

### 7. Apply Migrations (first run or schema changes)
```bash
cd apps/backend
poetry run alembic upgrade head
```

### 8. Run the Frontend
```bash
cd apps/frontend
pnpm install    # no-op if bootstrap already ran
pnpm dev        # Vite dev server at http://localhost:5173
```
If you prefer a production build, run `pnpm build` and serve the output with `pnpm preview`.

## Environment Configuration
- `apps/backend/.env.example` lists all required backend variables, including database/broker URLs, object storage credentials, and LLM provider settings.
- `apps/frontend/.env.example` exposes `VITE_API_BASE_URL` for API calls and websocket streams.
- Secrets should remain in `.env` files and not be committed to version control.

## Project Structure
```text
.
├─ apps/
│  ├─ backend/            # FastAPI service, Celery workers, ORM models, Alembic migrations
│  └─ frontend/           # React/Vite SPA, shared UI components, routing, state management
├─ docs/                  # Architecture notes, development workflows, design docs
├─ infra/
│  ├─ docker-compose*.yml # Compose definitions for production + dev stacks
│  └─ dockerfiles/        # Docker build contexts for backend and frontend images
├─ packages/              # Shared TypeScript/JavaScript packages consumed by the frontend
├─ scripts/
│  └─ bootstrap.sh        # Installs pnpm workspaces and Poetry dependencies
├─ storage/               # Default local storage for uploads, vector indexes, checkpoints
├─ node_modules/          # Root workspace dependencies (created by pnpm install/bootstrap)
├─ pnpm-workspace.yaml    # Declares workspaces used by the monorepo
└─ tsconfig.base.json     # Base TypeScript config extended by workspace projects
```

## Common Tasks
- **Backend tests:** `cd apps/backend && poetry run pytest`
- **Frontend tests:** `cd apps/frontend && pnpm test`
- **Lint frontend:** `pnpm lint`
- **Regenerate requirements:** managed automatically via Poetry and pnpm workspaces

Refer to the service-specific READMEs in `apps/backend` and `apps/frontend` for additional commands, development tips, and troubleshooting guidance.
