# Structural Map Storage Plan

## Revision History

| Version | Date       | Notes                                                   |
|---------|------------|---------------------------------------------------------|
| v0.2    | 2025-10-29 | Added structural-map backfill script + vector index docs |
| v0.1    | 2025-10-29 | Added schema version 3 + raw artifacts                  |

## Goals

1. Make structural map payloads version-aware.
2. Persist the raw text artifact needed for downstream agents or reprocessing.
3. Provide a path to upgrade existing rows should the schema evolve again.

## Current State (Schema Version 3)

- `schema_version`: now set to `3` for every structural map created by the ingestion worker.
- `artifacts.raw_text_uri`: points to a UTF-8 text dump persisted via the storage backend.
- Tables and images remain embedded directly in the structural payload (`tables` / `images`) without separate artifact files.
- `context.artifacts`: mirrors the artifact references so prompts/agents can surface them without unpacking the entire payload.
- `agent_runs`: now includes `artifact_persistence` alongside table/vision/metadata runs.

### Storage Layout

```
<document_id>/artifacts/
  └── text/<uuid>.txt        # raw text dump
```

Each artifact uses the existing `DocumentStorage` abstraction, so deployments backed by S3/MinIO automatically inherit the new files.

## Next Steps

1. **Upgrade Path**  
   - Use `python -m app.scripts.backfill_structural_maps` to align existing rows with schema version 3 and retroactively persist raw text artifacts.  
   - Capture execution metrics (rows updated, artifacts created) in `progress.md` after each run.

2. **Artifact Integrity Checks**  
   - Extend ingestion tests to assert URIs exist and are readable.  
   - Emit metrics for missing artifact uploads vs. successful ones.

3. **Future Artifacts**  
   - Plan for OCR JSON, table CSV exports, and vision summaries as separate files if needed.

4. **Retention & Cleanup**  
   - Define lifecycle policies (e.g., object store prefixes, TTL) to prevent orphaned artifacts when documents are deleted.
