from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlmodel import select

from ..models.database import session_scope
from ..models.entities import AgentPrompt, AgentPromptType, Batch, ExtractionMode
from ..models.schemas import (
    AgentPromptCreate,
    AgentPromptDefaultsResponse,
    AgentPromptListResponse,
    AgentPromptResponse,
    AgentPromptUpdate,
    BatchCreateResponse,
    DocumentAnalysisRequest,
    DocumentAnalysisResponse,
    DocumentIngestResponse,
    DocumentSummary,
    DocumentSummaryListResponse,
    ExtractionConfigResponse,
    ExtractionConfigUpdate,
    EXTRACTION_MODE_DESCRIPTIONS,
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
from ..services.agents.prompts import (
    SUMMARY_SYSTEM_PROMPT,
    TABLE_NORMALIZER_SYSTEM_PROMPT,
    EXTRACTION_SYSTEM_PROMPT,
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


# =============================================================================
# Agent Prompt Endpoints
# =============================================================================

DEFAULT_PROMPTS = {
    "summary": SUMMARY_SYSTEM_PROMPT,
    "table_normalizer": TABLE_NORMALIZER_SYSTEM_PROMPT,
    "extraction": EXTRACTION_SYSTEM_PROMPT,
}


@api_router.get(
    "/prompts",
    response_model=AgentPromptListResponse,
)
async def list_agent_prompts() -> AgentPromptListResponse:
    """List all custom agent prompts."""
    with session_scope() as session:
        prompts = session.exec(select(AgentPrompt)).all()
        return AgentPromptListResponse(
            prompts=[
                AgentPromptResponse(
                    id=p.id,
                    prompt_type=p.prompt_type.value,
                    name=p.name,
                    description=p.description,
                    prompt_text=p.prompt_text,
                    is_active=p.is_active,
                    version=p.version,
                    created_at=p.created_at,
                    updated_at=p.updated_at,
                )
                for p in prompts
            ]
        )


@api_router.get(
    "/prompts/defaults",
    response_model=AgentPromptDefaultsResponse,
)
async def get_default_prompts() -> AgentPromptDefaultsResponse:
    """Get the default (code-defined) prompts for reference."""
    return AgentPromptDefaultsResponse(defaults=DEFAULT_PROMPTS)


@api_router.get(
    "/prompts/{prompt_type}",
    response_model=AgentPromptResponse,
)
async def get_agent_prompt(prompt_type: str) -> AgentPromptResponse:
    """Get a specific agent prompt by type."""
    try:
        prompt_type_enum = AgentPromptType(prompt_type)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid prompt type: {prompt_type}. Valid types: {[t.value for t in AgentPromptType]}",
        )

    with session_scope() as session:
        prompt = session.exec(
            select(AgentPrompt).where(AgentPrompt.prompt_type == prompt_type_enum)
        ).first()

        if not prompt:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No custom prompt found for type: {prompt_type}",
            )

        return AgentPromptResponse(
            id=prompt.id,
            prompt_type=prompt.prompt_type.value,
            name=prompt.name,
            description=prompt.description,
            prompt_text=prompt.prompt_text,
            is_active=prompt.is_active,
            version=prompt.version,
            created_at=prompt.created_at,
            updated_at=prompt.updated_at,
        )


@api_router.post(
    "/prompts",
    response_model=AgentPromptResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_agent_prompt(payload: AgentPromptCreate) -> AgentPromptResponse:
    """Create or replace a custom agent prompt."""
    try:
        prompt_type_enum = AgentPromptType(payload.prompt_type)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid prompt type: {payload.prompt_type}. Valid types: {[t.value for t in AgentPromptType]}",
        )

    with session_scope() as session:
        # Check if prompt already exists for this type
        existing = session.exec(
            select(AgentPrompt).where(AgentPrompt.prompt_type == prompt_type_enum)
        ).first()

        if existing:
            # Update existing prompt and increment version
            existing.name = payload.name
            existing.description = payload.description
            existing.prompt_text = payload.prompt_text
            existing.is_active = payload.is_active
            existing.version += 1
            existing.updated_at = datetime.utcnow()
            session.add(existing)
            session.flush()
            prompt = existing
        else:
            # Create new prompt
            prompt = AgentPrompt(
                prompt_type=prompt_type_enum,
                name=payload.name,
                description=payload.description,
                prompt_text=payload.prompt_text,
                is_active=payload.is_active,
            )
            session.add(prompt)
            session.flush()

        return AgentPromptResponse(
            id=prompt.id,
            prompt_type=prompt.prompt_type.value,
            name=prompt.name,
            description=prompt.description,
            prompt_text=prompt.prompt_text,
            is_active=prompt.is_active,
            version=prompt.version,
            created_at=prompt.created_at,
            updated_at=prompt.updated_at,
        )


