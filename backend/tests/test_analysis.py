"""Finding the beat, listening to the picked part, and timing typed lyrics."""

from __future__ import annotations

import json
import time
from unittest.mock import patch

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from app.main import app
from app.services.audio import analysis, voice
from app.services.audio import transcriber as T
from app.services.audio.beat_detector import Beat


SR = voice.SR


class FakeSong:
    """A 60 s song with someone singing a word a second from 0:05 to 0:55."""

    def __init__(self, tmp_path):
        self.path = str(tmp_path / "song.wav")
        t = np.arange(60 * SR) / SR
        y = 0.3 * np.sin(2 * np.pi * 220 * t) * ((t > 5) & (t < 55))
        sf.write(self.path, y, SR)
        self.separated: list[float] = []  # seconds sent to the separator
        self.asked: list[tuple[float, float]] = []

    def separate(self, part, _work):
        self.separated.append(len(voice.load_mono(part)) / SR)
        return part

    def transcribe(self, stem, language=None, model=None, *, start, end, on_progress, on_language, on_download):
        self.asked.append((start, end))
        self.how = (language, model)
        on_language(language or "en")
        on_progress(1.0)
        return [T.Word(f"w{i}", i + 0.1, i + 0.9) for i in range(5, 55) if i + 0.9 > start and i + 0.1 < end]


@pytest.fixture()
def song(tmp_path):
    fake = FakeSong(tmp_path)
    beats = [Beat(i, i * 0.5, 120.0) for i in range(120)]
    with (
        patch.object(analysis, "separate_vocals", side_effect=fake.separate),
        patch.object(analysis, "transcribe_words", side_effect=fake.transcribe),
        patch.object(analysis, "detect_beats", return_value=(beats, 120.0)) as fake.beats,
    ):
        yield fake
    for p in (analysis._cache_path(fake.path), analysis.vocals_path(fake.path)):
        p.unlink(missing_ok=True)


def _listen(song, start, end):
    job = analysis.AnalysisJob(id="t")
    analysis.listen(song.path, start, end, job)
    return job


def test_upload_only_finds_the_beat(song):
    record = analysis.song_record(song.path)
    assert record["bpm"] == 120.0 and record["duration"] == pytest.approx(60, abs=0.1)
    assert record["heard"] == [] and record["words"] == []
    assert not song.separated and not song.asked, "no lyrics work before a part is picked"
    assert 4 <= record["highlight"] <= 40 and record["highlight"] % 0.5 == 0, "suggests a sung part, on a beat"


def test_only_the_picked_part_is_listened_to(song):
    job = _listen(song, 20, 35)
    assert sum(song.separated) < 25, "15 s part plus a little either side, not the whole minute"
    assert [w["text"] for w in job.song["words"]] == [f"w{i}" for i in range(19, 36)]
    assert job.song["heard"] == [[19.0, 36.0]]
    assert all(19 <= a < b <= 36 for a, b in job.song["voiced"])


def test_same_part_again_is_instant(song):
    _listen(song, 20, 35)
    before = len(song.separated), len(song.asked)
    job = _listen(song, 22, 30)
    assert (len(song.separated), len(song.asked)) == before
    assert len(job.song["words"]) == 17 and song.beats.call_count == 1


def test_moving_the_part_only_listens_to_the_new_bit(song):
    _listen(song, 20, 35)
    job = _listen(song, 30, 45)
    assert song.separated[1] < 17, "10 new seconds and their surroundings"
    texts = [w["text"] for w in job.song["words"]]
    assert texts == [f"w{i}" for i in range(19, 46)], "joined with no word twice and none lost"
    assert job.song["heard"] == [[19.0, 46.0]]
    stem = voice.load_mono(analysis.vocals_path(song.path))
    original = voice.load_mono(song.path)
    a, b = 19 * SR, 46 * SR
    assert np.abs(stem[a:b] - original[a:b]).max() < 0.02, "the voice stays lined up with the song"
    assert not stem[: 10 * SR].any()


def test_whole_song_fills_in_around_what_is_heard(song):
    _listen(song, 20, 35)
    job = _listen(song, 0, 60)
    assert [w["text"] for w in job.song["words"]] == [f"w{i}" for i in range(5, 55)]
    assert job.song["heard"][0][0] == 0 and job.song["heard"][0][1] == pytest.approx(60, abs=0.1)


def test_songs_heard_by_the_last_version_are_not_redone(song):
    old = {"words": [{"text": "hi", "start": 1, "end": 2}], "beats": [], "bpm": 90.0, "duration": 60.0, "voiced": [[1, 2]]}
    path = analysis._cache_path(song.path, analysis.WHOLE_SONG_VERSION)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(old), encoding="utf-8")
    try:
        job = _listen(song, 10, 25)
    finally:
        path.unlink()
    assert job.song["words"] == old["words"] and not song.separated and not song.asked


