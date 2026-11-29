"""Row models for the SQLite persistence layer (mirrors of DB tables)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

from .timeline import CamelModel


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class ProjectRecord(BaseModel):
    id: str
    name: str = "Untitled"
    created_at: str = Field(default_factory=utcnow)


RenderStatus = Literal["queued", "running", "done", "error"]


class RenderRecord(CamelModel):
    id: str
    project_id: str = "default"
    status: RenderStatus = "queued"
    progress: float = 0.0
    error: str | None = None
    output_path: str | None = None
    timeline_json: str = "{}"
    created_at: str = Field(default_factory=utcnow)
    updated_at: str = Field(default_factory=utcnow)
