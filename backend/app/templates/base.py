"""Template engine base.

Pure-Python declarative authoring: templates translate Diffusion Studio's
``<scene>`` / ``<video>`` / ``<captions>`` JSX authoring into deterministic
``Timeline`` JSON trees. A template is a pure function of
``TemplateContext``; identical inputs produce byte-identical ``Timeline``
objects (stable sorts, no randomness).
"""

from __future__ import annotations

import struct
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


def list_template_info() -> list[dict[str, Any]]:
    return [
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
                for p in template.param_specs
            ],
        }
        for template in TEMPLATES.values()
    ]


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
        asset_dur = (
            asset.duration if asset.duration and asset.duration > slot_dur else 180.0
        )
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


def get_font_family_name(path: Path) -> str:
    """Extract the internal Font Family Name from a TTF/OTF file's 'name' table."""
    try:
        with open(path, "rb") as f:
            header = f.read(12)
            if len(header) < 12:
                return path.stem

            if header[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"typ1"):
                return path.stem

            num_tables = struct.unpack(">H", header[4:6])[0]
            table_data = f.read(num_tables * 16)

            name_offset = None
            for i in range(num_tables):
                rec = table_data[i * 16 : (i + 1) * 16]
                if rec[:4] == b"name":
                    name_offset = struct.unpack(">I", rec[8:12])[0]
                    break

                if name_offset is None:
                    return path.stem

                f.seek(name_offset)
                name_header = f.read(6)
                if len(name_header) < 6:
                    return path.stem

                _, count, string_offset = struct.unpack(">HHH", name_header)
                string_storage = name_offset + string_offset
                records = f.read(count * 12)

                family_name = None
                full_name = None

                for i in range(count):
                    rec = records[i * 12 : (i + 1) * 12]
                    if len(rec) < 12:
                        break
                    platform_id, _, _, name_id, length, str_offset = struct.unpack(
                        ">HHHHHH", rec
                    )

                    if name_id in (1, 4):
                        cur = f.tell()
                        f.seek(string_storage + str_offset)
                        raw_str = f.read(length)
                        f.seek(cur)

                        val = None
                        if platform_id in (0, 3):
                            try:
                                val = raw_str.decode("utf-16-be").strip()
                            except UnicodeDecodeError:
                                pass
                        elif platform_id == 1:
                            try:
                                val = raw_str.decode("latin1").strip()
                            except UnicodeDecodeError:
                                pass
                        else:
                            try:
                                val = raw_str.decode("utf-8", errors="ignore").strip()
                            except Exception:
                                pass

                            if val:
                                if name_id == 1 and not family_name:
                                    family_name = val
                                elif name_id == 4 and not full_name:
                                    full_name = val

            return family_name or full_name or path.stem
    except Exception:
        return path.stem


def get_available_fonts() -> list[str]:
    """Dynamically scan backend/app/assets/fonts/ for TTF/OTF fonts and resolve their family names."""
    fonts_dir = Path(__file__).resolve().parents[1] / "assets" / "fonts"
    fonts: list[str] = []
    if fonts_dir.exists():
        valid_exts = {".ttf", ".otf", ".woff", ".woff2"}

        for entry in sorted(fonts_dir.iterdir()):
            if entry.suffix.lower() == ".ttf":
                target = entry.with_suffix(".ttf")
                try:
                    entry.rename(target)
                    entry = target
                except Exception:
                    pass

                if entry.suffix.lower() in valid_exts and not entry.name.startswith(
                    "."
                ):
                    name = get_font_family_name(entry)
                    if name and name not in fonts:
                        fonts.append(name)

    if "Arial" not in fonts:
        fonts.append("Arial")
    return fonts
