from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional

from structlog import get_logger

from ..models.entities import ExtractionMode
from ..models.fia_schemas import DocumentClassificationResult, FIADocumentType, FIASchema
from .extraction_loader import DocumentExtractionDTO, NormalizedTableDTO
from .fia_schemas import get_registry
from .llm import JSONCompletionClient, LLMClientError, LLMResponseFormatError
from .agents.prompts import EXTRACTION_SYSTEM_PROMPT

logger = get_logger(__name__)

TRUE_VALUES = {"true", "t", "yes", "y", "1", "on"}
FALSE_VALUES = {"false", "f", "no", "n", "0", "off"}
IDENT_CLEANER = re.compile(r"[^a-z0-9]+")

FIA_SCHEMA_AWARE_SYSTEM_PROMPT = (
    "You are an FIA Formula 1 structured extraction specialist.\n"
    "Extract and return exactly one JSON object with keys:\n"
    "{\n"
    '  "header": { ... },\n'
    '  "content": { ... },\n'
    '  "signatures": [ { ... } ],\n'
    '  "confidence": 0.0-1.0,\n'
    '  "notes": "optional string",\n'
    '  "source_tables": [ { "table_name": "string", "confidence": 0.0-1.0 } ],\n'
    '  "metrics": { "optional_key": "optional_value" }\n'
    "}\n"
    "Use schema field names exactly. Use null for missing optional fields and [] for empty arrays.\n"
    "Return valid JSON only."
)


def _normalize_identifier(value: str | None) -> str:
    if not value:
        return ""
    return IDENT_CLEANER.sub("", value.lower())


def _candidate_field_labels(field: Dict[str, Any]) -> List[str]:
    candidates: List[str] = []
    name = field.get("name")
    if isinstance(name, str):
        candidates.append(name)
        candidates.append(name.replace("_", " "))
    title = field.get("title")
    if isinstance(title, str):
        candidates.append(title)
    aliases = field.get("aliases")
    if isinstance(aliases, Iterable):
        for alias in aliases:
            if isinstance(alias, str):
                candidates.append(alias)
    return [candidate for candidate in candidates if candidate]


def _collect_columns(table: NormalizedTableDTO) -> List[str]:
    columns: List[str] = []
    for record in table.records:
        if isinstance(record, dict):
            for key in record.keys():
                key_str = str(key).strip()
                if key_str and key_str not in columns:
                    columns.append(key_str)
        elif isinstance(record, list):
            for index, _ in enumerate(record):
                label = f"column_{index + 1}"
                if label not in columns:
                    columns.append(label)
    if isinstance(table.schema, dict):
        for key in table.schema.keys():
            key_str = str(key).strip()
            if key_str and key_str not in columns:
                columns.append(key_str)
    return columns


def _coerce_value(value: Any, field_type: Optional[str]) -> Any:
    if value is None:
        return None
    if isinstance(value, str):
        cleaned = value.strip()
        if cleaned == "":
            return None
    else:
        cleaned = value

    if field_type in {"integer", "number"}:
        if isinstance(cleaned, (int, float)):
            return cleaned
        if isinstance(cleaned, str):
            candidate = cleaned.replace(",", "").replace(" ", "")
            try:
                return int(candidate) if field_type == "integer" else float(candidate)
            except ValueError:
                return cleaned
        return cleaned

    if field_type == "boolean":
        if isinstance(cleaned, bool):
            return cleaned
        if isinstance(cleaned, (int, float)):
            return bool(cleaned)
        if isinstance(cleaned, str):
            lowered = cleaned.lower()
            if lowered in TRUE_VALUES:
                return True
            if lowered in FALSE_VALUES:
                return False
        return cleaned

    if field_type in {"date", "datetime"}:
        return str(cleaned).strip()

    if isinstance(cleaned, str):
        return cleaned.strip()
    return cleaned


