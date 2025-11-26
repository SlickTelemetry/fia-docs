# NiceGUI Frontend Integration Plan

## Goals & Success Criteria
- Introduce a Python-native UI, backed by NiceGUI, that mirrors the existing React experience without removing or modifying the current SPA.
- Reuse the existing FastAPI services, Celery workflows, and websocket progress stream; the NiceGUI layer must call the same `/api/v1/*` endpoints (or the services they wrap) to guarantee behavioural parity.
- Keep the surface accessible under a dedicated path (e.g. `/ui`), gated only by configuration so both frontends can co-exist during rollout.
- Provide parity for upload, batch lifecycle, document review, workflow diagnostics, schema selection, extraction download, server-staged ingestion, and live progress monitoring.

## Non-Goals
- Rewriting or deprecating the React/Vite frontend.
- Altering backend orchestration/business rules; NiceGUI should only consume them.
- Introducing a brand-new API surface. All new helpers stay internal to `app/nicegui`.

## Architecture Overview

### Deployment & Mounting
1. Add `nicegui` as a Poetry dependency; keep versions pinned in `pyproject.toml` / `poetry.lock`.
2. Create `app/nicegui/__init__.py` exposing `init_nicegui(app: FastAPI) -> None`.
3. Inside `init_nicegui`, configure `ui` pages, static theme overrides, and mount NiceGUI’s ASGI app at `/ui`. Expose a health check at `/ui/_status` for smoke tests.
4. Guard the mounting behind a settings flag `enable_nicegui: bool = True` so operators can disable it in constrained environments.

### Module Layout
```
app/nicegui/
├─ __init__.py            # hook & FastAPI mounting helpers
├─ config.py              # NiceGUI-specific settings (paths, refresh cadences)
├─ backend.py             # Thin façade over OrchestratorService & ProgressManager
├─ state.py               # Pydantic/dataclass models used by UI session state
├─ components/
│  ├─ layout.py           # Shared shell (header, grid) + routing registration
│  ├─ uploads.py          # Local upload widget & status list
│  ├─ server_docs.py      # Server directory tree + ingest button
│  ├─ documents.py        # Summaries table, workflow drawer, actions
│  ├─ progress.py         # Timeline + recent activity using progress stream
│  └─ schemas.py          # Schema proposal cards/table + selection flow
└─ tasks.py               # Background pollers (documents, extraction, schema refresh)
```
Each component only deals with UI rendering and dispatches to `backend.py` for data mutations.

### Data Access Strategy
- The NiceGUI layer instantiates its own `OrchestratorService` via existing dependency builders (`get_progress_manager`, `get_ingestion_service`). This keeps all calls in-process without HTTP hops.
- Reuse the Pydantic response models from `app.models.schemas` for strict typing and (de)serialisation.
- Extend `ProgressManager` with a simple async pub/sub (register/unregister listeners) so NiceGUI can subscribe to stage updates without opening a redundant websocket loop. The existing websocket endpoint will continue to work for the React app.

### State & Concurrency
- Define a `BatchSessionState` dataclass storing the active `batch_id`, uploads list, selected documents for analysis, schema selections, and cached payloads (document summaries, extraction outputs, workflow states).
- Store state per NiceGUI client via `ui.store` to isolate multiple browser sessions. Provide helper methods on the state object for mutating operations so UI callbacks stay thin.
- Background pollers (`asyncio.create_task`) live in `tasks.py`. Each poller watches one aspect (documents, schemas, extraction outputs) and writes into the shared state until cancelled (when the client disconnects or switches batches).

### Feature Parity Mapping
| React Feature | NiceGUI Implementation Notes |
| --- | --- |
| Create batch on-demand when uploading/ingesting | `BatchSessionState.ensure_batch()` wraps `OrchestratorService.create_batch` and reuses the ID across uploads & server-doc ingestion. |
| Drag-and-drop / multi-upload | Use NiceGUI’s `ui.upload` with `multiple=True`. Mirror progress table and errors. |
| Document summaries list with statuses & metrics | Render with `ui.table`. Row click opens workflow drawer showing summary metrics, normalized tables, extraction outputs, and download buttons (JSON downloads handled via NiceGUI’s `ui.download`). |
| Start analysis (entire batch or subset) | Provide batch-level and per-document actions calling `orchestrator.start_analysis`. Reflect queued/skipped/missing summary immediately. |
| Remove summary/reset review | Add row-level “Reset summary” button calling `orchestrator.remove_summary`. |
| Workflow/extraction detail view | Display summary metrics, analysis metrics, normalized tables, and extraction outputs. Provide download buttons using `ui.download` + `io.StringIO`. |
| Schema proposals and selection | Show document-level cards and unified schemas; allow toggling view (cards/table/json). Submit selection via `orchestrator.select_schema`. Enforce selection counts same as React. |
| Server-side document browser | Tree widget (NiceGUI `ui.tree`). Allows multi-select with ingest action. Auto-refresh toggle spawns/cancels polling task hitting `orchestrator.list_server_documents`. |
| Real-time progress timeline & recent activity | Subscribe to the new `ProgressManager` listener API. Render a stage summary grid + live feed list. Maintain latest ~40 events in state. |

