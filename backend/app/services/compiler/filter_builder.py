"""FFmpeg ``-filter_complex`` compiler.

Traverses the declarative ``Timeline`` and assembles a single executable
FFmpeg command:

1. **Flatten** — resolve each clip's absolute timeline span and source window
   (port of Diffusion's ``actions/timing.ts recomputeEntityTimeRange``).
2. **Per-clip chain** — vertical 9:16 transform
   (``scale + crop + fps + format + tpad + setpts``), normalizing every clip to
   the canvas size / fps and padding it so centered ``xfade`` windows work.
3. **Chained xfade** — transitions are centered on the cut (Diffusion rule)
   and the total output duration equals the sum of clip durations.
   Hard cuts use ``concat``.
4. **Audio mix** — song bed (``volume`` dB + ``apad``).
5. **ASS overlay** — ``subtitles`` filter with escaped Windows path.
6. **Assemble argv**.

The graph is built as an intermediate representation (``FilterGraph``) and
serialized at the end, so the whole thing is unit-testable without ffmpeg.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from ...models.timeline import Clip, Scene, Timeline
from .transitions import xfade_name

#: Punch strength (extra zoom) and decay. Cuts hit hardest, beats lightly.
PUNCH_CUT = 0.09
PUNCH_BEAT = 0.035
PUNCH_DECAY = 0.18
#: Keep the ffmpeg expression bounded on long renders.
PUNCH_MAX_HITS = 240


def beat_punch_filter(
    beats: list[float],
    cuts: list[float],
    width: int,
    height: int,
    total: float,
) -> str | None:
    """A per-frame zoom that kicks on each beat and decays (``scale`` + ``crop``).

    Each hit adds ``amp * (1 - (t - b) / decay)`` for ``t`` in ``[b, b + decay]``.
    A cut within 60 ms of a beat counts as a cut (strong) hit. Returns ``None``
    when there is nothing to hit.
    """
    hits: dict[float, float] = {}
    for b in beats:
        if 0.0 <= b < total:
            hits[round(b, 3)] = PUNCH_BEAT
    for c in cuts:
        if 0.0 < c < total:
            near = [b for b in hits if abs(b - c) <= 0.06]
            key = near[0] if near else round(c, 3)
            hits[key] = PUNCH_CUT
    if not hits:
        return None
    terms = [
        f"{amp:g}*between(t,{b:.3f},{b + PUNCH_DECAY:.3f})*(1-(t-{b:.3f})/{PUNCH_DECAY:g})"
        for b, amp in sorted(hits.items())[:PUNCH_MAX_HITS]
    ]
    zoom = "1+" + "+".join(terms)
    return (
        f"scale=w='trunc({width}*({zoom})/2)*2':h=-2:eval=frame,"
        f"crop={width}:{height}"
    )

#: Diffusion's ``DEFAULT_DURATION_FRAMES`` = 16 * 30 @ 30 fps.
DEFAULT_DURATION = 16.0

PathResolver = Callable[[str], str]


class FilterGraph:
    """Intermediate representation of a ``-filter_complex`` graph.

    Each node is ``(chain, [input labels])`` and is given an auto-generated
    output label ``[v0]``, ``[v1]``, ... in insertion order.
    """

    def __init__(self) -> None:
        self._edges: list[tuple[str, list[str]]] = []

    def add(self, chain: str, inputs: Iterable[str]) -> str:
        output = f"[v{len(self._edges)}]"
        self._edges.append((chain, list(inputs)))
        return output

    def render(self) -> str:
        return ";".join(
            f"{''.join(inputs)}{chain}{f'[v{i}]'}"
            for i, (chain, inputs) in enumerate(self._edges)
        )


@dataclass
class ClipSpan:
    """A resolved clip: absolute timeline span plus source window."""

    clip: Clip
    src: str
    start: float
    end: float
    source_in: float
    source_out: float | None
    available: float | None = None  # source seconds available from source_in

    @property
    def slot(self) -> float:
        return max(0.0, self.end - self.start)

    def effective_duration(self) -> float:
        """Timeline duration, clamped to the source window when known."""
        dur = self.slot
        if self.available is not None:
            dur = min(dur, self.available)
        return max(0.001, dur)


def db_to_volume(db: float) -> float:
    return 10.0 ** (db / 20.0)


def flatten_scene(
    timeline: Timeline,
    scene: Scene,
    resolver: PathResolver,
    source_durations: dict[str, float] | None = None,
) -> list[ClipSpan]:
    """Resolve every clip in ``scene`` to an absolute ``ClipSpan``.

    Mirrors Diffusion's timing resolution: ``end`` defaults to
    ``start + DEFAULT_DURATION`` when unset; the source window is capped by the
    asset's probed duration when provided.
    """
    spans: list[ClipSpan] = []
    for track in scene.video_tracks:
        for clip in track.clips:
            src = resolver(clip.src)
            start = max(0.0, float(clip.start))
            end = float(clip.end) if clip.end is not None else start + DEFAULT_DURATION
            source_in = max(0.0, float(clip.source_in))
            rate = clip.playback_rate or 1.0

            available: float | None = None
            if source_durations is not None:
                dur = source_durations.get(clip.src)
                if dur is not None:
                    available = max(0.0, dur - source_in)
            if clip.source_out is not None:
                window = (float(clip.source_out) - source_in) / rate
                available = window if available is None else min(available, window)

            spans.append(
                ClipSpan(
                    clip=clip,
                    src=src,
                    start=start,
                    end=max(end, start),
                    source_in=source_in,
                    source_out=(
                        float(clip.source_out) if clip.source_out is not None else None
                    ),
                    available=available,
                )
            )
    spans.sort(key=lambda s: s.start)
    return spans


def _clip_chain(
    width: int,
    height: int,
    fps: int,
    head_pad: float,
    tail_pad: float,
) -> str:
    parts = [
        f"scale={width}:{height}:force_original_aspect_ratio=increase",
        f"crop={width}:{height}",
        f"fps={fps}",
        "format=yuv420p",
    ]
    if head_pad > 1e-6 or tail_pad > 1e-6:
        parts.append(
            f"tpad=start_mode=clone:start_duration={head_pad:.3f}"
            f":stop_mode=clone:stop_duration={tail_pad:.3f}"
        )
    parts.append("setpts=PTS-STARTPTS")
    return ",".join(parts)


def _escape_filter_path(path: str | Path) -> str:
    """Format path for FFmpeg filter arguments enclosed in single quotes.

    Forward slashes work natively across Windows and POSIX. Quoting only
    protects the graph level; the filter's own option parser still splits on
    ``:``, so the drive colon is escaped (``C\\:/...``). Without it a second
    path option such as ``fontsdir`` fails to parse.
    """
    p = str(path).replace("\\", "/")
    return p.replace(":", "\\:").replace("'", "'\\''")


@dataclass
class BuildResult:
    cmd: list[str]
    filter_complex: str
    video_out: str
    audio_out: str | None
    duration: float


def build_ffmpeg_command(
    timeline: Timeline,
    scene: Scene,
    *,
    resolver: PathResolver,
    ass_path: str | Path,
    output_path: str | Path,
    source_durations: dict[str, float] | None = None,
    ffmpeg: str = "ffmpeg",
    quality: str = "final",
    fonts_dir: str | Path | None = None,
) -> BuildResult:
    """Build the full FFmpeg command for ``scene``.

    ``resolver`` maps a clip ``src`` to a local path. ``ass_path`` must already
    exist on disk (see ``ass_generator.write_ass``).
    """
    width, height = timeline.scene_size(scene)
    fps = timeline.fps or 30
    spans = flatten_scene(timeline, scene, resolver, source_durations)
    if not spans:
        raise ValueError("Scene has no video clips")

    # ── inputs ─────────────────────────────────────────────────────────────
    cmd = [ffmpeg, "-y", "-nostdin"]
    # Each clip fills its full timeline slot. When the source runs out early
    # the last frame is held (``holds``) so the video never ends before the song.
    durations: list[float] = []
    holds: list[float] = []
    for span in spans:
        dur = span.effective_duration()
        slot = max(dur, span.slot)
        durations.append(slot)
        holds.append(slot - dur)
        cmd += ["-ss", f"{span.source_in:.3f}", "-t", f"{dur:.3f}", "-i", span.src]

    audio_index = len(spans)
    audio_end: float | None = None
    if timeline.audio and not timeline.audio.muted:
        bed = timeline.audio
        bed_start = float(bed.source_in)
        if bed.end is not None:
            audio_end = float(bed.end) - float(bed.start)
        cmd += ["-accurate_seek", "-ss", f"{bed_start:.3f}"]
        if audio_end is not None:
            cmd += ["-t", f"{audio_end:.3f}"]
        cmd += ["-i", resolver(bed.src)]

    # ── per-clip chains with centered-transition padding ───────────────────
    graph = FilterGraph()
    clip_outs: list[str] = []
    n = len(spans)
    for i, span in enumerate(spans):
        transition = spans[i - 1].clip.transition if i > 0 else None
        head_pad = (transition.duration / 2.0) if transition else 0.0
        outgoing = span.clip.transition
        tail_pad = ((outgoing.duration / 2.0) if outgoing else 0.0) + holds[i]
        chain = _clip_chain(width, height, fps, head_pad, tail_pad)
        clip_outs.append(graph.add(chain, [f"[{i}:v]"]))

    # ── chain (xfade for transitions, concat for hard cuts) ────────────────
    current = clip_outs[0]
    acc_duration = durations[0]
    cumulative = [durations[0]]
    for i in range(1, n):
        cumulative.append(cumulative[-1] + durations[i])

    for i in range(1, n):
        left, right = spans[i - 1], spans[i]
        transition = left.clip.transition
        if transition is not None and transition.duration > 1e-6:
            t = max(
                0.05, min(float(transition.duration), durations[i - 1], durations[i])
            )
            # Center the transition on the cut at cumulative[i-1]; the padded
            # streams guarantee each input covers [offset, offset + t].
            offset = cumulative[i - 1] - t / 2.0
            chain = f"xfade=transition={xfade_name(transition.type)}:duration={t:.3f}:offset={offset:.3f}"
            current = graph.add(chain, [current, clip_outs[i]])
        else:
            chain = "concat=n=2:v=1:a=0"
            current = graph.add(chain, [current, clip_outs[i]])

    total = cumulative[-1]

    # ── beat punch: footage zooms in on the song's beats, harder on cuts ───
    # Applied before the lyrics overlay so text stays rock steady.
    cut_times = [cumulative[i - 1] for i in range(1, n)]
    punch = beat_punch_filter(timeline.beats, cut_times, width, height, total)
    if punch:
        current = graph.add(punch, [current])

    # ── ASS overlay ────────────────────────────────────────────────────────
    fonts_dir = fonts_dir or Path(__file__).resolve().parents[2] / "assets" / "fonts"
    chain = (
        f"subtitles='{_escape_filter_path(ass_path)}'"
        f":fontsdir='{_escape_filter_path(fonts_dir)}'"
    )
    video_out = graph.add(chain, [current])

    # ── audio ──────────────────────────────────────────────────────────────
    audio_out: str | None = None
    if timeline.audio and not timeline.audio.muted:
        bed = timeline.audio
        volume = db_to_volume(bed.volume_db)
        chain = (
            f"aresample=async=1:first_pts=0,"
            f"volume={volume:.6f},"
            f"alimiter=limit=0.95:attack=5:release=50,"
            f"apad=pad_dur={total:.3f}"
        )
        audio_out = graph.add(chain, [f"[{audio_index}:a]"])

    # ── assemble ───────────────────────────────────────────────────────────
    filter_complex = graph.render()
    cmd += ["-filter_complex", filter_complex, "-map", video_out]
    if audio_out is not None:
        cmd += ["-map", audio_out]
    cmd += [
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast" if quality == "preview" else "veryfast",
        "-crf",
        "23" if quality == "preview" else "20",
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(fps),
    ]
    if audio_out is not None:
        cmd += ["-c:a", "aac", "-b:a", "192k"]
    cmd += ["-t", f"{total:.3f}", str(output_path)]

    return BuildResult(
        cmd=cmd,
        filter_complex=filter_complex,
        video_out=video_out,
        audio_out=audio_out,
        duration=total,
    )
