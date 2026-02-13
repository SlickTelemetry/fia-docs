from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from pydantic import BaseModel, Field

from ..core.config import settings


class BatchCreateResponse(BaseModel):
    batch_id: str = Field(..., description="Identifier for the created batch.")


class DocumentMetadata(BaseModel):
    document_id: str
    filename: str
    status: str


class DocumentIngestResponse(BaseModel):
    batch_id: str
    document: DocumentMetadata


class DocumentSummary(BaseModel):
    document_id: str
    filename: str
    status: str
    summary: Optional[str] = None
    summary_highlights: Optional[List[str]] = None
    summary_generated_at: Optional[datetime] = None
    word_count: Optional[int] = None
    character_count: Optional[int] = None
    size_bytes: Optional[int] = None
    content_type: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class DocumentSummaryListResponse(BaseModel):
    batch_id: str
    documents: List[DocumentSummary]


class DocumentAnalysisRequest(BaseModel):
    document_ids: Optional[List[str]] = None


class DocumentAnalysisResult(BaseModel):
    document_id: str
    status: str
    reason: str


class DocumentAnalysisResponse(BaseModel):
    batch_id: str
    queued: List[str]
    skipped: List[DocumentAnalysisResult] = Field(default_factory=list)
    missing: List[str] = Field(default_factory=list)


class SchemaField(BaseModel):
    name: str
    type: str
    title: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    sample_value: Optional[Any] = None
    nullable: Optional[bool] = None
    required: Optional[bool] = None
    format: Optional[str] = None
    unit: Optional[str] = None
    enum_values: Optional[List[Any]] = None
    items: Optional["SchemaField"] = None
    properties: Optional[List["SchemaField"]] = None
    source_section: Optional[str] = None
    regex: Optional[str] = None
    # Array/table specific fields
    row_count: Optional[int] = None
    full_data: Optional[List[Any]] = None


class SchemaVariant(BaseModel):
    schema_id: str
    title: str
    confidence: float
    document_id: Optional[str] = None
    document_label: Optional[str] = None
    fields: List[SchemaField]


class SchemaProposalResponse(BaseModel):
    batch_id: str
    variants: List[SchemaVariant]


class SchemaSelectionRequest(BaseModel):
    schema_ids: List[str]


class SchemaSelectionResponse(BaseModel):
    batch_id: str
    schema_ids: List[str]
    status: str = "queued"


class WorkflowSummaryState(BaseModel):
    summary_text: Optional[str] = None
    highlights: List[str] = Field(default_factory=list)
    preview: Optional[str] = None
    word_count: Optional[int] = None
    character_count: Optional[int] = None
    metrics: Dict[str, Any] = Field(default_factory=dict)


class WorkflowAnalysisState(BaseModel):
    document_label: Optional[str] = None
    structure: Dict[str, Any] = Field(default_factory=dict)
    document_proposals: List[Dict[str, Any]] = Field(default_factory=list)
    metrics: Dict[str, Any] = Field(default_factory=dict)


class DocumentWorkflowStateResponse(BaseModel):
    batch_id: str
    document_id: str
    run_id: Optional[str] = None
    status: Optional[str] = None
    current_node: Optional[str] = None
    summary: Optional[WorkflowSummaryState] = None
    analysis: Optional[WorkflowAnalysisState] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    resumed_at: Optional[datetime] = None


class AgentOutputPayload(BaseModel):
    extraction_job_id: str
    document_id: str
    document_filename: Optional[str] = None
    schema_id: str
    confidence: Optional[float] = None
    fia_document_type: Optional[str] = None
    fia_schemas_used: Optional[List[str]] = None
    fia_classification_method: Optional[str] = None
    fia_classification_confidence: Optional[float] = None
    fia_validation_result: Optional[Dict[str, Any]] = None
    payload: Dict[str, Any]
    created_at: datetime
    updated_at: datetime


class ExtractionResultsResponse(BaseModel):
    batch_id: str
    outputs: List[AgentOutputPayload]


