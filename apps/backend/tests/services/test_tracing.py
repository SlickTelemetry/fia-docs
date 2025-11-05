from __future__ import annotations

from app.services.tracing import get_langchain_callback_config
from app.core.config import settings


def test_tracing_config_disabled_by_default() -> None:
    original_enabled = settings.langchain_tracing_enabled
    original_project = settings.langchain_tracing_project
    try:
        settings.langchain_tracing_enabled = False
        settings.langchain_tracing_project = None
        config = get_langchain_callback_config("test_run")
        assert config is None
    finally:
        settings.langchain_tracing_enabled = original_enabled
        settings.langchain_tracing_project = original_project


def test_tracing_config_includes_metadata_when_enabled() -> None:
    original_enabled = settings.langchain_tracing_enabled
    original_project = settings.langchain_tracing_project
    try:
        settings.langchain_tracing_enabled = True
        settings.langchain_tracing_project = "test-project"
        config = get_langchain_callback_config("test_run", metadata={"foo": "bar"})
        assert config is not None
        assert any(tag == "test-project" for tag in config.get("tags", []))
        assert config["metadata"]["foo"] == "bar"
        assert config["metadata"]["project"] == "test-project"
        callbacks = config.get("callbacks") or []
        assert callbacks
    finally:
        settings.langchain_tracing_enabled = original_enabled
        settings.langchain_tracing_project = original_project
