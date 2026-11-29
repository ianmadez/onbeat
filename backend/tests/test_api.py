"""End-to-end API smoke tests (FastAPI TestClient)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.models.sample import sample_timeline


def test_health() -> None:
    with TestClient(app) as client:
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


def test_templates() -> None:
    with TestClient(app) as client:
        response = client.get("/api/timeline/templates")
        assert response.status_code == 200
        names = {template["name"] for template in response.json()}
        assert {"hard_cut", "beat_cut"} <= names


def test_generate_and_validate() -> None:
    with TestClient(app) as client:
        request = {
            "template": "hard_cut",
            "params": {
                "target_duration": 10.0,
                "audio_start": 0.0,
                "words": [
                    {"text": "hello", "start": 0.0, "end": 0.5},
                    {"text": "world", "start": 0.5, "end": 1.0},
                ],
                "beats": [0.0, 2.0, 4.0, 6.0, 8.0, 10.0],
            },
        }
        generated = client.post("/api/timeline/generate", json=request)
        assert generated.status_code == 200, generated.text
        timeline = generated.json()
        assert timeline["scenes"]
        assert timeline["scenes"][0]["videoTracks"]

        validated = client.post("/api/timeline/validate", json={"timeline": timeline})
        assert validated.status_code == 200
        assert "issues" in validated.json()


def test_unknown_template() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/timeline/generate",
            json={"template": "does-not-exist", "params": {}},
        )
        assert response.status_code == 404


def test_render_job_lifecycle() -> None:
    with TestClient(app) as client:
        timeline = sample_timeline().model_dump(mode="json")
        created = client.post("/api/timeline/render", json={"timeline": timeline})
        assert created.status_code == 200, created.text
        job = created.json()
        assert job["id"]
        assert job["status"] in {"queued", "running", "done", "error"}

        fetched = client.get(f"/api/render/{job['id']}")
        assert fetched.status_code == 200
        assert fetched.json()["id"] == job["id"]

        missing = client.get("/api/render/does-not-exist")
        assert missing.status_code == 404


def test_audio_file_streams_with_range(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    up = client.post("/api/audio/upload", files={"file": ("s.mp3", b"ID3" + b"\x00" * 5000, "audio/mpeg")})
    assert up.status_code == 200, up.text
    aid = up.json()["id"]
    full = client.get(f"/api/audio/{aid}/file")
    assert full.status_code == 200 and len(full.content) == 5003
    part = client.get(f"/api/audio/{aid}/file", headers={"Range": "bytes=0-99"})
    assert part.status_code == 206 and len(part.content) == 100
    assert client.get("/api/audio/nope/file").status_code == 404