### API & Model Reuse
- Import these models directly from `app.models.schemas`: `BatchCreateResponse`, `DocumentSummaryListResponse`, `DocumentWorkflowStateResponse`, `DocumentAnalysisResponse`, `SchemaProposalResponse`, `SchemaSelectionResponse`, `ServerDocumentTreeResponse`, `ExtractionResultsResponse`, `ProgressEvent`.
- Keep helper serialization functions for downloads inside `components/documents.py` (normalized tables / extraction payloads to JSON).

### Configuration & ENV
- Introduce `ENABLE_NICEGUI` (default `true`). Reference it in `.env.example` and backend README.
- Add optional tuning knobs in `app/nicegui/config.py` for polling intervals (documents, extraction, schema, server docs) to simplify testing/tuning.

## Implementation Phases

### Phase 0 – Tooling & Dependencies
1. Add `nicegui>=1.4` to `pyproject.toml` and run `poetry lock`.
2. Update backend README / `.env.example` with the new flag.

### Phase 1 – Backend Wiring
1. Implement `app/nicegui/backend.py` that instantiates `OrchestratorService` and exposes async helpers (`create_batch`, `upload_document`, `list_documents`, etc.).
2. Extend `ProgressManager` with listener registration (`add_listener`, `remove_listener`, `get_history`). Ensure this remains thread-safe and used by websocket broadcaster + NiceGUI tasks.
3. Create `app/nicegui/state.py` with dataclasses / helper methods (`BatchSessionState`, `UploadItem`, `ProgressSnapshot`).
4. Register NiceGUI with FastAPI inside `app.main` via `init_nicegui(app)`.

### Phase 2 – UI Shell & Shared Tasks
1. Build `components/layout.py` defining the `/ui` page function; include header, responsive grid (server docs | main | activity sidebar) mirroring the React layout.
2. Implement background poller utilities in `tasks.py` (document summaries poller, extraction poller, schema poller, server-doc refresh). Each task checks cancellation tokens tied to the client disconnect event.
3. Create progress listener task hooking into `ProgressManager` listener API and storing events in state.

### Phase 3 – Feature Panels
1. **Uploads Panel:** replicates drag/drop (NiceGUI `ui.upload`), displays upload list, and wires to `backend.upload_document`. Provide allowed extensions hint.
2. **Document Summaries Panel:** table with statuses; actions for `Start analysis` (all / selected) and `Reset summary`. Right-hand drawer shows workflow/extraction info and download buttons.
3. **Progress Timeline:** stage summary cards + live feed list fed by listener task.
4. **Schema Panel:** toggles between per-document/unified views, card/table/json modes, selection interactions, and submission button.
5. **Server Docs Sidebar:** tree view with multi-select, ingest button, status text, auto-refresh toggle.
6. **Recent Activity Sidebar:** display last N events from state; same styling cues as React (status dots, timestamps).

### Phase 4 – Polish & Documentation
1. Add README section (`apps/backend/README.md`) describing how to run the NiceGUI frontend (`uvicorn app.main:app`, navigate to `/ui`).
2. Update `docs/` or root README with mention of the new UI and its purpose.
3. Provide minimal smoke tests (FastAPI `TestClient`) to ensure mounting works when `ENABLE_NICEGUI` is toggled.
4. Manual test checklist covering every feature parity row.

## Testing Strategy
- **Unit/Integration**: cover `ProgressManager` listener additions and `backend.py` helper functions with targeted async tests.
- **Manual**: run backend locally, verify `/ui` replicates each feature (upload, server-ingest, schema selection, resets, downloads, progress events).
- **Regression**: confirm `/ws/jobs/{id}` and `/api/v1/*` endpoints behave identically for the React app (no changes except listener feature) by running existing frontend.

## Risks & Mitigations
- **State divergence between React & NiceGUI**: Mitigated by funnelling all mutations through the same services; no duplicate business logic.
- **Progress stream contention**: New listener API must be lightweight and non-blocking; use `asyncio.Queue` with bounded size per subscriber and drop stale events when needed.
- **UI responsiveness**: NiceGUI runs server-side; long-running Celery jobs could block UI actions. Keep callbacks async and offload heavy work to Celery (already true) while providing loading spinners in UI.
- **Deployment footprint**: NiceGUI pulls extra dependencies (Quasar, FastAPI). Confirm Docker image growth is acceptable; consider making the feature optional via `ENABLE_NICEGUI` if not needed in production.

## Timeline & Work Breakdown
1. Day 0.5: Dependencies + ProgressManager listener + backend helper scaffolding.
2. Day 1: Layout shell, upload panel, server docs sidebar, batch state wiring.
3. Day 1.5: Document summaries/extraction view + progress panel (listener tasks).
4. Day 2: Schema panel, submission flows, recent activity sidebar, polish.
5. Day 2.5: Documentation, smoke tests, manual parity checklist.

This plan keeps the NiceGUI layer isolated, guarantees same backend pathways, and provides a concrete roadmap for implementation without disturbing the existing React frontend.
