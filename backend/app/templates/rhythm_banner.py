"""rhythm_banner: lines break where the singer breathes."""

from __future__ import annotations

from ..models.timeline import Timeline
from .base import (
    ParamSpec,
    TemplateContext,
    assemble,
    common_specs,
    lyric_line,
    register,
    snippet_words,
    words_on_screen,
)


class RhythmBannerTemplate:
    name = "rhythm_banner"
    description = "Lines follow the singer: short phrases, big type."

    @property
    def param_specs(self) -> list[ParamSpec]:
        return [
            *common_specs(font_size=125, size_param="base_font_size"),
            ParamSpec("words_per_line", "integer", 5, "Words on screen"),
        ]

    def render(self, ctx: TemplateContext) -> Timeline:
        most = words_on_screen(ctx) or 5
        lines = lyric_line(snippet_words(ctx), max_words=most, max_duration=60.0, max_gap=0.45, prefix="banner")
        return assemble(ctx, lines, font_size=125, size_param="base_font_size", text_case="upper", max_words=most)


register(RhythmBannerTemplate())
