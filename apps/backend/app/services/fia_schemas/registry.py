"""FIA Schema Registry Service.

This module provides the main registry service for FIA document schemas,
including document classification and schema lookup functionality.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

from structlog import get_logger

from ...models.fia_schemas import (
    ClassificationMethod,
    DocumentClassificationResult,
    FIADocumentSchemaSet,
    FIADocumentType,
    FIASchema,
)
from ..llm import JSONCompletionClient, LLMClientError, LLMResponseFormatError
from .base import BASE_SCHEMAS
from .classification import CLASSIFICATION_SCHEMAS
from .decisions import DECISION_SCHEMAS
from .document_types import DOCUMENT_TYPE_MAPPINGS
from .procedural import PROCEDURAL_SCHEMAS
from .technical import TECHNICAL_SCHEMAS

logger = get_logger(__name__)

CLASSIFICATION_SYSTEM_PROMPT = (
    "You classify FIA Formula 1 official document types.\n"
    "Return JSON only with:\n"
    "{\n"
    '  "document_type": "one of the provided type keys",\n'
    '  "confidence": 0.0-1.0,\n'
    '  "reason": "short optional reason"\n'
    "}\n"
    "Be conservative and do not invent unsupported keys."
)


class FIASchemaRegistry:
    """Registry for FIA document schemas.

    Provides:
    - Schema lookup by ID
    - Document classification from filename/content
    - Schema set retrieval for document types
    - Prompt generation for schema-aware extraction
    """

    def __init__(self) -> None:
        """Initialize the schema registry."""
        self._schemas: Dict[str, FIASchema] = {}
        self._document_mappings: Dict[FIADocumentType, FIADocumentSchemaSet] = {}
        self._load_schemas()

    def _load_schemas(self) -> None:
        """Load all schemas from definition modules."""
        # Load all schema collections
        all_schemas = {
            **BASE_SCHEMAS,
            **CLASSIFICATION_SCHEMAS,
            **DECISION_SCHEMAS,
            **TECHNICAL_SCHEMAS,
            **PROCEDURAL_SCHEMAS,
        }
        self._schemas = all_schemas

        # Load document type mappings
        self._document_mappings = dict(DOCUMENT_TYPE_MAPPINGS)

        logger.info(
            "FIA Schema Registry initialized",
            schema_count=len(self._schemas),
            document_type_count=len(self._document_mappings),
        )

    def get_schema(self, schema_id: str) -> Optional[FIASchema]:
        """Get a schema by its ID.

        Args:
            schema_id: The schema identifier (e.g., 'document_header', 'summons')

        Returns:
            The schema if found, None otherwise
        """
        return self._schemas.get(schema_id)

    def get_all_schemas(self) -> Dict[str, FIASchema]:
        """Get all registered schemas."""
        return dict(self._schemas)

    def get_base_schemas(self) -> List[FIASchema]:
        """Get base schemas (DocumentHeader, Signature)."""
        return [s for s in self._schemas.values() if s.is_base_schema]

    def classify_document(
        self,
        filename: str,
        content_preview: Optional[str] = None,
        llm_runner: Optional[JSONCompletionClient] = None,
    ) -> DocumentClassificationResult:
        """Classify a document type based on filename and content.

        Uses a multi-stage classification approach:
        1. Filename pattern matching (highest priority)
        2. Content indicator matching (fallback)
        3. LLM fallback classification
        4. Unknown type (if no match)

        Args:
            filename: The document filename
            content_preview: Optional content preview for content-based classification
            llm_runner: Optional LLM client for final fallback classification

        Returns:
            DocumentClassificationResult with type, confidence, and method
        """
        # Stage 1: Filename pattern matching
        for doc_type, mapping in self._document_mappings.items():
            if mapping.matches_filename(filename):
                # Find the matching pattern for logging
                matched_pattern = None
                for pattern in mapping.filename_patterns:
                    if re.search(pattern, filename.lower(), re.IGNORECASE):
                        matched_pattern = pattern
                        break

                logger.debug(
                    "Document classified by filename",
                    filename=filename,
                    document_type=doc_type.value,
                    pattern=matched_pattern,
                )

                return DocumentClassificationResult(
                    document_type=doc_type,
                    confidence=0.95,  # High confidence for filename match
                    method=ClassificationMethod.FILENAME,
                    matched_pattern=matched_pattern,
                )

        # Stage 2: Content-based matching
        if content_preview:
            best_match: Optional[tuple[FIADocumentType, float, List[str]]] = None

            for doc_type, mapping in self._document_mappings.items():
                score = mapping.matches_content(content_preview)
                if score > 0.3:  # Minimum threshold
                    matched = [
                        ind
                        for ind in mapping.content_indicators
                        if ind.lower() in content_preview.lower()
                    ]
                    if best_match is None or score > best_match[1]:
                        best_match = (doc_type, score, matched)

            if best_match:
                doc_type, score, matched_indicators = best_match
                logger.debug(
                    "Document classified by content",
                    document_type=doc_type.value,
                    confidence=score,
                    matched_indicators=matched_indicators,
                )

                return DocumentClassificationResult(
                    document_type=doc_type,
                    confidence=min(0.8, score),  # Cap at 0.8 for content matching
                    method=ClassificationMethod.CONTENT,
                    matched_indicators=matched_indicators,
                )

        # Stage 3: LLM fallback
        llm_result = self._classify_with_llm(
            filename=filename,
            content_preview=content_preview,
            llm_runner=llm_runner,
        )
        if llm_result is not None:
            return llm_result

        # Stage 4: Unknown type
        logger.debug(
            "Document classification failed",
            filename=filename,
            has_content=content_preview is not None,
        )

        return DocumentClassificationResult(
            document_type=FIADocumentType.UNKNOWN,
            confidence=0.0,
            method=ClassificationMethod.FALLBACK,
        )

    def _classify_with_llm(
        self,
        *,
        filename: str,
        content_preview: Optional[str],
        llm_runner: Optional[JSONCompletionClient],
    ) -> Optional[DocumentClassificationResult]:
        """Run LLM fallback classification when deterministic matching fails."""
        if llm_runner is None:
            return None
        if not content_preview:
            return None

        supported_types = [doc_type.value for doc_type in self._document_mappings.keys()]
        user_payload = {
            "filename": filename,
            "content_preview": content_preview[:2500],
            "supported_document_types": supported_types,
        }
        try:
            response = llm_runner.generate_json(
                system_prompt=CLASSIFICATION_SYSTEM_PROMPT,
                user_prompt=json.dumps(user_payload),
            )
        except (LLMClientError, LLMResponseFormatError, ValueError, TypeError) as exc:
            logger.warning(
                "LLM document classification failed",
                filename=filename,
                error=str(exc),
            )
            return None

        if not isinstance(response, dict):
            return None
        document_type_value = response.get("document_type")
        if not isinstance(document_type_value, str):
            return None

        try:
            document_type = FIADocumentType(document_type_value.strip().lower())
        except ValueError:
            return None
        if document_type not in self._document_mappings:
            return None

        confidence_raw = response.get("confidence")
        confidence = 0.6
        if isinstance(confidence_raw, (int, float)):
            confidence = max(0.0, min(1.0, float(confidence_raw)))

        logger.debug(
            "Document classified by llm fallback",
            filename=filename,
            document_type=document_type.value,
            confidence=confidence,
        )
        return DocumentClassificationResult(
            document_type=document_type,
            confidence=confidence,
            method=ClassificationMethod.LLM,
        )

    def get_schemas_for_document(
        self,
        document_type: FIADocumentType,
    ) -> List[FIASchema]:
        """Get all schemas that apply to a document type.

        Always returns schemas in order:
        1. DocumentHeader (always first)
        2. Content schema(s) specific to document type
        3. Signature (always last)

        Args:
            document_type: The FIA document type

        Returns:
            List of schemas to apply
        """
        if document_type == FIADocumentType.UNKNOWN:
            # For unknown types, just return base schemas
            return [
                self._schemas["document_header"],
                self._schemas["signature"],
            ]

        mapping = self._document_mappings.get(document_type)
        if not mapping:
            logger.warning(
                "No mapping found for document type",
                document_type=document_type.value,
            )
            return [
                self._schemas["document_header"],
                self._schemas["signature"],
            ]

        schemas: List[FIASchema] = []
        for schema_id in mapping.schemas:
            schema = self._schemas.get(schema_id)
            if schema:
                schemas.append(schema)
            else:
                logger.warning(
                    "Schema not found in registry",
                    schema_id=schema_id,
                    document_type=document_type.value,
                )

        return schemas

    def get_schema_ids_for_document(
        self,
        document_type: FIADocumentType,
    ) -> List[str]:
        """Get schema IDs for a document type."""
        mapping = self._document_mappings.get(document_type)
        if not mapping:
            return ["document_header", "signature"]
        return mapping.schemas

    def to_extraction_prompt(
        self,
        schemas: List[FIASchema],
        document_type: Optional[FIADocumentType] = None,
    ) -> str:
        """Convert schemas to an LLM extraction prompt.

        Args:
            schemas: List of schemas to include
            document_type: Optional document type for context

        Returns:
            Formatted prompt string for schema-aware extraction
        """
        doc_type_str = document_type.value if document_type else "FIA"

        lines = [
            f"# FIA {doc_type_str.replace('_', ' ').title()} Document Extraction",
            "",
            "Extract data from this FIA document according to the following schemas.",
            "",
            "## Schemas",
            "",
        ]

        for i, schema in enumerate(schemas, 1):
            lines.append(schema.to_prompt_section())
            lines.append("")

        lines.extend([
            "## Output Format",
            "",
            "Return a JSON object with the following structure:",
            "```json",
            "{",
        ])

        # Build expected output structure
        for schema in schemas:
            if schema.schema_id == "document_header":
                lines.append('  "header": { /* DocumentHeader fields */ },')
            elif schema.schema_id == "signature":
                lines.append('  "signatures": [ /* Array of Signature objects */ ]')
            else:
                lines.append(f'  "content": {{ /* {schema.display_name} fields */ }},')

        lines.extend([
            "}",
            "```",
            "",
            "## Extraction Guidelines",
            "",
            "1. Extract ALL required fields from each schema",
            "2. Use `null` for optional fields that are not found",
            "3. Format dates as YYYY-MM-DD",
            "4. Format times as HH:MM (24-hour)",
            "5. Format lap times as M:SS.sss",
            "6. Use exact field names as specified",
            "7. For arrays, return empty array `[]` if no items found",
        ])

        return "\n".join(lines)

    def get_document_type_info(
        self,
        document_type: FIADocumentType,
    ) -> Optional[Dict[str, Any]]:
        """Get information about a document type.

        Returns:
            Dictionary with display_name, description, schemas, and patterns
        """
        mapping = self._document_mappings.get(document_type)
        if not mapping:
            return None

        return {
            "document_type": document_type.value,
            "display_name": mapping.display_name,
            "description": mapping.description,
            "schemas": mapping.schemas,
            "filename_patterns": mapping.filename_patterns,
            "content_indicators": mapping.content_indicators,
        }

    def get_all_document_types(self) -> List[Dict[str, Any]]:
        """Get info for all document types."""
        return [
            self.get_document_type_info(doc_type)
            for doc_type in self._document_mappings.keys()
            if self.get_document_type_info(doc_type) is not None
        ]

    def validate_extraction(
        self,
        extracted: Dict[str, Any],
        schemas: List[FIASchema],
    ) -> Dict[str, Any]:
        """Validate extracted data against schemas.

        Args:
            extracted: The extracted data dictionary
            schemas: Schemas to validate against

        Returns:
            Validation result with is_valid, errors, and warnings
        """
        errors: List[str] = []
        warnings: List[str] = []
        fields_found: List[str] = []
        fields_missing: List[str] = []

        for schema in schemas:
            # Determine where to find this schema's data
            if schema.schema_id == "document_header":
                data = extracted.get("header", {})
            elif schema.schema_id == "signature":
                data = extracted.get("signatures", [])
                # Signatures are an array, validate differently
                if not isinstance(data, list):
                    errors.append("signatures must be an array")
                    continue
                # Validate each signature
                for i, sig in enumerate(data):
                    for field in schema.fields:
                        if field.required and field.name not in sig:
                            errors.append(f"signatures[{i}] missing required field: {field.name}")
                continue
            else:
                data = extracted.get("content", {})

            # Validate fields
            for field in schema.fields:
                if field.name in data:
                    fields_found.append(f"{schema.schema_id}.{field.name}")
                    value = data[field.name]

                    # Type validation
                    if field.enum_values and value not in field.enum_values:
                        if value is not None:
                            warnings.append(
                                f"{field.name}: value '{value}' not in enum {field.enum_values[:3]}..."
                            )
                elif field.required:
                    fields_missing.append(f"{schema.schema_id}.{field.name}")
                    errors.append(f"Missing required field: {schema.schema_id}.{field.name}")

        # Calculate coverage
        total_required = sum(
            1 for s in schemas for f in s.fields if f.required
        )
        found_required = total_required - len([e for e in errors if "Missing required" in e])
        coverage = found_required / total_required if total_required > 0 else 1.0

        return {
            "is_valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "field_coverage": coverage,
            "fields_found": fields_found,
            "fields_missing": fields_missing,
        }


__all__ = ["FIASchemaRegistry"]
