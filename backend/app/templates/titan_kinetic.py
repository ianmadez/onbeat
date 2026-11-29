"""titan_kinetic template — massive single-word center punch on every vocal hit."""

from __future__ import annotations

from typing import Any

from ..models.timeline import (
    AudioTrack,
    ClipTrack,
    LyricLine,
    LyricStyle,
    LyricTrack,
    LyricWord,
    Scene,
    Timeline,
)
from .base import (
    ClipAsset,
    ParamSpec,
    TemplateContext,
    beat_slots,
    get_available_fonts,
    register,
    scatter_footage_clips,
    slice_beats,
    slice_words,
)


class TitanKineticTemplate:
    name = "titan_kinetic"
    description = "Massive single-word kinetic typography centered on each vocal hit."

    @property
    def param_specs(self) -> list[ParamSpec]:
        fonts = get_available_fonts()
        return [
            ParamSpec("audio_start", "number", 0.0, "Snippet start (s in the song)"),
            ParamSpec("source_in", "number", 0.0, "Initial footage offset (s)"),
            ParamSpec(
                "font_family",
                "select",
                fonts[0],
                "Lyric Font",
                "one of: " + ", ".join(fonts),
            ),
            ParamSpec("font_size", "integer", 210, "Font size (px)"),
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
        selected_font = str(ctx.params.get("font_family") or get_available_fonts()[0])
        font_size = float(ctx.params.get("font_size", 210))
        position = str(ctx.params.get("position", "center"))
        base_in = float(ctx.params.get("source_in", 0.0))

        words = slice_words(ctx.lyric_words, audio_start, duration)
        beats = slice_beats(ctx.beat_grid, audio_start, duration)
        clips = list(ctx.footage_clips) or [
            ClipAsset(id="fallback", path="", duration=duration)
        ]
        slots = beat_slots(beats, duration, len(clips))

        track_clips = scatter_footage_clips(clips, slots, base_in=base_in)
        track = ClipTrack(id="footage", name="Footage", clips=track_clips)

        # Single word per line: each word replaces the last instantly
        lines: list[LyricLine] = []
        for i, w in enumerate(words):
            word_text = w.text.strip().upper()
            word_end = (
                words[i + 1].start
                if (i + 1 < len(words) and words[i + 1].start - w.end < 0.25)
                else w.end
            )
            lines.append(
                LyricLine(
                    id=f"w{i}",
                    text=word_text,
                    start=round(w.start, 3),
                    end=round(max(w.start + 0.1, word_end), 3),
                    words=[LyricWord(text=word_text, start=w.start, end=w.end)],
                )
            )

            margin_v = (
                280
                if position == "lower_third"
                else 260 if position == "top_header" else 0
            )
            lyrics = LyricTrack(
                id="lyrics",
                name="Lyrics",
                style=LyricStyle(
                    font_family=selected_font,
                    font_size=font_size,
                    vertical_align=position,
                    text_align="center",
                    margin_v=margin_v,
                    outline=6,
                    karaoke="none",
                    text_case="upper",
                    letter_spacing=1,
                ),
                lines=lines,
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


register(TitanKineticTemplate())
