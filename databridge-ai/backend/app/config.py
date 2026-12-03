from pathlib import Path
from typing import Literal

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore", hide_input_in_errors=True)

    app_name: str = "DataBridge AI"
    app_env: Literal["development", "test", "production"] = "development"
    llm_provider: Literal["openai", "gemini", "mistral", "sambanova"] = "openai"
    llm_model: str = ""
    openai_api_key: SecretStr = SecretStr("")
    google_api_key: SecretStr = SecretStr("")
    mistral_api_key: SecretStr = SecretStr("")
    sambanova_api_key: SecretStr = SecretStr("")
    llm_api_key: SecretStr = SecretStr("")
    embedding_model: str = "all-MiniLM-L6-v2"
    chroma_path: Path = Path("chroma_data")
    redis_url: str = ""
    metadata_database_url: str = "sqlite:///metadata.db"
    secret_key: SecretStr
    encryption_key: SecretStr
    max_query_rows: int = Field(1000, ge=1, le=10000)
    query_timeout_seconds: int = Field(30, ge=1, le=300)
    max_agent_retries: int = Field(3, ge=0, le=3)
    allow_write_queries: bool = False
    sqlite_root: Path = Path("data")
    allowed_database_hosts: str = ""
    cors_origins: str = "http://localhost:5173"
    schema_top_k: int = Field(8, ge=1, le=30)
    enable_semantic_search: bool = True
    rate_limit_per_minute: int = Field(60, ge=1, le=1000)

    @property
    def metadata_path(self) -> Path:
        return PROJECT_ROOT / self.metadata_database_url.removeprefix("sqlite:///")

    @model_validator(mode="after")
    def validate_runtime(self) -> "Settings":
        if self.allow_write_queries:
            raise ValueError("ALLOW_WRITE_QUERIES must be false for read-only operation")
        if not self.metadata_database_url.startswith("sqlite:///") or self.metadata_path.is_dir():
            raise ValueError("METADATA_DATABASE_URL must point to a SQLite file")
        if len(self.secret_key.get_secret_value().encode()) < 32:
            raise ValueError("SECRET_KEY must contain at least 32 bytes")
        try:
            Fernet(self.encryption_key.get_secret_value().encode())
        except ValueError as error:
            raise ValueError("ENCRYPTION_KEY must be a Fernet key") from error
        if self.app_env == "production" and "*" in self.cors_origins:
            raise ValueError("Configure explicit CORS origins in production")
        return self
