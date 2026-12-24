"""Render jobs: status poll, download, and the finished videos."""

from __future__ import annotations

import asyncio
import json
import math
import re
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from ..core.config import get_settings
from ..core.database import get_db
from ..models.db_models import RenderRecord
from ..models.timeline import CamelModel
from ..services import library, media, renders

router = APIRouter(prefix="/api/render", tags=["render"])


class FinishedVideo(CamelModel):
    id: str
    #: The song's file name, without the extension.
    title: str
    created_at: str
    duration: float
    size: int
    width: int = 1080
    height: int = 1920
    #: The first few words, to tell videos of the same song apart.
    lyrics: str = ""


def _describe(record: RenderRecord) -> FinishedVideo:
    title, seconds, words, shape = "Untitled", 0.0, [], (1080, 1920)
    try:
        timeline = json.loads(record.timeline_json)
        audio = timeline.get("audio") or {}
        song = library.load_asset(library.AUDIO_KIND, Path(audio.get("src") or "").stem)
        title = Path(song.filename).stem if song else title
        seconds = float(audio.get("end") or 0)
        shape = int(timeline.get("width") or 1080), int(timeline.get("height") or 1920)
        lines = [line for s in timeline.get("scenes", []) for t in s.get("lyricTracks") or s.get("lyric_tracks") or [] for line in t["lines"]]
        words = " ".join(line["text"] for line in lines).split()
    except (ValueError, TypeError, KeyError, AttributeError):
        pass  # made by an older version: still a video you can watch
    path = renders.output_file(record)
    return FinishedVideo(
        id=record.id,
        title=title,
        created_at=record.created_at,
        duration=seconds,
        size=path.stat().st_size if path else 0,
        lyrics=" ".join(words[:8]),
        width=shape[0],
        height=shape[1],
    )


@router.get("", response_model=list[FinishedVideo])
async def finished_videos(db=Depends(get_db)) -> list[FinishedVideo]:
    return [_describe(r) for r in await renders.finished_renders(db)]


async def _export(job_id: str, db) -> tuple[RenderRecord, Path]:
    record = await renders.get_render(db, job_id)
    path = renders.output_file(record) if record is not None and renders.is_export(record) else None
    if record is None or path is None:
        raise HTTPException(status_code=404, detail="That video isn't there any more")
    return record, path


@router.get("/{job_id}/thumb")
async def thumb(job_id: str, db=Depends(get_db)) -> FileResponse:
    record, path = await _export(job_id, db)
    picture = library.thumb_path(f"render-{record.id}")
    if not picture.exists():
        seconds = await asyncio.to_thread(media.duration, path) or 0.0
        if not await asyncio.to_thread(media.thumbnail, path, picture, seconds):
            raise HTTPException(status_code=404, detail="No picture in that video")
    return FileResponse(picture, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=31536000"})


@router.get("/{job_id}/cover")
async def cover(job_id: str, at: float = 0.0, db=Depends(get_db)) -> FileResponse:
    """One frame of the video at full size, to post as its cover."""
    record, path = await _export(job_id, db)
    length = await asyncio.to_thread(media.duration, path) or 0.0
    at = round(max(0.0, min(at, length - 0.1)), 2) if math.isfinite(at) else 0.0
    picture = get_settings().cache_dir / "covers" / f"{record.id}-{at:.2f}.jpg"
    if not picture.exists() and not await asyncio.to_thread(media.still, path, picture, at):
        raise HTTPException(status_code=500, detail="Couldn't take that picture. Try another moment.")
    return FileResponse(picture, media_type="image/jpeg", filename=f"{_file_name(record)}-cover.jpg")


@router.delete("/{job_id}", status_code=204)
async def delete_video(job_id: str, db=Depends(get_db)) -> None:
    """Delete a finished video for good."""
    record, path = await _export(job_id, db)
    for wait in (0.2, 0.5, 1.0, None):  # the player that just closed can hold the file for a moment
        try:
            path.unlink()
            break
        except OSError as exc:
            if wait is None:
                raise HTTPException(status_code=409, detail="That video is open somewhere. Close it and try again.") from exc
            await asyncio.sleep(wait)
    library.thumb_path(f"render-{record.id}").unlink(missing_ok=True)
    for picture in (get_settings().cache_dir / "covers").glob(f"{record.id}-*.jpg"):
        picture.unlink(missing_ok=True)
    await renders.delete_render(db, job_id)


@router.get("/{job_id}", response_model=RenderRecord)
async def get_render(job_id: str, db=Depends(get_db)) -> RenderRecord:
    record = await renders.get_render(db, job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Render job not found")
    return record


@router.get("/{job_id}/video")
async def video(job_id: str, db=Depends(get_db)) -> FileResponse:
    """The finished video for the in-app player."""
    return await _file(job_id, db, inline=True)


@router.get("/{job_id}/download")
async def download(job_id: str, db=Depends(get_db)) -> FileResponse:
    return await _file(job_id, db, inline=False)


async def _file(job_id: str, db, *, inline: bool) -> FileResponse:
    record = await renders.get_render(db, job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Render job not found")
    if record.status != "done" or not record.output_path:
        raise HTTPException(status_code=409, detail="Render has not finished")
    path = renders.output_file(record)
    if path is None:
        raise HTTPException(status_code=404, detail="Output file missing")
    return FileResponse(
        path,
        media_type="video/mp4",
        filename=f"{_file_name(record)}-{job_id[:6]}.mp4",
        content_disposition_type="inline" if inline else "attachment",
    )


def _file_name(record: RenderRecord) -> str:
    title = _describe(record).title
    return "onbeat" if title == "Untitled" else re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", title).strip()[:80] or "onbeat"
