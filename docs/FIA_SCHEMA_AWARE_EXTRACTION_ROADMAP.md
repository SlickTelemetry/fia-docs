# FIA Schema-Aware Extraction Implementation Roadmap

This document outlines the implementation plan for enabling schema-aware extraction using the predefined FIA document schemas.

---

## Overview

The Schema-Aware extraction mode uses the comprehensive FIA document schemas defined in `FIA_DOCUMENT_EXTRACTION_SCHEMAS.md` to guide document extraction. Instead of synthesizing schemas on-the-fly, this mode:

1. **Classifies** the document type based on filename patterns and content
2. **Selects** appropriate predefined schemas (compositional approach)
3. **Extracts** data using schema-guided LLM prompts with strong field definitions
4. **Validates** extracted data against schema types and constraints

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        Schema-Aware Extraction Flow                      │
└─────────────────────────────────────────────────────────────────────────┘

     Document                  Schema Registry                    Extraction
    ┌─────────┐              ┌────────────────┐               ┌─────────────┐
    │  PDF    │──────────▶   │  FIA Schemas   │ ──────────▶   │  Schema-    │
    │ Upload  │              │  (15+ types)   │               │  Guided     │
    └─────────┘              └────────────────┘               │  Extraction │
         │                          │                          └─────────────┘
         │                          │                                 │
         ▼                          ▼                                 ▼
┌─────────────────┐      ┌─────────────────────┐          ┌─────────────────┐
│  Document       │      │  Schema Selection   │          │  Validated      │
│  Classification │─────▶│  (Header + Content  │─────────▶│  Output         │
│  (filename/LLM) │      │   + Signatures)     │          │  (typed JSON)   │
└─────────────────┘      └─────────────────────┘          └─────────────────┘
```

---

## Phase 1: Schema Registry

**Goal:** Load and manage FIA schemas as structured data the extraction system can use.

### 1.1 Create FIA Schema Models

**File:** `apps/backend/app/models/fia_schemas.py` (NEW)

```python
from enum import Enum
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field

class FIADocumentType(str, Enum):
    """Enumeration of all FIA document types with schema definitions."""
    ENTRY_LIST = "entry_list"
    PRACTICE_CLASSIFICATION = "practice_classification"
    QUALIFYING_CLASSIFICATION = "qualifying_classification"
    RACE_CLASSIFICATION = "race_classification"
    STARTING_GRID = "starting_grid"
    CHAMPIONSHIP_POINTS = "championship_points"
    INFRINGEMENT_DECISION = "infringement_decision"
    NO_FURTHER_ACTION = "no_further_action"
    PIT_LANE_SPEEDING = "pit_lane_speeding"
    SUMMONS = "summons"
    SCRUTINEERING_REPORT = "scrutineering_report"
    SELF_SCRUTINEERING = "self_scrutineering"
    RACE_SCRUTINEERING = "race_scrutineering"
    NEW_PU_ELEMENTS = "new_pu_elements"
    PU_ELEMENTS_USED = "pu_elements_used"
    NEW_RNCS = "new_rncs"
    RNCS_USED = "rncs_used"
    GEARBOX_EXCEPTION = "gearbox_exception"
    PARC_FERME = "parc_ferme"
    RACE_DIRECTOR_NOTES = "race_director_notes"
    RACE_DIRECTOR_NOTE = "race_director_note"
    PRE_RACE_PROCEDURE = "pre_race_procedure"
    POST_RACE_PROCEDURE = "post_race_procedure"
    POST_QUALIFYING_PROCEDURE = "post_qualifying_procedure"
    CURFEW_REPORT = "curfew_report"
    DELETED_LAP_TIMES = "deleted_lap_times"
    CIRCUIT_INFORMATION = "circuit_information"

class SchemaField(BaseModel):
    """Definition of a single field in an FIA schema."""
    name: str
    type: str  # string, number, boolean, array, object
    description: str
    required: bool = True
    format: Optional[str] = None  # e.g., "M:SS.sss" for lap times
    enum_values: Optional[List[str]] = None
    nested_fields: Optional[List["SchemaField"]] = None

class FIASchema(BaseModel):
    """Complete FIA schema definition."""
    schema_type: str  # e.g., "DocumentHeader", "Summons", "RaceResult"
    description: str
    fields: List[SchemaField]
    is_base_schema: bool = False  # True for DocumentHeader, Signature
    applies_to: Optional[List[FIADocumentType]] = None

class FIADocumentSchemaSet(BaseModel):
    """Set of schemas that apply to a specific document type."""
    document_type: FIADocumentType
    display_name: str
    filename_patterns: List[str]  # Regex patterns for matching
    content_indicators: List[str]  # Key phrases in document
    schemas: List[str]  # Schema type names to apply

