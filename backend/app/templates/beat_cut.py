"""beat_cut: shots change on the beat, with moving transitions between them."""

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


class BeatCutTemplate:
    name = "beat_cut"
    description = "Cuts on the beat with whips, turns, zooms and flashes between shots."

    @property
    def param_specs(self) -> list[ParamSpec]:
        return [
            *common_specs(),
            ParamSpec("words_per_line", "integer", 0, "Words on screen (0 = automatic)"),
        ]

    def render(self, ctx: TemplateContext) -> Timeline:
        most = words_on_screen(ctx)
        lines = lyric_line(snippet_words(ctx), max_words=most or 4)
        return assemble(ctx, lines, max_words=most)


register(BeatCutTemplate())
