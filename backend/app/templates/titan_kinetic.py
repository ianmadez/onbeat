"""titan_kinetic: one big word at a time."""

from __future__ import annotations

from ..models.timeline import LyricLine, LyricWord, Timeline
from .base import (
    ParamSpec,
    TemplateContext,
    assemble,
    common_specs,
    register,
    snippet_words,
)


class TitanKineticTemplate:
    name = "titan_kinetic"
    description = "One big word at a time, in capitals."

    @property
    def param_specs(self) -> list[ParamSpec]:
        return common_specs(font_size=110)

    def render(self, ctx: TemplateContext) -> Timeline:
        words = snippet_words(ctx)
        lines: list[LyricLine] = []
        for i, w in enumerate(words):
            text = w.text.strip().upper()
            # hold through tiny gaps so fast verses don't flicker
            nxt = words[i + 1].start if i + 1 < len(words) else None
            end = nxt if nxt is not None and nxt - w.end < 0.25 else w.end
            end = round(min(max(w.start + 0.1, end), max(ctx.target_duration, w.start + 0.01)), 3)
            lines.append(
                LyricLine(
                    id=f"w{i}",
                    text=text,
                    start=round(w.start, 3),
                    end=end,
                    words=[LyricWord(text=text, start=w.start, end=end, font_family=w.font, big=w.big)],
                )
            )
        return assemble(ctx, lines, font_size=110, text_case="upper", max_words=1)


register(TitanKineticTemplate())
