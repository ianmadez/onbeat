"""type_roulette template — alternating typography with kinetic word pop-in."""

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


class TypeRouletteTemplate:
    name = "type_roulette"
    description = (
        "Poster typography with words popping in one by one in alternating typefaces."
    )

    @property
    def param_specs(self) -> list[ParamSpec]:
        fonts = get_available_fonts()
        accent_default = fonts[1] if len(fonts) > 1 else fonts[0]
        return [
            ParamSpec("audio_start", "number", 0.0, "Snippet start (s in the song)"),
            ParamSpec("words_per_line", "integer", 4, "Words per phrase group"),
            ParamSpec("source_in", "number", 0.0, "Initial footage offset (s)"),
            ParamSpec(
                "font_family",
                "select",
                fonts[0],
                "Primary Font",
                "one of: " + ", ".join(fonts),
            ),
            ParamSpec(
                "accent_font",
                "select",
                accent_default,
                "Accent Font",
                "one of: " + ", ".join(fonts),
            ),
            ParamSpec("font_size", "integer", 135, "Font size (px)"),
            ParamSpec(
                "position",
                "select",
                "center",
                "Text Position",
                "one of: center, lower_third",
            ),
        ]

    def render(self, ctx: TemplateContext) -> Timeline:
        duration = max(ctx.target_duration, 1e-6)
        audio_start = float(ctx.params.get("audio_start", 0.0))
        fonts = get_available_fonts()
        primary_font = str(ctx.params.get("font_family") or fonts[0])
        accent_font = str(
            ctx.params.get("accent_font") or (fonts[1] if len(fonts) > 1 else fonts[0])
        )
        font_size = float(ctx.params.get("font_size", 135))
        words_per_line = max(1, int(ctx.params.get("words_per_line", 4)))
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

        # Build lines with alternating inline font tags
        lines: list[LyricLine] = []
        for i in range(0, len(words), words_per_line):
            chunk = words[i : i + words_per_line]
            if not chunk:
                continue

            chunk_words: list[LyricWord] = []
            for j, w in enumerate(chunk):
                fn = accent_font if j % 2 == 1 else primary_font
                # Lowercase \fn and preserve original family name
                word_tagged = f"{{\\fn{fn}}}{w.text}"
                chunk_words.append(
                    LyricWord(text=word_tagged, start=w.start, end=w.end)
                )

            lines.append(
                LyricLine(
                    id=f"roulette{i // words_per_line}",
                    text=" ".join(cw.text for cw in chunk_words),
                    start=round(chunk[0].start, 3),
                    end=round(chunk[-1].end + 0.25, 3),
                    words=chunk_words,
                )
            )

        margin_v = 280 if position == "lower_third" else 0
        lyrics = LyricTrack(
            id="lyrics",
            name="Lyrics",
            style=LyricStyle(
                font_family=primary_font,
                font_size=font_size,
                vertical_align=position,
                text_align="center",
                margin_v=margin_v,
                outline=5,
                karaoke="none",  # No karaoke sweeps; pop-in handled progressively
                text_case="upper",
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


register(TypeRouletteTemplate())
