# Pipeline Enhancements Initiative

This folder tracks the ongoing work to evolve the ingestion and schema-generation pipeline so it can reason over multi-modal documents and produce richer schemas.

## Objectives

1. Capture richer structure during ingestion (high-resolution layout, OCR, table/image extraction).
2. Enrich the stored structural map schema with layout metadata, statistics, and tags.
3. Introduce specialized agents (tables, vision, metadata) that augment the structural map before schema synthesis.
4. Provide better prompts/context to LLMs by assembling ranked “facts” from the structural map and agent outputs.
5. Orchestrate post-ingestion agents using a lightweight task graph.
6. Version the structural-map payload and keep raw artifacts accessible for downstream agents.
7. Strengthen heuristic fallbacks using layout and metadata hints when LLMs are unavailable.
8. Improve testing and observability with golden documents and structured logging/metrics.
9. Add vector retrieval for context-aware schema generation and QA.
10. Future-proof for advanced multimodal models by retaining image/table URIs and artifact metadata.

See `progress.md` for the latest status and implementation notes.
