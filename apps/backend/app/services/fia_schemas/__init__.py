"""FIA Document Schemas Package.

This package provides schema definitions for FIA Formula 1 documents,
enabling schema-aware extraction with strong typing and validation.

Usage:
    from app.services.fia_schemas import get_registry

    registry = get_registry()
    doc_type = registry.classify_document("Summons - Car 18.pdf")
    schemas = registry.get_schemas_for_document(doc_type)
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .registry import FIASchemaRegistry

_registry_instance: "FIASchemaRegistry | None" = None


def get_registry() -> "FIASchemaRegistry":
    """Get the singleton FIA Schema Registry instance."""
    global _registry_instance
    if _registry_instance is None:
        from .registry import FIASchemaRegistry

        _registry_instance = FIASchemaRegistry()
    return _registry_instance


__all__ = ["get_registry"]
