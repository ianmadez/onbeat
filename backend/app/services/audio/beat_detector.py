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
    #: How hard it hits, 0..1 (0 = not measured).
    strength: float = 0.0


def detect_beats(
    audio_path: str | Path, sr: int = DEFAULT_SR
) -> tuple[list[Beat], float]:
    """Extract a beat grid from ``audio_path``.

    Returns ``(beats, bpm)``. ``librosa`` is imported lazily so importing this
    module never pulls in the audio stack.
    """
    import librosa

    y, rate = librosa.load(str(audio_path), sr=sr)
    onsets = librosa.onset.onset_strength(y=y, sr=rate)
    tempo, beat_frames = librosa.beat.beat_track(onset_envelope=onsets, sr=rate, units="frames")
    bpm = float(tempo[0] if hasattr(tempo, "__len__") else tempo)
    beat_times = librosa.frames_to_time(beat_frames, sr=rate)
    return [
        Beat(index=index, time=float(time), bpm=bpm, strength=strength)
        for index, (time, strength) in enumerate(zip(beat_times, beat_strengths(onsets, librosa.feature.rms(y=y)[0], beat_frames)))
    ], bpm


def beat_strengths(onsets, loudness, frames, reach: int = 3) -> list[float]:
    """How hard each beat hits, against the song's hardest: a sharp attack
    within ~70 ms that's also loud."""
    import numpy as np

    if len(frames) == 0:
        return []

    def peak(curve, f: int) -> float:
        return float(np.max(curve[max(0, f - reach) : f + reach + 1], initial=0.0))

    peaks = [(peak(onsets, f) * peak(loudness, f)) ** 0.5 for f in map(int, frames)]
    top = float(np.percentile(peaks, 95)) or 1.0
    return [round(min(1.0, p / top), 3) for p in peaks]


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
                    strength=beat.strength,
                )
            )
    return out
