from __future__ import annotations

from typing import Any, Dict, List


def build_document_facts(structure: Dict[str, Any], max_facts: int = 50) -> List[Dict[str, Any]]:
    facts: List[Dict[str, Any]] = []

    blocks = structure.get("blocks", [])
    for block in blocks:
        content = (block.get("content") or "").strip()
        if not content:
            continue
        snippet = content[:250]
        facts.append(
            {
                "type": "block",
                "heading": block.get("heading"),
                "category": block.get("category"),
                "snippet": snippet,
                "top_tokens": block.get("top_tokens", []),
                "entities": block.get("entities", []),
                "hints": block.get("hints", []),
                "score": max(1, 6 - int(block.get("level", 1))),
            }
        )

    for table in structure.get("tables", []):
        structured = table.get("structured_data") or {}
        header = structured.get("header")
        rows = structured.get("rows", [])
        preview = rows[0] if rows else None
        facts.append(
            {
                "type": "table",
                "element_id": table.get("element_id"),
                "page_number": table.get("page_number"),
                "header": header,
                "preview": preview,
                "score": 3,
            }
        )

    for image in structure.get("images", []):
        analysis = image.get("vision_analysis") or {}
        fact = {
            "type": "image",
            "element_id": image.get("element_id"),
            "page_number": image.get("page_number"),
            "hint": "Image artifact captured for potential vision analysis.",
            "score": 2,
        }
        summary = analysis.get("summary")
        if summary:
            fact["summary"] = summary
            fact["score"] = max(fact["score"], 3)
        data_points = analysis.get("data_points")
        if isinstance(data_points, list) and data_points:
            fact["data_points"] = data_points[:5]
        facts.append(fact)

    facts.sort(key=lambda item: item.get("score", 1), reverse=True)
    return facts[:max_facts]


def build_batch_summary(structures: List[Dict[str, Any]], top_n: int = 20) -> Dict[str, Any]:
    combined_tokens: Dict[str, int] = {}
    entity_counts: Dict[str, int] = {}

    for structure in structures:
        stats = structure.get("statistics", {})
        for token_entry in stats.get("top_tokens", []):
            token = token_entry.get("token")
            count = token_entry.get("count", 0)
            if not token:
                continue
            combined_tokens[token] = combined_tokens.get(token, 0) + count
        for entity_entry in stats.get("entities", []):
            label = entity_entry.get("label")
            if not label:
                continue
            entity_counts[label] = entity_counts.get(label, 0) + 1

    top_tokens = sorted(combined_tokens.items(), key=lambda item: item[1], reverse=True)[:top_n]
    top_entities = sorted(entity_counts.items(), key=lambda item: item[1], reverse=True)[:10]

    return {
        "top_tokens": [
            {"token": token, "count": count} for token, count in top_tokens
        ],
        "entity_distribution": [
            {"label": label, "count": count} for label, count in top_entities
        ],
    }
