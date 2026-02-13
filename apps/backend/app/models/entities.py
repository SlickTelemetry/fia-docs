from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional
from uuid import uuid4

from sqlalchemy import Column, Enum as SAEnum, ForeignKey, JSON, Text
from pydantic import field_validator
from sqlmodel import Field, SQLModel


def generate_id() -> str:
    return uuid4().hex


class BatchStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ExtractionMode(str, Enum):
    """Extraction modes for document processing."""
    HEURISTIC = "heuristic"       # Fast column-matching only, no LLM
    LLM_ONLY = "llm_only"         # Always use LLM for extraction
    HYBRID = "hybrid"             # Heuristic first, LLM fallback if low confidence
    SCHEMA_AWARE = "schema_aware" # Use predefined FIA schema definitions


class DocumentStatus(str, Enum):
    QUEUED = "queued"
    SUMMARIZING = "summarizing"
    READY_FOR_ANALYSIS = "ready_for_analysis"
    ANALYSIS_QUEUED = "analysis_queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ExtractionJobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class WorkflowStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    AWAITING_REVIEW = "awaiting_review"
    COMPLETED = "completed"
    FAILED = "failed"


class Batch(SQLModel, table=True):
    __tablename__ = "batches"

    id: str = Field(default_factory=generate_id, primary_key=True, index=True)
    status: BatchStatus = Field(default=BatchStatus.PENDING, nullable=False)
    extraction_mode: ExtractionMode = Field(
        default=ExtractionMode.HYBRID,
        sa_column=Column(
            SAEnum(
                ExtractionMode,
                name="extractionmode",
                native_enum=True,
                values_callable=lambda enum_cls: [member.value for member in enum_cls],
            ),
            nullable=False,
            server_default=ExtractionMode.HYBRID.value,
        ),
    )
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


class Document(SQLModel, table=True):
    __tablename__ = "documents"

    id: str = Field(default_factory=generate_id, primary_key=True, index=True)
    batch_id: str = Field(foreign_key="batches.id", index=True, nullable=False)
    filename: str = Field(..., nullable=False)
    content_type: str = Field(..., nullable=False)
    size_bytes: int = Field(default=0, nullable=False)
    storage_path: str = Field(..., nullable=False)
    sha256: Optional[str] = Field(default=None, index=True, nullable=True)
    status: DocumentStatus = Field(default=DocumentStatus.QUEUED, nullable=False)
    summary: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    summary_highlights: Optional[list[str]] = Field(
        default=None,
        sa_column=Column(JSON, nullable=True),
    )
    summary_generated_at: Optional[datetime] = Field(default=None, nullable=True)
    word_count: Optional[int] = Field(default=None, nullable=True)
    character_count: Optional[int] = Field(default=None, nullable=True)
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


class StructuralMap(SQLModel, table=True):
    __tablename__ = "structural_maps"

    id: str = Field(default_factory=generate_id, primary_key=True)
    document_id: str = Field(foreign_key="documents.id", unique=True, nullable=False)
    sections: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSON, nullable=False),
    )
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


class SchemaProposal(SQLModel, table=True):
    __tablename__ = "schema_proposals"

    id: str = Field(default_factory=generate_id, primary_key=True)
    batch_id: str = Field(foreign_key="batches.id", index=True, nullable=False)
    document_id: Optional[str] = Field(
        default=None,
        foreign_key="documents.id",
        index=True,
        nullable=True,
    )
    title: str = Field(..., nullable=False)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    definition: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSON, nullable=False),
    )
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


class ExtractionJob(SQLModel, table=True):
    __tablename__ = "extraction_jobs"

    id: str = Field(default_factory=generate_id, primary_key=True)
    batch_id: str = Field(foreign_key="batches.id", index=True, nullable=False)
    status: ExtractionJobStatus = Field(default=ExtractionJobStatus.QUEUED, nullable=False)
    schema_ids: list[str] = Field(
        default_factory=list,
        sa_column=Column(JSON, nullable=False),
    )
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    started_at: Optional[datetime] = Field(default=None, nullable=True)
    completed_at: Optional[datetime] = Field(default=None, nullable=True)


class AgentOutput(SQLModel, table=True):
    __tablename__ = "agent_outputs"

    id: str = Field(default_factory=generate_id, primary_key=True)
    extraction_job_id: str = Field(foreign_key="extraction_jobs.id", index=True, nullable=False)
    document_id: str = Field(foreign_key="documents.id", index=True, nullable=False)
    schema_id: str = Field(..., nullable=False)
    payload: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSON, nullable=False),
    )
    confidence: Optional[float] = Field(default=None)
    fia_document_type: Optional[str] = Field(default=None, nullable=True)
    fia_schemas_used: Optional[list[str]] = Field(
        default=None,
        sa_column=Column(JSON, nullable=True),
    )
    fia_classification_method: Optional[str] = Field(default=None, nullable=True)
    fia_classification_confidence: Optional[float] = Field(default=None, nullable=True)
    fia_validation_result: Optional[Dict[str, Any]] = Field(
        default=None,
        sa_column=Column(JSON, nullable=True),
    )
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


