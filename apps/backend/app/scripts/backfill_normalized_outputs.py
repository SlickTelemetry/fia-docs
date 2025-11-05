from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

from structlog import get_logger
from sqlmodel import select

from ..models.database import session_scope
from ..models.entities import (
    Document,
    NormalizedTableOutput,
    DocumentSchemaSnapshot,
    StructuralMap,
    SchemaProposal,
)

logger = get_logger(__name__)


def _extract_normalized_tables(structure: Dict[str, Any]) -> List[Dict[str, Any]]:
    tables = structure.get("tables") or []
    results: List[Dict[str, Any]] = []
    if not isinstance(tables, list):
        return results
    for table in tables:
        if not isinstance(table, dict):
            continue
        normalized = table.get("normalized")
        if not isinstance(normalized, dict):
            continue
        results.append(
            {
                "table_name": normalized.get("table_name", "Table"),
                "records": normalized.get("records", []),
                "schema": normalized.get("schema", {}),
                "metadata": normalized.get("metadata", {}),
                "element_id": table.get("element_id"),
                "page_number": table.get("page_number"),
            }
        )
    return results


def run_backfill() -> None:
    processed = 0
    created_tables = 0
    created_snapshots = 0

    with session_scope() as session:
        document_ids = session.exec(select(Document.id)).all()

    for document_id in document_ids:
        with session_scope() as session:
            existing_tables = session.exec(
                select(NormalizedTableOutput).where(
                    NormalizedTableOutput.document_id == document_id,
                    NormalizedTableOutput.workflow_run_id.is_(None),
                )
            ).all()
            existing_snapshots = session.exec(
                select(DocumentSchemaSnapshot).where(
                    DocumentSchemaSnapshot.document_id == document_id,
                    DocumentSchemaSnapshot.workflow_run_id.is_(None),
                )
            ).all()
            if existing_tables and existing_snapshots:
                continue

            structural_map = session.exec(
                select(StructuralMap).where(StructuralMap.document_id == document_id)
            ).first()

            structure = structural_map.sections if structural_map else {}
            normalized_tables = _extract_normalized_tables(structure or {})

            if normalized_tables and not existing_tables:
                for table_entry in normalized_tables:
                    session.add(
                        NormalizedTableOutput(
                            workflow_run_id=None,
                            document_id=document_id,
                            table_name=str(table_entry.get("table_name") or "Table"),
                            element_id=table_entry.get("element_id"),
                            page_number=table_entry.get("page_number"),
                            records=table_entry.get("records") or [],
                            schema_data=table_entry.get("schema") or {},
                            metadata_json=table_entry.get("metadata") or {},
                        )
                    )
                created_tables += len(normalized_tables)

            if not existing_snapshots:
                proposals = session.exec(
                    select(SchemaProposal).where(
                        SchemaProposal.document_id == document_id,
                    )
                ).all()
                schemas_payload = [proposal.definition for proposal in proposals]
                session.add(
                    DocumentSchemaSnapshot(
                        workflow_run_id=None,
                        document_id=document_id,
                        schemas=schemas_payload,
                    )
                )
                created_snapshots += 1

        processed += 1
        if processed % 50 == 0:
            logger.info(
                "Backfill progress",
                documents_processed=processed,
                tables_created=created_tables,
                snapshots_created=created_snapshots,
            )

    logger.info(
        "Backfill completed",
        documents_processed=processed,
        tables_created=created_tables,
        snapshots_created=created_snapshots,
    )


def main() -> None:
    run_backfill()


if __name__ == "__main__":
    main()
