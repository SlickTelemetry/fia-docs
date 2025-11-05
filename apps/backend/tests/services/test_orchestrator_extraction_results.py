from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy.exc import OperationalError
from sqlmodel import text

from app.core.dependencies import get_ingestion_service, get_progress_manager
from app.models.database import session_scope
from app.models.entities import (
    AgentOutput,
    Batch,
    BatchStatus,
    Document,
    DocumentStatus,
    ExtractionJob,
    ExtractionJobStatus,
)
from app.services.orchestrator import OrchestratorService


def _ensure_database_available() -> None:
    try:
        with session_scope() as session:
            session.exec(text("SELECT 1"))
    except OperationalError as exc:  # pragma: no cover - depends on local db
        pytest.skip(f"Database unavailable: {exc}")


@pytest.mark.asyncio
async def test_list_extraction_results_returns_payload() -> None:
    _ensure_database_available()

    with session_scope() as session:
        batch = Batch(status=BatchStatus.PROCESSING)
        session.add(batch)
        session.flush()

        document = Document(
            batch_id=batch.id,
            filename="output.pdf",
            status=DocumentStatus.COMPLETED,
            content_type="application/pdf",
            size_bytes=120,
            storage_path="memory://output.pdf",
        )
        session.add(document)
        session.flush()

        job = ExtractionJob(
            batch_id=batch.id,
            status=ExtractionJobStatus.COMPLETED,
            schema_ids=["schema-1"],
            started_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
        )
        session.add(job)
        session.flush()

        agent_output = AgentOutput(
            extraction_job_id=job.id,
            document_id=document.id,
            schema_id="schema-1",
            payload={"foo": "bar"},
            confidence=0.8,
        )
        session.add(agent_output)

    service = OrchestratorService(
        progress_manager=get_progress_manager(),
        ingestion_service=get_ingestion_service(),
    )

    response = await service.list_extraction_results(batch.id)
    assert response.batch_id == batch.id
    assert response.outputs
    assert response.outputs[0].document_id == document.id
    assert response.outputs[0].payload["foo"] == "bar"