@api_router.patch(
    "/prompts/{prompt_type}",
    response_model=AgentPromptResponse,
)
async def update_agent_prompt(
    prompt_type: str,
    payload: AgentPromptUpdate,
) -> AgentPromptResponse:
    """Update an existing agent prompt."""
    try:
        prompt_type_enum = AgentPromptType(prompt_type)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid prompt type: {prompt_type}",
        )

    with session_scope() as session:
        prompt = session.exec(
            select(AgentPrompt).where(AgentPrompt.prompt_type == prompt_type_enum)
        ).first()

        if not prompt:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No custom prompt found for type: {prompt_type}",
            )

        # Update fields that were provided
        if payload.name is not None:
            prompt.name = payload.name
        if payload.description is not None:
            prompt.description = payload.description
        if payload.prompt_text is not None:
            prompt.prompt_text = payload.prompt_text
            prompt.version += 1  # Increment version on text change
        if payload.is_active is not None:
            prompt.is_active = payload.is_active

        prompt.updated_at = datetime.utcnow()
        session.add(prompt)
        session.flush()

        return AgentPromptResponse(
            id=prompt.id,
            prompt_type=prompt.prompt_type.value,
            name=prompt.name,
            description=prompt.description,
            prompt_text=prompt.prompt_text,
            is_active=prompt.is_active,
            version=prompt.version,
            created_at=prompt.created_at,
            updated_at=prompt.updated_at,
        )


@api_router.delete(
    "/prompts/{prompt_type}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_agent_prompt(prompt_type: str) -> None:
    """Delete a custom prompt, reverting to the default."""
    try:
        prompt_type_enum = AgentPromptType(prompt_type)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid prompt type: {prompt_type}",
        )

    with session_scope() as session:
        prompt = session.exec(
            select(AgentPrompt).where(AgentPrompt.prompt_type == prompt_type_enum)
        ).first()

        if not prompt:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No custom prompt found for type: {prompt_type}",
            )

        session.delete(prompt)


@api_router.post(
    "/prompts/{prompt_type}/reset",
    response_model=AgentPromptResponse,
)
async def reset_prompt_to_default(prompt_type: str) -> AgentPromptResponse:
    """Reset a prompt to its default value (creates/updates with default text)."""
    try:
        prompt_type_enum = AgentPromptType(prompt_type)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid prompt type: {prompt_type}",
        )

    default_text = DEFAULT_PROMPTS.get(prompt_type)
    if not default_text:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No default prompt found for type: {prompt_type}",
        )

    with session_scope() as session:
        prompt = session.exec(
            select(AgentPrompt).where(AgentPrompt.prompt_type == prompt_type_enum)
        ).first()

        if prompt:
            prompt.prompt_text = default_text
            prompt.version += 1
            prompt.updated_at = datetime.utcnow()
        else:
            prompt = AgentPrompt(
                prompt_type=prompt_type_enum,
                name=f"Default {prompt_type.replace('_', ' ').title()} Prompt",
                description=f"Default prompt for {prompt_type} agent",
                prompt_text=default_text,
                is_active=True,
            )
            session.add(prompt)

        session.flush()

        return AgentPromptResponse(
            id=prompt.id,
            prompt_type=prompt.prompt_type.value,
            name=prompt.name,
            description=prompt.description,
            prompt_text=prompt.prompt_text,
            is_active=prompt.is_active,
            version=prompt.version,
            created_at=prompt.created_at,
            updated_at=prompt.updated_at,
        )


# =============================================================================
# Extraction Config Endpoints
# =============================================================================


def _build_available_modes() -> list[dict[str, str]]:
    """Build list of available extraction modes with descriptions."""
    return [
        {"mode": mode.value, "description": EXTRACTION_MODE_DESCRIPTIONS[mode.value]}
        for mode in ExtractionMode
    ]


@api_router.get(
    "/batches/{batch_id}/extraction/config",
    response_model=ExtractionConfigResponse,
)
async def get_extraction_config(batch_id: str) -> ExtractionConfigResponse:
    """Get the extraction configuration for a batch."""
    with session_scope() as session:
        batch = session.exec(select(Batch).where(Batch.id == batch_id)).first()
        if not batch:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Batch not found: {batch_id}",
            )

        mode_value = batch.extraction_mode.value if batch.extraction_mode else ExtractionMode.HYBRID.value
        return ExtractionConfigResponse(
            batch_id=batch.id,
            extraction_mode=mode_value,
            extraction_mode_description=EXTRACTION_MODE_DESCRIPTIONS.get(mode_value, ""),
            available_modes=_build_available_modes(),
            updated_at=batch.updated_at,
        )


@api_router.patch(
    "/batches/{batch_id}/extraction/config",
    response_model=ExtractionConfigResponse,
)
async def update_extraction_config(
    batch_id: str,
    payload: ExtractionConfigUpdate,
) -> ExtractionConfigResponse:
    """Update the extraction configuration for a batch."""
    try:
        mode_enum = ExtractionMode(payload.extraction_mode)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid extraction mode: {payload.extraction_mode}. "
                   f"Valid modes: {[m.value for m in ExtractionMode]}",
        )

    with session_scope() as session:
        batch = session.exec(select(Batch).where(Batch.id == batch_id)).first()
        if not batch:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Batch not found: {batch_id}",
            )

        batch.extraction_mode = mode_enum
        batch.updated_at = datetime.utcnow()
        session.add(batch)
        session.flush()

        return ExtractionConfigResponse(
            batch_id=batch.id,
            extraction_mode=batch.extraction_mode.value,
            extraction_mode_description=EXTRACTION_MODE_DESCRIPTIONS.get(batch.extraction_mode.value, ""),
            available_modes=_build_available_modes(),
            updated_at=batch.updated_at,
        )
