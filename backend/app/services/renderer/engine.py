"""FFmpeg render engine.

Plans and executes a render: writes the ASS karaoke file, probes source
durations, compiles the command via ``filter_builder``, runs ffmpeg with
progress reporting, and returns the artifact path.

Phase 2 scope lock (Option A): a render always targets the **single active
scene** (``timeline.scenes[0]``); multi-scene exports are deferred.
"""

from __future__ import annotations

import re
import subprocess
import uuid
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ...core.config import get_settings
from ...models.timeline import LyricTrack, Scene, Timeline
from ..compiler.ass_generator import write_ass
from ..compiler.filter_builder import build_ffmpeg_command, flatten_scene
from ..fonts import render_fonts_dir


class RenderError(RuntimeError):
    pass


def default_resolver(src: str) -> str:
    """Resolve a clip ``src`` to a filesystem path.

    Absolute paths pass through; relative paths are looked up under the
    storage upload directories (audio then footage then uploads root).
    """
    path = Path(src)
    if path.is_absolute() and path.exists():
        return str(path)
    settings = get_settings()
    for base in (
        settings.audio_upload_dir,
        settings.footage_upload_dir,
        settings.upload_dir,
    ):
        candidate = base / path
        if candidate.exists():
            return str(candidate)
    return str(path)


def ffprobe_duration(path: str | Path) -> float | None:
    settings = get_settings()
    try:
        proc = subprocess.run(
            [
                settings.ffprobe_bin,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    value = proc.stdout.strip() if proc.returncode == 0 else ""
    try:
        return float(value) if value else None
    except ValueError:
        return None


def probe_source_durations(timeline: Timeline, scene: Scene) -> dict[str, float]:
    """Map ``clip.src`` -> probed source duration (seconds) for a scene."""
    durations: dict[str, float] = {}
    spans = flatten_scene(timeline, scene, resolver=default_resolver)
    for span in spans:
        if span.clip.src in durations:
            continue
        duration = ffprobe_duration(span.src)
        if duration is not None:
            durations[span.clip.src] = duration
    return durations


#: Windows caps a command line at 32,767 chars; long songs (many clips and
#: beats) exceed it, so the filter graph goes in a file well before that.
GRAPH_INLINE_LIMIT = 8000


@lru_cache(maxsize=4)
def ffmpeg_major(ffmpeg: str) -> int:
    try:
        out = subprocess.run([ffmpeg, "-version"], capture_output=True, text=True, timeout=15).stdout
        m = re.search(r"ffmpeg version n?(\d+)", out)
        return int(m.group(1)) if m else 0
    except (OSError, subprocess.TimeoutExpired):
        return 0


def graph_from_file(cmd: list[str], graph: str, workdir: Path, ffmpeg: str) -> list[str]:
    """Move a long ``-filter_complex`` into a file next to the render.

    ffmpeg 7+ reads it with ``-/filter_complex <file>``; older builds with
    ``-filter_complex_script``.
    """
    if len(" ".join(cmd)) <= GRAPH_INLINE_LIMIT or "-filter_complex" not in cmd:
        return cmd
    path = workdir / "graph.txt"
    path.write_text(graph, encoding="utf-8")
    i = cmd.index("-filter_complex")
    flag = "-/filter_complex" if ffmpeg_major(ffmpeg) >= 7 else "-filter_complex_script"
    return cmd[:i] + [flag, str(path)] + cmd[i + 2 :]


@dataclass
class RenderPlan:
    cmd: list[str]
    ass_path: Path
    output_path: Path
    duration: float
    filter_complex: str
    scene: Scene


def plan_render(
    timeline: Timeline,
    *,
    output_path: str | Path | None = None,
    workdir: str | Path | None = None,
    probe: bool = True,
    quality: str = "final",
) -> RenderPlan:
    """Compile ``timeline`` into an executable ``RenderPlan`` (no ffmpeg run)."""
    settings = get_settings()
    if not timeline.scenes:
        raise RenderError("Timeline has no scenes to render")
    scene = timeline.scenes[0]

    token = uuid.uuid4().hex[:8]
    workdir = Path(workdir or settings.temp_dir / f"render-{token}")
    workdir.mkdir(parents=True, exist_ok=True)
    output_path = Path(output_path or settings.output_dir / f"onbeat-{token}.mp4")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    lyric_track = (
        scene.lyric_tracks[0] if scene.lyric_tracks else LyricTrack(id="lyrics")
    )
    ass_path = workdir / "lyrics.ass"
    write_ass(timeline, scene, lyric_track, ass_path)

    source_durations = probe_source_durations(timeline, scene) if probe else None
    result = build_ffmpeg_command(
        timeline,
        scene,
        resolver=default_resolver,
        ass_path=ass_path,
        output_path=output_path,
        source_durations=source_durations,
        ffmpeg=settings.ffmpeg_bin,
        quality=quality,
        fonts_dir=render_fonts_dir(workdir),
    )
    cmd = graph_from_file(result.cmd, result.filter_complex, workdir, settings.ffmpeg_bin)
    return RenderPlan(
        cmd=cmd,
        ass_path=ass_path,
        output_path=output_path,
        duration=result.duration,
        filter_complex=result.filter_complex,
        scene=scene,
    )


def run_render(plan: RenderPlan, on_progress=None) -> Path:
    """Execute ``plan`` via ffmpeg, reporting progress 0..1.

    Returns the rendered artifact path on success, raises ``RenderError`` on
    failure.
    """
    cmd = list(plan.cmd)
    cmd.insert(-1, "-progress")
    cmd.insert(-1, "pipe:1")
    cmd.insert(-1, "-nostats")
    cmd.insert(-1, "-loglevel")
    cmd.insert(-1, "error")

    duration = plan.duration or 0.0
    progress_re = re.compile(r"out_time_ms=(\d+)")
    lines: list[str] = []

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        raise RenderError(f"Failed to launch ffmpeg: {exc}") from exc

    assert proc.stdout is not None
    for line in proc.stdout:
        line = line.rstrip("\n")
        if not line:
            continue
        lines.append(line)
        match = progress_re.search(line)
        if match and duration > 0:
            progress = min(1.0, int(match.group(1)) / 1_000_000 / duration)
            if on_progress is not None:
                on_progress(progress)
    proc.wait()

    if proc.returncode != 0 or not plan.output_path.exists():
        tail = "\n".join(lines[-20:])
        raise RenderError(f"ffmpeg exited with code {proc.returncode}:\n{tail}")
    if on_progress is not None:
        on_progress(1.0)
    return plan.output_path
