"""Audio analysis job runner (in-memory job store).

Runs separator -> transcriber -> beat detector as a background ``asyncio``
task. Results are held in memory; they are not meant to survive a restart.
Heavy model imports happen inside the worker threads, never at import time.
"""

from __future__ import annotations

import asyncio
import uuid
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
        job.status = "done"
    except Exception as exc:  # noqa: BLE001 - report any worker failure
        job.status = "error"
        job.error = str(exc)
