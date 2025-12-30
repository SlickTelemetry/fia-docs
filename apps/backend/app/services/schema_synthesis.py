from __future__ import annotations

from datetime import datetime
import re
import json
from typing import Any, Dict, List, Optional

from structlog import get_logger

from .llm import JSONCompletionClient, LLMClientError, LLMResponseFormatError
from .patterns import normalize_currency, validate_iban

logger = get_logger(__name__)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\+?\d[\d\s().-]{6,}\d")
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
DATETIME_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2})?")
INTEGER_RE = re.compile(r"^-?\d+$")
NUMBER_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
CURRENCY_RE = re.compile(r"^(?P<currency>[A-Z]{3}|[$€£¥]|C\$|A\$)\s?(?P<amount>-?[\d,]+(?:\.\d+)?)$")
URL_RE = re.compile(r"https?://[^\s]+", re.IGNORECASE)
IBAN_REGEX = r"^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$"
KEY_VALUE_LINE_RE = re.compile(
    r"^(?P<key>[A-Za-z0-9][\w\s/&().%-]{1,80}?)\s*(?:[:\-–—]\s+)(?P<value>.+)$"
)
MONTH_PATTERN = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
DOCUMENT_REF_RE = re.compile(r"\bDocument\s+(?:No\.?\s*)?(?P<number>[A-Za-z0-9\-]+)\b", re.IGNORECASE)
UPPERCASE_TITLE_RE = re.compile(r"\b\d{4}\s+[A-Z][A-Z\s]+(?:GRAND PRIX|CHAMPIONSHIP|CUP)\b")
TEXTUAL_DATE_RANGE_RE = re.compile(
    rf"\b(?P<start>\d{{1,2}})\s*[-–—]\s*(?P<end>\d{{1,2}})\s+(?P<month>{MONTH_PATTERN})\s+(?P<year>\d{{4}})\b",
    re.IGNORECASE,
)
DATE_SUFFIX_RE = re.compile(r"(\d{1,2})(st|nd|rd|th)", re.IGNORECASE)
SLASH_DATE_RE = re.compile(r"\b(?P<day>\d{1,2})[/-](?P<month>\d{1,2})[/-](?P<year>\d{2,4})\b")
TEXTUAL_DATE_PATTERNS = [
    re.compile(
        rf"\b(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\s+(?P<month>{MONTH_PATTERN})\s+(?P<year>\d{{4}})\b",
        re.IGNORECASE,
    ),
    re.compile(
        rf"\b(?P<month>{MONTH_PATTERN})\s+(?P<day>\d{{1,2}})(?:st|nd|rd|th)?(?:,)?\s+(?P<year>\d{{4}})\b",
        re.IGNORECASE,
    ),
]
MONTH_NAME_MAP = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

PATTERN_HINT_OVERRIDES: Dict[str, Dict[str, Any]] = {
    "iban": {"format": "iban", "regex": IBAN_REGEX},
    "swift": {"format": "swift_code", "regex": r"^[A-Z0-9]{8}(?:[A-Z0-9]{3})?$"},
    "vin": {"format": "vehicle_identification_number", "regex": r"^[A-HJ-NPR-Z0-9]{17}$"},
    "ssn": {"format": "us_ssn", "regex": r"^\d{3}-\d{2}-\d{4}$"},
    "ein": {"format": "us_ein", "regex": r"^\d{2}-\d{7}$"},
}

# Field names containing these keywords should remain string type even if the value looks numeric.
# This prevents treating identifiers like "suite_number: 123" as integers.
IDENTIFIER_KEYWORDS = frozenset({
    "id", "code", "number", "num", "no", "zip", "phone", "fax",
    "sku", "ref", "serial", "license", "plate", "badge", "pin",
    "postal", "extension", "ext", "room", "suite", "unit", "apt",
    "driver",  # FIA-specific: driver numbers are identifiers
})


def _normalize_month_name(value: str | None) -> int | None:
    if not value:
        return None
    key = value.lower().strip().strip(".")
    return MONTH_NAME_MAP.get(key)


def _normalize_date_components(year: str, month: str, day: str) -> str | None:
    try:
        month_num = _normalize_month_name(month)
        if month_num is None:
            return None
        return datetime(int(year), int(month_num), int(day)).strftime("%Y-%m-%d")
    except ValueError:
        return None


def _strip_ordinal_suffixes(value: str) -> str:
    return DATE_SUFFIX_RE.sub(r"\1", value)


def _normalize_numeric_date(value: str) -> str | None:
    match = SLASH_DATE_RE.fullmatch(value.strip())
    if not match:
        return None
    day = int(match.group("day"))
    month = int(match.group("month"))
    year = match.group("year")
    if len(year) == 2:
        year_int = int(year)
        year = str(2000 + year_int) if year_int < 50 else str(1900 + year_int)
    try:
        return datetime(int(year), int(month), int(day)).strftime("%Y-%m-%d")
    except ValueError:
        return None


