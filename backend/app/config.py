"""Application configuration.

All paths/data live under InterviewLab/data.  The LLM credentials are NOT read
from this module; they are stored in the local SQLite database through the
settings API so that they never end up in source code or the frontend bundle.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # InterviewLab/


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="INTERVIEWLAB_", extra="ignore")

    app_name: str = "InterviewLab"
    version: str = "0.1.0"
    host: str = "127.0.0.1"
    port: int = 8000

    data_dir: Path = PROJECT_ROOT / "data"
    database_url: str | None = None

    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MiB
    max_resume_chars: int = 200_000

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{(self.data_dir / 'interviewlab.db').as_posix()}"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> AppSettings:
    # Allow tests / scripts to point the whole data dir somewhere else.
    override = os.environ.get("INTERVIEWLAB_DATA_DIR")
    if override:
        return AppSettings(data_dir=Path(override))
    return AppSettings()


settings = get_settings()
