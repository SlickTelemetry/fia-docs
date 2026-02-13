from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, List

from fastapi import Depends, HTTPException, UploadFile, status
from sqlmodel import select

from ..core.config import settings
from ..core.dependencies import (
    get_ingestion_service,
    get_progress_manager,
)
from ..models.database import session_scope
from ..models.entities import (
    AgentOutput,
    Batch,
    BatchStatus,
    Document,
    DocumentStatus,
    ExtractionJob,
    ExtractionJobStatus,
    WorkflowRun,
    SchemaProposal,
    generate_id,
)
from ..models.schemas import (
    AgentOutputPayload,
    BatchCreateResponse,
    DocumentAnalysisRequest,
    DocumentAnalysisResponse,
    DocumentAnalysisResult,
    DocumentIngestResponse,
    DocumentMetadata,
    DocumentSummary,
    DocumentSummaryListResponse,
    DocumentWorkflowStateResponse,
    ExtractionResultsResponse,
    SchemaProposalResponse,
    SchemaSelectionRequest,
    SchemaSelectionResponse,
    SchemaVariant,
    ServerDocumentNode,
    ServerDocumentRequest,
    ServerDocumentTreeResponse,
    StagedDocument,
    StagedDocumentListResponse,
    WorkflowAnalysisState,
    WorkflowSummaryState,
)
from ..services.ingestion import IngestionService, PersistedDocument
from .progress_stream import ProgressManager
from ..workers.tasks import extraction_task, process_document_task, summarize_document_task


def _build_server_tree(root: Path, current: Path) -> List[ServerDocumentNode]:
    entries: List[ServerDocumentNode] = []
    if not current.exists():
        return entries
    for item in sorted(current.iterdir(), key=lambda path: (not path.is_dir(), path.name.lower())):
        relative_path = str(item.relative_to(root))
        stat = item.stat()
        modified = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
        if item.is_dir():
            entries.append(
                ServerDocumentNode(
                    name=item.name,
                    path=relative_path,
                    is_dir=True,
                    modified_at=modified,
                    children=_build_server_tree(root, item),
                )
            )
        else:
            entries.append(
                ServerDocumentNode(
                    name=item.name,
                    path=relative_path,
                    is_dir=False,
                    size_bytes=stat.st_size,
                    modified_at=modified,
                )
            )
    return entries


