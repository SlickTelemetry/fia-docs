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

    # Domain keywords for FIA/motorsport documents
    DOMAIN_KEYWORDS = frozenset({
        "regulation", "article", "penalty", "rule", "requirement",
        "specification", "decision", "championship", "driver", "team",
        "steward", "infringement", "breach", "violation", "fine",
        "reprimand", "race", "circuit", "lap", "qualifying",
    })

    def __init__(self, llm_client: Optional[JSONCompletionClient] = None) -> None:
        self._llm_client = llm_client
        self._summary_runnable = build_summary_runnable(llm_client) if llm_client else None

    @staticmethod
    def _split_sentences(text: str) -> List[str]:
        """Split text into sentences, handling common abbreviations."""
        # Protect common abbreviations from splitting
        protected = text
        abbreviations = ["Mr.", "Mrs.", "Dr.", "No.", "Art.", "Sec.", "Vol.", "vs."]
        for abbr in abbreviations:
            protected = protected.replace(abbr, abbr.replace(".", "<DOT>"))

        # Split on sentence boundaries
        sentences = re.split(r"(?<=[.!?])\s+", protected)

        # Restore abbreviations and clean up
        result = []
        for sent in sentences:
            cleaned = sent.replace("<DOT>", ".").strip()
            if cleaned:
                result.append(cleaned)
        return result

    def _validate_summary_response(
        self,
        response: Dict[str, Any],
        excerpt: str,
    ) -> Dict[str, Any]:
        """Validate and fix LLM response to ensure grounding."""
        validated: Dict[str, Any] = {
            "summary": response.get("summary", ""),
            "highlights": [],
            "validation_notes": [],
        }

        # Check summary length - truncate if too long
        summary = str(validated["summary"])
        word_count = len(summary.split())
        if word_count > 150:
            validated["validation_notes"].append("summary_truncated")
            validated["summary"] = " ".join(summary.split()[:120]) + "..."

        # Validate highlights are grounded in the document
        excerpt_lower = excerpt.lower()
        raw_highlights = response.get("highlights", [])
        if not isinstance(raw_highlights, list):
            raw_highlights = []

        for highlight in raw_highlights[:5]:  # Check up to 5, keep up to 3
            if not isinstance(highlight, str):
                continue
            highlight = highlight.strip()
            if not highlight:
                continue

            # Extract key terms (words > 4 chars, excluding common words)
            stopwords = {"about", "after", "being", "could", "would", "should", "their", "there", "these", "those", "which", "where", "while"}
            key_terms = [
                w for w in highlight.lower().split()
                if len(w) > 4 and w not in stopwords
            ]

            if not key_terms:
                # Short highlight, accept if any word matches
                if any(w.lower() in excerpt_lower for w in highlight.split() if len(w) > 3):
                    validated["highlights"].append(highlight)
                continue

            # Check if key terms from highlight appear in document
            grounded_terms = sum(1 for t in key_terms if t in excerpt_lower)
            grounding_ratio = grounded_terms / len(key_terms) if key_terms else 0

            if grounding_ratio >= 0.5:
                validated["highlights"].append(highlight)
                if len(validated["highlights"]) >= 3:
                    break
            else:
                validated["validation_notes"].append(
                    f"hallucinated_highlight:{highlight[:30]}"
                )

        # Ensure at least one highlight if any were provided
        if not validated["highlights"] and raw_highlights:
            first = str(raw_highlights[0]).strip()
            if first:
                validated["highlights"] = [first]
                validated["validation_notes"].append("kept_ungrounded_highlight")

        return validated

    def _extractive_fallback(
        self,
        text: str,
        *,
        num_sentences: int = 3,
    ) -> Dict[str, Any]:
        """Use TextRank-style extraction for better fallback summaries."""
        sentences = self._split_sentences(_normalize_whitespace(text))

        if not sentences:
            return {
                "summary": "No textual content could be extracted from this document.",
                "highlights": [],
            }

        if len(sentences) <= num_sentences:
            return {
                "summary": " ".join(sentences),
                "highlights": [s[:100] for s in sentences[:3]],
            }

        # Score sentences by multiple factors
        scored: List[tuple] = []

        for i, sent in enumerate(sentences):
            score = 0.0
            words = sent.lower().split()
            word_set = set(words)

            # 1. Position bonus - first and last paragraphs weighted higher
            if i < 3:
                score += 2.0  # First 3 sentences
            if i >= len(sentences) - 3:
                score += 1.5  # Last 3 sentences

            # 2. Domain keyword density
            keyword_matches = len(word_set & self.DOMAIN_KEYWORDS)
            score += keyword_matches * 0.5

            # 3. Length preference (not too short, not too long)
            word_count = len(words)
            if 10 <= word_count <= 40:
                score += 1.0
            elif word_count < 5:
                score -= 1.0  # Penalize very short sentences

            # 4. Presence of named entities (capitalized words mid-sentence)
            entity_count = sum(
                1 for j, w in enumerate(words)
                if j > 0 and w and w[0].isupper() and len(w) > 2
            )
            score += min(entity_count * 0.3, 1.5)

            # 5. Avoid sentences that are just headers or fragments
            if sent.isupper() or sent.endswith(":"):
                score -= 2.0

            scored.append((score, i, sent))

        # Select top sentences, maintain original order
        top = sorted(scored, key=lambda x: x[0], reverse=True)[:num_sentences]
        top_ordered = sorted(top, key=lambda x: x[1])

        summary = " ".join(s[2] for s in top_ordered)
        highlights = [s[2][:100] + ("..." if len(s[2]) > 100 else "") for s in top[:3]]

        return {
            "summary": summary,
            "highlights": highlights,
        }

    def summarize(
        self,
        *,
        text: str,
        filename: Optional[str] = None,
        word_count: Optional[int] = None,
        document_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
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
            # Use enriched context if provided, otherwise build simple payload
            if context:
                payload = context
            else:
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
                if not summary_text:
                    raise ValueError("missing summary from LLM response")

                # Validate response is grounded in the document
                validated = self._validate_summary_response(response, excerpt)
                summary_text = str(validated["summary"])
                highlights = validated["highlights"]
                validation_notes = validated.get("validation_notes", [])

                metrics["duration_seconds"] = perf_counter() - summary_start
                metrics["highlights_returned"] = len(highlights)
                if validation_notes:
                    metrics["validation_notes"] = validation_notes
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

        # Use improved extractive fallback
        fallback_result = self._extractive_fallback(excerpt, num_sentences=4)
        metrics["duration_seconds"] = perf_counter() - summary_start
        metrics["highlights_returned"] = len(fallback_result.get("highlights", []))
        metrics["fallback_used"] = True
        logger.info("Document summary fallback", **log_context, metrics=metrics)
        return {
            "summary": fallback_result["summary"],
            "highlights": fallback_result["highlights"],
            "metrics": metrics,
            "excerpt": excerpt,
        }
