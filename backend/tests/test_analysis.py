"""Regression test for the audio analysis job runner.

Guards against the ``'bool' object is not callable`` bug where the ``_run``
parameter ``separate_vocals`` shadowed the imported ``separate_vocals``
function, so with separation enabled the job tried to call the boolean
``True(...)`` and failed immediately after upload.
"""

from __future__ import annotations

import asyncio
from unittest.mock import patch

from app.services.audio import analysis


def test_analysis_runs_with_and_without_separation() -> None:
    async def run_case(separate: bool) -> tuple[int, int]:
        analysis._JOBS["job1"] = analysis.AnalysisJob(id="job1")
        with (
            patch.object(
                analysis, "separate_vocals", return_value="/tmp/vocals.wav"
            ) as sep,
            patch.object(analysis, "transcribe_words", return_value=[]) as tr,
            patch.object(analysis, "detect_beats", return_value=([], 120.0)) as bt,
            patch.object(analysis, "ffprobe_duration", return_value=10.0),
        ):
            await analysis._run("job1", "/tmp/song.mp3", separate, None)
            return sep.call_count, tr.call_count

    sep_on, tr_on = asyncio.run(run_case(True))
    sep_off, tr_off = asyncio.run(run_case(False))

    assert sep_on == 1  # separation ran (no bool-call crash)
    assert tr_on == 1
    assert sep_off == 0
    assert tr_off == 1
