# Schema Synthesis

The schema synthesis service generates structured schema proposals from document analysis output. It uses a two-tier approach with LLM-based generation as the primary method and heuristic extraction as a fallback.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                  SchemaSynthesisService                     │
├─────────────────────────────────────────────────────────────┤
│  propose_document_schemas()  │  propose_unified_schema()    │
│            ↓                 │            ↓                 │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              _generate_with_llm()                    │   │
│  │   • Summarizes documents → LLM prompt                │   │
│  │   • Claude generates schema proposals                │   │
│  │   • Normalizes & validates response                  │   │
│  └──────────────────────────────────────────────────────┘   │
│            ↓ (on failure)                                   │
│  ┌──────────────────────────────────────────────────────┐   │
│  │      _fallback_document() / _fallback_unified()      │   │
│  │   • Heuristic extraction from blocks, tables, etc.   │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

## Pipeline Integration

Schema synthesis occurs in two phases of the document processing pipeline:

| Phase | Task | Output |
|-------|------|--------|
| 2. Analysis | `process_document_task` | **Document-level schemas** |
| 3. Synthesis | `generate_schemas_task` | **Unified schemas** |

**Document-level schemas** are created per-document during analysis:
- Location: `apps/backend/app/services/document_pipeline.py:670`
- Triggered by: `schema_synthesis_service.propose_document_schemas(document_summary)`

**Unified schemas** are created after all documents complete:
- Location: `apps/backend/app/workers/tasks.py:449-575`
- Triggered by: `schema_synthesis_service.propose_unified_schema(document_structures, batch_context)`

---

## Pattern Detection

The service defines regex patterns to detect structured data in document content:

| Pattern | Purpose | Example |
|---------|---------|---------|
| `EMAIL_RE` | Email addresses | `user@example.com` |
| `PHONE_RE` | Phone numbers (international) | `+1 (555) 123-4567` |
| `DATE_RE` | ISO dates | `2024-01-15` |
| `DATETIME_RE` | ISO datetimes | `2024-01-15T14:30:00` |
| `CURRENCY_RE` | Currency values | `$1,234.56`, `EUR 500` |
| `KEY_VALUE_LINE_RE` | Inline key-value pairs | `Document No: ABC-123` |
| `IBAN_REGEX` | Bank account numbers | `DE89370400440532013000` |
| `TEXTUAL_DATE_PATTERNS` | Natural language dates | `15th January 2024` |
| `TEXTUAL_DATE_RANGE_RE` | Date ranges | `15-17 January 2024` |
| `DOCUMENT_REF_RE` | Document references | `Document No. XYZ-001` |
| `UPPERCASE_TITLE_RE` | Event titles | `2024 MONACO GRAND PRIX` |

### Format Hint Overrides

Special patterns trigger format/regex hints automatically:

| Hint Type | Format | Regex Pattern |
|-----------|--------|---------------|
| `iban` | `iban` | `^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$` |
| `swift` | `swift_code` | `^[A-Z0-9]{8}(?:[A-Z0-9]{3})?$` |
| `vin` | `vehicle_identification_number` | `^[A-HJ-NPR-Z0-9]{17}$` |
| `ssn` | `us_ssn` | `^\d{3}-\d{2}-\d{4}$` |
| `ein` | `us_ein` | `^\d{2}-\d{7}$` |

---

## LLM-Based Generation

The primary schema generation method uses Claude to intelligently create schemas.

### Step 1: Document Summarization

The `_summarize_documents()` method creates a compact representation for the LLM:

