from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NiceGUIIntervals:
    documents: float = 4.0
    schemas: float = 10.0
    extraction: float = 12.0
    server_docs: float = 6.0


INTERVALS = NiceGUIIntervals()
PROGRESS_EVENT_LIMIT = 40
MAX_UPLOAD_HISTORY = 50
