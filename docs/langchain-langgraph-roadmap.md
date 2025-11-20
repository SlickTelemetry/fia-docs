# LangChain / LangGraph Integration Roadmap

## Objective

Establish a resilient, testable orchestration layer for document processing that leverages LangChain/LangGraph while preserving the existing “summary-first, analyze-on-demand” experience.

## Phase 1 — Stabilize Current LLM Calls

1. Wrap existing summary and table-normalizer prompts in LangChain `Runnable` components with JSON parsing and retry handlers.
2. Add lightweight unit tests around the runnables using recorded responses to guard against prompt or schema regressions.
3. Create a health-check command that instantiates each runnable and executes a noop request to validate connectivity to the JSON LLM endpoint before jobs run.

## Phase 2 — Introduce LangGraph Workflow

1. Model the ingestion flow as a LangGraph `StateGraph` with nodes: `extract`, `summarize`, `await_review`, `analyze`, `schema_synthesis`.
2. Configure LangGraph persistence (e.g., Redis or Postgres checkpoint store) so the workflow can recover mid-document and expose node status.
3. Connect the “await_review” node to the frontend by emitting a pause signal and resuming the graph once the user requests deeper analysis.

## Phase 3 — Table Normalization Agent as LangChain Tool

1. Convert `normalize_table_with_llm` into a LangChain `StructuredTool` or runnable.
2. Add output validators (JSON schema, required keys, non-empty records) to short-circuit invalid responses and trigger automatic retries.
3. In LangGraph, fan out table normalization as a parallel branch with per-table nodes and consolidated logging/metrics.

## Phase 4 — Observability & Testing Harness ✅

1. ✅ Enable LangChain tracing/callbacks to capture inputs and outputs for debugging and analytics.
2. ✅ Add lightweight integration smoke tests that exercise the LangGraph pipeline (with a stubbed pipeline when Postgres is absent) and assert summaries/tables/schemas materialise.
3. ✅ Capture LangGraph run IDs, metrics, and node outcomes into the existing `agent_runs` payload for downstream introspection.

## Phase 5 — UX Enhancements Powered by Workflow State ✅

1. ✅ Expose workflow state endpoints so the UI can surface node-level status, timestamps, metrics, and errors.
2. ✅ Surface normalized table JSON in the review panel (preview + JSON download), highlighting when the agent falls back.
3. ✅ Extend the live progress stream with workflow metrics for audit history and quicker troubleshooting.

## Phase 6 — Preparation for Downstream Agents ✅

1. ✅ Persist normalized tables and schema outputs in dedicated storage keyed by workflow run IDs (`normalized_table_outputs`, `document_schema_snapshots`).
2. ✅ Wire the stored outputs into workflow progress payloads and the schema selection flow to unblock downstream extraction agents.
3. ✅ Provide a backfill script (`app/scripts/backfill_normalized_outputs.py`) to migrate legacy structural data into the new tables.

## Phase 7 — Downstream Extraction Automation ✅

1. ✅ Extraction artifacts loader (`app/services/extraction_loader.py`) packages normalized tables, schema snapshots, and selected proposals per document for Celery jobs.
2. ✅ `extraction_task` now orchestrates downstream agents, streams per-document progress, and persists structured outputs plus telemetry to `agent_outputs`.
3. ✅ `ExtractionAgentService` (`app/services/extraction_agents.py`) maps schema fields to normalized tables using heuristics with optional LLM refinement, producing confidence-scored records and source metadata.
4. 🔜 Expand automated validation (multi-schema tests, sampling QA) and tune LLM prompts once additional document types land.

## Initial Implementation Order

1. Phase 1 (wrap runnables + tests + health check).
2. Phase 3 (refactor table agent into LangChain tool) — unlocks reusable component for Phase 2.
3. Phase 2 (StateGraph) once basic tools are in place.
4. Phase 4 (observability/tests) tied closely to Phase 2 roll-out.
5. Phase 5 & 6 after workflow foundations are stable.