```python
{
    "title": "Document Name",
    "blocks": [
        {
            "heading": "Section Title",
            "category": "metadata",
            "excerpt": "First 400 characters...",
            "entities": [...],
            "hints": [...]
        }
        # Up to 8 blocks
    ],
    "tables": [
        {
            "header": ["Column1", "Column2"],
            "preview": [/* first 2 rows */],
            "page_number": 1
        }
        # Up to 5 tables
    ],
    "facts": ["fact1", "fact2", ...],  # Up to 10
    "image_summaries": [
        {
            "summary": "Chart showing...",
            "data_points": [...],
            "page_number": 2
        }
        # Up to 5 images
    ],
    "statistics": {
        "top_tokens": [...],  # Up to 10
        "entities": [...]     # Up to 10
    },
    "detections": {
        "emails": [...],       # Up to 10
        "phone_numbers": [...]  # Up to 10
    },
    "artifacts": {...},
    "agent_runs": [...]  # Up to 10
}
```

### Step 2: LLM Prompting

#### Document Mode

For single-document schemas, the system prompt instructs Claude to:
- Produce one or more JSON schema proposals tailored to that document
- Use section excerpts, table previews, key facts, image summaries, statistics, and detections
- Return `{"schema_proposals": [...]}`

#### Unified Mode

For cross-document schemas, the system prompt instructs Claude to:
- Analyze overlapping structure and shared entities across all documents
- Use `batch_context` to identify fields that generalize across the corpus
- Merge semantically identical fields (e.g., "vendor_name" and "supplier_name")
- Return `{"unified_schemas": [...]}`

### Step 3: Response Normalization

The LLM response is validated and normalized:
1. Verify `schema_proposals` or `unified_schemas` array exists
2. For each proposal, extract `title`, `confidence`, `fields`
3. Normalize each field via `_normalize_field()`
4. Clamp confidence to `[0.0, 1.0]`

---

## Heuristic Fallback

When the LLM fails or is unavailable, the service uses pattern-based extraction.

### Field Extraction Sources

#### A. Block Content (`_build_fields`)

**Inline Key-Value Extraction** (`_extract_inline_fields`):
```
Document No: ABC-123     →  { name: "document_no", sample_value: "ABC-123" }
Date: 15 January 2024    →  { name: "date", type: "date", sample_value: "2024-01-15" }
```

Matches lines using `KEY_VALUE_LINE_RE`:
```regex
^(?P<key>[A-Za-z0-9][\w\s/&().%-]{1,80}?)\s*(?:[:\-–—]\s+)(?P<value>.+)$
```

**Semantic Extraction** (`_extract_semantic_fields`):
- Event titles from uppercase patterns (`2024 MONACO GRAND PRIX`)
- Date ranges (`15-17 January 2024` → start/end dates)
- Document references (`Document No. XYZ`)
- First line as document/section title

#### B. Table Columns (`_build_fields_from_tables`)

For each table (up to 5):
1. Extract column names from header
2. Infer type from first row values
3. Mark fields as `required: true` (structured data)

```python
# Table with columns ["Driver", "Time", "Position"]
→ [
    { name: "driver", type: "string", category: "table" },
    { name: "time", type: "string", category: "table" },
    { name: "position", type: "integer", category: "table" }
]
```

#### C. Detections (`_build_fields_from_detections`)

Creates fields for detected patterns:

| Detection | Field Name | Format |
|-----------|------------|--------|
| Emails | `contact_email` | `email` |
| Phone numbers | `contact_phone` | regex pattern |

Detected values are stored as `enum_values` for reference.

---

## Type Inference

The `_infer_value_metadata()` method analyzes sample values to determine field types:

| Priority | Check | Resulting Type |
|----------|-------|----------------|
| 1 | Boolean literal (`true`/`false`) | `boolean` |
| 2 | Integer regex match | `integer` |
| 3 | Float regex match | `number` |
| 4 | ISO date (`YYYY-MM-DD`) | `date` |
| 5 | ISO datetime | `datetime` |
| 6 | Numeric date (`DD/MM/YY`) | `date` |
| 7 | Textual date (`15th January 2024`) | `date` |
| 8 | Email pattern | `string` + `format: email` |
| 9 | URL pattern | `string` + `format: uri` |
| 10 | Currency pattern | `number` + `unit: USD/EUR` |

