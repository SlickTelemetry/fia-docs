# FIA Schema-Aware Extraction Implementation Progress

This document tracks the implementation progress of the Schema-Aware extraction feature.

---

## Status Overview

| Phase | Status | Progress |
|-------|--------|----------|
| Phase 1: Schema Registry | **Completed** | 100% |
| Phase 2: Document Classification | **Completed** | 100% |
| Phase 3: Schema-Guided Extraction | **Completed** | 100% |
| Phase 4: Storage & Integration | **Completed** | 100% |
| Phase 5: UI Enhancements | **Completed** | 100% |

---

## Phase 1: Schema Registry

**Goal:** Load and manage FIA schemas as structured data the extraction system can use.

### Tasks

| Task | Status | File(s) | Notes |
|------|--------|---------|-------|
| Create FIA schema Pydantic models | **Done** | `app/models/fia_schemas.py` | Core data models with enums, field types, validation |
| Define base schemas | **Done** | `app/services/fia_schemas/base.py` | DocumentHeader, Signature, WeatherConditions, RegulationReference |
| Define classification schemas | **Done** | `app/services/fia_schemas/classification.py` | Practice, Qualifying, Race, Sprint, Grid, Entry, Championship |
| Define decision schemas | **Done** | `app/services/fia_schemas/decisions.py` | Infringement, Summons, NFA, PitLaneSpeeding, DeletedLapTimes |
| Define technical schemas | **Done** | `app/services/fia_schemas/technical.py` | PU, RNC, Scrutineering (8 schemas + nested) |
| Define procedural schemas | **Done** | `app/services/fia_schemas/procedural.py` | ParcFerme, RaceDirector, Pre/Post Procedures, Curfew, Circuit |
| Create document type mapping | **Done** | `app/services/fia_schemas/document_types.py` | 28 document types with filename patterns & content indicators |
| Create FIASchemaRegistry | **Done** | `app/services/fia_schemas/registry.py` | Classification, schema lookup, prompt generation, validation |

### Files Created

| File | Lines | Description |
|------|-------|-------------|
| `app/models/fia_schemas.py` | ~280 | Pydantic models: FIADocumentType enum, SchemaField, FIASchema, validation |
| `app/services/fia_schemas/__init__.py` | ~30 | Package init with `get_registry()` singleton |
| `app/services/fia_schemas/base.py` | ~180 | Base schemas: DocumentHeader, Signature, Weather, Regulation |
| `app/services/fia_schemas/classification.py` | ~520 | Classification schemas: Practice, Qualifying, Race, Sprint, Grid, Entry, Points |
| `app/services/fia_schemas/decisions.py` | ~350 | Decision schemas: Infringement, Summons, NFA, PitLaneSpeeding, DeletedLapTimes |
| `app/services/fia_schemas/technical.py` | ~530 | Technical schemas: PU, RNC, Scrutineering (all variants) |
| `app/services/fia_schemas/procedural.py` | ~480 | Procedural schemas: ParcFerme, RaceDirector, Procedures, Curfew, Circuit |
| `app/services/fia_schemas/document_types.py` | ~320 | Document type mappings with filename patterns and content indicators |
| `app/services/fia_schemas/registry.py` | ~300 | FIASchemaRegistry service with classification and validation |

**Total: ~2,990 lines of schema definitions**

---

## Change Log

### 2024-12-29 - Phase 1 Completed

**Summary:** Complete implementation of FIA Schema Registry with 30+ schema definitions.

**Key Components:**

1. **Pydantic Models** (`app/models/fia_schemas.py`)
   - `FIADocumentType` enum with 28 document types
   - `FieldType` enum for schema field types
   - `SchemaField` model with extraction hints
   - `FIASchema` model with prompt generation
   - `DocumentClassificationResult` for classification output

2. **Schema Definitions** (`app/services/fia_schemas/`)
   - Base schemas: DocumentHeader, Signature
   - Classification: Practice, Qualifying, Race, Sprint, Grid, Entry, Championship
   - Decisions: Infringement, Summons, NFA, PitLaneSpeeding, DeletedLapTimes
   - Technical: PU Elements, RNCs, Scrutineering (8 schema types)
   - Procedural: ParcFerme, RaceDirector, Procedures, Curfew, Circuit

3. **FIASchemaRegistry Service** (`app/services/fia_schemas/registry.py`)
   - `classify_document(filename, content)` - Multi-stage classification
   - `get_schemas_for_document(doc_type)` - Schema lookup
   - `to_extraction_prompt(schemas)` - LLM prompt generation
   - `validate_extraction(data, schemas)` - Output validation

