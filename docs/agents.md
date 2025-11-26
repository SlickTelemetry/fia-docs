# Agent Coding Guidelines

These instructions guide Codex (and any collaborating agents) when writing or refactoring code in this monorepo. Follow them alongside project-specific prompts (see `docs/ai-structured-monorepo-prompt.md`) and architectural notes (`docs/ai-extraction-overview.md`).

## 1. Architecture & Modularity
- Favor composable modules and clear interfaces. Each service (ingestion, profiling, schema synthesis, extraction, frontend UI) must live in its own package or folder with a single entry point.
- Share cross-cutting utilities (types, DTOs, config readers) via `packages/common` to avoid duplication.
- Keep business logic out of transport layers. For example, FastAPI routes should delegate to service classes or use-cases; React components should call hooks or services rather than embed data-fetching logic directly.
- Enforce separation of concerns: parsing vs. AI orchestration vs. persistence vs. presentation should be distinct layers.

## 2. Coding Standards
- Python: adopt Pydantic or dataclasses for DTOs, SQLAlchemy/SQLModel for persistence, and stick to type hints everywhere. Structure FastAPI apps with routers, dependency injection, and background task modules.
- React/TypeScript: use functional components, hooks, and clear state management (React Query + Zustand or Redux Toolkit). Keep components small; extract reusable UI primitives and domain-specific widgets.
- Write descriptive function and variable names; avoid abbreviations unless industry-standard.
- Include docstrings (Python) or JSDoc/TSDoc (TypeScript) for public functions, classes, and complex utilities.

## 3. Comments & Documentation
- Comment only when logic is non-obvious. Prefer a brief line above complex blocks explaining rationale or edge cases.
- Update service-level README files and the main docs when behavior changes. Every module should include:
  - Purpose and responsibilities.
  - Configuration/environment variables.
  - Key data flows or sequence diagrams when relevant.
- After finishing or reprioritizing work, immediately sync `docs/next-steps.md` (mark completed items, add new follow-ups) so planning always reflects the current state.
- Maintain API reference markdown (endpoints, request/response schemas, WebSocket event formats).

## 4. Testing Strategy
- Backend: cover parsers, schema generators, and AI orchestrators with unit tests; mock LLM clients. Add integration tests for API endpoints (FastAPI `TestClient`) and load tests for concurrent job handling.
- Frontend: write unit tests with Vitest, component tests with Testing Library, and end-to-end coverage with Playwright.
- Include fixtures for sample documents to ensure deterministic AI pipeline behavior (use recorded responses or stub providers).

## 5. AI & Agent Practices
- Encapsulate AI provider logic behind interfaces (e.g., `providers/base.py`, `providers/openai.py`). Enable model swapping without touching business logic.
- Log prompt, response metadata, and timing at debug level; never log PII or full document content in production.
- Implement circuit-breakers, retries with backoff, and rate limiting for long-running tasks.
- Before merging new extraction behavior, update documentation to show how it interacts with the structural understanding pipeline (`docs/ai-extraction-overview.md:40-46`).

## 6. Dev Experience & Tooling
- Enforce lint and formatting (e.g., Ruff/Black for Python, ESLint/Prettier for TS). Configure pre-commit hooks across the repo.
- Provide scripts for running backend, frontend, and workers locally (e.g., `make dev`, `pnpm run dev`, `poetry run uvicorn`).
- Keep `.env.example` files current with required environment variables and secrets placeholders.
- Document onboarding steps in a top-level `CONTRIBUTING.md` (install dependencies, run tests, start services).

## 7. Collaboration & Reviews
- Submit PRs with clear descriptions, screenshots for UI changes, and links to updated docs/tests.
- Reviewers should check adherence to these guidelines, ensure modularity, and verify test coverage.
- Avoid blocking commits with generated files; update lockfiles only when dependencies change.

By aligning on these practices, Codex agents can produce maintainable, scalable code that respects the project’s architecture and documentation standards.
