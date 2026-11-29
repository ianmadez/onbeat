"""Font endpoints: installed list, Google Fonts search/install, user upload, file serving."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ..services import fonts

router = APIRouter(prefix="/api/fonts", tags=["fonts"])


@router.get("")
async def list_installed() -> list[dict]:
    return [fonts.as_dict(f) for f in await asyncio.to_thread(fonts.installed)]


@router.get("/catalog")
async def search_catalog(q: str = "", limit: int = 40, category: str = "") -> list[dict]:
    """Search Google Fonts. Works offline from the cached catalog."""
    return await asyncio.to_thread(fonts.search, q, max(1, min(limit, 200)), category)


@router.post("/install/{font_id}")
async def install_font(font_id: str) -> dict:
    try:
        return fonts.as_dict(await asyncio.to_thread(fonts.install, font_id))
    except fonts.FontError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/upload")
async def upload_font(file: UploadFile = File(...)) -> dict:
    try:
        font = await asyncio.to_thread(fonts.save_user_font, file.filename or "", file.file)
    except fonts.FontError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return fonts.as_dict(font)


@router.get("/file/{source}/{rel:path}")
async def font_file(source: str, rel: str) -> FileResponse:
    path = fonts.resolve_file(source, rel)
    if path is None:
        raise HTTPException(status_code=404, detail="Font not found")
    media = "font/otf" if path.suffix.lower() == ".otf" else "font/ttf"
    return FileResponse(path, media_type=media, headers={"Cache-Control": "public, max-age=31536000"})