---

## Field Enrichment

The `_enrich_field()` method adds metadata based on context:

### Title/Name-Based Inference

| Condition | Effect |
|-----------|--------|
| "email" in title/name | `format: email` |
| "url/uri/website" in title | `format: uri` |
| "date/deadline/due" in title | `type: date`, `format: iso-8601` |
| "time/timestamp" in title | `type: datetime`, `format: iso-8601` |
| name ends with "id" | `required: true` |

### Content-Based Detection

If field content contains:
- ISO date pattern → `type: date`
- ISO datetime pattern → `type: datetime`
- Email pattern → `format: email`

### Hint-Based Overrides

Special hints trigger format and regex assignments:
- IBAN hints → validate and normalize value
- Currency hints → set `unit` and convert type to `number`

---

## Field Deduplication and Merging

When the same field appears multiple times, `_merge_field_metadata()` combines them:

| Property | Merge Strategy |
|----------|----------------|
| `type` | Promote from `string` to more specific type |
| `format`, `unit`, `regex`, `description` | Fill if missing |
| `required` | Boolean OR (any `true` → `true`) |
| `nullable` | Boolean AND (any `false` → `false`) |
| `sample_value` | Keep first non-empty |
| `hints` | Merge unique entries |
| `enum_values` | Merge unique values |

---

## Confidence Scoring

| Mode | Formula |
|------|---------|
| LLM-based | Claude assigns score, clamped to `[0.0, 1.0]` |
| Document fallback | `min(0.9, 0.5 + 0.05 × field_count + 0.05 × unique_categories)` |
| Unified fallback | `min(0.85, 0.4 + 0.03 × field_count)` |

---

## Field Specification

Each generated field follows this structure:

```python
{
    # Required
    "name": "event_date",           # snake_case machine identifier
    "title": "Event Date",          # human-readable label
    "type": "date",                 # string|integer|number|boolean|date|datetime|enum|object|array

    # Common optional
    "category": "metadata",         # logical grouping
    "description": "The date...",   # context about the field
    "sample_value": "2024-01-15",   # extracted example value
    "required": True,               # must be present in extracted data
    "nullable": False,              # can be null/missing

    # Format hints
    "format": "iso-8601",           # email, uri, iso-8601, iban, swift_code, etc.
    "unit": "USD",                  # for numeric fields (currency, measurements)
    "regex": "^[A-Z]{2}\\d{2}...",  # validation pattern

    # Source tracking
    "source_section": "Header",     # which document section
    "hints": [                      # extraction metadata
        {"type": "inline_key_value", "value": "Event Date"},
        {"type": "semantic_extraction", "value": "event_date"}
    ],

    # For enum type
    "enum_values": ["Option A", "Option B"],

    # For array type
    "items": { /* nested field spec */ },

    # For object type
    "properties": [ /* array of nested field specs */ ]
}
```

---

## Data Model

Schema proposals are stored in the `schema_proposals` table:

```python
class SchemaProposal(SQLModel, table=True):
    id: str                          # Unique proposal ID
    batch_id: str                    # Reference to batch
    document_id: Optional[str]       # NULL for unified, populated for document-level
    title: str                       # Schema name
    confidence: float                # 0.0-1.0 confidence score
    definition: Dict[str, Any]       # JSON with "fields" array
    created_at: datetime
    updated_at: datetime
```

---

## API Integration

### Fetching Schemas

```
GET /api/v1/batches/{batch_id}/schemas
```

Returns all schema proposals for a batch, with `document_id` distinguishing document-level from unified proposals.

### Selecting Schemas for Extraction

```
POST /api/v1/batches/{batch_id}/schemas/select
Body: { "schema_ids": ["id1", "id2"] }
```

Creates an extraction job using the selected schema proposals.

---

## Source Files

