"""Timeline endpoints: template catalog, generation, validation, render."""

from __future__ import annotations

import asyncio
import hashlib
import re
import uuid
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..core.config import get_settings
from ..core.database import get_db
from ..models.db_models import RenderRecord
from ..models.timeline import CamelModel, Timeline, ValidationResult
from ..services import library, media, renders
from ..services.compiler.lyric_presets import PRESETS
from ..services.footage import scan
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
                        font=str(item["font"]) if item.get("font") else None,
                        big=bool(item.get("big")),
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
                        strength=float(item.get("strength") or 0.0),
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue
    return beats


#: "Shape" setting -> frame size.
FORMATS = {"9:16": (1080, 1920), "1:1": (1080, 1080), "16:9": (1920, 1080)}


def _moments(raw: Any, asset_id: str) -> tuple[tuple[float, float], ...]:
    """The stretches of one clip the artist marked as favourites."""
    out = []
    for item in raw.get(asset_id) or [] if isinstance(raw, dict) else []:
        try:
            a, b = float(item[0]), float(item[1])
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if b > a >= 0:
            out.append((a, b))
    return tuple(sorted(out))


def _build_context(params: dict[str, Any]) -> TemplateContext:
    settings = get_settings()
    shape = FORMATS.get(str(params.get("format")), (settings.default_width, settings.default_height))
    canvas = Canvas(
        width=int(params.get("width", shape[0])),
        height=int(params.get("height", shape[1])),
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
            length = info.duration if info else 0.0
            spans = _moments(params.get("moments"), footage_id)
            if not spans and length:
                spans = tuple(scan.usable_spans(asset.id, asset.path, length))
            clips.append(ClipAsset(id=asset.id, path=asset.path, duration=length, spans=spans))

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
    return await asyncio.to_thread(_generate, template, req.params)


def _generate(template: Any, params: dict[str, Any]) -> Timeline:
    ctx = _build_context(params)
    timeline = template.render(ctx)
    # Keep the song's beats (in timeline time) so the render can hit them.
    if not timeline.beats and ctx.beat_grid:
        start = float(params.get("audio_start", 0.0))
        ends = [c.end or 0.0 for s in timeline.scenes for t in s.video_tracks for c in t.clips]
        length = max(ends, default=ctx.target_duration)
        timeline.beats = [
            round(b.time - start, 3) for b in ctx.beat_grid if 0.0 <= b.time - start <= length
        ]
    preset = params.get("lyric_preset") or PRESETS[0]
    if preset not in PRESETS:
        raise HTTPException(status_code=422, detail=f"Unknown lyric style '{preset}'")
    if preset:
        for scene in timeline.scenes:
            for track in scene.lyric_tracks:
                if track.style is not None:
                    track.style.preset = preset
                    track.style.palette = _palette(params.get("palette"))
    return timeline


def _palette(raw: Any) -> list[str] | None:
    """``[text, highlight, outline]``; anything that isn't a colour is left to the look."""
    if not isinstance(raw, list) or not any(raw):
        return None
    return [c if isinstance(c, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", c) else "" for c in [*raw, "", "", ""][:3]]


# ── look previews ──────────────────────────────────────────────────────────

#: Bump when the looks change, so old previews aren't reused.
LOOK_VERSION = 1
LOOK_SECONDS = 3.0
LOOKS_KEPT = 60


class LookOut(CamelModel):
    id: str


def _looks_dir() -> Path:
    return get_settings().cache_dir / "looks"


def look_window(words: list[Word], start: float, length: float) -> float:
    """Start of the ``LOOK_SECONDS`` with the most words in the chosen part."""
    inside = [w for w in words if start <= w.start < start + length]
    last = max(start, start + length - LOOK_SECONDS)
    options = [min(max(start, w.start - 0.1), last) for w in inside] or [start]
    return max(options, key=lambda t: (sum(t <= w.start and w.end <= t + LOOK_SECONDS for w in inside), -t))


@router.post("/look", response_model=LookOut)
async def look_preview(req: TemplateRequest) -> LookOut:
    """A tiny real render of a look on the artist's own words and footage."""
    template = TEMPLATES.get(req.template)
    if template is None:
        raise HTTPException(status_code=404, detail=f"Unknown template '{req.template}'")
    try:
        return LookOut(id=await asyncio.to_thread(_render_look, template, req.params))
    except RenderError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _render_look(template: Any, raw: dict[str, Any]) -> str:
    start, length = float(raw.get("audio_start") or 0.0), float(raw.get("target_duration") or 15.0)
    at = look_window(_as_words(raw.get("words")), start, length)
    params = {**raw, "audio_start": at, "target_duration": min(LOOK_SECONDS, length), "footage_ids": (raw.get("footage_ids") or [])[:1]}
    timeline = _generate(template, params)
    timeline.audio = None
    key = hashlib.sha256(f"{LOOK_VERSION}|{timeline.model_dump_json()}".encode()).hexdigest()[:24]
    out = _looks_dir() / f"{key}.mp4"
    if not out.exists():
        _keep_newest(out.parent, LOOKS_KEPT)
        run_render(plan_render(timeline, output_path=out, quality="look"))
    return key


@router.get("/look/{look_id}")
async def look_file(look_id: str) -> FileResponse:
    path = _looks_dir() / f"{look_id}.mp4"
    if not re.fullmatch(r"[0-9a-f]{24}", look_id) or not path.is_file():
        raise HTTPException(status_code=404, detail="Preview not found")
    return FileResponse(path, media_type="video/mp4", headers={"Cache-Control": "public, max-age=31536000"})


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