@dataclass
class TableMatch:
    table: NormalizedTableDTO
    matched_columns: Dict[str, str]
    unmatched_fields: List[str]
    coverage: float
    columns: List[str] = field(default_factory=list)

    @property
    def matched_fields(self) -> List[str]:
        return list(self.matched_columns.keys())


@dataclass
class AgentExtractionOutcome:
    records: List[Dict[str, Any]]
    matched_fields: List[str]
    missing_fields: List[str]
    source_tables: List[Dict[str, Any]]
    strategy: str
    confidence: Optional[float] = None
    notes: Optional[str] = None
    metrics: Dict[str, Any] = field(default_factory=dict)
    llm: Dict[str, Any] = field(default_factory=dict)
    validation: Optional[Dict[str, Any]] = None

    def to_payload(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "records": self.records,
            "matched_fields": self.matched_fields,
            "missing_fields": self.missing_fields,
            "source_tables": self.source_tables,
            "strategy": self.strategy,
        }
        if self.confidence is not None:
            payload["confidence"] = self.confidence
        if self.notes:
            payload["notes"] = self.notes
        if self.metrics:
            payload["metrics"] = self.metrics
        if self.llm:
            payload["llm"] = self.llm
        if self.validation:
            payload["validation"] = self.validation
        return payload


