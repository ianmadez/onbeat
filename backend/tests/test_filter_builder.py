"""FFmpeg filter-graph compiler tests (no ffmpeg required)."""

from __future__ import annotations

import re

from app.models.timeline import (
    Clip,
    ClipTrack,
    Scene,
    Timeline,
    TransitionEffect,
)
from app.services.compiler.filter_builder import build_ffmpeg_command, flatten_scene
from app.services.compiler.transitions import get_transition_window


def _timeline() -> Timeline:
    clips = [
        Clip(
            id="c0",
            src="/v/0.mp4",
            start=0,
            end=5,
            source_in=1.0,
            transition=TransitionEffect(type="dissolve", duration=1),
        ),
        Clip(id="c1", src="/v/1.mp4", start=5, end=10),
    ]
    scene = Scene(id="main", video_tracks=[ClipTrack(id="t", clips=clips)])
    return Timeline(
        scenes=[scene],
        audio={
            "id": "m",
            "src": "/s/song.mp3",
            "start": 0,
            "end": 10,
            "source_in": 13.5,
        },
    )


def test_flatten_resolves_spans() -> None:
    timeline = _timeline()
    spans = flatten_scene(timeline, timeline.scenes[0], resolver=lambda src: src)
    assert len(spans) == 2
    assert spans[0].start == 0.0 and spans[0].end == 5.0
    assert spans[1].start == 5.0 and spans[1].end == 10.0
    assert spans[0].source_in == 1.0


def test_command_snapshot(tmp_path) -> None:
    ass = tmp_path / "lyrics.ass"
    ass.write_text("fixture", encoding="utf-8")
    out = tmp_path / "out.mp4"

    result = build_ffmpeg_command(
        _timeline(),
        _timeline().scenes[0],
        resolver=lambda src: src,
        ass_path=ass,
        output_path=out,
    )
    fc = result.filter_complex

    assert "scale=1080:1920:force_original_aspect_ratio=increase" in fc
    assert "crop=1080:1920" in fc
    assert "fps=30" in fc
    assert "tpad=" in fc  # centered-transition padding
    assert "xfade=transition=fade" in fc
    assert re.search(r"offset=[0-9.]+", fc)
    assert "subtitles=" in fc
    assert "apad=" in fc
    assert "volume=" in fc

    # Two 5s clips with one centered 1s dissolve -> total duration 10s.
    assert abs(result.duration - 10.0) < 1e-6
    # Transition centered on the cut at 5s: offset = 5 - 0.5 = 4.5.
    match = re.search(r"xfade=transition=fade:duration=1.000:offset=([0-9.]+)", fc)
    assert match is not None
    assert abs(float(match.group(1)) - 4.5) < 1e-3

    # Inputs: two video + one audio.
    assert result.cmd.count("-i") == 3
    assert "-c:v" in result.cmd and "libx264" in result.cmd
    assert str(out) in result.cmd


def test_hard_cut_uses_concat(tmp_path) -> None:
    timeline = _timeline()
    timeline.scenes[0].video_tracks[0].clips[0].transition = None
    ass = tmp_path / "lyrics.ass"
    ass.write_text("fixture", encoding="utf-8")

    result = build_ffmpeg_command(
        timeline,
        timeline.scenes[0],
        resolver=lambda src: src,
        ass_path=ass,
        output_path=tmp_path / "out.mp4",
    )
    assert "concat=n=2:v=1:a=0" in result.filter_complex
    assert "xfade" not in result.filter_complex


def test_transition_window_centered() -> None:
    start, end = get_transition_window(5.0, 5.0, 1.0)
    assert abs(start - 4.5) < 1e-6
    assert abs(end - 5.5) < 1e-6


def test_source_short_clamps_duration(tmp_path) -> None:
    timeline = _timeline()
    ass = tmp_path / "lyrics.ass"
    ass.write_text("fixture", encoding="utf-8")
    result = build_ffmpeg_command(
        timeline,
        timeline.scenes[0],
        resolver=lambda src: src,
        ass_path=ass,
        output_path=tmp_path / "out.mp4",
        source_durations={"/v/0.mp4": 3.0, "/v/1.mp4": 20.0},
    )
    # clip0: source_in=1.0 so available = 3.0 - 1.0 = 2.0; clamped to 2s.
    # total = 2 + 5 = 7s.
    assert abs(result.duration - 7.0) < 1e-6
