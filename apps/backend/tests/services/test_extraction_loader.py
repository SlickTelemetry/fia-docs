from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy.exc import OperationalError
from sqlmodel import select, text

from app.models.database import session_scope
from app.models.entities import (
    Batch,
    BatchStatus,
    Document,
    DocumentSchemaSnapshot,
    NormalizedTableOutput,
    SchemaProposal,
    StructuralMap,
    WorkflowRun,
)
from app.services.extraction_loader import load_extraction_artifacts


def _ensure_database_available() -> None:
    try:
        with session_scope() as session:
            session.exec(text("SELECT 1"))
    except OperationalError as exc:  # pragma: no cover - depends on local db
        pytest.skip(f"Database unavailable for extraction loader test: {exc}")


def test_load_extraction_artifacts_returns_tables_and_schemas() -> None:
    _ensure_database_available()

    with session_scope() as session:
        batch = Batch(status=BatchStatus.PROCESSING)
        session.add(batch)
        session.flush()
        document = Document(
            batch_id=batch.id,
            filename="document.pdf",
            content_type="application/pdf",
            size_bytes=100,
            storage_path="memory://doc",
        )
        session.add(document)
        session.flush()

        run = WorkflowRun(
            document_id=document.id,
            langgraph_run_id="run123",
            status="completed",
            current_node="schema_synthesis",
            state={},
            checkpoint={},
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        session.add(run)
        session.flush()

        session.add(
            NormalizedTableOutput(
                workflow_run_id=run.id,
                document_id=document.id,
                table_name="Orders",
                element_id="tbl-1",
                page_number=1,
                records=[{"order_id": "A-1"}],
                schema_data={"fields": [{"name": "order_id", "type": "text"}]},
                metadata_json={"source": "test"},
            )
        )

        snapshot = DocumentSchemaSnapshot(
            workflow_run_id=run.id,
            document_id=document.id,
            schemas=[{"title": "Orders", "fields": [{"name": "order_id"}]}],
        )
        session.add(snapshot)
        session.add(
            StructuralMap(
                document_id=document.id,
                sections={"preview": "This is ingestion-derived preview text for classification."},
            )
        )

        proposal = SchemaProposal(
            batch_id=batch.id,
            document_id=document.id,
            title="Orders",
            confidence=0.9,
            definition={"fields": [{"name": "order_id", "type": "text"}]},
        )
        session.add(proposal)

    artifacts = load_extraction_artifacts(batch.id, [proposal.id])
    assert artifacts.documents, "Expected at least one document in extraction artifacts"
    assert artifacts.schemas and artifacts.schemas[0]["id"] == proposal.id

    document_payload = artifacts.documents[0]
    assert document_payload.workflow_run_id == run.id
    assert document_payload.normalized_tables
    table = document_payload.normalized_tables[0]
    assert table.table_name == "Orders"
    assert table.records[0]["order_id"] == "A-1"
    assert document_payload.schema_snapshot and document_payload.schema_snapshot[0]["title"] == "Orders"
    assert document_payload.content_preview == "This is ingestion-derived preview text for classification."
