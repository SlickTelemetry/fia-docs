from __future__ import annotations
from datetime import datetime
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError
from celery import shared_task
from structlog import get_logger
from sqlmodel import select
import httpx

from ..core.config import settings
from ..core.dependencies import (
    get_schema_synthesis_service,
)
from ..models.database import session_scope
from ..models.entities import (
    Batch,
    BatchStatus,
    Document,
    DocumentStatus,
    ExtractionJob,
    ExtractionJobStatus,
    ExtractionMode,
    StructuralMap,
    SchemaProposal,
)
from ..workflows import DocumentWorkflowService
from ..services.context_builder import build_batch_summary
from ..services.extraction_loader import load_extraction_artifacts
from ..services.extraction_orchestrator import (
    ExtractionResult,
    run_extraction_agents,
    store_extraction_outputs,
)

logger = get_logger(__name__)
schema_synthesis_service = get_schema_synthesis_service()
PROGRESS_ENDPOINT = f"{str(settings.internal_api_url).rstrip('/')}/api/v1/progress/publish"

RETRYABLE_EXCEPTIONS = (
    TimeoutError,
    ConnectionError,
    BotoCoreError,
    ClientError,
    OSError,
)

def _emit_progress(job_id: str, event: dict) -> None:
    if not job_id:
        return
    try:
        with httpx.Client(timeout=5.0) as client:
            client.post(PROGRESS_ENDPOINT, json=event)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Failed to publish progress event",
            job_id=job_id,
            error=str(exc),
        )


def _emit_stage_event(
    job_id: str,
    stage: str,
    *,
    status: str,
    progress: float,
    message: str | None = None,
    document_id: str | None = None,
    payload: dict | None = None,
) -> None:
    event = {
        "jobId": job_id,
        "stage": stage,
        "status": status,
        "progress": float(progress),
        "timestamp": datetime.utcnow().isoformat(timespec="seconds") + "Z",
    }
    if message:
        event["message"] = message
    if document_id:
        event["documentId"] = document_id
    if payload:
        event["payload"] = payload
    _emit_progress(job_id, event)


def _handle_analysis_failure(batch_id: str, document_id: str, exc: Exception) -> None:
    message = str(exc)
    with session_scope() as session:
        document = session.get(Document, document_id)
        if document:
            document.status = DocumentStatus.FAILED
            document.updated_at = datetime.utcnow()
            batch = session.get(Batch, document.batch_id)
            if batch:
                batch.status = BatchStatus.FAILED
                batch.updated_at = datetime.utcnow()
    _emit_stage_event(
        batch_id,
        "ingestion",
        status="failed",
        progress=100,
        message=message,
        document_id=document_id,
    )
    _emit_stage_event(
        batch_id,
        "profiling",
        status="failed",
        progress=100,
        message="Profiling skipped due to pipeline failure",
        document_id=document_id,
    )