def _normalize_textual_date(value: str) -> str | None:
    cleaned = _strip_ordinal_suffixes(value).replace(",", " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    for pattern in TEXTUAL_DATE_PATTERNS:
        match = pattern.fullmatch(cleaned)
        if not match:
            continue
        day = match.group("day")
        month = match.group("month")
        year = match.group("year")
        if not (day and month and year):
            continue
        iso = _normalize_date_components(year, month, day)
        if iso:
            return iso
    return None


def _find_textual_dates(content: str) -> List[tuple[str, str]]:
    results: List[tuple[str, str]] = []
    seen: set[tuple[str, int]] = set()
    for pattern in TEXTUAL_DATE_PATTERNS:
        for match in pattern.finditer(content):
            day = match.group("day")
            month = match.group("month")
            year = match.group("year")
            if not (day and month and year):
                continue
            iso = _normalize_date_components(year, month, day)
            if not iso:
                continue
            key = (iso, match.start())
            if key in seen:
                continue
            seen.add(key)
            results.append((iso, match.group(0).strip()))
    for match in SLASH_DATE_RE.finditer(content):
        iso = _normalize_numeric_date(match.group(0))
        if iso:
            key = (iso, match.start())
            if key in seen:
                continue
            seen.add(key)
            results.append((iso, match.group(0)))
    return results


class SchemaSynthesisService:
    """Generates schema candidates from structural analysis output."""

    def __init__(self, llm_client: JSONCompletionClient | None = None) -> None:
        self._llm_client = llm_client

    def propose_document_schemas(self, document: dict[str, Any]) -> List[Dict[str, Any]]:
        if self._llm_client:
            try:
                llm_proposals = self._generate_with_llm([document], mode="document")
                if llm_proposals:
                    return llm_proposals
            except (LLMClientError, LLMResponseFormatError, ValueError) as exc:
                logger.warning(
                    "Falling back to heuristic document schema synthesis",
                    error=str(exc),
                )
        return self._fallback_document(document)

    def propose_unified_schema(
        self,
        documents: list[dict[str, Any]],
        *,
        batch_context: dict[str, Any] | None = None,
    ) -> List[Dict[str, Any]]:
        if not documents:
            return []
        if self._llm_client:
            try:
                llm_proposals = self._generate_with_llm(
                    documents,
                    mode="unified",
                    batch_context=batch_context,
                )
                if llm_proposals:
                    return llm_proposals
            except (LLMClientError, LLMResponseFormatError, ValueError) as exc:
                logger.warning(
                    "Falling back to heuristic unified schema synthesis",
                    error=str(exc),
                )
        return self._fallback_unified(documents)

    def _generate_with_llm(
        self,
        documents: list[dict[str, Any]],
        mode: str,
        batch_context: dict[str, Any] | None = None,
    ) -> List[Dict[str, Any]]:
        summary = self._summarize_documents(documents)
        if not summary:
            return []

        if mode == "document":
            system_prompt = (
                "You are an expert data architect.\n\n"
                "Given one document summary as input, produce JSON schema proposals tailored to that document.\n\n"
                "## Input Structure\n\n"
                "Each summary contains:\n"
                "- blocks: Section excerpts with headings and content\n"
                "- tables: Table data with header, row_count, and preview rows\n"
                "- facts: Key-value pairs extracted from the document\n"
                "- statistics: Top tokens and entities\n"
                "- detections: Emails, phone numbers found\n\n"
                "## Pattern Recognition Guidelines\n\n"
                "1. **Tables with multiple rows (row_count > 1) should become arrays:**\n"
                "   - Use type \"array\" with \"items\" containing an object schema\n"
                "   - Name the array based on content (e.g., \"entries\", \"results\", \"participants\")\n"
                "   - Each column becomes a property in the items object\n\n"
                "2. **Group related fields into objects:**\n"
                "   - Date ranges (start_date + end_date) → single object with properties\n"
                "   - Address components → address object\n"
                "   - Contact info → contact object\n\n"
                "3. **Recognize document structure:**\n"
                "   - Header metadata (title, date, number) as top-level fields\n"
                "   - Repeating data (lists, tables) as arrays\n"
                "   - Footer info (signatures, references) as appropriate fields\n\n"
                "## Response Format\n\n"
                "Return exactly one JSON object with key \"schema_proposals\" (array).\n\n"
                "Each proposal has:\n"
                "- \"title\" (string)\n"
                "- \"confidence\" (number 0-1)\n"
                "- \"fields\" (array of field specs)\n\n"
                "Each field spec:\n"
                "- \"name\" (snake_case identifier)\n"
                "- \"title\" (human label)\n"
                "- \"type\" (string|integer|number|boolean|date|datetime|enum|object|array)\n"
                "- Optional: description, category, sample_value, nullable, required, format, unit, enum_values\n"
                "- For arrays: \"items\" with nested field spec\n"
                "- For objects: \"properties\" array of nested field specs\n\n"
                "## Constraints\n\n"
                "- Valid JSON only, no trailing commas\n"
                "- sample_value must match declared type\n"
                "- Use arrays for tables/lists, objects for grouped fields\n"
                "- Identifiers (IDs, numbers used as codes) should be strings\n\n"
                "Output only JSON:\n"
                "{\n"
                "  \"schema_proposals\": [\n"
                "    { \"title\": \"...\", \"confidence\": 0.0, \"fields\": [] }\n"
                "  ]\n"
                "}"
            )
            payload = {"documents": summary}
            response_key = "schema_proposals"
        else:
            system_prompt = (
                "You are an expert data architect.\n\n"
                "Analyze multiple document summaries and create unified schemas capturing common patterns.\n\n"
                "## Pattern Recognition Guidelines\n\n"
                "1. **Tables with multiple rows should become arrays**\n"
                "2. **Group related fields into objects** (date ranges, addresses, etc.)\n"
                "3. **Merge semantically identical fields** (e.g., \"vendor_name\" and \"supplier_name\")\n\n"
                "## Response Format\n\n"
                "Return exactly one JSON object with key \"unified_schemas\" (array).\n\n"
                "Each schema has: title, confidence, fields.\n"
                "Each field spec: name (snake_case), title, type, and optional properties.\n"
                "For arrays: include \"items\" with nested object schema.\n"
                "For objects: include \"properties\" array.\n\n"
                "Output only JSON:\n"
                "{\n"
                "  \"unified_schemas\": [\n"
                "    { \"title\": \"...\", \"confidence\": 0.0, \"fields\": [] }\n"
                "  ]\n"
                "}"
            )
            payload = {"documents": summary}
            if batch_context:
                payload["batch_context"] = batch_context
            response_key = "unified_schemas"

        response = self._llm_client.generate_json(
            system_prompt=system_prompt,
            user_prompt=json.dumps(payload, ensure_ascii=False),
        )

        # Handle both response keys for compatibility
        proposals = response.get(response_key) or response.get("schema_proposals")
        if not isinstance(proposals, list):
            raise ValueError(f"LLM response missing {response_key} array")

        normalized: List[Dict[str, Any]] = []
        for proposal in proposals:
            raw_fields = proposal.get("fields", [])
            normalized_fields: List[Dict[str, Any]] = []
            for field in raw_fields:
                if not isinstance(field, dict):
                    continue
                normalized_field = self._normalize_field(field)
                if normalized_field:
                    normalized_fields.append(normalized_field)
            if not normalized_fields:
                continue
            confidence_value = proposal.get("confidence", 0.6)
            try:
                confidence = max(0.0, min(1.0, float(confidence_value)))
            except (TypeError, ValueError):
                confidence = 0.6
            normalized.append(
                {
                    "title": str(proposal.get("title") or "Schema Proposal"),
                    "confidence": round(confidence, 2),
                    "fields": normalized_fields,
                }
            )
        return normalized

    def _fallback_document(self, document: dict[str, Any]) -> List[Dict[str, Any]]:
        fields = []
        fields.extend(self._build_fields(document.get("blocks") or []))
        fields.extend(self._build_fields_from_tables(document.get("tables") or []))
        fields.extend(self._build_fields_from_detections(document.get("detections") or {}))
        fields = self._deduplicate_fields(fields)
        if not fields:
            return []
        unique_categories = len({field.get("category") for field in fields if field.get("category")})
        confidence = min(0.9, 0.5 + 0.05 * len(fields) + 0.05 * unique_categories)
        return [
            {
                "title": document.get("title") or "Document Schema",
                "confidence": round(confidence, 2),
                "fields": fields,
            }
        ]

    def _fallback_unified(self, documents: list[dict[str, Any]]) -> List[Dict[str, Any]]:
        aggregate_fields: Dict[str, Dict[str, Any]] = {}
        for doc in documents:
            combined_fields = []
            combined_fields.extend(self._build_fields(doc.get("blocks") or []))
            combined_fields.extend(self._build_fields_from_tables(doc.get("tables") or []))
            combined_fields.extend(self._build_fields_from_detections(doc.get("detections") or {}))
            for field in combined_fields:
                existing = aggregate_fields.get(field["name"])
                if existing is None:
                    aggregate_fields[field["name"]] = field
                else:
                    aggregate_fields[field["name"]] = self._merge_field_metadata(existing, field)
        if not aggregate_fields:
            return []
        aggregate_list = list(aggregate_fields.values())
        confidence = min(0.85, 0.4 + 0.03 * len(aggregate_list))
        return [
            {
                "title": "Unified Schema",
                "confidence": round(confidence, 2),
                "fields": aggregate_list,
            }
        ]

    def _summarize_documents(self, documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
        summaries: list[dict[str, Any]] = []
        for doc in documents:
            blocks = doc.get("blocks") or []
            context = doc.get("context") or {}
            facts = context.get("facts", [])
            tables = doc.get("tables", [])
            statistics = doc.get("statistics") or {}
            detections = doc.get("detections") or {}
            artifacts = doc.get("artifacts") or context.get("artifacts") or {}
            agent_runs = doc.get("agent_runs") or context.get("agent_runs") or []

            summary_blocks: list[dict[str, Any]] = []
            for raw_block in blocks[:8]:
                if not isinstance(raw_block, dict):
                    continue
                content = raw_block.get("content") or ""
                summary_blocks.append(
                    {
                        "heading": raw_block.get("heading") or "Section",
                        "category": raw_block.get("category"),
                        "excerpt": content.strip()[:400],
                        "entities": raw_block.get("entities", []),
                        "hints": raw_block.get("hints", []),
                    }
                )

            summary_tables: list[dict[str, Any]] = []
            for table in tables[:5]:
                structured = table.get("structured_data") or {}
                rows = structured.get("rows", [])
                summary_tables.append(
                    {
                        "header": structured.get("header"),
                        "row_count": len(rows),
                        "preview": rows[:3],  # Show 3 rows for better pattern recognition
                        "page_number": table.get("page_number"),
                    }
                )

            summary_facts = facts[:10] if isinstance(facts, list) else []
            image_analyses = context.get("image_analyses", [])
            summary_images: list[dict[str, Any]] = []
            for image_entry in image_analyses[:5]:
                if not isinstance(image_entry, dict):
                    continue
                summary_images.append(
                    {
                        "summary": image_entry.get("summary"),
                        "data_points": image_entry.get("data_points", [])[:5],
                        "page_number": image_entry.get("page_number"),
                    }
                )

            summaries.append(
                {
                    "title": doc.get("title") or "Document",
                    "blocks": summary_blocks,
                    "tables": summary_tables,
                    "facts": summary_facts,
                    "image_summaries": summary_images,
                    "statistics": {
                        "top_tokens": statistics.get("top_tokens", [])[:10],
                        "entities": statistics.get("entities", [])[:10],
                    },
                    "detections": {
                        "emails": (detections.get("emails") or [])[:10],
                        "phone_numbers": (detections.get("phone_numbers") or [])[:10],
                    },
                    "artifacts": artifacts,
                    "agent_runs": agent_runs[:10],
                }
            )
        return summaries

    def _build_fields(self, blocks: list[dict[str, Any]]) -> List[Dict[str, Any]]:
        seen: Dict[str, Dict[str, Any]] = {}
        for block in blocks:
            for inline_field in self._extract_inline_fields(block):
                name = inline_field.get("name")
                if not name:
                    continue
                existing = seen.get(name)
                if existing is None:
                    seen[name] = inline_field
                else:
                    seen[name] = self._merge_field_metadata(existing, inline_field)

            for semantic_field in self._extract_semantic_fields(block):
                name = semantic_field.get("name")
                if not name:
                    continue
                existing = seen.get(name)
                if existing is None:
                    seen[name] = semantic_field
                else:
                    seen[name] = self._merge_field_metadata(existing, semantic_field)

            heading = block.get("heading") or "Section"
            slug = self._slugify(heading)
            if slug in seen:
                continue
            category = block.get("category")
            content = block.get("content") or ""
            snippet = content.strip().split("\n", 1)[0][:160]
            description_parts = [heading]
            if category:
                description_parts.append(f"[{category}]")
            if snippet:
                description_parts.append(snippet)
            description = " ".join(description_parts)
            sample_value = snippet.strip()
            hints = block.get("hints") or []
            field = {
                "name": slug,
                "type": "string",
                "title": heading,
                "category": category,
                "description": description,
                "sample_value": sample_value or None,
                "required": False,
                "nullable": False,
                "source_section": heading,
                "hints": hints,
            }
            self._enrich_field(field, hints, content=content)
            seen[slug] = field
        return list(seen.values())

    def _extract_inline_fields(self, block: dict[str, Any]) -> List[Dict[str, Any]]:
        content = block.get("content") or ""
        if not content:
            return []
        heading = block.get("heading") or "Section"
        category = block.get("category") or "metadata"
        block_hints = list(block.get("hints") or [])
        seen_slugs: set[str] = set()
        fields: List[Dict[str, Any]] = []

        for raw_line in content.splitlines():
            stripped_line = raw_line.strip()
            if not stripped_line or len(stripped_line) > 220:
                continue
            normalized = stripped_line.lstrip("•*-—– ").strip()
            if not normalized:
                continue
            match = KEY_VALUE_LINE_RE.match(normalized)
            if not match:
                continue
            key = match.group("key").strip()
            value = match.group("value").strip()
            if not key or not value:
                continue
            if len(key.split()) > 8:
                continue
            slug = self._slugify(key)
            if not slug or slug in seen_slugs:
                continue
            metadata = self._infer_value_metadata(value, field_name=slug)
            field = {
                "name": slug,
                "title": key,
                "type": metadata.get("type", "string"),
                "category": category,
                "description": f"Field extracted from section '{heading}'.",
                "sample_value": metadata.get("sample_value", value),
                "required": False,
                "nullable": True,
                "source_section": heading,
                "hints": block_hints + [{"type": "inline_key_value", "value": key}],
            }
            for meta_key in ("format", "unit", "regex"):
                if meta_key in metadata:
                    field[meta_key] = metadata[meta_key]
            self._enrich_field(field, field["hints"], content=value)
            fields.append(field)
            seen_slugs.add(slug)
        return fields

    def _extract_semantic_fields(self, block: dict[str, Any]) -> List[Dict[str, Any]]:
        content = block.get("content") or ""
        if not content:
            return []
        heading = block.get("heading") or "Section"
        category = block.get("category")
        hints = list(block.get("hints") or [])
        fields: List[Dict[str, Any]] = []
        added_names: set[str] = set()

        def add_field(raw_name: str, title: str, value: str, *, field_type: str = "string", fmt: str | None = None) -> None:
            slug = self._slugify(raw_name)
            if not slug or slug in added_names:
                return
            if not value:
                return
            field = {
                "name": slug,
                "title": title,
                "type": field_type,
                "category": category,
                "description": f"Field extracted from section '{heading}'.",
                "sample_value": value,
                "required": False,
                "nullable": True,
                "source_section": heading,
                "hints": hints + [{"type": "semantic_extraction", "value": raw_name}],
            }
            if fmt:
                field["format"] = fmt
            self._enrich_field(field, field["hints"], content=value)
            fields.append(field)
            added_names.add(slug)

        stripped = content.strip()
        if stripped:
            first_line = stripped.splitlines()[0].strip()
            if len(first_line.split()) >= 4 and len(first_line) <= 180:
                if heading.lower() == "document":
                    add_field("document title", "Document Title", first_line)
                else:
                    add_field(f"{heading} title", f"{heading} Title", first_line)

            headline_match = UPPERCASE_TITLE_RE.search(stripped)
            if headline_match:
                headline = headline_match.group(0).strip()
                add_field("event title", "Event Title", headline)

        seen_dates: set[str] = set()

        for match in TEXTUAL_DATE_RANGE_RE.findall(content):
            if isinstance(match, tuple):
                start_day, end_day, month_name, year = match
            else:
                continue
            start_iso = _normalize_date_components(year, month_name, start_day)
            end_iso = _normalize_date_components(year, month_name, end_day)
            if start_iso:
                seen_dates.add(start_iso)
                add_field(
                    "event start date",
                    "Event Start Date",
                    start_iso,
                    field_type="date",
                    fmt="iso-8601",
                )
            if end_iso:
                seen_dates.add(end_iso)
                add_field(
                    "event end date",
                    "Event End Date",
                    end_iso,
                    field_type="date",
                    fmt="iso-8601",
                )

        additional_idx = 0
        for date_entry in _find_textual_dates(content):
            iso_value, _raw_value = date_entry
            if iso_value in seen_dates:
                continue
            seen_dates.add(iso_value)
            suffix = "" if additional_idx == 0 else f" {additional_idx + 1}"
            add_field(
                f"event date{suffix}",
                f"Event Date{suffix}",
                iso_value,
                field_type="date",
                fmt="iso-8601",
            )
            additional_idx += 1

        doc_ref = DOCUMENT_REF_RE.search(content)
        if doc_ref:
            add_field("document reference", "Document Reference", doc_ref.group(0))

        return fields

    def _build_fields_from_tables(self, tables: list[dict[str, Any]]) -> List[Dict[str, Any]]:
        """Build array-of-objects fields from tables, preserving repeating data structure."""
        fields: List[Dict[str, Any]] = []
        seen_names: set[str] = set()

        for table_idx, table in enumerate(tables[:5]):
            structured = table.get("structured_data") or {}
            rows = structured.get("rows") or []
            if not rows:
                continue

            header = structured.get("header") or []
            table_title = table.get("title") or structured.get("title")

            # Determine column names from header or first row
            first_row = rows[0]
            if isinstance(first_row, dict):
                column_names = list(first_row.keys())
            elif header and len(header) == len(first_row):
                column_names = [str(h) for h in header]
            else:
                # Check if first row looks like headers (all strings, short)
                if (isinstance(first_row, (list, tuple)) and
                    all(isinstance(v, str) and len(str(v)) < 50 for v in first_row) and
                    len(rows) > 1):
                    column_names = [str(v) for v in first_row]
                    rows = rows[1:]  # Skip header row
                else:
                    column_names = [f"column_{i}" for i in range(len(first_row))]

            # Build column property definitions
            column_properties: List[Dict[str, Any]] = []
            for col_idx, col_name in enumerate(column_names):
                col_title = str(col_name).strip()
                if not col_title:
                    continue
                col_slug = self._slugify(col_title)
                if not col_slug:
                    col_slug = f"column_{col_idx}"

                # Get sample value from first data row
                sample_value = None
                if rows:
                    sample_row = rows[0]
                    if isinstance(sample_row, dict):
                        sample_value = sample_row.get(col_name)
                    elif isinstance(sample_row, (list, tuple)) and col_idx < len(sample_row):
                        sample_value = sample_row[col_idx]

                field_metadata = self._infer_value_metadata(sample_value, field_name=col_slug)

                col_prop: Dict[str, Any] = {
                    "name": col_slug,
                    "title": col_title,
                    "type": field_metadata.get("type", "string"),
                }
                if "format" in field_metadata:
                    col_prop["format"] = field_metadata["format"]
                column_properties.append(col_prop)

            if not column_properties:
                continue

            # Generate semantic table name from title or headers
            if table_title:
                table_name = self._slugify(table_title)
            else:
                # Try to infer name from column headers
                col_names_lower = [c["name"].lower() for c in column_properties]
                if any("driver" in n or "participant" in n for n in col_names_lower):
                    table_name = "entries"
                elif any("position" in n or "pos" in n or "rank" in n for n in col_names_lower):
                    table_name = "results"
                elif any("time" in n or "lap" in n for n in col_names_lower):
                    table_name = "timing"
                else:
                    table_name = f"table_{table_idx + 1}"

            # Ensure unique name
            base_name = table_name
            counter = 1
            while table_name in seen_names:
                table_name = f"{base_name}_{counter}"
                counter += 1
            seen_names.add(table_name)

            # Convert rows to sample data
            sample_rows: List[Dict[str, Any]] = []
            for row in rows[:5]:
                row_dict: Dict[str, Any] = {}
                if isinstance(row, dict):
                    for col in column_properties:
                        row_dict[col["name"]] = row.get(col["title"]) or row.get(col["name"])
                elif isinstance(row, (list, tuple)):
                    for idx, col in enumerate(column_properties):
                        if idx < len(row):
                            row_dict[col["name"]] = row[idx]
                if row_dict:
                    sample_rows.append(row_dict)

            # Create array field with nested object structure
            array_field: Dict[str, Any] = {
                "name": table_name,
                "title": table_title or table_name.replace("_", " ").title(),
                "type": "array",
                "category": "table",
                "description": f"Table with {len(rows)} rows",
                "required": True,
                "nullable": False,
                "items": {
                    "name": f"{table_name}_entry",
                    "type": "object",
                    "title": f"{table_title or table_name.replace('_', ' ').title()} Entry",
                    "properties": column_properties,
                },
                "sample_value": sample_rows,
                "row_count": len(rows),
                "hints": [
                    {"type": "source", "value": "table"},
                    {"type": "row_count", "value": len(rows)},
                ],
            }
            fields.append(array_field)

        return fields

    def _build_fields_from_detections(self, detections: dict[str, Any]) -> List[Dict[str, Any]]:
        if not isinstance(detections, dict):
            return []
        fields: List[Dict[str, Any]] = []
        emails = detections.get("emails") or []
        if emails:
            field = {
                "name": "contact_email",
                "type": "string",
                "title": "Contact Email",
                "category": "detection",
                "description": "Email addresses detected within the document.",
                "sample_value": emails[0],
                "required": False,
                "nullable": True,
                "format": "email",
                "hints": [{"type": "email_detection", "value": emails[0]}],
            }
            self._enrich_field(field, field["hints"])
            field["enum_values"] = list(dict.fromkeys(emails[:10]))
            fields.append(field)

        phones = detections.get("phone_numbers") or []
        if phones:
            field = {
                "name": "contact_phone",
                "type": "string",
                "title": "Contact Phone",
                "category": "detection",
                "description": "Phone numbers detected within the document.",
                "sample_value": phones[0],
                "required": False,
                "nullable": True,
                "hints": [{"type": "phone_detection", "value": phones[0]}],
                "regex": PHONE_RE.pattern,
            }
            self._enrich_field(field, field["hints"])
            field["enum_values"] = list(dict.fromkeys(phones[:10]))
            fields.append(field)

        return fields

    def _enrich_field(
        self,
        field: Dict[str, Any],
        hints: List[Dict[str, Any]] | None,
        *,
        content: Optional[str] = None,
    ) -> None:
        hints = hints or []
        metadata = self._infer_value_metadata(
            field.get("sample_value"),
            field_name=field.get("name"),
        )
        if metadata:
            if "type" in metadata and field.get("type") == "string":
                field["type"] = metadata["type"]
            for key in ("format", "unit", "regex", "sample_value"):
                value = metadata.get(key)
                if value is not None:
                    field[key] = value

        title = (field.get("title") or "").lower()
        name = (field.get("name") or "").lower()
        if "email" in title or "email" in name:
            field["format"] = "email"
        if "url" in title or "uri" in title or "website" in title:
            field["format"] = field.get("format") or "uri"
        if any(token in title for token in ("date", "deadline", "due")):
            field["type"] = "date"
            field["format"] = field.get("format") or "iso-8601"
        if any(token in title for token in ("time", "timestamp")):
            field["type"] = "datetime"
            field["format"] = field.get("format") or "iso-8601"
        if name.endswith("id") or title.endswith("id"):
            field["required"] = True

        if content:
            if DATE_RE.search(content):
                field["type"] = "date"
                field["format"] = field.get("format") or "iso-8601"
            elif DATETIME_RE.search(content):
                field["type"] = "datetime"
                field["format"] = field.get("format") or "iso-8601"
            elif EMAIL_RE.search(content):
                field["format"] = "email"

        currency_hint = None
        for hint in hints:
            hint_type = (hint.get("type") or "").lower()
            value = hint.get("value")
            overrides = PATTERN_HINT_OVERRIDES.get(hint_type)
            if overrides:
                for key, hint_value in overrides.items():
                    field[key] = hint_value
                if hint_type == "iban":
                    normalized = validate_iban(value)
                    if normalized:
                        field["sample_value"] = normalized
                continue
            if hint_type == "currency":
                currency_hint = normalize_currency(str(value))

        if currency_hint:
            field["unit"] = currency_hint
            if field.get("type") == "string":
                field["type"] = "number"
                field["nullable"] = False

    def _apply_identifier_override(
        self,
        metadata: Dict[str, Any],
        field_name: str | None,
        original_value: Any,
    ) -> None:
        """Force numeric fields to string if the field name suggests an identifier.

        Fields like 'driver_number', 'room_no', 'zip_code' should remain strings
        even when their values are numeric, because you don't do math on identifiers.
        """
        if not field_name:
            return
        if metadata.get("type") not in ("integer", "number"):
            return

        name_lower = field_name.lower()
        # Check if any identifier keyword appears in the field name
        # Use word boundary logic: "driver_number" matches, "enumerate" doesn't match "num"
        name_parts = set(name_lower.replace("-", "_").split("_"))
        if name_parts & IDENTIFIER_KEYWORDS:
            metadata["type"] = "string"
            metadata["sample_value"] = str(original_value)
            logger.debug(
                "Semantic override: numeric to string for identifier field",
                field=field_name,
                original_type=metadata.get("type"),
            )

    def _infer_value_metadata(
        self,
        value: Any,
        *,
        field_name: str | None = None,
    ) -> Dict[str, Any]:
        metadata: Dict[str, Any] = {}
        if value is None:
            return metadata
        if isinstance(value, bool):
            metadata["type"] = "boolean"
            metadata["sample_value"] = value
            return metadata
        if isinstance(value, (int, float)):
            metadata["type"] = "integer" if isinstance(value, int) else "number"
            metadata["sample_value"] = value
            # Apply semantic override for identifier fields
            self._apply_identifier_override(metadata, field_name, value)
            return metadata
        if isinstance(value, list):
            metadata["type"] = "array"
            metadata["sample_value"] = value[:3]
            return metadata
        if isinstance(value, dict):
            metadata["type"] = "object"
            metadata["sample_value"] = value
            return metadata
        if not isinstance(value, str):
            return metadata

        stripped = value.strip()
        if not stripped:
            return metadata

        lower = stripped.lower()
        if lower in {"true", "false"}:
            metadata["type"] = "boolean"
            metadata["sample_value"] = lower == "true"
            return metadata
        if INTEGER_RE.match(stripped):
            metadata["type"] = "integer"
            metadata["sample_value"] = int(stripped)
            # Apply semantic override for identifier fields
            self._apply_identifier_override(metadata, field_name, stripped)
            return metadata
        if NUMBER_RE.match(stripped):
            metadata["type"] = "number"
            metadata["sample_value"] = float(stripped)
            # Apply semantic override for identifier fields
            self._apply_identifier_override(metadata, field_name, stripped)
            return metadata
        if DATE_RE.fullmatch(stripped):
            metadata["type"] = "date"
            metadata["format"] = "iso-8601"
            metadata["sample_value"] = stripped
            return metadata
        if DATETIME_RE.fullmatch(stripped):
            metadata["type"] = "datetime"
            metadata["format"] = "iso-8601"
            metadata["sample_value"] = stripped
            return metadata
        normalized_numeric_date = _normalize_numeric_date(stripped)
        if normalized_numeric_date:
            metadata["type"] = "date"
            metadata["format"] = "iso-8601"
            metadata["sample_value"] = normalized_numeric_date
            return metadata
        normalized_textual_date = _normalize_textual_date(stripped)
        if normalized_textual_date:
            metadata["type"] = "date"
            metadata["format"] = "iso-8601"
            metadata["sample_value"] = normalized_textual_date
            return metadata
        if EMAIL_RE.search(stripped):
            metadata["type"] = "string"
            metadata["format"] = "email"
            metadata["sample_value"] = stripped
            return metadata
        if URL_RE.search(stripped):
            metadata["type"] = "string"
            metadata["format"] = "uri"
            metadata["sample_value"] = stripped
            return metadata

        currency_match = CURRENCY_RE.match(stripped)
        if currency_match:
            unit_hint = normalize_currency(currency_match.group("currency"))
            amount = currency_match.group("amount").replace(",", "")
            try:
                number = float(amount)
            except ValueError:
                number = None
            metadata["type"] = "number"
            metadata["sample_value"] = number if number is not None else stripped
            if unit_hint:
                metadata["unit"] = unit_hint
            return metadata

        metadata["sample_value"] = stripped
        return metadata

    def _deduplicate_fields(self, fields: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        merged: Dict[str, Dict[str, Any]] = {}
        for field in fields:
            name = field.get("name")
            if not name:
                continue
            existing = merged.get(name)
            if existing is None:
                merged[name] = field
            else:
                merged[name] = self._merge_field_metadata(existing, field)
        return list(merged.values())

    def _merge_field_metadata(self, base: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, Any]:
        result = dict(base)
        if result.get("type") == "string" and incoming.get("type") not in (None, "string"):
            result["type"] = incoming["type"]
        for key in ("format", "unit", "regex", "description"):
            if not result.get(key) and incoming.get(key):
                result[key] = incoming[key]
        if not result.get("source_section") and incoming.get("source_section"):
            result["source_section"] = incoming["source_section"]
        if incoming.get("required"):
            result["required"] = True
        if incoming.get("nullable") is False:
            result["nullable"] = False
        if incoming.get("sample_value") and not result.get("sample_value"):
            result["sample_value"] = incoming["sample_value"]
        hints = list(result.get("hints") or [])
        for hint in incoming.get("hints") or []:
            if hint not in hints:
                hints.append(hint)
        if hints:
            result["hints"] = hints
        if incoming.get("enum_values"):
            existing_enum = list(result.get("enum_values") or [])
            for value in incoming["enum_values"]:
                if value not in existing_enum:
                    existing_enum.append(value)
            if existing_enum:
                result["enum_values"] = existing_enum
        return result

    def _normalize_field(self, raw: Dict[str, Any]) -> Dict[str, Any] | None:
        base_name = str(raw.get("name") or raw.get("title") or "").strip()
        slug = self._slugify(base_name) if base_name else None
        if not slug:
            return None

        field_type = str(raw.get("type") or "string").lower()
        normalized: Dict[str, Any] = {
            "name": slug,
            "title": raw.get("title") or raw.get("name") or slug.replace("_", " ").title(),
            "type": field_type,
            "category": raw.get("category"),
            "description": raw.get("description"),
        }

        if "sample_value" in raw:
            normalized["sample_value"] = raw["sample_value"]

        for key in ["nullable", "required"]:
            if key in raw:
                value = raw[key]
                if isinstance(value, bool):
                    normalized[key] = value

        for key in ["format", "unit", "source_section"]:
            if key in raw and raw[key] is not None:
                normalized[key] = raw[key]

        # Validate regex against sample_value before including it
        if "regex" in raw and raw["regex"] is not None:
            validated_regex = self._validate_regex(
                raw["regex"],
                normalized.get("sample_value"),
                field_name=slug,
            )
            if validated_regex:
                normalized["regex"] = validated_regex

        if "enum_values" in raw:
            enum_values = raw["enum_values"]
            if isinstance(enum_values, list):
                normalized["enum_values"] = enum_values

        # Handle nested array/item schemas
        if field_type == "array" and isinstance(raw.get("items"), dict):
            nested = self._normalize_field(raw["items"])
            if nested:
                normalized["items"] = nested

        if field_type == "object" and isinstance(raw.get("properties"), list):
            nested_props: List[Dict[str, Any]] = []
            for prop in raw["properties"]:
                if isinstance(prop, dict):
                    normalized_prop = self._normalize_field(prop)
                    if normalized_prop:
                        nested_props.append(normalized_prop)
            if nested_props:
                normalized["properties"] = nested_props

        return normalized

    def _validate_regex(
        self,
        pattern: str,
        sample_value: Any,
        *,
        field_name: str | None = None,
    ) -> str | None:
        """Validate a regex pattern against a sample value.

        Returns the pattern if valid, None if invalid or doesn't match.
        This prevents runtime extraction failures by catching bad patterns early.
        """
        if not pattern or not isinstance(pattern, str):
            return None

        # Try to compile the regex
        try:
            compiled = re.compile(pattern)
        except re.error as exc:
            logger.warning(
                "Invalid regex pattern discarded",
                field=field_name,
                pattern=pattern,
                error=str(exc),
            )
            return None

        # If no sample value, we can't validate - keep the regex but log
        if sample_value is None:
            logger.debug(
                "Regex kept without validation (no sample value)",
                field=field_name,
                pattern=pattern,
            )
            return pattern

        # Test against sample value
        sample_str = str(sample_value)
        if compiled.search(sample_str):
            return pattern

        # Regex doesn't match the sample it was derived from
        logger.warning(
            "Regex discarded - does not match sample value",
            field=field_name,
            pattern=pattern,
            sample_value=sample_str[:100],  # Truncate for logging
        )
        return None

    def _slugify(self, heading: str) -> str:
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", heading.strip().lower())
        slug = slug.strip("_")
        return slug or "section"
