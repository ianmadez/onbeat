"""Lyric preset engine: timing, determinism, layout bounds, libass acceptance."""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from app.models.timeline import LyricLine, LyricStyle, LyricTrack, LyricWord, Scene, Timeline
from app.services.compiler.ass_generator import build_ass
from app.services.compiler.lyric_presets import (
    PRESETS,
    col,
    phrases_of,
    render_events,
)
from app.templates.base import list_template_info

ROWS = [
    [("I", 0.2, 0.35), ("tried", 0.35, 0.6), ("to", 0.6, 0.75), ("understand", 0.75, 1.5)],
    [("but", 1.7, 1.85), ("I'm", 1.85, 2.0), ("lacking", 2.0, 2.3), ("the", 2.3, 2.4), ("bandwidth", 2.4, 3.2)],
    [("a", 3.5, 3.6), ("rock", 3.6, 3.85), ("in", 3.85, 3.95), ("a", 3.95, 4.05), ("hard", 4.05, 4.3), ("place", 4.3, 5.0)],
]
W, H = 1080, 1920
TIME = re.compile(r"Dialogue: \d+,(\d+):(\d\d):(\d\d)\.(\d\d),(\d+):(\d\d):(\d\d)\.(\d\d)")
POS = re.compile(r"\\pos\((-?\d+),(-?\d+)\)")


def track(rows=ROWS) -> LyricTrack:
    lines = [
        LyricLine(
            id=f"l{k}",
            text=" ".join(t for t, _, _ in r),
            start=r[0][1],
            end=r[-1][2],
            words=[LyricWord(text=t, start=s, end=e) for t, s, e in r],
        )
        for k, r in enumerate(rows)
    ]
    return LyricTrack(id="lyrics", lines=lines)


def secs(h, m, s, cs) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(cs) / 100


def spans(lines: list[str]) -> list[tuple[float, float]]:
    out = []
    for line in lines:
        g = TIME.match(line).groups()
        out.append((secs(*g[:4]), secs(*g[4:])))
    return out


@pytest.mark.parametrize("preset", PRESETS)
def test_preset_is_deterministic_and_well_formed(preset):
    style = LyricStyle(font_family="Anton", preset=preset)
    a = render_events(track(), style, W, H)
    b = render_events(track(), style, W, H)
    assert a == b and a
    for start, end in spans(a):
        assert 0 <= start < end <= 5.6
    for x, y in POS.findall("\n".join(a)):
        assert -50 <= int(x) <= W + 50 and 0 <= int(y) <= H


@pytest.mark.parametrize("preset", PRESETS)
def test_no_word_shows_before_it_is_sung(preset):
    style = LyricStyle(preset=preset)
    events = render_events(track(), style, W, H)
    first_start = min(s for s, _ in spans(events))
    assert first_start >= 0.2 - 1e-6
    # Nothing from the last phrase ("place") is on screen before 3.5 s.
    for line, (s, _) in zip(events, spans(events)):
        if line.endswith("place") or line.endswith("PLACE"):
            assert s >= 4.3 - 0.01


def test_phrases_hard_clear():
    ph = phrases_of(track(), max_words=8)
    assert [len(p.words) for p in ph] == [4, 5, 6]
    for a, b in zip(ph, ph[1:]):
        assert a.show_until <= b.words[0].start + 1e-9


def test_confetti_ignores_line_breaks():
    ph = phrases_of(track(), max_words=14, gap=0.8, respect_lines=False)
    assert len(ph) == 2  # 4+5 words merged (0.2s gap), then a 14-word cap / gap


def test_empty_track_renders_nothing():
    for preset in PRESETS:
        assert render_events(LyricTrack(id="x"), LyricStyle(preset=preset), W, H) == []


def test_unknown_preset_raises():
    style = LyricStyle.model_construct(**{**LyricStyle().model_dump(), "preset": "nope"})
    with pytest.raises(ValueError):
        render_events(track(), style, W, H)


def test_colour_tag_is_bgr():
    assert col("#FFB43C") == "&H3CB4FF&"


def test_catalog_exposes_lyric_preset_select():
    for info in list_template_info():
        spec = info["params"][0]
        assert spec["name"] == "lyric_preset" and spec["type"] == "select"
        assert all(p in spec["help"] for p in PRESETS)


def test_legacy_renderer_still_used_without_preset():
    style = LyricStyle()
    tl = Timeline(width=W, height=H, scenes=[Scene(id="s", lyric_tracks=[track()])])
    tl.scenes[0].lyric_tracks[0].style = style
    ass = build_ass(tl, tl.scenes[0], tl.scenes[0].lyric_tracks[0])
    assert "\\pos(" not in ass and "Dialogue:" in ass


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
@pytest.mark.parametrize("preset", PRESETS)
def test_libass_renders_preset(tmp_path, preset):
    tl = Timeline(width=W, height=H, scenes=[Scene(id="s", lyric_tracks=[track()])])
    tl.scenes[0].lyric_tracks[0].style = LyricStyle(font_family="Anton", preset=preset)
    from app.services.fonts import fonts_for_render

    names = fonts_for_render(["Anton"], tmp_path / "fonts")
    (tmp_path / "l.ass").write_text(
        build_ass(tl, tl.scenes[0], tl.scenes[0].lyric_tracks[0], font_names=names), encoding="utf-8"
    )
    out = tmp_path / "f.png"
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=1080x1920:d=3",
         "-vf", "subtitles=l.ass:fontsdir=fonts", "-ss", "2.6", "-frames:v", "1", "f.png"],
        capture_output=True, text=True, cwd=tmp_path,
    )
    assert proc.returncode == 0, proc.stderr
    assert out.stat().st_size > 2000  # something was drawn on black


