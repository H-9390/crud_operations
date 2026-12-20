"""Application settings, read from environment variables or a .env file."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Every value can be overridden with an environment variable of the same name."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "AI Resume Parsing & Screening System"
    # SQL Server with Windows authentication. See .env.example for other options.
    database_url: str = (
        "mssql+pyodbc://@localhost/resume_db"
        "?driver=ODBC+Driver+18+for+SQL+Server&trusted_connection=yes&TrustServerCertificate=yes"
    )
    storage_dir: Path = Path("storage/resumes")
    max_upload_mb: int = 5
    db_pool_size: int = 5
    db_max_overflow: int = 10
    spacy_model: str = "en_core_web_sm"
    log_level: str = "INFO"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Cached so the .env file is only read once."""
    return Settings()
