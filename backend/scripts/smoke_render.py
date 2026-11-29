"""End-to-end render smoke test (requires ffmpeg on PATH).

Creates synthetic assets, builds a timeline via the ``beat_cut`` template,
compiles and renders with native ffmpeg, then verifies the output stream.

Run from the backend directory:

    C:/Python313/python.exe scripts/smoke_render.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models.timeline import Timeline  # noqa: E402
from app.services.renderer.engine import (  # noqa: E402
    ffprobe_duration,
    plan_render,
    run_render,
)
from app.templates.base import (
    Beat,
    Canvas,
    ClipAsset,
    TemplateContext,
    Word,
)  # noqa: E402
from app.templates.beat_cut import BeatCutTemplate  # noqa: E402


def run(*args: str) -> None:
    subprocess.run(args, check=True, capture_output=True)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    work = root / "storage" / "temp" / "smoke"
    work.mkdir(parents=True, exist_ok=True)
    v0 = work / "clip0.mp4"
    v1 = work / "clip1.mp4"
    audio = work / "tone.mp3"
    out = root / "storage" / "outputs" / "smoke.mp4"

    print("[1/3] Generating synthetic assets...")
    run(
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "color=c=red:s=1920x1080:d=6:r=30",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:duration=6",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        str(v0),
    )
    run(
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "color=c=blue:s=1920x1080:d=6:r=30",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=660:duration=6",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        str(v1),
    )
    run(
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=330:duration=6",
        "-c:a",
        "libmp3lame",
        str(audio),
    )

    print("[2/3] Building timeline + filter graph...")
    beats = [Beat(index=i, time=float(i * 1.5), bpm=120.0) for i in range(5)]
    words = [
        Word(text=f"word{i}", start=float(i), end=float(i) + 0.8) for i in range(6)
    ]
    clips = [ClipAsset(id="c0", path=str(v0)), ClipAsset(id="c1", path=str(v1))]
    ctx = TemplateContext(
        canvas=Canvas(width=1080, height=1920, fps=30),
        beat_grid=beats,
        lyric_words=words,
        footage_clips=clips,
        target_duration=6.0,
        params={
            "audio_path": str(audio),
            "audio_start": 0.0,
            "words_per_line": 3,
            "transition": "dissolve",
            "transition_duration": 0.5,
        },
    )
    timeline: Timeline = BeatCutTemplate().render(ctx)
    plan = plan_render(timeline, output_path=out, probe=True)
    print("filter_complex:\n  " + plan.filter_complex.replace(";", ";\n  "))

    print("[3/3] Rendering with ffmpeg...")
    done = run_render(plan)
    duration = ffprobe_duration(done)
    print(f"Rendered {done} (duration={duration:.2f}s)")
    assert (
        duration is not None and abs(duration - 6.0) < 0.5
    ), f"Unexpected duration: {duration}"
    print("OK — render matches expected 6.0s duration.")


if __name__ == "__main__":
    main()
