"""Template engine base.

Pure-Python declarative authoring: templates translate Diffusion Studio's
``<scene>`` / ``<video>`` / ``<captions>`` JSX authoring into deterministic
``Timeline`` JSON trees. A template is a pure function of
``TemplateContext``; identical inputs produce byte-identical ``Timeline``
objects (stable sorts, no randomness).
"""

from __future__ import annotations

import math
from functools import lru_cache
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol

from ..models.timeline import (
    AudioTrack,
    Clip,
    ClipTrack,
    LyricLine,
    LyricStyle,
    LyricTrack,
    LyricWord,
    Scene,
    Timeline,
    TransitionEffect,
)
from ..services.audio.beat_detector import Beat, slice_beats
from ..services.audio.transcriber import Word, slice_words

__all__ = [
    "Beat",
    "Word",
    "slice_beats",
    "slice_words",
    "ClipAsset",
    "Canvas",
    "TemplateContext",
    "Template",
    "ParamSpec",
    "TEMPLATES",
    "register",
    "list_template_info",
    "lyric_line",
    "footage_clip",
    "cut_slots",
    "footage_track",
    "snippet_words",
    "common_specs",
    "assemble",
    "words_on_screen",
    "get_font_family_name",
    "get_available_fonts",
]

GOLDEN_RATIO = 0.61803398875
EDGE = 0.3  # footage kept free at each end of a shot, for transitions


@dataclass(frozen=True)
class ClipAsset:
    """A footage clip available to templates (from the footage library)."""

    id: str
    path: str
    duration: float = 0.0
    width: int = 0
    height: int = 0
    frame_rate: float = 30.0
    #: Stretches of the clip to use (the artist's favourites, or the bits that
    #: aren't black or blurred). Empty = anywhere.
    spans: tuple[tuple[float, float], ...] = ()


@dataclass(frozen=True)
class Canvas:
    width: int = 1080
    height: int = 1920
    fps: int = 30


@dataclass
class TemplateContext:
    """Everything a template needs to produce a ``Timeline``.

    ``beat_grid`` / ``lyric_words`` are snippet-absolute; templates slice them
    to the ``audio_start`` window via ``slice_beats`` / ``slice_words``.
    """

    canvas: Canvas = field(default_factory=Canvas)
    beat_grid: list[Beat] = field(default_factory=list)
    lyric_words: list[Word] = field(default_factory=list)
    footage_clips: list[ClipAsset] = field(default_factory=list)
    target_duration: float = 15.0
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ParamSpec:
    name: str
    type: str = "number"
    default: Any = None
    label: str = ""
    help: str = ""


class Template(Protocol):
    name: str
    description: str
    param_specs: list[ParamSpec]

    def render(self, ctx: TemplateContext) -> Any:  # Timeline
        ...


TEMPLATES: dict[str, Template] = {}


def register(template: Template) -> Template:
    TEMPLATES[template.name] = template
    return template


def _lyric_preset_spec() -> ParamSpec:
    from ..services.compiler.lyric_presets import PRESETS

    return ParamSpec(
        "lyric_preset",
        "select",
        PRESETS[0],
        "Lyric Style",
        "one of: " + ", ".join(PRESETS),
    )


def list_template_info() -> list[dict[str, Any]]:
    """Template catalog. Every template also gets the global lyric style picker
    (applied after generation in ``api/timeline.generate``)."""
    out = []
    for template in TEMPLATES.values():
        specs = list(template.param_specs)
        if not any(p.name == "lyric_preset" for p in specs):
            specs.insert(0, _lyric_preset_spec())
        out.append(
            {
                "name": template.name,
                "description": template.description,
                "params": [
                    {
                        "name": p.name,
                        "type": p.type,
                        "default": p.default,
                        "label": p.label,
                        "help": p.help,
                    }
                    for p in specs
                ],
            }
        )
    return out


# ── Authoring helpers ──────────────────────────────────────────────────────


def lyric_line(
    words: list[Word],
    *,
    max_words: int = 4,
    max_duration: float = 2.5,
    max_gap: float | None = None,
    prefix: str = "l",
) -> list[LyricLine]:
    """Group timed words into lyric lines (``max_gap``: break on a breath)."""
    lines: list[LyricLine] = []
    current: list[Word] = []
    duration = 0.0

    for w in words:
        if current and (
            len(current) >= max_words
            or duration + (w.end - w.start) > max_duration
            or (max_gap is not None and w.start - current[-1].end > max_gap)
        ):
            lines.append(_make_line(current, len(lines), prefix))
            current = []
            duration = 0.0
        current.append(w)
        duration += w.end - w.start

    if current:
        lines.append(_make_line(current, len(lines), prefix))
    return lines


