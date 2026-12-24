"""Small ffprobe/ffmpeg helpers: is this a video, how long, what does it look like."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from ..core.config import get_settings


@dataclass(frozen=True)
class VideoInfo:
    duration: float
    width: int
    height: int
    codec: str


def run(cmd: list[str], timeout: float = 60, cwd: str | Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, cwd=cwd
    )


def _probe(path: str | Path, entries: str) -> dict:
    cmd = [get_settings().ffprobe_bin, "-v", "error", "-show_entries", entries, "-of", "json", str(path)]
    try:
        proc = run(cmd, timeout=30)
        return json.loads(proc.stdout) if proc.returncode == 0 else {}
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {}


def _seconds(value: object) -> float:
    try:
        return max(0.0, float(value))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0


def duration(path: str | Path) -> float | None:
    """Length of an audio or video file, or ``None`` if it can't be read."""
    return _seconds(_probe(path, "format=duration").get("format", {}).get("duration")) or None


def probe_video(path: str | Path) -> VideoInfo | None:
    """``None`` unless the file has a real picture (cover art doesn't count)."""
    data = _probe(path, "format=duration:stream=codec_type,codec_name,width,height,duration:stream_disposition=attached_pic")
    for s in data.get("streams", []):
        if s.get("codec_type") != "video" or s.get("disposition", {}).get("attached_pic"):
            continue
        # the picture can be shorter than the sound; trust the picture
        seconds = _seconds(s.get("duration")) or _seconds(data.get("format", {}).get("duration"))
        if s.get("width") and s.get("height"):
            return VideoInfo(seconds, int(s["width"]), int(s["height"]), str(s.get("codec_name", "")))
    return None


def has_audio(path: str | Path) -> bool:
    return any(s.get("codec_type") == "audio" for s in _probe(path, "stream=codec_type").get("streams", []))


def thumbnail(path: str | Path, out: Path, seconds: float) -> bool:
    """A small JPEG from the clip, whatever codec it's in."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f"{out.stem}.part.jpg")
    for at in (min(seconds * 0.25, 30.0), 0.0):
        try:
            run([
                get_settings().ffmpeg_bin, "-y", "-nostdin", "-v", "error", "-ss", f"{at:.2f}", "-i", str(path),
                "-frames:v", "1", "-vf", "scale=480:-2", "-pix_fmt", "yuvj420p", "-q:v", "4", str(tmp),
            ])  # fmt: skip
        except (OSError, subprocess.TimeoutExpired):
            return False
        if tmp.exists() and tmp.stat().st_size > 0:
            tmp.replace(out)
            return True
    return False


def still(path: str | Path, out: Path, at: float) -> bool:
    """The frame at ``at`` seconds, full size."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f"{out.stem}.part.jpg")
    try:
        run([
            get_settings().ffmpeg_bin, "-y", "-nostdin", "-v", "error", "-ss", f"{at:.3f}", "-i", str(path),
            "-frames:v", "1", "-pix_fmt", "yuvj420p", "-q:v", "2", str(tmp),
        ])  # fmt: skip
    except (OSError, subprocess.TimeoutExpired):
        return False
    if not tmp.exists() or tmp.stat().st_size == 0:
        return False
    tmp.replace(out)
    return True
