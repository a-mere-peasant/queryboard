from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

FTS_CONFIG_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://app:app@postgres:5432/queryboard"
    redis_url: str = "redis://redis:6379/0"

    storage_backend: Literal["local", "s3"] = "local"
    local_storage_dir: Path = Path("/data/uploads")
    max_upload_mb: int = 50

    llm_provider: str = "openai"
    llm_model: str = "gpt-5-mini"
    router_model: str = "gpt-5-nano"
    rewrite_model: str = "gpt-5-nano"
    eval_judge_model: str = "gpt-4o"
    openai_api_key: SecretStr
    openai_base_url: str | None = None
    openai_timeout_seconds: float = 60.0
    openai_max_retries: int = 3

    embedding_provider: str = "openai"
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 1536
    embedding_batch_size: int = 64

    chunk_size: int = 500
    chunk_overlap: int = 75
    retrieval_k: int = 20
    dist_threshold: float = 0.7
    hybrid_candidates: int = 50
    rrf_k: int = 60
    hnsw_ef_search: int = 40
    fts_config: str = "english"

    chat_history_turns: int = 30
    rewrite_history_turns: int = 10
    router_history_turns: int = 2
    chat_lock_timeout_seconds: int = 30
    max_documents_per_workspace: int = 200
    max_question_chars: int = 4000
    citation_snippet_chars: int = 500
    readiness_timeout_seconds: float = Field(default=2.0, le=2.0, gt=0)

    log_level: str = "INFO"
    docs_enabled: bool = True

    @field_validator("openai_api_key")
    @classmethod
    def validate_openai_api_key(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("OPENAI_API_KEY must be present and non-empty")
        return value

    @field_validator("openai_base_url", mode="before")
    @classmethod
    def normalize_base_url(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("fts_config")
    @classmethod
    def validate_fts_config(cls, value: str) -> str:
        if not FTS_CONFIG_PATTERN.fullmatch(value):
            raise ValueError("FTS_CONFIG must match ^[a-z][a-z0-9_]*$")
        return value

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        return value.upper()

    @model_validator(mode="after")
    def validate_conditional_settings(self) -> Settings:
        if self.llm_provider != "openai":
            raise ValueError("LLM_PROVIDER must be openai in v1")
        if not self.router_model.strip():
            raise ValueError("ROUTER_MODEL must be non-empty")
        if not self.rewrite_model.strip():
            raise ValueError("REWRITE_MODEL must be non-empty")
        if not self.eval_judge_model.strip():
            raise ValueError("EVAL_JUDGE_MODEL must be non-empty")
        if self.embedding_provider != "openai":
            raise ValueError("EMBEDDING_PROVIDER must be openai in v1")
        if self.embedding_dim != 1536:
            raise ValueError("EMBEDDING_DIM must be 1536 in v1")
        if self.chunk_size <= 0:
            raise ValueError("CHUNK_SIZE must be positive")
        if self.chunk_overlap < 0 or self.chunk_overlap >= self.chunk_size:
            raise ValueError(
                "CHUNK_OVERLAP must be non-negative and smaller than CHUNK_SIZE"
            )
        if self.retrieval_k <= 0:
            raise ValueError("RETRIEVAL_K must be positive")
        if self.hybrid_candidates < self.retrieval_k:
            raise ValueError("HYBRID_CANDIDATES must be at least RETRIEVAL_K")
        if self.rrf_k <= 0:
            raise ValueError("RRF_K must be positive")
        if self.hnsw_ef_search < self.hybrid_candidates:
            raise ValueError("HNSW_EF_SEARCH must be at least HYBRID_CANDIDATES")
        if self.max_upload_mb <= 0:
            raise ValueError("MAX_UPLOAD_MB must be positive")
        if self.embedding_batch_size <= 0:
            raise ValueError("EMBEDDING_BATCH_SIZE must be positive")
        if self.max_documents_per_workspace <= 0:
            raise ValueError("MAX_DOCUMENTS_PER_WORKSPACE must be positive")
        if self.max_question_chars <= 0:
            raise ValueError("MAX_QUESTION_CHARS must be positive")
        if self.citation_snippet_chars <= 0:
            raise ValueError("CITATION_SNIPPET_CHARS must be positive")
        if self.chat_history_turns < 0:
            raise ValueError("CHAT_HISTORY_TURNS must be non-negative")
        if self.rewrite_history_turns < 0:
            raise ValueError("REWRITE_HISTORY_TURNS must be non-negative")
        if self.router_history_turns < 0:
            raise ValueError("ROUTER_HISTORY_TURNS must be non-negative")
        if self.chat_lock_timeout_seconds <= 0:
            raise ValueError("CHAT_LOCK_TIMEOUT_SECONDS must be positive")
        if self.storage_backend == "s3":
            raise ValueError(
                "S3 storage backend is designed for but not implemented in v1"
            )
        if not self.database_url:
            raise ValueError("DATABASE_URL must be set")
        if not self.redis_url:
            raise ValueError("REDIS_URL must be set")
        return self

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def openai_key(self) -> str:
        return self.openai_api_key.get_secret_value()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
