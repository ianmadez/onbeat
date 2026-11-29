"""stacked_cluster template — multi-line lyric clusters grouped vertically."""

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


class StackedClusterTemplate:
    name = "stacked_cluster"
    description = (
        "Stacked 3-line lyric clusters with vertical grouping and karaoke reveals."
    )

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
            ParamSpec("font_size", "integer", 115, "Font size (px)"),
            ParamSpec("lines_per_card", "integer", 3, "Lines stacked per card"),
            ParamSpec("words_per_line", "integer", 2, "Words per stacked row"),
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
        selected_font = str(ctx.params.get("font_family") or get_available_fonts()[0])
        font_size = float(ctx.params.get("font_size", 115))
        lines_per_card = max(1, int(ctx.params.get("lines_per_card", 3)))
        words_per_line = max(1, int(ctx.params.get("words_per_line", 2)))
        words_per_card = lines_per_card * words_per_line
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

        # Build multi-line cards using ASS \N line breaks
        lines: list[LyricLine] = []
        for i in range(0, len(words), words_per_card):
            chunk = words[i : i + words_per_card]
            if not chunk:
                continue

            card_start = chunk[0].start
            card_end = chunk[-1].end + 0.35

            # Mark the start of every new row with \\N so pop-in builds the stack naturally
            row_words: list[LyricWord] = []
            for r in range(0, len(chunk), words_per_line):
                sub_row = chunk[r : r + words_per_line]
                for idx, w in enumerate(sub_row):
                    prefix = r"\N" if (r > 0 and idx == 0) else ""
                    row_words.append(
                        LyricWord(text=f"{prefix}{w.text}", start=w.start, end=w.end)
                    )

            lines.append(
                LyricLine(
                    id=f"card{i // words_per_card}",
                    text=" ".join(cw.text for cw in row_words),
                    start=round(card_start, 3),
                    end=round(card_end, 3),
                    words=row_words,
                )
            )

        margin_v = 280 if position == "lower_third" else 0
        lyrics = LyricTrack(
            id="lyrics",
            name="Lyrics",
            style=LyricStyle(
                font_family=selected_font,
                font_size=font_size,
                vertical_align=position,
                text_align="center",
                margin_v=margin_v,
                outline=5,
                karaoke="word",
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


register(StackedClusterTemplate())
