# AI Document Intelligence Monorepo – Build Plan

## 1. Product Scope & Principles
- Consolidate ingestion → structural profiling → schema synthesis → targeted extraction, keeping terminology document-agnostic. Structural analysis requirements align with the earlier outline for section mapping, layout capture, and dynamic schema generation (`docs/ai-extraction-overview.md:40-46`).
- Deliver a developer-friendly monorepo with clear boundaries, robust tooling, and real-time UX feedback.
- Prioritize security, observability, and repeatable automation from the first iteration.

## 2. Repository Layout

| Path | Purpose | Notes |
| --- | --- | --- |
| `/apps/backend` | FastAPI service, background workers, provider adapters | Async-first, WebSocket support, orchestrates AI pipeline |
| `/apps/frontend` | React + Vite + Tailwind app | Document upload UI, real-time status, schema selection |
| `/packages/common` | Shared types, DTOs, schema definitions, API client | Published as internal workspace package |
| `/infra` | IaC templates (Docker Compose, Kubernetes manifests, Terraform stubs) | Enables reproducible environments |
| `/docs` | Architecture notes, prompts, operational guides | Maintain `docs/agents.md`, `docs/ai-extraction-overview.md`, plan updates |
| `/scripts` | Helper CLIs (bootstrap, lint, data fixtures) | Python + Node entrypoints |

Monorepo tooling: use `pnpm` workspaces (root `package.json`) and Python Poetry with a shared virtualenv per app (`apps/backend/pyproject.toml`). Continuous integration lives under `.github/workflows`.

## 3. Tooling & Dependency Strategy
- **Backend**: FastAPI, SQLModel (PostgreSQL), Celery + Redis (or Dramatiq) for background jobs, LangChain core for agent orchestration, Unstructured for parsing, Pydantic v2 for schemas, httpx + tenacity for resilient LLM calls.
- **Frontend**: Vite (latest), React 18 + TypeScript, TailwindCSS, React Query, Zustand, Socket.IO client, D3 or Recharts for minimal visualizations.
- **Shared**: JSON Schema definitions (Ajv-compatible), OpenAPI generation via FastAPI, shared TypeScript SDK derived from OpenAPI (via Orval or openapi-typescript).
- **Quality**: Ruff + Black + Pytest; ESLint + Prettier + Vitest + Playwright. Pre-commit hooks orchestrated with `pre-commit`.
- **Secrets/Config**: `.env` per app + Doppler/EnvKey support; use Pydantic Settings & Vite environment files.

## 4. Backend Architecture Plan
1. **Service Skeleton**
   - FastAPI app with routers: `ingestion`, `profiling`, `schemas`, `extraction`, `stream`.
   - Uvicorn for dev; Gunicorn + Uvicorn workers in prod.
   - WebSocket endpoint for progress events (Socket.IO or bare websockets).
2. **Data Layer**
   - PostgreSQL via SQLModel, Alembic migrations.
   - Tables: `documents`, `batches`, `structural_maps`, `schema_suggestions`, `extraction_jobs`, `agent_outputs`, `users`.
3. **Storage & Validation**
   - Upload endpoint writes to S3-compatible bucket or local MinIO in dev.
   - Validate file extension, MIME type, size; compute hash to prevent duplicates.
4. **AI Pipeline Modules**
   - **Ingestion**: wrappers around `unstructured` + PDFMiner; convert to normalized text & structured artifacts.
   - **Profiling**: rule-based section detection + LLM labeling job referencing section mapping approach (`docs/ai-extraction-overview.md:40-46`).
   - **Schema Synthesis**: LLM call producing JSON Schema fragments stored in DB.
   - **Extraction Agents**: LangChain multi-agent executor per selected schema; specialized tools for tables, timeline detection.
   - **Consolidation**: aggregator service computing similarities, final payload for frontend + DB.
5. **Concurrency & Workers**
   - Celery workers consume ingestion/profiling/extraction tasks; Redis broker & result backend.
   - Rate limiting per user; allow job cancellation.
6. **Observability**
   - Structlog + OpenTelemetry instrumentation; Prometheus metrics; Sentry for tracing.
7. **Testing**
   - Pytest with fixtures for sample docs, recorded LLM responses (VCRpy). Integration tests using TestClient; load testing via Locust.

## 5. Frontend Architecture Plan
1. **Setup**
   - Vite + React + TS + Tailwind; configure PostCSS + autoprefixer.
   - Project structure: `src/components`, `src/pages`, `src/features`, `src/store`, `src/services`.
