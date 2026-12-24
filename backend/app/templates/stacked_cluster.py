"""stacked_cluster: cards of a few words that build up."""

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


class StackedClusterTemplate:
    name = "stacked_cluster"
    description = "Cards of lyrics that build up, then clear."

    @property
    def param_specs(self) -> list[ParamSpec]:
        return [
            *common_specs(font_size=115),
            ParamSpec("words_per_line", "integer", 6, "Words on screen"),
        ]

    def render(self, ctx: TemplateContext) -> Timeline:
        size = words_on_screen(ctx) or 6
        lines = lyric_line(snippet_words(ctx), max_words=size, max_duration=60.0, prefix="card")
        return assemble(ctx, lines, font_size=115, max_words=size)


register(StackedClusterTemplate())
