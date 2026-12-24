"""What Onbeat knows about a song, worked out a piece at a time.

* On upload: the beat, the length and where the loudest part is (seconds).
* ``listen``: separate the voice and write out the lyrics, only for the part the
  artist picked. Stretches already heard are kept, so moving the part only
  listens to what's new.

One JSON record per song (by content hash) in ``storage/cache/analysis``, and the
vocal stem in ``storage/cache/vocals`` with silence where nothing was separated yet.
Running jobs live in memory. Heavy imports happen inside the worker threads.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .. import media, setup
from ...core.config import get_settings
from . import voice
from .beat_detector import Beat, detect_beats
from .separator import separate_vocals
from .transcriber import HEARING, Word, align_lyrics, release_models, transcribe_words

Span = tuple[float, float]

#: Bump when separation/transcription/beat settings change, to invalidate caches.
CACHE_VERSION = "v3-htdemucs-whisper-small-parts"
#: Songs heard from start to end by Onbeat 1.4.0; still good.
WHOLE_SONG_VERSION = "v2-htdemucs-whisper-small-windows"
#: Listen this much past the part, so words on its edges come out whole.
EDGE = 1.0

_SEPARATING = threading.Lock()  # one voice separation at a time
_LISTENING = threading.Lock()  # one transcription at a time
_SAVING = threading.Lock()

#: The listening models hold 1 to 3 GB. Let go of them after this many idle seconds.
IDLE = 300.0
_idle: threading.Timer | None = None


def _rest() -> None:
    """(Re)start the countdown to letting go of the models."""
    global _idle
    if _idle:
        _idle.cancel()
    _idle = threading.Timer(IDLE, _let_go)
    _idle.daemon = True
    _idle.start()


def _let_go() -> None:
    if not _LISTENING.acquire(blocking=False):
        return  # in use; the countdown restarts when that's done
    try:
        release_models()
    finally:
        _LISTENING.release()


class Cancelled(Exception):
    """The artist moved on; stop at the next safe point."""


@dataclass
class AnalysisJob:
    id: str
    status: str = "queued"  # queued | running | done | error
    error: str | None = None
    #: What it's doing now: beats | vocals | lyrics.
    stage: str = "beats"
    progress: float = 0.0  # within the lyrics, model or setup stage
    #: Lyrics couldn't be written out; the song still works without them.
    warning: str | None = None
    cancelled: bool = False
    #: The song's record: beats, bpm, duration, highlight, heard, words, voiced.
    song: dict = field(default_factory=dict)


_JOBS: dict[str, AnalysisJob] = {}


# ── spans ──────────────────────────────────────────────────────────────────


def missing(have: list, start: float, end: float, shortest: float = 0.1) -> list[Span]:
    """The bits of ``[start, end]`` that aren't in ``have``."""
    out: list[Span] = []
    at = start
    for a, b in sorted(have, key=lambda s: s[0]):
        if b <= at:
            continue
        if a >= end:
            break
        if a - at >= shortest:
            out.append((at, a))
        at = max(at, b)
    if end - at >= shortest:
        out.append((at, end))
    return out


def union(spans: list) -> list[list[float]]:
    out: list[list[float]] = []
    for a, b in sorted(spans, key=lambda s: s[0]):
        if out and a <= out[-1][1] + 0.1:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _context(a: float, b: float) -> float:
    """Seconds to listen to either side: a sliver on its own is hard to make out."""
    return max(1.5, (8.0 - (b - a)) / 2)


# ── the song's record ──────────────────────────────────────────────────────


