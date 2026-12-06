from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.paths import bundle_dir, is_frozen

REPO_ROOT = Path(__file__).resolve().parents[4]


def _default_mode() -> Literal["dev", "production"]:
    return "production" if is_frozen() else "dev"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LACS_", env_file=".env", extra="ignore")

    # "dev": source checkout defaults (workspace in the repo, fixed port).
    # "production": desktop app. The workspace MUST be passed explicitly (LACS_WORKSPACE_ROOT, set by the
    # Tauri shell to the app data dir) and may never live inside the build/bundle directory.
    mode: Literal["dev", "production"] = Field(default_factory=_default_mode)
    workspace_root: Path = REPO_ROOT / "workspace"
    database_url: str | None = None  # default: sqlite file inside workspace
    ffmpeg_path: str = "ffmpeg"
    ffprobe_path: str = "ffprobe"
    max_upload_mb: int = 512
    host: str = "127.0.0.1"
    port: int = 8765
    log_level: str = "INFO"
    cors_origins: list[str] = [
        "http://localhost:1420",
        "http://127.0.0.1:1420",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "tauri://localhost",
        "http://tauri.localhost",
    ]

    @model_validator(mode="after")
    def _check_production(self) -> "Settings":
        if self.mode != "production":
            return self
        if "workspace_root" not in self.model_fields_set:
            raise ValueError("LACS_WORKSPACE_ROOT must be set explicitly when LACS_MODE=production")
        if not self.workspace_root.is_absolute():
            raise ValueError("LACS_WORKSPACE_ROOT must be an absolute path")
        if is_frozen() and self.workspace_root.resolve().is_relative_to(bundle_dir().resolve()):
            raise ValueError("LACS_WORKSPACE_ROOT must not be inside the application bundle")
        return self

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{(self.workspace_root / 'studio.db').resolve()}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
