from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlmodel import select

from ..models.database import session_scope
from ..models.entities import (
    Document,
    DocumentSchemaSnapshot,
    NormalizedTableOutput,
    SchemaProposal,
    WorkflowRun,
)


@dataclass
class NormalizedTableDTO:
    table_name: str
    records: List[Dict[str, Any]]
    schema: Dict[str, Any]
    metadata: Dict[str, Any]
    element_id: Optional[str]
    page_number: Optional[int]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "table_name": self.table_name,
            "records": self.records,
            "schema": self.schema,
            "metadata": self.metadata,
            "element_id": self.element_id,
            "page_number": self.page_number,
        }

    def to_preview_dict(self, record_limit: int = 8) -> Dict[str, Any]:
        """Return a lightweight representation suitable for prompts."""
        preview = self.to_dict()
        records = preview.get("records") or []
        if isinstance(records, list) and len(records) > record_limit:
            preview["records"] = records[:record_limit]
            preview["more_records"] = len(records) - record_limit
        return preview


@dataclass
class DocumentExtractionDTO:
    document_id: str
    filename: str
    workflow_run_id: Optional[str]
    normalized_tables: List[NormalizedTableDTO] = field(default_factory=list)
    schema_snapshot: Optional[List[Dict[str, Any]]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "document_id": self.document_id,
            "filename": self.filename,
            "workflow_run_id": self.workflow_run_id,
            "normalized_tables": [table.to_dict() for table in self.normalized_tables],
            "schema_snapshot": self.schema_snapshot or [],
        }


@dataclass
class ExtractionArtifacts:
    batch_id: str
    schemas: List[Dict[str, Any]]
    documents: List[DocumentExtractionDTO]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "batch_id": self.batch_id,
            "schemas": self.schemas,
            "documents": [doc.to_dict() for doc in self.documents],
        }


def _select_snapshot(
    snapshots: List[DocumentSchemaSnapshot],
    document_id: str,
    preferred_run_id: Optional[str],
) -> Optional[List[Dict[str, Any]]]:
    latest_generic: Optional[DocumentSchemaSnapshot] = None
    for snapshot in snapshots:
        if snapshot.document_id != document_id:
            continue
        if preferred_run_id and snapshot.workflow_run_id == preferred_run_id:
            return snapshot.schemas
        if snapshot.workflow_run_id is None:
            if latest_generic is None or snapshot.updated_at > latest_generic.updated_at:
                latest_generic = snapshot
    return latest_generic.schemas if latest_generic else None


def _select_tables(
    tables: List[NormalizedTableOutput],
    document_id: str,
    preferred_run_id: Optional[str],
) -> List[NormalizedTableDTO]:
    latest_generic: List[NormalizedTableOutput] = []
    preferred: List[NormalizedTableOutput] = []
    for table in tables:
        if table.document_id != document_id:
            continue
        if preferred_run_id and table.workflow_run_id == preferred_run_id:
            preferred.append(table)
        elif table.workflow_run_id is None:
            latest_generic.append(table)
    selected = preferred if preferred else latest_generic
    selected.sort(key=lambda row: row.updated_at, reverse=True)
    return [
        NormalizedTableDTO(
            table_name=row.table_name,
            records=row.records,
            schema=row.schema_data,
            metadata=row.metadata_json,
            element_id=row.element_id,
            page_number=row.page_number,
        )
        for row in selected
    ]


def load_extraction_artifacts(batch_id: str, schema_ids: Optional[List[str]] = None) -> ExtractionArtifacts:
    with session_scope() as session:
        documents = session.exec(
            select(Document).where(Document.batch_id == batch_id)
        ).all()
        doc_ids = [document.id for document in documents]
        if not doc_ids:
            return ExtractionArtifacts(batch_id=batch_id, schemas=[], documents=[])

        tables = session.exec(
            select(NormalizedTableOutput).where(NormalizedTableOutput.document_id.in_(doc_ids))
        ).all()
        snapshots = session.exec(
            select(DocumentSchemaSnapshot).where(DocumentSchemaSnapshot.document_id.in_(doc_ids))
        ).all()
        workflow_runs = session.exec(
            select(WorkflowRun).where(WorkflowRun.document_id.in_(doc_ids))
        ).all()

        if schema_ids:
            schemas = session.exec(
                select(SchemaProposal).where(SchemaProposal.id.in_(schema_ids))
            ).all()
        else:
            schemas = session.exec(
                select(SchemaProposal).where(SchemaProposal.batch_id == batch_id)
            ).all()

    run_map: Dict[str, WorkflowRun] = {}
    for run in workflow_runs:
        existing = run_map.get(run.document_id)
        if existing is None or run.updated_at > existing.updated_at:
            run_map[run.document_id] = run

    documents_payload: List[DocumentExtractionDTO] = []
    for document in documents:
        preferred_run_id = run_map.get(document.id).id if run_map.get(document.id) else None
        normalized_tables = _select_tables(tables, document.id, preferred_run_id)
        schema_snapshot = _select_snapshot(snapshots, document.id, preferred_run_id)
        documents_payload.append(
            DocumentExtractionDTO(
                document_id=document.id,
                filename=document.filename,
                workflow_run_id=preferred_run_id,
                normalized_tables=normalized_tables,
                schema_snapshot=schema_snapshot,
            )
        )

    schemas_payload = [
        {
            "id": proposal.id,
            "title": proposal.title,
            "confidence": proposal.confidence,
            "definition": proposal.definition,
            "document_id": proposal.document_id,
        }
        for proposal in schemas
    ]

    return ExtractionArtifacts(batch_id=batch_id, schemas=schemas_payload, documents=documents_payload)


__all__ = ["load_extraction_artifacts", "ExtractionArtifacts", "DocumentExtractionDTO", "NormalizedTableDTO"]
