"""beat_cut template with crossfades and dynamic scene jumps."""

from __future__ import annotations

from typing import Any

from ..models.timeline import (
    AudioTrack,
    ClipTrack,
    LyricStyle,
    LyricTrack,
    Scene,
    Timeline,
    TransitionEffect,
)
from .base import (
    ClipAsset,
    ParamSpec,
    TemplateContext,
    beat_slots,
    footage_clip,
    get_available_fonts,
    lyric_line,
    register,
    slice_beats,
    slice_words,
)

_TRANSITIONS = (
    "dissolve",
    "slideFromRight",
    "slideFromLeft",
    "fadeToBlack",
    "fadeToWhite",
)


class BeatCutTemplate:
    name = "beat_cut"
    description = "Footage cut on beats with crossfades and scene jumps."

    @property
    def param_specs(self) -> list[ParamSpec]:
        fonts = get_available_fonts()
        return [
            ParamSpec("audio_start", "number", 0.0, "Snippet start (s in the song)"),
            ParamSpec("words_per_line", "integer", 4, "Lyric words per line"),
            ParamSpec("source_in", "number", 0.0, "Initial footage offset (s)"),
            ParamSpec(
                "transition",
                "select",
                "dissolve",
                "Transition style",
                "one of: " + ", ".join(_TRANSITIONS),
            ),
            ParamSpec("transition_duration", "number", 0.5, "Transition length (s)"),
            ParamSpec(
                "font_family",
                "select",
                fonts[0],
                "Lyric Font",
                "one of: " + ", ".join(fonts),
            ),
            ParamSpec("font_size", "integer", 130, "Font size (px)"),
            ParamSpec(
                "position",
                "select",
                "center",
                "Text Position",
                "one of: center, lower_third, top_header",
            ),
        ]

    def render(self, ctx: TemplateContext) -> Timeline:
        duration = max(ctx.target_duration, 1e-6)
        audio_start = float(ctx.params.get("audio_start", 0.0))
        transition_name = ctx.params.get("transition", "dissolve")
        if transition_name not in _TRANSITIONS:
            transition_name = "dissolve"

        selected_font = str(ctx.params.get("font_family") or get_available_fonts()[0])
        font_size = float(ctx.params.get("font_size", 130))
        position = str(ctx.params.get("position", "center"))

        words = slice_words(ctx.lyric_words, audio_start, duration)
        beats = slice_beats(ctx.beat_grid, audio_start, duration)
        clips = list(ctx.footage_clips) or [
            ClipAsset(id="fallback", path="", duration=duration)
        ]
        slots = beat_slots(beats, duration, len(clips))
        transition_duration = float(ctx.params.get("transition_duration", 0.5))
        base_in = float(ctx.params.get("source_in", 0.0))

        track_clips = []
        GOLDEN_RATIO = 0.61803398875
        for i, (start, end) in enumerate(slots):
            transition = None
            if i < len(slots) - 1:
                window = min(end - start, slots[i + 1][1] - start) / 2
                length = max(0.1, min(transition_duration, window))
                transition = TransitionEffect(type=transition_name, duration=length)

            asset = clips[i % len(clips)]
            slot_dur = max(0.1, end - start)
            asset_dur = (
                asset.duration
                if asset.duration and asset.duration > slot_dur
                else 180.0
            )
            max_start = max(1.0, asset_dur - slot_dur)

            scatter_factor = ((i + 1) * GOLDEN_RATIO) % 1.0
            slot_source_in = (base_in + (scatter_factor * max_start)) % max_start

            track_clips.append(
                footage_clip(
                    asset,
                    start,
                    end,
                    source_in=round(slot_source_in, 3),
                    transition=transition,
                    clip_id=f"clip{i}",
                )
            )

        track = ClipTrack(id="footage", name="Footage", clips=track_clips)

        lyrics = LyricTrack(
            id="lyrics",
            name="Lyrics",
            style=LyricStyle(
                font_family=selected_font,
                font_size=font_size,
                vertical_align=position,
                text_align="center",
                margin_v=(
                    280
                    if position == "lower_third"
                    else 260 if position == "top_header" else 0
                ),
                outline=5,
            ),
            lines=lyric_line(words, max_words=int(ctx.params.get("words_per_line", 4))),
        )

        audio_path = ctx.params.get("audio_path")
        audio = None
        if audio_path:
            audio = AudioTrack(
                id="music",
                src=str(audio_path),
                start=0,
                end=duration,
                source_in=audio_start,
                volume_db=float(ctx.params.get("audio_volume_db", 0.0)),
            )

        scene = Scene(
            id="main",
            name="Main",
            video_tracks=[track],
            lyric_tracks=[lyrics],
        )
        return Timeline(
            width=ctx.canvas.width,
            height=ctx.canvas.height,
            fps=ctx.canvas.fps,
            audio=audio,
            scenes=[scene],
        )


register(BeatCutTemplate())