# ── beat sync ──────────────────────────────────────────────────────────────


def test_lyric_kicks_land_on_beats():
    style = LyricStyle(preset="accent-build")
    events = render_events(track(), style, W, H, beats=[1.0])
    kicked = [e for e in events if r"\fscy108" in e]
    assert kicked, "a word on screen at 1.0 s should kick"
    plain = render_events(track(), style, W, H)
    assert not [e for e in plain if r"\fscy108" in e]


def test_hero_words_do_not_kick():
    events = render_events(track(), LyricStyle(preset="echo-stack"), W, H, beats=[1.0, 2.5, 4.5])
    echo_copies = [e for e in events if r"\fscy" in e and r"\alpha" in e]
    assert echo_copies
    for e in echo_copies:
        assert r"\fscy108" not in e


# ── two-part pop for long compound words ───────────────────────────────────

from app.services.compiler.lyric_presets import split_compound, syllables  # noqa: E402


@pytest.mark.parametrize(
    "word,parts",
    [
        ("motherfuckers", ("mother", "fuckers")),
        ("Motherfucker,", ("Mother", "fucker,")),
        ("everybody", ("every", "body")),
        ("understand", None),  # 3 syllables
        ("bandwidth", None),
        ("I", None),
    ],
)
def test_split_compound(word, parts):
    assert split_compound(word) == parts


def test_syllables_rough():
    assert syllables("motherfuckers") == 4 and syllables("place") == 1


def test_split_word_pops_in_two_parts_and_stays_joined():
    rows = [[("Okay,", 0.0, 0.5), ("I", 0.5, 0.6), ("told", 0.6, 0.9), ("motherfuckers", 0.9, 1.6), ("I", 1.6, 1.7)]]
    events = render_events(track(rows), LyricStyle(preset="accent-build"), W, H)
    mother = [e for e in events if e.endswith("}mother")]
    fuckers = [e for e in events if e.endswith("}fuckers")]
    assert mother and fuckers
    (ms, _), (fs, _) = spans(mother[:1])[0], spans(fuckers[:1])[0]
    assert ms == pytest.approx(0.9, abs=0.01) and 1.1 < fs < 1.4  # second half lands later
    # placed flush: fuckers starts where mother ends (no space), same row
    (mx, my), (fx, fy) = (tuple(map(int, POS.search(e).groups())) for e in (mother[0], fuckers[0]))
    assert my == pytest.approx(fy, abs=4) and fx > mx


# ── things that used to end up on screen or off it ─────────────────────────


@pytest.mark.parametrize("preset", PRESETS)
def test_tags_in_lyrics_are_never_drawn(preset):
    rows = [[("{\\fnWhere My Keys}way", 0.2, 0.6), ("\\Nup", 0.6, 0.9), ("a\nb", 0.9, 1.4)]]
    text = "".join(re.sub(r"\{[^}]*\}", "", e.split(",,", 2)[-1]) for e in render_events(track(rows), LyricStyle(preset=preset), W, H))
    assert "way" in text.lower() and "fn" not in text.lower() and "keys" not in text.lower() and "\\" not in text


@pytest.mark.parametrize("preset", PRESETS)
def test_word_with_its_own_font_switches_only_that_word(preset):
    t = track()
    t.lines[0].words[1].font_family = "Bebas Neue"
    events = render_events(t, LyricStyle(font_family="Anton", preset=preset), W, H, font_names={"Bebas Neue": "Alias"})
    own = [e for e in events if "\\fnAlias" in e]
    assert own and all(e.lower().endswith("tried") for e in own)


@pytest.mark.parametrize("preset", PRESETS)
def test_max_words_caps_what_is_on_screen(preset):
    t = track()
    t.style = LyricStyle(preset=preset, max_words=1)
    assert all(len(p.words) == 1 for p in phrases_of(t, max_words=8))


@pytest.mark.parametrize("preset", PRESETS)
def test_position_moves_the_lyrics(preset):
    def middle(where):
        ys = [int(y) for _, y in POS.findall("\n".join(render_events(track(), LyricStyle(preset=preset, vertical_align=where), W, H)))]
        return sum(ys) / len(ys)

    assert middle("top") < middle("center") < middle("bottom")


# ── layout: every word stays in the frame and off its neighbours ───────────

LYRICS = [
    "many then you shoulda getting payments biblically space raising from the dead",
    "Supercalifragilisticexpialidocious internationalization",
    "I a o I a o I a o I a o I a o",
    "congratulations misunderstanding extraordinary uncomfortable relationships everything",
    "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW hey",
]


