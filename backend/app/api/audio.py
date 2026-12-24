"""Audio endpoints: upload, analysis job start, analysis poll."""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..core.config import get_settings
from ..models.timeline import CamelModel
from ..services import library
from ..services.audio import analysis
from ..services.audio.transcriber import Word

router = APIRouter(prefix="/api/audio", tags=["audio"])


class AnalyzeRequest(CamelModel):
    separate_vocals: bool = True
    language: str | None = None


class BeatOut(CamelModel):
    index: int
    time: float
    bpm: float
    is_downbeat: bool = False


class WordOut(CamelModel):
    text: str
    start: float
    end: float


class AnalysisResult(CamelModel):
    id: str
    status: str
    error: str | None = None
    stage: str = "beats"
    progress: float = 0.0
    warning: str | None = None
    voiced: list[tuple[float, float]] = Field(default_factory=list)
    beats: list[BeatOut] = Field(default_factory=list)
    words: list[WordOut] = Field(default_factory=list)
    bpm: float | None = None
    duration: float | None = None


@router.post("/upload", response_model=library.AssetRef)
async def upload_audio(file: UploadFile = File(...)) -> library.AssetRef:
    settings = get_settings()
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in settings.audio_extensions:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported audio type '{suffix or 'unknown'}'",
        )
    record = await asyncio.to_thread(
        library.save_upload_stream,
        library.AUDIO_KIND,
        file.filename or "audio.bin",
        file.file,
        file.content_type or "application/octet-stream",
    )
    if record is None:
        raise HTTPException(status_code=400, detail="Empty upload")
    return record


@router.post("/{asset_id}/analyze", response_model=AnalysisResult)
async def analyze_audio(
    asset_id: str, body: AnalyzeRequest | None = None
) -> AnalysisResult:
    asset = library.load_asset(library.AUDIO_KIND, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Audio asset not found")
    req = body or AnalyzeRequest()
    job_id = analysis.create_analysis_job(
        asset.path,
        separate_vocals=req.separate_vocals,
        language=req.language,
    )
    return _to_result(job_id)


@router.get("/analyze/{job_id}", response_model=AnalysisResult)
async def get_analysis(job_id: str) -> AnalysisResult:
    if analysis.get_analysis_job(job_id) is None:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    return _to_result(job_id)


def _to_result(job_id: str) -> AnalysisResult:
    job = analysis.get_analysis_job(job_id)
    assert job is not None
    return AnalysisResult(
        id=job.id,
        status=job.status,
        error=job.error,
        stage=job.stage,
        progress=job.progress,
        warning=job.warning,
        voiced=[(v[0], v[1]) for v in job.voiced],
        beats=[BeatOut(**b) for b in job.beats],
        words=[WordOut(**w) for w in job.words],
        bpm=job.bpm,
        duration=job.duration,
    )


class AlignRequest(CamelModel):
    """Typed lyrics for ``[start, end]`` of the song (seconds)."""

    text: str
    start: float
    end: float
    heard: list[WordOut] = Field(default_factory=list)
    language: str | None = None


@router.post("/{asset_id}/align", response_model=list[WordOut])
async def align_typed_lyrics(asset_id: str, req: AlignRequest) -> list[WordOut]:
    """Work out when each typed word is sung."""
    asset = library.load_asset(library.AUDIO_KIND, asset_id)
    if asset is None or not Path(asset.path).is_file():
        raise HTTPException(status_code=404, detail="Audio asset not found")
    if req.end - req.start < 0.2:
        raise HTTPException(status_code=400, detail="That part of the song is too short")
    heard = [Word(w.text, w.start, w.end) for w in req.heard]
    try:
        words = await asyncio.to_thread(
            analysis.align_typed, asset.path, req.text, req.start, req.end, heard, req.language
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Couldn't match those lyrics to the song: {exc}") from exc
    return [WordOut(text=w.text, start=w.start, end=w.end) for w in words]


@router.get("/{asset_id}/file")
async def audio_file(asset_id: str) -> FileResponse:
    """Stream the uploaded song to the browser (players in the Song and Lyrics
    steps). FileResponse answers Range requests, so seeking works."""
    asset = library.load_asset(library.AUDIO_KIND, asset_id)
    if asset is None or not Path(asset.path).is_file():
        raise HTTPException(status_code=404, detail="Audio asset not found")
    return FileResponse(asset.path, media_type=asset.mime or "audio/mpeg", filename=asset.filename)
