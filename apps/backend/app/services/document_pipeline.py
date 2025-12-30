from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from time import perf_counter
from typing import Any, Callable, Dict, List, Optional

from sqlmodel import select
from structlog import get_logger

from ..core.dependencies import (
    get_ingestion_service,
    get_llm_client,
    get_profiling_service,
    get_schema_synthesis_service,
    get_summary_service,
    get_vector_store,
    get_vision_client,
)
from ..models.database import session_scope
from ..models.entities import (
    Batch,
    BatchStatus,
    Document,
    DocumentStatus,
    SchemaProposal,
    StructuralMap,
    NormalizedTableOutput,
    DocumentSchemaSnapshot,
)
from ..services.agents import (
    AgentOrchestrator,
    infer_hints,
    normalize_table_with_llm,
    parse_table_html,
    summarize_image,
    build_table_normalizer_tool,
)
from ..services.agents.runnables import build_table_normalizer_runnable
from ..services.context_builder import build_batch_summary, build_document_facts
from ..services.llm import JSONCompletionClient
from ..services.profiling import SectionBlock
from ..services.tracing import hash_text

logger = get_logger(__name__)

try:  # pragma: no cover - optional dependency
    import spacy
except Exception:  # noqa: BLE001
    spacy = None  # type: ignore[assignment]

_SPACY_NLP: Optional["spacy.language.Language"] = None
_SPACY_LOAD_FAILED = False

EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Phone regex: require country code (+) OR standard separator format
# This avoids matching driver numbers, prices, and other numeric data
PHONE_PATTERN = re.compile(
    r"(?:"
    r"\+\d{1,3}[\s.-]?\d{1,4}[\s.-]?\d{1,4}[\s.-]?\d{1,9}"  # International: +1 234 567 8900
    r"|"
    r"\(\d{2,4}\)\s?\d{3,4}[\s.-]?\d{3,4}"  # (xxx) xxx-xxxx or (xxxx) xxxx xxxx
    r"|"
    r"\d{3}[\s.-]\d{3}[\s.-]\d{4}"  # xxx-xxx-xxxx (US format with required separators)
    r")"
)

# Column labels that contain numeric data - values from these should NOT be treated as phone numbers
NUMERIC_COLUMN_LABELS = frozenset({
    "no", "no.", "#", "num", "number", "id", "driver", "car",
    "price", "cost", "amount", "total", "sum", "qty", "quantity",
    "position", "pos", "rank", "place", "points", "pts", "score",
    "lap", "laps", "time", "gap", "interval", "speed", "rpm",
    "year", "age", "count", "index", "row",
})

IMAGE_PIPELINE_ENABLED = False


def _is_valid_phone_number(value: str) -> bool:
    """Filter out false positive phone number detections.

    Returns False for values that look like:
    - Driver numbers (short digit sequences)
    - Prices (numbers with decimal points)
    - IDs (unformatted digit sequences)
    """
    if not value:
        return False

    # Must have at least 7 digits to be a phone number
    digits_only = re.sub(r"[^\d]", "", value)
    if len(digits_only) < 7:
        return False

    # Must have proper phone formatting (country code, parens, or separators)
    has_plus = value.strip().startswith("+")
    has_parens = "(" in value and ")" in value
    has_separator = bool(re.search(r"[\s.-]", value))

    if not (has_plus or has_parens or has_separator):
        return False

    return True


@dataclass
class SummaryResult:
    summary_text: str
    highlights: List[str]
    preview: str
    word_count: Optional[int]
    character_count: Optional[int]
    extracted: Any | None = None
    metrics: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AnalysisResult:
    batch_id: str
    document_id: str
    document_label: str
    structure: Dict[str, Any]
    document_proposals: List[Dict[str, Any]]
    metrics: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "batch_id": self.batch_id,
            "document_id": self.document_id,
            "document_label": self.document_label,
            "structure": self.structure,
            "document_proposals": self.document_proposals,
            "metrics": self.metrics,
        }