def test_stopping_keeps_nothing_half_done(song):
    job = analysis.AnalysisJob(id="t", cancelled=True)
    with pytest.raises(analysis.Cancelled):
        analysis.listen(song.path, 20, 35, job)
    assert not song.separated and analysis.song_record(song.path)["heard"] == []


def test_typed_lyrics_get_the_voice_of_their_part(song):
    with patch.object(analysis, "align_lyrics", return_value=[]) as align:
        analysis.align_typed(song.path, "hey", 20, 30, [], None)
        assert align.call_args.args[0] == analysis.vocals_path(song.path) and len(song.separated) == 1
        with patch.object(analysis, "ensure_vocals", side_effect=RuntimeError):
            analysis.align_typed(song.path, "hey", 40, 50, [], None)
        assert align.call_args.args[0] == song.path, "falls back to the song itself"


def _wait(client, job):
    for _ in range(200):
        job = client.get(f"/api/audio/analyze/{job['id']}").json()
        if job["status"] in ("done", "error"):
            break
        time.sleep(0.05)
    return job


def test_song_step_over_http(song):
    with TestClient(app) as client:
        with open(song.path, "rb") as f:
            up = client.post("/api/audio/upload", files={"file": ("s.wav", f, "audio/wav")}).json()
        found = _wait(client, client.post(f"/api/audio/{up['id']}/analyze").json())
        assert found["status"] == "done" and len(found["beats"]) == 120 and found["heard"] == [] and found["highlight"] is not None
        got = _wait(client, client.post(f"/api/audio/{up['id']}/listen", json={"start": 20, "end": 35}).json())
        assert got["status"] == "done" and got["heard"] == [[19, 36]] and len(got["words"]) == 17 and got["warning"] is None
        assert client.post(f"/api/audio/{up['id']}/listen", json={"start": 5, "end": 5}).status_code == 400
        assert client.post("/api/audio/nope/listen", json={"start": 0, "end": 5}).status_code == 404
        assert client.post(f"/api/audio/analyze/{got['id']}/cancel").status_code == 204

        # a crash is a warning, keeps the song usable, and isn't remembered
        with patch.object(analysis, "transcribe_words", side_effect=RuntimeError("out of memory")):
            bad = _wait(client, client.post(f"/api/audio/{up['id']}/listen", json={"start": 40, "end": 50}).json())
        assert bad["status"] == "done" and "type them" in bad["warning"] and bad["heard"] == [[19, 36]]
        again = _wait(client, client.post(f"/api/audio/{up['id']}/listen", json={"start": 40, "end": 50}).json())
        assert again["warning"] is None and again["heard"] == [[19, 36], [39, 51]]


def test_language_and_hearing_have_their_own_lyrics(song):
    first = _listen(song, 20, 35)
    job = analysis.AnalysisJob(id="t")
    analysis.listen(song.path, 20, 30, job, language="es", hearing="best")
    assert song.how == ("es", "large-v3-turbo") and job.song["heard"] == [[19.0, 31.0]]
    assert len(song.separated) == 1, "the voice doesn't need separating again"
    before = len(song.asked)
    again = _listen(song, 20, 35)
    assert again.song["words"] == first.song["words"] and len(song.asked) == before
    analysis.listen(song.path, 20, 35, analysis.AnalysisJob(id="t"), language="en")
    assert len(song.asked) == before, "English is what it heard anyway"


def test_typed_lyrics_use_the_language_that_was_heard(song):
    with patch.object(analysis, "transcribe_words", side_effect=lambda *a, on_language, **k: on_language("fr") or []):
        _listen(song, 20, 30)
    with patch.object(analysis, "align_lyrics", return_value=[]) as align:
        analysis.align_typed(song.path, "bonjour", 20, 30, [], None)
    assert align.call_args.args[5] == "fr"


def test_beats_know_how_hard_they_hit(tmp_path):
    from app.services.audio.beat_detector import detect_beats

    rng = np.random.default_rng(1)
    y = np.zeros(22050 * 12, dtype="float32")
    for i in range(24):  # 120 BPM, every fourth hit much louder
        a = int(i * 0.5 * 22050)
        burst = rng.normal(size=2000) * np.exp(-np.arange(2000) / 300)
        y[a : a + 2000] += (0.9 if i % 4 == 0 else 0.15) * burst[: len(y[a : a + 2000])]
    sf.write(tmp_path / "x.wav", y, 22050)
    beats, bpm = detect_beats(tmp_path / "x.wav")
    assert bpm == pytest.approx(120, rel=0.05)
    loud = [b.strength for b in beats if abs(b.time / 2 - round(b.time / 2)) < 0.05]
    soft = [b.strength for b in beats if abs(b.time / 2 - round(b.time / 2)) > 0.1]
    assert min(loud) > max(soft) and max(loud) <= 1


