from __future__ import annotations

from datetime import datetime
from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError
from sqlmodel import select, text

from app.models.database import session_scope
from app.models.entities import (
    AgentOutput,
    Batch,
    BatchStatus,
    Document,
    DocumentStatus,
    ExtractionJob,
    ExtractionJobStatus,
    NormalizedTableOutput,
    SchemaProposal,
    WorkflowRun,
)
from app.services.extraction_loader import ExtractionArtifacts, DocumentExtractionDTO, NormalizedTableDTO
from app.services.extraction_orchestrator import (
    ExtractionResult,
    _extract_fia_metadata,
    run_extraction_agents,
    store_extraction_outputs,
)


def _ensure_database_available() -> None:
    try:
        with session_scope() as session:
            session.exec(text("SELECT 1"))
    except OperationalError as exc:  # pragma: no cover - depends on local db
        pytest.skip(f"Database unavailable for extraction orchestrator test: {exc}")


def test_store_extraction_outputs_persists_agent_rows() -> None:
    _ensure_database_available()

    extraction_job_id = f"job-{uuid4().hex[:12]}"
    with session_scope() as session:
        batch = Batch(status=BatchStatus.PROCESSING)
        session.add(batch)
        session.flush()

        document = Document(
            batch_id=batch.id,
            filename="doc.pdf",
            status=DocumentStatus.COMPLETED,
            content_type="application/pdf",
            size_bytes=123,
            storage_path="memory://doc",
        )
        session.add(document)
        session.flush()

        run = WorkflowRun(
            document_id=document.id,
            langgraph_run_id="run-1",
            status="completed",
            current_node="schema_synthesis",
            state={},
            checkpoint={},
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        session.add(run)
        session.flush()

        schema = SchemaProposal(
            batch_id=batch.id,
            document_id=document.id,
            title="Orders",
            confidence=0.85,
            definition={"fields": [{"name": "order_id"}]},
        )
        session.add(schema)
        session.flush()

        extraction_job = ExtractionJob(
            id=extraction_job_id,
            batch_id=batch.id,
            status=ExtractionJobStatus.RUNNING,
            schema_ids=[schema.id],
            started_at=datetime.utcnow(),
        )
        session.add(extraction_job)
        session.flush()

    artifacts = ExtractionArtifacts(
        batch_id=batch.id,
        schemas=[
            {
                "id": schema.id,
                "title": schema.title,
                "confidence": schema.confidence,
                "definition": schema.definition,
                "document_id": schema.document_id,
            }
        ],
        documents=[
            DocumentExtractionDTO(
                document_id=document.id,
                filename=document.filename,
                workflow_run_id=run.id,
                normalized_tables=[
                    NormalizedTableDTO(
                        table_name="Orders",
                        records=[{"order_id": "A-1"}],
                        schema={"fields": [{"name": "order_id"}]},
                        metadata={"source": "test"},
                        element_id="tbl-1",
                        page_number=1,
                    )
                ],
                schema_snapshot=[schema.definition],
            )
        ],
    )

    results = run_extraction_agents(artifacts)
    outputs_created = store_extraction_outputs(extraction_job_id, results)
    assert outputs_created == 1

    with session_scope() as session:
        outputs = session.exec(
            select(AgentOutput).where(AgentOutput.extraction_job_id == extraction_job_id)
        ).all()
    assert len(outputs) == 1
    payload = outputs[0].payload
    assert payload["schema"]["definition"]["fields"][0]["name"] == "order_id"
    results_payload = payload["results"]
    assert results_payload["records"][0]["order_id"] == "A-1"
    assert results_payload["strategy"] in {"table_projection", "llm_projection"}
    assert results_payload["matched_fields"] == ["order_id"]


def test_run_extraction_agents_emits_progress_context() -> None:
    schema = {
        "id": "schema-1",
        "title": "Orders",
        "confidence": 0.9,
        "definition": {"fields": [{"name": "order_id"}]},
        "document_id": None,
    }
    document = DocumentExtractionDTO(
        document_id="doc-1",
        filename="invoice.pdf",
        workflow_run_id=None,
        normalized_tables=[
            NormalizedTableDTO(
                table_name="Orders",
                records=[{"order_id": "A-1"}],
                schema={"fields": [{"name": "order_id"}]},
                metadata={"source": "synthetic"},
                element_id="tbl-1",
                page_number=1,
            )
        ],
        schema_snapshot=[schema["definition"]],
    )
    artifacts = ExtractionArtifacts(
        batch_id="batch-1",
        schemas=[schema],
        documents=[document],
    )

    captured: list[tuple[ExtractionResult, dict[str, object]]] = []

    def _collector(result: ExtractionResult, context: dict[str, object]) -> None:
        captured.append((result, context))

    results = run_extraction_agents(artifacts, on_result=_collector)
    assert len(results) == 1
    assert captured, "Expected progress callback to be invoked once"
    result, context = captured[0]
    assert context["ordinal"] == 1
    assert context["records"] == 1
    assert context["matched_fields"] == ["order_id"]
    assert result.payload["results"]["records"][0]["order_id"] == "A-1"


def test_extract_fia_metadata_from_payload() -> None:
    payload = {
        "results": {
            "metrics": {
                "fia_document_type": "summons",
                "fia_schema_ids": ["document_header", "summons", "signature"],
                "fia_classification_method": "filename",
                "fia_classification_confidence": 0.95,
                "fia_matched_pattern": "summons",
                "fia_matched_indicators": ["required to report"],
            },
            "validation": {"is_valid": True, "field_coverage": 0.9},
        }
    }

    metadata = _extract_fia_metadata(payload)

    assert metadata["fia_document_type"] == "summons"
    assert metadata["fia_schemas_used"] == ["document_header", "summons", "signature"]
    assert metadata["fia_classification_method"] == "filename"
    assert metadata["fia_classification_confidence"] == 0.95
    assert metadata["matched_pattern"] == "summons"
    assert metadata["matched_indicators"] == ["required to report"]
    assert metadata["fia_validation_result"] == {"is_valid": True, "field_coverage": 0.9}
