"""``LyricTrack`` -> ASS (Advanced SubStation Alpha) renderer.

Upgrade of ``cli_pipeline.py generate_ass_subtitles``: parametrized canvas
(PlayRes from the Timeline), full style mapping from ``LyricStyle``, and three
karaoke modes (``word`` / ``line`` / ``none``).

ASS karaoke semantics: with ``{\\k{cs}}`` tags, each word sweeps from
PrimaryColour to SecondaryColour as its ``\\k`` centiseconds elapse.
"""

from __future__ import annotations

import re
from pathlib import Path

from ...models.timeline import LyricStyle, LyricTrack, Scene, Timeline
from .lyric_presets import _clean, render_events

ASS_COLUMN_ALIGN = {"left": 1, "center": 2, "right": 3}
ASS_ROW_ALIGN = {"bottom": 0, "center": 1, "top": 2}

_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
ScaledBorderAndShadow: yes
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{style_line}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ass_color(hex_color: str, alpha: float = 0.0) -> str:
    """``#RRGGBB`` / ``#AARRGGBB`` -> ASS ``&HAABBGGRR`` (alpha 0-255)."""
    s = hex_color.lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) == 6:
        r, g, b = s[0:2], s[2:4], s[4:6]
        aa = f"{int(round(max(0.0, min(1.0, alpha)) * 255)):02X}"
    elif len(s) == 8:
        aa, r, g, b = s[0:2], s[2:4], s[4:6], s[6:8]
    else:
        aa, r, g, b = "00", "FF", "FF", "FF"
    return f"&H{aa}{b}{g}{r}"


def style_line(style: LyricStyle, fontname: str | None = None) -> str:
    # commas separate fields in this line
    fontname = (fontname or style.font_family or "Arial").replace(",", " ")
    fontsize = int(style.font_size or 72)
    primary = ass_color(style.color)
    secondary = ass_color(style.highlight_color)
    outline = ass_color(style.outline_color)
    back = ass_color(style.shadow.color) if style.shadow else ass_color("#000000")

    weight = style.font_weight
    bold = (
        1
        if (isinstance(weight, int) and weight >= 600)
        or weight in ("bold", "700", "800", "900")
        else 0
    )
    italic = 1 if style.font_style == "italic" else 0
    outline_w = max(0, int(style.outline or 0))
    shadow_w = 1 if style.shadow else 0

    # Map vertical placement to ASS numpad alignment & MarginV
    # 5 = Dead Center, 2 = Bottom Center (Lower Third), 8 = Top Center (Header)
    align_mode = str(style.vertical_align or "center").lower()
    if align_mode in ("lower_third", "bottom"):
        alignment = 2
        margin_v = int(style.margin_v if style.margin_v else 280)
    elif align_mode in ("top_header", "top"):
        alignment = 8
        margin_v = int(style.margin_v if style.margin_v else 260)
    else:  # "center"
        alignment = 5
        margin_v = 0

    return (
        f"Style: Default,{fontname},{fontsize},{primary},{secondary},{outline},{back},"
        f"{bold},{italic},0,0,100,100,{int(style.letter_spacing or 0)},0,1,{outline_w},"
        f"{shadow_w},{alignment},0,0,{margin_v},1"
    )


def format_ass_time(seconds: float) -> str:
    """Seconds -> ASS ``H:MM:SS.cs`` (centiseconds)."""
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    centis = min(99, int(round((seconds - int(seconds)) * 100)))
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


def _apply_case(text: str, case: str) -> str:
    """Apply casing ONLY to printable lyric text, preserving ASS override tags {...}."""
    if case not in ("upper", "lower"):
        return text
    parts = re.split(r"(\{.*?\})", text)
    for i, p in enumerate(parts):
        if not p.startswith("{"):
            parts[i] = p.upper() if case == "upper" else p.lower()
    return "".join(parts)


def build_ass(
    timeline: Timeline,
    scene: Scene,
    lyric_track: LyricTrack,
    *,
    base_offset: float = 0.0,
    font_names: dict[str, str] | None = None,
) -> str:
    """Render ``lyric_track`` to an ASS document with kinetic word-by-word pop-in."""
    width, height = timeline.scene_size(scene)
    style = lyric_track.style or LyricStyle()
    names = font_names or {}

    header = _HEADER.format(width=width, height=height, style_line=style_line(style, names.get(style.font_family)))
    if style.preset:
        return header + "\n".join(
            render_events(
                lyric_track,
                style,
                width,
                height,
                offset=base_offset,
                beats=timeline.beats,
                font_names=names,
            )
        )
    events = []

    for line in lyric_track.lines:
        words = line.words
        # Progressive Pop-In: words appear on-screen one by one on their spoken timestamps
        if words and len(words) > 1:
            for k in range(len(words)):
                cur_word = words[k]
                start_sec = max(0.0, cur_word.start + base_offset)

                # Each word stays visible until the next word enters (or until the line finishes)
                if k + 1 < len(words):
                    next_word = words[k + 1]
                    end_sec = max(start_sec + 0.05, next_word.start + base_offset)
                else:
                    end_sec = max(start_sec + 0.1, line.end + base_offset)

                # Reveal words 0 through k progressively
                accumulated = " ".join(_clean(w.text) for w in words[: k + 1])
                text = _apply_case(accumulated, style.text_case)
                events.append(
                    f"Dialogue: 0,{format_ass_time(start_sec)},{format_ass_time(end_sec)},Default,,0,0,0,,{text}"
                )
        else:
            # Single word or raw text: pops in alone and disappears
            text = _apply_case(_clean(line.text), style.text_case)
            start = format_ass_time(max(0.0, line.start + base_offset))
            end = format_ass_time(max(line.start + 0.1, line.end + base_offset))
            events.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}")

    return header + "\n".join(events)


def write_ass(
    timeline: Timeline,
    scene: Scene,
    lyric_track: LyricTrack,
    path: str | Path,
    *,
    base_offset: float = 0.0,
    font_names: dict[str, str] | None = None,
) -> Path:
    path = Path(path)
    path.write_text(
        build_ass(timeline, scene, lyric_track, base_offset=base_offset, font_names=font_names),
        encoding="utf-8",
    )
    return path
