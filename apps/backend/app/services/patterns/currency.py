from __future__ import annotations

from typing import Optional

KNOWN_CURRENCY_MAP = {
    "$": "USD",
    "€": "EUR",
    "£": "GBP",
    "¥": "JPY",
    "C$": "CAD",
    "A$": "AUD",
}


def normalize_currency(token: str | None) -> Optional[str]:
    if not token:
        return None
    trimmed = token.strip().upper()
    if trimmed in KNOWN_CURRENCY_MAP:
        return KNOWN_CURRENCY_MAP[trimmed]
    if len(trimmed) == 3 and trimmed.isalpha():
        return trimmed
    return None
