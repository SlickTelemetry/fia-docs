from __future__ import annotations

from typing import Any, Dict, Optional

from langchain_core.runnables import Runnable
from langchain_core.tools import StructuredTool
from langchain_core.pydantic_v1 import BaseModel, Field, validator

from ..llm import JSONCompletionClient, LLMClientError, LLMResponseFormatError
from ..tracing import get_langchain_callback_config
from .runnables import build_table_normalizer_runnable


class TableNormalizerArgs(BaseModel):
    table: Dict[str, Any]
    table_name_hint: Optional[str] = None
    page_number: Optional[int] = Field(default=None, ge=1)
    document_id: Optional[str] = None
    text_preview: Optional[str] = None

    @validator("table")
    def validate_table(cls, value: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(value, dict):
            raise ValueError("table must be a JSON object")
        if "headers" not in value or "rows" not in value:
            raise ValueError("table must include 'headers' and 'rows' keys")
        if not isinstance(value.get("headers"), list):
            raise ValueError("'headers' must be a list")
        if not isinstance(value.get("rows"), list):
            raise ValueError("'rows' must be a list of rows")
        return value


def _validate_normalized_table(response: Any) -> Dict[str, Any]:
    if not isinstance(response, dict):
        raise ValueError("Normalized table payload must be a JSON object.")

    required_keys = {"table_name", "records", "schema", "metadata"}
    missing = required_keys.difference(response.keys())
    if missing:
        raise ValueError(f"Normalized table missing required keys: {sorted(missing)}")

    table_name = str(response["table_name"]).strip()
    if not table_name:
        raise ValueError("Normalized table must include a non-empty 'table_name'.")

    records = response["records"]
    if not isinstance(records, list) or not records:
        raise ValueError("Normalized table must include at least one record.")
    if any(not isinstance(record, dict) or not record for record in records):
        raise ValueError("Each record must be a non-empty JSON object.")

    schema = response["schema"]
    if not isinstance(schema, dict) or not schema:
        raise ValueError("Schema must be a non-empty JSON object.")

    metadata = response["metadata"]
    if not isinstance(metadata, dict):
        raise ValueError("Metadata must be a JSON object.")

    return {
        "table_name": table_name,
        "records": records,
        "schema": schema,
        "metadata": metadata,
    }


def build_table_normalizer_tool(
    client: Optional[JSONCompletionClient],
    *,
    runnable: Optional[Runnable[Dict[str, Any], Dict[str, Any]]] = None,
) -> Optional[StructuredTool]:
    chain = runnable or build_table_normalizer_runnable(client)
    if chain is None:
        return None

    def _normalize(
        *,
        table: Dict[str, Any],
        table_name_hint: Optional[str] = None,
        page_number: Optional[int] = None,
        document_id: Optional[str] = None,
        text_preview: Optional[str] = None,
    ) -> Dict[str, Any]:
        payload = {
            "table_name_hint": table_name_hint,
            "page_number": page_number,
            "document_id": document_id,
            "table": table,
            "text_preview": text_preview,
        }
        response = chain.invoke(payload)
        return _validate_normalized_table(response)

    return StructuredTool.from_function(
        _normalize,
        name="normalize_tabular_data",
        description=(
            "Normalize an extracted table into structured JSON output including records, schema, and metadata."
        ),
        args_schema=TableNormalizerArgs,
    )


def normalize_table_with_llm(
    *,
    client: Optional[JSONCompletionClient],
    table: Dict[str, Any],
    table_name_hint: Optional[str] = None,
    page_number: Optional[int] = None,
    document_id: Optional[str] = None,
    text_preview: Optional[str] = None,
    runnable: Optional[Runnable[Dict[str, Any], Dict[str, Any]]] = None,
    tool: Optional[StructuredTool] = None,
) -> Optional[Dict[str, Any]]:
    if client is None:
        return None
    payload = {
        "table_name_hint": table_name_hint,
        "page_number": page_number,
        "document_id": document_id,
        "table": table,
        "text_preview": text_preview,
    }
    try:
        config = get_langchain_callback_config(
            "table_normalizer",
            metadata={
                "document_id": document_id,
                "page_number": page_number,
                "table_name_hint": table_name_hint,
            },
        )
        if tool is not None:
            response = tool.invoke(payload, config=config) if config else tool.invoke(payload)
        else:
            chain = runnable or build_table_normalizer_runnable(client)
            if chain is None:
                return None
            response = chain.invoke(payload, config=config) if config else chain.invoke(payload)
        return _validate_normalized_table(response)
    except (LLMClientError, LLMResponseFormatError, ValueError, TypeError) as exc:
        return None
