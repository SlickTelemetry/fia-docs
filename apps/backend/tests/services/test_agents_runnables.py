from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import pytest

from app.services.agents.prompts import SUMMARY_SYSTEM_PROMPT, TABLE_NORMALIZER_SYSTEM_PROMPT
from app.services.agents.runnables import (
    build_summary_runnable,
    build_table_normalizer_runnable,
)
from app.services.agents.table_normalizer_agent import (
    normalize_table_with_llm,
    build_table_normalizer_tool,
)
from app.services.llm import LLMClientError, LLMResponseFormatError


class StubJSONClient:
    def __init__(self, responses: List[Any]) -> None:
        self._responses = responses
        self.calls: List[Tuple[str, str]] = []

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: Optional[str] = None,
        messages: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        if messages is not None:
            raise AssertionError("Runnable should invoke JSON endpoint with user_prompt payload")
        self.calls.append((system_prompt, user_prompt or ""))
        if not self._responses:
            raise AssertionError("No stubbed responses remaining")
        response = self._responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def test_summary_runnable_invokes_and_returns_dict() -> None:
    client = StubJSONClient(
        [
            {"summary": "All good", "highlights": ["a"]},
        ]
    )
    runnable = build_summary_runnable(client)
    assert runnable is not None

    payload = {"excerpt": "example", "filename": "foo.pdf"}
    result = runnable.invoke(payload)

    assert result == {"summary": "All good", "highlights": ["a"]}
    assert client.calls[0][0] == SUMMARY_SYSTEM_PROMPT
    assert client.calls[0][1] != ""


def test_summary_runnable_retries_on_llm_errors() -> None:
    client = StubJSONClient(
        [
            LLMResponseFormatError("bad json"),
            {"summary": "Recovered", "highlights": []},
        ]
    )
    runnable = build_summary_runnable(client)
    assert runnable is not None

    result = runnable.invoke({"excerpt": "retry me"})
    assert result["summary"] == "Recovered"
    assert len(client.calls) == 2


def test_table_normalizer_runnable_validates_output() -> None:
    client = StubJSONClient(
        [
            {
                "table_name": "t",
                "records": [{"col": "Value"}],
                "schema": {"fields": [{"name": "col", "type": "text"}]},
                "metadata": {"source": "unit-test"},
            },
        ]
    )
    runnable = build_table_normalizer_runnable(client)
    assert runnable is not None

    table = {"headers": ["col"], "rows": [["val"]]}
    result = normalize_table_with_llm(
        client=client,
        table=table,
        table_name_hint="demo",
        page_number=1,
        document_id="doc-1",
        text_preview="preview",
        runnable=runnable,
    )

    assert result is not None
    assert result["table_name"] == "t"
    assert len(client.calls) == 1
    assert client.calls[0][0] == TABLE_NORMALIZER_SYSTEM_PROMPT


def test_table_normalizer_returns_none_on_invalid_payload() -> None:
    client = StubJSONClient([{"not": "expected"}])
    runnable = build_table_normalizer_runnable(client)
    assert runnable is not None

    table = {"headers": ["col"], "rows": [["val"]]}
    normalized = normalize_table_with_llm(
        client=client,
        table=table,
        runnable=runnable,
    )
    assert normalized is None


def test_table_normalizer_rejects_empty_records() -> None:
    client = StubJSONClient(
        [
            {
                "table_name": "empty",
                "records": [],
                "schema": {"fields": [{"name": "col", "type": "text"}]},
                "metadata": {},
            },
        ]
    )
    runnable = build_table_normalizer_runnable(client)
    assert runnable is not None

    table = {"headers": ["col"], "rows": []}
    normalized = normalize_table_with_llm(
        client=client,
        table=table,
        runnable=runnable,
    )
    assert normalized is None


def test_table_normalizer_tool_invokes_runnable() -> None:
    client = StubJSONClient(
        [
            {
                "table_name": "tool",
                "records": [{"col": "Value"}],
                "schema": {"fields": [{"name": "col", "type": "text"}]},
                "metadata": {"source": "tool-test"},
            },
        ]
    )
    runnable = build_table_normalizer_runnable(client)
    tool = build_table_normalizer_tool(client, runnable=runnable)
    assert tool is not None

    result = tool.invoke(
        {
            "table": {"headers": ["col"], "rows": [["Value"]]},
            "table_name_hint": "Tool Table",
            "page_number": 2,
            "document_id": "doc-2",
        }
    )

    assert result["table_name"] == "tool"
    assert result["records"][0]["col"] == "Value"
    assert len(client.calls) == 1
