from fastapi import APIRouter, Depends, UploadFile, status

from ..models.schemas import (
    BatchCreateResponse,
    DocumentAnalysisRequest,
    DocumentAnalysisResponse,
    DocumentIngestResponse,
    DocumentSummary,
    DocumentSummaryListResponse,
    ProgressEvent,
    ServerDocumentRequest,
    ServerDocumentTreeResponse,
    SchemaProposalResponse,
    SchemaSelectionRequest,
    SchemaSelectionResponse,
    StagedDocumentListResponse,
    DocumentWorkflowStateResponse,
    ExtractionResultsResponse,
)
from ..services.orchestrator import OrchestratorService
from ..core.dependencies import get_progress_manager
from ..services.progress_stream import ProgressManager

api_router = APIRouter(prefix="/api/v1")


@api_router.post(
    "/batches",
    response_model=BatchCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_batch(
    orchestrator: OrchestratorService = Depends(OrchestratorService.depends),
) -> BatchCreateResponse:
    """Create a new processing batch."""
    return await orchestrator.create_batch()


@api_router.post(
    "/batches/{batch_id}/documents",
    response_model=DocumentIngestResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_document(
    batch_id: str,
    file: UploadFile,
    orchestrator: OrchestratorService = Depends(OrchestratorService.depends),
) -> DocumentIngestResponse:
    """Validate and ingest a document, enqueueing downstream tasks."""
    return await orchestrator.ingest_document(batch_id=batch_id, upload=file)


@api_router.get(
    "/batches/{batch_id}/documents",
    response_model=DocumentSummaryListResponse,
)
async def list_batch_documents(
    batch_id: str,
    orchestrator: OrchestratorService = Depends(OrchestratorService.depends),
) -> DocumentSummaryListResponse:
    """Return uploaded documents and their summaries for a batch."""
    return await orchestrator.list_batch_documents(batch_id=batch_id)


@api_router.get(
    "/batches/{batch_id}/documents/{document_id}/workflow",
    response_model=DocumentWorkflowStateResponse,
)
async def fetch_document_workflow_state(
    batch_id: str,
    document_id: str,
    orchestrator: OrchestratorService = Depends(OrchestratorService.depends),
) -> DocumentWorkflowStateResponse:
    """Retrieve the latest LangGraph workflow state for a document."""
    return await orchestrator.get_workflow_state(batch_id=batch_id, document_id=document_id)


@api_router.post(
    "/batches/{batch_id}/analysis/start",
    response_model=DocumentAnalysisResponse,
)
async def start_batch_analysis(
    batch_id: str,
    payload: DocumentAnalysisRequest,
    orchestrator: OrchestratorService = Depends(OrchestratorService.depends),
) -> DocumentAnalysisResponse:
    """Queue deeper analysis for one or more documents once summaries have been reviewed."""
    return await orchestrator.start_analysis(batch_id=batch_id, request=payload)


@api_router.delete(
    "/batches/{batch_id}/documents/{document_id}/summary",
    response_model=DocumentSummary,
)
async def remove_document_summary(
    batch_id: str,
    document_id: str,
    orchestrator: OrchestratorService = Depends(OrchestratorService.depends),
) -> DocumentSummary:
    """Remove an existing summary, allowing the user to reset the review state."""
    return await orchestrator.remove_summary(batch_id=batch_id, document_id=document_id)


@api_router.get(
    "/batches/{batch_id}/schemas",
    response_model=SchemaProposalResponse,
)
async def get_schema_proposals(
    batch_id: str,
    orchestrator: OrchestratorService = Depends(OrchestratorService.depends),
) -> SchemaProposalResponse:
    """Fetch synthesized schema proposals for a batch."""
    return await orchestrator.get_schema_proposals(batch_id=batch_id)


@api_router.post(
    "/batches/{batch_id}/schemas/select",
    response_model=SchemaSelectionResponse,
)
async def select_schema(
    batch_id: str,
    payload: SchemaSelectionRequest,
    orchestrator: OrchestratorService = Depends(OrchestratorService.depends),
) -> SchemaSelectionResponse:
    """Persist schema selections and trigger targeted extraction."""
    return await orchestrator.select_schema(batch_id=batch_id, request=payload)


@api_router.post(
    "/batches/{batch_id}/documents/{document_id}/workflow/resume",
    response_model=DocumentAnalysisResponse,
)
async def resume_document_workflow(
    batch_id: str,
    document_id: str,
    orchestrator: OrchestratorService = Depends(OrchestratorService.depends),
) -> DocumentAnalysisResponse:
    """Queue analysis for a single document, resuming its LangGraph workflow."""
    request = DocumentAnalysisRequest(document_ids=[document_id])
    return await orchestrator.start_analysis(batch_id=batch_id, request=request)


@api_router.get(
    "/storage/documents",
    response_model=StagedDocumentListResponse,
)
async def list_staged_documents(
    orchestrator: OrchestratorService = Depends(OrchestratorService.depends),
) -> StagedDocumentListResponse:
    """List files currently staged in the configured storage backend."""
    return await orchestrator.list_staged_documents()


@api_router.post(
    "/progress/publish",
    status_code=status.HTTP_202_ACCEPTED,
)
async def publish_progress(
    event: ProgressEvent,
    manager: ProgressManager = Depends(get_progress_manager),
) -> dict[str, str]:
    """Broadcast a progress update to connected websocket clients."""
    await manager.push_update(event.jobId, event.dict())
    return {"status": "accepted"}


@api_router.get(
    "/storage/server-docs",
    response_model=ServerDocumentTreeResponse,
)
async def list_server_documents_tree(
    orchestrator: OrchestratorService = Depends(OrchestratorService.depends),
) -> ServerDocumentTreeResponse:
    """List files available in the configured server documents directory."""
    return await orchestrator.list_server_documents()


@api_router.post(
    "/batches/{batch_id}/documents/from-server",
    response_model=DocumentIngestResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_document_from_server(
    batch_id: str,
    request: ServerDocumentRequest,
    orchestrator: OrchestratorService = Depends(OrchestratorService.depends),
    ) -> DocumentIngestResponse:
    """Ingest a document that already resides on the server's source directory."""
    return await orchestrator.ingest_from_server(batch_id=batch_id, request=request)


@api_router.get(
    "/batches/{batch_id}/extraction/results",
    response_model=ExtractionResultsResponse,
)
async def list_extraction_results(
    batch_id: str,
    orchestrator: OrchestratorService = Depends(OrchestratorService.depends),
) -> ExtractionResultsResponse:
    """Return stored extraction outputs for a batch."""
    return await orchestrator.list_extraction_results(batch_id=batch_id)
