"""Lyrics with word timings.

Two ways in, one result (timed ``Word`` lists):

* ``transcribe_words``: listen and write the words out. faster-whisper on short
  windows of the vocal stem, then whisperx pins each word to the audio.
* ``align_lyrics``: the artist typed the words; only find *when* they're sung.

Heavy models are imported inside the functions so importing the API stays fast.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import Callable

from . import voice

Progress = Callable[[float], None]


@dataclass(frozen=True)
class Word:
    """A single lyric word with absolute timestamps (seconds)."""

    text: str
    start: float
    end: float
    #: Set by the artist in the Lyrics step.
    font: str | None = None
    big: bool = False


#: "Hearing" setting -> whisper model. ``best`` hears more and takes longer.
HEARING = {"standard": "small", "best": "large-v3-turbo"}


# ── models ─────────────────────────────────────────────────────────────────


def compute_type_for(device: str, gpu_name: str = "") -> str:
    """Number format whisper runs in.

    GTX 16-series cards have broken half precision: whisper crawls and writes
    nonsense on them, so they get full precision.
    """
    if device == "cpu":
        return "int8"
    return "int8_float32" if re.search(r"GTX\s*16\d\d", gpu_name, re.I) else "float16"


@lru_cache(maxsize=1)
def _whisper(name: str, device: str, compute_type: str):
    """Load a whisper model once per process (loading costs seconds)."""
    from faster_whisper import WhisperModel

    return WhisperModel(name, device=device, compute_type=compute_type)


@lru_cache(maxsize=2)
def _aligner(language: str, device: str):
    import whisperx

    return whisperx.load_align_model(language_code=language, device=device)


def release_models() -> None:
    """Give the memory of the loaded models back."""
    if not (_whisper.cache_info().currsize or _aligner.cache_info().currsize):
        return
    import gc

    import torch

    _whisper.cache_clear()
    _aligner.cache_clear()
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def _device() -> tuple[str, str]:
    import torch

    if torch.cuda.is_available():
        return "cuda", torch.cuda.get_device_name(0)
    return "cpu", ""


#: Download sizes in bytes, for the progress bar.
MODEL_BYTES = {"small": 486_000_000, "small.en": 486_000_000, "large-v3-turbo": 1_622_000_000}


def _fetch_model(name: str, on_download: Progress) -> None:
    """Get a listening model that isn't on this computer yet, saying how far it is.

    The download runs on its own thread, so ``on_download`` can raise to stop
    waiting. What's already here is kept for the next try.
    """
    from faster_whisper.utils import _MODELS, download_model
    from huggingface_hub import constants

    try:
        download_model(name, local_files_only=True)
        return
    except Exception:  # noqa: BLE001 - not here yet, or only partly
        pass
    folder = Path(constants.HF_HUB_CACHE) / f"models--{_MODELS[name].replace('/', '--')}" / "blobs"
    failed: list[BaseException] = []

    def run() -> None:
        try:
            download_model(name)
        except BaseException as exc:  # noqa: BLE001 - handed to the waiting thread
            failed.append(exc)

    thread = threading.Thread(target=run, daemon=True, name="onbeat-model")
    thread.start()
    while thread.is_alive():
        have = 0
        for path in folder.glob("*"):
            try:
                have += path.stat().st_size
            except OSError:  # renamed just now
                pass
        on_download(min(0.99, have / MODEL_BYTES.get(name, 486_000_000)))
        thread.join(1.0)
    if failed:
        raise RuntimeError("Couldn't download the listening model. Check your internet connection and try again.") from failed[0]


def _load_whisper(whisper_model: str | None, language: str | None, on_download: Progress | None = None):
    name = whisper_model or ("small.en" if language == "en" else "small")
    if on_download:
        _fetch_model(name, on_download)
    device, gpu = _device()
    try:
        return _whisper(name, device, compute_type_for(device, gpu))
    except Exception:  # noqa: BLE001 - missing CUDA libraries, no memory: CPU always works
        if device == "cpu":
            raise
        return _whisper(name, "cpu", "int8")


# ── transcription ──────────────────────────────────────────────────────────


def _norm(text: str) -> str:
    return re.sub(r"[^\w]", "", text.lower(), flags=re.UNICODE)


def whole_words(pieces: list[Word]) -> list[Word]:
    """Rejoin what whisper splits ("pistol", "-packing"); drop bare punctuation."""
    out: list[Word] = []
    for w in pieces:
        if out and w.text[:1] in "-'’" and len(w.text) > 1:
            out[-1] = Word(out[-1].text + w.text, out[-1].start, w.end)
        elif _norm(w.text):
            out.append(w)
    return out


def looks_stuck(texts: list[str]) -> bool:
    """Whisper looping ("yeah, yeah, yeah, ...") instead of listening."""
    words = [_norm(t) for t in texts if _norm(t)]
    return len(words) >= 10 and len(set(words)) / len(words) < 0.25


def transcribe_words(
    audio_path: str | Path,
    language: str | None = None,
    whisper_model: str | None = None,
    on_progress: Progress | None = None,
    *,
    start: float = 0.0,
    end: float = float("inf"),
    on_language: Callable[[str], None] | None = None,
    on_download: Progress | None = None,
) -> list[Word]:
    """Write out what's sung in ``[start, end]`` of the vocal stem, in song time."""
    y = voice.load_mono(audio_path)
    level = voice.loudness(y)
    regions = [(max(a, start), min(b, end)) for a, b in voice.voiced_regions(level)]
    spans = voice.windows(level, [(a, b) for a, b in regions if b - a > 0.3])
    if not spans:
        return []
    model = _load_whisper(whisper_model, language, on_download)
    sr = voice.SR

    if language is None:
        # judge the language on the fullest window, not on a hummed intro
        a, b = max(spans, key=lambda s: float(level[int(s[0] / voice.HOP) : int(s[1] / voice.HOP)].sum()))
        _, info = model.transcribe(y[int(a * sr) : int(b * sr)], temperature=0.0, max_new_tokens=1)
        language = info.language
    if on_language:
        on_language(language)

    segments: list[dict] = []
    seeds: list[list[Word]] = []
    for i, (a, b) in enumerate(spans):
        best: list[Word] = []
        for temperature in (0.0, 0.4):
            found, _ = model.transcribe(
                y[int(a * sr) : int(b * sr)],
                language=language,
                word_timestamps=True,
                condition_on_previous_text=False,
                no_speech_threshold=None,  # we already know someone is singing here
                temperature=temperature,
                max_new_tokens=224,
            )
            best = whole_words(
                [
                    Word(w.word.strip(), a + float(w.start), min(b, a + float(w.end)))
                    for s in found
                    for w in (s.words or [])
                ]
            )
            if best and not looks_stuck([w.text for w in best]):
                break
        else:
            best = [] if looks_stuck([w.text for w in best]) else best
        if best:
            segments.append({"start": a, "end": b, "text": " ".join(w.text for w in best)})
            seeds.append(best)
        if on_progress:
            on_progress((i + 1) / len(spans))
    return _pin(y, segments, seeds, language)


