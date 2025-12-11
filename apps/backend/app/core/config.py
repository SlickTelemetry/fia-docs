from functools import lru_cache
from pathlib import Path
from typing import List, Literal

from pydantic import AnyUrl, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[4]
BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_LOCAL_STORAGE_DIR = BASE_DIR / "storage" / "incoming_documents"
DEFAULT_VECTOR_INDEX_DIR = BASE_DIR / "storage" / "vector_index"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: str = Field("development", env="ENVIRONMENT")
    cors_origins: List[str] = Field(default=["*"], env="CORS_ORIGINS")
    database_url: AnyUrl | str = Field(
        "postgresql+psycopg2://postgres:postgres@localhost:5432/ai_documents",
        env="DATABASE_URL",
    )
    redis_url: AnyUrl | str = Field("redis://localhost:6379/0", env="REDIS_URL")
    object_store_bucket: str = Field("documents", env="OBJECT_STORE_BUCKET")
    object_store_endpoint: str | None = Field(default=None, env="OBJECT_STORE_ENDPOINT")
    object_store_access_key: str | None = Field(default=None, env="OBJECT_STORE_ACCESS_KEY")
    object_store_secret_key: str | None = Field(default=None, env="OBJECT_STORE_SECRET_KEY")
    object_store_region: str | None = Field(default=None, env="OBJECT_STORE_REGION")
    llm_provider: str = Field("openai", env="LLM_PROVIDER")
    openai_api_key: str | None = Field(default=None, env="OPENAI_API_KEY")
    openlm_api_base: str | None = Field(default=None, env="OPENLM_API_BASE")
    openlm_api_key: str | None = Field(default=None, env="OPENLM_API_KEY")
    openlm_model: str = Field("openlm/llama-3-8b-instruct", env="OPENLM_MODEL")
    openlm_context_window: int = Field(4096, env="OPENLM_CONTEXT_WINDOW")
    openlm_max_output_tokens: int = Field(800, env="OPENLM_MAX_OUTPUT_TOKENS")
    openlm_vision_api_base: str | None = Field(default=None, env="OPENLM_VISION_API_BASE")
    openlm_vision_api_key: str | None = Field(default=None, env="OPENLM_VISION_API_KEY")
    openlm_vision_model: str = Field("google/gemma-3-12b", env="OPENLM_VISION_MODEL")
    storage_backend: Literal["auto", "local", "object"] = Field("local", env="STORAGE_BACKEND")
    storage_directory: str = Field(str(DEFAULT_LOCAL_STORAGE_DIR), env="STORAGE_DIRECTORY")
    vector_index_directory: str = Field(str(DEFAULT_VECTOR_INDEX_DIR), env="VECTOR_INDEX_DIRECTORY")
    langchain_tracing_enabled: bool = Field(False, env="LANGCHAIN_TRACING_ENABLED")
    langchain_tracing_project: str | None = Field(default=None, env="LANGCHAIN_TRACING_PROJECT")
    langchain_tracing_exporter: str = Field("console", env="LANGCHAIN_TRACING_EXPORTER")
    langchain_otlp_endpoint: str | None = Field(default=None, env="LANGCHAIN_OTLP_ENDPOINT")
    allowed_mime_types: List[str] = Field(
        default=[
            "application/pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "text/plain",
            "text/html",
            "text/markdown",
        ],
        env="ALLOWED_MIME_TYPES",
    )
    celery_broker_url: AnyUrl | str | None = Field(default=None, env="CELERY_BROKER_URL")
    celery_result_backend: AnyUrl | str | None = Field(default=None, env="CELERY_RESULT_BACKEND")
    internal_api_url: AnyUrl | str = Field("http://backend:8000", env="INTERNAL_API_URL")
    server_source_directory: str = Field(str((BACKEND_DIR / "server_docs").resolve()), env="SERVER_SOURCE_DIRECTORY")
    enable_nicegui: bool = Field(True, env="ENABLE_NICEGUI")
    nicegui_base_path: str = Field("/ui", env="NICEGUI_BASE_PATH")

@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