def _make_line(words: list[Word], index: int, prefix: str) -> LyricLine:
    return LyricLine(
        id=f"{prefix}{index}",
        text=" ".join(w.text for w in words),
        start=words[0].start,
        end=words[-1].end,
        words=[LyricWord(text=w.text, start=w.start, end=w.end, font_family=w.font, big=w.big) for w in words],
    )


def footage_clip(
    asset: ClipAsset,
    start: float,
    end: float,
    *,
    source_in: float = 0.0,
    transition: TransitionEffect | None = None,
    volume_db: float = 0.0,
    clip_id: str = "",
) -> Clip:
    """Build a timeline ``Clip`` from an asset."""
    return Clip(
        id=clip_id or f"clip-{int(start * 1000)}",
        src=asset.path,
        name=asset.id,
        start=start,
        end=end,
        source_in=source_in,
        volume_db=volume_db,
        transition=transition,
    )


#: "Cuts" setting -> beats between cuts (``None`` = pick from the tempo).
CUT_OPTIONS: dict[str, int | None] = {
    "auto": None,
    "every_beat": 1,
    "every_2_beats": 2,
    "every_4_beats": 4,
    "every_8_beats": 8,
}
#: Shortest shot worth cutting to, and the pace "auto" aims for (seconds).
MIN_SHOT = 0.3
AUTO_SHOT = 0.95
NO_BEAT_SHOT = 2.0

#: "Transitions" setting -> transitions used in turn (``None`` = plain cut).
TRANSITION_OPTIONS: dict[str, tuple[str | None, ...]] = {
    "mix": (
        "whipLeft", None, "turnRight", "zoomThrough", None, "whipUp",
        "flash", "turnLeft", None, "glitch", "whipRight", "zoomThrough",
    ),
    "none": (None,),
    "whip": ("whipLeft", "whipRight", "whipUp"),
    "turn": ("turnRight", "turnLeft"),
    "zoom": ("zoomThrough",),
    "flash": ("flash",),
    "glitch": ("glitch",),
    "dissolve": ("dissolve",),
    "slide": ("slideFromRight", "slideFromLeft"),
    "fade_to_black": ("fadeToBlack",),
    "fade_to_white": ("fadeToWhite",),
}
_SOFT = {"dissolve", "slideFromRight", "slideFromLeft", "fadeToBlack", "fadeToWhite"}
_LENGTHS = {"flash": 0.2, "glitch": 0.2, "turnLeft": 0.34, "turnRight": 0.34}
BEAT_EFFECTS = ("punch", "tilt", "shake", "none")

POSITIONS = {
    "auto": "auto",
    "center": "center",
    "lower_third": "bottom",
    "bottom": "bottom",
    "top_header": "top",
    "top": "top",
}


def _number(value: Any, default: float) -> float:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    return out if math.isfinite(out) else default


