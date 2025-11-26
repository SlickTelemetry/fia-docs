from __future__ import annotations

from tempfile import SpooledTemporaryFile
from typing import Iterable, Optional

from starlette.datastructures import UploadFile

from ..core.dependencies import get_ingestion_service, get_progress_manager
from ..models.schemas import (
    BatchCreateResponse,
    DocumentAnalysisRequest,
    DocumentAnalysisResponse,
    DocumentIngestResponse,
    DocumentSummary,
    DocumentSummaryListResponse,
    DocumentWorkflowStateResponse,
    ExtractionResultsResponse,
    SchemaProposalResponse,
    SchemaSelectionRequest,
    SchemaSelectionResponse,
    ServerDocumentRequest,
    ServerDocumentTreeResponse,
)
from ..services.orchestrator import OrchestratorService
from ..services.progress_stream import ProgressManager


class BackendClient:
    """Thin synchronous façade over the orchestrator service for NiceGUI."""

    def __init__(self) -> None:
        self._progress_manager = get_progress_manager()
        self._orchestrator = OrchestratorService(
            progress_manager=self._progress_manager,
            ingestion_service=get_ingestion_service(),
        )

    @property
    def progress_manager(self) -> ProgressManager:
        return self._progress_manager

    async def create_batch(self) -> BatchCreateResponse:
        return await self._orchestrator.create_batch()

    async def upload_bytes(
        self,
        batch_id: str,
        *,
        filename: str,
        content_type: Optional[str],
        data: bytes,
    ) -> DocumentIngestResponse:
        upload = self._build_upload_file(filename, content_type, data)
        return await self._orchestrator.ingest_document(batch_id=batch_id, upload=upload)

    async def list_documents(self, batch_id: str) -> DocumentSummaryListResponse:
        return await self._orchestrator.list_batch_documents(batch_id=batch_id)

    async def start_analysis(self, batch_id: str, document_ids: Optional[list[str]] = None) -> DocumentAnalysisResponse:
        request = DocumentAnalysisRequest(document_ids=document_ids)
        return await self._orchestrator.start_analysis(batch_id=batch_id, request=request)

    async def remove_summary(self, batch_id: str, document_id: str) -> DocumentSummary:
        return await self._orchestrator.remove_summary(batch_id=batch_id, document_id=document_id)

    async def get_workflow_state(self, batch_id: str, document_id: str) -> DocumentWorkflowStateResponse:
        return await self._orchestrator.get_workflow_state(batch_id=batch_id, document_id=document_id)

    async def get_schema_proposals(self, batch_id: str) -> SchemaProposalResponse:
        return await self._orchestrator.get_schema_proposals(batch_id=batch_id)

    async def select_schemas(self, batch_id: str, schema_ids: Iterable[str]) -> SchemaSelectionResponse:
        request = SchemaSelectionRequest(schema_ids=list(schema_ids))
        return await self._orchestrator.select_schema(batch_id=batch_id, request=request)

    async def list_server_documents(self) -> ServerDocumentTreeResponse:
        return await self._orchestrator.list_server_documents()

    async def ingest_server_documents(self, batch_id: str, paths: Iterable[str]) -> list[DocumentIngestResponse]:
        responses: list[DocumentIngestResponse] = []
        for path in paths:
            request = ServerDocumentRequest(filename=path)
            responses.append(
                await self._orchestrator.ingest_from_server(batch_id=batch_id, request=request)
            )
        return responses

    async def list_extraction_results(self, batch_id: str) -> ExtractionResultsResponse:
        return await self._orchestrator.list_extraction_results(batch_id=batch_id)

    @staticmethod
    def _build_upload_file(filename: str, content_type: Optional[str], data: bytes) -> UploadFile:
        buffer = SpooledTemporaryFile(max_size=10_000_000)
        buffer.write(data)
        buffer.seek(0)
        return UploadFile(filename=filename, content_type=content_type or "application/octet-stream", file=buffer)


backend_client = BackendClient()
