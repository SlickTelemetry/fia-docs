from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Tuple

import structlog

logger = structlog.get_logger(__name__)


class SimpleVectorStore:
    """Very lightweight token-overlap index persisted on disk.

    This is a placeholder implementation until a proper vector database is
    introduced. It tokenises text, stores frequency counters, and uses
    overlap-based scoring to serve similarity queries.
    """

    def __init__(self, base_directory: Path) -> None:
        self._base_directory = base_directory
        self._base_directory.mkdir(parents=True, exist_ok=True)
        self._index: Dict[str, List[Dict[str, Any]]] = {}
        self._load_existing()

    def index_document(
        self,
        document_id: str,
        entries: List[Dict[str, Any]],
        *,
        metadata: Dict[str, Any] | None = None,
    ) -> None:
        if not entries:
            return
        serialisable_entries: List[Dict[str, Any]] = []
        for entry in entries:
            text = (entry.get("text") or "").strip()
            if not text:
                continue
            tokens = self._tokenize(text)
            serialisable_entries.append(
                {
                    "text": text,
                    "tokens": self._counter_to_list(tokens),
                    "metadata": entry.get("metadata") or {},
                }
            )
        if not serialisable_entries:
            return
        if metadata:
            for entry in serialisable_entries:
                entry.setdefault("metadata", {}).update(metadata)

        self._index[document_id] = serialisable_entries
        self._persist(document_id, serialisable_entries)

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        query_tokens = self._tokenize(query or "")
        if not query_tokens or not self._index:
            return []

        scored_results: List[Tuple[float, Dict[str, Any]]] = []
        for document_id, entries in self._index.items():
            for entry in entries:
                entry_tokens = Counter(dict(entry.get("tokens") or []))
                score = self._similarity_score(query_tokens, entry_tokens)
                if score <= 0.0:
                    continue
                scored_results.append(
                    (
                        score,
                        {
                            "document_id": document_id,
                            "text": entry.get("text"),
                            "metadata": entry.get("metadata", {}),
                            "score": round(score, 4),
                        },
                    )
                )
        scored_results.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in scored_results[:top_k]]

    def _load_existing(self) -> None:
        for path in self._base_directory.glob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    document_id = path.stem
                    self._index[document_id] = data
            except json.JSONDecodeError:
                logger.warning("Failed to load vector index file", path=str(path))

    def _persist(self, document_id: str, entries: List[Dict[str, Any]]) -> None:
        path = self._base_directory / f"{document_id}.json"
        try:
            path.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as exc:
            logger.warning(
                "Failed to persist vector index",
                document_id=document_id,
                error=str(exc),
            )

    def _tokenize(self, text: str) -> Counter:
        tokens = [token for token in text.lower().split() if token]
        return Counter(tokens)

    def _counter_to_list(self, counter: Counter) -> List[Tuple[str, int]]:
        return [(token, count) for token, count in counter.items()]

    def _similarity_score(self, query: Counter, entry: Counter) -> float:
        if not query or not entry:
            return 0.0
        intersection = sum(min(query[token], entry[token]) for token in query.keys() & entry.keys())
        normaliser = sum(query.values())
        if normaliser == 0:
            return 0.0
        return intersection / normaliser
