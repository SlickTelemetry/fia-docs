from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Dict, Iterable, List, Optional

from sqlmodel import select

from ..core.dependencies import get_llm_client
from ..models.database import session_scope
from ..models.entities import AgentOutput, ExtractionMode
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
                )
            )
            outputs_created += 1
    return outputs_created


__all__ = ["run_extraction_agents", "store_extraction_outputs", "ExtractionResult"]
