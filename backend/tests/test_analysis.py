"""Regression test for the audio analysis job runner.

Guards against the ``'bool' object is not callable`` bug where the ``_run``
parameter ``separate_vocals`` shadowed the imported ``separate_vocals``
function, so with separation enabled the job tried to call the boolean
``True(...)`` and failed immediately after upload.
"""

from __future__ import annotations

import asyncio
from unittest.mock import patch

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.audio import analysis, voice
from app.services.audio import transcriber as T
from app.services.audio.beat_detector import Beat


def test_analysis_runs_with_and_without_separation(tmp_path) -> None:
    async def run_case(separate: bool) -> tuple[int, int]:
        analysis._JOBS["job1"] = analysis.AnalysisJob(id="job1")
        with (
            patch.object(
                analysis, "separate_vocals", return_value="/tmp/vocals.wav"
            ) as sep,
            patch.object(analysis, "transcribe_words", return_value=[]) as tr,
            patch.object(analysis, "_keep_vocals"),
            patch.object(analysis, "_voiced", return_value=[[1.0, 4.0]]),
            patch.object(analysis, "vocals_path", return_value=tmp_path / "v.flac"),
            patch.object(analysis, "detect_beats", return_value=([], 120.0)) as bt,
            patch.object(analysis, "ffprobe_duration", return_value=10.0),
            patch.object(
                analysis, "_cache_path", return_value=tmp_path / f"{separate}.json"
            ),
        ):
            await analysis._run("job1", "/tmp/song.mp3", separate, None)
            return sep.call_count, tr.call_count

    sep_on, tr_on = asyncio.run(run_case(True))
    sep_off, tr_off = asyncio.run(run_case(False))

    assert sep_on == 1  # separation ran (no bool-call crash)
    assert tr_on == 1
    assert sep_off == 0
    assert tr_off == 1


def test_analysis_cache_hit_skips_models(tmp_path) -> None:
    cache = tmp_path / "hit.json"

    async def run() -> int:
        analysis._JOBS["job2"] = analysis.AnalysisJob(id="job2")
        with (
            patch.object(analysis, "separate_vocals", return_value="/tmp/v.wav"),
            patch.object(analysis, "transcribe_words", return_value=[]) as tr,
            patch.object(analysis, "_keep_vocals"),
            patch.object(analysis, "_voiced", return_value=[[1.0, 4.0]]),
            patch.object(analysis, "vocals_path", return_value=tmp_path / "v.flac"),
            patch.object(analysis, "detect_beats", return_value=([], 120.0)),
            patch.object(analysis, "ffprobe_duration", return_value=10.0),
            patch.object(analysis, "_cache_path", return_value=cache),
        ):
            await analysis._run("job2", "/tmp/song.mp3", True, None)
            return tr.call_count

    assert asyncio.run(run()) == 1
    assert asyncio.run(run()) == 0  # second run served from cache
    assert analysis._JOBS["job2"].status == "done"


def test_lyrics_failing_keeps_the_song_usable(tmp_path) -> None:
    """Beats arrive first; a transcription crash becomes a warning, isn't cached."""
    cache = tmp_path / "x.json"

    async def run():
        job = analysis._JOBS["job3"] = analysis.AnalysisJob(id="job3")
        with (
            patch.object(analysis, "separate_vocals", side_effect=RuntimeError("out of memory")),
            patch.object(analysis, "detect_beats", return_value=([Beat(0, 0.5, 120.0)], 120.0)),
            patch.object(analysis, "ffprobe_duration", return_value=10.0),
            patch.object(analysis, "_cache_path", return_value=cache),
        ):
            await analysis._run("job3", "/tmp/song.mp3", True, None)
        return job

    job = asyncio.run(run())
    assert job.status == "done" and job.beats and job.duration == 10.0
    assert "type them" in job.warning and not cache.exists()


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
