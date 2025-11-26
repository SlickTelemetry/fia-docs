from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass, field
from typing import Awaitable, Callable, Deque, Dict, List, Optional

from ..models.schemas import (
    AgentOutputPayload,
    BatchCreateResponse,
    DocumentAnalysisResponse,
    DocumentSummary,
    DocumentWorkflowStateResponse,
    ExtractionResultsResponse,
    ProgressEvent,
    SchemaProposalResponse,
    SchemaVariant,
    ServerDocumentNode,
)
from .config import PROGRESS_EVENT_LIMIT


UploadStatus = str


@dataclass
class UploadItem:
    name: str
    status: UploadStatus
    error: Optional[str] = None


@dataclass
class StageSnapshot:
    status: Optional[str] = None
    progress: float = 0.0
    message: Optional[str] = None
    timestamp: Optional[str] = None
    document_id: Optional[str] = None
    payload: Optional[dict] = None


@dataclass
class BatchSessionState:
    batch_id: Optional[str] = None
    uploads: List[UploadItem] = field(default_factory=list)
    documents: List[DocumentSummary] = field(default_factory=list)
    analysis_result: Optional[DocumentAnalysisResponse] = None
    workflow_cache: Dict[str, DocumentWorkflowStateResponse] = field(default_factory=dict)
    extraction_outputs: Dict[str, List[AgentOutputPayload]] = field(default_factory=dict)
    schema_variants: List[SchemaVariant] = field(default_factory=list)
    selected_schema_ids: set[str] = field(default_factory=set)
    server_tree: List[ServerDocumentNode] = field(default_factory=list)
    selected_server_paths: set[str] = field(default_factory=set)
    server_status_message: Optional[str] = None
    auto_refresh_server_docs: bool = False
    progress_events: Deque[ProgressEvent | dict] = field(
        default_factory=lambda: deque(maxlen=PROGRESS_EVENT_LIMIT)
    )
    stage_snapshots: Dict[str, StageSnapshot] = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)

    async def ensure_batch(
        self,
        create_batch_callback: Callable[[], Awaitable[BatchCreateResponse]],
    ) -> str:
        async with self.lock:
            if self.batch_id:
                return self.batch_id
            response = await create_batch_callback()
            self.batch_id = response.batch_id
            self.uploads.clear()
            self.progress_events.clear()
            self.stage_snapshots.clear()
            return self.batch_id

    def record_upload_start(self, filename: str) -> None:
        self.uploads.append(UploadItem(name=filename, status="uploading"))

    def record_upload_success(self, filename: str) -> None:
        for item in self.uploads:
            if item.name == filename:
                item.status = "uploaded"
                item.error = None
                break

    def record_upload_error(self, filename: str, message: str) -> None:
        for item in self.uploads:
            if item.name == filename:
                item.status = "error"
                item.error = message
                break

    def trim_upload_history(self, limit: int) -> None:
        if len(self.uploads) <= limit:
            return
        excess = len(self.uploads) - limit
        del self.uploads[:excess]

    def update_documents(self, documents: List[DocumentSummary]) -> None:
        self.documents = documents

    def update_analysis_result(self, result: DocumentAnalysisResponse) -> None:
        self.analysis_result = result

    def update_schema_variants(self, response: SchemaProposalResponse) -> None:
        self.schema_variants = response.variants
        self.selected_schema_ids = {
            schema_id
            for schema_id in self.selected_schema_ids
            if any(variant.schema_id == schema_id for variant in response.variants)
        }

    def update_server_tree(self, nodes: List[ServerDocumentNode]) -> None:
        self.server_tree = nodes

    def update_extraction_outputs(self, response: ExtractionResultsResponse) -> None:
        outputs_by_document: Dict[str, List[AgentOutputPayload]] = {}
        for output in response.outputs:
            outputs_by_document.setdefault(output.document_id, []).append(output)
        self.extraction_outputs = outputs_by_document

    def cache_workflow_state(self, document_id: str, workflow: DocumentWorkflowStateResponse) -> None:
        self.workflow_cache[document_id] = workflow

    def append_progress_event(self, event: ProgressEvent | dict) -> None:
        self.progress_events.append(event)
        stage = event.stage if isinstance(event, ProgressEvent) else event.get("stage")
        status = event.status if isinstance(event, ProgressEvent) else event.get("status")
        progress = event.progress if isinstance(event, ProgressEvent) else event.get("progress", 0)
        message = event.message if isinstance(event, ProgressEvent) else event.get("message")
        timestamp = event.timestamp if isinstance(event, ProgressEvent) else event.get("timestamp")
        document_id = event.documentId if isinstance(event, ProgressEvent) else event.get("documentId")
        payload = event.payload if isinstance(event, ProgressEvent) else event.get("payload")
        if stage:
            self.stage_snapshots[stage] = StageSnapshot(
                status=status,
                progress=progress or 0,
                message=message,
                timestamp=timestamp,
                document_id=document_id,
                payload=payload,
            )
