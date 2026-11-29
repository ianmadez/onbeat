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
    ass = tmp_path / "l.ass"
    ass.write_text(build_ass(tl, tl.scenes[0], tl.scenes[0].lyric_tracks[0]), encoding="utf-8")
    from app.services.compiler.filter_builder import _escape_filter_path
    from app.templates.base import fonts_dir

    out = tmp_path / "f.png"
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=1080x1920:d=3",
         "-vf", f"subtitles='{_escape_filter_path(ass)}':fontsdir='{_escape_filter_path(fonts_dir())}'",
         "-ss", "2.6", "-frames:v", "1", str(out)],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert out.stat().st_size > 2000  # something was drawn on black


# ── beat sync ──────────────────────────────────────────────────────────────

from app.services.compiler.filter_builder import (  # noqa: E402
    PUNCH_BEAT,
    PUNCH_CUT,
    punch_filter,
    punch_hits,
)


def test_punch_hits_are_clip_local_and_cut_merges_nearby_beat():
    # clip runs 2.0..4.0 on the timeline, stream padded 0.25 s before it
    hits = punch_hits([1.5, 2.02, 2.5, 3.0, 4.0], 2.0, 4.0, head_pad=0.25, cut_in=True)
    assert hits == [(0.25, PUNCH_CUT), (0.75, PUNCH_BEAT), (1.25, PUNCH_BEAT)]


def test_punch_hits_crossfade_has_no_cut_hit():
    assert punch_hits([2.5], 2.0, 4.0, head_pad=0.25, cut_in=False) == [(0.75, PUNCH_BEAT)]


def test_punch_filter_keeps_frame_size_fixed():
    chain = punch_filter([(0.25, PUNCH_CUT), (0.75, PUNCH_BEAT)], W, H, 30)
    assert chain is not None and chain.startswith("zoompan=") and f"s={W}x{H}" in chain
    assert "eval=frame" not in chain  # per-frame resizing crashed ffmpeg
    assert chain.count("between(") == 2


def test_punch_filter_none_without_hits():
    assert punch_filter([], W, H, 30) is None


def test_long_graph_moves_to_file(tmp_path):
    from app.services.renderer.engine import graph_from_file

    cmd = ["ffmpeg", "-i", "a.mp4", "-filter_complex", "x" * 9000, "-map", "[v]", "out.mp4"]
    out = graph_from_file(cmd, "x" * 9000, tmp_path, "ffmpeg")
    assert "x" * 9000 not in out and (tmp_path / "graph.txt").read_text() == "x" * 9000
    assert out[out.index(str(tmp_path / "graph.txt")) - 1] in ("-/filter_complex", "-filter_complex_script")
    short = ["ffmpeg", "-filter_complex", "null", "o.mp4"]
    assert graph_from_file(short, "null", tmp_path, "ffmpeg") == short


def test_lyric_kicks_land_on_beats():
    style = LyricStyle(preset="accent-build")
    events = render_events(track(), style, W, H, beats=[1.0])
    kicked = [e for e in events if r"\fscx108" in e]
    assert kicked, "a word on screen at 1.0 s should kick"
    plain = render_events(track(), style, W, H)
    assert not [e for e in plain if r"\fscx108" in e]


def test_hero_words_do_not_kick():
    events = render_events(track(), LyricStyle(preset="echo-stack"), W, H, beats=[1.0, 2.5, 4.5])
    echo_copies = [e for e in events if r"\fscy" in e and r"\alpha" in e]
    assert echo_copies
    for e in echo_copies:
        assert r"\fscx108" not in e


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
