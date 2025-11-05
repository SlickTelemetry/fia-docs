from __future__ import annotations

from datetime import datetime
from typing import Any, Dict

from structlog import get_logger
from sqlmodel import select

from ..core.dependencies import get_ingestion_service
from ..models.database import session_scope
from ..models.entities import Document, StructuralMap
from ..services.ingestion import IngestionService

logger = get_logger(__name__)


def _ensure_raw_text(
    ingestion: IngestionService,
    document: Document,
    sections: Dict[str, Any],
    *,
    source: str,
) -> bool:
    artifacts = sections.setdefault("artifacts", {})
    if artifacts.get("raw_text_uri"):
        return False
    try:
        extracted = ingestion.extract_document(document.storage_path, document_id=document.id)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Backfill: failed to extract document text",
            document_id=document.id,
            error=str(exc),
        )
        return False
    text = extracted.text.strip()
    if not text:
        return False
    try:
        uri = ingestion.store_artifact_bytes(
            text.encode("utf-8"),
            document_id=document.id,
            kind="text",
            extension="txt",
            content_type="text/plain",
            metadata={"source": source},
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Backfill: failed to persist raw text artifact",
            document_id=document.id,
            error=str(exc),
        )
        return False
    artifacts["raw_text_uri"] = uri
    return True


def run_backfill(target_schema_version: int = 3, store_raw_text: bool = True) -> None:
    """Backfill existing structural maps with the latest schema metadata."""

    ingestion = get_ingestion_service()
    updated_count = 0
    raw_text_created = 0

    with session_scope() as session:
        records = session.exec(
            select(StructuralMap, Document)
            .join(Document, StructuralMap.document_id == Document.id)
        ).all()

        for structural_map, document in records:
            sections = structural_map.sections or {}
            original_version = sections.get("schema_version")
            changed = False

            if original_version != target_schema_version:
                sections["schema_version"] = target_schema_version
                changed = True

            if store_raw_text:
                raw_added = _ensure_raw_text(
                    ingestion,
                    document,
                    sections,
                    source="backfill_structural_map",
                )
                if raw_added:
                    changed = True
                    raw_text_created += 1

            if not changed:
                continue

            structural_map.sections = sections
            structural_map.updated_at = datetime.utcnow()
            session.add(structural_map)
            updated_count += 1

    logger.info(
        "Structural map backfill completed",
        updated=updated_count,
        raw_text_created=raw_text_created,
        target_version=target_schema_version,
    )


def main() -> None:
    run_backfill()


if __name__ == "__main__":
    main()
