from __future__ import annotations

from typing import Any, Dict, List, Optional

import pytest

from app.models.fia_schemas import ClassificationMethod, FIADocumentType
from app.services.fia_schemas.registry import FIASchemaRegistry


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
            raise AssertionError("Unexpected messages payload for classification")
        self.calls.append({"system_prompt": system_prompt, "user_prompt": user_prompt or ""})
        if not self._responses:
            raise AssertionError("No stubbed responses remaining")
        response = self._responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def test_classify_document_uses_filename_pattern_first() -> None:
    registry = FIASchemaRegistry()

    result = registry.classify_document(filename="Summons - Car 18.pdf")

    assert result.document_type == FIADocumentType.SUMMONS
    assert result.method == ClassificationMethod.FILENAME
    assert result.confidence == pytest.approx(0.95)


def test_classify_document_uses_llm_fallback_when_unknown() -> None:
    registry = FIASchemaRegistry()
    llm = StubJSONClient([
        {
            "document_type": "summons",
            "confidence": 0.74,
            "reason": "Contains hearing and steward language",
        }
    ])

    result = registry.classify_document(
        filename="document_001.pdf",
        content_preview="Team correspondence requires attendance for follow-up review.",
        llm_runner=llm,
    )

    assert result.document_type == FIADocumentType.SUMMONS
    assert result.method == ClassificationMethod.LLM
    assert result.confidence == pytest.approx(0.74)
    assert len(llm.calls) == 1
