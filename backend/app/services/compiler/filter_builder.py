"""Timeline -> shots, and the final ffmpeg pass (lyrics + song on the footage).

The footage itself is compiled in ``pieces.py``; ``engine.py`` runs both.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from ...models.timeline import AudioTrack, Clip, Scene, Timeline
from .pieces import Shot

#: Length of a clip that doesn't say when it ends.
DEFAULT_DURATION = 16.0

PathResolver = Callable[[str], str]


@dataclass
class ClipSpan:
    """A resolved clip: absolute timeline span plus source window."""

    clip: Clip
    src: str
    start: float
    end: float
    source_in: float


def db_to_volume(db: float) -> float:
    return 10.0 ** (db / 20.0)


def flatten_scene(timeline: Timeline, scene: Scene, resolver: PathResolver) -> list[ClipSpan]:
    """Every clip in ``scene`` with absolute times, in order."""
    spans: list[ClipSpan] = []
    for track in scene.video_tracks:
        for clip in track.clips:
            start = max(0.0, float(clip.start))
            end = float(clip.end) if clip.end is not None else start + DEFAULT_DURATION
            spans.append(
                ClipSpan(clip, resolver(clip.src), start, max(end, start), max(0.0, float(clip.source_in)))
            )
    spans.sort(key=lambda s: s.start)
    return spans


def shots_from(
    spans: list[ClipSpan], fps: int, source_durations: dict[str, float] | None = None
) -> list[Shot]:
    """Clips as whole-frame shots that touch: a gap is filled by the shot before
    it, an overlap is cut where the next shot starts."""
    if not spans:
        return []
    durations = source_durations or {}
    marks = [round(s.start * fps) for s in spans] + [round(max(s.end for s in spans) * fps)]
    marks[0] = 0
    shots: list[Shot] = []
    for i, span in enumerate(spans):
        clip = span.clip
        available = durations.get(clip.src)
        if clip.source_out is not None:
            out = float(clip.source_out)
            available = out if available is None else min(out, available)
        moving = clip.transition is not None and clip.transition.duration > 1e-6
        shots.append(
            Shot(
                src=span.src,
                start=marks[i],
                end=max(marks[i], marks[i + 1]),
                source_in=span.source_in,
                available=available,
                rate=clip.playback_rate if clip.playback_rate and clip.playback_rate > 0 else 1.0,
                transition=clip.transition.type if moving else None,
                transition_frames=round(clip.transition.duration * fps) if moving else 0,
                clip_id=clip.id,
            )
        )
    return [s for s in shots if s.frames > 0]


def audio_chain(bed: AudioTrack, seconds: float) -> str:
    """The song, exactly as long as the video, with a soft start and end."""
    fade = min(0.25, seconds / 4)
    return (
        f"aresample=48000:async=1:first_pts=0,volume={db_to_volume(bed.volume_db):.6f},"
        "alimiter=limit=0.97:level=disabled,"
        f"apad,atrim=end={seconds:.4f},"
        f"afade=t=in:d=0.02,afade=t=out:st={seconds - fade:.4f}:d={fade:.4f}"
    )


def final_command(
    timeline: Timeline,
    *,
    frames: int,
    resolver: PathResolver,
    output_path: str | Path,
    quality: str = "final",
    ffmpeg: str = "ffmpeg",
    has_audio: bool = True,
) -> list[str]:
    """Join the pieces, draw the lyrics, add the song.

    Runs *inside* the work folder and uses bare file names there, so no Windows
    path ever has to survive ffmpeg's filter escaping.
    """
    fps = timeline.fps or 30
    seconds = frames / fps
    cmd = [ffmpeg, "-y", "-nostdin", "-f", "concat", "-safe", "0", "-i", "pieces.txt"]
    bed = timeline.audio if has_audio else None
    if bed is not None and not bed.muted:
        cmd += ["-ss", f"{float(bed.source_in):.4f}", "-t", f"{seconds + 0.5:.4f}", "-i", resolver(bed.src)]
    graph = f"[0:v]setpts=N/({fps}*TB),fps={fps},subtitles=lyrics.ass:fontsdir=fonts,format=yuv420p[v]"
    maps = ["-map", "[v]"]
    if bed is not None and not bed.muted:
        graph += f";[1:a:0]{audio_chain(bed, seconds)}[a]"
        maps += ["-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    draft = quality == "preview"
    return [
        *cmd,
        "-filter_complex", graph, *maps,
        "-c:v", "libx264", "-preset", "veryfast" if draft else "fast", "-crf", "26" if draft else "19",
        "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", str(fps), "-g", str(fps * 2),
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
        "-frames:v", str(frames), "-t", f"{seconds:.4f}",
        "-movflags", "+faststart", "-map_metadata", "-1", str(output_path),
    ]  # fmt: skip
