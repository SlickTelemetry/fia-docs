from __future__ import annotations

from datetime import datetime
from typing import Any, List

import pytest

from app.models.database import session_scope
from app.models.entities import (
    Batch,
    BatchStatus,
    Document,
    DocumentStatus,
    WorkflowRun,
)
from app.services.document_pipeline import AnalysisResult, SummaryResult
from app.workflows import DocumentWorkflowService
from sqlalchemy.exc import OperationalError
from sqlmodel import select, text


class StubPipeline:
    def __init__(self) -> None:
        self.summary_calls = 0
        self.analysis_calls = 0

    def generate_summary(self, document_id: str) -> SummaryResult:
        self.summary_calls += 1
        with session_scope() as session:
            document = session.get(Document, document_id)
            assert document is not None
            document.summary = "Stub summary"
            document.summary_highlights = ["Key insight"]
            document.summary_generated_at = datetime.utcnow()
            document.status = DocumentStatus.READY_FOR_ANALYSIS
            document.updated_at = datetime.utcnow()
        return SummaryResult(
            summary_text="Stub summary",
            highlights=["Key insight"],
            preview="Stub summary",
            word_count=42,
            character_count=123,
            extracted=None,
            metrics={"duration_seconds": 0.01, "highlights_returned": 1, "fallback_used": False},
        )

    def run_full_analysis(self, document_id: str, *, workflow_run_id=None, resume_from=None, notifier=None) -> AnalysisResult:  # noqa: D401
        self.analysis_calls += 1
        if notifier is not None:
            notifier("analysis_agent", "completed")
        with session_scope() as session:
            document = session.get(Document, document_id)
            assert document is not None
            document.status = DocumentStatus.COMPLETED
            document.updated_at = datetime.utcnow()
            batch = session.get(Batch, document.batch_id)
            if batch:
                batch.status = BatchStatus.PROCESSING
                batch.updated_at = datetime.utcnow()
        return AnalysisResult(
            batch_id=document.batch_id,
            document_id=document_id,
            document_label=document.filename,
            structure={"blocks": [], "tables": [], "schema_version": 3},
            document_proposals=[{"title": "Stub schema", "fields": []}],
            metrics={"duration_seconds": 0.02, "tables_detected": 0, "normalized_tables": 0},
        )


@pytest.fixture()
def workflow_service() -> DocumentWorkflowService:
    service = DocumentWorkflowService()
    service.pipeline = StubPipeline()  # type: ignore[assignment]
    return service


def _create_document(batch_id: str) -> str:
    with session_scope() as session:
        document = Document(
            batch_id=batch_id,
            filename="stub.pdf",
            content_type="application/pdf",
            size_bytes=10,
            storage_path="memory://stub",
            status=DocumentStatus.SUMMARIZING,
        )
        session.add(document)
        session.flush()
        return document.id


def test_workflow_state_persists_and_records_metrics(workflow_service: DocumentWorkflowService) -> None:
    try:
        with session_scope() as session:
            session.exec(text("SELECT 1"))
    except OperationalError:
        pytest.skip("Database not available for workflow integration test")

    with session_scope() as session:
        batch = Batch(status=BatchStatus.PROCESSING)
        session.add(batch)
        session.flush()
        batch_id = batch.id
    document_id = _create_document(batch_id)

    workflow_run = workflow_service.start(document_id)
    assert workflow_run.current_node == "await_review"
    assert workflow_run.state.get("summary", {}).get("summary_text") == "Stub summary"
    assert workflow_run.state["summary"]["metrics"]["highlights_returned"] == 1

    agent_notifications: List[Any] = []

    def _notifier(run, lifecycle: str) -> None:
        agent_notifications.append((run, lifecycle))

    resumed = workflow_service.resume(document_id, notifier=_notifier)
    assert resumed is not None
    assert resumed.status.value == "completed"
    assert agent_notifications

    with session_scope() as session:
        persisted = session.exec(
            select(WorkflowRun)
            .where(WorkflowRun.document_id == document_id)
            .order_by(WorkflowRun.created_at.desc())
        ).first()
    assert persisted is not None
    analysis_state = persisted.state.get("analysis")
    assert analysis_state
    assert pytest.approx(0.02, rel=1) == analysis_state["metrics"]["duration_seconds"]
    assert analysis_state["document_proposals"][0]["title"] == "Stub schema"