@shared_task(
    name="documents.summarize",
    bind=True,
    max_retries=3,
    retry_backoff=5,
    retry_backoff_max=45,
    retry_jitter=True,
)
def summarize_document_task(self, document_id: str) -> None:
    with session_scope() as session:
        document = session.get(Document, document_id)
        if document is None:
            logger.warning("Document not found during summarization", document_id=document_id)
            return
        batch_id = document.batch_id

    _emit_stage_event(
        batch_id,
        "summary",
        status="processing",
        progress=15,
        message="Generating document summary",
        document_id=document_id,
    )

    workflow_service = DocumentWorkflowService()

    try:
        workflow_run = workflow_service.start(document_id)
        summary_state = workflow_run.state.get("summary") or {}
        summary_text = str(summary_state.get("summary_text") or "").strip()
        highlights = [str(item).strip() for item in summary_state.get("highlights", []) if str(item).strip()]
        preview = str(summary_state.get("preview") or summary_text[:160])
        summary_metrics = summary_state.get("metrics") or {}
    except RuntimeError as exc:
        logger.info("LangGraph workflow unavailable; falling back to direct summary", error=str(exc))
        summary_result = workflow_service.pipeline.generate_summary(document_id)
        if summary_result is None:
            summary_text = ""
            highlights = []
            preview = ""
            summary_metrics = {}
        else:
            summary_text = summary_result.summary_text
            highlights = summary_result.highlights
            preview = summary_result.preview
            summary_metrics = summary_result.metrics
    except Exception as exc:
        should_retry = isinstance(exc, RETRYABLE_EXCEPTIONS) and self.request.retries < self.max_retries
        logger.exception(
            "Document summarization failed",
            document_id=document_id,
            retries=self.request.retries,
            will_retry=should_retry,
        )
        if should_retry:
            _emit_stage_event(
                batch_id,
                "summary",
                status="retrying",
                progress=40,
                message=f"Retrying summary generation (attempt {self.request.retries + 1})",
                document_id=document_id,
            )
            raise self.retry(exc=exc)

        with session_scope() as session:
            document = session.get(Document, document_id)
            if document:
                document.status = DocumentStatus.FAILED
                document.updated_at = datetime.utcnow()
            batch = session.get(Batch, document.batch_id)
            if batch:
                batch.status = BatchStatus.FAILED
                batch.updated_at = datetime.utcnow()
        _emit_stage_event(
            batch_id,
            "summary",
            status="failed",
            progress=100,
            message=str(exc),
            document_id=document_id,
        )
        return

    if not summary_text:
        summary_text = "Summary unavailable. Review the document before proceeding."
        summary_metrics.setdefault("fallback_used", True)

    if not preview:
        preview = summary_text[:160] + "..." if len(summary_text) > 160 else summary_text

    summary_metrics.setdefault("highlights_returned", len(highlights))

    with session_scope() as session:
        document = session.get(Document, document_id)
        if document is None:
            return
        now = datetime.utcnow()
        document.summary = document.summary or summary_text
        document.summary_highlights = document.summary_highlights or (highlights or None)
        document.summary_generated_at = document.summary_generated_at or now
        document.status = DocumentStatus.READY_FOR_ANALYSIS
        document.updated_at = now
        batch = session.get(Batch, document.batch_id)
        if batch:
            batch.status = BatchStatus.PROCESSING
            batch.updated_at = now

    _emit_stage_event(
        batch_id,
        "summary",
        status="completed",
        progress=100,
        message="Summary ready for review",
        document_id=document_id,
        payload={
            "summary_preview": preview,
            "highlights": highlights[:3] if highlights else [],
            "metrics": summary_metrics,
        },
    )
