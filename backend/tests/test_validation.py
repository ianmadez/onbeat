"""Validation tests (port of ``dapi check`` semantics + beat extras)."""

from __future__ import annotations

from app.models.timeline import (
    Clip,
    ClipTrack,
    Scene,
    Timeline,
    TransitionEffect,
)
from app.services.compiler.validation import validate_timeline


def _timeline_with(clips: list[Clip], *, workarea=None) -> Timeline:
    scene = Scene(id="main", video_tracks=[ClipTrack(id="t", clips=clips)])
    if workarea is not None:
        scene.workarea = workarea
    return Timeline(scenes=[scene])


def test_ok_timeline() -> None:
    clips = [
        Clip(id="c0", src="/a.mp4", start=0, end=3),
        Clip(id="c1", src="/b.mp4", start=3, end=6),
    ]
    result = validate_timeline(_timeline_with(clips))
    assert result.ok
    assert result.stats.nodes == 4  # scene + track + 2 clips
    assert result.stats.by_kind == {"clip": 2, "clip-track": 1, "scene": 1}


def test_black_frames_gap() -> None:
    clips = [
        Clip(id="c0", src="/a.mp4", start=1, end=3),
        Clip(id="c1", src="/b.mp4", start=3, end=5),
    ]
    result = validate_timeline(_timeline_with(clips))
    codes = {issue.code for issue in result.issues}
    assert "black-frames" in codes  # [0, 1] uncovered
    assert not result.ok


def test_no_visuals() -> None:
    result = validate_timeline(Timeline(scenes=[Scene(id="s")]))
    codes = {issue.code for issue in result.issues}
    assert "no-visuals" in codes


def test_zero_duration_and_source_error() -> None:
    clips = [Clip(id="c0", src="", start=2, end=2)]
    result = validate_timeline(_timeline_with(clips))
    codes = {issue.code for issue in result.issues}
    assert "zero-duration" in codes
    assert "source-error" in codes
    assert "no-visuals" not in codes


def test_never_visible_workarea() -> None:
    clips = [Clip(id="c0", src="/a.mp4", start=0, end=2)]
    result = validate_timeline(_timeline_with(clips, workarea=(5.0, 8.0)))
    codes = {issue.code for issue in result.issues}
    assert "never-visible" in codes


def test_cut_off_beat() -> None:
    clips = [
        Clip(id="c0", src="/a.mp4", start=0, end=3),
        Clip(id="c1", src="/b.mp4", start=3, end=6),
    ]
    timeline = _timeline_with(clips)
    aligned = validate_timeline(timeline, beats=[0.0, 3.0, 6.0])
    assert not any(i.code == "cut-off-beat" for i in aligned.issues)

    misaligned = validate_timeline(timeline, beats=[0.0, 5.0, 6.0])
    assert any(i.code == "cut-off-beat" for i in misaligned.issues)


def test_transition_too_long() -> None:
    clips = [
        Clip(
            id="c0",
            src="/a.mp4",
            start=0,
            end=1,
            transition=TransitionEffect(duration=3),
        ),
        Clip(id="c1", src="/b.mp4", start=1, end=5),
    ]
    result = validate_timeline(_timeline_with(clips))
    assert any(i.code == "transition-too-long" for i in result.issues)
