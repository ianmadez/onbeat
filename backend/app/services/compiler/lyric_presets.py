"""Lyric style presets: ``LyricTrack`` -> positioned, animated ASS events.

Each preset lays words out itself (measured with Pillow on the real font file)
and emits one ``Dialogue`` per word with ``\\pos``, so every word can animate on
its own. Specs and the reference videos they come from: ``docs/lyrics-style.md``.

Everything is deterministic: "randomness" (jitter, colours, tilt) is seeded by
word/phrase index, so the same timeline renders the same frames.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from functools import cached_property, lru_cache
from pathlib import Path
from typing import Callable

from ...models.timeline import LyricStyle, LyricTrack

PRESETS = ("accent-build", "hero-word", "echo-stack", "confetti-type", "grain-stamp")

LIME = "#F2FF8C"
VIOLET = "#9B7BFF"
GOLD = "#FFB43C"
PASTELS = ("#9FF5D0", "#FFE38A", "#B7A6FF", "#FF9FB0", "#8FD3FF", "#F2F2F2")


# ── words and phrases ──────────────────────────────────────────────────────


@dataclass
class W:
    text: str
    start: float
    end: float
    index: int  # global word index (seeds jitter/colour)
    joined: bool = False  # second half of a split word: no space before it
    font: str | None = None  # this word's own font (None = the track's)
    big: bool = False  # the artist made it big
    scale: float = 1.0  # drawn this much larger than the words around it

    @property
    def held(self) -> float:
        return max(0.0, self.end - self.start)


# ── two-part pop for long compound words ───────────────────────────────────
# "motherfuckers" lands as "mother" then "fuckers", the way it's rapped.

COMPOUND_PREFIXES = (
    "mother", "every", "any", "some", "under", "over", "never", "nother",
    "after", "other", "water", "counter", "super", "inter", "hyper",
)
_VOWELS = re.compile(r"[aeiouy]+", re.I)


def syllables(word: str) -> int:
    """Rough English syllable count: vowel groups, minus a silent final 'e'."""
    w = re.sub(r"[^a-z]", "", word.lower())
    n = len(_VOWELS.findall(w))
    if w.endswith("e") and not w.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(1, n)


def split_compound(word: str) -> tuple[str, str] | None:
    """Split a 4+ syllable word into two poppable halves, or ``None``.

    Known compound prefixes win (mother|fuckers, every|body); otherwise split
    after the middle syllable, between consonants.
    """
    letters = re.sub(r"[^A-Za-z]", "", word)
    if len(letters) < 8 or syllables(word) < 4:
        return None
    low = word.lower()
    for pre in COMPOUND_PREFIXES:
        if low.startswith(pre) and len(re.sub(r"[^a-z]", "", low[len(pre):])) >= 3:
            return word[: len(pre)], word[len(pre):]
    groups = list(_VOWELS.finditer(word))
    half = len(groups) // 2
    # boundary between vowel group half-1 and half: split the consonant run in two
    a, b = groups[half - 1].end(), groups[half].start()
    cut = a + max(1, (b - a) // 2) if b - a >= 2 else a
    if cut <= 2 or cut >= len(word) - 2:
        return None
    return word[:cut], word[cut:]


def _split_words(words: list[W]) -> list[W]:
    out: list[W] = []
    for w in words:
        parts = split_compound(w.text)
        if parts is None:
            out.append(W(w.text, w.start, w.end, len(out), font=w.font, big=w.big))
            continue
        share = syllables(parts[0]) / max(1, syllables(parts[0]) + syllables(parts[1]))
        mid = w.start + (w.end - w.start) * share
        out.append(W(parts[0], w.start, mid, len(out), font=w.font, big=w.big))
        out.append(W(parts[1], mid, w.end, len(out), joined=True, font=w.font, big=w.big))
    return out


@dataclass
class Phrase:
    words: list[W]
    index: int
    show_until: float  # hard clear: next phrase start, or last word end + tail


def _clean(text: str) -> str:
    """Plain words only: a stray ``{tag}`` would be drawn as text or break the line."""
    text = re.sub(r"\{[^}]*\}", "", text)
    text = re.sub(r"\\[Nnh]", " ", text)
    return re.sub(r"[{}\\\r\n]", "", text).strip()


def phrases_of(
    track: LyricTrack,
    *,
    max_words: int,
    gap: float = 0.6,
    tail: float = 0.5,
    offset: float = 0.0,
    respect_lines: bool = True,
) -> list[Phrase]:
    """Flatten the track's words and regroup them into phrases.

    A phrase breaks on a silence longer than ``gap``, on a source line break
    followed by any gap, or after ``max_words`` words.
    """
    if track.style and track.style.max_words:
        max_words = min(max_words, track.style.max_words)
    words: list[W] = []
    line_starts: set[int] = set()
    for line in track.lines:
        line_starts.add(len(words))
        src = line.words or []
        if not src and line.text.strip():
            # Untimed line: spread its words evenly across the line.
            parts = _clean(line.text).split()
            step = (line.end - line.start) / max(1, len(parts))
            for k, part in enumerate(parts):
                t = line.start + k * step
                words.append(W(part, t + offset, t + step + offset, len(words)))
            continue
        for w in src:
            text = _clean(w.text)
            if text:
                words.append(W(text, w.start + offset, w.end + offset, len(words), font=w.font_family, big=w.big))

    # Words that overlap (hand-edited or misheard times) end where the next starts.
    for w, following in zip(words, words[1:]):
        if w.start < following.start < w.end:
            w.end = following.start

    # Split long compounds; remap line starts onto the new indexes.
    starts_at = {words[i].start for i in line_starts if i < len(words)}
    words = _split_words(words)
    line_starts = {i for i, w in enumerate(words) if not w.joined and w.start in starts_at}

    groups: list[list[W]] = []
    for i, w in enumerate(words):
        if not groups:
            groups.append([w])
            continue
        if w.joined:  # never break a word across phrases
            groups[-1].append(w)
            continue
        prev = groups[-1][-1]
        silence = w.start - prev.end
        if (
            len(groups[-1]) >= max_words
            or silence > gap
            or (respect_lines and i in line_starts and silence > 0.15)
        ):
            groups.append([w])
        else:
            groups[-1].append(w)

    out: list[Phrase] = []
    for k, group in enumerate(groups):
        nxt = groups[k + 1][0].start if k + 1 < len(groups) else None
        until = group[-1].end + tail
        if nxt is not None:
            until = min(until, nxt)  # never two phrases on top of each other
        out.append(Phrase(group, k, until))
    return out


def seeded(index: int, salt: str = "") -> float:
    """Deterministic value in [0, 1) for ``index``."""
    digest = hashlib.blake2s(f"{salt}:{index}".encode(), digest_size=4).digest()
    return int.from_bytes(digest, "big") / 2**32


def is_emphasis(w: W, phrase: Phrase) -> bool:
    """A word the singer leans on: held long, or a long word at a phrase end."""
    last = w is phrase.words[-1]
    return w.big or w.held >= 0.45 or (len(w.text) >= 6 and w.held >= 0.3) or (last and w.held >= 0.3)


# ── measuring ──────────────────────────────────────────────────────────────


@lru_cache(maxsize=256)
def _pil_font(path: str, size: int):
    from PIL import ImageFont

    return ImageFont.truetype(path, size)


@lru_cache(maxsize=64)
def libass_em_ratio(path: str) -> float:
    try:
        from fontTools.ttLib import TTFont

        with TTFont(path, lazy=True) as font:
            upem = font["head"].unitsPerEm
            os2 = font["OS/2"] if "OS/2" in font else None
            height = (os2.usWinAscent + os2.usWinDescent) if os2 else 0
            if height <= 0:
                hhea = font["hhea"]
                height = hhea.ascent - hhea.descent
        return upem / height if height > 0 else 1.0
    except Exception:  # noqa: BLE001
        return 1.0


@dataclass
class Measure:
    """Text width in canvas pixels, and the name libass knows each font by.

    ``names`` maps a family to its name in the render's font folder (see
    ``fonts.fonts_for_render``); empty means the family's own name.
    """

    family: str
    names: dict[str, str] = field(default_factory=dict)
    _others: dict[str, "Measure"] = field(default_factory=dict)

    @cached_property
    def faces(self) -> tuple[str | None, str | None]:
        """Font files for regular and bold, looked up once per render."""
        from ...services.fonts import find_faces, prepared

        regular, bold = find_faces(self.family)
        return (
            str(prepared(regular)) if regular else None,
            str(prepared(bold, True)) if bold else None,
        )

    @property
    def path(self) -> str | None:
        return self.faces[0]

    @cached_property
    def em_ratio(self) -> float:
        """libass ``\\fs`` -> em size.

        libass scales a font so ascent + descent (OS/2 win metrics, else hhea)
        equals ``\\fs``; Pillow's size is the em. Tall fonts (Anton) differ a lot.
        """
        if self.path is None:
            return 1.0
        return libass_em_ratio(self.path)

    def width(self, text: str, size: float, bold: bool = False) -> float:
        regular, heavy = self.faces
        size = size * self.em_ratio
        try:
            path = heavy if bold and heavy else regular
            if path is None:
                raise OSError
            # measured large, then scaled: whole-pixel sizes round too much
            w = float(_pil_font(path, 200).getlength(text)) * size / 200
        except Exception:  # noqa: BLE001 - unknown font: estimate
            w = 0.56 * size * len(text)
        return w  # libass thickens fake bold without widening it

    # ── words with their own font ──────────────────────────────────────────
    def of(self, w: W) -> "Measure":
        if not w.font or w.font == self.family:
            return self
        if w.font not in self._others:
            self._others[w.font] = Measure(w.font, self.names)
        return self._others[w.font]

    def size_for(self, w: W, size: float) -> float:
        """``\\fs`` giving this word's font the same letter size as the rest."""
        other = self.of(w)
        return w.scale * (size if other is self else size * self.em_ratio / (other.em_ratio or 1.0))

    def word(self, w: W, text: str, size: float, bold: bool = False) -> float:
        return self.of(w).width(text, self.size_for(w, size), bold=bold)

    def fs(self, w: W, size: float) -> str:
        """Font tags for one word at ``size``."""
        name = f"\\fn{self.names.get(w.font, w.font)}" if w.font and self.of(w) is not self else ""
        return f"{name}\\fs{round(self.size_for(w, size), 1):g}"