@shared_task(
    name="ingestion.process_document",
    bind=True,
    max_retries=3,
    retry_backoff=5,
    retry_backoff_max=60,
    retry_jitter=True,
)
def process_document_task(self, document_id: str) -> None:
    with session_scope() as session:
        document = session.get(Document, document_id)
        if document is None:
            logger.warning("Document not found during processing", document_id=document_id)
            return
        batch_id = document.batch_id
        logger.info("Document queued for processing", document_id=document_id, batch_id=batch_id)

    _emit_stage_event(
        batch_id,
        "ingestion",
        status="processing",
        progress=10,
        message="Document ingestion started",
        document_id=document_id,
    )
    _emit_stage_event(
        batch_id,
        "profiling",
        status="processing",
        progress=15,
        message="Deriving document structure",
        document_id=document_id,
    )

    workflow_service = DocumentWorkflowService()

    def _notify_agent_run(run, lifecycle: str) -> None:
        try:
            agent_payload = run.to_payload()
        except Exception:  # noqa: BLE001
            agent_payload = {
                "name": getattr(run, "name", "unknown_agent"),
                "status": getattr(run, "status", "unknown"),
            }
        lifecycle = lifecycle.lower()
        agent_name = agent_payload.get("name", "unknown")
        outputs = agent_payload.get("outputs") or {}
        error_detail = agent_payload.get("error")

        completed_message = f"[agent] {agent_name} completed"
        if lifecycle == "completed" and isinstance(outputs, dict) and outputs:
            summary_parts: list[str] = []
            for key, value in outputs.items():
                text_value = str(value)
                if len(text_value) > 40:
                    text_value = text_value[:37] + "..."
                summary_parts.append(f"{key}={text_value}")
                if len(summary_parts) >= 3:
                    break
            if summary_parts:
                completed_message = f"{completed_message} ({', '.join(summary_parts)})"

        failed_message = f"[agent] {agent_name} failed"
        if lifecycle == "failed" and isinstance(error_detail, str) and error_detail:
            truncated = error_detail if len(error_detail) <= 60 else f"{error_detail[:57]}..."
            failed_message = f"{failed_message} ({truncated})"

        message_map = {
            "started": f"[agent] {agent_name} started",
            "completed": completed_message,
            "failed": failed_message,
        }
        progress_map = {
            "started": 32,
            "completed": 54,
            "failed": 54,
        }
        payload = {
            "kind": "agent_run",
            "lifecycle": lifecycle,
            "agent": agent_payload,
        }
        _emit_stage_event(
            batch_id,
            "profiling",
            status="processing",
            progress=progress_map.get(lifecycle, 40),
            message=message_map.get(lifecycle, "Agent event"),
            document_id=document_id,
            payload=payload,
        )

    analysis_dict: dict[str, Any] | None = None
    try:
        workflow_run = workflow_service.resume(document_id, notifier=_notify_agent_run)
    except RuntimeError as exc:
        logger.info("Workflow resume unavailable; falling back to direct analysis", document_id=document_id, error=str(exc))
        workflow_run = None
    except Exception as exc:
        should_retry = isinstance(exc, RETRYABLE_EXCEPTIONS) and self.request.retries < self.max_retries
        logger.exception(
            "Document analysis failed",
            document_id=document_id,
            retries=self.request.retries,
            will_retry=should_retry,
        )
        if should_retry:
            _emit_stage_event(
                batch_id,
                "ingestion",
                status="retrying",
                progress=35,
                message=f"Retrying ingestion (attempt {self.request.retries + 1})",
                document_id=document_id,
            )
            raise self.retry(exc=exc)
        _handle_analysis_failure(batch_id, document_id, exc)
        return

    if workflow_run is not None:
        analysis_candidate = (workflow_run.state or {}).get("analysis")
        if isinstance(analysis_candidate, dict) and analysis_candidate:
            analysis_dict = analysis_candidate

    if analysis_dict is None:
        try:
            analysis_result = workflow_service.pipeline.run_full_analysis(
                document_id,
                notifier=_notify_agent_run,
            )
        except Exception as exc:
            should_retry = isinstance(exc, RETRYABLE_EXCEPTIONS) and self.request.retries < self.max_retries
            logger.exception(
                "Document analysis failed",
                document_id=document_id,
                retries=self.request.retries,
                will_retry=should_retry,
            )
            if should_retry:
                _emit_stage_event(
                    batch_id,
                    "ingestion",
                    status="retrying",
                    progress=35,
                    message=f"Retrying ingestion (attempt {self.request.retries + 1})",
                    document_id=document_id,
                )
                raise self.retry(exc=exc)
            _handle_analysis_failure(batch_id, document_id, exc)
            return
        analysis_dict = analysis_result.to_dict()

    structure_payload = analysis_dict.get("structure") or {}
    analysis_metrics = analysis_dict.get("metrics") or {}
    if analysis_metrics:
        structure_payload.setdefault("metrics", analysis_metrics)
    document_label = analysis_dict.get("document_label") or document_id
    document_proposals = analysis_dict.get("document_proposals") or []
    batch_id = analysis_dict.get("batch_id", batch_id)

    _emit_stage_event(
        batch_id,
        "ingestion",
        status="completed",
        progress=100,
        message="Document ingestion completed",
        document_id=document_id,
        payload={"section_count": len(structure_payload.get("blocks", []))},
    )
    _emit_stage_event(
        batch_id,
        "profiling",
        status="completed",
        progress=100,
        message="Profiling complete",
        document_id=document_id,
        payload={"section_count": len(structure_payload.get("blocks", []))},
    )

    _emit_stage_event(
        batch_id,
        "schema_synthesis",
        status="processing",
        progress=60,
        message=(
            f"Generated {len(document_proposals)} schema variant(s) for {document_label}"
            if document_proposals
            else f"No schema variants generated for {document_label}"
        ),
        document_id=document_id,
        payload={
            "scope": "document",
            "schema_count": len(document_proposals),
            "documentId": document_id,
            "documentLabel": document_label,
            "analysisMetrics": analysis_metrics,
        },
    )

    generate_schemas_task.delay(batch_id=batch_id)



