# Pipeline Enhancements Progress

Status legend: `[x]` complete · `[~]` in progress · `[ ]` not started

- [x] **Capture richer structure during ingestion**
  - [x] Use `partition_pdf(strategy="hi_res")` and `partition_docx` with image/table extraction.
  - [x] Capture layout elements (bounding boxes, page numbers, tables, images).
  - [x] Include OCR fallback (via Unstructured hi_res strategy).
  - [x] Persist extracted images to durable storage (reference URIs plus previews).
- [x] **Enrich the structural map schema**
  - [x] Annotate payloads with `schema_version` and token statistics.
  - [x] Persist detected entities (spaCy) and semantic tags.
  - [x] Attach table/figure URIs for downstream use.
- [x] **Add specialized agents before schema synthesis**
  - [x] Table agent for structured JSON extraction from stored HTML.
  - [x] Vision agent for figure summarization.
  - [x] Metadata agent for pattern-based hints (IBAN, VIN, etc.).
- [x] **Provide better prompts/context to LLMs**
  - [x] Build fact-ranking module for per-document prompts.
  - [x] Aggregate cross-document stats for unified schemas.
  - [x] Include statistics, detections, artifacts, and agent histories in LLM payloads.
- [x] **Support agent orchestration**
  - [x] Define task graph and store agent outputs in structural map metadata.
  - [x] Track table, vision, and metadata agents per document.
- [x] **Make storage flexible**
  - [x] Introduce schema versioning/upgrade scripts for structural maps.
  - [x] Persist raw artifacts (OCR text, extracted images) alongside documents.
- [x] **Improve heuristics/fallbacks**
  - [x] Derive fallback fields from tables and pattern hints.
  - [x] Surface `regex`, `format`, `enum_values`, `unit` when LLM skipped.
- [x] **Testing & observability**
  - [x] Add unit coverage for schema heuristics and vector indexing.
  - [x] Log structural map statistics and agent success metrics.
- [x] **Vectorized retrieval**
  - [x] Index sections/tables/images via lightweight token store for similarity queries.
- [x] **Future-proofing for multimodal models**
  - [x] Persist artifact URIs for direct multimodal access.

## Change Log

- 2025-10-29: Captured layout metadata (tables/images) and added token statistics to structural maps.
- 2025-10-29: Persisted image/table artifacts to storage, added entity detection, parsed tables into structured JSON.
- 2025-10-29: Added metadata agent (patterns), context fact builder, and batch-level summaries.
- 2025-10-29: Integrated vision agent (google/gemma-3-12b) for image artifact summaries and wired results into structural maps.
- 2025-10-29: Introduced agent orchestrator metadata so table and vision runs are tracked within structural maps.
- 2025-10-29: Captured metadata pattern agent output metrics alongside table and vision runs in structural maps.
- 2025-10-29: Stored raw text artifacts per document and bumped structural map payloads to schema version 3.
- 2025-10-29: Expanded LLM prompts with statistics/detections/artifacts context and enhanced fallback heuristics.
- 2025-10-29: Logged ingestion metrics, added unit tests, and introduced a lightweight vector index for retrieval.
- 2025-10-29: Added structural-map backfill script for schema version upgrades.
