"""Render engine: runs the footage pieces, then the final pass.

1. ``plan_render``  timeline -> shots -> pieces, plus the lyric file and fonts.
2. ``run_render``   pieces in parallel -> joined -> lyrics and song on top.

Every file is checked before it's used and the MP4 only appears in the output
folder once it's complete, so a failed render never leaves a broken video.
A render always targets ``timeline.scenes[0]``.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

from ...core.config import get_settings
from ...models.timeline import LyricTrack, Scene, Timeline
from .. import media
from ..compiler.ass_generator import write_ass
from ..compiler.filter_builder import final_command, flatten_scene, shots_from
from ..compiler.pieces import Piece, piece_command, plan_pieces
from ..fonts import fonts_for_render

#: One render at a time: two would fight over the same CPU and both crawl.
_RENDERING = threading.Lock()
#: Share of the progress bar the footage gets; the final pass has the rest.
FOOTAGE_SHARE = 0.65


class RenderError(RuntimeError):
    pass


def default_resolver(src: str) -> str:
    """Resolve a clip ``src`` to an absolute path.

    Absolute paths pass through; relative ones are looked up under the storage
    upload folders.
    """
    path = Path(src)
    if path.is_absolute():
        return str(path)
    settings = get_settings()
    for base in (settings.audio_upload_dir, settings.footage_upload_dir, settings.upload_dir):
        if (base / path).exists():
            return str((base / path).resolve())
    return str(path)


def ffprobe_duration(path: str | Path) -> float | None:
    return media.duration(path)


@dataclass
class RenderPlan:
    timeline: Timeline
    scene: Scene
    pieces: list[Piece]
    frames: int
    width: int
    height: int
    fps: int
    workdir: Path
    ass_path: Path
    output_path: Path
    quality: str
    has_audio: bool

    @property
    def duration(self) -> float:
        return self.frames / self.fps


def plan_render(
    timeline: Timeline,
    *,
    output_path: str | Path | None = None,
    workdir: str | Path | None = None,
    quality: str = "final",
) -> RenderPlan:
    """Check the inputs and lay out the work. No encoding happens here."""
    settings = get_settings()
    if not timeline.scenes:
        raise RenderError("There's nothing to render yet. Build the edit first.")
    scene = timeline.scenes[0]
    fps = timeline.fps or 30

    spans = flatten_scene(timeline, scene, default_resolver)
    if not spans:
        raise RenderError("There's no footage in this video. Add at least one clip.")
    lengths: dict[str, float] = {}
    for span in spans:
        if span.clip.src in lengths:
            continue
        info = media.probe_video(span.src) if span.clip.src and Path(span.src).is_file() else None
        if info is None:
            name = span.clip.name or Path(span.src).name or "a clip"
            raise RenderError(
                f"One of your clips can't be read ({name}). It may have been deleted or damaged. "
                "Remove it in the Footage step and add it again."
            )
        lengths[span.clip.src] = info.duration
    pieces = plan_pieces(shots_from(spans, fps, {k: v for k, v in lengths.items() if v > 0}), fps)
    if not pieces:
        raise RenderError("The part you picked is too short to make a video.")

    has_audio = False
    if timeline.audio is not None and not timeline.audio.muted:
        if not media.has_audio(default_resolver(timeline.audio.src)):
            raise RenderError("Your song can't be read. Add it again in the Song step.")
        has_audio = True

    token = uuid.uuid4().hex[:8]
    workdir = Path(workdir or settings.temp_dir / f"render-{token}").resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    output_path = Path(output_path or settings.output_dir / f"onbeat-{token}.mp4").resolve()

    # Lyrics are laid out at full size; libass scales them to the frame.
    lyrics = scene.lyric_tracks[0] if scene.lyric_tracks else LyricTrack(id="lyrics")
    families = [lyrics.style.font_family]
    families += [w.font_family for line in lyrics.lines for w in line.words if w.font_family]
    ass_path = workdir / "lyrics.ass"
    write_ass(timeline, scene, lyrics, ass_path, font_names=fonts_for_render(families, workdir / "fonts"))

    width, height = timeline.scene_size(scene)
    if quality == "preview":
        width, height = width // 2, height // 2
    elif quality == "look":
        width, height = width // 4, height // 4
    return RenderPlan(
        timeline=timeline,
        scene=scene,
        pieces=pieces,
        frames=sum(p.frames for p in pieces),
        width=width // 2 * 2,
        height=height // 2 * 2,
        fps=fps,
        workdir=workdir,
        ass_path=ass_path,
        output_path=output_path,
        quality=quality,
        has_audio=has_audio,
    )


def count_frames(path: Path) -> int:
    """Frames in an MP4 (read from its index, no decoding)."""
    out = media.run([
        get_settings().ffprobe_bin, "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=nb_frames", "-of", "csv=p=0", str(path),
    ]).stdout  # fmt: skip
    match = re.search(r"\d+", out)
    return int(match.group()) if match else 0


def _render_piece(plan: RenderPlan, index: int, threads: int) -> Path:
    piece = plan.pieces[index]
    out = plan.workdir / f"p{index:05d}.mp4"
    problem = ""
    # Second try starts the clip from the top: some files can't be entered at
    # every point, and any footage beats a failed video.
    from_top = replace(
        piece,
        a=replace(piece.a, source_in=0.5 if (piece.a.available or 0) > 2 else 0.0),
        b=replace(piece.b, source_in=0.5 if (piece.b.available or 0) > 2 else 0.0) if piece.b else None,
    )
    for attempt in (piece, from_top):
        cmd = piece_command(
            attempt,
            out,
            width=plan.width,
            height=plan.height,
            fps=plan.fps,
            beats=plan.timeline.beats,
            beat_effect=plan.timeline.beat_effect,
            ffmpeg=get_settings().ffmpeg_bin,
            threads=threads,
        )
        try:
            proc = media.run(cmd, timeout=600)
        except subprocess.TimeoutExpired:
            problem = "timed out"
            continue
        except OSError as exc:
            raise RenderError(f"The video engine (ffmpeg) couldn't start: {exc}") from exc
        got = count_frames(out) if proc.returncode == 0 and out.exists() else 0
        if got == piece.frames:
            return out
        problem = proc.stderr.strip()[-600:] or f"{got} of {piece.frames} frames"
    raise RenderError(f"Couldn't use the footage at {piece.start / plan.fps:.1f}s.\n{problem}")


_EXPORTS: list[Path] = []  # videos being made, or waiting their turn


def exporting() -> bool:
    return bool(_EXPORTS)


def run_render(plan: RenderPlan, on_progress=None) -> Path:
    """Execute ``plan``, reporting progress 0..1. Returns the finished MP4."""
    if plan.quality != "final":
        return _run_alone(plan, on_progress)
    _EXPORTS.append(plan.output_path)
    try:
        return _run_alone(plan, on_progress)
    finally:
        _EXPORTS.remove(plan.output_path)


def _run_alone(plan: RenderPlan, on_progress) -> Path:
    with _RENDERING:
        try:
            return _run(plan, on_progress or (lambda _value: None))
        finally:
            shutil.rmtree(plan.workdir, ignore_errors=True)


def _run(plan: RenderPlan, report) -> Path:
    cores = os.cpu_count() or 4
    workers = max(1, min(4, cores // 3, len(plan.pieces)))
    done = 0
    lock = threading.Lock()
    failed = threading.Event()

    def job(index: int) -> Path | None:
        nonlocal done
        if failed.is_set():
            return None
        try:
            out = _render_piece(plan, index, max(2, cores // workers // 2))
        except Exception:
            failed.set()
            raise
        with lock:
            done += plan.pieces[index].frames
            report(FOOTAGE_SHARE * done / plan.frames)
        return out

    with ThreadPoolExecutor(workers) as pool:
        futures = [pool.submit(job, i) for i in range(len(plan.pieces))]
    errors = [e for f in futures if (e := f.exception()) is not None]
    if errors:
        raise errors[0]
    files = [f.result() for f in futures]
    (plan.workdir / "pieces.txt").write_text("".join(f"file '{f.name}'\n" for f in files), encoding="utf-8")

    draft = plan.workdir / "final.mp4"
    cmd = final_command(
        plan.timeline,
        frames=plan.frames,
        resolver=default_resolver,
        output_path=draft.name,
        quality=plan.quality,
        ffmpeg=get_settings().ffmpeg_bin,
        has_audio=plan.has_audio,
    )
    cmd[1:1] = ["-v", "error", "-nostats", "-progress", "pipe:1"]
    lines: list[str] = []
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=plan.workdir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        raise RenderError(f"The video engine (ffmpeg) couldn't start: {exc}") from exc
    assert proc.stdout is not None
    for line in proc.stdout:
        line = line.strip()
        if m := re.fullmatch(r"frame=\s*(\d+)", line):
            report(min(0.99, FOOTAGE_SHARE + (1 - FOOTAGE_SHARE) * int(m[1]) / plan.frames))
        elif line and not re.fullmatch(r"\w+=.*", line):
            lines.append(line)
    proc.wait()
    got = count_frames(draft) if proc.returncode == 0 and draft.exists() else 0
    if got != plan.frames:
        detail = "\n".join(lines[-15:]) or f"{got} of {plan.frames} frames, code {proc.returncode}"
        raise RenderError(f"Couldn't finish the video.\n{detail}")
    plan.output_path.parent.mkdir(parents=True, exist_ok=True)
    os.replace(draft, plan.output_path)
    report(1.0)
    return plan.output_path
