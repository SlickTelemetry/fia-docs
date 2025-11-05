from __future__ import annotations

import re
from time import perf_counter
from typing import Any, Dict, List, Optional

from structlog import get_logger

from .agents.runnables import build_summary_runnable
from .llm import JSONCompletionClient, LLMClientError, LLMResponseFormatError
from .tracing import get_langchain_callback_config

logger = get_logger(__name__)

MAX_EXCERPT_CHARS = 4000


def _normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _fallback_summary(text: str, *, max_length: int = 600) -> str:
    cleaned = _normalize_whitespace(text)
    if not cleaned:
        return "No textual content could be extracted from this document."
    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    summary = " ".join(sentences[:3]).strip()
    if not summary:
        summary = cleaned[: max_length - 3]
    if len(summary) > max_length:
        summary = summary[: max_length - 3].rstrip() + "..."
    return summary


def _fallback_highlights(text: str, *, limit: int = 3, min_length: int = 40) -> List[str]:
    cleaned = _normalize_whitespace(text)
    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    highlights: List[str] = []
    for sentence in sentences:
        candidate = sentence.strip()
        if len(candidate) < min_length:
            continue
        highlights.append(candidate[:160].rstrip(". ") + ".")
        if len(highlights) >= limit:
            break
    return highlights


class DocumentSummaryService:
    """Produces concise natural-language summaries for ingested documents."""

    def __init__(self, llm_client: Optional[JSONCompletionClient] = None) -> None:
        self._llm_client = llm_client
        self._summary_runnable = build_summary_runnable(llm_client) if llm_client else None

    def summarize(
        self,
        *,
        text: str,
        filename: Optional[str] = None,
        word_count: Optional[int] = None,
        document_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        cleaned = text.strip()
        summary_start = perf_counter()
        log_context = {
            "document_id": document_id,
            "filename": filename,
        }
        if not cleaned:
            message = "No textual content could be extracted from this document."
            metrics = {
                "duration_seconds": perf_counter() - summary_start,
                "highlights_returned": 0,
                "fallback_used": True,
            }
            logger.info("Document summary fallback", **log_context, metrics=metrics)
            return {
                "summary": message,
                "highlights": [],
                "metrics": metrics,
                "excerpt": "",
            }

        excerpt = cleaned[:MAX_EXCERPT_CHARS]
        metrics: Dict[str, Any] = {
            "duration_seconds": 0.0,
            "highlights_returned": 0,
            "fallback_used": False,
        }

        if self._summary_runnable:
            payload = {
                "filename": filename or "document",
                "word_count": word_count,
                "excerpt": excerpt,
            }
            config = get_langchain_callback_config(
                "document_summary",
                metadata={
                    "document_id": document_id,
                    "filename": filename or "document",
                },
            )
            try:
                if config:
                    response = self._summary_runnable.invoke(payload, config=config)
                else:
                    response = self._summary_runnable.invoke(payload)
                summary_text = str(response.get("summary") or "").strip()
                highlights_raw = response.get("highlights", [])
                if not summary_text:
                    raise ValueError("missing summary from LLM response")
                highlights: List[str] = []
                if isinstance(highlights_raw, list):
                    for item in highlights_raw:
                        candidate = str(item).strip()
                        if candidate:
                            highlights.append(candidate)
                        if len(highlights) >= 3:
                            break
                metrics["duration_seconds"] = perf_counter() - summary_start
                metrics["highlights_returned"] = len(highlights)
                logger.info(
                    "Document summary generated",
                    **log_context,
                    metrics=metrics,
                )
                return {
                    "summary": summary_text,
                    "highlights": highlights,
                    "metrics": metrics,
                    "excerpt": excerpt,
                }
            except (LLMClientError, LLMResponseFormatError, ValueError, TypeError) as exc:
                logger.warning("LLM summary generation failed; using fallback", error=str(exc))

        fallback_summary = _fallback_summary(excerpt)
        fallback_highlights = _fallback_highlights(excerpt)
        metrics["duration_seconds"] = perf_counter() - summary_start
        metrics["highlights_returned"] = len(fallback_highlights)
        metrics["fallback_used"] = True
        logger.info("Document summary fallback", **log_context, metrics=metrics)
        return {
            "summary": fallback_summary,
            "highlights": fallback_highlights,
            "metrics": metrics,
            "excerpt": excerpt,
        }
