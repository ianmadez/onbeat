"""Render job endpoints: status poll and artifact download."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from ..core.database import get_db
from ..models.db_models import RenderRecord
from ..services import renders

router = APIRouter(prefix="/api/render", tags=["render"])


@router.get("/{job_id}", response_model=RenderRecord)
async def get_render(job_id: str, db=Depends(get_db)) -> RenderRecord:
    record = await renders.get_render(db, job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Render job not found")
    return record


@router.get("/{job_id}/download")
async def download(job_id: str, db=Depends(get_db)) -> FileResponse:
    record = await renders.get_render(db, job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Render job not found")
    if record.status != "done" or not record.output_path:
        raise HTTPException(status_code=409, detail="Render has not finished")
    path = Path(record.output_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Output file missing")
    return FileResponse(
        path,
        media_type="video/mp4",
        filename=f"onbeat-{job_id[:8]}.mp4",
    )