@shared_task(
    name="schemas.generate",
    bind=True,
    max_retries=3,
    retry_backoff=10,
    retry_backoff_max=90,
    retry_jitter=True,
)
def generate_schemas_task(self, batch_id: str) -> None:
    batch_summary: dict[str, Any] = {}
    with session_scope() as session:
        batch = session.get(Batch, batch_id)
        if batch is None:
            logger.warning("Batch not found while generating schemas", batch_id=batch_id)
            return
        batch.status = BatchStatus.PROCESSING
        batch.updated_at = datetime.utcnow()

        in_flight = session.exec(
            select(Document).where(
                Document.batch_id == batch_id,
                Document.status.notin_((DocumentStatus.COMPLETED, DocumentStatus.FAILED)),
            )
        ).all()
        if in_flight:
            _emit_stage_event(
                batch_id,
                "schema_synthesis",
                status="processing",
                progress=35,
                message="Waiting for remaining documents before unified schema",
                payload={"scope": "unified", "pending_documents": len(in_flight)},
            )
            return

        records = session.exec(
            select(StructuralMap, Document)
            .join(Document, StructuralMap.document_id == Document.id)
            .where(Document.batch_id == batch_id)
        ).all()

        document_structures: list[dict[str, Any]] = []
        for structural_map, document in records:
            sections = structural_map.sections or {}
            doc_payload = dict(sections)
            doc_payload.setdefault("blocks", [])
            doc_payload["title"] = document.filename
            document_structures.append(doc_payload)

        batch_summary = build_batch_summary(document_structures)

        _emit_stage_event(
            batch_id,
            "schema_synthesis",
            status="processing",
            progress=60,
            message="Generating unified schema proposals",
            payload={"scope": "unified"},
        )

        try:
            proposals = schema_synthesis_service.propose_unified_schema(
                document_structures,
                batch_context=batch_summary,
            )
        except Exception as exc:  # noqa: BLE001
            should_retry = isinstance(exc, RETRYABLE_EXCEPTIONS) and self.request.retries < self.max_retries
            logger.exception(
                "Unified schema synthesis failed",
                batch_id=batch_id,
                retries=self.request.retries,
                will_retry=should_retry,
            )
            if should_retry:
                _emit_stage_event(
                    batch_id,
                    "schema_synthesis",
                    status="retrying",
                    progress=70,
                    message=f"Retrying unified schema synthesis (attempt {self.request.retries + 1})",
                    payload={"scope": "unified"},
                )
                raise self.retry(exc=exc)
            _emit_stage_event(
                batch_id,
                "schema_synthesis",
                status="failed",
                progress=100,
                message=str(exc),
                payload={"scope": "unified"},
            )
            return

        existing_unified = session.exec(
            select(SchemaProposal).where(
                SchemaProposal.batch_id == batch_id,
                SchemaProposal.document_id.is_(None),
            )
        ).all()
        for proposal in existing_unified:
            session.delete(proposal)
        session.flush()

        created_ids: list[str] = []
        for proposal_data in proposals:
            definition = {"fields": proposal_data.get("fields", [])}
            proposal = SchemaProposal(
                batch_id=batch_id,
                document_id=None,
                title=proposal_data.get("title", "Unified Schema"),
                confidence=proposal_data.get("confidence", 0.5),
                definition=definition,
            )
            session.add(proposal)
            session.flush()
            created_ids.append(proposal.id)

    logger.info(
        "Unified schema synthesis completed",
        batch_id=batch_id,
        proposal_count=len(proposals),
    )
    _emit_stage_event(
        batch_id,
        "schema_synthesis",
        status="completed",
        progress=100,
        message="Unified schema proposals generated",
        payload={
            "scope": "unified",
            "proposal_count": len(proposals),
            "proposal_ids": created_ids,
            "batch_summary": batch_summary,
        },
    )


