"""rhythm_banner template — dynamic horizontal banner that auto-scales font size."""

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


class RhythmBannerTemplate:
    name = "rhythm_banner"
    description = "Adaptive horizontal banner scaling font size by vocal phrase length."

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
            ParamSpec("base_font_size", "integer", 125, "Base font size (px)"),
            ParamSpec("words_per_line", "integer", 5, "Target words per banner"),
            ParamSpec(
                "position",
                "select",
                "lower_third",
                "Text Position",
                "one of: lower_third, center, top_header",
            ),
        ]

    def render(self, ctx: TemplateContext) -> Timeline:
        duration = max(ctx.target_duration, 1e-6)
        audio_start = float(ctx.params.get("audio_start", 0.0))
        selected_font = str(ctx.params.get("font_family") or get_available_fonts()[0])
        base_size = float(ctx.params.get("base_font_size", 125))
        target_words = max(2, int(ctx.params.get("words_per_line", 5)))
        position = str(ctx.params.get("position", "lower_third"))
        base_in = float(ctx.params.get("source_in", 0.0))

        words = slice_words(ctx.lyric_words, audio_start, duration)
        beats = slice_beats(ctx.beat_grid, audio_start, duration)
        clips = list(ctx.footage_clips) or [
            ClipAsset(id="fallback", path="", duration=duration)
        ]
        slots = beat_slots(beats, duration, len(clips))

        track_clips = scatter_footage_clips(clips, slots, base_in=base_in)
        track = ClipTrack(id="footage", name="Footage", clips=track_clips)

        # Break lines dynamically and apply inline font-size overrides (\fs)
        lines: list[LyricLine] = []
        cur_words: list[Any] = []
        for w in words:
            gap = (w.start - cur_words[-1].end) if cur_words else 0.0
            if cur_words and (len(cur_words) >= target_words or gap > 0.45):
                n_words = len(cur_words)
                # Adaptive scale: short punchy lines scale up, long lines scale down
                scale = 1.35 if n_words <= 3 else 0.85 if n_words >= 6 else 1.0
                line_size = int(base_size * scale)
                line_text = f"{{\\fs{line_size}}}" + " ".join(
                    item.text.upper() for item in cur_words
                )

                lines.append(
                    LyricLine(
                        id=f"banner{len(lines)}",
                        text=line_text,
                        start=round(cur_words[0].start, 3),
                        end=round(cur_words[-1].end, 3),
                        words=[
                            LyricWord(
                                text=item.text.upper(), start=item.start, end=item.end
                            )
                            for item in cur_words
                        ],
                    )
                )
                cur_words = []
            cur_words.append(w)

        if cur_words:
            n_words = len(cur_words)
            scale = 1.35 if n_words <= 3 else 0.85 if n_words >= 6 else 1.0
            line_size = int(base_size * scale)
            line_text = f"{{\\fs{line_size}}}" + " ".join(
                item.text.upper() for item in cur_words
            )
            lines.append(
                LyricLine(
                    id=f"banner{len(lines)}",
                    text=line_text,
                    start=round(cur_words[0].start, 3),
                    end=round(cur_words[-1].end, 3),
                    words=[
                        LyricWord(
                            text=item.text.upper(), start=item.start, end=item.end
                        )
                        for item in cur_words
                    ],
                )
            )

        margin_v = (
            280 if position == "lower_third" else 260 if position == "top_header" else 0
        )
        lyrics = LyricTrack(
            id="lyrics",
            name="Lyrics",
            style=LyricStyle(
                font_family=selected_font,
                font_size=base_size,
                vertical_align=position,
                text_align="center",
                margin_v=margin_v,
                outline=5,
                karaoke="word",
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


register(RhythmBannerTemplate())