class DocumentClassification(SQLModel, table=True):
    __tablename__ = "document_classifications"

    id: str = Field(default_factory=generate_id, primary_key=True)
    extraction_job_id: str = Field(foreign_key="extraction_jobs.id", index=True, nullable=False)
    document_id: str = Field(foreign_key="documents.id", index=True, nullable=False)
    document_type: str = Field(..., nullable=False)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    classification_method: str = Field(..., nullable=False)
    matched_pattern: Optional[str] = Field(default=None, nullable=True)
    matched_indicators: Optional[list[str]] = Field(
        default=None,
        sa_column=Column(JSON, nullable=True),
    )
    schemas_applied: Optional[list[str]] = Field(
        default=None,
        sa_column=Column(JSON, nullable=True),
    )
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


class WorkflowRun(SQLModel, table=True):
    __tablename__ = "workflow_runs"

    id: str = Field(default_factory=generate_id, primary_key=True)
    document_id: str = Field(foreign_key="documents.id", index=True, nullable=False)
    langgraph_run_id: str = Field(..., nullable=False, index=True)
    status: WorkflowStatus = Field(
        default=WorkflowStatus.PENDING,
        sa_column=Column(
            SAEnum(
                WorkflowStatus,
                name="workflowstatus",
                native_enum=True,
                values_callable=lambda enum_cls: [member.value for member in enum_cls],
            ),
            nullable=False,
            server_default=WorkflowStatus.PENDING.value,
        ),
    )
    current_node: Optional[str] = Field(default=None, nullable=True)
    state: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSON, nullable=False),
    )
    checkpoint: Optional[Dict[str, Any]] = Field(
        default=None,
        sa_column=Column(JSON, nullable=True),
    )
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    resumed_at: Optional[datetime] = Field(default=None, nullable=True)

    @field_validator("status", mode="before")
    def _normalize_status(cls, value: WorkflowStatus | str) -> WorkflowStatus:
        if isinstance(value, WorkflowStatus):
            return value
        if isinstance(value, str):
            value_lower = value.lower()
            try:
                return WorkflowStatus(value_lower)
            except ValueError:
                try:
                    return WorkflowStatus[value.upper()]
                except KeyError as exc:
                    raise ValueError(f"Unsupported workflow status: {value}") from exc
        raise ValueError(f"Unsupported workflow status type: {type(value)!r}")


class NormalizedTableOutput(SQLModel, table=True):
    __tablename__ = "normalized_table_outputs"

    id: str = Field(default_factory=generate_id, primary_key=True)
    workflow_run_id: Optional[str] = Field(
        default=None,
        foreign_key="workflow_runs.id",
        index=True,
        nullable=True,
    )
    document_id: str = Field(foreign_key="documents.id", index=True, nullable=False)
    table_name: str = Field(..., nullable=False)
    element_id: Optional[str] = Field(default=None, nullable=True)
    page_number: Optional[int] = Field(default=None, nullable=True)
    records: list[dict[str, Any]] = Field(
        default_factory=list,
        sa_column=Column(JSON, nullable=False),
    )
    schema_data: dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSON, nullable=False),
    )
    metadata_json: dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSON, nullable=False),
    )
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


class DocumentSchemaSnapshot(SQLModel, table=True):
    __tablename__ = "document_schema_snapshots"

    id: str = Field(default_factory=generate_id, primary_key=True)
    workflow_run_id: Optional[str] = Field(
        default=None,
        foreign_key="workflow_runs.id",
        index=True,
        nullable=True,
    )
    document_id: str = Field(foreign_key="documents.id", index=True, nullable=False)
    schemas: list[dict[str, Any]] = Field(
        default_factory=list,
        sa_column=Column(JSON, nullable=False),
    )
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


class AgentPromptType(str, Enum):
    """Types of agent prompts that can be customized."""
    SUMMARY = "summary"
    TABLE_NORMALIZER = "table_normalizer"
    EXTRACTION = "extraction"


class AgentPrompt(SQLModel, table=True):
    """Stores custom prompts for AI agents, allowing domain-specific customization."""
    __tablename__ = "agent_prompts"

    id: str = Field(default_factory=generate_id, primary_key=True)
    prompt_type: AgentPromptType = Field(
        ...,
        sa_column=Column(
            SAEnum(
                AgentPromptType,
                name="agentprompttype",
                native_enum=True,
                values_callable=lambda enum_cls: [member.value for member in enum_cls],
            ),
            nullable=False,
            unique=True,
        ),
    )
    name: str = Field(..., nullable=False)
    description: Optional[str] = Field(default=None, nullable=True)
    prompt_text: str = Field(
        ...,
        sa_column=Column(Text, nullable=False),
    )
    is_active: bool = Field(default=True, nullable=False)
    version: int = Field(default=1, nullable=False)
    created_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)
    updated_at: datetime = Field(default_factory=datetime.utcnow, nullable=False)


__all__ = [
    "AgentOutput",
    "AgentPrompt",
    "AgentPromptType",
    "Batch",
    "BatchStatus",
    "Document",
    "DocumentStatus",
    "DocumentSchemaSnapshot",
    "ExtractionJob",
    "ExtractionJobStatus",
    "ExtractionMode",
    "NormalizedTableOutput",
    "SchemaProposal",
    "StructuralMap",
    "WorkflowRun",
    "WorkflowStatus",
    "generate_id",
]