def test_records_from_before_hits_were_measured_get_them(song):
    record = analysis.song_record(song.path)
    for b in record["beats"]:
        del b["strength"]
    analysis._save(song.path, record)
    assert "strength" in analysis.song_record(song.path)["beats"][0] and song.beats.call_count == 2


def test_missing_and_union():
    assert analysis.missing([[10, 20]], 5, 25) == [(5, 10), (20, 25)]
    assert analysis.missing([[10, 20]], 12, 18) == []
    assert analysis.missing([], 1, 2) == [(1, 2)]
    assert analysis.union([(5, 10), (10, 12), (20, 30)]) == [[5, 12], [20, 30]]


def test_transcription_stays_inside_the_part(tmp_path):
    y = np.zeros(SR * 60, dtype="float32")
    y[SR * 5 : SR * 55] = 0.3
    spans = []

    class Model:
        def transcribe(self, clip, **_):
            spans.append(len(clip) / SR)
            return [], type("I", (), {"language": "en"})

    with patch.object(T.voice, "load_mono", return_value=y), patch.object(T, "_load_whisper", return_value=Model()):
        assert T.transcribe_words("x", "en", start=20, end=30) == []
    assert max(spans) <= 11, "ten seconds asked for, not fifty"


# ── hearing ────────────────────────────────────────────────────────────────


def _level(*parts: tuple[float, float]):
    return np.concatenate([np.full(int(s * 10), v) for s, v in parts])


def test_long_verses_become_short_windows_covering_everything():
    level = _level((5, 0.0), (15.2, 0.3), (0.3, 0.05), (24.5, 0.3), (5, 0.0))
    regions = voice.voiced_regions(level)
    spans = voice.windows(level, regions)
    assert all(b - a <= 12.01 for a, b in spans)
    for a, b in regions:
        t = a
        for x, y in spans:
            if x <= t + 0.01:
                t = max(t, y)
        assert t >= b - 0.01, "no part of the vocal is left out"


def test_silence_and_bleed_are_not_vocals():
    assert voice.voiced_regions(_level((10, 0.0))) == []
    assert voice.voiced_regions(_level((10, 0.002))) == []


def test_gtx_16_cards_avoid_half_precision():
    assert T.compute_type_for("cuda", "NVIDIA GeForce GTX 1650") == "int8_float32"
    assert T.compute_type_for("cuda", "NVIDIA GeForce RTX 3060") == "float16"
    assert T.compute_type_for("cpu") == "int8"


def test_stuck_loops_are_spotted_but_hooks_are_not():
    assert T.looks_stuck(["yeah,"] * 15)
    assert not T.looks_stuck("wait wait wait wait wait".split())
    assert not T.looks_stuck("around the world around the world around the world around the world".split()[:9])


def test_hyphenated_words_are_rejoined():
    got = T.whole_words([T.Word("pistol", 1, 1.2), T.Word("-packing", 1.2, 1.6), T.Word("...", 1.6, 1.7), T.Word("up", 2, 2.1)])
    assert [(w.text, w.start, w.end) for w in got] == [("pistol-packing", 1, 1.6), ("up", 2, 2.1)]


def test_words_the_aligner_cannot_place_get_a_slot():
    seed = [T.Word("in", 1, 1.2), T.Word("24", 1.2, 1.5), T.Word("hours", 1.5, 2), T.Word("7", 2, 2.4)]
    got = T.fill_times([(1.0, 1.2), (None, None), (1.6, 2.0), (None, None)], seed)
    assert got == [(1.0, 1.2), (1.2, 1.6), (1.6, 2.0), (2.0, 2.4)]


# ── typed lyrics ───────────────────────────────────────────────────────────


def test_typed_lyrics_drop_headings_and_blank_lines():
    assert T.lyric_lines("[Verse 1]\n\nHello there\r\n(ooh) yeah\n") == [["Hello", "there"], ["(ooh)", "yeah"]]


def test_typed_lyrics_anchor_on_heard_words_and_fill_the_missing_chunk():
    heard = [T.Word("punch", 30.0, 30.3), T.Word("your", 30.3, 30.5), T.Word("way", 30.5, 30.8)]
    lines = T.lyric_lines("this whole part was missed\nPunch your way")
    got = T.rough_times(lines, 0.0, 40.0, heard, [(20.0, 31.0)])
    assert [w.text for w in got] == "this whole part was missed Punch your way".split()
    assert got[0].start == pytest.approx(20.0, abs=0.01), "starts where the singing starts"
    assert got[5].start == pytest.approx(30.0, abs=0.01)
    assert all(a.end <= b.start + 1e-6 for a, b in zip(got, got[1:]))