SchemaField.update_forward_refs()
```

### 1.2 Create Schema Registry Service

**File:** `apps/backend/app/services/fia_schema_registry.py` (NEW)

```python
class FIASchemaRegistry:
    """Registry for FIA document schemas."""

    def __init__(self):
        self._schemas: Dict[str, FIASchema] = {}
        self._document_schemas: Dict[FIADocumentType, FIADocumentSchemaSet] = {}
        self._load_schemas()

    def _load_schemas(self):
        """Load all FIA schemas from configuration."""
        # Load base schemas (DocumentHeader, Signature)
        # Load all content schemas
        # Load document type mappings
        pass

    def get_schema(self, schema_type: str) -> Optional[FIASchema]:
        """Get a specific schema by type name."""
        pass

    def classify_document(
        self,
        filename: str,
        content_preview: Optional[str] = None
    ) -> Optional[FIADocumentType]:
        """Classify document type based on filename and content."""
        pass

    def get_schemas_for_document(
        self,
        document_type: FIADocumentType
    ) -> List[FIASchema]:
        """Get all schemas that apply to a document type."""
        # Always returns: [DocumentHeader, ContentSchema(s), Signature]
        pass

    def to_extraction_prompt(
        self,
        schemas: List[FIASchema]
    ) -> str:
        """Convert schemas to LLM extraction prompt."""
        pass
```

### 1.3 Schema Definition Files

**File:** `apps/backend/app/services/fia_schemas/` (NEW directory)

```
fia_schemas/
├── __init__.py
├── base_schemas.py      # DocumentHeader, Signature
├── classification.py    # Practice, Qualifying, Race
├── decisions.py         # Infringement, NoFurtherAction, Summons
├── technical.py         # PU, RNC, Scrutineering
├── procedural.py        # Pre/Post Race, Curfew
├── document_types.py    # Document type to schema mapping
└── registry.py          # FIASchemaRegistry implementation
```

---

## Phase 2: Document Classification

**Goal:** Automatically identify FIA document types from filenames and content.

### 2.1 Filename Pattern Matching

Implement the mapping from `FIA_DOCUMENT_EXTRACTION_SCHEMAS.md`:

| Pattern | Document Type |
|---------|---------------|
| `Entry List*` | ENTRY_LIST |
| `P1 Classification*` | PRACTICE_CLASSIFICATION |
| `P2 Classification*` | PRACTICE_CLASSIFICATION |
| `P3 Classification*` | PRACTICE_CLASSIFICATION |
| `*Qualifying Classification*` | QUALIFYING_CLASSIFICATION |
| `*Race Classification*` | RACE_CLASSIFICATION |
| `*Starting Grid*` | STARTING_GRID |
| `Championship Points*` | CHAMPIONSHIP_POINTS |
| `Infringement*` | INFRINGEMENT_DECISION |
| `Decision*` | INFRINGEMENT_DECISION or NO_FURTHER_ACTION |
| `Summons*` | SUMMONS |
| `*scrutineering*` | SCRUTINEERING_REPORT |
| `Self scrutineering*` | SELF_SCRUTINEERING |
| `New PU elements*` | NEW_PU_ELEMENTS |
| `PU elements used*` | PU_ELEMENTS_USED |
| `New RNCs*` | NEW_RNCS |
| `RNCs used*` | RNCS_USED |
| `Gearbox*RNC*` | GEARBOX_EXCEPTION |
| `*Parc Fermé*` | PARC_FERME |
| `Race Director's Event Notes*` | RACE_DIRECTOR_NOTES |
| `Race Director's Note*` | RACE_DIRECTOR_NOTE |
| `Pre-Race Procedure*` | PRE_RACE_PROCEDURE |
| `Post-Race Procedure*` | POST_RACE_PROCEDURE |
| `Post-Qualifying Procedure*` | POST_QUALIFYING_PROCEDURE |
| `Curfew*` | CURFEW_REPORT |
| `*Deleted Lap Times*` | DELETED_LAP_TIMES |
| `*Circuit Map*` | CIRCUIT_INFORMATION |

### 2.2 Content-Based Classification (Fallback)

When filename matching fails, analyze document structure:

```python
def classify_by_content(content: str) -> Optional[FIADocumentType]:
    """Classify document by analyzing content structure."""
    content_lower = content.lower()

    # Check for key indicators
    if "required to report to the stewards" in content_lower:
        return FIADocumentType.SUMMONS
    if "no further action" in content_lower and "decision" in content_lower:
        return FIADocumentType.NO_FURTHER_ACTION
    if "penalty" in content_lower and ("time penalty" in content_lower or "grid penalty" in content_lower):
        return FIADocumentType.INFRINGEMENT_DECISION
    # ... more patterns

    return None
```