def fit(m: Measure, text: str, target_w: float, lo: float, hi: float, bold: bool = False) -> float:
    """Font size at which ``text`` is ``target_w`` wide, clamped to [lo, hi].

    Sizing by width (not points) keeps narrow and wide fonts equally present.
    """
    probe = 100.0
    width = max(1.0, m.width(text, probe, bold=bold))
    # lo/hi are glyph (em) sizes; libass \fs is taller for tall fonts.
    r = m.em_ratio or 1.0
    return max(lo / r, min(hi / r, probe * target_w / width))


def shrink(
    m: Measure,
    words: list[W],
    texts: list[str],
    size: float,
    max_w: float,
    *,
    bold: bool = False,
    rows: int = 5,
    layout: Callable[[list[float], Gaps, float], list[list[int]]] | None = None,
) -> float:
    """Smaller type when a long word would leave the frame or rows pile up."""
    for _ in range(40):
        widths = [m.word(w, t, size, bold=bold) for w, t in zip(words, texts)]
        space = m.width(" ", size, bold=bold) or size * 0.28
        lines = (layout or wrap)(widths, gaps(words, space), max_w)
        widest = max(_span(widths, gaps(words, space), r[0], r[-1] + 1) for r in lines)
        if widest <= max_w and len(lines) <= rows:
            break
        size *= max(0.6, min(0.95, max_w / widest * 0.995))
    return size


