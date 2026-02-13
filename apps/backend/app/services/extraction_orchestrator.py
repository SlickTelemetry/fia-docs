from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Dict, Iterable, List, Optional

from sqlmodel import select

from ..core.dependencies import get_llm_client
from ..models.database import session_scope
from ..models.entities import AgentOutput, DocumentClassification, ExtractionMode
from .extraction_agents import ExtractionAgentService
from .extraction_loader import ExtractionArtifacts, DocumentExtractionDTO


def _target_documents(
    documents: Iterable[DocumentExtractionDTO],
    schema: Dict[str, object],
) -> List[DocumentExtractionDTO]:
    document_id = schema.get("document_id")
    if document_id:
        return [doc for doc in documents if doc.document_id == document_id]
    return list(documents)


def _count_schema_pairs(artifacts: ExtractionArtifacts) -> int:
    total = 0
    for schema in artifacts.schemas:
        total += len(_target_documents(artifacts.documents, schema))
    return total


def _extract_fia_metadata(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Extract persisted FIA metadata from an extraction payload."""
    results = payload.get("results")
    if not isinstance(results, dict):
        return {}

    metrics = results.get("metrics")
    if not isinstance(metrics, dict):
        metrics = {}

    validation = results.get("validation")
    if not isinstance(validation, dict):
        validation = None

    schemas_used = metrics.get("fia_schema_ids")
    if not isinstance(schemas_used, list):
        schemas_used = None
    elif schemas_used:
        schemas_used = [str(item) for item in schemas_used]

    confidence = metrics.get("fia_classification_confidence")
    classification_confidence: Optional[float] = None
    if isinstance(confidence, (int, float)):
        classification_confidence = float(confidence)

    matched_indicators = metrics.get("fia_matched_indicators")
    if not isinstance(matched_indicators, list):
        matched_indicators = None
    elif matched_indicators:
        matched_indicators = [str(item) for item in matched_indicators]

    return {
        "fia_document_type": str(metrics.get("fia_document_type") or "").strip() or None,
        "fia_schemas_used": schemas_used,
        "fia_classification_method": str(metrics.get("fia_classification_method") or "").strip() or None,
        "fia_classification_confidence": classification_confidence,
        "fia_validation_result": validation,
        "matched_pattern": str(metrics.get("fia_matched_pattern") or "").strip() or None,
        "matched_indicators": matched_indicators,
    }


@dataclass
class ExtractionResult:
    document_id: str
    schema_id: str
    payload: Dict[str, object]
    confidence: float


ProgressCallback = Callable[[ExtractionResult, Dict[str, Any]], None]


def run_extraction_agents(
    artifacts: ExtractionArtifacts,
    *,
    extraction_mode: ExtractionMode = ExtractionMode.HYBRID,
    on_result: Optional[ProgressCallback] = None,
) -> List[ExtractionResult]:
    """Run extraction agents on documents using the specified extraction mode.

    Args:
        artifacts: Collection of documents and schemas to process
        extraction_mode: Extraction strategy to use (default: HYBRID)
        on_result: Optional callback for progress updates

    Returns:
        List of extraction results
    """
    results: List[ExtractionResult] = []
    llm_client = get_llm_client()
    agent_service = ExtractionAgentService(llm_client)

    total_pairs = _count_schema_pairs(artifacts)
    ordinal = 0

    for schema in artifacts.schemas:
        documents = _target_documents(artifacts.documents, schema)
        if not documents:
            continue

        schema_id = str(schema.get("id") or "")
        schema_confidence = float(schema.get("confidence") or 0.0)
        schema_title = schema.get("title")
        definition = schema.get("definition") or {}

        for document in documents:
            ordinal += 1
            outcome = agent_service.extract(
                schema_definition=definition,
                document=document,
                content_preview=document.content_preview,
                extraction_mode=extraction_mode,
            )

            payload: Dict[str, Any] = {
                "batch_id": artifacts.batch_id,
                "document": {
                    "id": document.document_id,
                    "filename": document.filename,
                    "workflow_run_id": document.workflow_run_id,
                },
                "schema": {
                    "id": schema_id,
                    "title": schema_title,
                    "confidence": schema_confidence,
                    "definition": definition,
                },
                "results": outcome.to_payload(),
                "schema_snapshot": document.schema_snapshot or [],
                "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
            }

            result_confidence = (
                outcome.confidence if outcome.confidence is not None else schema_confidence
            )

            extraction_result = ExtractionResult(
                document_id=document.document_id,
                schema_id=schema_id or f"{document.document_id}-schema",
                payload=payload,
                confidence=float(result_confidence or 0.0),
            )
            results.append(extraction_result)

            if on_result:
                context: Dict[str, Any] = {
                    "ordinal": ordinal,
                    "total": total_pairs,
                    "records": len(outcome.records),
                    "matched_fields": outcome.matched_fields,
                    "missing_fields": outcome.missing_fields,
                    "strategy": outcome.strategy,
                    "confidence": extraction_result.confidence,
                    "schema_id": schema_id,
                    "schema_title": schema_title,
                }
                coverage = outcome.metrics.get("coverage")
                if coverage is not None:
                    context["coverage"] = coverage
                on_result(extraction_result, context)
    return results


def store_extraction_outputs(
    extraction_job_id: str,
    results: List[ExtractionResult],
) -> int:
    outputs_created = 0
    with session_scope() as session:
        for result in results:
            metadata = _extract_fia_metadata(result.payload)

            existing = session.exec(
                select(AgentOutput).where(
                    AgentOutput.extraction_job_id == extraction_job_id,
                    AgentOutput.document_id == result.document_id,
                    AgentOutput.schema_id == result.schema_id,
                )
            ).all()
            for row in existing:
                session.delete(row)
            session.add(
                AgentOutput(
                    extraction_job_id=extraction_job_id,
                    document_id=result.document_id,
                    schema_id=result.schema_id,
                    payload=result.payload,
                    confidence=result.confidence,
                    fia_document_type=metadata.get("fia_document_type"),
                    fia_schemas_used=metadata.get("fia_schemas_used"),
                    fia_classification_method=metadata.get("fia_classification_method"),
                    fia_classification_confidence=metadata.get("fia_classification_confidence"),
                    fia_validation_result=metadata.get("fia_validation_result"),
                )
            )

            document_type = metadata.get("fia_document_type")
            classification_method = metadata.get("fia_classification_method")
            if isinstance(document_type, str) and document_type:
                existing_classifications = session.exec(
                    select(DocumentClassification).where(
                        DocumentClassification.extraction_job_id == extraction_job_id,
                        DocumentClassification.document_id == result.document_id,
                    )
                ).all()
                for row in existing_classifications:
                    session.delete(row)

                session.add(
                    DocumentClassification(
                        extraction_job_id=extraction_job_id,
                        document_id=result.document_id,
                        document_type=document_type,
                        confidence=float(metadata.get("fia_classification_confidence") or 0.0),
                        classification_method=classification_method or "unknown",
                        matched_pattern=metadata.get("matched_pattern"),
                        matched_indicators=metadata.get("matched_indicators"),
                        schemas_applied=metadata.get("fia_schemas_used"),
                    )
                )
            outputs_created += 1
    return outputs_created


__all__ = ["run_extraction_agents", "store_extraction_outputs", "ExtractionResult"]
