# Document Processing Pipeline

This document describes the complete pipeline for processing documents through the AI Document Intelligence system.

## Pipeline Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           DOCUMENT PROCESSING PIPELINE                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  PHASE 1: INGESTION & SUMMARY                                               │
│  ─────────────────────────────                                              │
│  Trigger: Adding documents from sidebar                                     │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  SUMMARY                                                             │   │
│  │  • Runs LangGraph workflow or fallback summarization                │   │
│  │  • Generates document summary and highlights                        │   │
│  │  • Sets document status to READY_FOR_ANALYSIS                       │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼                                        │
│  PHASE 2: ANALYSIS                                                          │
│  ─────────────────                                                          │
│  Trigger: User clicks "Analyze" on documents                                │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  INGESTION                                                           │   │
│  │  • Document processing begins                                       │   │
│  │  • Validates and prepares document for analysis                     │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  PROFILING                                                           │   │
│  │  • Derives document structure (tables, sections, blocks)            │   │
│  │  • Runs structural analysis agents                                  │   │
│  │  • Generates per-document schema proposals                          │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼ (automatic)                            │
│  PHASE 3: SCHEMA SYNTHESIS                                                  │
│  ─────────────────────────                                                  │
│  Trigger: Automatic after Phase 2 completes                                 │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  SCHEMA SYNTHESIS                                                    │   │
│  │  • Waits for all documents to complete analysis                     │   │
│  │  • Generates unified schema proposals across batch                  │   │
│  │  • Creates SchemaProposal records in database                       │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼ (manual)                               │
│  PHASE 4: EXTRACTION                                                        │
│  ───────────────────                                                        │
│  Trigger: User selects schemas and clicks "Extract"                         │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  EXTRACTION                                                          │   │
│  │  • Loads extraction artifacts                                       │   │
│  │  • Runs extraction agents against selected schemas                  │   │
│  │  • Stores AgentOutput records                                       │   │
│  │  • Sets batch status to COMPLETED                                   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Stages Reference

| Stage | Phase | Trigger | Description |
|-------|-------|---------|-------------|
| `summary` | 1 | Document added | Generates document summary and highlights |
| `ingestion` | 2 | "Analyze" clicked | Validates and prepares document for analysis |
| `profiling` | 2 | After ingestion | Derives structure, runs analysis agents |
| `schema_synthesis` | 3 | Auto after Phase 2 | Generates unified schema proposals |
| `extraction` | 4 | "Extract" clicked | Extracts data using selected schemas |

## Stage Events

Each stage emits progress events with the following structure:

```typescript
interface ProgressEvent {
  jobId: string;
  stage: string;
  status: "pending" | "processing" | "retrying" | "completed" | "failed";
  progress: number;      // 0-100
  message?: string;
  documentId?: string;
  timestamp: string;
  payload?: Record<string, unknown>;
}
```

## Code References

- **Celery Tasks**: `apps/backend/app/workers/tasks.py`
  - `summarize_document_task` (line 124) - Phase 1
  - `process_document_task` (line 246) - Phase 2
  - `generate_schemas_task` (line 449) - Phase 3
  - `extraction_task` (line 579) - Phase 4

- **Orchestrator**: `apps/backend/app/services/orchestrator.py`
  - `start_analysis` (line 419) - Triggers Phase 2

- **UI Components**:
  - Python: `apps/backend/app/nicegui/components/progress.py`
  - Frontend: `apps/frontend/src/features/progress/ProgressTimeline.tsx`
