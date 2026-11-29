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
    assert len(clips) == 3  # one per footage clip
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
