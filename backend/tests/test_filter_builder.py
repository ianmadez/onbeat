"""Timeline -> shots -> final command (no ffmpeg needed)."""

from __future__ import annotations

from app.models.timeline import AudioTrack, Clip, ClipTrack, Scene, Timeline, TransitionEffect
from app.services.compiler.filter_builder import final_command, flatten_scene, shots_from
from app.services.compiler.transitions import get_transition_window


def _shots(clips, durations=None, fps=30):
    scene = Scene(id="main", video_tracks=[ClipTrack(id="t", clips=clips)])
    tl = Timeline(fps=fps, scenes=[scene])
    return shots_from(flatten_scene(tl, scene, lambda src: src), fps, durations)


def test_shots_are_whole_frames_and_touch():
    # 0.517 s is 15.51 frames: rounding each clip by itself would drift
    clips = [Clip(id=f"c{i}", src="a", start=i * 0.517, end=(i + 1) * 0.517) for i in range(40)]
    shots = _shots(clips)
    assert shots[0].start == 0 and shots[-1].end == round(40 * 0.517 * 30)
    assert all(a.end == b.start for a, b in zip(shots, shots[1:]))
    assert all(abs(s.start / 30 - i * 0.517) <= 0.5 / 30 + 1e-9 for i, s in enumerate(shots))


def test_gaps_and_overlaps_never_leave_black():
    shots = _shots([Clip(id="a", src="a", start=0.5, end=1), Clip(id="b", src="b", start=2, end=4), Clip(id="c", src="c", start=3, end=5)])
    assert [(s.start, s.end) for s in shots] == [(0, 60), (60, 90), (90, 150)]


def test_transition_and_source_survive():
    move = TransitionEffect(type="turnLeft", duration=0.3)
    shots = _shots([Clip(id="a", src="a", start=0, end=1, source_in=2, transition=move), Clip(id="b", src="b", start=1, end=2)], {"a": 9.0})
    assert (shots[0].transition, shots[0].transition_frames, shots[0].source_in, shots[0].available) == ("turnLeft", 9, 2.0, 9.0)
    assert shots[1].transition is None


def test_final_command_uses_plain_names_and_exact_length():
    tl = Timeline(scenes=[], audio=AudioTrack(id="m", src="C:/it's a [song].mp3", source_in=13.5, end=10))
    cmd = final_command(tl, frames=300, resolver=lambda s: s, output_path="final.mp4")
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "subtitles=lyrics.ass:fontsdir=fonts" in graph and "it's" not in graph
    assert cmd[cmd.index("-frames:v") + 1] == "300" and "10.0000" in cmd
    assert "+faststart" in cmd and "level=disabled" in graph  # don't touch the artist's loudness
    assert cmd[cmd.index("C:/it's a [song].mp3") - 5 : cmd.index("C:/it's a [song].mp3") - 3] == ["-ss", "13.5000"]


def test_muted_song_has_no_audio():
    tl = Timeline(scenes=[], audio=AudioTrack(id="m", src="s.mp3", muted=True))
    assert "s.mp3" not in final_command(tl, frames=30, resolver=lambda s: s, output_path="o.mp4")


def test_transition_window_centered() -> None:
    start, end = get_transition_window(5.0, 5.0, 1.0)
    assert abs(start - 4.5) < 1e-6 and abs(end - 5.5) < 1e-6