def user_scale(style: LyricStyle) -> float:
    """The template's font_size nudges preset sizing (84 = neutral)."""
    return max(0.8, min(1.3, (style.font_size or 84) / 84))


# ── ASS helpers ────────────────────────────────────────────────────────────


def col(hex_color: str) -> str:
    """``#RRGGBB`` -> ASS override colour ``&HBBGGRR&``."""
    s = hex_color.lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    s = s[-6:].upper().rjust(6, "F")
    return f"&H{s[4:6]}{s[2:4]}{s[0:2]}&"


def ts(seconds: float) -> str:
    seconds = max(0.0, seconds)
    cs = int(round(seconds * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def shift(tags: str, dx: float, dy: float) -> str:
    """Move positioned tags (``\\pos``, ``\\org``, ``\\clip``) by ``dx``, ``dy``."""
    tags = re.sub(
        r"\\(pos|org)\((-?[\d.]+),(-?[\d.]+)\)",
        lambda m: f"\\{m[1]}({float(m[2]) + dx:.0f},{float(m[3]) + dy:.0f})",
        tags,
    )
    return re.sub(
        r"\\clip\((-?[\d.]+),(-?[\d.]+),(-?[\d.]+),(-?[\d.]+)\)",
        lambda m: f"\\clip({float(m[1]) + dx:.0f},{float(m[2]) + dy:.0f},{float(m[3]) + dx:.0f},{float(m[4]) + dy:.0f})",
        tags,
    )


class Events:
    """Collects Dialogue lines; adds a scale kick on every song beat.

    Words already scaled by their preset (hero / echo use ``\\fscy``) keep
    their shape; the footage punch carries the beat for them.
    """

    KICK = 8  # percent, upwards
    KICK_IN_MS, KICK_OUT_MS = 45, 170

    def __init__(self, beats: list[float] | None = None, dy: float = 0.0, dx: float = 0.0) -> None:
        self.lines: list[str] = []
        self.dy = dy  # moves the whole look up or down
        self.dx = dx  # centres it in wide videos
        self.beats = sorted(beats or [])

    @staticmethod
    def kick_x(text: str) -> float:
        """Sideways kick in percent. Long words get less, or they'd grow by more
        than a space and touch the next word."""
        return min(3.0, 15.0 / max(1, len(text)))

    def kicks(self, start: float, end: float, text: str = "") -> str:
        out = []
        for b in self.beats:
            if start + 0.06 < b < end - 0.05:
                o = int(round((b - start) * 1000))
                kx, ky = round(100 + self.kick_x(text), 1), 100 + self.KICK
                out.append(
                    f"\\t({o},{o + self.KICK_IN_MS},\\fscx{kx:g}\\fscy{ky})"
                    f"\\t({o + self.KICK_IN_MS},{o + self.KICK_OUT_MS},\\fscx100\\fscy100)"
                )
        return "".join(out)

    def add(
        self, start: float, end: float, tags: str, text: str, layer: int = 1, kick: bool = True,
        pinned: bool = False,
    ) -> None:
        if end - start < 0.01:
            return
        dy = 0.0 if pinned else self.dy
        if self.dx or dy:
            tags = shift(tags, self.dx, dy)
        if kick and self.beats:
            tags += self.kicks(start, end, text)
        self.lines.append(
            f"Dialogue: {layer},{ts(start)},{ts(end)},Default,,0,0,0,,{{{tags}}}{text}"
        )


def cased(text: str, style: LyricStyle, force_upper: bool = False) -> str:
    if force_upper or style.text_case == "upper":
        return text.upper()
    if style.text_case == "lower":
        return text.lower()
    return text


Gaps = float | list[float]


def _gap(space: Gaps, i: int) -> float:
    """Gap before word ``i``: one width for all, or per word (0 = joined half)."""
    return space if isinstance(space, (int, float)) else space[i]


def gaps(words: list[W], space: float) -> list[float]:
    return [0.0 if w.joined else space for w in words]


def root(words: list[W], i: int) -> W:
    """The first half of a split word (itself for normal words): halves share
    its jitter and colour so they read as one word."""
    while i > 0 and words[i].joined:
        i -= 1
    return words[i]


def joined_text(words: list[W], texts: list[str]) -> str:
    """Texts joined with spaces, except before the second half of a split word."""
    return "".join(("" if w.joined or i == 0 else " ") + t for i, (w, t) in enumerate(zip(words, texts)))


def wrap(widths: list[float], space: Gaps, max_w: float) -> list[list[int]]:
    """Greedy wrap of word widths into rows of word indexes.

    A zero-gap (joined) word always stays on the row of the half before it.
    """
    rows: list[list[int]] = [[]]
    run = 0.0
    i = 0
    while i < len(widths):
        j = i + 1  # the whole word: its first half and any joined halves
        while j < len(widths) and _gap(space, j) == 0:
            j += 1
        whole = sum(widths[i:j])
        if rows[-1] and run + _gap(space, i) + whole > max_w:
            rows.append([])
        run = run + _gap(space, i) + whole if rows[-1] else whole
        rows[-1] += range(i, j)
        i = j
    return rows


def _span(widths: list[float], space: Gaps, a: int, b: int) -> float:
    return sum(widths[a:b]) + sum(_gap(space, i) for i in range(a + 1, b))


def balanced_two(widths: list[float], space: Gaps, max_w: float) -> list[list[int]]:
    """At most two rows with the most even split that fits ``max_w``."""
    n = len(widths)
    if n < 2 or _span(widths, space, 0, n) <= max_w:
        return [list(range(n))]
    best: tuple[float, int] | None = None
    for cut in range(1, n):
        if _gap(space, cut) == 0:  # don't cut a split word in half
            continue
        score = max(_span(widths, space, 0, cut), _span(widths, space, cut, n))
        if best is None or score < best[0]:
            best = (score, cut)
    if best is None:
        return [list(range(n))]
    return [list(range(best[1])), list(range(best[1], n))]


def row_x(widths: list[float], row: list[int], space: Gaps, canvas_w: float, align: str, left: float) -> list[float]:
    total = sum(widths[i] for i in row) + sum(_gap(space, i) for i in row[1:])
    x = {"left": left, "right": canvas_w - left - total}.get(align, (canvas_w - total) / 2)
    xs = []
    for j, i in enumerate(row):
        if j:
            x += _gap(space, i)
        xs.append(x)
        x += widths[i]
    return xs


# ── presets ────────────────────────────────────────────────────────────────

Ctx = tuple[LyricStyle, int, int, Measure, float]  # style, W, H, measure, offset


def picked(style: LyricStyle) -> tuple[str, str, str]:
    """The artist's ``(text, highlight, outline)``, ``""`` where the look decides."""
    chosen = [c if re.fullmatch(r"#[0-9A-Fa-f]{6}", c or "") else "" for c in (style.palette or [])]
    text, highlight, outline = (chosen + ["", "", ""])[:3]
    if not highlight and style.highlight_color.upper() != "#00E5FF":
        highlight = style.highlight_color
    return text, highlight, outline


def _outline(style: LyricStyle, bord: float = 4, shad: float = 3) -> str:
    return f"\\bord{bord:g}\\shad{shad:g}\\3c{col(picked(style)[2] or style.outline_color)}\\4c&H000000&\\4a&H60&"


def _edge(style: LyricStyle, size: float) -> str:
    """Looks drawn without an outline get one when the artist picks its colour."""
    outline = picked(style)[2]
    return f"\\bord{max(2.0, min(8.0, size * 0.035)):.1f}\\3c{col(outline)}" if outline else "\\bord0"


#: How much larger a word the artist made big is, in looks without a hero.
BIG = 1.35


def grow_big(ph: Phrase) -> None:
    for w in ph.words:
        w.scale = BIG if w.big else 1.0


def row_tops(ph: Phrase, rows: list[list[int]], top: float, line_h: float) -> list[float]:
    """Bottom of each row; rows with a big word in them are taller."""
    out = []
    for row in rows:
        top += line_h * max((ph.words[i].scale for i in row), default=1.0)
        out.append(top)
    return out


def accent_build(track: LyricTrack, ctx: Ctx, ev: Events) -> None:
    """Judy: sentence case, top third, newest word in the accent colour."""
    style, cw, ch, m, off = ctx
    text_col, accent, _ = picked(style)
    text_col, accent = text_col or style.color, accent or GOLD
    for ph in phrases_of(track, max_words=6, offset=off):
        grow_big(ph)
        texts = [cased(w.text, style) for w in ph.words]
        size = fit(m, joined_text(ph.words, texts), cw * 0.84 * 1.5, cw * 0.07, cw * 0.12) * user_scale(style)
        size = shrink(m, ph.words, texts, size, cw * 0.84, layout=balanced_two)
        widths = [m.word(w, t, size) for w, t in zip(ph.words, texts)]
        space = m.width(" ", size) or size * 0.28
        rows = balanced_two(widths, gaps(ph.words, space), cw * 0.84)
        line_h = size * 1.25 * (style.leading or 1.0)
        for row, base_y in zip(rows, row_tops(ph, rows, ch * 0.17, line_h)):
            xs = row_x(widths, row, gaps(ph.words, space), cw, "center", 0)
            for i, x in zip(row, xs):
                w = ph.words[i]
                y = base_y + (seeded(root(ph.words, i).index, "jy") - 0.5) * 6
                nxt = ph.words[i + 1].start if i + 1 < len(ph.words) else ph.show_until
                pos = f"\\an1\\pos({x:.0f},{y:.0f}){m.fs(w, size)}{_outline(style)}"
                ev.add(w.start, nxt, f"{pos}\\1c{col(accent)}\\fad(60,0)\\fscx112\\fscy112\\t(0,120,\\fscx100\\fscy100)", texts[i])
                ev.add(nxt, ph.show_until, f"{pos}\\1c{col(text_col)}", texts[i])


def _line_block(ph: Phrase, ctx: Ctx, ev: Events, *, size: float, top: float, tilt: float,
                italic: bool, base_col: str, new_col: str, last_col: str | None,
                segments: Callable[[W], list[tuple[float, float]]] | None = None) -> None:
    """Heavy caps block, words build on, whole block rotated around its centre."""
    style, cw, ch, m, _ = ctx
    texts = [cased(w.text, style, force_upper=True) for w in ph.words]
    if size <= 0:  # auto: about two full rows of heavy caps
        size = fit(m, joined_text(ph.words, texts), cw * 0.82 * 1.8, cw * 0.09, cw * 0.17, bold=True) * user_scale(style)
    size = shrink(m, ph.words, texts, size, cw * 0.82, bold=True, rows=3)
    widths = [m.word(w, t, size, bold=True) for w, t in zip(ph.words, texts)]
    space = m.width(" ", size) or size * 0.28
    rows = wrap(widths, gaps(ph.words, space), cw * 0.82)
    line_h = size * 1.05
    org = (cw / 2, top + line_h * len(rows) / 2)
    for r, row in enumerate(rows):
        xs = row_x(widths, row, gaps(ph.words, space), cw, "left", cw * 0.09)
        y = top + (r + 1) * line_h
        for i, x in zip(row, xs):
            w = ph.words[i]
            nxt = ph.words[i + 1].start if i + 1 < len(ph.words) else ph.show_until
            fill = last_col if (last_col and i == len(ph.words) - 1) else base_col
            tags = (
                f"\\an1\\pos({x:.0f},{y:.0f})\\org({org[0]:.0f},{org[1]:.0f})\\frz{tilt:.1f}"
                f"\\fax{-tilt / 60:.3f}\\b1\\i{int(italic)}{m.fs(w, size)}{_edge(style, size)}\\shad4\\4a&H70&"
            )
            spans = [(w.start, ph.show_until)] if segments is None else segments(w)
            for start, end in spans:
                mid = min(max(nxt, start), end)
                fade = "\\fad(50,0)" if start == w.start else ""
                ev.add(start, mid, f"{tags}\\1c{col(new_col)}{fade}", texts[i])
                ev.add(mid, end, f"{tags}\\1c{col(fill)}", texts[i])


def _hero(w: W, until: float, ctx: Ctx, ev: Events, colour: str, alt: str, y: float, glitch: bool) -> float:
    """One word filling ~90% of the width. Returns the hero's rendered height."""
    style, cw, ch, m, _ = ctx
    text = cased(w.text, style, force_upper=True)
    probe = 100.0
    size = min(ch * 0.2, probe * cw * 0.82 / max(1.0, m.word(w, text, probe, bold=True)))
    base = f"\\an5\\pos({cw / 2:.0f},{y:.0f})\\b1{m.fs(w, size)}\\fscy115{_edge(style, size)}\\shad0"
    start = w.start
    if glitch:
        bands = 4
        top, h = y - size * 0.6, size * 1.2 / bands
        for b in range(bands):
            dx = (20 if b % 2 else -20) * (1 + seeded(w.index * 7 + b, "gx"))
            clip = f"\\clip(0,{top + b * h:.0f},{cw},{top + (b + 1) * h:.0f})"
            pos = f"\\an5\\pos({cw / 2 + dx:.0f},{y:.0f})\\b1{m.fs(w, size)}\\fscy115{_edge(style, size)}\\shad0"
            ev.add(start, start + 0.1, f"{pos}{clip}\\1c{col(alt if b % 2 else colour)}", text, layer=3, kick=False)
        start += 0.1
    ev.add(start, until, f"{base}\\1c{col(colour)}\\fscx104\\t(0,140,\\fscx100)", text, layer=3, kick=False)
    return size * 1.15


def _running_caption(ph: Phrase, upto: int, start: float, end: float, ctx: Ctx, ev: Events, y: float, colour: str, italic: bool, pinned: bool = False) -> None:
    style, cw, *_ = ctx
    text = joined_text(ph.words[: upto + 1], [cased(w.text, style, force_upper=True) for w in ph.words[: upto + 1]])
    size = fit(ctx[3], text, cw * 0.8, cw * 0.045, cw * 0.06, bold=True)
    ev.add(start, end, f"\\an8\\pos({cw / 2:.0f},{y:.0f})\\b1\\i{int(italic)}\\fs{size:.0f}{_edge(style, size)}\\shad2\\1c{col(colour)}\\q0", text, layer=2, kick=False, pinned=pinned)


def _hero_phrases(track: LyricTrack, ctx: Ctx, ev: Events, *, echo: bool) -> None:
    """Shared engine for hero-word (Lauder) and echo-stack (32 Freestyle)."""
    style, cw, ch, m, off = ctx
    text_col, highlight, _ = picked(style)
    if style.palette:
        lime, violet = text_col or LIME, highlight or VIOLET
    else:  # a highlight on its own recolours the main colour
        lime, violet = highlight or LIME, VIOLET
    size = 0.0  # auto per phrase (see _line_block)
    for ph in phrases_of(track, max_words=6, offset=off):
        # A hero owns the screen while its word is held (until the next word).
        hero_spans: list[tuple[float, float, W]] = []
        for k, w in enumerate(ph.words):
            if is_emphasis(w, ph):
                nxt = ph.words[k + 1].start if k + 1 < len(ph.words) else ph.show_until
                hero_spans.append((w.start, max(nxt, w.start + 0.2), w))

        def visible(w: W, spans=hero_spans) -> list[tuple[float, float]]:
            # Line-mode words show from their start, minus any hero windows.
            out, t = [], w.start
            for s0, e0, _ in spans:
                if e0 <= t:
                    continue
                if s0 > t:
                    out.append((t, min(s0, ph.show_until)))
                t = max(t, e0)
            if t < ph.show_until:
                out.append((t, ph.show_until))
            return [(a, b) for a, b in out if b - a > 0.01]

        tilt = 0.0 if echo else 3 + 5 * seeded(ph.index, "tilt")
        _line_block(
            ph, ctx, ev, size=size, top=ch * 0.30, tilt=tilt, italic=bool(ph.index % 2),
            base_col=lime, new_col=violet if not echo else lime,
            last_col=violet if echo else None, segments=visible,
        )
        for s, e, w in hero_spans:
            y = ch * 0.42
            if echo:
                _echo(w, e, ctx, ev, lime, violet, y)
            else:
                h = _hero(w, e, ctx, ev, lime, violet, y, glitch=len(w.text) <= 5)
                upto = ph.words.index(w)
                _running_caption(ph, upto, s, e, ctx, ev, y + h / 2 + 30, violet, italic=False)
        if echo:
            for k, w in enumerate(ph.words):
                end = ph.words[k + 1].start if k + 1 < len(ph.words) else ph.show_until
                _running_caption(ph, k, w.start, end, ctx, ev, ch * 0.80, lime, italic=True, pinned=True)
        else:
            # Side caption: the phrase so far, rotated, along the left edge.
            for k, w in enumerate(ph.words):
                end = ph.words[k + 1].start if k + 1 < len(ph.words) else ph.show_until
                text = joined_text(ph.words[: k + 1], [cased(x.text, style, force_upper=True) for x in ph.words[: k + 1]])
                side = fit(m, text, ch * 0.45, cw * 0.035, cw * 0.05, bold=True)
                ev.add(w.start, end, f"\\an5\\pos({cw * 0.06:.0f},{ch * 0.5:.0f})\\frz90\\b1\\fs{side:.0f}{_edge(style, side)}\\shad0\\1c{col(violet)}", text, layer=2, kick=False, pinned=True)


def _echo(w: W, until: float, ctx: Ctx, ev: Events, lime: str, violet: str, y: float) -> None:
    """A held word stacked 5x upward, fading and squashing toward the top."""
    style, cw, ch, m, _ = ctx
    text = cased(w.text, style, force_upper=True)
    probe = 100.0
    size = min(ch * 0.12, probe * cw * 0.84 / max(1.0, m.word(w, text, probe, bold=True)))
    step = size * 0.62
    for i in range(5):
        alpha = min(0xC0, i * 0x30)
        scale_y = 100 - i * 9
        colour = lime if i % 2 == 0 else violet
        tags = (
            f"\\an2\\pos({cw / 2:.0f},{y + 2 * step - i * step:.0f})\\b1{m.fs(w, size)}"
            f"\\fscy{scale_y}{_edge(style, size)}\\shad0\\1c{col(colour)}\\alpha&H{alpha:02X}&"
        )
        ev.add(w.start + i * 0.04, until, tags, text, layer=3 + (4 - i), kick=False)


def hero_word(track: LyricTrack, ctx: Ctx, ev: Events) -> None:
    _hero_phrases(track, ctx, ev, echo=False)


def echo_stack(track: LyricTrack, ctx: Ctx, ev: Events) -> None:
    _hero_phrases(track, ctx, ev, echo=True)


def confetti_type(track: LyricTrack, ctx: Ctx, ev: Events) -> None:
    """Sun: a 3-4 row block, every word its own pastel, slight jitter."""
    style, cw, ch, m, off = ctx
    text_col, highlight, edge = picked(style)
    colours = tuple(c for c in (text_col, highlight) if c) if style.palette else ()
    colours = colours or PASTELS
    for ph in phrases_of(track, max_words=14, gap=0.8, offset=off, respect_lines=False):
        grow_big(ph)
        texts = [cased(w.text, style) for w in ph.words]
        size = fit(m, joined_text(ph.words, texts), cw * 0.86 * 3.2, cw * 0.075, cw * 0.11, bold=True) * user_scale(style)
        size = shrink(m, ph.words, texts, size, cw * 0.86, bold=True, rows=4)
        space = m.width(" ", size, bold=True) or size * 0.3
        widths = [m.word(w, t, size, bold=True) for w, t in zip(ph.words, texts)]
        rows = wrap(widths, gaps(ph.words, space), cw * 0.86)
        line_h = size * 1.3
        for row, base_y in zip(rows, row_tops(ph, rows, ch * 0.22, line_h)):
            xs = row_x(widths, row, gaps(ph.words, space), cw, "center", 0)
            for i, x in zip(row, xs):
                w = ph.words[i]
                y = base_y + (seeded(root(ph.words, i).index, "cy") - 0.5) * 8
                colour = colours[int(seeded(root(ph.words, i).index, "pc") * len(colours))]
                nxt = ph.words[i + 1].start if i + 1 < len(ph.words) else ph.show_until
                tags = f"\\an1\\pos({x:.0f},{y:.0f}){m.fs(w, size)}\\b1\\1c{col(colour)}\\bord5\\shad4\\3c{col(edge or '#000000')}\\4c&H000000&\\4a&H40&"
                underline = "\\u1" if len(w.text) >= 4 and seeded(w.index, "u") > 0.5 else ""
                ev.add(w.start, nxt, f"{tags}{underline}\\fad(40,0)", texts[i])
                ev.add(nxt, ph.show_until, tags, texts[i])


def grain_stamp(track: LyricTrack, ctx: Ctx, ev: Events) -> None:
    """Animals: small condensed caps, left-aligned, stamped on; held words bigger."""
    style, cw, ch, m, off = ctx
    text_col, highlight, _ = picked(style)
    text_col = text_col or style.color
    for ph in phrases_of(track, max_words=7, offset=off):
        texts = [cased(w.text, style, force_upper=True) for w in ph.words]
        base = fit(m, joined_text(ph.words, texts), cw * 0.78, cw * 0.055, cw * 0.085) * user_scale(style)
        base = shrink(m, ph.words, texts, base * 1.3, cw * 0.84, bold=True) / 1.3
        held = {root(ph.words, i).index for i, w in enumerate(ph.words) if is_emphasis(w, ph)}
        emph = [root(ph.words, i).index in held for i in range(len(ph.words))]
        sizes = [base * (1.3 if e else 1.0) for e in emph]
        widths = [m.word(w, t, s, bold=e) for w, t, s, e in zip(ph.words, texts, sizes, emph)]
        space = m.width(" ", base) or base * 0.28
        rows = wrap(widths, gaps(ph.words, space), cw * 0.84)
        line_h = base * 1.45
        for r, row in enumerate(rows):
            xs = row_x(widths, row, gaps(ph.words, space), cw, "left", cw * 0.08)
            y = ch * 0.42 + r * line_h
            for i, x in zip(row, xs):
                w = ph.words[i]
                tags = (
                    f"\\an1\\pos({x:.0f},{y:.0f}){m.fs(w, sizes[i])}\\b{int(emph[i])}"
                    f"\\1c{col(highlight if emph[i] and highlight else text_col)}{_edge(style, sizes[i])}\\shad2\\4a&H40&\\fad(40,0)\\blur3\\t(0,90,\\blur0.4)"
                )
                ev.add(w.start, ph.show_until, tags, texts[i])


RENDERERS: dict[str, Callable[[LyricTrack, Ctx, Events], None]] = {
    "accent-build": accent_build,
    "hero-word": hero_word,
    "echo-stack": echo_stack,
    "confetti-type": confetti_type,
    "grain-stamp": grain_stamp,
}

#: Where each look sits by itself, and where the position setting moves it
#: (fractions of the height; "bottom" stays above the Reels caption).
ANCHORS = {"accent-build": 0.24, "hero-word": 0.42, "echo-stack": 0.42, "confetti-type": 0.32, "grain-stamp": 0.46}
PLACES = {"top": 0.24, "center": 0.48, "bottom": 0.62}
#: Tall looks stop higher, so their last row clears the caption area.
#: Width of the lyric column in square and wide videos, against the height.
COLUMN = 0.8
LOWEST = {"accent-build": 0.58, "echo-stack": 0.48, "confetti-type": 0.52}


def render_events(
    track: LyricTrack,
    style: LyricStyle,
    width: int,
    height: int,
    offset: float = 0.0,
    beats: list[float] | None = None,
    font_names: dict[str, str] | None = None,
) -> list[str]:
    """Presets only style the words; they never repaint the footage."""
    preset = style.preset or "accent-build"
    renderer = RENDERERS.get(preset)
    if renderer is None:
        raise ValueError(f"Unknown lyric preset '{preset}'. Known: {', '.join(PRESETS)}")
    place = PLACES.get(style.vertical_align)
    if place is not None:
        place = min(place, LOWEST.get(preset, 1.0))
        if preset == "echo-stack" and style.vertical_align == "center":
            place = 0.40  # with its caption, the block reads as centred here
    dy = (place - ANCHORS[preset]) * height if place is not None else 0.0
    # The looks are drawn for tall frames. Square and wide videos get a column in
    # the middle, narrow enough for the same rows to fit the lower height.
    column = min(width, round(height * COLUMN)) if width > height * 0.7 else width
    ev = Events([b + offset for b in beats or []], dy, (width - column) / 2)
    m = Measure(style.font_family or "Arial", font_names or {})
    renderer(track, (style, column, height, m, offset), ev)
    return ev.lines
