from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Protocol

import httpx
from structlog import get_logger

logger = get_logger(__name__)


class LLMClientError(RuntimeError):
    """Raised when the language model client encounters an API error."""


class LLMResponseFormatError(LLMClientError):
    """Raised when the language model does not return JSON as expected."""


class JSONCompletionClient(Protocol):
    """Protocol for clients capable of returning structured JSON completions."""

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: Optional[str] = None,
        *,
        messages: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        ...


@dataclass
class OpenLMConfig:
    base_url: str
    model: str
    api_key: str | None = None
    timeout_seconds: float = 45.0
    max_output_tokens: int = 800  # can be overridden via settings
    context_window: int = 4096    # model context length


class OpenLMClient(JSONCompletionClient):
    """Thin HTTP client for interacting with a local OpenLM deployment."""

    def __init__(self, config: OpenLMConfig) -> None:
        self._config = config

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: Optional[str] = None,
        *,
        messages: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Request a structured JSON completion from OpenLM.

        Parameters
        ----------
        system_prompt:
            High-level set of instructions for the model.
        user_prompt:
            Task-specific payload. Should already be formatted as a JSON string
            describing the task context so the model can echo structured data.
        messages:
            Optional pre-constructed chat messages (used for multimodal calls).
        """
        url = f"{self._config.base_url.rstrip('/')}/v1/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self._config.api_key:
            headers["Authorization"] = f"Bearer {self._config.api_key}"

        if messages is not None:
            chat_messages: List[Dict[str, Any]] = [
                {"role": "system", "content": system_prompt},
                *messages,
            ]
        else:
            chat_messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt or ""},
            ]

        prompt_budget = max(
            512,
            self._config.context_window - self._config.max_output_tokens - 256,  # leave buffer for system tokens
        )
        trimmed_messages = _trim_chat_messages(chat_messages, token_budget=prompt_budget)

        payload = {
            "model": self._config.model,
            "messages": trimmed_messages,
            # Encourage deterministic, schema-compliant output.
            "temperature": 0.1,
            "max_tokens": min(self._config.max_output_tokens, max(1, self._config.context_window - 256)),
        }

        try:
            with httpx.Client(timeout=self._config.timeout_seconds) as client:
                response = client.post(url, json=payload, headers=headers)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.error(
                "OpenLM API request failed",
                error=str(exc),
                url=url,
            )
            raise LLMClientError("OpenLM API request failed") from exc

        data = response.json()
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            logger.error("Malformed OpenLM response", response=data)
            raise LLMResponseFormatError("OpenLM response missing message content") from exc

        sanitized = _sanitize_json_content(content)
        try:
            return json.loads(sanitized)
        except json.JSONDecodeError as exc:
            logger.error("OpenLM response was not valid JSON", raw_content=content)
            raise LLMResponseFormatError("OpenLM response was not valid JSON") from exc


def _approx_token_len(text: str) -> int:
    # Rough 4-char-per-token heuristic to stay under small context windows.
    return max(1, len(text) // 4)


def _trim_chat_messages(messages: List[Dict[str, Any]], token_budget: int) -> List[Dict[str, Any]]:
    """Ensure chat prompt stays within a rough token budget by dropping oldest non-system and trimming the last message."""
    system_messages = [m for m in messages if m.get("role") == "system"]
    other_messages = [m for m in messages if m.get("role") != "system"]

    def total_tokens(parts: List[Dict[str, Any]]) -> int:
        return sum(_approx_token_len(str(m.get("content", ""))) for m in parts)

    while system_messages + other_messages and total_tokens(system_messages + other_messages) > token_budget and len(
        other_messages
    ) > 1:
        other_messages.pop(0)

    if system_messages + other_messages and total_tokens(system_messages + other_messages) > token_budget and other_messages:
        last = other_messages[-1]
        remaining = token_budget - total_tokens(system_messages + other_messages[:-1])
        if remaining <= 0:
            other_messages.pop(0)
        else:
            max_chars = max(256, remaining * 4)
            last["content"] = str(last.get("content", ""))[:max_chars]

    trimmed = system_messages + other_messages
    logger.debug(
        "Trimmed chat messages to fit context budget",
        token_budget=token_budget,
        approx_tokens=sum(_approx_token_len(str(m.get("content", ""))) for m in trimmed),
        message_count=len(trimmed),
    )
    return trimmed


def _sanitize_json_content(raw: str) -> str:
    """Strip common markdown fences (e.g. ```json ... ```), leaving only JSON."""
    if not raw:
        return raw
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines:
            fence = lines[0].strip()
            if fence.startswith("```"):
                lines = lines[1:]
        while lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text