### 2.3 LLM Classification (Final Fallback)

If pattern matching fails, use LLM to classify:

```python
CLASSIFICATION_PROMPT = """
Analyze this FIA Formula 1 document and classify it into one of these types:
{document_types}

Document content:
{content_preview}

Return only the document type key (e.g., "summons", "race_classification").
"""
```

---

## Phase 3: Schema-Guided Extraction

**Goal:** Use selected schemas to guide the LLM extraction with strong field definitions.

### 3.1 Update Extraction Agent

**File:** `apps/backend/app/services/extraction_agents.py`

Modify `ExtractionAgentService.extract()` for SCHEMA_AWARE mode:

```python
if extraction_mode == ExtractionMode.SCHEMA_AWARE:
    # 1. Get schema registry
    registry = get_fia_schema_registry()

    # 2. Classify document
    doc_type = registry.classify_document(
        filename=document.filename,
        content_preview=self._get_content_preview(document)
    )

    if doc_type is None:
        # Fall back to hybrid if classification fails
        logger.warning("Could not classify document; falling back to hybrid")
        # ... hybrid extraction

    # 3. Get applicable schemas
    schemas = registry.get_schemas_for_document(doc_type)

    # 4. Generate schema-aware extraction prompt
    extraction_prompt = registry.to_extraction_prompt(schemas)

    # 5. Run LLM extraction with schema guidance
    outcome = self._extract_with_fia_schemas(
        document=document,
        schemas=schemas,
        extraction_prompt=extraction_prompt,
    )

    outcome.strategy = "schema_aware_fia"
    outcome.metrics["document_type"] = doc_type.value
    outcome.metrics["schemas_applied"] = [s.schema_type for s in schemas]
    return outcome
```

### 3.2 Schema-Aware Extraction Prompt

```python
SCHEMA_AWARE_EXTRACTION_PROMPT = """
You are extracting structured data from an FIA Formula 1 {document_type} document.

## Document Content
{document_text}

## Schemas to Extract

### 1. DocumentHeader (always present)
{header_schema}

### 2. {content_schema_name}
{content_schema}

### 3. Signatures (always present)
{signature_schema}

## Instructions
1. Extract ALL fields defined in each schema
2. Use null for missing optional fields
3. Use exact field names as defined
4. Format dates as YYYY-MM-DD
5. Format times as HH:MM (24-hour)
6. Format lap times as M:SS.sss

## Output Format
Return a JSON object with this structure:
{{
  "document_type": "{document_type}",
  "header": {{ ... DocumentHeader fields ... }},
  "content": {{ ... {content_schema_name} fields ... }},
  "signatures": [ ... Signature array ... ]
}}
"""
```

### 3.3 Validation Layer

```python
class FIAExtractionValidator:
    """Validates extracted data against FIA schemas."""

    def validate(
        self,
        extracted: Dict[str, Any],
        schemas: List[FIASchema]
    ) -> ValidationResult:
        """Validate extracted data against schemas."""
        errors = []
        warnings = []

        for schema in schemas:
            for field in schema.fields:
                value = self._get_field_value(extracted, schema, field)

                if field.required and value is None:
                    errors.append(f"Missing required field: {field.name}")

                if value is not None:
                    # Type validation
                    if not self._validate_type(value, field.type):
                        errors.append(f"Invalid type for {field.name}")

                    # Format validation (lap times, dates, etc.)
                    if field.format and not self._validate_format(value, field.format):
                        warnings.append(f"Format mismatch for {field.name}")

                    # Enum validation
                    if field.enum_values and value not in field.enum_values:
                        warnings.append(f"Unexpected value for {field.name}: {value}")

        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
        )
```

---

## Phase 4: Storage & Integration

**Goal:** Store classified documents and schema-aware extraction results.

### 4.1 Database Extensions

**File:** `apps/backend/app/models/entities.py`

```python
class DocumentClassification(SQLModel, table=True):
    """Stores document classification results."""
    __tablename__ = "document_classifications"

    id: str = Field(default_factory=generate_id, primary_key=True)
    document_id: str = Field(foreign_key="documents.id", index=True)
    document_type: FIADocumentType
    confidence: float  # 0.0-1.0
    classification_method: str  # "filename", "content", "llm"
    schemas_applied: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=datetime.utcnow)
```

### 4.2 Update AgentOutput

Add schema-aware metadata to extraction outputs:

```python
class AgentOutput(SQLModel, table=True):
    # ... existing fields ...

    # New fields for schema-aware extraction
    fia_document_type: Optional[str] = None
    fia_schemas_used: Optional[List[str]] = Field(default=None, sa_column=Column(JSON))
    validation_result: Optional[Dict] = Field(default=None, sa_column=Column(JSON))
```

---

## Phase 5: UI Enhancements

