"""Where is someone singing? Loudness of the vocal stem, no models needed."""

from __future__ import annotations

from pathlib import Path

SR = 16000
HOP = 0.1  # seconds per loudness step


def load_mono(path: str | Path, sr: int = SR):
    """Any audio file as a mono float32 array at ``sr``."""
    import librosa

    y, _ = librosa.load(str(path), sr=sr, mono=True)
    return y


def loudness(y, sr: int = SR):
    import numpy as np

    hop = int(HOP * sr)
    n = len(y) // hop
    if n == 0:
        return np.zeros(0)
    return np.sqrt((y[: n * hop].reshape(n, hop) ** 2).mean(axis=1))


def voiced_regions(level, *, join: float = 0.8, shortest: float = 0.6) -> list[tuple[float, float]]:
    """Stretches (seconds) where the vocal is clearly present."""
    import numpy as np

    if len(level) == 0:
        return []
    sound = level[level > 0]  # pure silence is where nothing was separated yet
    if len(sound) == 0:
        return []
    loud = float(np.percentile(sound, 95))
    if loud < 0.005:  # silence or stem bleed only
        return []
    on = level > max(0.12 * loud, 0.004)
    regions: list[list[float]] = []
    for i in np.flatnonzero(on):
        t = float(i) * HOP
        if regions and t - regions[-1][1] <= join:
            regions[-1][1] = t + HOP
        else:
            regions.append([t, t + HOP])
    return [(round(a, 2), round(b, 2)) for a, b in regions if b - a >= shortest]


def loudest(level, length: float = 15.0) -> float:
    """Where the loudest ``length`` seconds start: usually the hook."""
    import numpy as np

    n = int(length / HOP)
    if len(level) <= n:
        return 0.0
    total = np.concatenate([[0.0], np.cumsum(np.asarray(level, dtype="float64") ** 2)])
    return round(float(np.argmax(total[n:] - total[:-n])) * HOP, 2)


def windows(
    level, regions: list[tuple[float, float]], *, shortest: float = 7.0, longest: float = 12.0
) -> list[tuple[float, float]]:
    """Cut the sung parts into short windows, splitting at the quietest breath.

    Whisper gives up on whole 30 s windows of dense verses; at about 10 s it
    hears them fine.
    """
    import numpy as np

    out: list[tuple[float, float]] = []
    total = len(level) * HOP
    merged: list[list[float]] = []
    for a, b in regions:
        a, b = max(0.0, a - 0.3), min(total, b + 0.3)
        if merged and (a <= merged[-1][1] or b - merged[-1][0] <= longest):
            merged[-1][1] = max(b, merged[-1][1])
        else:
            merged.append([a, b])
    for a, b in merged:
        while b - a > longest:
            lo, hi = int((a + shortest) / HOP), int((a + longest) / HOP)
            cut = (lo + int(np.argmin(level[lo:hi]))) * HOP
            out.append((round(a, 2), round(cut, 2)))
            a = cut
        out.append((round(a, 2), round(b, 2)))
    return out
