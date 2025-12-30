"""FIA Document Schema Models.

This module defines Pydantic models for FIA Formula 1 document schemas,
enabling schema-aware extraction with strong typing and validation.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field


# =============================================================================
# Document Type Enumeration
# =============================================================================


class FIADocumentType(str, Enum):
    """Enumeration of all FIA document types with schema definitions."""

    # Entry & Points
    ENTRY_LIST = "entry_list"
    CHAMPIONSHIP_POINTS = "championship_points"

    # Classifications
    PRACTICE_CLASSIFICATION = "practice_classification"
    QUALIFYING_CLASSIFICATION = "qualifying_classification"
    SPRINT_CLASSIFICATION = "sprint_classification"
    RACE_CLASSIFICATION = "race_classification"

    # Grid
    STARTING_GRID = "starting_grid"

    # Stewards Decisions
    INFRINGEMENT_DECISION = "infringement_decision"
    NO_FURTHER_ACTION = "no_further_action"
    PIT_LANE_SPEEDING = "pit_lane_speeding"
    SUMMONS = "summons"

    # Technical Reports
    SCRUTINEERING_REPORT = "scrutineering_report"
    SELF_SCRUTINEERING = "self_scrutineering"
    RACE_SCRUTINEERING = "race_scrutineering"
    NEW_PU_ELEMENTS = "new_pu_elements"
    PU_ELEMENTS_USED = "pu_elements_used"
    NEW_RNCS = "new_rncs"
    RNCS_USED = "rncs_used"
    GEARBOX_EXCEPTION = "gearbox_exception"

    # Procedural
    PARC_FERME = "parc_ferme"
    RACE_DIRECTOR_NOTES = "race_director_notes"
    RACE_DIRECTOR_NOTE = "race_director_note"
    PRE_RACE_PROCEDURE = "pre_race_procedure"
    POST_RACE_PROCEDURE = "post_race_procedure"
    POST_QUALIFYING_PROCEDURE = "post_qualifying_procedure"

    # Other
    CURFEW_REPORT = "curfew_report"
    DELETED_LAP_TIMES = "deleted_lap_times"
    CIRCUIT_INFORMATION = "circuit_information"

    # Fallback
    UNKNOWN = "unknown"


class FieldType(str, Enum):
    """Data types for schema fields."""

    STRING = "string"
    NUMBER = "number"
    INTEGER = "integer"
    BOOLEAN = "boolean"
    ARRAY = "array"
    OBJECT = "object"
    DATE = "date"  # YYYY-MM-DD
    TIME = "time"  # HH:MM
    LAP_TIME = "lap_time"  # M:SS.sss
    ENUM = "enum"


class ClassificationMethod(str, Enum):
    """How the document type was determined."""

    FILENAME = "filename"
    CONTENT = "content"
    LLM = "llm"
    MANUAL = "manual"
    FALLBACK = "fallback"


# =============================================================================
# Schema Field Definitions
# =============================================================================


class SchemaField(BaseModel):
    """Definition of a single field in an FIA schema."""

    name: str = Field(..., description="Field name (snake_case)")
    type: FieldType = Field(..., description="Data type")
    description: str = Field(..., description="Human-readable description")
    required: bool = Field(default=True, description="Whether field is required")
    format_hint: Optional[str] = Field(
        default=None,
        description="Format hint (e.g., 'M:SS.sss' for lap times)",
    )
    enum_values: Optional[List[str]] = Field(
        default=None,
        description="Allowed values for enum type",
    )
    nested_schema: Optional[str] = Field(
        default=None,
        description="Schema name for nested objects",
    )
    array_item_type: Optional[FieldType] = Field(
        default=None,
        description="Type of items in array",
    )
    array_item_schema: Optional[str] = Field(
        default=None,
        description="Schema name for array items (if objects)",
    )
    default_value: Optional[Any] = Field(
        default=None,
        description="Default value if not found",
    )
    extraction_hints: Optional[List[str]] = Field(
        default=None,
        description="Hints for extracting this field (column names, patterns)",
    )


class FIASchema(BaseModel):
    """Complete FIA schema definition."""

    schema_id: str = Field(..., description="Unique schema identifier")
    schema_type: str = Field(
        ...,
        description="Schema type (e.g., 'DocumentHeader', 'Summons')",
    )
    display_name: str = Field(..., description="Human-readable name")
    description: str = Field(..., description="Schema purpose description")
    fields: List[SchemaField] = Field(
        default_factory=list,
        description="Field definitions",
    )
    is_base_schema: bool = Field(
        default=False,
        description="True for DocumentHeader, Signature (always applied)",
    )
    applies_to: Optional[List[FIADocumentType]] = Field(
        default=None,
        description="Document types this schema applies to (None = all)",
    )
    version: str = Field(default="2024", description="Schema version/season")

    def to_prompt_section(self) -> str:
        """Convert schema to LLM prompt section."""
        lines = [f"### {self.display_name}", f"{self.description}", "", "Fields:"]
        for field in self.fields:
            req = "required" if field.required else "optional"
            type_str = field.type.value
            if field.format_hint:
                type_str += f" ({field.format_hint})"
            if field.enum_values:
                type_str += f" [{', '.join(field.enum_values[:5])}...]"
            lines.append(f"- `{field.name}`: {type_str} - {field.description} [{req}]")
        return "\n".join(lines)

    def to_json_schema(self) -> Dict[str, Any]:
        """Convert to JSON Schema format for validation."""
        properties: Dict[str, Any] = {}
        required_fields: List[str] = []

        type_mapping = {
            FieldType.STRING: "string",
            FieldType.NUMBER: "number",
            FieldType.INTEGER: "integer",
            FieldType.BOOLEAN: "boolean",
            FieldType.ARRAY: "array",
            FieldType.OBJECT: "object",
            FieldType.DATE: "string",
            FieldType.TIME: "string",
            FieldType.LAP_TIME: "string",
            FieldType.ENUM: "string",
        }

        for field in self.fields:
            prop: Dict[str, Any] = {
                "type": type_mapping.get(field.type, "string"),
                "description": field.description,
            }

            if field.format_hint:
                prop["format"] = field.format_hint

            if field.enum_values:
                prop["enum"] = field.enum_values

            if field.type == FieldType.ARRAY:
                if field.array_item_type:
                    prop["items"] = {"type": type_mapping.get(field.array_item_type, "string")}

            properties[field.name] = prop

            if field.required:
                required_fields.append(field.name)

        return {
            "type": "object",
            "properties": properties,
            "required": required_fields,
        }


class FIADocumentSchemaSet(BaseModel):
    """Set of schemas that apply to a specific document type."""

    document_type: FIADocumentType = Field(..., description="Document type")
    display_name: str = Field(..., description="Human-readable document type name")
    description: str = Field(..., description="Document type description")
    filename_patterns: List[str] = Field(
        default_factory=list,
        description="Regex patterns for filename matching",
    )
    content_indicators: List[str] = Field(
        default_factory=list,
        description="Key phrases in document content",
    )
    schemas: List[str] = Field(
        default_factory=list,
        description="Schema IDs to apply (in order)",
    )

    def matches_filename(self, filename: str) -> bool:
        """Check if filename matches any pattern."""
        import re

        filename_lower = filename.lower()
        for pattern in self.filename_patterns:
            if re.search(pattern, filename_lower, re.IGNORECASE):
                return True
        return False

    def matches_content(self, content: str) -> float:
        """Score content match (0.0-1.0)."""
        if not self.content_indicators:
            return 0.0
        content_lower = content.lower()
        matches = sum(1 for indicator in self.content_indicators if indicator.lower() in content_lower)
        return matches / len(self.content_indicators)


# =============================================================================
# Classification Result
# =============================================================================


class DocumentClassificationResult(BaseModel):
    """Result of document type classification."""

    document_type: FIADocumentType = Field(..., description="Detected document type")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score")
    method: ClassificationMethod = Field(..., description="How classification was done")
    matched_pattern: Optional[str] = Field(
        default=None,
        description="Pattern that matched (for filename method)",
    )
    matched_indicators: Optional[List[str]] = Field(
        default=None,
        description="Content indicators that matched",
    )


# =============================================================================
# Extracted Document
# =============================================================================


class ExtractedFIADocument(BaseModel):
    """Complete extracted FIA document with all schema data."""

    document_type: FIADocumentType = Field(..., description="Document type")
    classification: DocumentClassificationResult = Field(
        ...,
        description="How document was classified",
    )
    header: Dict[str, Any] = Field(
        default_factory=dict,
        description="Extracted DocumentHeader fields",
    )
    content: Dict[str, Any] = Field(
        default_factory=dict,
        description="Extracted content schema fields",
    )
    signatures: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Extracted Signature array",
    )
    validation_errors: List[str] = Field(
        default_factory=list,
        description="Validation errors if any",
    )
    validation_warnings: List[str] = Field(
        default_factory=list,
        description="Validation warnings",
    )
    extraction_metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Extraction process metadata",
    )


# =============================================================================
# Validation
# =============================================================================


class ValidationResult(BaseModel):
    """Result of schema validation."""

    is_valid: bool = Field(..., description="Whether extraction is valid")
    errors: List[str] = Field(default_factory=list, description="Validation errors")
    warnings: List[str] = Field(default_factory=list, description="Validation warnings")
    field_coverage: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Percentage of required fields found",
    )
    fields_found: List[str] = Field(
        default_factory=list,
        description="Fields successfully extracted",
    )
    fields_missing: List[str] = Field(
        default_factory=list,
        description="Required fields not found",
    )


__all__ = [
    "FIADocumentType",
    "FieldType",
    "ClassificationMethod",
    "SchemaField",
    "FIASchema",
    "FIADocumentSchemaSet",
    "DocumentClassificationResult",
    "ExtractedFIADocument",
    "ValidationResult",
]
