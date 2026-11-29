"""Audio analysis job runner (in-memory job store).

Runs separator -> transcriber -> beat detector as a background ``asyncio``
task. Results are held in memory; they are not meant to survive a restart.
Heavy model imports happen inside the worker threads, never at import time.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import uuid
from pathlib import Path
from dataclasses import dataclass, field

from ...core.config import get_settings
from ..renderer.engine import ffprobe_duration
from .beat_detector import detect_beats
from .separator import separate_vocals
from .transcriber import transcribe_words


@dataclass
class AnalysisJob:
    id: str
    status: str = "queued"  # queued | running | done | error
    error: str | None = None
    beats: list[dict] = field(default_factory=list)
    words: list[dict] = field(default_factory=list)
    bpm: float | None = None
    duration: float | None = None


_JOBS: dict[str, AnalysisJob] = {}

#: Bump when separation/transcription/beat settings change, to invalidate caches.
CACHE_VERSION = "v1-htdemucs-whisper-small"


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
            job.status = "done"
            return
        analysis_path = asset_path
        if separate:
            analysis_path = await asyncio.to_thread(
                separate_vocals, asset_path, settings.temp_dir / f"analysis-{job_id}"
            )

        words = await asyncio.to_thread(
            transcribe_words, analysis_path, language=language
        )
        beats, bpm = await asyncio.to_thread(detect_beats, asset_path)

        job.words = [{"text": w.text, "start": w.start, "end": w.end} for w in words]
        job.beats = [{"index": b.index, "time": b.time, "bpm": b.bpm} for b in beats]
        job.bpm = bpm
        probed = await asyncio.to_thread(ffprobe_duration, asset_path)
        if probed is not None:
            job.duration = probed
        else:
            ends = [beat["time"] for beat in job.beats] + [w["end"] for w in job.words]
            job.duration = max(ends) if ends else 0.0
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(
            json.dumps(
                {
                    "words": job.words,
                    "beats": job.beats,
                    "bpm": job.bpm,
                    "duration": job.duration,
                }
            ),
            encoding="utf-8",
        )
        job.status = "done"
    except Exception as exc:  # noqa: BLE001 - report any worker failure
        job.status = "error"
        job.error = str(exc)
