from __future__ import annotations
from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_prefix="LOCUS_", extra="ignore")
    host: str = "127.0.0.1"
    port: int = 8765
    data_dir: Path = Path("data")
    timezone: str = "Europe/Paris"
    cors_origins: str = "http://127.0.0.1:8765,http://localhost:8765"
    api_token: str = ""
    public_host: str = ""
    watch_times: str = "08:30,18:30"
    search_api_url: str = ""
    search_api_key: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    rate_limit: int = Field(60, ge=1)
    seed_demo: bool = True

    @property
    def data(self) -> Path:
        p = self.data_dir if self.data_dir.is_absolute() else ROOT / self.data_dir
        return p

    @property
    def db_url(self) -> str:
        return f"sqlite:///{(self.data / 'locus.db').as_posix()}"

    def ensure_dirs(self) -> None:
        for sub in ("", "uploads", "backups", "pdf", "eml", "exports"):
            (self.data / sub).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.ensure_dirs()
    return s
