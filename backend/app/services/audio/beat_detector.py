"""Beat grid extraction with librosa (port of ``cli_pipeline.py`` step 4).

Option A scope lock: a simple librosa beat grid. No downbeat / PLP detection
in Phase 2 (see the blueprint's "Further considerations").
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

DEFAULT_SR = 22050


@dataclass(frozen=True)
class Beat:
    """One beat on the timeline, in seconds relative to the audio start."""

    index: int
    time: float
    bpm: float
    is_downbeat: bool = False


def detect_beats(
    audio_path: str | Path, sr: int = DEFAULT_SR
) -> tuple[list[Beat], float]:
    """Extract a beat grid from ``audio_path``.

    Returns ``(beats, bpm)``. ``librosa`` is imported lazily so importing this
    module never pulls in the audio stack.
    """
    import librosa

    y, rate = librosa.load(str(audio_path), sr=sr)
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=rate, units="frames")
    bpm = float(tempo[0] if hasattr(tempo, "__len__") else tempo)
    beat_times = librosa.frames_to_time(beat_frames, sr=rate)
    return [
        Beat(index=index, time=float(time), bpm=bpm)
        for index, time in enumerate(beat_times)
    ], bpm


def slice_beats(beats: list[Beat], start: float, duration: float) -> list[Beat]:
    """Filter ``beats`` to ``[start, start+duration]`` and rebase to 0.

    Used by templates to convert absolute song beats into snippet-relative
    beats (the timeline clock).
    """
    out: list[Beat] = []
    for beat in beats:
        t = beat.time - start
        if -1e-6 <= t <= duration + 1e-6:
            out.append(
                Beat(
                    index=beat.index,
                    time=max(0.0, t),
                    bpm=beat.bpm,
                    is_downbeat=beat.is_downbeat,
                )
            )
    return out
