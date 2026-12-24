"""Onbeat timeline data contract (Pydantic v2).

Framework-free declarative composition model. It is mirrored 1:1 by
``frontend/src/types/timeline.ts``; the JSON schema produced by
``Timeline.model_json_schema()`` (checked in at ``docs/schema/timeline.schema.json``)
is the single source of truth.

The shapes are a deliberate simplification of the Diffusion Studio composition
schema (see the archived ``reference/editor``):

* ``Time`` is a seconds float on the wire; ``"30f"`` / ``"MM:SS"`` /
  ``"HH:MM:SS"`` strings are accepted on ingest via ``parse_time`` (mirror of
  Diffusion's ``packages/jsx/src/time.ts``).
* Transitions live on the *outgoing* clip and are centered on the cut
  (Diffusion's ``Transition`` trait / ``getTransitionWindow`` rule).
* Lyric word timings mirror Diffusion's ``TranscriptWord { text, start, end }``.
* ``ClipTrack`` is a non-overlapping clip sequence (Diffusion's ``<sequence>``
  + ``Sequential`` trait); no multi-track NLE semantics.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

# ── Time -------------------------------------------------------------------

TIME_FPS = 30

_FRAME_RE = re.compile(r"-?\d+(?:\.\d+)?f", re.IGNORECASE)


def parse_time(value: Any) -> float | None:
    """Parse a ``Time`` value into seconds (mirror of Diffusion's ``parseTime``).

    Accepts seconds (number or string), frames (``"30f"`` at ``TIME_FPS``) and
    clock strings (``"MM:SS"`` / ``"HH:MM:SS"``). Returns ``None`` when
    unparsable.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(float(value)) else None
    if not isinstance(value, str):
        return None
    s = value.strip()
    if not s:
        return None
    if _FRAME_RE.fullmatch(s):
        return float(s[:-1]) / TIME_FPS
    if ":" in s:
        negative = s.startswith("-")
        parts = s.lstrip("-").split(":")
        try:
            nums = [float(p) for p in parts]
        except ValueError:
            return None
        if any(not math.isfinite(n) for n in nums):
            return None
        if len(nums) == 2:
            seconds = nums[0] * 60 + nums[1]
        elif len(nums) == 3:
            seconds = nums[0] * 3600 + nums[1] * 60 + nums[2]
        else:
            return None
        return -seconds if negative else seconds
    try:
        seconds = float(s)
    except ValueError:
        return None
    return seconds if math.isfinite(seconds) else None


def _coerce_time(value: Any) -> float:
    seconds = parse_time(value)
    if seconds is None:
        raise ValueError(f"Invalid Time value: {value!r}")
    return seconds


Time = Annotated[float, BeforeValidator(_coerce_time)]


def to_camel(value: str) -> str:
    """snake_case -> camelCase for the JSON wire format.

    The backend speaks camelCase JSON so the on-wire contract matches the
    TypeScript mirror 1:1; Python attribute names stay snake_case.
    """
    head, *rest = value.split("_")
    return head + "".join(part.capitalize() for part in rest)


class CamelModel(BaseModel):
    """Base model: camelCase aliases on the wire, snake_case Python names."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


# ── Transform / style primitives -------------------------------------------

ObjectFit = Literal["cover", "contain", "fill"]


class Transform(CamelModel):
    """2D placement for a clip (mirror of Diffusion's ``TransformProps``)."""

    x: float = 0
    y: float = 0
    offset_x: float = 0
    offset_y: float = 0
    width: float | None = None
    height: float | None = None
    rotation: float = 0
    scale: float = 1
    scale_x: float | None = None
    scale_y: float | None = None
    opacity: float = 1
    anchor_x: float = 0.5
    anchor_y: float = 0.5


class ShadowStyle(CamelModel):
    """Drop-shadow used by the ASS renderer (mirror of Diffusion's ``<shadow>``)."""

    color: str = "#000000"
    blur: float = 4
    offset_x: float = 0
    offset_y: float = 2
    opacity: float = 1


class LyricStyle(CamelModel):
    """Karaoke text style (maps Diffusion ``FontProps`` + caption presets to ASS)."""

    font_family: str = "Arial"
    font_size: float = 72
    font_weight: int | str = 400
    font_style: Literal["normal", "italic", "oblique"] = "normal"
    color: str = "#FFFFFF"
    highlight_color: str = "#00E5FF"
    outline_color: str = "#000000"
    outline: float = 4
    shadow: ShadowStyle | None = None
    text_align: Literal["left", "center", "right"] = "center"
    #: ``auto`` keeps the lyric preset's own placement (centred without one).
    vertical_align: Literal["auto", "top", "center", "bottom"] = "auto"
    margin_v: float = 60
    karaoke: Literal["word", "line", "none"] = "word"
    text_case: Literal["original", "upper", "lower"] = "original"
    letter_spacing: float = 0
    leading: float = 1.0
    #: Most words on screen at once (``None`` = the preset decides).
    max_words: int | None = None
    #: Animated lyric look (``services/compiler/lyric_presets.py``). ``None``
    #: keeps the legacy plain pop-in renderer.
    preset: (
        Literal["accent-build", "hero-word", "echo-stack", "confetti-type", "grain-stamp"]
        | None
    ) = None
    #: ``[text, highlight, outline]`` as ``#RRGGBB``; an empty entry (or ``None``)
    #: keeps the look's own colour.
    palette: list[str] | None = None


# ── Clips / tracks ----------------------------------------------------------

TransitionType = Literal[
    "dissolve",
    "slideFromRight",
    "slideFromLeft",
    "fadeToBlack",
    "fadeToWhite",
    "whipLeft",
    "whipRight",
    "whipUp",
    "turnLeft",
    "turnRight",
    "zoomThrough",
    "flash",
    "glitch",
]

#: How the footage moves on every beat.
BeatEffect = Literal["none", "punch", "tilt", "shake"]


class TransitionEffect(CamelModel):
    """Transition into the next clip, centered on the cut (Diffusion's rule).

    Stored on the *outgoing* clip, matching Diffusion's ``<sequence>`` /
    ``Transition`` trait semantics.
    """

    type: TransitionType = "dissolve"
    duration: float = 1.0


class Clip(CamelModel):
    """One footage cut (mirror of Diffusion's ``<video>`` + ``TimingProps``)."""

    id: str
    src: str
    name: str | None = None
    start: Time = 0
    end: Time | None = None
    source_in: Time = 0
    source_out: Time | None = None
    playback_rate: float = 1
    object_fit: ObjectFit = "cover"
    volume_db: float = 0
    muted: bool = False
    transition: TransitionEffect | None = None
    transform: Transform = Field(default_factory=Transform)


class ClipTrack(CamelModel):
    """A non-overlapping sequence of clips (Diffusion's ``<sequence>``)."""

    id: str
    name: str | None = None
    clips: list[Clip] = Field(default_factory=list)


class LyricWord(CamelModel):
    """A timed word; identical shape to Diffusion's ``TranscriptWord``."""

    text: str
    start: float
    end: float
    #: Font for this word only (``None`` = the track's font).
    font_family: str | None = None
    #: The artist wants this word big (looks also pick held words themselves).
    big: bool = False


class LyricLine(CamelModel):
    """One rendered lyric line with per-word karaoke timings."""

    id: str
    text: str
    start: float
    end: float
    words: list[LyricWord] = Field(default_factory=list)


class LyricTrack(CamelModel):
    """Karaoke overlay (Diffusion's ``<captions>`` + ``WordGroup`` model)."""

    id: str
    name: str | None = None
    style: LyricStyle = Field(default_factory=LyricStyle)
    lines: list[LyricLine] = Field(default_factory=list)


class AudioTrack(CamelModel):
    """The music bed (Diffusion's ``<audio>`` + ``AudioTrackProps``)."""

    id: str
    src: str
    volume_db: float = 0
    muted: bool = False
    start: Time = 0
    end: Time | None = None
    source_in: Time = 0


# ── Scene / Timeline ----------------------------------------------------------


class Scene(CamelModel):
    """A clipped, playable frame (Diffusion's ``<scene>`` under ``<stage>``)."""

    id: str
    name: str | None = None
    width: int | None = None
    height: int | None = None
    background: str = "#000000"
    workarea: tuple[float, float] | None = None
    video_tracks: list[ClipTrack] = Field(default_factory=list)
    lyric_tracks: list[LyricTrack] = Field(default_factory=list)


class Timeline(CamelModel):
    """The composition root (Diffusion's ``<stage>``)."""

    version: Literal[1] = 1
    fps: int = 30
    width: int = 1080
    height: int = 1920
    background: str = "#000000"
    audio: AudioTrack | None = None
    scenes: list[Scene] = Field(default_factory=list)
    #: Detected song beats in timeline seconds (snippet-relative). Drives the
    #: footage punch-in and lyric kicks at render time.
    beats: list[float] = Field(default_factory=list)
    beat_effect: BeatEffect = "punch"

    # ── helpers ──────────────────────────────────────────────────────────
    def scene_size(self, scene: Scene) -> tuple[int, int]:
        return (scene.width or self.width, scene.height or self.height)

    def scene_duration(self, scene: Scene) -> float:
        """Resolved play length of a scene in seconds."""
        if scene.workarea is not None:
            return max(0.0, scene.workarea[1] - scene.workarea[0])
        end = 0.0
        for track in scene.video_tracks:
            for clip in track.clips:
                end = max(end, clip.end or clip.start)
        for track in scene.lyric_tracks:
            for line in track.lines:
                end = max(end, line.end)
        return max(0.0, end)


# ── Validation result ---------------------------------------------------------

ValidationCode = Literal[
    "black-frames",
    "no-visuals",
    "never-visible",
    "zero-duration",
    "transparent",
    "source-error",
    "cut-off-beat",
    "transition-too-long",
    "clip-out-of-source",
]
Severity = Literal["error", "warning"]


class ValidationStats(CamelModel):
    nodes: int = 0
    by_kind: dict[str, int] = Field(default_factory=dict)
    depth: int = 0
    duration: float = 0.0


class ValidationIssue(CamelModel):
    code: ValidationCode
    severity: Severity
    message: str
    node: str | None = None
    ranges: list[tuple[float, float]] | None = None


class ValidationResult(CamelModel):
    stats: ValidationStats = Field(default_factory=ValidationStats)
    issues: list[ValidationIssue] = Field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(issue.severity == "error" for issue in self.issues)


# ── Schema export -----------------------------------------------------------

SCHEMA_PATH = (
    Path(__file__).resolve().parents[3] / "docs" / "schema" / "timeline.schema.json"
)


def timeline_to_wire(timeline: "Timeline") -> dict[str, Any]:
    """Serialize a timeline to camelCase wire JSON (the shared contract)."""
    return timeline.model_dump(mode="json", by_alias=True)


def write_json_schema(path: Path = SCHEMA_PATH) -> Path:
    """Write the single-source-of-truth JSON schema for the Timeline model.

    Uses camelCase aliases so the schema matches the TypeScript mirror and the
    sample fixture exactly.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json_dumps(Timeline.model_json_schema(by_alias=True)),
        encoding="utf-8",
    )
    return path


def json_dumps(obj: Any) -> str:
    import json

    return json.dumps(obj, indent=2, sort_keys=False) + "\n"
