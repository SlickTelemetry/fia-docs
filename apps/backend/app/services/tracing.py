from __future__ import annotations

import hashlib
from time import perf_counter
from collections.abc import Mapping
from typing import Any, Dict, Optional

from langchain.callbacks.base import BaseCallbackHandler
from structlog import get_logger

from ..core.config import settings

logger = get_logger(__name__)

try:  # pragma: no cover - optional dependency
    from opentelemetry import trace
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExportResult, SpanExporter

    try:  # pragma: no cover - optional dependency
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    except Exception:  # noqa: BLE001
        OTLPSpanExporter = None  # type: ignore[assignment]
except Exception:  # noqa: BLE001
    trace = None  # type: ignore[assignment]
    TracerProvider = None  # type: ignore[assignment]
    BatchSpanProcessor = None  # type: ignore[assignment]
    SpanExportResult = None  # type: ignore[assignment]
    SpanExporter = None  # type: ignore[assignment]
    OTLPSpanExporter = None  # type: ignore[assignment]


_TRACER = None
_TRACER_INITIALISED = False


class StructlogSpanExporter(SpanExporter if SpanExporter is not None else object):  # type: ignore[misc]
    def export(self, spans) -> "SpanExportResult" | None:  # type: ignore[name-defined]
        for span in spans:
            attributes = {key: value for key, value in (span.attributes or {}).items()}
            logger.info(
                "langchain.span",
                span_name=span.name,
                attributes=attributes,
                start_time=span.start_time,
                end_time=span.end_time,
            )
        if SpanExportResult is not None:
            return SpanExportResult.SUCCESS  # type: ignore[return-value]
        return None

    def shutdown(self) -> None:  # pragma: no cover - noop
        return None


def _configure_tracer() -> None:
    global _TRACER_INITIALISED, _TRACER
    if _TRACER_INITIALISED:
        return
    _TRACER_INITIALISED = True

    if not settings.langchain_tracing_enabled or trace is None or TracerProvider is None or BatchSpanProcessor is None:
        return

    resource = Resource.create({"service.name": "backend.langgraph"})
    provider = TracerProvider(resource=resource)

    exporter_name = (settings.langchain_tracing_exporter or "console").lower()
    if exporter_name == "otlp" and OTLPSpanExporter is not None and settings.langchain_otlp_endpoint:
        exporter = OTLPSpanExporter(endpoint=settings.langchain_otlp_endpoint, insecure=True)
    else:
        exporter = StructlogSpanExporter()

    span_processor = BatchSpanProcessor(exporter)
    provider.add_span_processor(span_processor)
    trace.set_tracer_provider(provider)
    _TRACER = trace.get_tracer("backend.langgraph.tracing")


def _truncate_hash(value: Optional[str]) -> Optional[str]:
    if not value:
        return value
    return value[:12]


class LangChainLoggingCallback(BaseCallbackHandler):
    """Emit structured logs and optional OpenTelemetry spans for LangChain runs."""

    def __init__(self, run_name: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        _configure_tracer()
        self._run_name = run_name
        self._metadata = metadata or {}
        self._start_time: Optional[float] = None
        self._span = None

    def _coerce_to_dict(self, value: Any) -> Dict[str, Any]:
        if value is None:
            return {}
        if isinstance(value, Mapping):
            return dict(value)
        # If LangChain passes a primitive or list, wrap so logging doesn't break.
        return {"value": value}

    def on_chain_start(self, serialized: Dict[str, Any], inputs: Dict[str, Any], **kwargs: Any) -> None:
        self._start_time = perf_counter()
        input_dict = self._coerce_to_dict(inputs)
        logger.info(
            "langchain.run.start",
            run=self._run_name,
            metadata=self._metadata,
            input_keys=list(input_dict.keys()),
        )

        if _TRACER is not None:
            attributes = {f"input.{key}": str(value) for key, value in input_dict.items()}
            attributes.update({f"metadata.{key}": str(value) for key, value in self._metadata.items()})
            span = _TRACER.start_span(self._run_name, attributes=attributes)
            self._span = span

    def on_chain_end(self, outputs: Dict[str, Any], **kwargs: Any) -> None:
        duration = None
        if self._start_time is not None:
            duration = perf_counter() - self._start_time

        output_dict = self._coerce_to_dict(outputs)

        logger.info(
            "langchain.run.end",
            run=self._run_name,
            metadata=self._metadata,
            duration_seconds=duration,
            output_keys=list(output_dict.keys()),
        )

        if self._span is not None:
            for key, value in output_dict.items():
                self._span.set_attribute(f"output.{key}", str(value))
            if duration is not None:
                self._span.set_attribute("duration.seconds", duration)
            self._span.end()
            self._span = None

    def on_chain_error(self, error: BaseException, **kwargs: Any) -> None:
        duration = None
        if self._start_time is not None:
            duration = perf_counter() - self._start_time
        logger.warning(
            "langchain.run.error",
            run=self._run_name,
            metadata=self._metadata,
            error=str(error),
            duration_seconds=duration,
        )
        if self._span is not None:
            self._span.record_exception(error)
            if duration is not None:
                self._span.set_attribute("duration.seconds", duration)
            self._span.set_attribute("error", True)
            self._span.end()
            self._span = None


def hash_text(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()
    return _truncate_hash(digest)


def get_langchain_callback_config(
    run_name: str,
    *,
    metadata: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Return a runnable config with callbacks if tracing is enabled."""

    if not settings.langchain_tracing_enabled:
        return None

    run_metadata = dict(metadata or {})
    if settings.langchain_tracing_project:
        run_metadata.setdefault("project", settings.langchain_tracing_project)

    tags = [run_name]
    if settings.langchain_tracing_project:
        tags.append(settings.langchain_tracing_project)

    callback = LangChainLoggingCallback(run_name=run_name, metadata=run_metadata)
    return {
        "callbacks": [callback],
        "tags": tags,
        "metadata": run_metadata,
    }


__all__ = ["get_langchain_callback_config", "LangChainLoggingCallback", "hash_text"]
