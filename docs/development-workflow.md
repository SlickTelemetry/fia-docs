# Local Development Workflow

Use the dev-focused compose override to enable live reload across the stack.

## Prerequisites
- Docker and Docker Compose v2 (or the `docker compose` plugin)
- Frontend dependencies mounted from the host (no rebuilds inside the container)
- Ports 5173 (frontend) and 8000 (backend) available on your machine

## Commands

Start the full stack with live reload:
```sh
docker compose -f infra/docker-compose.yml -f infra/docker-compose.dev.yml up --build
```

This launches:
- **backend**: `uvicorn app.main:app --reload` serving FastAPI on `http://localhost:8000`
- **worker**: Celery worker (single-process `--pool=solo`) – restart the service after code changes to pick them up
- **frontend**: Vite dev server via `pnpm --filter frontend dev --host 0.0.0.0 --port 4173` (exposed on `http://localhost:5173`)

## Volumes and Hot Reload
- Backend and worker mount `apps/backend/` plus shared `packages/common/` and `apps/backend/server_docs/`, so backend reloads automatically and can access local server documents. The worker needs a quick restart (`docker compose restart worker`) if you edit task code. The frontend sidebar auto-refreshes every 5 seconds; use the checkbox to pause if needed.
- Backend and worker mount `apps/backend/` plus shared `packages/common/` and `apps/backend/server_docs/`, so backend reloads automatically and can access local server documents. The worker needs a quick restart (`docker compose restart worker`) if you edit task code.
- Frontend mounts workspace manifests, `packages/common/`, and `apps/frontend/` to keep dependencies and source in sync with the host.

## Tips
- Add `WATCHFILES_FORCE_POLLING=true` to `apps/backend/.env` if you’re on macOS with aggressive file caching.
- To get auto-reload behaviour for the worker, run `watchfiles 'poetry run celery -A app.workers.celery_app.celery_app worker --loglevel=info --pool=solo' apps/backend/app` on your host, or install watchfiles in the container and adjust the command.
- Use `docker compose ... down` to stop containers, or `ctrl+c` to exit when running in the foreground.
- For production builds, continue using `infra/docker-compose.yml` on its own (no override).
