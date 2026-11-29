"""Real-ffmpeg regressions for render crashes found in the wild.

1. Mixed hard cuts + crossfades failed: concat and xfade outputs had different
   timebases ("Failed to configure output pad on xfade").
2. The beat punch resized frames every frame (scale eval=frame) and packed all
   beats into one expression: access violations and "Cannot parse expression"
   on long songs.
"""

from __future__ import annotations

import shutil
import subprocess

import pytest

from app.models.timeline import (
    AudioTrack,
    Clip,
    ClipTrack,
    LyricLine,
    LyricStyle,
    LyricTrack,
    LyricWord,
    Scene,
    Timeline,
    TransitionEffect,
)
from app.services.renderer.engine import plan_render, run_render

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def _clip(path, color):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:d=5:r=30",
         "-vf", f"drawbox=c={color}@0.5:t=fill", "-c:v", "libx264", "-preset", "ultrafast", str(path)],
        check=True,
    )
    return str(path)


def test_mixed_cuts_crossfades_with_beats_and_preset_render(tmp_path):
    a, b = _clip(tmp_path / "a.mp4", "red"), _clip(tmp_path / "b.mp4", "blue")
    song = tmp_path / "s.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=220:duration=8", str(song)], check=True)
    clips = [
        Clip(id="c0", src=a, start=0, end=2),                                                   # hard cut out
        Clip(id="c1", src=b, start=2, end=4, transition=TransitionEffect(type="dissolve", duration=0.4)),
        Clip(id="c2", src=a, start=4, end=6, source_in=1),                                      # hard cut out
        Clip(id="c3", src=b, start=6, end=8, source_in=2),
    ]
    words = [LyricWord(text=w, start=0.3 + i * 0.4, end=0.65 + i * 0.4) for i, w in enumerate("I told motherfuckers I was sick".split())]
    line = LyricLine(id="l", text="x", start=words[0].start, end=words[-1].end, words=words)
    tl = Timeline(
        width=540, height=960, fps=30, beats=[0.5 * k for k in range(1, 16)],
        audio=AudioTrack(id="a", src=str(song), start=0, end=8),
        scenes=[Scene(id="s", video_tracks=[ClipTrack(id="v", clips=clips)],
                      lyric_tracks=[LyricTrack(id="l", style=LyricStyle(font_family="Anton", preset="hero-word"), lines=[line])])],
    )
    out = run_render(plan_render(tl, output_path=tmp_path / "o.mp4", quality="preview"))
    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                         capture_output=True, text=True).stdout.strip()
    assert abs(float(dur) - 8.0) < 0.15