def _pin(y, segments: list[dict], seeds: list[list[Word]], language: str) -> list[Word]:
    """Tighten word times against the audio; keep ``seeds`` where that fails."""
    if not segments:
        return []
    try:
        import whisperx

        device, _ = _device()
        model, meta = _aligner(language, device)
    except Exception:  # noqa: BLE001 - no aligner for this language, or offline
        return tidy([w for seed in seeds for w in seed])
    out: list[Word] = []
    for segment, seed in zip(segments, seeds):
        timed: list[tuple[str, float | None, float | None]] = []
        try:
            aligned = whisperx.align([segment], model, meta, y, device, return_char_alignments=False)
            for part in aligned.get("segments", []):
                for w in part.get("words", []):
                    timed.append((str(w.get("word", "")), w.get("start"), w.get("end")))
        except Exception:  # noqa: BLE001
            timed = []
        if len(timed) != len(seed):
            out += seed
            continue
        # numbers and symbols come back without a time: fill from the seed
        times = fill_times([(s, e) for _, s, e in timed], seed)
        out += [Word(w.text, s, e) for w, (s, e) in zip(seed, times)]
    return tidy(out)


def fill_times(
    times: list[tuple[float | None, float | None]], seed: list[Word]
) -> list[tuple[float, float]]:
    """Give words the aligner couldn't place a slot between their neighbours."""
    out: list[tuple[float, float]] = []
    n = len(times)
    i = 0
    while i < n:
        s, e = times[i]
        if s is not None and e is not None:
            out.append((float(s), float(e)))
            i += 1
            continue
        j = i
        while j < n and (times[j][0] is None or times[j][1] is None):
            j += 1
        lo = out[-1][1] if out else min(seed[i].start, float(times[j][0]) if j < n else seed[i].start)
        hi = float(times[j][0]) if j < n else max(seed[j - 1].end, lo + 0.2 * (j - i))
        step = max(0.0, hi - lo) / (j - i)
        out += [(lo + step * k, lo + step * (k + 1)) for k in range(j - i)]
        i = j
    return out