class DocumentPipeline:
    """Shared orchestration for document processing steps."""

    def __init__(self) -> None:
        self.ingestion_service = get_ingestion_service()
        self.summary_service = get_summary_service()
        self.profiling_service = get_profiling_service()
        self.schema_synthesis_service = get_schema_synthesis_service()
        self.vector_store = get_vector_store()
        self.vision_client = get_vision_client()
        self.llm_client: Optional[JSONCompletionClient] = get_llm_client()
        self.table_normalizer_runnable = build_table_normalizer_runnable(self.llm_client)
        self.table_normalizer_tool = build_table_normalizer_tool(
            self.llm_client,
            runnable=self.table_normalizer_runnable,
        )

    # --------------------------------------------------------------------- Helpers

    @staticmethod
    def _normalize_token(token: str) -> Optional[str]:
        token = token.lower()
        token = re.sub(r"[^a-z0-9]+", "", token)
        if len(token) < 3:
            return None
        return token

    @classmethod
    def _top_tokens(cls, text: str | None, *, limit: int = 10) -> List[Dict[str, int]]:
        if not text:
            return []
        tokens = [cls._normalize_token(t) for t in text.split() if cls._normalize_token(t)]
        counts = Counter(tokens)
        return [{"token": token, "count": count} for token, count in counts.most_common(limit)]

    @staticmethod
    def _find_unique_matches(text: str, pattern: re.Pattern[str]) -> List[str]:
        matches = pattern.findall(text or "")
        seen: set[str] = set()
        unique: List[str] = []
        for match in matches:
            cleaned = match.strip()
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                unique.append(cleaned)
        return unique

    @staticmethod
    def _table_name_hint(structured: dict[str, Any] | None, preview: str | None) -> Optional[str]:
        if not isinstance(structured, dict):
            return None
        header = structured.get("header")
        if isinstance(header, list) and header:
            joined = " ".join(str(item) for item in header[:3] if item)
            if joined.strip():
                return joined.strip()
        if preview:
            first_line = preview.strip().splitlines()[0]
            if first_line:
                return first_line[:160]
        return None

    @staticmethod
    def _get_spacy_model() -> Optional["spacy.language.Language"]:
        global _SPACY_NLP, _SPACY_LOAD_FAILED
        if spacy is None or _SPACY_LOAD_FAILED:
            return None
        if _SPACY_NLP is None:
            try:
                _SPACY_NLP = spacy.load("en_core_web_sm")
            except Exception as exc:  # noqa: BLE001
                logger.warning("spaCy model unavailable", error=str(exc))
                _SPACY_LOAD_FAILED = True
                return None
        return _SPACY_NLP

    @classmethod
    def _extract_entities(cls, text: str | None, *, limit: int = 20) -> List[Dict[str, str]]:
        if not text:
            return []
        nlp = cls._get_spacy_model()
        if nlp is None:
            return []
        doc = nlp(text[:5000])
        entities: List[Dict[str, str]] = []
        seen: set[tuple[str, str]] = set()
        for ent in doc.ents:
            key = (ent.text, ent.label_)
            if key in seen:
                continue
            seen.add(key)
            entities.append({"text": ent.text, "label": ent.label_})
            if len(entities) >= limit:
                break
        return entities

    @staticmethod
    def _extract_headers(text: str, *, limit: int = 10) -> List[str]:
        """Extract likely section headers from document text."""
        if not text:
            return []
        headers: List[str] = []
        seen: set[str] = set()
        # Match lines that look like headers: ALL CAPS, numbered sections, or short standalone lines
        header_patterns = [
            re.compile(r"^([A-Z][A-Z\s]{4,60})$", re.MULTILINE),  # ALL CAPS lines
            re.compile(r"^(\d+\.?\s+[A-Z][A-Za-z\s]{3,60})$", re.MULTILINE),  # Numbered sections
            re.compile(r"^(Article\s+\d+[:\.\s].{3,60})$", re.MULTILINE | re.IGNORECASE),  # Article X
            re.compile(r"^(Section\s+\d+[:\.\s].{3,60})$", re.MULTILINE | re.IGNORECASE),  # Section X
        ]
        for pattern in header_patterns:
            for match in pattern.finditer(text[:10000]):
                header = match.group(1).strip()
                normalized = header.lower()
                if normalized not in seen and len(header) > 3:
                    seen.add(normalized)
                    headers.append(header)
                    if len(headers) >= limit:
                        return headers
        return headers

    @staticmethod
    def _extract_dates(text: str, *, limit: int = 5) -> List[str]:
        """Extract date references from document text."""
        if not text:
            return []
        dates: List[str] = []
        seen: set[str] = set()
        # Common date patterns
        date_patterns = [
            re.compile(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b"),  # DD/MM/YYYY or MM-DD-YYYY
            re.compile(r"\b(\d{4}[/-]\d{1,2}[/-]\d{1,2})\b"),  # YYYY-MM-DD
            re.compile(r"\b(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4})\b", re.IGNORECASE),
            re.compile(r"\b((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4})\b", re.IGNORECASE),
        ]
        for pattern in date_patterns:
            for match in pattern.finditer(text[:8000]):
                date_str = match.group(1).strip()
                normalized = date_str.lower()
                if normalized not in seen:
                    seen.add(normalized)
                    dates.append(date_str)
                    if len(dates) >= limit:
                        return dates
        return dates

    @staticmethod
    def _join_within_budget(
        sections: List[tuple],
        max_chars: int,
    ) -> str:
        """Join sections within character budget, deduplicating overlaps."""
        if not sections:
            return ""

        # Track which character ranges we've included to avoid duplicates
        included_ranges: List[tuple] = []
        result_parts: List[str] = []
        total_chars = 0

        for label, content, start_pos in sections:
            if not content or not content.strip():
                continue

            content = content.strip()
            end_pos = start_pos + len(content)

            # Check for overlap with already included ranges
            is_duplicate = False
            for inc_start, inc_end in included_ranges:
                # If >50% overlap, skip this section
                overlap_start = max(start_pos, inc_start)
                overlap_end = min(end_pos, inc_end)
                if overlap_end > overlap_start:
                    overlap_size = overlap_end - overlap_start
                    if overlap_size > len(content) * 0.5:
                        is_duplicate = True
                        break

            if is_duplicate:
                continue

            # Check budget
            separator = "\n\n[...]\n\n" if result_parts else ""
            needed = len(separator) + len(content)
            if total_chars + needed > max_chars:
                # Try to fit partial content
                available = max_chars - total_chars - len(separator)
                if available > 200:  # Only include if meaningful
                    content = content[:available].rsplit(" ", 1)[0] + "..."
                else:
                    continue

            result_parts.append(content)
            included_ranges.append((start_pos, end_pos))
            total_chars += len(separator) + len(content)

        return "\n\n[...]\n\n".join(result_parts)

    @classmethod
    def _build_smart_excerpt(cls, text: str, *, max_chars: int = 4000) -> str:
        """Extract representative content from document structure."""
        if not text:
            return ""
        if len(text) <= max_chars:
            return text.strip()

        sections: List[tuple] = []

        # Always include first ~1500 chars (title, intro, context)
        intro_size = min(1500, len(text) // 3)
        sections.append(("intro", text[:intro_size], 0))

        # Find section headers and include header + first paragraph (~400 chars)
        header_pattern = re.compile(
            r"^("
            r"#{1,3}\s+.+|"  # Markdown headers
            r"[A-Z][A-Z\s]{3,50}:?\s*$|"  # ALL CAPS headers
            r"\d+\.\s+[A-Z].{3,60}$|"  # Numbered sections: "1. Introduction"
            r"Article\s+\d+.{0,40}$|"  # Article X
            r"Section\s+\d+.{0,40}$"  # Section X
            r")",
            re.MULTILINE,
        )

        for match in header_pattern.finditer(text[intro_size:-1000]):
            actual_start = intro_size + match.start()
            # Get header + next ~400 chars (first paragraph)
            section_text = text[actual_start : actual_start + 400]
            sections.append(("section", section_text, actual_start))

        # Always include last ~1000 chars (conclusions, totals, findings)
        conclusion_start = max(0, len(text) - 1000)
        sections.append(("conclusion", text[conclusion_start:], conclusion_start))

        return cls._join_within_budget(sections, max_chars)

    def _build_summary_payload(
        self,
        doc: Dict[str, Any],
        *,
        tables: Optional[List[Any]] = None,
        entities: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """Build enriched payload for summarization with structured context."""
        text = doc.get("text", "")
        table_list = tables or []

        payload: Dict[str, Any] = {
            "filename": doc.get("filename", "document"),
            "word_count": len(text.split()) if text else 0,
            "excerpt": self._build_smart_excerpt(text),
            # Structured context signals
            "detected_headers": self._extract_headers(text)[:10],
            "table_count": len(table_list),
            "table_headers": [
                t.get("structured_data", {}).get("header", [])[:5]
                for t in table_list[:3]
                if isinstance(t.get("structured_data"), dict)
            ],
            "detected_entities": [
                {"text": e["text"], "label": e["label"]}
                for e in (entities or self._extract_entities(text, limit=20))[:15]
            ],
            "detected_dates": self._extract_dates(text)[:5],
            "has_penalty_language": bool(
                re.search(r"penalty|infringement|breach|violation|fine|sanction", text, re.I)
            ),
        }
        return payload

    # ------------------------------------------------------------------ Pipelines

    def generate_summary(self, document_id: str) -> Optional[SummaryResult]:
        summary_start = perf_counter()

        with session_scope() as session:
            document = session.get(Document, document_id)
            if document is None:
                logger.warning("Document not found for summary generation", document_id=document_id)
                return None
            storage_path = document.storage_path
            filename = document.filename
            batch_id = document.batch_id
            document.status = DocumentStatus.SUMMARIZING
            document.updated_at = datetime.utcnow()
            session.add(document)
            batch = session.get(Batch, batch_id)
            if batch:
                batch.status = BatchStatus.PROCESSING
                batch.updated_at = datetime.utcnow()

        extracted = self.ingestion_service.extract_document(storage_path, document_id=document_id)
        excerpt: Optional[str] = None

        # Build enriched payload with structured context
        tables_payload = [
            {
                "element_id": t.element_id,
                "structured_data": parse_table_html(t.html) if hasattr(t, "html") else None,
            }
            for t in (extracted.tables or [])
        ]
        doc_context = {
            "text": extracted.text,
            "filename": filename,
        }
        enriched_payload = self._build_summary_payload(
            doc_context,
            tables=tables_payload,
        )

        summary_payload = self.summary_service.summarize(
            text=extracted.text,
            filename=filename,
            word_count=extracted.word_count,
            document_id=document_id,
            context=enriched_payload,
        )
        raw_summary = summary_payload.get("summary")
        summary_text = str(raw_summary or "").strip()
        raw_highlights = summary_payload.get("highlights") or []
        highlights: List[str] = []
        if isinstance(raw_highlights, list):
            for item in raw_highlights:
                candidate = str(item).strip()
                if candidate:
                    highlights.append(candidate)
                if len(highlights) >= 3:
                    break

        fallback_used = False
        if not summary_text:
            summary_text = "Summary unavailable. Review the document before proceeding."
            fallback_used = True

        preview = summary_text[:160] + "..." if len(summary_text) > 160 else summary_text
        excerpt_from_summary = summary_payload.get("excerpt")
        if isinstance(excerpt_from_summary, str) and excerpt_from_summary:
            excerpt = excerpt_from_summary
        elif extracted.text:
            excerpt = extracted.text[:400]
        duration_seconds = perf_counter() - summary_start
        excerpt_hash = hash_text(excerpt) if excerpt else None
        summary_hash = hash_text(summary_text)
        metrics = summary_payload.get("metrics") or {}
        metrics.setdefault("duration_seconds", duration_seconds)
        metrics.setdefault("highlights_returned", len(highlights))
        metrics.setdefault("fallback_used", fallback_used)
        if excerpt_hash:
            metrics.setdefault("excerpt_hash", excerpt_hash)
        if summary_hash:
            metrics.setdefault("summary_hash", summary_hash)
        logger.info(
            "Document summary metrics",
            document_id=document_id,
            batch_id=batch_id,
            metrics=metrics,
        )

        with session_scope() as session:
            document = session.get(Document, document_id)
            if document is None:
                return SummaryResult(
                    summary_text=summary_text,
                    highlights=highlights,
                    preview=preview,
                    word_count=extracted.word_count,
                    character_count=extracted.character_count,
                    extracted=extracted,
                    metrics=metrics,
                )
            now = datetime.utcnow()
            document.summary = summary_text
            document.summary_highlights = highlights or None
            document.summary_generated_at = now
            document.word_count = extracted.word_count
            document.character_count = extracted.character_count
            document.status = DocumentStatus.READY_FOR_ANALYSIS
            document.updated_at = now
            batch = session.get(Batch, document.batch_id)
            if batch:
                batch.status = BatchStatus.PROCESSING
                batch.updated_at = now

        return SummaryResult(
            summary_text=summary_text,
            highlights=highlights,
            preview=preview,
            word_count=extracted.word_count,
            character_count=extracted.character_count,
            extracted=extracted,
            metrics=metrics,
        )

    def run_full_analysis(
        self,
        document_id: str,
        *,
        workflow_run_id: Optional[str] = None,
        resume_from: Optional[str] = None,
        notifier: Optional[Callable[[Any, str], None]] = None,
    ) -> AnalysisResult:
        analysis_start = perf_counter()

        with session_scope() as session:
            document = session.get(Document, document_id)
            if document is None:
                raise ValueError(f"Document {document_id} not found")
            storage_path = document.storage_path
            batch_id = document.batch_id
            document_label = document.filename
            document.status = DocumentStatus.PROCESSING
            document.updated_at = datetime.utcnow()
            session.add(document)
            batch = session.get(Batch, batch_id)
            if batch:
                batch.status = BatchStatus.PROCESSING
                batch.updated_at = datetime.utcnow()

        extracted = self.ingestion_service.extract_document(storage_path, document_id=document_id)
        text = extracted.text

        raw_text_uri: Optional[str] = None
        if document_id and text:
            try:
                raw_text_uri = self.ingestion_service.store_artifact_bytes(
                    text.encode("utf-8"),
                    document_id=document_id,
                    kind="text",
                    extension="txt",
                    content_type="text/plain",
                    metadata={"source": "raw_text"},
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Failed to persist raw text artifact",
                    document_id=document_id,
                    error=str(exc),
                )

        sections = self.profiling_service.detect_sections(text)
        if not sections:
            sections = [
                SectionBlock(
                    heading="Document",
                    level=1,
                    content=text.strip(),
                    category=None,
                )
            ]

        orchestrator = AgentOrchestrator(notifier=notifier)

        block_entries: List[Dict[str, Any]] = []
        metadata_hint_total = 0
        metadata_blocks_with_hints = 0
        for block in sections:
            hints = infer_hints(block.content, limit=6)
            if hints:
                metadata_hint_total += len(hints)
                metadata_blocks_with_hints += 1
            block_entries.append(
                {
                    "heading": block.heading,
                    "level": block.level,
                    "category": block.category,
                    "content": block.content,
                    "top_tokens": self._top_tokens(block.content, limit=8),
                    "entities": self._extract_entities(block.content, limit=8),
                    "hints": hints,
                }
            )

        orchestrator.add_completed_run(
            "metadata_hint_agent",
            inputs={"blocks_evaluated": len(block_entries)},
            outputs={
                "blocks_with_hints": metadata_blocks_with_hints,
                "total_hints": metadata_hint_total,
            },
        )

        tables_payload: List[Dict[str, Any]] = []
        normalized_outputs: List[Dict[str, Any]] = []
        structured_table_count = 0
        normalized_table_count = 0
        for table in extracted.tables:
            structured = parse_table_html(table.html)
            normalized = None
            if structured:
                structured_table_count += 1
                if self.table_normalizer_tool or self.table_normalizer_runnable:
                    table_name_hint = self._table_name_hint(structured, table.text_preview)
                    try:
                        normalized = normalize_table_with_llm(
                            client=self.llm_client,
                            table=structured,
                            table_name_hint=table_name_hint,
                            page_number=table.page_number,
                            document_id=document_id,
                            text_preview=table.text_preview,
                            runnable=self.table_normalizer_runnable,
                            tool=self.table_normalizer_tool,
                        )
                    except Exception:  # noqa: BLE001
                        logger.warning(
                            "Table normalization agent failed",
                            document_id=document_id,
                            element_id=table.element_id,
                            exc_info=True,
                        )
                    if normalized:
                        normalized_table_count += 1
                        normalized_outputs.append(
                            {
                                "table_name": normalized.get("table_name", "Table"),
                                "records": normalized.get("records", []),
                                "schema": normalized.get("schema", {}),
                                "metadata": normalized.get("metadata", {}),
                                "element_id": table.element_id,
                                "page_number": table.page_number,
                            }
                        )
            tables_entry = {
                "element_id": table.element_id,
                "page_number": table.page_number,
                "html": table.html,
                "text_preview": table.text_preview,
                "structured_data": structured,
            }
            if normalized:
                tables_entry["normalized"] = normalized
            tables_payload.append(tables_entry)
            table.bytes_data = None

        orchestrator.add_completed_run(
            "table_parser_agent",
            inputs={"tables_detected": len(extracted.tables)},
            outputs={
                "structured_tables": structured_table_count,
                "normalized_tables": normalized_table_count,
            },
        )

        images_payload: List[Dict[str, Any]] = []
        if IMAGE_PIPELINE_ENABLED and self.vision_client:
            vision_attempts = 0
            vision_success = 0
            vision_errors = 0
            vision_analyzed = 0
            for image in extracted.images:
                vision_attempts += 1
                vision_analysis = None
                try:
                    vision_analysis = summarize_image(
                        self.vision_client,
                        image_bytes=image.bytes_data,
                        mime_type=image.mime_type,
                        page_number=image.page_number,
                        document_id=document_id,
                        element_id=image.element_id,
                    )
                    vision_analyzed += 1
                    if vision_analysis:
                        vision_success += 1
                except Exception as exc:  # noqa: BLE001
                    vision_errors += 1
                    logger.warning(
                        "Vision agent failed to summarize image",
                        document_id=document_id,
                        error=str(exc),
                    )

                image_entry = {
                    "element_id": image.element_id,
                    "page_number": image.page_number,
                    "coordinates": image.coordinates,
                    "mime_type": image.mime_type,
                    "preview_base64": image.preview_base64,
                    "bytes_size": image.bytes_size,
                }
                if vision_analysis:
                    image_entry["vision_analysis"] = vision_analysis
                images_payload.append(image_entry)
                image.bytes_data = None

            orchestrator.add_completed_run(
                "vision_summarizer",
                inputs={"images_detected": vision_attempts},
                outputs={
                    "images_analyzed": vision_analyzed,
                    "successful_summaries": vision_success,
                    "errors": vision_errors,
                },
            )
        else:
            orchestrator.add_completed_run(
                "vision_summarizer",
                inputs={"images_detected": len(extracted.images)},
                outputs={
                    "images_analyzed": 0,
                    "successful_summaries": 0,
                    "status": "skipped_disabled",
                },
            )

        artifacts_outputs = {
            "raw_text_saved": bool(raw_text_uri),
            "tables_processed": len(tables_payload),
            "images_processed": len(images_payload),
        }
        orchestrator.add_completed_run(
            "artifact_persistence",
            inputs={"schema_version": 3},
            outputs=artifacts_outputs,
        )

        text_hash = hash_text(text)

        structure_payload: Dict[str, Any] = {
            "schema_version": 3,
            "blocks": block_entries,
            "word_count": extracted.word_count,
            "character_count": extracted.character_count,
            "preview": text[:2000],
            "layout": [
                {
                    "id": element.id,
                    "type": element.type,
                    "text": element.text,
                    "page_number": element.page_number,
                    "coordinates": element.coordinates,
                    "parent_id": element.parent_id,
                    "metadata": element.metadata,
                }
                for element in extracted.layout_elements
            ],
            "tables": tables_payload,
            "images": images_payload,
            "statistics": {"top_tokens": self._top_tokens(text, limit=20), "entities": self._extract_entities(text, limit=50)},
            "detections": {
                "emails": self._find_unique_matches(text, EMAIL_PATTERN),
                "phone_numbers": [
                    p for p in self._find_unique_matches(text, PHONE_PATTERN)
                    if _is_valid_phone_number(p)
                ],
            },
            "artifacts": {"raw_text_uri": raw_text_uri},
        }
        structure_payload["agent_runs"] = orchestrator.to_payload()
        if text_hash:
            structure_payload.setdefault("metrics", {})["text_hash"] = text_hash

        image_context: List[Dict[str, Any]] = []
        for image_entry in images_payload:
            analysis = image_entry.get("vision_analysis")
            if not analysis:
                continue
            image_context.append(
                {
                    "element_id": image_entry.get("element_id"),
                    "page_number": image_entry.get("page_number"),
                    "summary": analysis.get("summary"),
                    "data_points": analysis.get("data_points", []),
                }
            )

        context_payload: Dict[str, Any] = {"facts": build_document_facts(structure_payload)}
        if image_context:
            context_payload["image_analyses"] = image_context
        if raw_text_uri:
            context_payload.setdefault("artifacts", {})["raw_text_uri"] = raw_text_uri
        if structure_payload["agent_runs"]:
            context_payload["agent_runs"] = structure_payload["agent_runs"]
        structure_payload["context"] = context_payload

        if self.vector_store:
            vector_entries: List[Dict[str, Any]] = []
            for block in block_entries:
                block_text = (block.get("content") or "").strip()
                if not block_text:
                    continue
                vector_entries.append(
                    {
                        "text": block_text,
                        "metadata": {
                            "type": "block",
                            "heading": block.get("heading"),
                            "document_id": document_id,
                        },
                    }
                )
            for table in tables_payload:
                preview = (table.get("text_preview") or "").strip()
                structured = table.get("structured_data") or {}
                header = structured.get("header") or []
                rows = structured.get("rows") or []
                table_text_parts: List[str] = []
                if header:
                    table_text_parts.append(" | ".join(header))
                if rows:
                    first_row = rows[0]
                    if isinstance(first_row, dict):
                        table_text_parts.append(" | ".join(str(value) for value in first_row.values()))
                    else:
                        table_text_parts.append(" | ".join(str(value) for value in first_row))
                if preview:
                    table_text_parts.append(preview)
                table_text = "\n".join(part for part in table_text_parts if part)
                if table_text:
                    vector_entries.append(
                        {
                            "text": table_text,
                            "metadata": {
                                "type": "table",
                                "element_id": table.get("element_id"),
                                "document_id": document_id,
                            },
                        }
                    )
            for image_entry in image_context:
                summary = (image_entry.get("summary") or "").strip()
                if summary:
                    vector_entries.append(
                        {
                            "text": summary,
                            "metadata": {
                                "type": "image",
                                "element_id": image_entry.get("element_id"),
                                "document_id": document_id,
                            },
                        }
                    )
            if vector_entries:
                self.vector_store.index_document(
                    document_id=document_id,
                    entries=vector_entries,
                    metadata={"batch_id": batch_id},
                )

        with session_scope() as session:
            document = session.get(Document, document_id)
            if document is None:
                raise ValueError(f"Document {document_id} disappeared during processing")
            document.status = DocumentStatus.COMPLETED
            document.updated_at = datetime.utcnow()
            structural_map = session.exec(
                select(StructuralMap).where(StructuralMap.document_id == document_id)
            ).first()
            if structural_map is None:
                structural_map = StructuralMap(document_id=document_id, sections=structure_payload)
                session.add(structural_map)
            else:
                structural_map.sections = structure_payload
                structural_map.updated_at = datetime.utcnow()
            batch = session.get(Batch, document.batch_id)
            if batch:
                batch.updated_at = datetime.utcnow()
            document_label = document.filename

        document_summary = {
            "title": document_label,
            "blocks": structure_payload["blocks"],
            "tables": tables_payload,
            "images": images_payload,
            "statistics": structure_payload.get("statistics", {}),
            "detections": structure_payload.get("detections", {}),
            "artifacts": structure_payload.get("artifacts", {}),
            "agent_runs": structure_payload.get("agent_runs", []),
            "context": structure_payload.get("context", {}),
        }
        try:
            document_proposals = self.schema_synthesis_service.propose_document_schemas(document_summary)
        except Exception as exc:  # noqa: BLE001
            logger.exception(
                "Document-level schema synthesis failed",
                document_id=document_id,
                batch_id=batch_id,
            )
            document_proposals = []

        with session_scope() as session:
            existing = session.exec(
                select(SchemaProposal).where(
                    SchemaProposal.batch_id == batch_id,
                    SchemaProposal.document_id == document_id,
                )
            ).all()
            for proposal in existing:
                session.delete(proposal)
            session.flush()
            for proposal_data in document_proposals:
                proposal = SchemaProposal(
                    batch_id=batch_id,
                    document_id=document_id,
                    title=proposal_data.get("title", f"Schema for {document_label}"),
                    confidence=proposal_data.get("confidence", 0.6),
                    definition={"fields": proposal_data.get("fields", [])},
                )
                session.add(proposal)
            session.flush()

        if normalized_outputs:
            with session_scope() as session:
                if workflow_run_id:
                    existing_tables = session.exec(
                        select(NormalizedTableOutput).where(
                            NormalizedTableOutput.workflow_run_id == workflow_run_id
                        )
                    ).all()
                else:
                    existing_tables = session.exec(
                        select(NormalizedTableOutput).where(
                            NormalizedTableOutput.document_id == document_id,
                            NormalizedTableOutput.workflow_run_id.is_(None),
                        )
                    ).all()
                for row in existing_tables:
                    session.delete(row)
                session.flush()
                for entry in normalized_outputs:
                    session.add(
                        NormalizedTableOutput(
                            workflow_run_id=workflow_run_id,
                            document_id=document_id,
                            table_name=str(entry.get("table_name") or "Table"),
                            element_id=entry.get("element_id"),
                            page_number=entry.get("page_number"),
                            records=entry.get("records") or [],
                            schema_data=entry.get("schema") or {},
                            metadata_json=entry.get("metadata") or {},
                        )
                    )

        if document_proposals:
            with session_scope() as session:
                if workflow_run_id:
                    existing_snapshots = session.exec(
                        select(DocumentSchemaSnapshot).where(
                            DocumentSchemaSnapshot.workflow_run_id == workflow_run_id
                        )
                    ).all()
                else:
                    existing_snapshots = session.exec(
                        select(DocumentSchemaSnapshot).where(
                            DocumentSchemaSnapshot.document_id == document_id,
                            DocumentSchemaSnapshot.workflow_run_id.is_(None),
                        )
                    ).all()
                for snapshot in existing_snapshots:
                    session.delete(snapshot)
                session.flush()
                session.add(
                    DocumentSchemaSnapshot(
                        workflow_run_id=workflow_run_id,
                        document_id=document_id,
                        schemas=document_proposals,
                    )
                )

        analysis_duration = perf_counter() - analysis_start
        metrics = {
            "duration_seconds": analysis_duration,
            "tables_detected": len(extracted.tables),
            "structured_tables": structured_table_count,
            "normalized_tables": normalized_table_count,
            "artifacts_saved": {
                "raw_text": bool(raw_text_uri),
                "images": len(images_payload) > 0,
            },
        }
        if text_hash:
            metrics.setdefault("text_hash", text_hash)
        structure_payload["metrics"] = metrics
        logger.info(
            "Document analysis metrics",
            document_id=document_id,
            batch_id=batch_id,
            metrics=metrics,
        )

        return AnalysisResult(
            batch_id=batch_id,
            document_id=document_id,
            document_label=document_label,
            structure=structure_payload,
            document_proposals=document_proposals,
            metrics=metrics,
        )