**Usage Example:**
```python
from app.services.fia_schemas import get_registry

registry = get_registry()

# Classify a document
result = registry.classify_document("Summons - Car 18.pdf")
# result.document_type = FIADocumentType.SUMMONS
# result.confidence = 0.95

# Get schemas for extraction
schemas = registry.get_schemas_for_document(result.document_type)
# [DocumentHeader, Summons, Signature]

# Generate extraction prompt
prompt = registry.to_extraction_prompt(schemas)
```

**Next Steps (Phase 2):**
- Connect classification metadata to schema-guided extraction prompts
- Validate and tune classification confidence thresholds on real FIA docs
- Expand fixture coverage for ambiguous decision/technical document names

---

## Phase 2: Document Classification

**Goal:** Automatically identify FIA document types from filenames and content, then use this context in schema-aware extraction mode.

### Tasks

| Task | Status | File(s) | Notes |
|------|--------|---------|-------|
| Integrate classification into extraction agent | **Done** | `app/services/extraction_agents.py` | `SCHEMA_AWARE` now classifies FIA document type before extraction |
| Add LLM fallback classification | **Done** | `app/services/fia_schemas/registry.py` | `classify_document(...)` now supports deterministic + LLM fallback |
| Add classification tests | **Done** | `tests/services/test_fia_schema_registry.py`, `tests/services/test_extraction_agents.py` | Added focused unit tests for filename + LLM fallback paths |

### Implementation Notes (2026-02-13)

- `SCHEMA_AWARE` mode now records classification metrics:
  - `fia_document_type`
  - `fia_classification_method`
  - `fia_classification_confidence`
  - `fia_schema_ids`
- Schema-aware LLM extraction now receives explicit FIA context payload:
  - classification result (json-safe)
  - selected schema IDs
  - generated schema prompt
- Classification order is now:
  1. filename patterns
  2. content indicators
  3. LLM fallback (if enabled)
  4. unknown fallback
- `content_preview` source for classification has been defined as:
  1. `StructuralMap.sections.preview` (ingestion-derived raw text preview, preferred)
  2. Workflow summary preview/state fallback
  3. Document summary text fallback

---

## Phase 3: Schema-Guided Extraction

**Goal:** Use selected FIA schemas to produce compositional extraction payloads and validate output quality.

### Tasks

| Task | Status | File(s) | Notes |
|------|--------|---------|-------|
| Implement schema-aware extraction path | **Done** | `app/services/extraction_agents.py` | Composed output now targets `header/content/signatures` |
| Add hybrid fallback behavior | **Done** | `app/services/extraction_agents.py` | Falls back when classification is UNKNOWN or LLM unavailable |
| Add extraction validation | **Done** | `app/services/extraction_agents.py`, `app/services/fia_schemas/registry.py` | Validation result attached to extraction payload |
| Expand extraction tests | **Done** | `tests/services/test_extraction_agents.py` | Covers composed path + fallback behaviors |

### Implementation Notes (2026-02-13)

- `SCHEMA_AWARE` mode now supports a dedicated composed extraction strategy:
  - strategy: `schema_aware_fia`
  - payload sections: `header`, `content`, `signatures`
- Validation is now executed against selected FIA schemas and attached to extraction output:
  - `validation.is_valid`
  - `validation.field_coverage`
  - `validation.errors[]`
  - `validation.warnings[]`
- When schema-aware extraction cannot be executed safely, system returns to the existing hybrid pipeline.

---

## Phase 4: Storage & Integration

**Goal:** Persist schema-aware metadata and expose it to downstream API/UI consumers.

### Tasks

| Task | Status | File(s) | Notes |
|------|--------|---------|-------|
| Add `DocumentClassification` storage model | **Done** | `app/models/entities.py` | Added dedicated persisted classification entity |
| Add DB migration for classification + extraction mode | **Done** | `alembic/versions/0006_schema_aware_metadata.py` | Adds `document_classifications` table and `batches.extraction_mode` |
| Add FIA metadata fields to `AgentOutput` | **Done** | `app/models/entities.py`, `alembic/versions/0007_agent_output_fia_metadata.py` | Adds document type, schemas used, method/confidence, validation result |
| Persist metadata in extraction output storage | **Done** | `app/services/extraction_orchestrator.py` | Writes both `AgentOutput` FIA fields and `DocumentClassification` rows |
| Expose metadata via extraction results API | **Done** | `app/models/schemas.py`, `app/services/orchestrator.py` | `AgentOutputPayload` now includes FIA metadata fields |

---

## Phase 5: UI Enhancements

**Goal:** Surface schema-aware classification and schema usage metadata in the NiceGUI interface.

### Tasks