| File | Purpose |
|------|---------|
| `apps/backend/app/services/schema_synthesis.py` | Core synthesis service |
| `apps/backend/app/services/schema_export.py` | Export to JSON Schema, Pydantic, TypeScript |
| `apps/backend/app/services/document_pipeline.py` | Document analysis orchestration |
| `apps/backend/app/workers/tasks.py` | Celery task definitions |
| `apps/backend/app/models/entities.py` | Database models |
| `apps/backend/app/nicegui/components/schemas.py` | NiceGUI frontend component |

---

## Architectural Improvements Roadmap

The current architecture is functional but has known limitations. This section outlines improvements organized by priority.

### Phase 1: Accuracy & Reliability

#### 1. Context Window Optimization

**Current Limitation:**
`_summarize_documents()` uses head truncation (`blocks[:8]`, `facts[:10]`). If critical data like "Total Amount" appears at the bottom of a 50-page document, the LLM never sees it.

**Proposed Solution: Key-Value RAG**
```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Chunk 1   │     │   Chunk 2   │     │   Chunk N   │
└──────┬──────┘     └──────┬──────┘     └──────┬──────┘
       │                   │                   │
       ▼                   ▼                   ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│ Extract Keys│     │ Extract Keys│     │ Extract Keys│
└──────┬──────┘     └──────┬──────┘     └──────┬──────┘
       │                   │                   │
       └───────────────────┼───────────────────┘
                           ▼
                  ┌─────────────────┐
                  │ Aggregate Keys  │
                  │ into LLM Prompt │
                  └─────────────────┘
```

- Split document into overlapping chunks
- Ask LLM to extract "Potential Key Fields" from each chunk independently
- Aggregate discovered keys into the final schema synthesis prompt

**Alternative: Map-Reduce Chain**
- Summarize page 1, pass summary context to page 2, continue through document
- Ensures context flows to the end without token limits

#### 2. Regex Validation Against Source Data ✅ IMPLEMENTED

**Status:** Implemented in `_validate_regex()` method.

**Problem Solved:**
The LLM or fallback proposes a regex (e.g., `^\d{3}-\d{2}$`), but previously there was no verification it matched the actual data until runtime extraction.

**Implementation:**
```python
def _validate_regex(
    self,
    pattern: str,
    sample_value: Any,
    *,
    field_name: str | None = None,
) -> str | None:
    """Validate a regex pattern against a sample value.

    Returns the pattern if valid, None if invalid or doesn't match.
    """
    # 1. Reject non-string or empty patterns
    if not pattern or not isinstance(pattern, str):
        return None

    # 2. Try to compile - catches syntax errors
    try:
        compiled = re.compile(pattern)
    except re.error as exc:
        logger.warning("Invalid regex pattern discarded", ...)
        return None

    # 3. If no sample, keep regex (can't validate)
    if sample_value is None:
        return pattern

    # 4. Test against sample - use search() for partial matches
    if compiled.search(str(sample_value)):
        return pattern

    # 5. Discard if it doesn't match its own source data
    logger.warning("Regex discarded - does not match sample value", ...)
    return None
```

**Called from:** `_normalize_field()` before adding regex to field spec.

