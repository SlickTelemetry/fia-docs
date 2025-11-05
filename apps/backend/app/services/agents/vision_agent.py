from __future__ import annotations

import base64
from typing import Any, Dict, Optional

from ..llm import JSONCompletionClient

VISION_SYSTEM_PROMPT = (
    "You are a document vision analyst. Given an image from a document, "
    "describe its contents succinctly and extract any structured data (e.g., "
    "axis labels, legends, table-like values). Return JSON with keys: "
    "'summary' (string) and optional 'data_points' (array of strings)."
)


def summarize_image(
    *,
    client: Optional[JSONCompletionClient],
    image_base64: str | None,
    image_mime_type: str | None,
) -> Optional[Dict[str, Any]]:
    if client is None or not image_base64:
        return None

    try:
        image_bytes = base64.b64decode(image_base64)
    except Exception:  # noqa: BLE001
        return None

    payload = base64.b64encode(image_bytes).decode("ascii")
    message = {
        "role": "user",
        "content": [
            {
                "type": "input_text",
                "text": "Analyze the attached document artifact and respond per instructions.",
            },
            {
                "type": "input_image",
                "image": payload,
                "mime_type": image_mime_type or "image/png",
            },
        ],
    }

    response = client.generate_json(
        system_prompt=VISION_SYSTEM_PROMPT,
        messages=[message],
    )
    summary = response.get("summary")
    if summary is None:
        return None
    result: Dict[str, Any] = {"summary": summary}
    data_points = response.get("data_points")
    if isinstance(data_points, list):
        result["data_points"] = data_points[:10]
    return result
