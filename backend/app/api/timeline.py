"""Timeline endpoints: template catalog, generation, validation, render."""

from __future__ import annotations

import asyncio
import re
import uuid
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..core.config import get_settings
from ..core.database import get_db
from ..models.db_models import RenderRecord
from ..models.timeline import CamelModel, Timeline, ValidationResult
from ..services import library, media, renders
from ..services.compiler.lyric_presets import PRESETS
from ..services.compiler.validation import validate_timeline
from ..services.renderer.engine import (
    RenderError,
    plan_render,
    run_render,
)
from ..templates.base import (
    TEMPLATES,
    Beat,
    Canvas,
    ClipAsset,
    TemplateContext,
    Word,
    list_template_info,
)

router = APIRouter(prefix="/api/timeline", tags=["timeline"])


# ── template catalog / generation ──────────────────────────────────────────


@router.get("/templates")
async def templates() -> list[dict[str, Any]]:
    return list_template_info()


class TemplateRequest(CamelModel):
    template: str
    params: dict[str, Any] = Field(default_factory=dict)


def _as_words(raw: Any) -> list[Word]:
    words: list[Word] = []
    if not isinstance(raw, list):
        return words
    for item in raw:
        if isinstance(item, dict):
            try:
                words.append(
                    Word(
                        text=str(item.get("text", "")),
                        start=float(item["start"]),
                        end=float(item["end"]),
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue
    return words


def _as_beats(raw: Any, bpm: float) -> list[Beat]:
    beats: list[Beat] = []
    if not isinstance(raw, list):
        return beats
    for index, item in enumerate(raw):
        if isinstance(item, (int, float)):
            beats.append(Beat(index=index, time=float(item), bpm=bpm))
        elif isinstance(item, dict):
            try:
                beats.append(
                    Beat(
                        index=int(item.get("index", index)),
                        time=float(item["time"]),
                        bpm=float(item.get("bpm", bpm)),
                        is_downbeat=bool(item.get("is_downbeat", False)),
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue
    return beats


def _build_context(params: dict[str, Any]) -> TemplateContext:
    settings = get_settings()
    canvas = Canvas(
        width=int(params.get("width", settings.default_width)),
        height=int(params.get("height", settings.default_height)),
        fps=int(params.get("fps", settings.default_fps)),
    )
    words = _as_words(params.get("words", []))
    bpm = float(params.get("bpm") or 0.0)
    beats = _as_beats(params.get("beats", []), bpm)

    clips: list[ClipAsset] = []
    for footage_id in params.get("footage_ids", []):
        asset = library.load_asset(library.FOOTAGE_KIND, footage_id)
        if asset is not None:
            info = media.probe_video(asset.path)
            clips.append(ClipAsset(id=asset.id, path=asset.path, duration=info.duration if info else 0.0))

    audio_path: str | None = None
    audio_id = params.get("audio_id")
    if audio_id:
        asset = library.load_asset(library.AUDIO_KIND, audio_id)
        if asset is not None:
            audio_path = asset.path

    merged = dict(params)
    if audio_path is not None:
        merged["audio_path"] = audio_path
    return TemplateContext(
        canvas=canvas,
        beat_grid=beats,
        lyric_words=words,
        footage_clips=clips,
        target_duration=float(params.get("target_duration", 15.0)),
        params=merged,
    )


@router.post("/generate", response_model=Timeline)
async def generate(req: TemplateRequest) -> Timeline:
    template = TEMPLATES.get(req.template)
    if template is None:
        raise HTTPException(
            status_code=404, detail=f"Unknown template '{req.template}'"
        )
    ctx = await asyncio.to_thread(_build_context, req.params)
    timeline = await asyncio.to_thread(template.render, ctx)
    # Keep the song's beats (in timeline time) so the render can hit them.
    if not timeline.beats and ctx.beat_grid:
        start = float(req.params.get("audio_start", 0.0))
        ends = [c.end or 0.0 for s in timeline.scenes for t in s.video_tracks for c in t.clips]
        length = max(ends, default=ctx.target_duration)
        timeline.beats = [
            round(b.time - start, 3) for b in ctx.beat_grid if 0.0 <= b.time - start <= length
        ]
    preset = req.params.get("lyric_preset") or PRESETS[0]
    if preset not in PRESETS:
        raise HTTPException(status_code=422, detail=f"Unknown lyric style '{preset}'")
    if preset:
        for scene in timeline.scenes:
            for track in scene.lyric_tracks:
                if track.style is not None:
                    track.style.preset = preset
    return timeline


# ── validation ─────────────────────────────────────────────────────────────


class ValidateRequest(CamelModel):
    timeline: Timeline
    beats: list[float] | None = None


@router.post("/validate", response_model=ValidationResult)
async def validate(req: ValidateRequest) -> ValidationResult:
    return validate_timeline(req.timeline, beats=req.beats)


# ── render ─────────────────────────────────────────────────────────────────


class RenderRequest(CamelModel):
    timeline: Timeline
    output_name: str | None = None
    quality: Literal["preview", "final"] = "final"


@router.post("/render", response_model=RenderRecord)
async def render(req: RenderRequest, db=Depends(get_db)) -> RenderRecord:
    job_id = uuid.uuid4().hex[:12]
    record = RenderRecord(
        id=job_id,
        project_id="default",
        timeline_json=req.timeline.model_dump_json(),
    )
    await renders.insert_render(db, record)
    asyncio.get_running_loop().create_task(
        _run_render_job(req.timeline, job_id, req.output_name, req.quality)
    )
    return record


async def _run_render_job(
    timeline: Timeline,
    job_id: str,
    output_name: str | None,
    quality: str = "final",
) -> None:
    settings = get_settings()
    async with renders_connection() as db:
        try:
            await _set_status(db, job_id, "running", 0.0)
            safe = re.sub(r"[^\w.-]+", "_", output_name or "onbeat") or "onbeat"
            output_path = settings.output_dir / f"{safe}-{job_id[:6]}.mp4"
            if quality == "preview":
                output_path = settings.cache_dir / "previews" / f"{job_id}.mp4"
                await asyncio.to_thread(_keep_newest, output_path.parent, 5)
            plan = await asyncio.to_thread(
                plan_render, timeline, output_path=output_path, quality=quality
            )

            loop = asyncio.get_running_loop()
            queue: asyncio.Queue[float] = asyncio.Queue()

            def on_progress(value: float) -> None:
                loop.call_soon_threadsafe(queue.put_nowait, value)

            task = asyncio.create_task(
                asyncio.to_thread(run_render, plan, on_progress=on_progress)
            )
            last_written = 0.0
            while True:
                done, _ = await asyncio.wait({task}, timeout=0.5)
                latest: float | None = None
                while not queue.empty():
                    latest = queue.get_nowait()
                if latest is not None and latest - last_written >= 0.01:
                    await _set_status(db, job_id, "running", latest)
                    last_written = latest
                if done:
                    break

            path = task.result()
            await _set_status(db, job_id, "done", 1.0, output_path=str(path))
        except RenderError as exc:
            await _set_status(db, job_id, "error", error=str(exc))
        except Exception as exc:  # noqa: BLE001 - persist any failure
            await _set_status(db, job_id, "error", error=str(exc))


def _keep_newest(folder: Path, count: int) -> None:
    """Previews are throwaway: keep the last few."""
    folder.mkdir(parents=True, exist_ok=True)
    files = sorted(folder.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in files[count - 1 :]:
        try:
            old.unlink()
        except OSError:  # still open in a player
            pass


class _RendersConnection:
    """Context manager yielding a dedicated aiosqlite connection for the job."""

    async def __aenter__(self):
        import aiosqlite

        settings = get_settings()
        self._db = await aiosqlite.connect(settings.db_path)
        self._db.row_factory = aiosqlite.Row
        return self._db

    async def __aexit__(self, *exc) -> None:
        await self._db.close()


def renders_connection() -> "_RendersConnection":
    return _RendersConnection()


async def _set_status(
    db,
    job_id: str,
    status: str,
    progress: float | None = None,
    output_path: str | None = None,
    error: str | None = None,
) -> None:
    await renders.update_render(
        db,
        job_id,
        status=status,
        progress=progress,
        output_path=output_path,
        error=error,
    )