| Task | Status | File(s) | Notes |
|------|--------|---------|-------|
| Show classification + schema metadata in document detail | **Done** | `app/nicegui/components/documents.py` | Displays type, method, confidence, schema IDs, validation summary |
| Add schema browser component for FIA registry | **Done** | `app/nicegui/components/fia_schemas.py`, `app/nicegui/components/layout.py` | Added interactive document-type schema browser with composition, patterns, indicators, and field-level view |
| Add extraction results panel enhancements | **Done** | `app/nicegui/components/extraction_results.py`, `app/nicegui/components/layout.py` | Added extraction-results insights panel with validation filters, metadata chips, and payload JSON preview |

---

## Schema Inventory

Based on `FIA_DOCUMENT_EXTRACTION_SCHEMAS.md`:

### Base Schemas (4)
| Schema | Status | Description |
|--------|--------|-------------|
| DocumentHeader | **Done** | Common header in all FIA documents |
| Signature | **Done** | Official signature block |
| WeatherConditions | **Done** | Track/weather conditions (nested) |
| RegulationReference | **Done** | Regulation citations (nested) |

### Classification Schemas (7 main + 12 nested)
| Schema | Status | Description |
|--------|--------|-------------|
| PracticeClassification | **Done** | P1, P2, P3 session results |
| QualifyingClassification | **Done** | Q1, Q2, Q3 session results |
| RaceClassification | **Done** | Race results with gaps, laps |
| SprintClassification | **Done** | Sprint race results |
| StartingGrid | **Done** | Grid positions with penalties |
| EntryList | **Done** | Driver/team entries |
| ChampionshipPoints | **Done** | Drivers & Constructors standings |

### Decision Schemas (5 main + 2 nested)
| Schema | Status | Description |
|--------|--------|-------------|
| InfringementDecision | **Done** | Penalty decisions |
| NoFurtherActionDecision | **Done** | NFA decisions |
| PitLaneSpeedingDecision | **Done** | Pit lane speeding fines |
| Summons | **Done** | Summons to stewards |
| DeletedLapTimes | **Done** | Track limits violations |

### Technical Schemas (8 main + 8 nested)
| Schema | Status | Description |
|--------|--------|-------------|
| NewPUElements | **Done** | New power unit components |
| PUElementsUsed | **Done** | PU usage per driver |
| NewRNCs | **Done** | New restricted components |
| RNCsUsed | **Done** | RNC usage per driver |
| GearboxAllocationException | **Done** | Gearbox exceptions |
| ScrutineeringReport | **Done** | Pre/Post session checks |
| SelfScrutineeringDeclaration | **Done** | Team declarations |
| RaceScrutineeringReport | **Done** | Race technical checks |

### Procedural Schemas (7 main + 6 nested)
| Schema | Status | Description |
|--------|--------|-------------|
| ParcFermeChanges | **Done** | Parc fermé modifications |
| RaceDirectorEventNotes | **Done** | Event-specific notes |
| RaceDirectorNote | **Done** | Director updates |
| PreRaceProcedure | **Done** | Pre-race schedule |
| PostRaceProcedure | **Done** | Post-race activities |
| PostQualifyingProcedure | **Done** | Post-qualifying activities |
| CurfewReport | **Done** | Curfew exceptions |
| CircuitInformation | **Done** | Track details |

**Total: 31 main schemas + 28 nested schemas = 59 schema definitions**

---

## Architecture Notes

### Directory Structure (Implemented)
```
apps/backend/app/
├── models/
│   └── fia_schemas.py          # Pydantic models for FIA schemas
└── services/
    └── fia_schemas/
        ├── __init__.py         # Package exports, get_registry()
        ├── base.py             # DocumentHeader, Signature, Weather, Regulation
        ├── classification.py   # Practice, Qualifying, Race, Sprint, Grid, Entry, Points
        ├── decisions.py        # Infringement, Summons, NFA, PitLaneSpeeding, DeletedLapTimes
        ├── technical.py        # PU, RNC, Scrutineering
        ├── procedural.py       # ParcFerme, RaceDirector, Procedures, Curfew, Circuit
        ├── document_types.py   # Document type enum & filename pattern mappings
        └── registry.py         # FIASchemaRegistry service
```

### Design Decisions

1. **Pydantic over dataclasses**: Using Pydantic for validation and JSON serialization
2. **Compositional schemas**: Every document uses `[Header + Content + Signatures]`
3. **Singleton registry**: Single instance via `get_registry()` for efficiency
4. **Extraction hints**: Each field has hints for column matching
5. **Multi-stage classification**: Filename patterns → Content indicators → LLM fallback
6. **Prompt generation**: Schemas can convert to LLM extraction prompts

### Key Features

- **59 total schema definitions** covering all FIA document types
- **28 document type mappings** with regex filename patterns
- **Content-based fallback** classification using key indicators
- **Field validation** with type checking and enum constraints
- **Coverage metrics** for extraction quality assessment

---

*Last updated: 2026-02-13*
*Current focus: All planned FIA schema implementation phases completed*
