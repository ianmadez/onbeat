"""Onbeat runtime configuration (env-driven, zero cloud dependencies).

Paths default to the repository ``storage/`` tree. Everything is overridable
via ``ONBEAT_*`` environment variables so the whole stack runs locally from a
Docker/git clone.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[1]
STORAGE_DIR = Path(os.environ.get("ONBEAT_STORAGE", str(REPO_ROOT / "storage")))


@dataclass(frozen=True)
class Settings:
    storage_dir: Path = STORAGE_DIR
    upload_dir: Path = STORAGE_DIR / "uploads"
    temp_dir: Path = STORAGE_DIR / "temp"
    output_dir: Path = STORAGE_DIR / "outputs"
    scenepack_dir: Path = STORAGE_DIR / "scenepacks"
    schema_dir: Path = REPO_ROOT / "docs" / "schema"
    db_path: Path = STORAGE_DIR / "onbeat.db"
    cache_dir: Path = STORAGE_DIR / "cache"
    frontend_dist: Path = REPO_ROOT / "frontend" / "dist"

    ffmpeg_bin: str = field(
        default_factory=lambda: os.environ.get("ONBEAT_FFMPEG", "ffmpeg")
    )
    ffprobe_bin: str = field(
        default_factory=lambda: os.environ.get("ONBEAT_FFPROBE", "ffprobe")
    )

    default_width: int = 1080
    default_height: int = 1920
    default_fps: int = 30

    audio_extensions: tuple[str, ...] = (
        ".mp3",
        ".wav",
        ".m4a",
        ".flac",
        ".ogg",
        ".aac",
        ".opus",
        ".webm",
    )
    footage_extensions: tuple[str, ...] = (
        ".mp4",
        ".mov",
        ".mkv",
        ".webm",
        ".avi",
        ".m4v",
        ".mpg",
    )

    def ensure_dirs(self) -> None:
        for path in (
            self.upload_dir,
            self.temp_dir,
            self.output_dir,
            self.scenepack_dir,
            self.cache_dir,
            self.schema_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)

    @property
    def audio_upload_dir(self) -> Path:
        return self.upload_dir / "audio"

    @property
    def footage_upload_dir(self) -> Path:
        return self.upload_dir / "footage"


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        settings = Settings()
        settings.ensure_dirs()
        _settings = settings
    return _settings
