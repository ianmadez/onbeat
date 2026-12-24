"""Working with the desktop app while the audio AI is still installing."""

from __future__ import annotations

import json
import threading
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import setup
from app.services.audio import analysis, transcriber


@pytest.fixture()
def file(tmp_path, monkeypatch):
    path = tmp_path / "setup.json"
    monkeypatch.setenv("ONBEAT_SETUP", str(path))
    return path


def test_without_the_desktop_app_everything_is_ready(monkeypatch):
    monkeypatch.delenv("ONBEAT_SETUP", raising=False)
    with TestClient(app) as client:
        assert client.get("/api/setup").json() == {"ready": True, "text": "", "progress": None, "update": None, "busy": False}


def test_listening_waits_for_the_audio_ai(file):
    assert not setup.status()["ready"], "no file yet"
    file.write_text(json.dumps({"ready": False, "text": "Downloading", "progress": 0.4, "update": None}))
    seen = []

    def finish():
        time.sleep(0.5)
        file.write_text(json.dumps({"ready": True, "text": "", "progress": None, "update": "9.0.0"}))

    threading.Thread(target=finish).start()
    setup.wait_for_ai(seen.append)
    assert seen and set(seen) == {0.4}
    with TestClient(app) as client:
        assert client.get("/api/setup").json()["update"] == "9.0.0"


def test_waiting_can_be_cancelled(file):
    job = analysis.AnalysisJob(id="x")
    job.cancelled = True
    with pytest.raises(analysis.Cancelled):
        analysis.listen("song.mp3", 0, 10, job)
    assert job.stage == "setup"


def test_models_are_let_go_when_idle(monkeypatch):
    calls = []
    monkeypatch.setattr(analysis, "IDLE", 0.05)
    monkeypatch.setattr(analysis, "release_models", lambda: calls.append(1))
    analysis._rest()
    analysis._rest()  # used again: one countdown, not two
    time.sleep(0.3)
    assert calls == [1]
    with analysis._LISTENING:
        analysis._let_go()
    assert calls == [1], "never while they're in use"
    transcriber.release_models()  # nothing loaded: nothing to do


def test_no_library_reports_usage():
    import subprocess
    import sys

    code = (
        "import app; from huggingface_hub import constants; from pathlib import Path; import importlib.util as u, os;"
        "assert constants.HF_HUB_DISABLE_TELEMETRY; assert os.environ['PYANNOTE_METRICS_ENABLED'] == 'false';"
        "p = Path(u.find_spec('pyannote.audio').origin).parent / 'telemetry' / 'metrics.py';"
        "assert 'PYANNOTE_METRICS_ENABLED' in p.read_text(encoding='utf-8'), 'the switch has moved'"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