@shared_task(name="extraction.run")
def extraction_task(batch_id: str, schema_ids: list[str], extraction_job_id: str) -> None:
    logger.info(
        "Extraction job started",
        batch_id=batch_id,
        schema_ids=schema_ids,
        extraction_job_id=extraction_job_id,
    )

    artifacts = load_extraction_artifacts(batch_id, schema_ids)
    total_tables = sum(len(doc.normalized_tables) for doc in artifacts.documents)
    logger.info(
        "Extraction artifacts prepared",
        batch_id=batch_id,
        extraction_job_id=extraction_job_id,
        document_count=len(artifacts.documents),
        normalized_table_count=total_tables,
        schema_count=len(artifacts.schemas),
    )
    # Get batch extraction mode
    extraction_mode = ExtractionMode.HYBRID
    with session_scope() as session:
        batch = session.get(Batch, batch_id)
        if batch and batch.extraction_mode:
            extraction_mode = batch.extraction_mode

    with session_scope() as session:
        job = session.get(ExtractionJob, extraction_job_id)
        if job is None:
            logger.warning(
                "Extraction job missing",
                extraction_job_id=extraction_job_id,
                batch_id=batch_id,
            )
            return
        job.status = ExtractionJobStatus.RUNNING
        job.started_at = datetime.utcnow()
        job.updated_at = datetime.utcnow()
        _emit_stage_event(
            batch_id,
            "extraction",
            status="processing",
            progress=10,
            message=f"Extraction job running (mode: {extraction_mode.value})",
            payload={"schema_ids": schema_ids, "extraction_mode": extraction_mode.value},
        )

    def _estimate_total_pairs() -> int:
        total = 0
        for schema in artifacts.schemas:
            document_id = schema.get("document_id")
            if document_id:
                total += sum(1 for doc in artifacts.documents if doc.document_id == document_id)
            else:
                total += len(artifacts.documents)
        return total

    total_pairs = _estimate_total_pairs()
    total_expected = max(total_pairs, 1)
    processed_pairs = 0
    records_total = 0
    documents_seen: set[str] = set()
    strategy_counts: dict[str, int] = {}

    def _handle_result(result: ExtractionResult, context: dict[str, Any]) -> None:
        nonlocal processed_pairs, records_total, total_expected
        processed_pairs += 1
        documents_seen.add(result.document_id)
        records_total += int(context.get("records") or 0)
        strategy = context.get("strategy")
        if strategy:
            strategy_key = str(strategy)
            strategy_counts[strategy_key] = strategy_counts.get(strategy_key, 0) + 1
        total_ctx = context.get("total")
        if isinstance(total_ctx, int) and total_ctx > total_expected:
            total_expected = total_ctx

        fraction = processed_pairs / max(total_expected, 1)
        progress_value = min(95.0, 10.0 + fraction * 80.0)

        schema_label = context.get("schema_title") or context.get("schema_id")
        message = (
            f"Extracted schema {schema_label} for document {result.document_id}"
            if schema_label
            else f"Extraction completed for document {result.document_id}"
        )
        payload = {
            "schema_id": context.get("schema_id"),
            "schema_title": schema_label,
            "confidence": context.get("confidence"),
            "ordinal": context.get("ordinal"),
            "total": context.get("total"),
            "record_count": context.get("records"),
            "matched_fields": context.get("matched_fields"),
            "missing_fields": context.get("missing_fields"),
            "strategy": strategy,
        }
        coverage = context.get("coverage")
        if coverage is not None:
            payload["coverage"] = coverage

        _emit_stage_event(
            batch_id,
            "extraction",
            status="processing",
            progress=progress_value,
            message=message,
            document_id=result.document_id,
            payload=payload,
        )

    extraction_results = run_extraction_agents(
        artifacts,
        extraction_mode=extraction_mode,
        on_result=_handle_result,
    )
    outputs_created = store_extraction_outputs(extraction_job_id, extraction_results)

    with session_scope() as session:
        job = session.get(ExtractionJob, extraction_job_id)
        if job:
            job.status = ExtractionJobStatus.COMPLETED
            job.completed_at = datetime.utcnow()
            job.updated_at = datetime.utcnow()
            batch = session.get(Batch, job.batch_id)
            if batch:
                batch.status = BatchStatus.COMPLETED
                batch.updated_at = datetime.utcnow()
            logger.info(
                "Extraction job completed",
                extraction_job_id=extraction_job_id,
                batch_id=batch_id,
                outputs_created=outputs_created,
                records_total=records_total,
                pairs_processed=processed_pairs,
            )

    final_message = (
        "Extraction artifacts ready"
        if processed_pairs
        else "No extraction targets matched the selected schemas"
    )
    final_payload = {
        "schema_ids": schema_ids,
        "extraction_mode": extraction_mode.value,
        "documents": len(artifacts.documents),
        "documents_processed": len(documents_seen),
        "normalized_tables": total_tables,
        "outputs_created": outputs_created,
        "records_extracted": records_total,
        "pairs_processed": processed_pairs,
        "pairs_expected": total_pairs,
        "strategies": strategy_counts,
    }
    _emit_stage_event(
        batch_id,
        "extraction",
        status="completed",
        progress=100,
        message=final_message,
        payload=final_payload,
    )
