"""Footage pieces with real ffmpeg: exact frame counts, visible effects."""

from __future__ import annotations

import shutil
import subprocess

import pytest

from app.services.compiler.pieces import Piece, Shot, kicks_for, piece_command, plan_pieces
from app.services.renderer.engine import count_frames

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
W, H, FPS = 180, 320, 30
MOVES = [
    "whipLeft", "whipRight", "whipUp", "turnLeft", "turnRight", "zoomThrough", "flash", "glitch",
    "dissolve", "slideFromRight", "slideFromLeft", "fadeToBlack", "fadeToWhite",
]  # fmt: skip


@pytest.fixture(scope="module")
def clips(tmp_path_factory):
    d = tmp_path_factory.mktemp("clips")
    made = {}
    for name, src in {
        "red": "color=c=0xC02020:s=640x360:r=24:d=4",
        "blue": "color=c=0x2020C0:s=360x640:r=60:d=4",
        "grid": "testsrc2=s=640x360:r=25:d=4",
        "short": "testsrc2=s=641x361:r=30:d=0.4",
    }.items():
        out = d / f"{name}.mkv"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-c:v", "libx264", "-preset", "ultrafast",
             "-pix_fmt", "yuv444p" if name == "short" else "yuv420p", str(out)],
            check=True,
        )  # fmt: skip
        made[name] = str(out)
    return made


def render(piece: Piece, out, beats=(), effect="none"):
    cmd = piece_command(piece, out, width=W, height=H, fps=FPS, beats=list(beats), beat_effect=effect)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert count_frames(out) == piece.frames
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(out), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    size = W * H * 3
    return [raw[i : i + size] for i in range(0, len(raw), size)]


def mean(frame: bytes) -> tuple[float, float, float]:
    n = len(frame) // 3
    return tuple(sum(frame[c::3]) / n for c in range(3))


def diff(a: bytes, b: bytes) -> float:
    return sum(abs(x - y) for x, y in zip(a[::7], b[::7])) / len(a[::7])


@pytest.mark.parametrize("kind", MOVES)
def test_every_transition_goes_from_one_shot_to_the_other(clips, tmp_path, kind):
    a = Shot(clips["red"], 0, 30, source_in=0.5, available=4, transition=kind, transition_frames=10)
    b = Shot(clips["blue"], 30, 60, source_in=1, available=4)
    piece = next(p for p in plan_pieces([a, b], FPS) if p.kind)
    assert piece.frames == 10 and piece.start == 25
    frames = render(piece, tmp_path / "t.mp4")
    first, last = mean(frames[0]), mean(frames[-1])
    assert first[0] > first[2] + 60, f"{kind} should start on the red shot, got {first}"
    assert last[2] > last[0] + 60, f"{kind} should end on the blue shot, got {last}"


@pytest.mark.parametrize("effect", ["punch", "tilt", "shake"])
def test_footage_moves_on_the_beat_and_rests_between(clips, tmp_path, effect):
    # one frozen-looking source frame would hide the move, so compare with "none"
    piece = Piece(0, 30, Shot(clips["grid"], 0, 30, source_in=1, available=4))
    still = render(piece, tmp_path / "a.mp4")
    moved = render(piece, tmp_path / "b.mp4", beats=[0.5], effect=effect)
    at = [diff(a, b) for a, b in zip(still, moved)]
    assert max(at[:14]) < 1.5, "nothing moves before the beat"
    assert at[15] > 5, "the beat lands on its own frame"
    assert at[15] > at[18] > at[24] - 0.01 and at[24] < 1.5, "and settles again"


def test_clip_shorter_than_its_shot_loops(clips, tmp_path):
    piece = Piece(0, 45, Shot(clips["short"], 0, 45, available=0.4))
    frames = render(piece, tmp_path / "s.mp4")
    assert len(frames) == 45
    assert diff(frames[30], frames[33]) > 0.5, "still moving after the clip ran out"


def test_start_past_the_end_of_the_file_still_renders(clips, tmp_path):
    assert render(Piece(0, 12, Shot(clips["grid"], 0, 12, source_in=99, available=4)), tmp_path / "x.mp4")


def test_pieces_tile_the_timeline_exactly():
    kinds = [None, "whipLeft", "turnLeft", None, "dissolve", None]
    shots = [
        Shot("x", i * 17, (i + 1) * 17, source_in=0, available=60, transition=k, transition_frames=12)
        for i, k in enumerate(kinds)
    ]
    shots.append(Shot("x", 102, 1500, available=60))
    at = 0
    for p in plan_pieces(shots, FPS):
        assert p.start == at and p.frames > 0
        at += p.frames
        assert p.a.source_in + (p.start - p.a.start) / FPS >= -1e-9
    assert at == 1500


def test_kicks_skip_beats_that_run_into_the_next_transition():
    piece = Piece(30, 30, Shot("x", 30, 60), hard_in=True)
    got = kicks_for(piece, [0.5, 1.0, 1.5, 1.97, 2.5], FPS)
    assert [f for f, *_ in got] == [0, 15]
