"""Template engine tests: determinism, structure, transitions."""

from __future__ import annotations

from app.templates.base import Beat, Canvas, ClipAsset, TemplateContext, Word
from app.templates.beat_cut import BeatCutTemplate
from app.templates.hard_cut import HardCutTemplate


def _make_context(**overrides) -> TemplateContext:
    beats = [Beat(index=i, time=float(i * 0.5), bpm=120.0) for i in range(30)]
    words = [
        Word(text=f"w{i}", start=float(i * 0.5), end=float(i * 0.5) + 0.4)
        for i in range(20)
    ]
    clips = [
        ClipAsset(id=f"c{i}", path=f"/tmp/clip{i}.mp4", duration=10.0) for i in range(3)
    ]
    params = {
        "audio_path": "/tmp/song.mp3",
        "audio_start": 0.0,
        "words_per_line": 4,
        **overrides.pop("params", {}),
    }
    return TemplateContext(
        canvas=Canvas(),
        beat_grid=beats,
        lyric_words=words,
        footage_clips=clips,
        target_duration=15.0,
        params=params,
        **overrides,
    )


def test_hard_cut_is_deterministic() -> None:
    a = HardCutTemplate().render(_make_context())
    b = HardCutTemplate().render(_make_context())
    assert a.model_dump() == b.model_dump()


def test_hard_cut_structure() -> None:
    timeline = HardCutTemplate().render(_make_context())
    scene = timeline.scenes[0]
    clips = scene.video_tracks[0].clips
    assert len(clips) == 15  # 120 BPM, a cut every two beats
    assert [c.src for c in clips[:4]] == ["/tmp/clip0.mp4", "/tmp/clip1.mp4", "/tmp/clip2.mp4", "/tmp/clip0.mp4"]
    assert all(clip.transition is None for clip in clips)  # hard cuts
    assert scene.lyric_tracks[0].lines  # lyric lines grouped
    assert timeline.audio is not None
    assert timeline.audio.source_in == 0.0


def test_hard_cut_slices_words_to_window() -> None:
    timeline = HardCutTemplate().render(
        _make_context(params={"audio_start": 5.0, "words_per_line": 2})
    )
    scene = timeline.scenes[0]
    assert timeline.audio is not None
    assert timeline.audio.source_in == 5.0
    # words are rebased: first line starts >= 0
    first_line = scene.lyric_tracks[0].lines[0]
    assert first_line.start >= 0.0


def test_beat_cut_transitions() -> None:
    timeline = BeatCutTemplate().render(_make_context())
    clips = timeline.scenes[0].video_tracks[0].clips
    assert clips[0].transition is not None
    assert clips[-1].transition is None  # no transition after last clip


# ── every template, every setting ──────────────────────────────────────────

import itertools  # noqa: E402

import pytest  # noqa: E402

from app.templates.base import (  # noqa: E402
    BEAT_EFFECTS,
    CUT_OPTIONS,
    TEMPLATES,
    TRANSITION_OPTIONS,
    cut_slots,
    list_template_info,
)


def _options(spec):
    return [o.strip() for o in spec.help.split("one of:")[1].split(",")] if "one of:" in spec.help else [spec.default]


@pytest.mark.parametrize("name", sorted(TEMPLATES))
def test_every_setting_a_template_offers_works(name):
    template = TEMPLATES[name]
    for spec in template.param_specs:
        for value in [*_options(spec), None, ""]:
            tl = template.render(_make_context(params={spec.name: value}))
            clips = tl.scenes[0].video_tracks[0].clips
            words = [w.text for line in tl.scenes[0].lyric_tracks[0].lines for w in line.words]
            assert clips[0].start == 0 and clips[-1].end == 15.0, (spec.name, value)
            assert [w.lower() for w in words] == [f"w{i}" for i in range(20)], (spec.name, value)
            assert not any(ch in w for w in words for ch in "{}\\")


@pytest.mark.parametrize("name", sorted(TEMPLATES))
def test_no_words_no_beats_no_problem(name):
    ctx = _make_context()
    ctx.lyric_words, ctx.beat_grid = [], []
    tl = TEMPLATES[name].render(ctx)
    assert len(tl.scenes[0].video_tracks[0].clips) > 3


@pytest.mark.parametrize("seconds", [0.4, 1.5, 3.0, 12.0, 600.0])
def test_footage_never_starts_past_the_end_of_the_file(seconds):
    ctx = _make_context()
    ctx.footage_clips = [ClipAsset(id="a", path="/a.mp4", duration=seconds)]
    for name in TEMPLATES:
        for clip in TEMPLATES[name].render(ctx).scenes[0].video_tracks[0].clips:
            assert 0 <= clip.source_in < seconds
            if seconds > 3:
                assert clip.source_in + (clip.end - clip.start) <= seconds


def test_one_video_is_cut_into_different_moments():
    ctx = _make_context()
    ctx.footage_clips = [ClipAsset(id="a", path="/a.mp4", duration=240.0)]
    ins = [c.source_in for c in TEMPLATES["beat_cut"].render(ctx).scenes[0].video_tracks[0].clips]
    assert len(ins) == 15 and min(abs(a - b) for a, b in itertools.combinations(ins, 2)) > 1.0


@pytest.mark.parametrize("bpm", [60, 75, 92, 112, 145, 174, 200])
def test_cuts_land_on_beats_at_a_watchable_pace(bpm):
    beats = [Beat(index=i, time=0.13 + i * 60 / bpm, bpm=bpm) for i in range(400)]
    slots = cut_slots(beats, 30.0)
    assert all(min(abs(a - b.time) for b in beats) < 0.001 for a, _ in slots[1:])
    assert all(0.3 <= b - a <= 2.6 for a, b in slots)
    assert [a for a, _ in slots[1:]] == [b for _, b in slots[:-1]]


def test_outro_without_beats_still_cuts():
    beats = [Beat(index=i, time=i * 0.5, bpm=120) for i in range(10)]
    assert max(b - a for a, b in cut_slots(beats, 30.0)) < 2.6


def test_transitions_fit_inside_short_shots():
    for kind in TRANSITION_OPTIONS:
        tl = TEMPLATES["beat_cut"].render(_make_context(params={"transition": kind, "cuts": "every_beat"}))
        clips = tl.scenes[0].video_tracks[0].clips
        for a, b in zip(clips, clips[1:]):
            if a.transition:
                assert a.transition.duration <= 0.45 * min(a.end - a.start, b.end - b.start) + 1e-3
        assert kind == "none" or any(c.transition for c in clips)


def test_catalog_offers_the_shared_settings_everywhere():
    for info in list_template_info():
        names = {p["name"] for p in info["params"]}
        assert {"cuts", "transition", "beat_effect", "position", "font_family", "lyric_preset"} <= names
    assert set(BEAT_EFFECTS) and set(CUT_OPTIONS)


@pytest.mark.parametrize("name", sorted(TEMPLATES))
def test_lyrics_never_outlast_the_video(name):
    ctx = _make_context()
    ctx.lyric_words = [Word(text=f"w{i}", start=i * 0.4, end=i * 0.4 + 0.02) for i in range(38)] + [Word(text="end", start=14.97, end=16.0)]
    tl = TEMPLATES[name].render(ctx)
    assert tl.scene_duration(tl.scenes[0]) == pytest.approx(15.0, abs=0.02)
