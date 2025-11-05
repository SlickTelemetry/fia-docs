from __future__ import annotations

import re
from typing import Dict, List

# Basic domain-specific patterns; can be expanded with ML in the future
PATTERNS: Dict[str, re.Pattern[str]] = {
    "iban": re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{1,30}\b", re.IGNORECASE),
    "swift": re.compile(r"\b[A-Z0-9]{8}(?:[A-Z0-9]{3})?\b", re.IGNORECASE),
    "vin": re.compile(r"\b[ABCDEFGHJKLMNPRSTUVWXYZ0-9]{17}\b", re.IGNORECASE),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "ein": re.compile(r"\b\d{2}-\d{7}\b"),
    "currency": re.compile(r"\b(?:USD|EUR|GBP|JPY|CAD|AUD|CHF|CNY|INR)\b"),
}


def infer_hints(text: str | None, limit: int = 10) -> List[dict[str, str]]:
    if not text:
        return []
    hints: List[dict[str, str]] = []
    for label, pattern in PATTERNS.items():
        for match in pattern.findall(text):
            hints.append({"type": label, "value": match})
            if len(hints) >= limit:
                return hints
    return hints
