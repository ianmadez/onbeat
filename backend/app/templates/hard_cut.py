"""hard_cut: straight cuts on the beat, nothing in between."""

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


class HardCutTemplate:
    name = "hard_cut"
    description = "Straight cuts on the beat. Clean and fast."

    @property
    def param_specs(self) -> list[ParamSpec]:
        return [
            *common_specs(transition="none"),
            ParamSpec("words_per_line", "integer", 0, "Words on screen (0 = automatic)"),
        ]

    def render(self, ctx: TemplateContext) -> Timeline:
        most = words_on_screen(ctx)
        lines = lyric_line(snippet_words(ctx), max_words=most or 4)
        return assemble(ctx, lines, transition="none", max_words=most)


register(HardCutTemplate())
