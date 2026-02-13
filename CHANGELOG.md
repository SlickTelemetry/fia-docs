# FIA Schema Implementation Changelog

Tracks incremental implementation work for FIA schema-aware extraction.

## 2026-02-13

### 10:16 PST
- Initialized changelog for FIA schema implementation work.
- Confirmed current status from `/docs/fia-document-categories/FIA_SCHEMA_IMPLEMENTATION_PROGRESS.md`.
- Planned first implementation slice: Phase 2 classification integration into extraction flow.

### 10:17 PST
- Implemented FIA document classification integration in `SCHEMA_AWARE` extraction mode.
- Added LLM fallback classification path to `FIASchemaRegistry.classify_document(...)`.
- Added schema-aware extraction metrics (document type, method, confidence, schema IDs).
- Added schema-aware context payload for LLM-assisted extraction refinement.

### 10:19 PST
- Added unit tests for FIA classification registry fallback behavior.
- Added unit tests for schema-aware extraction classification metrics and LLM fallback.
- Updated implementation progress document to mark Phase 2 as in progress with completed tasks.

### 11:08 PST
- Confirmed `content_preview` strategy for FIA classification:
  - Prefer ingestion-derived text preview from `StructuralMap.sections.preview`.
  - Fall back to workflow summary preview/state.
  - Fall back to stored document summary text.

### 11:09 PST
- Extended `DocumentExtractionDTO` with `content_preview`.
- Implemented loader-side preview selection in `load_extraction_artifacts(...)` using the confirmed source hierarchy.
- Added extraction loader test coverage for structural-map based preview propagation.

### 11:10 PST
- Plumbed `content_preview` from extraction orchestrator into `ExtractionAgentService.extract(...)`.
- Updated schema-aware classification to prioritize propagated preview over table-derived fallback.
- Added test assertion that schema-aware LLM classification receives the propagated preview context.

### 11:16 PST
- Implemented composed FIA schema-aware extraction path that produces `header/content/signatures`.
- Added explicit hybrid fallback path for schema-aware mode when classification is `UNKNOWN`.
- Added explicit hybrid fallback path for schema-aware mode when no LLM client is available.
- Added unit coverage for schema-aware fallback behavior and composed payload extraction.

### 11:17 PST
- Wired schema validation into composed FIA extraction via `FIASchemaRegistry.validate_extraction(...)`.
- Added `validation` payload support in extraction outcomes for schema-aware responses.
- Added metrics for validation status, coverage, and error/warning counts.

### 11:25 PST
- Added `DocumentClassification` SQLModel entity for persisted classification metadata.
- Added Alembic migration `0006_schema_aware_metadata.py`:
  - creates `document_classifications` table
  - adds missing `batches.extraction_mode` column and enum type

### 11:26 PST
- Added FIA metadata columns to `agent_outputs` model and migration `0007_agent_output_fia_metadata.py`.
- Updated extraction output storage to persist:
  - `fia_document_type`, schema IDs, classification method/confidence
  - validation result JSON
- Added persistence wiring for `DocumentClassification` rows during extraction output storage.
- Exposed FIA metadata fields in extraction result API payloads.

### 11:28 PST
- Updated NiceGUI document detail panel to display schema-aware extraction metadata:
  - FIA document type
  - classification method/confidence
  - schemas used
  - validation status and coverage
- Added extraction output refresh/caching for document-level UI metadata rendering.
- Updated DB-backed extraction orchestrator test fixture to create an `ExtractionJob` row for FK correctness.

### 11:31 PST
- Removed React frontend service from Docker Compose (`infra/docker-compose.yml`, `infra/docker-compose.dev.yml`).
- Removed frontend Docker build file (`infra/dockerfiles/frontend.Dockerfile`).
- Updated root and backend READMEs to document NiceGUI as the active UI path.
- Updated root `package.json` `dev` script to point users to backend NiceGUI.
- Removed stale `apps/frontend/` ignore entry from `.gitignore`.

### 11:35 PST
- Added FIA schema browser panel in NiceGUI:
  - New component: `apps/backend/app/nicegui/components/fia_schemas.py`
  - Dashboard integration in `apps/backend/app/nicegui/components/layout.py`
- Added document-type inspection support for:
  - schema composition IDs
  - filename patterns
  - content indicators
  - field-level schema details

### 11:37 PST
- Added extraction-results insights panel in NiceGUI:
  - New component: `apps/backend/app/nicegui/components/extraction_results.py`
  - Dashboard integration in `apps/backend/app/nicegui/components/layout.py`
- Added extraction-result visualization capabilities:
  - validation status filtering
  - FIA metadata chips (document type, method, confidence, strategy)
  - schema usage chips
  - validation coverage/error/warning summary
  - payload JSON preview panel

### 11:39 PST
- Updated implementation status document to reflect completion:
  - Phase 3 marked Completed (100%)
  - Phase 4 marked Completed (100%)
  - Phase 5 marked Completed (100%)
- Updated Phase 5 task table entries to Done with concrete file references.
