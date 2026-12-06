"""Application configuration for TEAM_BSR CODE STUDIO."""

from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Environment-backed runtime settings with safe defaults."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "TEAM_BSR CODE STUDIO"
    app_version: str = "1.0.0"
    app_env: str = "development"
    host: str = "0.0.0.0"
    port: int = 8000

    # Database
    database_url: str = f"sqlite:///{(BASE_DIR / 'data' / 'team_bsr_studio.db').as_posix()}"

    # AI Provider
    ai_provider: str = "auto"  # auto | gemini | demo
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # Sandbox & Security
    sandbox_mode: str = "auto"  # auto | docker | subprocess
    sandbox_timeout_seconds: int = Field(default=20, ge=3, le=120)
    max_upload_size_mb: int = Field(default=25, ge=1, le=200)
    max_zip_files: int = Field(default=1500, ge=10, le=10000)

    workspaces_dir: str = str((BASE_DIR / "data" / "workspaces").resolve())
    exports_dir: str = str((BASE_DIR / "data" / "exports").resolve())
    sample_repos_dir: str = str((BASE_DIR / "sample_repos").resolve())

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    cors_origin_regex: str = r"https://.*\.vercel\.app"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def normalized_database_url(self) -> str:
        url = (self.database_url or "").strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://"):]
        if url.startswith("postgresql://") and "+psycopg" not in url:
            return "postgresql+psycopg://" + url[len("postgresql://"):]
        return url

    @property
    def workspaces_path(self) -> Path:
        p = Path(self.workspaces_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def exports_path(self) -> Path:
        p = Path(self.exports_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def data_dir(self) -> Path:
        p = BASE_DIR / "data"
        p.mkdir(parents=True, exist_ok=True)
        return p

    def effective_ai_mode(self, override_key: str = "", override_provider: str = "") -> str:
        provider = (override_provider or self.ai_provider or "auto").lower()
        key = (override_key or self.gemini_api_key or "").strip()
        if provider == "demo":
            return "demo"
        if provider == "gemini":
            return "gemini" if key else "demo"
        return "gemini" if key else "demo"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.workspaces_path.mkdir(parents=True, exist_ok=True)
    settings.exports_path.mkdir(parents=True, exist_ok=True)
    return settings