def tidy(words: list[Word], shortest: float = 0.06) -> list[Word]:
    """In order, no overlaps, every word long enough to see."""
    out: list[Word] = []
    for w in sorted(words, key=lambda w: w.start):
        start = max(w.start, out[-1].start + shortest if out else 0.0)
        if out and out[-1].end > start:
            out[-1] = Word(out[-1].text, out[-1].start, round(start, 3))
        out.append(Word(w.text, round(start, 3), round(max(w.end, start + shortest), 3)))
    return out


# ── the artist's own lyrics ────────────────────────────────────────────────


def lyric_lines(text: str) -> list[list[str]]:
    """Typed lyrics -> words per line. Drops [Chorus]-style headings."""
    lines = []
    for raw in text.replace("\r", "").split("\n"):
        line = raw.strip()
        if not line or re.fullmatch(r"[\[(].*[\])]:?", line) and line[0] == "[":
            continue
        lines.append(line.split())
    return lines


def _voiced_clock(regions: list[tuple[float, float]], start: float, end: float):
    """Map 0..1 onto the sung time inside ``[start, end]``."""
    parts = [(max(a, start), min(b, end)) for a, b in regions if b > start and a < end]
    parts = [(a, b) for a, b in parts if b - a > 0.05] or [(start, end)]
    total = sum(b - a for a, b in parts)

    def at(p: float) -> float:
        left = max(0.0, min(1.0, p)) * total
        for a, b in parts:
            if left <= b - a:
                return a + left
            left -= b - a
        return parts[-1][1]

    return at


def _spread(tokens: list[str], clock) -> list[Word]:
    """Words laid along ``clock`` (0..1 -> seconds), longer ones for longer."""
    size = [len(_norm(t)) + 1.5 for t in tokens]
    total, run = sum(size), 0.0
    out = []
    for t, s in zip(tokens, size):
        out.append(Word(t, clock(run / total), clock((run + s) / total)))
        run += s
    return out


