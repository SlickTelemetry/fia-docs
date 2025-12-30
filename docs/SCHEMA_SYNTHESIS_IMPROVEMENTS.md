# Schema Synthesis Improvements for FIA Documents

## Problem Discovery

While analyzing the FIA Entry List document (`Corrected Entry List_20210701_1800.pdf`), the schema synthesis produced malformed field names:

```
Field Name                                          Type      Sample
─────────────────────────────────────────────────────────────────────
y a i                                               STRING    FIA Formula 1 World Championsh
01                                                  DATE      2021-07-04
371 Guanyu Zhou 452 Roy Nissany 983 Callum Ilott   STRING    Alpine Renault Williams Racing
CHN ISR GBR Alpine F1 Team Williams Racing...       STRING    ...
```

**Expected schema for an Entry List:**
```
Field Name      Type      Description
───────────────────────────────────────
no              STRING    Driver number (e.g., 44, 77, 33)
driver          STRING    Driver's full name
nat             STRING    Nationality (3-letter code: GBR, FIN, NED)
team            STRING    Full team name
constructor     STRING    Constructor/engine supplier
```

## Root Cause Analysis

### 1. PDF Table Extraction Issues
The PDF extraction library (Unstructured) was not properly identifying table structure:
- Table headers were not detected or marked with `<th>` tags
- Data rows were being concatenated or misaligned
- The first data row was sometimes interpreted as headers

### 2. Schema Synthesis Accepted Bad Input
The schema synthesis service had no validation to reject obviously malformed field names:
- Very long names (concatenated data)
- Names with multiple data values combined
- Names that were clearly driver names, team names, or country codes

### 3. No Domain-Specific Intelligence
The system had no knowledge of FIA document structure:
- Entry lists have specific column patterns
- Classification results have different patterns
- Timing sheets have sector columns

## Solutions Implemented

### 1. FIA-Specific Table Header Patterns

Added known header patterns for common FIA document types:

```python
FIA_ENTRY_LIST_HEADERS = ["no", "driver", "nat", "team", "constructor", "chassis", "engine"]
FIA_CLASSIFICATION_HEADERS = ["pos", "no", "driver", "nat", "team", "time", "gap", "laps", "pts"]
FIA_STEWARDS_HEADERS = ["no", "driver", "competitor", "offence", "penalty", "reason"]
FIA_TIMING_HEADERS = ["pos", "no", "driver", "time", "gap", "s1", "s2", "s3", "speed"]
```

### 2. Data vs Header Detection

New function `_looks_like_data_not_header()` detects when "headers" are actually data:

| Pattern | Example | Reason |
|---------|---------|--------|
| Length > 40 chars | Long concatenated strings | Headers are short labels |
| Multiple spaces (>4) | "Max Verstappen GBR Red Bull" | Concatenated data |
| 3 uppercase letters | "GBR", "FIN", "NED" | Country codes are data |
| Full name pattern | "Lewis Hamilton" | Person names are data |
| Contains team keywords | "Racing", "Team", "F1" | Team names are data |

### 3. FIA Table Type Detection

New function `_detect_fia_table_type()` identifies table type from content:

```python
def _detect_fia_table_type(headers, rows):
    # Entry list: has driver/team/no columns
    # Classification: has pos/time/gap columns
    # Timing: has s1/s2/s3 sector columns
```

### 4. Automatic Header Inference

New function `_infer_fia_headers()` provides correct headers when detection finds bad ones:

| Table Type | Columns | Inferred Headers |
|------------|---------|------------------|
| entry_list | 5 | No, Driver, Nat, Team, Constructor |
| entry_list | 4 | No, Driver, Nat, Team |
| classification | 6 | Pos, No, Driver, Team, Time, Gap |
| timing | 7 | Pos, No, Driver, Time, S1, S2, S3 |

### 5. Field Name Validation

New function `_validate_field_name()` rejects garbage:

```python
def _validate_field_name(name: str) -> bool:
    # Reject if:
    # - Too short (< 2 chars)
    # - Too long (> 60 chars)
    # - Mostly digits (> 50% numbers)
    # - Too many words (> 8 words)
```

## Code Changes

### Files Modified

1. **`app/services/schema_synthesis.py`**
   - Added FIA header constants
   - Added `_looks_like_data_not_header()` function
   - Added `_detect_fia_table_type()` function
   - Added `_infer_fia_headers()` function
   - Added `_validate_field_name()` function
   - Updated `_build_fields_from_tables()` to use new detection
   - Updated `_normalize_field()` to validate names

## Expected Results

### Before (Broken)
```json
{
  "title": "Corrected Entry List_20210701_1800.pdf",
  "confidence": 0.90,
  "fields": [
    {"name": "y_a_i", "type": "string"},
    {"name": "01", "type": "date"},
    {"name": "371_guanyu_zhou_452_roy_nissany...", "type": "string"}
  ]
}
```

### After (Fixed)
```json
{
  "title": "Entry List",
  "confidence": 0.90,
  "fields": [
    {"name": "no", "type": "string", "title": "No"},
    {"name": "driver", "type": "string", "title": "Driver"},
    {"name": "nat", "type": "string", "title": "Nat"},
    {"name": "team", "type": "string", "title": "Team"},
    {"name": "constructor", "type": "string", "title": "Constructor"}
  ]
}
```

## FIA Document Types Reference

### Entry Lists
- **Purpose**: Lists all drivers eligible to compete
- **Columns**: No., Driver, Nat, Team, Constructor
- **Variants**: May include Chassis, Engine columns
- **Example**: `Corrected Entry List_20210701_1800.pdf`

### Classification Results
- **Purpose**: Race/qualifying results
- **Columns**: Pos, No, Driver, Team, Time, Gap, Laps
- **Variants**: May include Nat, Pts columns

### Timing Sheets
- **Purpose**: Lap times and sector splits
- **Columns**: Pos, No, Driver, Time, S1, S2, S3, Speed
- **Variants**: May have more sector columns

### Stewards Decisions
- **Purpose**: Incident reports and penalties
- **Columns**: No, Driver, Competitor, Offence, Penalty
- **Common patterns**: "Doc XX - Description" numbering

## Future Improvements

1. **Learn from corrections**: Store user corrections to improve detection
2. **Vision-based extraction**: Use LLM vision to parse PDF tables directly
3. **More document types**: Add patterns for technical regulations, bulletins
4. **Confidence scoring**: Lower confidence when using inferred headers
5. **Multi-table documents**: Better handling of multiple tables per document
