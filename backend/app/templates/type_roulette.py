"""type_roulette: words alternate between two fonts."""

from __future__ import annotations

from ..models.timeline import Timeline
from .base import (
    ParamSpec,
    TemplateContext,
    assemble,
    common_specs,
    get_available_fonts,
    lyric_line,
    register,
    snippet_words,
    words_on_screen,
)


class TypeRouletteTemplate:
    name = "type_roulette"
    description = "Two fonts taking turns, word by word."

    @property
    def param_specs(self) -> list[ParamSpec]:
        fonts = get_available_fonts()
        accent = fonts[1] if len(fonts) > 1 else fonts[0]
        return [
            *common_specs(font_size=135),
            ParamSpec("accent_font", "select", accent, "Accent Font", "one of: " + ", ".join(fonts)),
            ParamSpec("words_per_line", "integer", 0, "Words on screen (0 = automatic)"),
        ]

    def render(self, ctx: TemplateContext) -> Timeline:
        fonts = get_available_fonts()
        accent = str(ctx.params.get("accent_font") or (fonts[1] if len(fonts) > 1 else fonts[0]))
        most = words_on_screen(ctx)
        lines = lyric_line(snippet_words(ctx), max_words=most or 4)
        for line in lines:
            for word in line.words[1::2]:
                word.font_family = word.font_family or accent
        return assemble(ctx, lines, font_size=135, text_case="upper", max_words=most)


register(TypeRouletteTemplate())
