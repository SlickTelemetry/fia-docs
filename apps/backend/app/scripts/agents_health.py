from __future__ import annotations

import sys
from typing import Dict, Optional, Set

from structlog import get_logger

from ..core.dependencies import get_llm_client
from ..services.agents.runnables import (
    build_summary_runnable,
    build_table_normalizer_runnable,
)
from ..services.llm import LLMClientError, LLMResponseFormatError

logger = get_logger(__name__)

SUMMARY_PAYLOAD = {
    "filename": "health-check",
    "word_count": 120,
    "excerpt": (
        "This is a synthetic excerpt used to verify summary generation. "
        "The language model should return a short summary and optional highlights."
    ),
}

TABLE_PAYLOAD = {
    "table_name_hint": "Health Check Sample",
    "page_number": 1,
    "document_id": "health-check",
    "text_preview": "Synthetic table for connectivity test.",
    "table": {
        "headers": ["Column A", "Column B"],
        "rows": [["Value 1", "Value 2"]],
    },
}


def _run_check(name: str, payload: Dict[str, object], expected_keys: Optional[Set[str]] = None) -> None:
    client = get_llm_client()
    if client is None:
        raise RuntimeError("No JSONCompletionClient configured; cannot run health check.")

    builder = {
        "summary": build_summary_runnable,
        "table_normalizer": build_table_normalizer_runnable,
    }[name]

    runnable = builder(client)
    if runnable is None:
        raise RuntimeError(f"{name} runnable could not be constructed.")

    try:
        result = runnable.invoke(payload)
    except (LLMClientError, LLMResponseFormatError) as exc:
        raise RuntimeError(f"{name} runnable failed: {exc}") from exc

    if expected_keys and not expected_keys.issubset(result.keys()):
        raise RuntimeError(
            f"{name} runnable returned unexpected keys; expected at least {sorted(expected_keys)}, got {list(result.keys())}"
        )

    logger.info("Agent runnable healthy", agent=name, keys=list(result.keys()))


def run_health_check() -> None:
    _run_check("summary", SUMMARY_PAYLOAD, expected_keys={"summary"})
    _run_check(
        "table_normalizer",
        TABLE_PAYLOAD,
        expected_keys={"table_name", "records", "schema", "metadata"},
    )


def main() -> None:
    try:
        run_health_check()
    except Exception as exc:  # noqa: BLE001
        logger.error("Agent health check failed", error=str(exc))
        sys.exit(1)
    logger.info("Agent health check passed")


if __name__ == "__main__":
    main()
