"""Projects: everything the wizard needs to carry on where you left off.

The app saves by itself. One JSON file per project in ``storage/projects``; what's
inside ``data`` belongs to the frontend (``frontend/src/lib/project.ts``).
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import Field

from ..core.config import get_settings
from ..models.timeline import CamelModel
from ..services import library

router = APIRouter(prefix="/api/projects", tags=["projects"])

#: A long song's lyrics are about 100 KB; far beyond that something is wrong.
MAX_BYTES = 5_000_000


class ProjectSummary(CamelModel):
    id: str
    name: str
    updated_at: str
    step: int = 1
    #: First clip, for the picture.
    footage_id: str | None = None


class ProjectIn(CamelModel):
    name: str = Field(default="Untitled", max_length=300)
    data: dict[str, Any]


class ProjectOut(ProjectSummary):
    data: dict[str, Any]


def _dir() -> Path:
    return get_settings().storage_dir / "projects"


def _path(project_id: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return _dir() / f"{project_id}.json"


def _load(path: Path) -> ProjectOut | None:
    try:
        return ProjectOut.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _song(project: ProjectOut) -> library.AssetRef | None:
    asset = library.load_asset(library.AUDIO_KIND, str(project.data.get("audioId") or ""))
    return asset if asset is not None and Path(asset.path).is_file() else None


@router.get("", response_model=list[ProjectSummary])
async def list_projects() -> list[ProjectSummary]:
    """Newest first; projects whose song is gone can't be opened, so they're left out."""
    found = [p for path in _dir().glob("*.json") if (p := _load(path)) is not None and _song(p)]
    return sorted((ProjectSummary(**p.model_dump(exclude={"data"})) for p in found), key=lambda p: p.updated_at, reverse=True)


@router.get("/{project_id}", response_model=ProjectOut)
async def open_project(project_id: str) -> ProjectOut:
    project = _load(_path(project_id))
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    song = _song(project)
    if song is None:
        raise HTTPException(status_code=410, detail="This project's song has been deleted.")
    project.data["song"] = song.__dict__
    clips = {a.id for a in library.list_assets(library.FOOTAGE_KIND)}
    project.data["selected"] = [i for i in project.data.get("selected") or [] if i in clips]
    return project


@router.put("/{project_id}", response_model=ProjectSummary)
async def save_project(project_id: str, req: ProjectIn) -> ProjectSummary:
    path = _path(project_id)
    selected = req.data.get("selected")
    project = ProjectOut(
        id=project_id,
        name=req.name.strip() or "Untitled",
        updated_at=datetime.now(timezone.utc).isoformat(),
        step=req.data["step"] if isinstance(req.data.get("step"), int) else 1,
        footage_id=str(selected[0]) if isinstance(selected, list) and selected else None,
        data=req.data,
    )
    text = json.dumps(project.model_dump(by_alias=True))
    if len(text) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="That project is too big to save")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)  # a crash mid-save keeps the last good one
    return ProjectSummary(**project.model_dump(exclude={"data"}))


@router.delete("/{project_id}", status_code=204)
async def delete_project(project_id: str) -> None:
    """Forget the project. Its song, clips and finished videos stay."""
    _path(project_id).unlink(missing_ok=True)