def _boxes(events, m, W_=W):
    """(start, end, left, right, baseline, text) for each left-anchored word."""
    out = []
    for e in events:
        head, tags = e.split(",,0,0,0,,{", 1)
        tags, text = tags.split("}", 1)
        if "\\an1" not in tags:
            continue
        x, y = map(int, POS.search(tags).groups())
        size = float(re.search(r"\\fs([\d.]+)", tags)[1])
        wide = m.width(text, size, bold="\\b1" in tags)
        a, b = (sum(float(v) * k for v, k in zip(t.split(":"), (3600, 60, 1))) for t in head.split(",")[1:3])
        out.append((a, b, x, x + wide, y, text))
    return out


@pytest.mark.parametrize("font", ["Anton", "Permanent Marker", "Archivo Black"])
@pytest.mark.parametrize("words", LYRICS)
@pytest.mark.parametrize("preset", PRESETS)
@pytest.mark.parametrize("shape", [(1080, 1920), (1080, 1080), (1920, 1080)], ids=["tall", "square", "wide"])
def test_words_stay_in_frame_and_apart(preset, words, font, shape):
    W, H = shape
    from app.services.compiler.lyric_presets import Events, Measure

    rows = [[(w, round(i * 0.3, 2), round(i * 0.3 + (0.5 if i % 4 == 3 else 0.28), 2)) for i, w in enumerate(words.split())]]
    beats = [i * 0.5 for i in range(20)]
    for place in ("auto", "bottom"):
        style = LyricStyle(font_family=font, preset=preset, vertical_align=place)
        boxes = _boxes(render_events(track(rows), style, W, H, beats=beats), Measure(font))
        for a, b, left, right, y, text in boxes:
            assert left >= W * 0.03 and right <= W * 0.97, (text, left, right)
            assert H * 0.05 < y < H * (0.80 if H > W else 0.96), (text, y)
        for i, p in enumerate(boxes):
            for q in boxes[i + 1 :]:
                if min(p[1], q[1]) - max(p[0], q[0]) > 0.02 and abs(p[4] - q[4]) < 12 and p[5] != q[5]:
                    first, second = sorted((p, q), key=lambda k: k[2])
                    gap = second[2] - first[3]
                    grown = (first[3] - first[2]) * Events.kick_x(first[5]) / 100
                    # joined halves of one word touch on purpose
                    assert gap >= -2 and (gap < 3 or gap > grown * 0.9), (first[5], second[5], gap, grown)


RED, GREEN, BLUE = "#FF0000", "#00FF00", "#0000FF"


@pytest.mark.parametrize("preset", PRESETS)
def test_picked_colours_replace_the_looks_own(preset):
    own = "\n".join(render_events(track(), LyricStyle(preset=preset), W, H))
    mine = "\n".join(render_events(track(), LyricStyle(preset=preset, palette=[RED, GREEN, BLUE]), W, H))
    fills = set(re.findall(r"\\1c(&H[0-9A-F]{6}&)", mine))
    assert fills == {col(RED), col(GREEN)}, fills
    assert set(re.findall(r"\\3c(&H[0-9A-F]{6}&)", mine)) == {col(BLUE)}
    assert col(RED) not in own
    # one colour on its own leaves the others to the look; junk is ignored
    assert col(GREEN) in "\n".join(render_events(track(), LyricStyle(preset=preset, palette=["", GREEN, ""]), W, H))
    assert render_events(track(), LyricStyle(preset=preset, palette=["}x", "", ""]), W, H)


@pytest.mark.parametrize("shape", [(1080, 1920), (1920, 1080)])
@pytest.mark.parametrize("preset", PRESETS)
def test_a_word_made_big_is_bigger_and_still_fits(preset, shape):
    from app.services.compiler.lyric_presets import Measure

    w, h = shape
    rows = [[(t, i * 0.25, i * 0.25 + 0.25) for i, t in enumerate("we run the big town now".split())]]
    plain, big = track(rows), track(rows)
    big.lines[0].words[3].big = True

    def size(t):
        events = render_events(t, LyricStyle(font_family="Anton", preset=preset), w, h)
        got = [float(re.search(r"\\fs([\d.]+)", e)[1]) for e in events if re.search(r"}big$", e, re.I)]
        return max(got), events

    before, small = size(plain)
    after, events = size(big)
    if preset in ("hero-word", "echo-stack"):  # it takes over the screen instead
        assert not any("\\an1" not in e and e.endswith("}BIG") for e in small)
        assert any("\\an1" not in e and e.endswith("}BIG") for e in events)
    else:
        assert after > before * 1.15
    for a, b, left, right, y, text in _boxes(events, Measure("Anton")):
        assert w * 0.03 <= left and right <= w * 0.97, text


@pytest.mark.parametrize("preset", PRESETS)
def test_wide_videos_centre_the_lyrics(preset):
    xs = [int(x) for x, _ in POS.findall("\n".join(render_events(track(), LyricStyle(preset=preset), 1920, 1080)))]
    assert min(xs) >= 528 and max(xs) <= 1392, "inside the middle column"
