"""Footage endpoints: list library, upload clips, and ingest from YouTube."""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..core.config import get_settings
from ..services import library, media
from ..services.footage import downloader, scan

router = APIRouter(prefix="/api/footage", tags=["footage"])


class YouTubeIngestRequest(BaseModel):
    url: str


@router.get("", response_model=list[library.AssetRef])
async def list_footage() -> list[library.AssetRef]:
    return library.list_assets(library.FOOTAGE_KIND)


@router.post("/upload", response_model=library.AssetRef)
async def upload_footage(later: BackgroundTasks, file: UploadFile = File(...)) -> library.AssetRef:
    settings = get_settings()
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in settings.footage_extensions:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported footage type '{suffix or 'unknown'}'",
        )
    record = await asyncio.to_thread(
        library.save_upload_stream,
        library.FOOTAGE_KIND,
        file.filename or "clip.mp4",
        file.file,
        file.content_type or "application/octet-stream",
    )
    if record is None:
        raise HTTPException(status_code=400, detail="That file is empty")
    info = await asyncio.to_thread(media.probe_video, record.path)
    if info is None:
        library.delete_asset(library.FOOTAGE_KIND, record.id)
        raise HTTPException(
            status_code=415, detail="That file has no video Onbeat can read. Try exporting it as an MP4."
        )
    later.add_task(scan.scan_asset, record.id, record.path)
    return record


@router.post("/youtube", response_model=library.AssetRef)
async def ingest_youtube_footage(req: YouTubeIngestRequest, later: BackgroundTasks) -> library.AssetRef:
    """Download a YouTube video via yt-dlp and register it in the footage library."""
    try:
        record = await asyncio.to_thread(downloader.download_youtube_video, req.url)
    except downloader.DownloadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    later.add_task(scan.scan_asset, record.id, record.path)
    return record


@router.delete("/{asset_id}")
async def delete_footage(asset_id: str) -> dict[str, bool]:
    """Delete a footage asset and its sidecar metadata from disk."""
    success = library.delete_asset(library.FOOTAGE_KIND, asset_id)
    if not success:
        raise HTTPException(status_code=404, detail="Footage asset not found")
    return {"ok": True}


@router.get("/{asset_id}/thumb")
async def footage_thumb(asset_id: str) -> FileResponse:
    """A still from the clip. Works for codecs the browser can't play."""
    asset = library.load_asset(library.FOOTAGE_KIND, asset_id)
    if asset is None or not Path(asset.path).is_file():
        raise HTTPException(status_code=404, detail="Footage asset not found")
    thumb = library.thumb_path(asset_id)
    if not thumb.exists():
        seconds = await asyncio.to_thread(media.duration, asset.path) or 0.0
        if not await asyncio.to_thread(media.thumbnail, asset.path, thumb, seconds):
            raise HTTPException(status_code=404, detail="No picture in that clip")
    return FileResponse(thumb, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=31536000"})


@router.get("/{asset_id}/file")
async def footage_file(asset_id: str) -> FileResponse:
    """Stream a clip (thumbnails/previews in the Footage step; Range-capable)."""
    asset = library.load_asset(library.FOOTAGE_KIND, asset_id)
    if asset is None or not Path(asset.path).is_file():
        raise HTTPException(status_code=404, detail="Footage asset not found")
    return FileResponse(asset.path, media_type=asset.mime or "video/mp4")
