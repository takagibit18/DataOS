from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class AppMode(StrEnum):
    LOCAL = "LOCAL"
    LLM_ENABLED = "LLM_ENABLED"
    PRODUCTION = "PRODUCTION"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_prefix="DATAOS_",
        extra="ignore",
    )

    app_name: str = "DataOS 企业语义治理与智能问数"
    mode: AppMode = AppMode.LOCAL
    api_prefix: str = "/api/v1"
    data_dir: Path = PROJECT_ROOT / "data"
    artifact_dir: Path = PROJECT_ROOT / "artifacts"
    database_url: str = f"sqlite+pysqlite:///{(PROJECT_ROOT / 'data' / 'dataos.db').as_posix()}"
    max_upload_bytes: int = 20 * 1024 * 1024
    max_result_rows: int = Field(default=100, ge=1, le=1000)
    query_timeout_ms: int = Field(default=1500, ge=100, le=30_000)
    retrieval_top_k: int = Field(default=5, ge=1, le=50)
    retrieval_min_score: float = Field(default=0.08, ge=0, le=1)
    random_seed: int = 20260715
    llm_api_key: str | None = Field(default=None, repr=False)
    embedding_api_key: str | None = Field(default=None, repr=False)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