def _file_hash(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _cache_path(asset_path: str, version: str = CACHE_VERSION) -> Path:
    key = f"{_file_hash(asset_path)}|{version}|True|auto"
    digest = hashlib.sha256(key.encode()).hexdigest()[:32]
    return get_settings().cache_dir / "analysis" / f"{digest}.json"


def vocals_path(asset_path: str) -> Path:
    """Where a song's vocal stem is kept, also for timing typed lyrics."""
    return get_settings().cache_dir / "vocals" / f"{_file_hash(asset_path)[:32]}.flac"


def _read(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _save(asset_path: str, song: dict) -> None:
    path = _cache_path(asset_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(song), encoding="utf-8")
    tmp.replace(path)


def _update(asset_path: str, change: Callable[[dict], None]) -> dict:
    with _SAVING:
        song = song_record(asset_path)
        change(song)
        _save(asset_path, song)
        return song


def _beats_json(beats: list[Beat]) -> list[dict]:
    return [{"index": b.index, "time": b.time, "bpm": b.bpm, "strength": b.strength} for b in beats]


def song_record(asset_path: str) -> dict:
    """The song's record; finds the beat and length the first time."""
    song = _read(_cache_path(asset_path))
    if song is not None:
        if song["beats"] and "strength" not in song["beats"][0]:  # from before hits were measured
            song["beats"] = _beats_json(detect_beats(asset_path)[0])
            _save(asset_path, song)
        return song
    old = _read(_cache_path(asset_path, WHOLE_SONG_VERSION))
    if old is not None:
        whole = [[0.0, old["duration"]]]
        song = {**old, "highlight": None, "heard": whole, "separated": whole, "voiced": old.get("voiced", [])}
        _save(asset_path, song)
        return song_record(asset_path)
    beats, bpm = detect_beats(asset_path)
    times = [b.time for b in beats]
    highlight = voice.loudest(voice.loudness(voice.load_mono(asset_path)))
    song = {
        "beats": _beats_json(beats),
        "bpm": bpm,
        "duration": media.duration(asset_path) or max(times, default=0.0),
        "highlight": max((t for t in times if t <= highlight), default=highlight),
        "separated": [],
        "heard": [],
        "words": [],
        "voiced": [],
    }
    _save(asset_path, song)
    return song


# ── listening to a part ────────────────────────────────────────────────────


def lyrics_of(song: dict, language: str | None = None, hearing: str = "standard") -> dict:
    """``heard``/``words``/``voiced`` for one language and hearing setting.

    The usual setting lives in the record itself, others next to it, so
    changing back and forth never listens twice. Picking the language that was
    worked out anyway keeps those lyrics.
    """
    others = song.setdefault("others", {})
    automatic = song if hearing == "standard" else others.get(f"auto|{hearing}")
    if automatic and language and automatic.get("language") == language and f"{language}|{hearing}" not in others:
        return automatic
    if not language and hearing == "standard":
        return song
    empty = {"heard": [], "words": [], "voiced": []}
    return others.setdefault(f"{language or 'auto'}|{hearing}", empty)


def ensure_vocals(asset_path: str, start: float, end: float) -> Path:
    """The vocal stem, with at least ``[start, end]`` separated."""
    stem = vocals_path(asset_path)
    with _SEPARATING:
        song = song_record(asset_path)
        have = song["separated"] if stem.exists() else []
        for a, b in missing(have, start, min(end, song["duration"])):
            _separate(asset_path, stem, a, b, song["duration"], fresh=not have)
            have = union([*have, (a, b)])
            _update(asset_path, lambda s, have=have: s.update(separated=have))
    return stem


def _separate(asset_path: str, stem: Path, a: float, b: float, duration: float, *, fresh: bool) -> None:
    import numpy as np
    import soundfile as sf

    pad = _context(a, b) + 1.5  # the separator is weakest at the edges
    lo, hi = max(0.0, a - pad), min(duration, b + pad)
    work = get_settings().temp_dir / f"analysis-{uuid.uuid4().hex[:12]}"
    work.mkdir(parents=True, exist_ok=True)
    try:
        part = work / "part.wav"
        # counted in samples, so it lines up whatever the file's own clock says
        trim = f"aresample=44100,atrim=start_sample={round(lo * 44100)}:end_sample={round(hi * 44100)},asetpts=N/SR/TB"
        cut = media.run([
            get_settings().ffmpeg_bin, "-y", "-nostdin", "-v", "error", "-i", str(asset_path),
            "-vn", "-af", trim, str(part),
        ], timeout=600)  # fmt: skip
        if cut.returncode != 0 or not part.exists():
            raise RuntimeError("that part of the song can't be read")
        found = voice.load_mono(separate_vocals(part, work))
        sr = voice.SR
        y = np.zeros(0, dtype="float32") if fresh else voice.load_mono(stem)
        first = round(lo * sr)
        size = max(len(y), first + len(found))
        y = np.concatenate([y, np.zeros(size - len(y), dtype="float32")])
        # The run-up and tail are only a stopgap: never replace a proper separation.
        i, j = round(a * sr) - first, min(len(found), round(b * sr) - first)
        y[first + i : first + j] = found[i:j]
        for p, q in ((0, i), (j, len(found))):
            if not y[first + p : first + q].any():
                y[first + p : first + q] = found[p:q]
        stem.parent.mkdir(parents=True, exist_ok=True)
        tmp = stem.with_name(f"{stem.stem}.part.flac")
        sf.write(str(tmp), y, sr)
        tmp.replace(stem)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def merge_words(old: list[dict], new: list[Word], start: float, end: float) -> list[dict]:
    """Add the words sung in ``[start, end]``, once each."""
    out = list(old)
    for w in new:
        if not start <= (w.start + w.end) / 2 < end:
            continue
        twice = any(min(w.end, o["end"]) - max(w.start, o["start"]) > 0.5 * min(w.end - w.start, o["end"] - o["start"]) for o in old)
        if not twice:
            out.append({"text": w.text, "start": w.start, "end": w.end})
    return sorted(out, key=lambda w: w["start"])


def listen(
    asset_path: str, start: float, end: float, job: AnalysisJob, *, language: str | None = None, hearing: str = "standard"
) -> None:
    """Write out the lyrics of ``[start, end]``; only the new bits take time."""

    def check() -> None:
        if job.cancelled:
            raise Cancelled

    def on_progress(value: float) -> None:
        job.stage, job.progress = "lyrics", value
        check()

    def on_download(value: float) -> None:
        job.stage, job.progress = "model", value
        check()

    def on_wait(value: float) -> None:
        job.stage, job.progress = "setup", value
        check()

    setup.wait_for_ai(on_wait)
    with _LISTENING:
        check()

        def show(song: dict) -> None:
            job.song = {**song, **{k: v for k, v in lyrics_of(song, language, hearing).items() if k in ("heard", "words", "voiced")}}

        show(song_record(asset_path))
        a, b = max(0.0, start - EDGE), min(job.song["duration"], end + EDGE)
        for x, y in missing(job.song["heard"], a, b):
            job.stage, job.progress = "vocals", 0.0
            stem = ensure_vocals(asset_path, x, y)
            check()
            job.stage, job.progress = "lyrics", 0.0
            more = _context(x, y)
            spoken: list[str] = []
            words = transcribe_words(
                stem, language, HEARING[hearing], start=max(0.0, x - more), end=y + more,
                on_progress=on_progress, on_language=spoken.append, on_download=on_download,
            )  # fmt: skip
            regions = voice.voiced_regions(voice.loudness(voice.load_mono(stem)))

            def add(record: dict, x=x, y=y, words=words, regions=regions, spoken=spoken) -> None:
                song = lyrics_of(record, language, hearing)
                if spoken:
                    song["language"] = spoken[0]
                song["words"] = merge_words(song["words"], words, x, y)
                song["heard"] = union([*song["heard"], (x, y)])
                song["voiced"] = [
                    [round(max(p, s), 2), round(min(q, e), 2)]
                    for s, e in song["heard"]
                    for p, q in regions
                    if min(q, e) - max(p, s) > 0.3
                ]

            show(_update(asset_path, add))
        _rest()


def align_typed(asset_path: str, text: str, start: float, end: float, heard: list[Word], language: str | None) -> list[Word]:
    """Time the artist's own words against the voice in that part."""
    try:
        source: str | Path = ensure_vocals(asset_path, start, end)
    except Exception:  # noqa: BLE001 - the full mix is harder to follow, but works
        source = asset_path
    language = language or song_record(asset_path).get("language")
    with _LISTENING:
        try:
            return align_lyrics(source, text, start, end, heard, language)
        finally:
            _rest()


# ── jobs ───────────────────────────────────────────────────────────────────


def get_analysis_job(job_id: str) -> AnalysisJob | None:
    return _JOBS.get(job_id)


def _start(work: Callable[[AnalysisJob], None], stage: str) -> str:
    job = AnalysisJob(id=uuid.uuid4().hex[:12], stage=stage)
    _JOBS[job.id] = job
    asyncio.get_running_loop().create_task(_run(job, work))
    return job.id


async def _run(job: AnalysisJob, work: Callable[[AnalysisJob], None]) -> None:
    job.status = "running"
    try:
        await asyncio.to_thread(work, job)
        job.status = "done"
    except Exception as exc:  # noqa: BLE001 - report any worker failure
        job.error = str(exc) or type(exc).__name__
        job.status = "error"


def create_analysis_job(asset_path: str) -> str:
    """Find the beat and length. Quick: the lyrics wait until a part is picked."""

    def work(job: AnalysisJob) -> None:
        job.song = song_record(asset_path)

    return _start(work, "beats")


def create_listen_job(
    asset_path: str, start: float, end: float, language: str | None = None, hearing: str = "standard"
) -> str:
    def work(job: AnalysisJob) -> None:
        try:
            listen(asset_path, start, end, job, language=language, hearing=hearing)
        except Cancelled:
            pass
        except Exception as exc:  # noqa: BLE001
            # A song without readable lyrics is still a song: the artist can type them.
            job.warning = f"Couldn't write out the lyrics ({exc}). You can type them here instead."

    return _start(work, "vocals")