2. **Key Views**
   - **Upload Workspace**: drag-and-drop, file list with validation results.
   - **Progress Dashboard**: WebSocket-driven timeline with statuses (ingestion → profiling → schema synthesis → extraction).
   - **Structure Explorer**: display section taxonomy, table summaries, similarities across documents (simple graphs/charts).
   - **Schema Selection**: compare alternative models, allow rename/field toggles.
   - **Results View**: show extracted data grouped by schema, download/export buttons.
3. **State Management**
   - React Query for server cache; Zustand for client UI state; use React Hook Form for schema editing.
4. **Comms Layer**
   - REST client generated from OpenAPI via shared package; WebSocket hooks using Socket.IO.
5. **Testing & Accessibility**
   - Vitest + Testing Library for components; Playwright flows for uploads. Enforce semantic HTML, keyboard focus, internationalization hooks.

## 6. Shared Packages & API Contracts
- Define DTOs & schemas in `packages/common` using TypeScript + JSON Schema.
- Auto-generate TypeScript SDK and Python models from shared schema definitions to ensure parity.
- Streaming protocol: `{ jobId, stage, progress, message, timestamp, payload }`.

## 7. Data Flow Overview
1. User uploads multiple files → backend validates, stores metadata (`documents`) and enqueues ingestion jobs.
2. Ingestion workers parse text + structural artifacts → store `structural_maps`.
3. Profiling job labels sections, identifies similarities across batch; results stored and streamed to client.
4. Schema synthesis job produces candidate models; API returns them for user selection.
5. User selects schema(s) → backend persists decision and triggers targeted extraction agents.
6. Extraction jobs populate `agent_outputs`, aggregator merges results, computes cross-document summaries, stores final dataset for review/export.

## 8. Execution Roadmap

| Phase | Focus | Deliverables |
| --- | --- | --- |
| Phase 0 | Repo bootstrap | Monorepo scaffold, pnpm workspace, Poetry setup, Docker Compose baseline |
| Phase 1 | Backend foundations | FastAPI app, DB models/migrations, upload validation, job queue skeleton |
| Phase 2 | Frontend foundations | Vite/Tailwind scaffold, upload UI, REST client, basic WebSocket listener |
| Phase 3 | AI pipeline MVP | Ingestion + profiling modules, minimal schema suggestions, real-time updates |
| Phase 4 | Extraction agents | LangChain agent orchestration, consolidation logic, UI for schema selection/results |
| Phase 5 | Hardening | Tests, observability, security pass, documentation, deployment scripts |

Parallelizable work: backend & frontend scaffolding once repo is ready; AI pipeline components can progress after ingestion module defined.

## 9. Library Choices & Trade-offs
- **FastAPI vs. Django**: FastAPI chosen for async support and native WebSocket integration.
- **Celery vs. Dramatiq**: Celery is mature with ecosystem support; Dramatiq lighter but less tooling. Default to Celery with option to switch.
- **LangChain vs. custom orchestration**: LangChain accelerates agent prototyping; keep interfaces abstract to swap for lightweight custom pipeline if overhead becomes an issue.
- **Socket.IO vs. native WS**: Socket.IO simplifies reconnection and fallbacks; slightly higher overhead but reduces custom plumbing on frontend.
- **SQLModel**: Combines Pydantic + SQLAlchemy, lowering boilerplate; maintain migrations via Alembic.

## 10. Risk Register

| Risk | Impact | Mitigation |
| --- | --- | --- |
| LLM cost/latency spikes | Slows pipeline, increases spend | Cache embeddings, batch tasks, enable provider fallback, monitor usage |
| Complex schema reconciliation | User confusion selecting models | Provide visual diff, allow schema editing, fallback templates |
| Large file processing timeouts | Jobs fail, user frustration | Chunk processing, background queue, progress updates, size limits |
| Data privacy concerns | Compliance issues | PII detection, configurable retention, audit trail, encryption at rest/in transit |
| Tooling complexity | Onboarding friction | Comprehensive docs, scripts, containerized dev env |

## 11. Testing & Observability Checklist
- [ ] Pytest suite with coverage thresholds; VCRpy fixtures for LLM calls.
- [ ] Vitest/Playwright pipelines in CI.
- [ ] Pre-commit hooks enforced.
- [ ] OpenTelemetry traces exported to Jaeger/Tempo.
- [ ] Prometheus/Grafana dashboards; alerts for queue depth, job failures.
- [ ] Synthetic upload tests in staging.

## 12. Stretch Goals
- Enterprise auth (SAML/OIDC), per-organization data silos.
- Collaborative schema editing with real-time cursors.
- Document diffs highlighting structural drift between terms/versions.
- Vector-powered semantic search across processed corpora.

## 13. Next Actions
- Bootstrap monorepo structure (`Phase 0`).
- Initialize backend & frontend apps with baseline tooling.
- Implement ingestion/profiling modules aligned with structural understanding requirements (`docs/ai-extraction-overview.md:40-46`).
