from __future__ import annotations

from pathlib import Path
from typing import Optional

from structlog import get_logger

from ..services.llm import OpenLMClient, OpenLMConfig, JSONCompletionClient
from .config import get_settings
from ..services.ingestion import IngestionService
from ..services.profiling import ProfilingService
from ..services.progress_stream import ProgressManager
from ..services.schema_synthesis import SchemaSynthesisService
from ..services.summarization import DocumentSummaryService
from ..services.storage import LocalDocumentStorage, S3DocumentStorage
from ..services.vector_store import SimpleVectorStore

progress_manager = ProgressManager()
settings = get_settings()
logger = get_logger(__name__)


def _local_storage_path() -> Path:
    return Path(settings.storage_directory).expanduser().resolve()


def _object_cache_path() -> Path:
    base = _local_storage_path()
    cache_dir = base.parent / "object_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir


def _build_storage():
    backend_mode = settings.storage_backend
    if backend_mode == "local":
        return LocalDocumentStorage(_local_storage_path())
    if backend_mode == "object":
        return S3DocumentStorage(
            bucket=settings.object_store_bucket,
            endpoint_url=settings.object_store_endpoint,
            access_key_id=settings.object_store_access_key,
            secret_access_key=settings.object_store_secret_key,
            region=settings.object_store_region,
            prefix="documents",
            cache_dir=_object_cache_path(),
        )
    should_use_object_store = any(
        [
            settings.object_store_endpoint,
            settings.object_store_access_key,
            settings.object_store_secret_key,
        ]
    ) or settings.environment != "development"
    if should_use_object_store:
        return S3DocumentStorage(
            bucket=settings.object_store_bucket,
            endpoint_url=settings.object_store_endpoint,
            access_key_id=settings.object_store_access_key,
            secret_access_key=settings.object_store_secret_key,
            region=settings.object_store_region,
            prefix="documents",
            cache_dir=_object_cache_path(),
        )
    return LocalDocumentStorage(_local_storage_path())


def _build_llm_client() -> Optional[JSONCompletionClient]:
    provider = (settings.llm_provider or "").lower()
    if provider == "openlm":
        if not settings.openlm_api_base:
            logger.warning("LLM provider set to OpenLM but OPENLM_API_BASE is not configured")
            return None
        config = OpenLMConfig(
            base_url=settings.openlm_api_base,
            api_key=settings.openlm_api_key,
            model=settings.openlm_model,
            context_window=settings.openlm_context_window,
            max_output_tokens=settings.openlm_max_output_tokens,
        )
        return OpenLMClient(config)
    if provider and provider != "openai":
        logger.warning("Unknown LLM provider configured", provider=provider)
    return None


def _build_vision_client() -> Optional[JSONCompletionClient]:
    base = settings.openlm_vision_api_base
    model = settings.openlm_vision_model
    if not base:
        return None
    config = OpenLMConfig(
        base_url=base,
        api_key=settings.openlm_vision_api_key,
        model=model,
        context_window=settings.openlm_context_window,
        max_output_tokens=settings.openlm_max_output_tokens,
    )
    return OpenLMClient(config)


def _build_vector_store() -> Optional[SimpleVectorStore]:
    try:
        directory = Path(settings.vector_index_directory).expanduser().resolve()
        directory.mkdir(parents=True, exist_ok=True)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to initialize vector store directory", error=str(exc))
        return None
    return SimpleVectorStore(directory)


ingestion_service = IngestionService(storage=_build_storage())
llm_client = _build_llm_client()
profiling_service = ProfilingService(llm_client=llm_client)
schema_synthesis_service = SchemaSynthesisService(llm_client=llm_client)
vision_client = _build_vision_client()
vector_store = _build_vector_store()
summary_service = DocumentSummaryService(llm_client=llm_client)


def get_progress_manager() -> ProgressManager:
    return progress_manager


def get_ingestion_service() -> IngestionService:
    return ingestion_service


def get_profiling_service() -> ProfilingService:
    return profiling_service


def get_schema_synthesis_service() -> SchemaSynthesisService:
    return schema_synthesis_service


def get_summary_service() -> DocumentSummaryService:
    return summary_service


def get_vision_client() -> Optional[JSONCompletionClient]:
    return vision_client


def get_vector_store() -> Optional[SimpleVectorStore]:
    return vector_store


def get_llm_client() -> Optional[JSONCompletionClient]:
    return llm_client


class SettingsProxy:
    @property
    def value(self):
        return get_settings()