def test_typed_lyrics_work_without_an_aligner(tmp_path):
    y = np.zeros(16000 * 10, dtype="float32")
    y[16000 * 2 : 16000 * 8] = 0.3 * np.sin(np.arange(16000 * 6) * 0.1)
    with patch.object(T.voice, "load_mono", return_value=y), patch.object(T, "_aligner", side_effect=ValueError("no model")):
        got = T.align_lyrics("x.wav", "one two three\nfour five", 0.0, 10.0)
    assert [w.text for w in got] == ["one", "two", "three", "four", "five"]
    assert 1.8 <= got[0].start < got[-1].end <= 8.3


def test_align_endpoint(tmp_path):
    client = TestClient(app)
    up = client.post("/api/audio/upload", files={"file": ("s.mp3", b"ID3" + b"\x00" * 5000, "audio/mpeg")}).json()
    with patch.object(analysis, "align_typed", return_value=[T.Word("hey", 1.0, 1.5)]) as call:
        r = client.post(f"/api/audio/{up['id']}/align", json={"text": "hey", "start": 0, "end": 5, "heard": []})
    assert r.status_code == 200 and r.json() == [{"text": "hey", "start": 1.0, "end": 1.5}]
    assert call.call_args.args[1:4] == ("hey", 0.0, 5.0)
    assert client.post(f"/api/audio/{up['id']}/align", json={"text": "x", "start": 5, "end": 5}).status_code == 400


def test_small_graphics_cards_fall_back_to_the_processor(tmp_path):
    import demucs.separate
    import torch

    from app.services.audio.separator import separate_vocals

    tried = []

    def fake(args):
        tried.append(args[1])
        if args[1] == "cuda":
            raise RuntimeError("CUDA out of memory")
        out = tmp_path / "htdemucs" / "s" / "vocals.wav"
        out.parent.mkdir(parents=True)
        out.write_bytes(b"x")

    with (
        patch.object(torch.cuda, "is_available", return_value=True),
        patch.object(torch.cuda, "empty_cache"),
        patch.object(demucs.separate, "main", side_effect=fake),
    ):
        assert separate_vocals("s.mp3", tmp_path).name == "vocals.wav"
    assert tried == ["cuda", "cpu"]


def test_pasted_whole_song_keeps_repeated_hooks_in_their_own_place():
    hook = "punch your way up above my weight class".split()
    verses = [[f"{c}{i}word" for i in range(20)] for c in "abc"]
    sung, at = [], 5.0
    for verse in verses:
        for text in [*verse, *hook]:
            sung.append(T.Word(text, at, at + 0.4))
            at += 0.5
    lines = [[w.text for w in sung[i : i + 7]] for i in range(0, len(sung), 7)]
    region = [(5.0, at)]
    for heard in (
        [w for i, w in enumerate(sung) if i % 3],  # words misheard throughout
        [w for w in sung if not 14 < w.start < 30],  # a missed chunk with a hook in it
        [],
    ):
        got = T.rough_times(lines, 0.0, at + 5, heard, region)
        assert max(abs(a.start - b.start) for a, b in zip(got, sung)) < 2.5


def test_a_model_download_says_how_far_it_is(tmp_path, monkeypatch):
    import time

    import faster_whisper.utils as fw
    from huggingface_hub import constants

    from app.services.audio import transcriber as T

    monkeypatch.setattr(constants, "HF_HUB_CACHE", str(tmp_path))
    blobs = tmp_path / "models--Systran--faster-whisper-small" / "blobs"
    blobs.mkdir(parents=True)
    here = []

    def fake(name, local_files_only=False):
        if local_files_only and not here:
            raise FileNotFoundError
        if not local_files_only:
            (blobs / "x.incomplete").write_bytes(b"0" * 500)
            time.sleep(1.3)
            here.append(name)

    monkeypatch.setattr(fw, "download_model", fake)
    monkeypatch.setitem(T.MODEL_BYTES, "small", 1000)
    seen = []
    T._fetch_model("small", seen.append)
    assert here == ["small"] and seen[-1] == 0.5
    seen.clear()
    T._fetch_model("small", seen.append)
    assert seen == [], "already here"

    def broken(name, local_files_only=False):
        raise OSError("offline")

    monkeypatch.setattr(fw, "download_model", broken)
    with pytest.raises(RuntimeError, match="internet"):
        T._fetch_model("small", seen.append)