class StagedDocument(BaseModel):
    name: str = Field(..., description="File name within the staging directory or bucket prefix.")
    uri: str = Field(..., description="Absolute URI or filesystem path to the staged file.")
    size_bytes: Optional[int] = Field(
        default=None,
        description="Size of the staged file in bytes, if available.",
    )
    modified_at: Optional[datetime] = Field(
        default=None,
        description="Last modified timestamp of the staged file, if available.",
    )


class StagedDocumentListResponse(BaseModel):
    documents: List[StagedDocument]


class ProgressEvent(BaseModel):
    jobId: str
    stage: str
    progress: float
    status: Optional[str] = None
    message: Optional[str] = None
    timestamp: Optional[str] = None
    documentId: Optional[str] = None
    payload: Optional[dict] = None


class ServerDocumentRequest(BaseModel):
    filename: str

    def resolve_path(self) -> Path:
        candidate = Path(settings.server_source_directory) / self.filename
        resolved = candidate.resolve()
        base = Path(settings.server_source_directory).resolve()
        if not str(resolved).startswith(str(base)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Requested file is outside the allowed directory",
            )
        if not resolved.exists() or not resolved.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Server document not found",
            )
        return resolved


class ServerDocumentNode(BaseModel):
    name: str
    path: str
    is_dir: bool
    size_bytes: Optional[int] = None
    modified_at: Optional[datetime] = None
    children: Optional[List["ServerDocumentNode"]] = None


class ServerDocumentTreeResponse(BaseModel):
    root: str
    entries: List[ServerDocumentNode]


ServerDocumentNode.model_rebuild()
SchemaField.model_rebuild()


# =============================================================================
# Agent Prompt Schemas
# =============================================================================


class AgentPromptBase(BaseModel):
    """Base schema for agent prompts."""
    name: str = Field(..., description="Display name for the prompt")
    description: Optional[str] = Field(None, description="Description of what this prompt does")
    prompt_text: str = Field(..., description="The actual prompt text sent to the LLM")
    is_active: bool = Field(True, description="Whether this prompt is currently active")


class AgentPromptCreate(AgentPromptBase):
    """Schema for creating a new agent prompt."""
    prompt_type: str = Field(..., description="Type of prompt: summary, table_normalizer, extraction")


class AgentPromptUpdate(BaseModel):
    """Schema for updating an existing agent prompt."""
    name: Optional[str] = None
    description: Optional[str] = None
    prompt_text: Optional[str] = None
    is_active: Optional[bool] = None


class AgentPromptResponse(AgentPromptBase):
    """Schema for agent prompt responses."""
    id: str
    prompt_type: str
    version: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AgentPromptListResponse(BaseModel):
    """Response containing list of agent prompts."""
    prompts: List[AgentPromptResponse]


class AgentPromptDefaultsResponse(BaseModel):
    """Response containing default prompts (from code)."""
    defaults: Dict[str, str] = Field(
        ...,
        description="Map of prompt_type to default prompt text"
    )


# =============================================================================
# Extraction Config Schemas
# =============================================================================


EXTRACTION_MODE_DESCRIPTIONS = {
    "heuristic": "Fast column-matching only, no LLM. Best for quick processing with known table formats.",
    "llm_only": "Always use LLM for extraction. Maximum accuracy but slower, best for complex documents.",
    "hybrid": "Heuristic first, LLM fallback if low confidence. Balanced approach (default).",
    "schema_aware": "Use predefined FIA schema definitions. Best for FIA documents with known structures.",
}


class ExtractionConfigResponse(BaseModel):
    """Response containing extraction configuration for a batch."""
    batch_id: str
    extraction_mode: str = Field(..., description="Current extraction mode")
    extraction_mode_description: str = Field(..., description="Description of the extraction mode")
    available_modes: List[Dict[str, str]] = Field(
        default_factory=list,
        description="List of available extraction modes with descriptions"
    )
    updated_at: datetime

    class Config:
        from_attributes = True


class ExtractionConfigUpdate(BaseModel):
    """Schema for updating extraction configuration."""
    extraction_mode: str = Field(
        ...,
        description="Extraction mode: heuristic, llm_only, hybrid, or schema_aware"
    )
