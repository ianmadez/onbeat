"""Audio analysis job runner (in-memory job store).

Runs separator -> transcriber -> beat detector as a background ``asyncio``
task. Results are held in memory; they are not meant to survive a restart.
Heavy model imports happen inside the worker threads, never at import time.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
import uuid
from pathlib import Path
from dataclasses import dataclass, field

from ...core.config import get_settings
from ..renderer.engine import ffprobe_duration
from .beat_detector import detect_beats
from .separator import separate_vocals
from .transcriber import Word, align_lyrics, transcribe_words


@dataclass
class AnalysisJob:
    id: str
    status: str = "queued"  # queued | running | done | error
    error: str | None = None
    #: What it's doing now: beats | vocals | lyrics.
    stage: str = "beats"
    progress: float = 0.0  # within the lyrics stage
    #: Lyrics couldn't be written out; the song still works without them.
    warning: str | None = None
    beats: list[dict] = field(default_factory=list)
    words: list[dict] = field(default_factory=list)
    #: ``[start, end]`` stretches with vocals, to spot lyrics that were missed.
    voiced: list[list[float]] = field(default_factory=list)
    bpm: float | None = None
    duration: float | None = None


_JOBS: dict[str, AnalysisJob] = {}

#: Bump when separation/transcription/beat settings change, to invalidate caches.
CACHE_VERSION = "v2-htdemucs-whisper-small-windows"


def _file_hash(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _cache_path(asset_path: str, separate: bool, language: str | None) -> Path:
    key = f"{_file_hash(asset_path)}|{CACHE_VERSION}|{separate}|{language or 'auto'}"
    digest = hashlib.sha256(key.encode()).hexdigest()[:32]
    return get_settings().cache_dir / "analysis" / f"{digest}.json"


def vocals_path(asset_path: str) -> Path:
    """Where a song's vocal stem is kept, for timing typed lyrics later."""
    return get_settings().cache_dir / "vocals" / f"{_file_hash(asset_path)[:32]}.flac"


def _keep_vocals(stem: str | Path, asset_path: str) -> None:
    import soundfile as sf

    from . import voice

    target = vocals_path(asset_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f"{target.stem}.part.flac")
    sf.write(str(tmp), voice.load_mono(stem), voice.SR)
    tmp.replace(target)


def _voiced(path: str | Path) -> list[list[float]]:
    from . import voice

    return [list(r) for r in voice.voiced_regions(voice.loudness(voice.load_mono(path)))]


def align_typed(
    asset_path: str, text: str, start: float, end: float, heard: list[Word], language: str | None
) -> list[Word]:
    """Time the artist's own words; uses the vocal stem when there is one."""
    stem = vocals_path(asset_path)
    return align_lyrics(stem if stem.exists() else asset_path, text, start, end, heard, language)


def get_analysis_job(job_id: str) -> AnalysisJob | None:
    return _JOBS.get(job_id)


def create_analysis_job(
    asset_path: str,
    *,
    separate_vocals: bool = True,
    language: str | None = None,
) -> str:
    job = AnalysisJob(id=uuid.uuid4().hex[:12])
    _JOBS[job.id] = job
    asyncio.get_running_loop().create_task(
        _run(job.id, asset_path, separate_vocals, language)
    )
    return job.id


async def _run(
    job_id: str,
    asset_path: str,
    separate: bool,
    language: str | None,
) -> None:
    job = _JOBS[job_id]
    job.status = "running"
    try:
        settings = get_settings()
        cache = await asyncio.to_thread(_cache_path, asset_path, separate, language)
        if cache.exists():
            data = json.loads(cache.read_text(encoding="utf-8"))
            job.words, job.beats = data["words"], data["beats"]
            job.bpm, job.duration = data["bpm"], data["duration"]
            job.voiced = data.get("voiced", [])
            job.status = "done"
            return
        # Beats and length first: they're quick, and enough to carry on with.
        probed = await asyncio.to_thread(ffprobe_duration, asset_path)
        beats, bpm = await asyncio.to_thread(detect_beats, asset_path)
        job.beats = [{"index": b.index, "time": b.time, "bpm": b.bpm} for b in beats]
        job.bpm = bpm
        job.duration = probed if probed is not None else max([b["time"] for b in job.beats], default=0.0)

        # A song without readable lyrics is still a song: the artist can type them.
        try:
            stem: str | Path = asset_path
            if separate:
                job.stage = "vocals"
                work = settings.temp_dir / f"analysis-{job_id}"
                stem = await asyncio.to_thread(separate_vocals, asset_path, work)
                await asyncio.to_thread(_keep_vocals, stem, asset_path)
                stem = vocals_path(asset_path)
                shutil.rmtree(work, ignore_errors=True)
            job.stage = "lyrics"

            def on_progress(value: float) -> None:
                job.progress = value

            job.voiced = await asyncio.to_thread(_voiced, stem)
            words = await asyncio.to_thread(
                transcribe_words, stem, language=language, on_progress=on_progress
            )
            job.words = [{"text": w.text, "start": w.start, "end": w.end} for w in words]
        except Exception as exc:  # noqa: BLE001
            job.warning = f"Couldn't write out the lyrics ({exc}). You can type them in the Lyrics step."
            job.status = "done"  # not cached, so the next try starts fresh
            return
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(
            json.dumps(
                {
                    "words": job.words,
                    "beats": job.beats,
                    "bpm": job.bpm,
                    "duration": job.duration,
                    "voiced": job.voiced,
                }
            ),
            encoding="utf-8",
        )
        job.status = "done"
    except Exception as exc:  # noqa: BLE001 - report any worker failure
        job.status = "error"
        job.error = str(exc)
