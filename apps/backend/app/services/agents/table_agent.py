from __future__ import annotations

import re
from html import unescape
from typing import Any, Dict, List, Optional

CELL_PATTERN = re.compile(r"<t[hd][^>]*>(.*?)</t[hd]>", re.IGNORECASE | re.DOTALL)
ROW_PATTERN = re.compile(r"<tr[^>]*>(.*?)</tr>", re.IGNORECASE | re.DOTALL)
HEADER_BLOCK_PATTERN = re.compile(r"<thead[^>]*>(.*?)</thead>", re.IGNORECASE | re.DOTALL)
HEADER_CELL_PATTERN = re.compile(r"<th[^>]*>(.*?)</th>", re.IGNORECASE | re.DOTALL)
TAG_PATTERN = re.compile(r"<[^>]+>")
WHITESPACE_PATTERN = re.compile(r"\s+")


def parse_table_html(html: str | None) -> Optional[Dict[str, Any]]:
    """Convert a table HTML snippet into a structured representation.

    The result includes an optional header row (when `<th>` cells are present) and
    data rows rendered either as dictionaries (when headers exist) or as simple lists.
    """

    if not html:
        return None

    header: Optional[List[str]] = _extract_header_from_thead(html)
    structured_rows: List[Any] = []
    buffered_header_rows: List[List[str]] = []

    for row_html in ROW_PATTERN.findall(html):
        raw_cells = CELL_PATTERN.findall(row_html)
        cells: List[str] = []
        for cell in raw_cells:
            text = _clean_cell(cell)
            if text:
                cells.append(text)
        if not cells:
            continue

        if _row_contains_header_cells(row_html):
            buffered_header_rows.append(cells)
            continue

        if header is None and buffered_header_rows:
            header = _build_header_from_rows(buffered_header_rows)
            buffered_header_rows = []

        if header:
            normalized_cells = _normalize_row_length(cells, len(header))
            structured_rows.append(dict(zip(header, normalized_cells)))
        else:
            structured_rows.append(cells)

    if header is None and buffered_header_rows:
        header = _build_header_from_rows(buffered_header_rows)

    if not structured_rows and header:
        return {"header": header, "rows": []}

    result: Dict[str, Any] = {"rows": structured_rows}
    if header:
        result["header"] = header
    return result


def _clean_cell(cell_html: str) -> str:
    text = TAG_PATTERN.sub(" ", cell_html)
    text = unescape(text)
    text = text.replace("\xa0", " ")
    text = WHITESPACE_PATTERN.sub(" ", text)
    return text.strip()


def _extract_header_from_thead(html: str) -> Optional[List[str]]:
    header_rows: List[List[str]] = []
    for block in HEADER_BLOCK_PATTERN.findall(html):
        cells = [
            _clean_cell(cell)
            for cell in HEADER_CELL_PATTERN.findall(block)
            if _clean_cell(cell)
        ]
        if cells:
            header_rows.append(cells)
    if not header_rows:
        return None
    return _build_header_from_rows(header_rows)


def _build_header_from_rows(rows: List[List[str]]) -> List[str]:
    if not rows:
        return []
    max_len = max(len(row) for row in rows)
    normalized_rows = [
        row + [""] * (max_len - len(row)) for row in rows
    ]
    merged: List[str] = []
    for idx in range(max_len):
        parts = [row[idx] for row in normalized_rows if row[idx]]
        if parts:
            merged.append(_dedupe_join(parts))
        else:
            merged.append(f"column_{idx + 1}")
    return _ensure_unique_labels(merged)


def _row_contains_header_cells(row_html: str) -> bool:
    return bool(re.search(r"<th", row_html, re.IGNORECASE))


def _normalize_row_length(cells: List[str], expected: int) -> List[str]:
    if len(cells) == expected:
        return cells
    if len(cells) > expected:
        return cells[:expected]
    return cells + [""] * (expected - len(cells))


def _dedupe_join(parts: List[str]) -> str:
    seen: set[str] = set()
    ordered: List[str] = []
    for part in parts:
        key = part.lower()
        if key in seen:
            continue
        seen.add(key)
        ordered.append(part)
    return " ".join(ordered).strip()


def _ensure_unique_labels(labels: List[str]) -> List[str]:
    result: List[str] = []
    seen: Dict[str, int] = {}
    for idx, label in enumerate(labels):
        cleaned = re.sub(r"\s+", " ", label).strip() or f"column_{idx + 1}"
        base_key = cleaned.lower()
        counter = seen.get(base_key, 0)
        if counter:
            candidate = f"{cleaned} {counter + 1}"
        else:
            candidate = cleaned
        while candidate.lower() in seen:
            counter += 1
            candidate = f"{cleaned} {counter + 1}"
        seen[base_key] = counter + 1
        seen[candidate.lower()] = 1
        result.append(candidate)
    return result
