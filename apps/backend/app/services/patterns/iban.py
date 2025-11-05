from __future__ import annotations

import string
from typing import Optional

# IBAN validation adapted from ISO 13616 guidelines
ALPHABET = {letter: str(index) for index, letter in enumerate(string.ascii_uppercase, start=10)}


def validate_iban(value: str | None) -> Optional[str]:
    if not value:
        return None
    iban = "".join(ch for ch in value.upper() if ch.isalnum())
    if len(iban) < 15 or len(iban) > 34:
        return None
    rearranged = iban[4:] + iban[:4]
    converted = "".join(ALPHABET.get(ch, ch) for ch in rearranged)
    if not converted.isdigit():
        return None
    if int(converted) % 97 != 1:
        return None
    return iban
