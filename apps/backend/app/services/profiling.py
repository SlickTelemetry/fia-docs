from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, List, Sequence


@dataclass
class SectionBlock:
    heading: str
    level: int
    content: str
    category: str | None = None


class ProfilingService:
    """Derives document structure and semantic section labels."""

    _category_keywords = {
        "summary": ("summary", "overview", "introduction", "executive"),
        "requirements": ("requirement", "criteria", "specification"),
        "timeline": ("timeline", "schedule", "milestone"),
        "financials": ("financial", "budget", "cost"),
        "conclusion": ("conclusion", "next steps", "recommendation"),
    }

    def __init__(self, llm_client: Any | None = None) -> None:
        self._llm_client = llm_client
        self._heading_pattern = re.compile(
            r"^(?P<hashes>#{1,6})\s*(?P<title>.+)"
            r"|^(?P<number>(\d+(\.\d+)*))\s+(?P<numbered_title>[A-Z].+)"
            r"|^(?P<bold>[A-Z][A-Z0-9\s/&-]{3,})$"
        )

    def detect_sections(self, text: str) -> List[SectionBlock]:
        lines = text.splitlines()
        blocks: List[SectionBlock] = []
        current_heading = "Document"
        current_level = 1
        buffer: list[str] = []

        def finalize() -> None:
            content = "\n".join(buffer).strip()
            buffer.clear()
            if not content and blocks:
                return
            category = self._categorize(current_heading, content)
            blocks.append(
                SectionBlock(
                    heading=current_heading.strip(),
                    level=current_level,
                    content=content,
                    category=category,
                )
            )

        for raw_line in lines:
            line = raw_line.rstrip()
            match = self._heading_pattern.match(line)
            if match:
                if buffer:
                    finalize()
                heading, level = self._normalize_heading(match)
                current_heading = heading
                current_level = level
                continue
            buffer.append(line)

        if buffer or not blocks:
            finalize()

        return blocks

    def _normalize_heading(self, match: re.Match[str]) -> tuple[str, int]:
        if match.group("hashes"):
            level = len(match.group("hashes"))
            return match.group("title").strip(), level
        if match.group("number"):
            number = match.group("number")
            depth = number.count(".") + 1
            title = match.group("numbered_title") or ""
            heading = f"{number} {title}".strip()
            return heading, depth
        bold = match.group("bold") or ""
        return bold.title(), 1

    def _categorize(self, heading: str, content: str) -> str | None:
        tokens: Sequence[str] = (heading or "").lower().split()
        joined = " ".join(tokens)
        for category, keywords in self._category_keywords.items():
            if any(keyword in joined for keyword in keywords):
                return category
        if len(content) < 80:
            return None
        content_lower = content.lower()
        for category, keywords in self._category_keywords.items():
            if any(keyword in content_lower for keyword in keywords):
                return category
        return None
