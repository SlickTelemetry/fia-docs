from __future__ import annotations

import json
from typing import Any, Dict, Optional

from langchain_core.runnables import Runnable, RunnableLambda

from ..llm import JSONCompletionClient, LLMClientError, LLMResponseFormatError
from .prompts import SUMMARY_SYSTEM_PROMPT, TABLE_NORMALIZER_SYSTEM_PROMPT


RetryableExceptions = (
    LLMClientError,
    LLMResponseFormatError,
    ValueError,
    TypeError,
)


def _serialize_payload(payload: Dict[str, Any]) -> str:
    try:
        return json.dumps(payload)
    except (TypeError, ValueError) as exc:
        raise ValueError("Payload could not be serialized to JSON") from exc


def _ensure_dict(response: Any) -> Dict[str, Any]:
    if not isinstance(response, dict):
        raise LLMResponseFormatError("LLM response was not a JSON object")
    return response


def _with_retry(runnable: Runnable[Any, Dict[str, Any]], *, attempts: int = 3) -> Runnable[Any, Dict[str, Any]]:
    return runnable.with_retry(
        retry_if_exception_type=RetryableExceptions,
        stop_after_attempt=attempts,
    )


def build_summary_runnable(client: Optional[JSONCompletionClient]) -> Optional[Runnable[Dict[str, Any], Dict[str, Any]]]:
    if client is None:
        return None

    serialize = RunnableLambda(_serialize_payload)
    invoke = RunnableLambda(
        lambda payload_json: client.generate_json(
            system_prompt=SUMMARY_SYSTEM_PROMPT,
            user_prompt=payload_json,
        )
    )
    validate = RunnableLambda(_ensure_dict)

    return _with_retry(serialize | invoke | validate)


def build_table_normalizer_runnable(
    client: Optional[JSONCompletionClient],
) -> Optional[Runnable[Dict[str, Any], Dict[str, Any]]]:
    if client is None:
        return None

    serialize = RunnableLambda(_serialize_payload)
    invoke = RunnableLambda(
        lambda payload_json: client.generate_json(
            system_prompt=TABLE_NORMALIZER_SYSTEM_PROMPT,
            user_prompt=payload_json,
        )
    )
    validate = RunnableLambda(_ensure_dict)

    return _with_retry(serialize | invoke | validate)
