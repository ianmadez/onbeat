"""Which parts of a clip are worth showing? Finds near-black and blurred stretches.

Looks at keyframes only, so an hour of footage takes seconds. Cached per clip.
"""

from __future__ import annotations

import json
import re
import subprocess
import threading
from pathlib import Path

from .. import media
from ...core.config import get_settings

Span = tuple[float, float]

WIDTH, HEIGHT = 96, 54
#: Average brightness (0..255) under which a frame counts as black.
DARK = 18.0
#: Share of the clip's usual sharpness under which a frame counts as blurred.
BLURRED = 0.12
_VERSION = 1
_SCANNING = threading.Lock()


def samples(path: str | Path) -> list[tuple[float, float, float]]:
    """``(time, brightness, sharpness)`` about every half second."""
    import numpy as np

    pick = "select='isnan(prev_selected_t)+gte(t-prev_selected_t,0.5)'"
    cmd = [
        get_settings().ffmpeg_bin, "-nostdin", "-hide_banner", "-v", "info", "-skip_frame", "nokey", "-i", str(path),
        "-an", "-sn", "-vf", f"{pick},scale={WIDTH}:{HEIGHT}:flags=area,format=gray,showinfo",
        "-fps_mode", "passthrough", "-f", "rawvideo", "-",
    ]  # fmt: skip
    proc = subprocess.run(cmd, capture_output=True, timeout=180)
    times = [float(t) for t in re.findall(rb"pts_time:\s*([\d.]+)", proc.stderr)]
    frames = np.frombuffer(proc.stdout, dtype="uint8")
    n = min(len(times), len(frames) // (WIDTH * HEIGHT))
    out = []
    for i in range(n):
        f = frames[i * WIDTH * HEIGHT : (i + 1) * WIDTH * HEIGHT].reshape(HEIGHT, WIDTH).astype("float32")
        edges = np.abs(np.diff(f, axis=0)).mean() + np.abs(np.diff(f, axis=1)).mean()
        out.append((round(times[i], 3), round(float(f.mean()), 2), round(float(edges), 3)))
    return out


def good_spans(found: list[tuple[float, float, float]], duration: float) -> list[Span]:
    """The clip without its black and blurred stretches.

    Empty (= use it all) when there's nothing to leave out, or when most of
    the clip looks that way: then it's the artist's style, not a fault.
    """
    if len(found) < 3:
        return []
    sharp = sorted(s for _, b, s in found if b >= DARK)
    usual = sharp[len(sharp) // 2] if sharp else 0.0
    ok = [b >= DARK and s >= BLURRED * usual for _, b, s in found]
    if all(ok):
        return []
    spans: list[list[float]] = []
    for i, fine in enumerate(ok):
        if not fine:
            continue
        # a frame speaks for the time up to its neighbours; next to a bad one, stop at the frame
        a = 0.0 if i == 0 else found[i][0]
        b = duration if i == len(ok) - 1 else (found[i + 1][0] if ok[i + 1] else found[i][0])
        if spans and a <= spans[-1][1] + 0.01:
            spans[-1][1] = b
        else:
            spans.append([a, b])
    kept = [(round(a, 2), round(b, 2)) for a, b in spans if b - a >= 0.5]
    return kept if sum(b - a for a, b in kept) >= 0.25 * duration else []


def usable_spans(asset_id: str, path: str | Path, duration: float) -> list[Span]:
    """Cached; any problem just means "use the whole clip"."""
    cache = get_settings().cache_dir / "scans" / f"{asset_id}.json"
    with _SCANNING:
        try:
            data = json.loads(cache.read_text(encoding="utf-8"))
            if data["version"] == _VERSION:
                return [(a, b) for a, b in data["spans"]]
        except (OSError, ValueError, KeyError, TypeError):
            pass
        try:
            spans = good_spans(samples(path), duration)
        except (OSError, subprocess.TimeoutExpired):
            spans = []
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"version": _VERSION, "spans": spans}), encoding="utf-8")
        return spans


def scan_asset(asset_id: str, path: str | Path) -> None:
    """Do it ahead of time, right after a clip is added."""
    usable_spans(asset_id, path, media.duration(path) or 0.0)
