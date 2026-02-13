from __future__ import annotations

from typing import Any, Dict, List, Optional

import pytest

from app.models.entities import ExtractionMode
from app.services.extraction_agents import ExtractionAgentService
from app.services.extraction_loader import DocumentExtractionDTO, NormalizedTableDTO


class StubJSONClient:
    def __init__(self, responses: List[Any]) -> None:
        self._responses = responses
        self.calls: List[Dict[str, str]] = []

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: Optional[str] = None,
        *,
        messages: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        if messages is not None:
            raise AssertionError("Extraction agent should call JSON endpoint with user_prompt")
        self.calls.append({"system_prompt": system_prompt, "user_prompt": user_prompt or ""})
        if not self._responses:
            raise AssertionError("No stubbed responses remaining")
        response = self._responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def _build_document(
    filename: str,
    records: List[Dict[str, Any]],
    content_preview: Optional[str] = None,
) -> DocumentExtractionDTO:
    return DocumentExtractionDTO(
        document_id="doc-1",
        filename=filename,
        workflow_run_id=None,
        content_preview=content_preview,
        normalized_tables=[
            NormalizedTableDTO(
                table_name="Main",
                records=records,
                schema={"fields": [{"name": "car_number", "type": "integer"}]},
                metadata={"source": "unit-test"},
                element_id="tbl-1",
                page_number=1,
            )
        ],
        schema_snapshot=None,
    )


def test_schema_aware_extract_adds_fia_metrics_from_filename() -> None:
    service = ExtractionAgentService(llm_runner=None)
    document = _build_document(
        filename="Summons - Car 18.pdf",
        records=[{"car_number": "18"}],
    )

    outcome = service.extract(
        schema_definition={"fields": [{"name": "car_number", "type": "integer"}]},
        document=document,
        extraction_mode=ExtractionMode.SCHEMA_AWARE,
    )

    assert outcome.records[0]["car_number"] == 18
    assert outcome.strategy == "table_projection"
    assert outcome.metrics["extraction_mode"] == ExtractionMode.SCHEMA_AWARE.value
    assert outcome.metrics["fia_document_type"] == "summons"
    assert outcome.metrics["fia_classification_method"] == "filename"
    assert outcome.metrics["schema_aware_fallback_reason"] == "llm_unavailable"
    assert "summons" in outcome.metrics["fia_schema_ids"]
    assert outcome.metrics["fia_schema_prompt_length"] > 0


def test_schema_aware_extract_uses_llm_for_classification_fallback() -> None:
    llm = StubJSONClient(
        [
            {"document_type": "summons", "confidence": 0.72},
            {
                "header": {"event_name": "2026 TEST GP", "document_number": 12},
                "content": {"car_number": 99, "driver_name": "Test Driver"},
                "signatures": [{"name": "Steward A", "role": "Steward"}],
                "confidence": 0.81,
                "source_tables": [{"table_name": "Main", "confidence": 0.9}],
                "metrics": {"llm_validated": True},
            },
        ]
    )
    service = ExtractionAgentService(llm_runner=llm)
    document = _build_document(
        filename="doc-unknown.pdf",
        records=[{"car_number": "99"}],
        content_preview="Internal correspondence regarding an unresolved sporting matter.",
    )

    outcome = service.extract(
        schema_definition={"fields": [{"name": "car_number", "type": "integer"}]},
        document=document,
        extraction_mode=ExtractionMode.SCHEMA_AWARE,
    )

    assert outcome.strategy == "schema_aware_fia"
    assert outcome.records[0]["content"]["car_number"] == 99
    assert outcome.records[0]["signatures"][0]["name"] == "Steward A"
    assert outcome.validation is not None
    assert "is_valid" in outcome.validation
    assert "validation" in outcome.to_payload()
    assert outcome.metrics["fia_document_type"] == "summons"
    assert outcome.metrics["fia_classification_method"] == "llm"
    assert outcome.metrics["fia_classification_confidence"] == pytest.approx(0.72)
    assert "fia_validation_is_valid" in outcome.metrics
    assert len(llm.calls) == 2
    assert "unresolved sporting matter" in llm.calls[0]["user_prompt"]


def test_schema_aware_extract_falls_back_to_hybrid_when_classification_unknown() -> None:
    llm = StubJSONClient(
        [
            {"document_type": "unsupported_type", "confidence": 0.2},
            {
                "records": [{"car_number": 77}],
                "matched_fields": ["car_number"],
                "missing_fields": [],
                "confidence": 0.67,
                "source_tables": [{"table_name": "Main", "confidence": 0.8}],
            },
        ]
    )
    service = ExtractionAgentService(llm_runner=llm)
    document = _build_document(
        filename="unknown-file.pdf",
        records=[{"car_number": "77"}],
        content_preview="General sporting correspondence without clear FIA template cues.",
    )

    outcome = service.extract(
        schema_definition={"fields": [{"name": "car_number", "type": "integer"}]},
        document=document,
        extraction_mode=ExtractionMode.SCHEMA_AWARE,
    )

    assert outcome.strategy == "llm_projection"
    assert outcome.records[0]["car_number"] == 77
    assert outcome.metrics["fia_document_type"] == "unknown"
    assert outcome.metrics["schema_aware_fallback_reason"] == "classification_unknown"
    assert len(llm.calls) == 2