def cut_slots(beat_grid: list[Beat], duration: float, cuts: str = "auto") -> list[tuple[float, float]]:
    """Split ``[0, duration]`` into shots that change on the beat.

    ``auto`` picks 1, 2, 4 or 8 beats per shot so shots last about a second
    whatever the tempo, and moves each cut to the hardest hit nearby.
    Stretches without beats still get cut at that pace.
    """
    duration = max(duration, 1e-3)
    hits = {round(b.time, 4): b.strength for b in beat_grid if 0.0 <= b.time < duration}
    beats = sorted(hits)
    steps = [b - a for a, b in zip(beats, beats[1:]) if b - a > 0.05]
    interval = sorted(steps)[len(steps) // 2] if steps else 0.0
    every = CUT_OPTIONS.get(cuts)
    if every is None:
        every = next((n for n in (1, 2, 4) if n * interval >= AUTO_SHOT), 8)
    pace = every * interval if interval else NO_BEAT_SHOT

    on = beats[::every] if interval else []
    if cuts == "auto" and any(hits.values()):
        on = hardest(beats, hits, pace)
    marks = [0.0]
    for t in [*on, duration]:
        hole = t - marks[-1]
        if hole > 2.5 * pace:  # no beats here: keep the pace going
            n = max(2, round(hole / pace))
            marks += [marks[-1] + hole / n * k for k in range(1, n)]
        if t - marks[-1] >= MIN_SHOT and (t == duration or duration - t >= MIN_SHOT):
            marks.append(t)
    if len(marks) == 1:
        marks.append(duration)
    marks[-1] = duration
    return list(zip(marks, marks[1:]))


def hardest(beats: list[float], hits: dict[float, float], pace: float) -> list[float]:
    """Beats to cut on: about ``pace`` apart, each the hardest hit within reach."""
    out: list[float] = []
    last = 0.0
    while True:
        near = [b for b in beats if last + 0.55 * pace <= b <= last + 1.6 * pace]
        if not near:
            later = [b for b in beats if b > last + 1.6 * pace]
            if not later:
                return out
            near = later[:1]
        # close calls go to the beat that keeps the pace
        last = max(near, key=lambda b: (round(hits[b] - 0.15 * abs(b - last - pace) / pace, 3), -b))
        out.append(last)


#: "Mix" when the hits are known: these on the hard ones, plain cuts on the rest.
BIG_TRANSITIONS = tuple(t for t in TRANSITION_OPTIONS["mix"] if t)


def pick_transition(
    kind: str, index: int, left: float, right: float, length: float | None = None, hard: int | None = None
) -> TransitionEffect | None:
    """Transition for cut number ``index``, short enough for both shots.

    ``hard`` counts the hard hits so far; -1 is a softer hit, ``None`` unknown.
    """
    options = TRANSITION_OPTIONS.get(kind, TRANSITION_OPTIONS["mix"])
    if hard is not None and options is TRANSITION_OPTIONS["mix"]:
        options, index = (BIG_TRANSITIONS, hard) if hard >= 0 else ((None,), 0)
    name = options[index % len(options)]
    if name is None:
        return None
    want = (length or 0.5) if name in _SOFT else _LENGTHS.get(name, 0.28)
    seconds = min(want, 0.45 * min(left, right))
    if seconds < 0.12:
        return None
    return TransitionEffect(type=name, duration=round(seconds, 3))


def source_moment(asset: ClipAsset, length: float, step: float, base_in: float = 0.0) -> float:
    """Where in the file a shot starts: ``step`` (0..1) of the way through the
    stretches it may use, leaving a little either side for the transitions."""
    lo, hi = EDGE, asset.duration - length - EDGE  # latest start inside the file
    if hi <= lo:
        return 0.0
    rooms = [(max(lo, a), min(hi, b - length)) for a, b in asset.spans or ((0.0, asset.duration),)]
    fitting = [(a, b) for a, b in rooms if b > a]
    if not fitting:  # favourites shorter than the shot: centre it on one of them
        a, b = asset.spans[min(len(asset.spans) - 1, int(step * len(asset.spans)))]
        return min(hi, max(lo, (a + b - length) / 2))
    total = sum(b - a for a, b in fitting)
    at = (base_in + step * total) % total
    for a, b in fitting:
        if at <= b - a:
            return a + at
        at -= b - a
    return fitting[-1][1]


def footage_track(ctx: "TemplateContext", *, default_transition: str = "mix") -> ClipTrack:
    """Cut the artist's footage to the beat.

    Every shot jumps to a different moment of the footage (golden-ratio steps:
    spread out, never random) and always stays inside the file.
    """
    p = ctx.params
    duration = max(ctx.target_duration, 1e-3)
    beats = slice_beats(ctx.beat_grid, _number(p.get("audio_start"), 0.0), duration)
    slots = cut_slots(beats, duration, str(p.get("cuts") or "auto"))
    kind = str(p.get("transition") or default_transition)
    base_in = max(0.0, _number(p.get("source_in"), 0.0))
    length = _number(p.get("transition_duration"), 0.5)
    assets = list(ctx.footage_clips) or [ClipAsset(id="fallback", path="", duration=0.0)]

    shuffle = int(_number(p.get("shuffle"), 0))
    strength = {round(b.time, 4): b.strength for b in beats}
    cut_hits = [strength.get(round(end, 4), 0.0) for _, end in slots[:-1]]
    # the harder 60% or so get a moving transition; all alike = all of them
    middle = sorted(cut_hits)[int(len(cut_hits) * 0.4)] if any(cut_hits) else None
    if middle == max(cut_hits, default=0.0):
        middle = -1.0 if middle else None
    hard_ones = 0

    clips: list[Clip] = []
    for i, (start, end) in enumerate(slots):
        k = i % len(assets)
        asset = assets[k]
        step = ((i // len(assets) + 1) * GOLDEN_RATIO + k * 0.37 + shuffle * 0.2763932) % 1.0
        source_in = source_moment(asset, end - start, step, base_in)
        transition = None
        if i < len(slots) - 1:
            nxt = slots[i + 1]
            hard = None
            if middle is not None:
                hard = hard_ones if cut_hits[i] > middle else -1
                hard_ones += hard >= 0
            transition = pick_transition(kind, i, end - start, nxt[1] - nxt[0], length, hard)
        clips.append(
            footage_clip(
                asset,
                round(start, 4),
                round(end, 4),
                source_in=round(source_in, 3),
                transition=transition,
                clip_id=f"clip{i}",
            )
        )
    return ClipTrack(id="footage", name="Footage", clips=clips)


def snippet_words(ctx: "TemplateContext") -> list[Word]:
    """Words inside the chosen part, in timeline time."""
    start = _number(ctx.params.get("audio_start"), 0.0)
    words = sorted(ctx.lyric_words, key=lambda w: w.start)
    return [w for w in slice_words(words, start, ctx.target_duration) if w.text.strip()]


def words_on_screen(ctx: "TemplateContext") -> int | None:
    """The artist's "words on screen" setting; ``None`` when left automatic."""
    n = int(_number(ctx.params.get("words_per_line"), 0))
    return min(n, 20) if n > 0 else None


def common_specs(*, transition: str = "mix", font_size: int = 130, size_param: str = "font_size") -> list[ParamSpec]:
    """Settings every cut style shares."""
    fonts = get_available_fonts()
    return [
        ParamSpec("audio_start", "number", 0.0, "Snippet start (s in the song)"),
        ParamSpec("cuts", "select", "auto", "How often it cuts", "one of: " + ", ".join(CUT_OPTIONS)),
        ParamSpec("transition", "select", transition, "Transitions", "one of: " + ", ".join(TRANSITION_OPTIONS)),
        ParamSpec("beat_effect", "select", "punch", "Move on the beat", "one of: " + ", ".join(BEAT_EFFECTS)),
        ParamSpec("position", "select", "auto", "Lyric position", "one of: auto, top_header, center, lower_third"),
        ParamSpec("font_family", "select", fonts[0], "Lyric Font", "one of: " + ", ".join(fonts)),
        ParamSpec(size_param, "integer", font_size, "Font size (px)"),
        ParamSpec("source_in", "number", 0.0, "Start footage at (s)"),
    ]


def assemble(
    ctx: "TemplateContext",
    lines: list[LyricLine],
    *,
    transition: str = "mix",
    font_size: float = 130,
    size_param: str = "font_size",
    **style: Any,
) -> Timeline:
    """Footage + lyrics + song, the part every template has in common."""
    p = ctx.params
    beat_effect = str(p.get("beat_effect") or "punch")
    audio = None
    if p.get("audio_path"):
        audio = AudioTrack(
            id="music",
            src=str(p["audio_path"]),
            start=0,
            end=ctx.target_duration,
            source_in=_number(p.get("audio_start"), 0.0),
            volume_db=_number(p.get("audio_volume_db"), 0.0),
        )
    lyrics = LyricTrack(
        id="lyrics",
        name="Lyrics",
        style=LyricStyle(
            font_family=str(p.get("font_family") or get_available_fonts()[0]),
            font_size=_number(p.get(size_param), font_size) or font_size,
            vertical_align=POSITIONS.get(str(p.get("position") or "auto"), "auto"),
            margin_v=0,
            outline=5,
            **style,
        ),
        lines=lines,
    )
    return Timeline(
        width=ctx.canvas.width,
        height=ctx.canvas.height,
        fps=ctx.canvas.fps,
        audio=audio,
        beat_effect=beat_effect if beat_effect in BEAT_EFFECTS else "punch",
        scenes=[
            Scene(
                id="main",
                name="Main",
                video_tracks=[footage_track(ctx, default_transition=transition)],
                lyric_tracks=[lyrics],
            )
        ],
    )


# ── Font scanning ──────────────────────────────────────────────────────────


FONT_EXTS = {".ttf", ".otf"}


def fonts_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "assets" / "fonts"


def get_font_family_name(path: Path) -> str:
    """Internal family name (what libass matches on), falling back to the stem."""
    try:
        from fontTools.ttLib import TTFont

        with TTFont(path, lazy=True) as font:
            return font["name"].getBestFamilyName() or path.stem
    except Exception:  # noqa: BLE001 - unreadable font, use the file name
        return path.stem


@lru_cache(maxsize=1)
def _scan_fonts(stamp: tuple[tuple[str, float], ...]) -> tuple[str, ...]:
    names: list[str] = []
    for name, _ in stamp:
        family = get_font_family_name(Path(name))
        if family and family not in names:
            names.append(family)
    return tuple(names)


def get_available_fonts() -> list[str]:
    """Family names of bundled, downloaded and user fonts (bundled first),
    cached until any font file changes."""
    from ..services.fonts import font_files

    stamp = tuple((str(p), p.stat().st_mtime) for p in font_files())
    return list(_scan_fonts(stamp)) or ["Arial"]
