"""End-to-end render through the full HTTP API + DB + FFmpeg engine.

Skipped when ffmpeg is not on PATH. Exercises: footage/audio upload ->
generate -> render job (background task) -> status poll -> download.
"""

from __future__ import annotations

import shutil
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import library

pytestmark = pytest.mark.skipif(
    shutil.which("ffmpeg") is None, reason="ffmpeg not on PATH"
)


def _make_clip(path, color: str, freq: int) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c={color}:s=640x360:d=3:r=30",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={freq}:duration=3",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(path),
        ],
        check=True,
        capture_output=True,
    )


def _make_audio(path) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=6",
            "-c:a",
            "libmp3lame",
            str(path),
        ],
        check=True,
        capture_output=True,
    )


def test_render_end_to_end(tmp_path) -> None:
    clip_a = tmp_path / "a.mp4"
    clip_b = tmp_path / "b.mp4"
    song = tmp_path / "song.mp3"
    _make_clip(clip_a, "red", 440)
    _make_clip(clip_b, "blue", 660)
    _make_audio(song)

    footage_ids: list[str] = []
    for path in (clip_a, clip_b):
        asset = library.save_upload(
            library.FOOTAGE_KIND, path.name, path.read_bytes(), "video/mp4"
        )
        footage_ids.append(asset.id)
    audio_asset = library.save_upload(
        library.AUDIO_KIND, song.name, song.read_bytes(), "audio/mpeg"
    )

    with TestClient(app) as client:
        request = {
            "template": "beat_cut",
            "params": {
                "audio_id": audio_asset.id,
                "target_duration": 6.0,
                "audio_start": 0.0,
                "footage_ids": footage_ids,
                "words": [
                    {"text": f"w{i}", "start": float(i), "end": float(i) + 0.8}
                    for i in range(6)
                ],
                "beats": [0.0, 1.5, 3.0, 4.5],
                "bpm": 120,
                "transition": "dissolve",
                "transition_duration": 0.5,
            },
        }
        generated = client.post("/api/timeline/generate", json=request)
        assert generated.status_code == 200, generated.text
        timeline = generated.json()
        assert timeline["scenes"][0]["videoTracks"][0]["clips"]

        created = client.post(
            "/api/timeline/render", json={"timeline": timeline, "outputName": "e2e"}
        )
        assert created.status_code == 200, created.text
        job_id = created.json()["id"]

        status = None
        for _ in range(120):
            poll = client.get(f"/api/render/{job_id}")
            assert poll.status_code == 200
            status = poll.json()["status"]
            if status in ("done", "error"):
                break
            time.sleep(0.5)
        assert status == "done", poll.text

        download = client.get(f"/api/render/{job_id}/download")
        assert download.status_code == 200
        assert download.headers["content-type"].startswith("video/")
        assert len(download.content) > 100_000
