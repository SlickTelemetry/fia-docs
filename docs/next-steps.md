# Implementation Next Steps

1. **Wire persistence & job orchestration** ✅
   - SQLModel entities now model batches, documents, structural maps, schema proposals, extraction jobs, and agent outputs (`apps/backend/app/models/entities.py`).
- Initial Alembic migration captures the schema (`apps/backend/alembic/versions/0001_initial.py`); session helpers manage commits (`apps/backend/app/models/database.py`).
- FastAPI orchestrator writes to the database, validates uploads, persists files, and dispatches Celery jobs; workers update document/job status (`apps/backend/app/services/orchestrator.py`, `apps/backend/app/workers/tasks.py`).
- **Follow-ups**
  - [x] Swap local storage with S3/MinIO adapters while keeping validation logic (filesystem mode uses the auto-created `storage/incoming_documents` directory by default; set `STORAGE_BACKEND=local` to stick with it and hit `GET /api/v1/storage/documents` to inspect staged files).
  - [x] Expand Celery tasks with retry/backoff policies once real ingestion/profiling code lands.
  - [x] Provide a dev-mode compose override for live reload; see `docs/development-workflow.md`.

2. **Implement ingestion & profiling pipeline**
   - ✅ Normalization now streams uploads into the storage backend, extracts text via `unstructured`, and persists structural maps with heuristic section detection, including S3/MinIO download support for parsing (`apps/backend/app/services/ingestion.py`, `apps/backend/app/services/storage.py`, `apps/backend/app/workers/tasks.py`).
   - ✅ Rule-based heading detection and lightweight categorization power the initial structural map semantics (`apps/backend/app/services/profiling.py`); swap in LLM-assisted labeling later for richer metadata.
   - ✅ Emit detailed progress events through the WebSocket manager during ingestion and schema synthesis so the frontend timeline stays in sync (`apps/backend/app/workers/tasks.py`, `apps/backend/app/services/progress_stream.py`).

3. **Deliver schema synthesis & targeted extraction**
   - ✅ Generate baseline schema proposals from structural maps so users can review section-derived fields (`apps/backend/app/services/schema_synthesis.py`, `apps/backend/app/workers/tasks.py`); plan an LLM refinement pass once prompts are available.
   - ✅ Persist user selections, orchestrate downstream extraction agents that populate approved schemas, and stream per-document progress with confidence metrics (`apps/backend/app/services/extraction_agents.py`, `apps/backend/app/workers/tasks.py`).
   - ✅ Surface stored extraction datasets within the workflow panel (`apps/frontend/src/features/documents/DocumentSummariesPanel.tsx`, `apps/frontend/src/features/documents/useExtractionResults.ts`).
   - **Follow-ups**
     - [ ] Extend automated tests for multi-schema selections, empty-result handling, and API edge cases.
     - [ ] Add richer UI filters/exports for extraction results and compare outputs across documents.
