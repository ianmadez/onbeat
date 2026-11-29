"""Word-level lyric transcription (port of ``cli_pipeline.py`` steps 2-3).

Pipeline: faster-whisper word timestamps -> whisperx alignment. Heavy models
are imported lazily inside the function so a FastAPI import never loads them.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


@dataclass(frozen=True)
class Word:
    """A single lyric word with absolute timestamps (seconds)."""

    text: str
    start: float
    end: float


@lru_cache(maxsize=2)
def _whisper(name: str, device: str, compute_type: str):
    """Load a whisper model once per process (loading costs seconds)."""
    from faster_whisper import WhisperModel

    return WhisperModel(name, device=device, compute_type=compute_type)


@lru_cache(maxsize=4)
def _aligner(language: str, device: str):
    import whisperx

    return whisperx.load_align_model(language_code=language, device=device)


def transcribe_words(
    audio_path: str | Path,
    language: str | None = None,
    device: str | None = None,
    whisper_model: str | None = None,
) -> list[Word]:
    """Transcribe ``audio_path`` into a list of timed ``Word`` objects.

    Mirrors the CLI prototype: faster-whisper for seed word timestamps, then
    whisperx force-alignment against the audio for accurate word boundaries.
    """
    import torch

    if device is None:
        device = "cuda" if torch.cuda.is_available() else "cpu"

    import whisperx

    if whisper_model is None:
        whisper_model = "small.en" if language == "en" else "small"
    compute_type = "int8" if device == "cpu" else "float16"
    whisper = _whisper(whisper_model, device, compute_type)
    segments, info = whisper.transcribe(
        str(audio_path), word_timestamps=True, language=language
    )
    raw_segments = list(segments)

    align_model, align_metadata = _aligner(info.language, device)
    formatted = [{"start": s.start, "end": s.end, "text": s.text} for s in raw_segments]
    aligned = whisperx.align(
        formatted,
        align_model,
        align_metadata,
        str(audio_path),
        device,
        return_char_alignments=False,
    )

    words: list[Word] = []
    for seg in aligned.get("segments", []):
        for w in seg.get("words", []):
            text = (w.get("word") or "").strip()
            if not text:
                continue
            words.append(Word(text=text, start=float(w["start"]), end=float(w["end"])))
    return words


def slice_words(words: list[Word], start: float, duration: float) -> list[Word]:
    """Filter ``words`` to ``[start, start+duration]`` and rebase to 0.

    The CLI prototype rendered a snippet window; templates do the same here.
    """
    out: list[Word] = []
    end_time = start + duration
    for w in words:
        if w.end > start and w.start < end_time:
            out.append(
                Word(
                    text=w.text,
                    start=max(0.0, w.start - start),
                    end=min(duration, w.end - start),
                )
            )
    return out