**Behavior:**
- Invalid regex syntax → discarded with warning
- No sample value → kept (can't validate)
- Doesn't match sample → discarded with warning
- Matches sample → kept

#### 3. Semantic Type Inference ✅ IMPLEMENTED

**Status:** Implemented via `_apply_identifier_override()` method.

**Problem Solved:**
Type inference used a priority list (Boolean → Integer → Number → String). The value `"123"` became `integer`, but if the field is `suite_number`, it should remain `string` (you don't do math on suite numbers).

**Implementation:**
```python
# Field names containing these keywords remain string type even if value looks numeric
IDENTIFIER_KEYWORDS = frozenset({
    "id", "code", "number", "num", "no", "zip", "phone", "fax",
    "sku", "ref", "serial", "license", "plate", "badge", "pin",
    "postal", "extension", "ext", "room", "suite", "unit", "apt",
    "driver",  # FIA-specific: driver numbers are identifiers
})

def _apply_identifier_override(self, metadata, field_name, original_value):
    """Force numeric fields to string if field name suggests an identifier."""
    if not field_name or metadata.get("type") not in ("integer", "number"):
        return

    # Word boundary logic: "driver_number" matches, "enumerate" doesn't match "num"
    name_parts = set(field_name.lower().replace("-", "_").split("_"))
    if name_parts & IDENTIFIER_KEYWORDS:
        metadata["type"] = "string"
        metadata["sample_value"] = str(original_value)
```

**Called from:** `_infer_value_metadata()` after detecting integer/number types.

**Behavior:**
- `driver_number: 44` → `type: string`, `sample_value: "44"`
- `room_no: 101` → `type: string`, `sample_value: "101"`
- `total_count: 5` → `type: integer`, `sample_value: 5` (no override)
- `enumerate: 3` → `type: integer` (doesn't match "num" - word boundary check)

---

### Phase 2: The Heuristic Layer

#### 4. Replace Custom Regex with NER Models

**Current Limitation:**
Maintaining regex for IBAN, SSN, VIN, etc. (lines 15-79) is error-prone and doesn't handle edge cases like multi-line addresses or international format variations.

**Proposed Solution: Integrate Presidio or spaCy**
```python
from presidio_analyzer import AnalyzerEngine

class SchemaSynthesisService:
    def __init__(self, llm_client=None):
        self._llm_client = llm_client
        self._ner_analyzer = AnalyzerEngine()

    def _detect_entities(self, content: str) -> list[dict]:
        results = self._ner_analyzer.analyze(
            text=content,
            entities=["IBAN", "CREDIT_CARD", "PHONE_NUMBER", "EMAIL", "SSN"],
            language="en"
        )
        return [
            {"type": r.entity_type, "value": content[r.start:r.end], "score": r.score}
            for r in results
        ]
```

| Library | Strengths |
|---------|-----------|
| [Microsoft Presidio](https://github.com/microsoft/presidio) | Pre-trained PII detection, 50+ entity types, extensible |
| [spaCy NER](https://spacy.io/usage/linguistic-features#named-entities) | Fast, customizable pipelines, multi-language |
| [GLiNER](https://github.com/urchade/GLiNER) | Zero-shot NER, no predefined entity types |

#### 5. Improved Table Structure Detection

**Current Limitation:**
`_build_fields_from_tables()` assumes standard orientation (headers in first row, data below). Fails on transposed tables (headers in first column) or multi-row headers.

**Proposed Solution: Orientation Heuristics**
```python
def _detect_table_orientation(self, table: dict) -> str:
    """Detect if table is standard or transposed."""
    rows = table.get("structured_data", {}).get("rows", [])
    if len(rows) < 2:
        return "standard"

    # Calculate variance: unique values per row vs per column
    row_0_unique = len(set(str(v) for v in rows[0].values()))
    col_0_unique = len(set(str(row.get(list(row.keys())[0])) for row in rows))

    # If first column has more unique values, likely transposed
    # (headers on left, data flows right)
    if col_0_unique > row_0_unique * 1.5:
        return "transposed"

    return "standard"
```

Detection signals:
- **Row variance vs column variance** - High column-0 uniqueness suggests transposed
- **Repeating patterns** - Row 1 values like "Jan", "Jan", "Feb" suggest multi-row header
- **Data type consistency** - Columns should have consistent types; rows in transposed tables won't

---

### Phase 3: Output & Integration

#### 6. Standard Schema Export Formats ✅ IMPLEMENTED

**Status:** Implemented in `apps/backend/app/services/schema_export.py`

**Problem Solved:**
Output was a custom Python dict structure. Consumers had to write glue code to use schemas.

**Implementation:**
```python
from app.services.schema_export import export_schema, ExportFormat

# Single schema export
json_schema = export_schema(proposal, format="json_schema")
pydantic_code = export_schema(proposal, format="pydantic")
typescript_code = export_schema(proposal, format="typescript")

# Batch export
from app.services.schema_export import export_schemas_as_module
module_code = export_schemas_as_module(proposals, format="pydantic")
```

**Supported Formats:**

| Format | Output | Use Case |
|--------|--------|----------|
| `json_schema` | JSON Schema Draft 7 dict | API validation, OpenAPI specs |
| `pydantic` | Python code string | FastAPI request/response models |
| `typescript` | TypeScript code string | Frontend type safety |
| `internal` | Original dict | Internal processing |

**JSON Schema Output Example:**
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "Event Document",
  "type": "object",
  "required": ["event_date", "document_id"],
  "properties": {
    "event_date": {
      "type": "string",
      "format": "date",
      "title": "Event Date",
      "examples": ["2024-01-15"]
    },
    "document_id": {
      "type": "string",
      "pattern": "^DOC-\\d{6}$"
    }
  }
}
```

**Pydantic Output Example:**
```python
class EventDocument(BaseModel):
    event_date: date = Field(..., description="The date of the event")
    document_id: str = Field(..., pattern=r"^DOC-\d{6}$")
    status: Optional[Literal["Open", "Closed", "Pending"]] = None
```

**TypeScript Output Example:**
```typescript
export interface EventDocument {
  /** The date of the event */
  event_date: string;
  document_id: string;
  status?: "Open" | "Closed" | "Pending" | null;
}
```

**Features:**
- Nullable fields → `type: [T, "null"]` in JSON Schema, `Optional[T]` in Pydantic, `T | null` in TS
- Enum fields → `enum` array in JSON Schema, `Literal[...]` in Pydantic, union types in TS
- Regex patterns preserved across all formats
- Sample values exported as `examples`
- Nested objects/arrays supported

#### 7. Automatic Enum Detection

**Current Limitation:**
String fields with low cardinality (e.g., "Status" is always "Open", "Closed", or "Pending") remain as `type: string`.

**Proposed Solution: Cardinality-Based Enum Promotion**
```python
def _detect_enum_candidates(
    self,
    field_name: str,
    values_across_docs: list[str],
    threshold: int = 10
) -> dict | None:
    """Promote string field to enum if low cardinality."""
    unique_values = set(v for v in values_across_docs if v)
    total_occurrences = len(values_across_docs)

    # Conditions for enum promotion:
    # 1. Unique values ≤ threshold (default 10)
    # 2. At least 3 occurrences per unique value on average
    # 3. Not obviously free-text (average length < 50 chars)

    if (
        len(unique_values) <= threshold
        and total_occurrences >= len(unique_values) * 3
        and sum(len(v) for v in unique_values) / len(unique_values) < 50
    ):
        return {
            "type": "enum",
            "enum_values": sorted(unique_values),
            "cardinality": len(unique_values),
            "coverage": total_occurrences
        }

    return None
```

Apply during `propose_unified_schema()` when aggregating fields across documents.

---

### Implementation Priority

| Phase | Improvement | Effort | Impact | Status |
|-------|-------------|--------|--------|--------|
| 1.2 | Regex validation | Low | High - prevents runtime failures | ✅ Done |
| 1.3 | Semantic type inference | Low | Medium - better field types | ✅ Done |
| 3.6 | JSON Schema export | Medium | High - interoperability | ✅ Done |
| 3.7 | Enum detection | Medium | Medium - richer schemas | Pending |
| 2.5 | Table orientation | Medium | Medium - handles more table formats | Pending |
| 2.4 | NER integration | High | High - replaces brittle regex | Pending |
| 1.1 | Key-Value RAG | High | High - fixes truncation blindness | Pending |