**Goal:** Provide visibility into schema-aware extraction in the dashboard.

### 5.1 Schema Browser Component

**File:** `apps/backend/app/nicegui/components/fia_schemas.py` (NEW)

```python
def render_fia_schema_browser():
    """Browse available FIA document schemas."""
    with ui.card().classes("..."):
        ui.label("FIA Document Schemas").classes("text-lg font-semibold")

        # Schema type selector
        with ui.select(
            options=[t.value for t in FIADocumentType],
            label="Document Type"
        ).classes("w-full") as type_select:
            pass

        # Schema field display
        with ui.column().classes("w-full") as fields_display:
            # Dynamically show schema fields
            pass
```

### 5.2 Document Classification Display

Show which FIA schema was detected/applied for each document:

```python
def render_document_classification(document_id: str):
    """Display document classification and schema info."""
    classification = get_document_classification(document_id)

    if classification:
        with ui.row().classes("items-center gap-2"):
            ui.icon("description").classes("text-amber-400")
            ui.label(classification.document_type.value).classes("text-sm font-medium")
            ui.badge(f"{classification.confidence:.0%}").classes("bg-amber-500/20")
```

### 5.3 Extraction Mode Indicator

Update the extraction results display to show schema-aware info:

```python
# In extraction results panel
if result.payload.get("fia_document_type"):
    with ui.row().classes("items-center gap-2 mt-2"):
        ui.icon("schema").classes("text-amber-400")
        ui.label(f"FIA Schema: {result.payload['fia_document_type']}")
        schemas_used = result.payload.get("fia_schemas_used", [])
        for schema in schemas_used:
            ui.badge(schema).classes("bg-slate-700")
```

---

## Implementation Timeline

### Sprint 1: Foundation (Phase 1)
- [ ] Create FIA schema models (`fia_schemas.py`)
- [ ] Define base schemas (DocumentHeader, Signature)
- [ ] Define first 5 content schemas (Entry List, Classifications)
- [ ] Create schema registry service skeleton

### Sprint 2: Classification (Phase 2)
- [ ] Implement filename pattern matching
- [ ] Implement content-based classification
- [ ] Add LLM classification fallback
- [ ] Unit tests for classification

### Sprint 3: Extraction (Phase 3)
- [ ] Update extraction agent for schema-aware mode
- [ ] Create schema-to-prompt conversion
- [ ] Implement validation layer
- [ ] Define remaining content schemas (Decisions, Technical, Procedural)

### Sprint 4: Storage (Phase 4)
- [ ] Add DocumentClassification table
- [ ] Update AgentOutput with schema metadata
- [ ] Database migration
- [ ] Integration tests

### Sprint 5: UI (Phase 5)
- [ ] Create schema browser component
- [ ] Add classification display to documents
- [ ] Update extraction results display
- [ ] End-to-end testing

---

## Files to Create

| File | Purpose |
|------|---------|
| `app/models/fia_schemas.py` | Pydantic models for FIA schemas |
| `app/services/fia_schemas/__init__.py` | Schema definitions package |
| `app/services/fia_schemas/base_schemas.py` | DocumentHeader, Signature |
| `app/services/fia_schemas/classification.py` | Classification schemas |
| `app/services/fia_schemas/decisions.py` | Stewards decision schemas |
| `app/services/fia_schemas/technical.py` | Technical report schemas |
| `app/services/fia_schemas/procedural.py` | Procedural document schemas |
| `app/services/fia_schemas/registry.py` | FIASchemaRegistry service |
| `app/services/document_classifier.py` | Document classification service |
| `app/nicegui/components/fia_schemas.py` | Schema browser UI |

## Files to Modify

| File | Changes |
|------|---------|
| `app/services/extraction_agents.py` | Implement SCHEMA_AWARE extraction logic |
| `app/models/entities.py` | Add DocumentClassification, update AgentOutput |
| `app/nicegui/components/documents.py` | Add classification display |
| `app/nicegui/components/extraction_config.py` | Add schema browser link |

---

## Success Metrics

1. **Classification Accuracy**: >95% correct document type identification
2. **Extraction Coverage**: >90% of schema fields extracted successfully
3. **Validation Pass Rate**: >85% of extractions pass validation
4. **Performance**: Classification < 100ms, extraction < 5s per document

---

## Risks and Mitigations

| Risk | Mitigation |
|------|------------|
| New document types not in schemas | Graceful fallback to hybrid mode |
| Schema field changes between seasons | Version schemas by season/year |
| Complex nested structures | Flatten to single-level where possible |
| LLM hallucination in extraction | Validation layer with strict type checking |

---

*Roadmap created: December 2024*
*Based on FIA_DOCUMENT_EXTRACTION_SCHEMAS.md (15+ schema definitions)*
