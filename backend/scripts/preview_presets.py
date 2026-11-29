"""Render every lyric preset to a contact sheet for a quick visual check.

    python scripts/preview_presets.py [--font "Bite _ Bullet"] [--out storage/temp/presets]

For each preset: builds a 1080x1920 timeline with sample timed lyrics over a
moving gradient, burns the ASS with ffmpeg/libass, and tiles frames sampled
every 0.3 s into ``<preset>.jpg``. No audio, no footage needed.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.models.timeline import (  # noqa: E402
    LyricLine,
    LyricStyle,
    LyricTrack,
    LyricWord,
    Scene,
    Timeline,
)
from app.services.compiler.ass_generator import write_ass  # noqa: E402
from app.services.compiler.filter_builder import _escape_filter_path  # noqa: E402
from app.services.compiler.lyric_presets import PRESETS  # noqa: E402
from app.services.fonts import render_fonts_dir  # noqa: E402

#: (word, start, end). Held words (>=0.45 s) trigger hero / echo / emphasis.
SAMPLE = [
    [("I", 0.2, 0.35), ("tried", 0.35, 0.6), ("to", 0.6, 0.75), ("understand", 0.75, 1.5)],
    [("but", 1.7, 1.85), ("I'm", 1.85, 2.0), ("lacking", 2.0, 2.3), ("the", 2.3, 2.4), ("bandwidth", 2.4, 3.2)],
    [("a", 3.5, 3.6), ("rock", 3.6, 3.85), ("in", 3.85, 3.95), ("a", 3.95, 4.05), ("hard", 4.05, 4.3), ("place", 4.3, 5.0)],
]
DURATION = 5.6


def timeline_for(preset: str, font: str) -> Timeline:
    lines = []
    for k, row in enumerate(SAMPLE):
        words = [LyricWord(text=t, start=s, end=e) for t, s, e in row]
        lines.append(LyricLine(id=f"l{k}", text=" ".join(t for t, _, _ in row), start=row[0][1], end=row[-1][2], words=words))
    style = LyricStyle(font_family=font, font_size=84, preset=preset)
    scene = Scene(id="main", lyric_tracks=[LyricTrack(id="lyrics", style=style, lines=lines)])
    beats = [round(0.5 * k, 2) for k in range(1, int(DURATION / 0.5))]  # 120 BPM
    return Timeline(width=1080, height=1920, fps=30, scenes=[scene], beats=beats)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", default="Arial")
    ap.add_argument("--out", default=str(get_settings().temp_dir / "presets"))
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    fonts = _escape_filter_path(render_fonts_dir(out))

    for preset in PRESETS:
        if args.only and preset != args.only:
            continue
        tl = timeline_for(preset, args.font)
        ass = write_ass(tl, tl.scenes[0], tl.scenes[0].lyric_tracks[0], out / f"{preset}.ass")
        vf = ",".join(
            part
            for part in (
                f"subtitles='{_escape_filter_path(ass)}':fontsdir='{fonts}'",
                "fps=1/0.3,scale=270:-2,tile=6x3:padding=4:color=white",
            )
            if part
        )
        bg = f"gradients=s=1080x1920:d={DURATION}:c0=0x1b1030:c1=0x4a2a6a:speed=0.02:r=30"
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", bg, "-vf", vf, "-frames:v", "1", str(out / f"{preset}.jpg")]
        subprocess.run(cmd, check=True)
        print(out / f"{preset}.jpg")


if __name__ == "__main__":
    main()