def _anchors(tokens: list[str], heard: list[Word], expected: list[Word]) -> dict[int, Word]:
    """Typed words we also heard, matched in order.

    Hooks repeat, so equal words aren't enough: a match also has to be near
    where that word should fall in the song (``expected``).
    """
    typed, said = [_norm(t) for t in tokens], [_norm(w.text) for w in heard]
    n, m = len(typed), len(said)
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    worth: dict[tuple[int, int], float] = {}
    for i in range(n - 1, -1, -1):
        row, below = best[i], best[i + 1]
        for j in range(m - 1, -1, -1):
            top = max(below[j], row[j + 1])
            if typed[i] and typed[i] == said[j]:
                far = abs(expected[i].start - heard[j].start) / 20.0
                value = 0.4 + min(len(typed[i]), 6) / 6 - far
                if value > 0:
                    worth[i, j] = value
                    top = max(top, value + below[j + 1])
            row[j] = top
    pairs: list[tuple[int, int]] = []
    i = j = 0
    while i < n and j < m:
        if (i, j) in worth and best[i][j] == worth[i, j] + best[i + 1][j + 1]:
            pairs.append((i, j))
            i, j = i + 1, j + 1
        elif best[i][j] == best[i + 1][j]:
            i += 1
        else:
            j += 1
    chosen = set(pairs)
    return {  # a lone "the" proves nothing
        i: heard[j]
        for i, j in pairs
        if len(typed[i]) >= 6 or (i - 1, j - 1) in chosen or (i + 1, j + 1) in chosen
    }


def rough_times(
    lines: list[list[str]],
    start: float,
    end: float,
    heard: list[Word],
    regions: list[tuple[float, float]],
) -> list[Word]:
    """First guess: words we also heard keep their time, the rest are spread by
    length over the sung time in between. Good enough to use without a model."""
    tokens = [t for line in lines for t in line]
    if not tokens:
        return []
    heard = [w for w in heard if w.end > start and w.start < end]
    known = _anchors(tokens, heard, _spread(tokens, _voiced_clock(regions, start, end)))

    out: list[Word] = []
    i = 0
    while i < len(tokens):
        if i in known:
            out.append(Word(tokens[i], known[i].start, known[i].end))
            i += 1
            continue
        j = i
        while j < len(tokens) and j not in known:
            j += 1
        lo = out[-1].end if out else start
        hi = known[j].start if j < len(tokens) else end
        clock = _voiced_clock(regions, lo, max(hi, lo + 0.05))
        out += _spread(tokens[i:j], clock)
        i = j
    return tidy(out)


def align_lyrics(
    audio_path: str | Path,
    text: str,
    start: float,
    end: float,
    heard: list[Word] | None = None,
    language: str | None = None,
) -> list[Word]:
    """Time typed lyrics against ``[start, end]`` of the vocal stem."""
    lines = lyric_lines(text)
    if not lines:
        return []
    y = voice.load_mono(audio_path)
    end = min(end, len(y) / voice.SR) if len(y) else end
    regions = voice.voiced_regions(voice.loudness(y))
    guess = rough_times(lines, start, end, heard or [], regions)

    # Pin in chunks of a few lines, each searched a little wider than its guess.
    chunks: list[tuple[int, int]] = []
    first = at = 0
    for line in lines:
        at += len(line)
        if guess[at - 1].end - guess[first].start >= 14.0:
            chunks.append((first, at))
            first = at
    if first < len(guess):
        chunks.append((first, len(guess)))
    segments, seeds = [], []
    for k, (a, b) in enumerate(chunks):
        lo = start if k == 0 else max(start, guess[a].start - 1.0)
        hi = end if k == len(chunks) - 1 else min(end, guess[b - 1].end + 1.0)
        segments.append({"start": lo, "end": hi, "text": " ".join(w.text for w in guess[a:b])})
        seeds.append(guess[a:b])
    words = _pin(y, segments, seeds, language or "en")
    return [Word(w.text, max(start, w.start), min(end, max(w.end, w.start + 0.05))) for w in words]


def slice_words(words: list[Word], start: float, duration: float) -> list[Word]:
    """Filter ``words`` to ``[start, start+duration]`` and rebase to 0."""
    out: list[Word] = []
    end_time = start + duration
    for w in words:
        if w.end > start and w.start < end_time:
            out.append(
                replace(
                    w,
                    start=max(0.0, w.start - start),
                    end=min(duration, w.end - start),
                )
            )
    return out
