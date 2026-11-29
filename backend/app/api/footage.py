"""Footage endpoints: list library, upload clips, and ingest from YouTube."""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..core.config import get_settings
from ..services import library
from ..services.footage import downloader

router = APIRouter(prefix="/api/footage", tags=["footage"])


class YouTubeIngestRequest(BaseModel):
    url: str


@router.get("", response_model=list[library.AssetRef])
async def list_footage() -> list[library.AssetRef]:
    return library.list_assets(library.FOOTAGE_KIND)


@router.post("/upload", response_model=library.AssetRef)
async def upload_footage(file: UploadFile = File(...)) -> library.AssetRef:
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
        raise HTTPException(status_code=400, detail="Empty upload")
    return record


@router.post("/youtube", response_model=library.AssetRef)
async def ingest_youtube_footage(req: YouTubeIngestRequest) -> library.AssetRef:
    """Download a YouTube video via yt-dlp and register it in the footage library."""
    try:
        return await asyncio.to_thread(downloader.download_youtube_video, req.url)
    except downloader.DownloadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/{asset_id}")
async def delete_footage(asset_id: str) -> dict[str, bool]:
    """Delete a footage asset and its sidecar metadata from disk."""
    success = library.delete_asset(library.FOOTAGE_KIND, asset_id)
    if not success:
        raise HTTPException(status_code=404, detail="Footage asset not found")
    return {"ok": True}


@router.get("/{asset_id}/file")
async def footage_file(asset_id: str) -> FileResponse:
    """Stream a clip (thumbnails/previews in the Footage step; Range-capable)."""
    asset = library.load_asset(library.FOOTAGE_KIND, asset_id)
    if asset is None or not Path(asset.path).is_file():
        raise HTTPException(status_code=404, detail="Footage asset not found")
    return FileResponse(asset.path, media_type=asset.mime or "video/mp4")