class OrchestratorService:
    """Coordinates ingestion, profiling, schema synthesis, and extraction."""

    def __init__(
        self,
        progress_manager: ProgressManager,
        ingestion_service: IngestionService,
    ) -> None:
        self._progress_manager = progress_manager
        self._ingestion_service = ingestion_service

    @classmethod
    def depends(
        cls,
        manager: ProgressManager = Depends(get_progress_manager),
        ingestion: IngestionService = Depends(get_ingestion_service),
    ) -> "OrchestratorService":
        return cls(progress_manager=manager, ingestion_service=ingestion)

    async def create_batch(self) -> BatchCreateResponse:
        with session_scope() as session:
            batch = Batch()
            session.add(batch)
            session.flush()
            return BatchCreateResponse(batch_id=batch.id)

    async def ingest_document(self, batch_id: str, upload: UploadFile) -> DocumentIngestResponse:
        try:
            self._ingestion_service.validate(upload)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        with session_scope() as session:
            if session.get(Batch, batch_id) is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Batch {batch_id} not found",
                )

        document_id = generate_id()
        persisted: PersistedDocument = await self._ingestion_service.persist(
            upload, document_id=document_id
        )

        with session_scope() as session:
            batch = session.get(Batch, batch_id)
            if batch is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Batch {batch_id} not found",
                )
            document = Document(
                id=document_id,
                batch_id=batch_id,
                filename=upload.filename,
                content_type=upload.content_type or "application/octet-stream",
                size_bytes=persisted.size_bytes,
                storage_path=persisted.uri,
                sha256=persisted.sha256,
                status=DocumentStatus.SUMMARIZING,
            )
            session.add(document)
            batch.status = BatchStatus.PROCESSING
            batch.updated_at = datetime.utcnow()
            session.flush()

        summarize_document_task.delay(document_id=document_id)

        metadata = DocumentMetadata(
            document_id=document_id,
            filename=upload.filename,
            status=DocumentStatus.SUMMARIZING.value,
        )
        return DocumentIngestResponse(batch_id=batch_id, document=metadata)

    async def get_schema_proposals(self, batch_id: str) -> SchemaProposalResponse:
        with session_scope() as session:
            exists = session.get(Batch, batch_id)
            if exists is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Batch {batch_id} not found",
                )
            proposals: List[SchemaProposal] = session.exec(
                select(SchemaProposal).where(SchemaProposal.batch_id == batch_id)
            ).all()

            document_ids = {proposal.document_id for proposal in proposals if proposal.document_id}
            document_labels: dict[str, str] = {}
            if document_ids:
                documents = session.exec(
                    select(Document).where(Document.id.in_(list(document_ids)))
                ).all()
                document_labels = {doc.id: doc.filename for doc in documents}

            variants = [
                SchemaVariant(
                    schema_id=proposal.id,
                    title=proposal.title,
                    confidence=proposal.confidence,
                    document_id=proposal.document_id,
                    document_label=document_labels.get(proposal.document_id) if proposal.document_id else None,
                    fields=proposal.definition.get("fields", []),
                )
                for proposal in proposals
            ]
        return SchemaProposalResponse(batch_id=batch_id, variants=variants)

    async def select_schema(
        self,
        batch_id: str,
        request: SchemaSelectionRequest,
    ) -> SchemaSelectionResponse:
        with session_scope() as session:
            batch = session.get(Batch, batch_id)
            if batch is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Batch {batch_id} not found",
                )
            if not request.schema_ids:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="At least one schema must be selected",
                )

            proposals = session.exec(
                select(SchemaProposal).where(
                    SchemaProposal.batch_id == batch_id,
                    SchemaProposal.id.in_(request.schema_ids),
                )
            ).all()
            existing_ids = [proposal.id for proposal in proposals]
            missing = _missing_ids(existing_ids, request.schema_ids)
            if missing:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Schema ids not found for batch {batch_id}: {', '.join(missing)}",
                )

            job = ExtractionJob(
                batch_id=batch_id,
                status=ExtractionJobStatus.QUEUED,
                schema_ids=request.schema_ids,
            )
            session.add(job)
            batch.status = BatchStatus.PROCESSING
            batch.updated_at = datetime.utcnow()
            session.flush()
            job_id = job.id

        extraction_task.delay(batch_id=batch_id, schema_ids=request.schema_ids, extraction_job_id=job_id)
        return SchemaSelectionResponse(batch_id=batch_id, schema_ids=request.schema_ids, status="queued")

    async def stream_progress(self, job_id: str, payload: dict[str, Any]) -> None:
        await self._progress_manager.push_update(job_id, payload)

    async def list_staged_documents(self) -> StagedDocumentListResponse:
        staged = await self._ingestion_service.list_staged_documents()
        documents = [
            StagedDocument(
                name=item.name,
                uri=item.uri,
                size_bytes=item.size_bytes,
                modified_at=item.modified_at,
            )
            for item in staged
        ]
        return StagedDocumentListResponse(documents=documents)

    async def list_batch_documents(self, batch_id: str) -> DocumentSummaryListResponse:
        with session_scope() as session:
            batch = session.get(Batch, batch_id)
            if batch is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Batch {batch_id} not found",
                )
            records = session.exec(
                select(Document).where(Document.batch_id == batch_id).order_by(Document.created_at.asc())
            ).all()

            summaries = [
                DocumentSummary(
                    document_id=document.id,
                    filename=document.filename,
                    status=document.status.value,
                    summary=document.summary,
                    summary_highlights=document.summary_highlights,
                    summary_generated_at=document.summary_generated_at,
                    word_count=document.word_count,
                    character_count=document.character_count,
                    size_bytes=document.size_bytes,
                    content_type=document.content_type,
                    created_at=document.created_at,
                    updated_at=document.updated_at,
                )
                for document in records
            ]
        return DocumentSummaryListResponse(batch_id=batch_id, documents=summaries)

    async def get_workflow_state(self, batch_id: str, document_id: str) -> DocumentWorkflowStateResponse:
        with session_scope() as session:
            document = session.get(Document, document_id)
            if document is None or document.batch_id != batch_id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Document {document_id} not found in batch {batch_id}",
                )

            workflow_run = session.exec(
                select(WorkflowRun)
                .where(WorkflowRun.document_id == document_id)
                .order_by(WorkflowRun.created_at.desc())
            ).first()

        if workflow_run is None:
            return DocumentWorkflowStateResponse(batch_id=batch_id, document_id=document_id)

        state_payload = workflow_run.state or {}
        summary_data = state_payload.get("summary")
        analysis_data = state_payload.get("analysis")

        summary_state = None
        if isinstance(summary_data, dict) and summary_data:
            summary_state = WorkflowSummaryState(**summary_data)

        analysis_state = None
        if isinstance(analysis_data, dict) and analysis_data:
            analysis_state = WorkflowAnalysisState(
                document_label=analysis_data.get("document_label"),
                structure=analysis_data.get("structure") or {},
                document_proposals=analysis_data.get("document_proposals") or [],
                metrics=analysis_data.get("metrics") or {},
            )

        return DocumentWorkflowStateResponse(
            batch_id=batch_id,
            document_id=document_id,
            run_id=workflow_run.langgraph_run_id,
            status=workflow_run.status.value,
            current_node=workflow_run.current_node,
            summary=summary_state,
            analysis=analysis_state,
            created_at=workflow_run.created_at,
            updated_at=workflow_run.updated_at,
            resumed_at=workflow_run.resumed_at,
        )

    async def list_extraction_results(self, batch_id: str) -> ExtractionResultsResponse:
        with session_scope() as session:
            batch = session.get(Batch, batch_id)
            if batch is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Batch {batch_id} not found",
                )

            rows = session.exec(
                select(AgentOutput, Document, ExtractionJob)
                .join(ExtractionJob, AgentOutput.extraction_job_id == ExtractionJob.id)
                .join(Document, AgentOutput.document_id == Document.id)
                .where(ExtractionJob.batch_id == batch_id)
            ).all()

        outputs: List[AgentOutputPayload] = []
        for agent_output, document, job in rows:
            outputs.append(
                AgentOutputPayload(
                    extraction_job_id=agent_output.extraction_job_id,
                    document_id=agent_output.document_id,
                    document_filename=document.filename,
                    schema_id=agent_output.schema_id,
                    confidence=agent_output.confidence,
                    fia_document_type=agent_output.fia_document_type,
                    fia_schemas_used=agent_output.fia_schemas_used,
                    fia_classification_method=agent_output.fia_classification_method,
                    fia_classification_confidence=agent_output.fia_classification_confidence,
                    fia_validation_result=agent_output.fia_validation_result,
                    payload=agent_output.payload,
                    created_at=agent_output.created_at,
                    updated_at=agent_output.updated_at,
                )
            )

        return ExtractionResultsResponse(batch_id=batch_id, outputs=outputs)

    async def remove_summary(self, batch_id: str, document_id: str) -> DocumentSummary:
        with session_scope() as session:
            batch = session.get(Batch, batch_id)
            if batch is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Batch {batch_id} not found",
                )
            document = session.get(Document, document_id)
            if document is None or document.batch_id != batch_id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Document {document_id} not found in batch {batch_id}",
                )
            if document.status in (DocumentStatus.ANALYSIS_QUEUED, DocumentStatus.PROCESSING):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Cannot remove summary while document analysis is in progress",
                )
            document.summary = None
            document.summary_highlights = None
            document.summary_generated_at = None
            document.updated_at = datetime.utcnow()
            if document.status not in (
                DocumentStatus.SUMMARIZING,
                DocumentStatus.READY_FOR_ANALYSIS,
                DocumentStatus.QUEUED,
            ):
                document.status = DocumentStatus.READY_FOR_ANALYSIS
            session.flush()

            summary = DocumentSummary(
                document_id=document.id,
                filename=document.filename,
                status=document.status.value,
                summary=document.summary,
                summary_highlights=document.summary_highlights,
                summary_generated_at=document.summary_generated_at,
                word_count=document.word_count,
                character_count=document.character_count,
                size_bytes=document.size_bytes,
                content_type=document.content_type,
                created_at=document.created_at,
                updated_at=document.updated_at,
            )
        return summary

    async def start_analysis(
        self,
        batch_id: str,
        request: DocumentAnalysisRequest,
    ) -> DocumentAnalysisResponse:
        requested_ids = request.document_ids or []
        requested_set = {item for item in requested_ids}
        queued_ids: list[str] = []
        skipped: list[DocumentAnalysisResult] = []
        missing: list[str] = []

        with session_scope() as session:
            batch = session.get(Batch, batch_id)
            if batch is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Batch {batch_id} not found",
                )

            query = select(Document).where(Document.batch_id == batch_id)
            if requested_ids:
                query = query.where(Document.id.in_(requested_ids))
            documents = session.exec(query).all()
            found_ids = {doc.id for doc in documents}

            if requested_ids:
                missing = [doc_id for doc_id in requested_set if doc_id not in found_ids]

            now = datetime.utcnow()
            for document in documents:
                status_value = document.status
                if status_value == DocumentStatus.READY_FOR_ANALYSIS:
                    document.status = DocumentStatus.ANALYSIS_QUEUED
                    document.updated_at = now
                    queued_ids.append(document.id)
                elif status_value == DocumentStatus.ANALYSIS_QUEUED:
                    skipped.append(
                        DocumentAnalysisResult(
                            document_id=document.id,
                            status=status_value.value,
                            reason="Analysis already queued",
                        )
                    )
                elif status_value == DocumentStatus.PROCESSING:
                    skipped.append(
                        DocumentAnalysisResult(
                            document_id=document.id,
                            status=status_value.value,
                            reason="Document analysis in progress",
                        )
                    )
                elif status_value == DocumentStatus.COMPLETED:
                    skipped.append(
                        DocumentAnalysisResult(
                            document_id=document.id,
                            status=status_value.value,
                            reason="Document already analyzed",
                        )
                    )
                elif status_value == DocumentStatus.SUMMARIZING:
                    skipped.append(
                        DocumentAnalysisResult(
                            document_id=document.id,
                            status=status_value.value,
                            reason="Summary still processing",
                        )
                    )
                elif status_value == DocumentStatus.FAILED:
                    skipped.append(
                        DocumentAnalysisResult(
                            document_id=document.id,
                            status=status_value.value,
                            reason="Document previously failed; resolve before retrying",
                        )
                    )
                else:
                    skipped.append(
                        DocumentAnalysisResult(
                            document_id=document.id,
                            status=status_value.value,
                            reason="Document cannot be analyzed in its current state",
                        )
                    )

            if queued_ids:
                batch.status = BatchStatus.PROCESSING
                batch.updated_at = now
            session.flush()

        for document_id in queued_ids:
            process_document_task.delay(document_id=document_id)

        return DocumentAnalysisResponse(
            batch_id=batch_id,
            queued=queued_ids,
            skipped=skipped,
            missing=missing,
        )

    async def ingest_from_server(self, batch_id: str, request: ServerDocumentRequest) -> DocumentIngestResponse:
        source_path = request.resolve_path()
        with session_scope() as session:
            if session.get(Batch, batch_id) is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Batch {batch_id} not found",
                )

        document_id = generate_id()
        persisted = await self._ingestion_service.persist_from_local(source_path, document_id=document_id)

        with session_scope() as session:
            batch = session.get(Batch, batch_id)
            if batch is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Batch {batch_id} not found",
                )
            document = Document(
                id=document_id,
                batch_id=batch_id,
                filename=source_path.name,
                content_type="application/octet-stream",
                size_bytes=persisted.size_bytes,
                storage_path=persisted.uri,
                sha256=persisted.sha256,
                status=DocumentStatus.SUMMARIZING,
            )
            session.add(document)
            batch.status = BatchStatus.PROCESSING
            batch.updated_at = datetime.utcnow()
            session.flush()

        summarize_document_task.delay(document_id=document_id)
        metadata = DocumentMetadata(
            document_id=document_id,
            filename=source_path.name,
            status=DocumentStatus.SUMMARIZING.value,
        )
        return DocumentIngestResponse(batch_id=batch_id, document=metadata)

    async def list_server_documents(self) -> ServerDocumentTreeResponse:
        root = Path(settings.server_source_directory).resolve()
        root.mkdir(parents=True, exist_ok=True)
        entries = _build_server_tree(root, root)
        return ServerDocumentTreeResponse(root=str(root), entries=entries)


def _missing_ids(found_ids: Iterable[str], requested_ids: Iterable[str]) -> List[str]:
    found_set = {item for item in found_ids}
    return [item for item in requested_ids if item not in found_set]
