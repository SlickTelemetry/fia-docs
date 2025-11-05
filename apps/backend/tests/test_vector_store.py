from __future__ import annotations

from pathlib import Path

from app.services.vector_store import SimpleVectorStore


def test_vector_store_search_returns_ranked_results(tmp_path: Path):
    store = SimpleVectorStore(tmp_path)
    store.index_document(
        "doc-1",
        entries=[
            {"text": "Project Helios launch timeline", "metadata": {"type": "block"}},
            {"text": "Financial summary includes USD 1200.50 revenue", "metadata": {"type": "block"}},
        ],
    )

    results = store.search("Helios revenue", top_k=3)
    assert results
    top = results[0]
    assert top["document_id"] == "doc-1"
    assert "Helios" in top["text"]
