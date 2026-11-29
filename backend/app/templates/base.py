"""Template engine base.

Pure-Python declarative authoring: templates translate Diffusion Studio's
``<scene>`` / ``<video>`` / ``<captions>`` JSX authoring into deterministic
``Timeline`` JSON trees. A template is a pure function of
``TemplateContext``; identical inputs produce byte-identical ``Timeline``
objects (stable sorts, no randomness).
"""

from __future__ import annotations

from functools import lru_cache
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol

from ..models.timeline import (
    Clip,
    ClipTrack,
    LyricLine,
    LyricTrack,
    LyricWord,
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
    "beat_slots",
    "scatter_footage_clips",
    "get_font_family_name",
    "get_available_fonts",
]

GOLDEN_RATIO = 0.61803398875


@dataclass(frozen=True)
class ClipAsset:
    """A footage clip available to templates (from the footage library)."""

    id: str
    path: str
    duration: float = 0.0
    width: int = 0
    height: int = 0
    frame_rate: float = 30.0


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
    prefix: str = "l",
) -> list[LyricLine]:
    """Group timed words into lyric lines."""
    lines: list[LyricLine] = []
    current: list[Word] = []
    duration = 0.0

    for w in words:
        if current and (
            len(current) >= max_words or duration + (w.end - w.start) > max_duration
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
        words=[LyricWord(text=w.text, start=w.start, end=w.end) for w in words],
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


def beat_slots(
    beat_grid: list[Beat],
    target_duration: float,
    clip_count: int,
) -> list[tuple[float, float]]:
    """Partition ``[0, target_duration]`` into ``clip_count`` beat-aligned windows."""
    beats = [b.time for b in beat_grid if 1e-6 < b.time < target_duration - 1e-6]
    if clip_count <= 1 or not beats:
        if clip_count <= 0:
            return []
        step = target_duration / clip_count
        return [(i * step, (i + 1) * step) for i in range(clip_count)]

    cuts: list[float] = [0.0]
    n = len(beats)
    for i in range(1, clip_count):
        index = min(n - 1, round(i * (n - 1) / (clip_count - 1)))
        cuts.append(float(beats[index]))
    cuts.append(float(target_duration))

    out: list[float] = []
    prev: float | None = None
    for c in cuts:
        c = max(0.0, min(target_duration, c))
        if prev is None or c > prev + 1e-6:
            out.append(c)
            prev = c
    return [(out[i], out[i + 1]) for i in range(len(out) - 1)]


def scatter_footage_clips(
    clips: list[ClipAsset],
    slots: list[tuple[float, float]],
    *,
    base_in: float = 0.0,
    transition_factory: (
        Callable[[int, float, float], TransitionEffect | None] | None
    ) = None,
) -> list[Clip]:
    """Slice footage with deterministic golden-ratio jumps across source durations."""
    constructed: list[Clip] = []
    if not clips or not slots:
        return constructed
    count = len(clips)
    for i, (start, end) in enumerate(slots):
        asset = clips[i % count]
        slot_dur = max(0.1, end - start)
        if asset.duration and asset.duration <= slot_dur:
            # Clip shorter than its slot: play it from the top (the compiler
            # holds the last frame for the rest of the slot).
            slot_source_in = 0.0
        else:
            asset_dur = asset.duration or 180.0
            max_start = max(1.0, asset_dur - slot_dur)
            scatter_factor = ((i + 1) * GOLDEN_RATIO) % 1.0
            slot_source_in = (base_in + (scatter_factor * max_start)) % max_start

        transition = transition_factory(i, start, end) if transition_factory else None
        constructed.append(
            footage_clip(
                asset,
                start,
                end,
                source_in=round(slot_source_in, 3),
                transition=transition,
                clip_id=f"clip{i}",
            )
        )
    return constructed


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
        family = get_font_family_name(fonts_dir() / name)
        if family and family not in names:
            names.append(family)
    return tuple(names)


def get_available_fonts() -> list[str]:
    """Family names of bundled TTF/OTF fonts, cached until the folder changes."""
    directory = fonts_dir()
    stamp: tuple[tuple[str, float], ...] = ()
    if directory.exists():
        stamp = tuple(
            (e.name, e.stat().st_mtime)
            for e in sorted(directory.iterdir())
            if e.suffix.lower() in FONT_EXTS and not e.name.startswith(".")
        )
    fonts = list(_scan_fonts(stamp))
    if "Arial" not in fonts:
        fonts.append("Arial")
    return fonts
