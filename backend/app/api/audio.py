"""Audio endpoints: upload, analysis job start, analysis poll."""

from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..core.config import get_settings
from ..models.timeline import CamelModel
from ..services import library, media, setup
from ..services.audio import analysis
from ..services.audio.transcriber import Word

router = APIRouter(prefix="/api/audio", tags=["audio"])


class ListenRequest(CamelModel):
    """The part of the song (seconds) to write the lyrics out for."""

    start: float = Field(ge=0)
    end: float
    #: Two-letter code; ``None`` works it out from the singing.
    language: str | None = Field(default=None, pattern=r"^[a-z]{2,3}$")
    hearing: Literal["standard", "best"] = "standard"


class BeatOut(CamelModel):
    index: int
    time: float
    bpm: float
    is_downbeat: bool = False
    strength: float = 0.0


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
    #: Where the loudest part starts.
    highlight: float | None = None
    #: Stretches whose lyrics have been written out; ``words`` and ``voiced`` cover these.
    heard: list[tuple[float, float]] = Field(default_factory=list)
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


def _song_path(asset_id: str) -> str:
    asset = library.load_asset(library.AUDIO_KIND, asset_id)
    if asset is None or not Path(asset.path).is_file():
        raise HTTPException(status_code=404, detail="Audio asset not found")
    return asset.path


@router.post("/{asset_id}/analyze", response_model=AnalysisResult)
async def analyze_audio(asset_id: str) -> AnalysisResult:
    """Find the beat. The lyrics come from ``/listen`` once a part is picked."""
    return _to_result(analysis.create_analysis_job(_song_path(asset_id)))


@router.post("/{asset_id}/listen", response_model=AnalysisResult)
async def listen_to_part(asset_id: str, req: ListenRequest) -> AnalysisResult:
    """Write out the lyrics of one part. Poll it like an analysis."""
    path = _song_path(asset_id)
    if req.end - req.start < 0.2:
        raise HTTPException(status_code=400, detail="That part of the song is too short")
    return _to_result(analysis.create_listen_job(path, req.start, req.end, req.language, req.hearing))


class HearingInfo(CamelModel):
    """Is the better listening model a good idea on this computer?"""

    gpu: str | None = None
    memory_gb: float = 0.0
    recommended: Literal["standard", "best"] = "standard"


@router.get("/hearing", response_model=HearingInfo)
async def hearing_info() -> HearingInfo:
    return await asyncio.to_thread(_hearing_info)


def _hearing_info() -> HearingInfo:
    # nvidia-smi answers at once; importing torch to ask takes seconds
    try:
        out = media.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"], timeout=10)
        name, memory = out.stdout.strip().splitlines()[0].rsplit(",", 1)
        gb = round(float(memory) / 1024, 1)
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return HearingInfo()
    return HearingInfo(gpu=name.strip(), memory_gb=gb, recommended="best" if gb >= 5.5 else "standard")


@router.post("/analyze/{job_id}/cancel", status_code=204)
async def cancel_analysis(job_id: str) -> None:
    job = analysis.get_analysis_job(job_id)
    if job is not None:
        job.cancelled = True


@router.get("/analyze/{job_id}", response_model=AnalysisResult)
async def get_analysis(job_id: str) -> AnalysisResult:
    if analysis.get_analysis_job(job_id) is None:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    return _to_result(job_id)


def _to_result(job_id: str) -> AnalysisResult:
    job = analysis.get_analysis_job(job_id)
    assert job is not None
    song = job.song
    return AnalysisResult(
        id=job.id,
        status=job.status,
        error=job.error,
        stage=job.stage,
        progress=job.progress,
        warning=job.warning,
        highlight=song.get("highlight"),
        heard=song.get("heard", []),
        voiced=song.get("voiced", []),
        beats=song.get("beats", []),
        words=song.get("words", []),
        bpm=song.get("bpm"),
        duration=song.get("duration"),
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
    path = _song_path(asset_id)
    if req.end - req.start < 0.2:
        raise HTTPException(status_code=400, detail="That part of the song is too short")
    if not setup.status()["ready"]:
        raise HTTPException(status_code=409, detail="The audio AI is still being installed. Your lyrics are kept, try again in a few minutes.")
    heard = [Word(w.text, w.start, w.end) for w in req.heard]
    try:
        words = await asyncio.to_thread(
            analysis.align_typed, path, req.text, req.start, req.end, heard, req.language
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
