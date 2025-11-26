# Prompt: Architect AI Document Intelligence Monorepo

You are Codex, designing a greenfield monorepo that hosts a Python backend and a React frontend. Produce a detailed, actionable implementation plan that covers architecture, tooling, data flow, and sequencing. Follow the instructions below exactly.

## High-Level Product Goal
- Accept many textual documents (PDF, DOCX, TXT, HTML snippets, etc.), profile each file, and detect common structural patterns across the batch.
- Present users with visual summaries that highlight shared sections and data fields, then offer candidate data models the system can extract.
- Allow users to select or edit preferred schemas; once confirmed, use AI agents to extract only the information that aligns with the chosen models and consolidate results for review and database storage.

## Monorepo Expectations
- Structure the repository as a single workspace with `apps/backend` (Python) and `apps/frontend` (React + Vite + TailwindCSS). Include shared packages (e.g., `packages/common`) for types, schema definitions, and API clients.
- Provide guidance on dependency management (e.g., Poetry or Hatch for Python, pnpm for JS) and top-level tooling (lint, test, CI).
- Outline environment configuration and secret management for both apps.

## Backend Requirements (Python)
- Select a framework (FastAPI or equivalent) that supports async I/O, modular routing, and WebSocket endpoints for real-time progress updates. Specify production server stack (e.g., Uvicorn + Gunicorn, or Hypercorn).
- Detail concurrency and scaling strategy to handle multiple simultaneous AI extraction jobs (background task queue, worker autoscaling, rate limiting).
- Recommend a relational database integration (PostgreSQL with SQLAlchemy/SQLModel or Prisma for Python) to persist:
  - Uploaded document metadata and text fingerprints.
  - Generated section maps, schema suggestions, and user selections.
  - Extraction jobs, agent outputs, and audit logs.
- Implement strict file handling:
  - Accept only whitelisted extensions.
  - Enforce MIME-type checks and file-size quotas.
  - Store files in a secure object store or ephemeral temp directory; never allow arbitrary file system writes.
  - Process test/sample documents in a dedicated namespace; reject uploads that fail validation.
- Design the AI service pipeline to support any text-like document:
  1. **Ingestion**: Convert input to normalized text, reconstruct tables/lists where possible, and compute structural features (headings, TOC markers, layout cues).
  2. **Document profiling**: Generate a section map using rule-based parsing plus a lightweight LLM call that labels each block with semantic categories (general terminology—avoid syllabus-specific names).
  3. **Schema synthesis**: Ask an LLM to propose JSON Schema fragments or Pydantic models representing data structures observed across documents (e.g., `policySummary`, `timeline`, `resourceList`).
  4. **User selection**: Persist schema proposals and expose them via API for the frontend to display/edit.
  5. **Targeted extraction**: Once the user locks in schemas, orchestrate specialized agents (LangChain, LlamaIndex, DSPy, or custom) that extract only fields belonging to each schema. Run agents concurrently per document, aggregate outputs, and compute confidence scores.
  6. **Consolidation**: Merge extracted data across documents, show cross-document similarities/differences, and prep final payloads for indexing (vector store + relational DB as needed).
- Describe how to encapsulate AI providers (OpenAI, Azure OpenAI, Gemini, or local models) behind a service interface to allow swapping models.
- Include observability: structured logging, tracing (OpenTelemetry), job metrics, and failure alerts.
- Suggest test strategy (unit tests for parsers, contract tests for API, integration tests with mocked LLMs, load tests for concurrent jobs).

## Frontend Requirements (React + Vite + TailwindCSS)
- Scaffold with the latest Vite React template, configure TailwindCSS, and enforce TypeScript, ESLint, and Playwright/Vitest.
- Create a minimal, responsive UI with the following flows:
  1. Upload multiple documents (drag-and-drop + status list).
  2. Show real-time progress via WebSocket status events (ingestion, profiling, schema synthesis, extraction).
  3. Visualize structural summaries: section taxonomy, tables detected, shared/unique sections across documents (charts or timelines can be minimal).
  4. Present proposed data models; allow users to compare variants, tweak fields, and select the canonical schema.
  5. Display extraction results grouped by schema, with confidence indicators and download/export actions.
- Recommend state management (Zustand, Redux Toolkit, or React Query + Zustand hybrid) and component abstractions shared with potential design system.
- Plan for localization readiness and accessibility (semantic HTML, keyboard navigation).

## Cross-Cutting Considerations
- Define API contracts (REST + WebSocket routes) and shared DTO/Schema packages used by both frontend and backend.
- Outline a streaming protocol for progress events (e.g., JSON messages containing job id, stage, percentage, message).
- Address security: auth (JWT or OAuth), per-user document isolation, rate limiting, secret storage, PCI compliance if needed.
- Provide a data privacy strategy (PII detection/removal, configurable retention, audit trails).
- Recommend infrastructure/deployment blueprint (Docker Compose for dev, Kubernetes or serverless containers for prod, managed Postgres, object storage such as S3/GCS).
- Note MLOps considerations if self-hosting models (resource allocation, caching embeddings, warm start).

## AI & Agentic Libraries to Consider
- LangChain with Runnable pipelines for modular agents.
- LlamaIndex for document chunking and retrieval augmentation.
- Open-source Tika or Unstructured for ingestion, backed by `unstructured` Python library.
- SpaCy or NLTK for heuristic NLP preprocessing.
- Redis or Postgres LISTEN/NOTIFY for pub/sub if not using dedicated message queues.
- Celery, Dramatiq, or `Arq` for background workers handling long-running AI jobs.
- Vector stores like pgvector, Weaviate, or Pinecone for semantic search across parsed content.

## Deliverables from Codex
- Repository layout diagram or table.
- Component-by-component plan with sequencing (what to build first, dependencies, parallelizable tracks).
- Library/tool choices with justifications and trade-offs.
- Risk register (technical and organizational) plus mitigations.
- Testing and observability strategy mapping.
- Optional stretch ideas (enterprise auth, collaborative schema editing, document diffing).

Produce the plan as a structured markdown document with sections, tables, and checklists so the engineering team can execute immediately. Ensure all terminology is document-agnostic (no syllabus-specific names). Include citations to relevant files/line-numbers from existing `docs/ai-extraction-overview.md` where insights informed the plan.