class ExtractionAgentService:
    """Runs specialized agents to extract schema-aligned data."""

    def __init__(self, llm_runner: Optional[JSONCompletionClient], *, max_records: int = 200) -> None:
        self._llm_runner = llm_runner
        self._max_records = max_records

    def extract(
        self,
        *,
        schema_definition: Dict[str, Any],
        document: DocumentExtractionDTO,
        content_preview: Optional[str] = None,
        extraction_mode: ExtractionMode = ExtractionMode.HYBRID,
    ) -> AgentExtractionOutcome:
        """Extract data from document using specified extraction mode.

        Args:
            schema_definition: Schema defining fields to extract
            document: Document data including normalized tables
            content_preview: Optional ingestion/summary preview for classification context
            extraction_mode: Extraction strategy to use:
                - HEURISTIC: Fast column-matching only, no LLM
                - LLM_ONLY: Always use LLM for extraction
                - HYBRID: Heuristic first, LLM fallback if low confidence
                - SCHEMA_AWARE: Use predefined FIA schema definitions

        Returns:
            AgentExtractionOutcome with extracted records and metadata
        """
        fields = self._prepare_fields(schema_definition)
        if not fields:
            return AgentExtractionOutcome(
                records=[],
                matched_fields=[],
                missing_fields=[],
                source_tables=[],
                strategy="empty_schema",
                confidence=0.0,
                notes="Schema definition did not include any fields.",
                metrics={"field_count": 0, "extraction_mode": extraction_mode.value},
            )

        tables = list(document.normalized_tables)
        if not tables:
            return AgentExtractionOutcome(
                records=[],
                matched_fields=[],
                missing_fields=[field["name"] for field in fields],
                source_tables=[],
                strategy="no_tables",
                confidence=0.0,
                notes="No normalized tables available for this document.",
                metrics={"field_count": len(fields), "extraction_mode": extraction_mode.value},
            )

        matches = [self._score_table(table, fields) for table in tables]
        best_match = self._select_best_match(matches)

        # Mode-specific extraction logic
        if extraction_mode == ExtractionMode.HEURISTIC:
            # Heuristic only - no LLM refinement
            outcome = self._project_from_match(
                best_match=best_match,
                matches=matches,
                fields=fields,
            )
            outcome.strategy = f"heuristic_{outcome.strategy}"
            outcome.metrics["extraction_mode"] = extraction_mode.value
            return outcome

        if extraction_mode == ExtractionMode.LLM_ONLY:
            # LLM only - skip heuristic projection, go straight to LLM
            if not self._llm_runner:
                logger.warning(
                    "LLM_ONLY mode requested but no LLM runner available; "
                    "falling back to heuristic extraction",
                    document_id=document.document_id,
                )
                outcome = self._project_from_match(
                    best_match=best_match,
                    matches=matches,
                    fields=fields,
                )
                outcome.strategy = "llm_only_fallback_heuristic"
                outcome.metrics["extraction_mode"] = extraction_mode.value
                outcome.notes = "LLM extraction requested but unavailable; used heuristic fallback."
                return outcome

            # Create minimal heuristic outcome for LLM context
            heuristic_outcome = self._project_from_match(
                best_match=best_match,
                matches=matches,
                fields=fields,
            )

            refined = self._refine_with_llm(
                schema_definition=schema_definition,
                document=document,
                fields=fields,
                heuristic_outcome=heuristic_outcome,
                matches=matches,
            )
            if refined:
                refined.strategy = "llm_only"
                refined.metrics["extraction_mode"] = extraction_mode.value
                return refined

            # LLM failed, return heuristic with warning
            heuristic_outcome.strategy = "llm_only_fallback_heuristic"
            heuristic_outcome.metrics["extraction_mode"] = extraction_mode.value
            heuristic_outcome.notes = "LLM extraction failed; used heuristic fallback."
            return heuristic_outcome

        if extraction_mode == ExtractionMode.SCHEMA_AWARE:
            registry = get_registry()
            classification_preview = (
                content_preview
                or document.content_preview
                or self._build_content_preview(document)
            )
            classification = registry.classify_document(
                filename=document.filename,
                content_preview=classification_preview,
                llm_runner=self._llm_runner,
            )
            fia_schemas = registry.get_schemas_for_document(classification.document_type)
            fia_schema_ids = [schema.schema_id for schema in fia_schemas]
            schema_prompt = registry.to_extraction_prompt(
                schemas=fia_schemas,
                document_type=classification.document_type,
            )

            logger.info(
                "Schema-aware extraction mode; FIA classification completed",
                document_id=document.document_id,
                document_type=classification.document_type.value,
                method=classification.method.value,
                confidence=classification.confidence,
            )
            schema_metrics = self._schema_aware_metrics(
                extraction_mode=extraction_mode,
                classification=classification,
                schema_ids=fia_schema_ids,
                schema_prompt=schema_prompt,
            )

            if classification.document_type == FIADocumentType.UNKNOWN:
                return self._run_hybrid_extraction(
                    schema_definition=schema_definition,
                    document=document,
                    fields=fields,
                    matches=matches,
                    best_match=best_match,
                    extraction_mode=extraction_mode,
                    notes="FIA classification unresolved; used hybrid extraction fallback.",
                    base_metrics={
                        **schema_metrics,
                        "schema_aware_fallback_reason": "classification_unknown",
                    },
                    extra_context={
                        "fia_document_classification": classification.model_dump(mode="json"),
                        "fia_schema_ids": fia_schema_ids,
                        "fia_schema_prompt": schema_prompt,
                    },
                )

            if not self._llm_runner:
                return self._run_hybrid_extraction(
                    schema_definition=schema_definition,
                    document=document,
                    fields=fields,
                    matches=matches,
                    best_match=best_match,
                    extraction_mode=extraction_mode,
                    notes="Schema-aware extraction requested but no LLM client available; used hybrid fallback.",
                    base_metrics={
                        **schema_metrics,
                        "schema_aware_fallback_reason": "llm_unavailable",
                    },
                )

            structured = self._extract_with_fia_schemas_llm(
                document=document,
                classification=classification,
                schemas=fia_schemas,
                schema_prompt=schema_prompt,
                content_preview=classification_preview,
                heuristic_matches=matches,
                fields=fields,
            )
            if structured:
                structured.strategy = "schema_aware_fia"
                structured.metrics.update(schema_metrics)
                return structured

            return self._run_hybrid_extraction(
                schema_definition=schema_definition,
                document=document,
                fields=fields,
                matches=matches,
                best_match=best_match,
                extraction_mode=extraction_mode,
                notes="Schema-aware FIA extraction failed; used hybrid fallback.",
                base_metrics={
                    **schema_metrics,
                    "schema_aware_fallback_reason": "schema_aware_llm_failed",
                },
                extra_context={
                    "fia_document_classification": classification.model_dump(mode="json"),
                    "fia_schema_ids": fia_schema_ids,
                    "fia_schema_prompt": schema_prompt,
                },
            )

        # Default: HYBRID mode - heuristic first, LLM fallback
        return self._run_hybrid_extraction(
            schema_definition=schema_definition,
            document=document,
            fields=fields,
            matches=matches,
            best_match=best_match,
            extraction_mode=extraction_mode,
        )

    # ------------------------------------------------------------------ Internals

    def _run_hybrid_extraction(
        self,
        *,
        schema_definition: Dict[str, Any],
        document: DocumentExtractionDTO,
        fields: List[Dict[str, Any]],
        matches: List[TableMatch],
        best_match: Optional[TableMatch],
        extraction_mode: ExtractionMode,
        notes: Optional[str] = None,
        base_metrics: Optional[Dict[str, Any]] = None,
        extra_context: Optional[Dict[str, Any]] = None,
    ) -> AgentExtractionOutcome:
        """Run the existing hybrid path with optional metadata overrides."""
        heuristic_outcome = self._project_from_match(
            best_match=best_match,
            matches=matches,
            fields=fields,
        )
        heuristic_outcome.metrics["extraction_mode"] = extraction_mode.value
        if base_metrics:
            heuristic_outcome.metrics.update(base_metrics)
        if notes:
            heuristic_outcome.notes = notes

        if not self._llm_runner:
            return heuristic_outcome

        refined = self._refine_with_llm(
            schema_definition=schema_definition,
            document=document,
            fields=fields,
            heuristic_outcome=heuristic_outcome,
            matches=matches,
            extra_context=extra_context,
        )
        if refined:
            refined.metrics["extraction_mode"] = extraction_mode.value
            if base_metrics:
                refined.metrics.update(base_metrics)
            if notes and not refined.notes:
                refined.notes = notes
            return refined
        return heuristic_outcome

    def _extract_with_fia_schemas_llm(
        self,
        *,
        document: DocumentExtractionDTO,
        classification: DocumentClassificationResult,
        schemas: List[FIASchema],
        schema_prompt: str,
        content_preview: Optional[str],
        heuristic_matches: List[TableMatch],
        fields: List[Dict[str, Any]],
    ) -> Optional[AgentExtractionOutcome]:
        """Extract FIA-composed payload (header/content/signatures) using LLM."""
        if not self._llm_runner:
            return None

        heuristic_outcome = self._project_from_match(
            best_match=self._select_best_match(heuristic_matches),
            matches=heuristic_matches,
            fields=fields,
        )
        candidate_tables = self._candidate_tables_for_llm(heuristic_matches, heuristic_outcome)
        payload = {
            "document": {
                "id": document.document_id,
                "filename": document.filename,
                "workflow_run_id": document.workflow_run_id,
            },
            "classification": classification.model_dump(mode="json"),
            "content_preview": content_preview or "",
            "schema_prompt": schema_prompt,
            "schemas": [schema.model_dump(mode="json") for schema in schemas],
            "normalized_tables": [table.to_preview_dict(record_limit=8) for table in candidate_tables],
        }

        try:
            response = self._llm_runner.generate_json(
                system_prompt=FIA_SCHEMA_AWARE_SYSTEM_PROMPT,
                user_prompt=json.dumps(payload),
            )
        except (LLMClientError, LLMResponseFormatError, ValueError, TypeError) as exc:
            logger.warning(
                "Schema-aware FIA extraction failed",
                document_id=document.document_id,
                error=str(exc),
            )
            return None

        extracted = self._validate_fia_schema_llm_response(response)
        if extracted is None:
            return None

        merged_source_tables = self._merge_source_tables(
            heuristic_outcome.source_tables,
            extracted.get("source_tables"),
        )
        merged_metrics = self._merge_metrics(
            heuristic_outcome.metrics,
            extracted.get("metrics"),
        )
        merged_metrics.update(
            {
                "schema_aware_composed_payload": True,
                "schema_aware_sections": ["header", "content", "signatures"],
            }
        )

        output_record = {
            "header": extracted["header"],
            "content": extracted["content"],
            "signatures": extracted["signatures"],
        }
        validation_result = get_registry().validate_extraction(output_record, schemas)
        merged_metrics.update(
            {
                "fia_validation_is_valid": validation_result.get("is_valid"),
                "fia_validation_field_coverage": validation_result.get("field_coverage"),
                "fia_validation_error_count": len(validation_result.get("errors", [])),
                "fia_validation_warning_count": len(validation_result.get("warnings", [])),
            }
        )
        confidence_value = extracted.get("confidence")
        if not isinstance(confidence_value, (int, float)):
            confidence_value = heuristic_outcome.confidence

        return AgentExtractionOutcome(
            records=[output_record],
            matched_fields=["header", "content", "signatures"],
            missing_fields=[],
            source_tables=merged_source_tables,
            strategy="schema_aware_fia",
            confidence=float(confidence_value) if confidence_value is not None else None,
            notes=extracted.get("notes"),
            metrics=merged_metrics,
            llm={"used": True, "schema_aware": True},
            validation=validation_result,
        )

    @staticmethod
    def _prepare_fields(schema_definition: Dict[str, Any]) -> List[Dict[str, Any]]:
        raw_fields = schema_definition.get("fields")
        if not isinstance(raw_fields, list):
            return []
        prepared: List[Dict[str, Any]] = []
        for entry in raw_fields:
            if not isinstance(entry, dict):
                continue
            name = entry.get("name")
            if not isinstance(name, str) or not name.strip():
                continue
            normalized = entry.copy()
            normalized["name"] = name.strip()
            prepared.append(normalized)
        return prepared

    def _score_table(self, table: NormalizedTableDTO, fields: List[Dict[str, Any]]) -> TableMatch:
        candidate_columns = _collect_columns(table)
        normalized_columns = {_normalize_identifier(col): col for col in candidate_columns if col}
        matched: Dict[str, str] = {}
        used_columns: set[str] = set()

        for field in fields:
            field_name = field["name"]
            candidates = _candidate_field_labels(field)
            column_for_field = self._match_field_to_column(candidates, normalized_columns, used_columns)
            if column_for_field:
                matched[field_name] = column_for_field
                used_columns.add(column_for_field)

        unmatched = [field["name"] for field in fields if field["name"] not in matched]
        coverage = len(matched) / len(fields) if fields else 0.0
        return TableMatch(
            table=table,
            matched_columns=matched,
            unmatched_fields=unmatched,
            coverage=coverage,
            columns=candidate_columns,
        )

    @staticmethod
    def _match_field_to_column(
        candidates: List[str],
        normalized_columns: Dict[str, str],
        used_columns: set[str],
    ) -> Optional[str]:
        normalized_candidates = [_normalize_identifier(candidate) for candidate in candidates]
        for candidate in normalized_candidates:
            if not candidate:
                continue
            column = normalized_columns.get(candidate)
            if column and column not in used_columns:
                return column

        # Attempt partial match
        for candidate in normalized_candidates:
            if not candidate:
                continue
            for normalized_column, original in normalized_columns.items():
                if original in used_columns:
                    continue
                if candidate in normalized_column:
                    return original
        return None

    @staticmethod
    def _select_best_match(matches: List[TableMatch]) -> Optional[TableMatch]:
        if not matches:
            return None
        matches_sorted = sorted(
            matches,
            key=lambda match: (
                match.coverage,
                len(match.matched_columns),
                len(match.table.records),
            ),
            reverse=True,
        )
        return matches_sorted[0]

    def _project_from_match(
        self,
        *,
        best_match: Optional[TableMatch],
        matches: List[TableMatch],
        fields: List[Dict[str, Any]],
    ) -> AgentExtractionOutcome:
        source_tables = self._build_source_table_summary(matches, best_match)
        field_names = [field["name"] for field in fields]

        if best_match is None:
            return AgentExtractionOutcome(
                records=[],
                matched_fields=[],
                missing_fields=field_names,
                source_tables=source_tables,
                strategy="no_match",
                confidence=0.0,
                notes="No viable normalized tables matched the schema fields.",
                metrics={"field_count": len(field_names)},
            )

        projected_records = self._project_records(best_match, fields)
        coverage = best_match.coverage
        matched_fields = best_match.matched_fields
        missing_fields = [field for field in field_names if field not in matched_fields]
        confidence = coverage if projected_records else coverage * 0.5

        metrics = {
            "coverage": round(coverage, 4),
            "record_count": len(projected_records),
            "field_count": len(field_names),
            "matched_fields": matched_fields,
        }

        strategy = "table_projection" if matched_fields else "table_detected_no_fields"
        notes = None
        if not matched_fields:
            notes = "Normalized tables were present but none aligned with the requested schema fields."

        return AgentExtractionOutcome(
            records=projected_records,
            matched_fields=matched_fields,
            missing_fields=missing_fields,
            source_tables=source_tables,
            strategy=strategy,
            confidence=round(confidence, 4),
            notes=notes,
            metrics=metrics,
        )

    def _project_records(self, match: TableMatch, fields: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not match.table.records:
            return []

        projected: List[Dict[str, Any]] = []
        field_types = {field["name"]: field.get("type") for field in fields}

        for record in match.table.records[: self._max_records]:
            if not isinstance(record, dict):
                continue
            projected_row: Dict[str, Any] = {}
            for field in fields:
                field_name = field["name"]
                column = match.matched_columns.get(field_name)
                raw_value = record.get(column) if column else None
                projected_row[field_name] = _coerce_value(raw_value, field_types.get(field_name))
            projected.append(projected_row)
        return projected

    def _build_source_table_summary(
        self,
        matches: List[TableMatch],
        best_match: Optional[TableMatch],
    ) -> List[Dict[str, Any]]:
        summaries: List[Dict[str, Any]] = []
        for match in matches:
            table = match.table
            summary: Dict[str, Any] = {
                "table_name": table.table_name,
                "record_count": len(table.records),
                "page_number": table.page_number,
                "element_id": table.element_id,
                "coverage": round(match.coverage, 4),
                "matched_columns": match.matched_columns,
            }
            if match.columns:
                summary["columns"] = match.columns[:25]
            if best_match and match.table is best_match.table:
                summary["selected"] = True
            summaries.append(summary)
        return summaries

    # ------------------------------------------- LLM refinement helpers

    def _refine_with_llm(
        self,
        *,
        schema_definition: Dict[str, Any],
        document: DocumentExtractionDTO,
        fields: List[Dict[str, Any]],
        heuristic_outcome: AgentExtractionOutcome,
        matches: List[TableMatch],
        extra_context: Optional[Dict[str, Any]] = None,
    ) -> Optional[AgentExtractionOutcome]:
        candidate_tables = self._candidate_tables_for_llm(matches, heuristic_outcome)
        if not candidate_tables:
            return None

        payload = {
            "document": {
                "id": document.document_id,
                "filename": document.filename,
                "workflow_run_id": document.workflow_run_id,
            },
            "schema": schema_definition,
            "normalized_tables": [table.to_preview_dict(record_limit=6) for table in candidate_tables],
            "projected_records": heuristic_outcome.records[:6],
        }
        if extra_context:
            payload["schema_aware_context"] = extra_context

        try:
            response = self._llm_runner.generate_json(
                system_prompt=EXTRACTION_SYSTEM_PROMPT,
                user_prompt=json.dumps(payload),
            )
        except (LLMClientError, LLMResponseFormatError, ValueError, TypeError) as exc:
            logger.warning(
                "LLM extraction failed; falling back to heuristic projection",
                document_id=document.document_id,
                error=str(exc),
            )
            return None

        validated = self._validate_llm_response(response, fields)
        if validated is None:
            return None

        merged_source_tables = self._merge_source_tables(
            heuristic_outcome.source_tables,
            validated.get("source_tables"),
        )
        merged_metrics = self._merge_metrics(
            heuristic_outcome.metrics,
            validated.get("metrics"),
        )

        confidence = validated.get("confidence")
        if isinstance(confidence, (int, float)):
            confidence_value = float(confidence)
        else:
            confidence_value = heuristic_outcome.confidence

        return AgentExtractionOutcome(
            records=validated["records"],
            matched_fields=validated.get("matched_fields", heuristic_outcome.matched_fields),
            missing_fields=validated.get("missing_fields", heuristic_outcome.missing_fields),
            source_tables=merged_source_tables,
            strategy="llm_projection",
            confidence=confidence_value,
            notes=validated.get("notes", heuristic_outcome.notes),
            metrics=merged_metrics,
            llm={"used": True},
        )

    def _candidate_tables_for_llm(
        self,
        matches: List[TableMatch],
        heuristic_outcome: AgentExtractionOutcome,
    ) -> List[NormalizedTableDTO]:
        if not matches:
            return []
        sorted_matches = sorted(
            matches,
            key=lambda match: (
                match.coverage,
                len(match.table.records),
            ),
            reverse=True,
        )
        top_match = sorted_matches[0]
        if top_match.coverage > 0 or heuristic_outcome.records:
            return [top_match.table]
        return [match.table for match in sorted_matches[:2]]

    def _validate_llm_response(
        self,
        response: Any,
        fields: List[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        if not isinstance(response, dict):
            return None

        records = response.get("records")
        if not isinstance(records, list):
            return None

        allowed_names = {field["name"] for field in fields}
        sanitized_records: List[Dict[str, Any]] = []
        for record in records[: self._max_records]:
            if not isinstance(record, dict):
                continue
            sanitized: Dict[str, Any] = {}
            for key, value in record.items():
                key_str = str(key)
                if key_str in allowed_names:
                    field_type = next((field.get("type") for field in fields if field["name"] == key_str), None)
                    sanitized[key_str] = _coerce_value(value, field_type)
            for name in allowed_names:
                sanitized.setdefault(name, None)
            sanitized_records.append(sanitized)

        matched_fields = response.get("matched_fields")
        if not isinstance(matched_fields, list):
            matched_fields = [name for name, values in sanitized_records[0].items()] if sanitized_records else []

        missing_fields = response.get("missing_fields")
        if not isinstance(missing_fields, list):
            missing_fields = [name for name in allowed_names if name not in matched_fields]

        payload: Dict[str, Any] = {
            "records": sanitized_records,
            "matched_fields": [str(item) for item in matched_fields],
            "missing_fields": [str(item) for item in missing_fields],
        }

        notes = response.get("notes")
        if isinstance(notes, str):
            payload["notes"] = notes

        confidence = response.get("confidence")
        if isinstance(confidence, (int, float)):
            payload["confidence"] = float(confidence)

        metrics = response.get("metrics")
        if isinstance(metrics, dict):
            payload["metrics"] = metrics

        source_tables = response.get("source_tables")
        if isinstance(source_tables, list):
            payload["source_tables"] = [
                entry for entry in source_tables if isinstance(entry, dict)
            ]

        return payload

    @staticmethod
    def _validate_fia_schema_llm_response(response: Any) -> Optional[Dict[str, Any]]:
        """Validate response for schema-aware FIA composed payload extraction."""
        if not isinstance(response, dict):
            return None

        header = response.get("header")
        content = response.get("content")
        signatures = response.get("signatures")
        if not isinstance(header, dict):
            return None
        if not isinstance(content, dict):
            return None
        if not isinstance(signatures, list):
            return None

        payload: Dict[str, Any] = {
            "header": header,
            "content": content,
            "signatures": [entry for entry in signatures if isinstance(entry, dict)],
        }

        confidence = response.get("confidence")
        if isinstance(confidence, (int, float)):
            payload["confidence"] = max(0.0, min(1.0, float(confidence)))

        notes = response.get("notes")
        if isinstance(notes, str):
            payload["notes"] = notes

        metrics = response.get("metrics")
        if isinstance(metrics, dict):
            payload["metrics"] = metrics

        source_tables = response.get("source_tables")
        if isinstance(source_tables, list):
            payload["source_tables"] = [entry for entry in source_tables if isinstance(entry, dict)]

        return payload

    @staticmethod
    def _merge_source_tables(
        heuristic_tables: List[Dict[str, Any]],
        llm_tables: Optional[List[Dict[str, Any]]],
    ) -> List[Dict[str, Any]]:
        if not llm_tables:
            return heuristic_tables
        merged = list(heuristic_tables)
        index = {entry.get("table_name"): entry for entry in merged if entry.get("table_name")}
        for llm_entry in llm_tables:
            name = llm_entry.get("table_name")
            if name in index:
                index[name]["llm"] = llm_entry
            else:
                merged.append(llm_entry)
        return merged

    @staticmethod
    def _merge_metrics(
        heuristic_metrics: Dict[str, Any],
        llm_metrics: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        merged = dict(heuristic_metrics or {})
        if isinstance(llm_metrics, dict):
            merged.update(llm_metrics)
        return merged

    @staticmethod
    def _build_content_preview(document: DocumentExtractionDTO, max_chars: int = 2500) -> str:
        """Build lightweight text preview from normalized table content."""
        fragments: List[str] = []
        for table in document.normalized_tables[:4]:
            if table.table_name:
                fragments.append(f"table: {table.table_name}")
            for record in table.records[:4]:
                if not isinstance(record, dict):
                    continue
                row_parts: List[str] = []
                for key, value in list(record.items())[:8]:
                    row_parts.append(f"{key}: {value}")
                if row_parts:
                    fragments.append("; ".join(row_parts))
            if sum(len(fragment) for fragment in fragments) >= max_chars:
                break
        preview = "\n".join(fragments)
        if len(preview) > max_chars:
            return preview[:max_chars]
        return preview

    @staticmethod
    def _schema_aware_metrics(
        *,
        extraction_mode: ExtractionMode,
        classification: DocumentClassificationResult,
        schema_ids: Optional[List[str]] = None,
        schema_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        metrics: Dict[str, Any] = {"extraction_mode": extraction_mode.value}
        if schema_ids is None:
            return metrics
        metrics.update(
            {
                "fia_document_type": classification.document_type.value,
                "fia_classification_method": classification.method.value,
                "fia_classification_confidence": round(float(classification.confidence), 4),
                "fia_schema_ids": schema_ids,
            }
        )
        if classification.matched_pattern:
            metrics["fia_matched_pattern"] = classification.matched_pattern
        if classification.matched_indicators:
            metrics["fia_matched_indicators"] = classification.matched_indicators
        if schema_prompt:
            metrics["fia_schema_prompt_length"] = len(schema_prompt)
        return metrics


__all__ = ["ExtractionAgentService", "AgentExtractionOutcome", "TableMatch"]
