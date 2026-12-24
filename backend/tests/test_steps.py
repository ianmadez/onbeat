"""The wizard's steps over HTTP, the way the app uses them."""

from __future__ import annotations

import asyncio
import shutil
import sqlite3
import subprocess
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.services import library, media
from app.services.footage import downloader

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    d = tmp_path_factory.mktemp("in")

    def make(name, *args):
        subprocess.run(["ffmpeg", "-v", "error", "-y", *args, str(d / name)], check=True)
        return d / name

    return {
        "video": make("one long video.mp4", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=12", "-pix_fmt", "yuv420p"),
        "tiny": make("tiny.mp4", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=0.5", "-pix_fmt", "yuv420p"),
        "song": make("it's my song.mp3", "-f", "lavfi", "-i", "sine=f=300:d=8"),
    }


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def _upload(client, kind: str, path: Path):
    with path.open("rb") as f:
        return client.post(f"/api/{kind}/upload", files={"file": (path.name, f)})


def _render(client, song, clips, quality="preview", **params):
    body = {
        "audio_id": song, "footage_ids": clips, "target_duration": 4, "audio_start": 1,
        "words": [{"text": "HELLO", "start": 1.5, "end": 3}], "beats": [i * 0.5 for i in range(16)], "bpm": 120, **params,
    }  # fmt: skip
    r = client.post("/api/timeline/generate", json={"template": "beat_cut", "params": body})
    assert r.status_code == 200, r.text
    job = client.post("/api/timeline/render", json={"timeline": r.json(), "quality": quality}).json()
    for _ in range(300):
        job = client.get(f"/api/render/{job['id']}").json()
        if job["status"] in ("done", "error"):
            return r.json(), job
        time.sleep(0.2)
    raise AssertionError("render never finished")


def test_uploaded_footage_shows_up_with_a_picture(client, files):
    asset = _upload(client, "footage", files["video"]).json()
    assert asset["id"] in [a["id"] for a in client.get("/api/footage").json()]
    thumb = client.get(f"/api/footage/{asset['id']}/thumb")
    assert thumb.status_code == 200 and thumb.content[:2] == b"\xff\xd8"
    assert client.get(f"/api/footage/{asset['id']}/file", headers={"range": "bytes=0-9"}).status_code == 206
    assert client.delete(f"/api/footage/{asset['id']}").status_code in (200, 204)
    assert asset["id"] not in [a["id"] for a in client.get("/api/footage").json()]
    assert not library.thumb_path(asset["id"]).exists()


def test_files_that_are_not_video_are_refused_and_removed(client, files):
    folder = get_settings().footage_upload_dir
    before = set(folder.glob("*"))
    r = _upload(client, "footage", files["song"].rename(files["song"].with_suffix(".mp4")))
    files["song"].with_suffix(".mp4").rename(files["song"])
    assert r.status_code == 415 and "video" in r.json()["detail"]
    assert set(folder.glob("*")) == before


def test_missing_files_are_skipped_not_deleted(client, files):
    asset = library.load_asset("footage", _upload(client, "footage", files["video"]).json()["id"])
    away = Path(asset.path).rename(Path(asset.path).with_suffix(".away"))
    assert asset.id not in [a["id"] for a in client.get("/api/footage").json()]
    away.rename(asset.path)
    assert asset.id in [a["id"] for a in client.get("/api/footage").json()]


def test_song_to_video_with_lyrics_you_can_see(client, files, tmp_path):
    from PIL import Image, ImageChops

    song = _upload(client, "audio", files["song"]).json()["id"]
    clip = _upload(client, "footage", files["video"]).json()["id"]
    frames = []
    for i, words in enumerate(([{"text": "HELLO", "start": 1.5, "end": 3}], [])):
        timeline, job = _render(client, song, [clip], words=words)
        assert job["status"] == "done", job["error"]
        assert len(timeline["scenes"][0]["videoTracks"][0]["clips"]) >= 3, "one video becomes several shots"
        video = client.get(f"/api/render/{job['id']}/video")
        assert video.headers["content-disposition"].startswith("inline")
        assert client.get(f"/api/render/{job['id']}/download").headers["content-disposition"].startswith("attachment")
        out = tmp_path / f"{i}.mp4"
        out.write_bytes(video.content)
        info = media.probe_video(out)
        assert (info.width, info.height) == (540, 960) and info.duration == pytest.approx(4, abs=0.04) and media.has_audio(out)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1", "-i", str(out), "-frames:v", "1", str(tmp_path / f"{i}.png")], check=True)
        frames.append(Image.open(tmp_path / f"{i}.png").convert("L"))
    box = ImageChops.difference(*frames).point(lambda v: 255 if v > 60 else 0).getbbox()
    assert box and box[2] - box[0] > 100, "the word is drawn on the footage"
    assert not list(get_settings().temp_dir.glob("render-*")), "no work folders left behind"


def test_clip_shorter_than_a_shot_still_makes_a_whole_video(client, files):
    song = _upload(client, "audio", files["song"]).json()["id"]
    clip = _upload(client, "footage", files["tiny"]).json()["id"]
    _, job = _render(client, song, [clip])
    assert job["status"] == "done", job["error"]


def test_damaged_footage_is_named_in_the_error(client, files):
    song = _upload(client, "audio", files["song"]).json()["id"]
    clip = _upload(client, "footage", files["video"]).json()["id"]
    Path(library.load_asset("footage", clip).path).write_bytes(b"broken")
    _, job = _render(client, song, [clip])
    assert job["status"] == "error" and "can't be read" in job["error"]


def test_jobs_cut_off_by_closing_the_app_are_not_running_forever(client):
    from app.core.database import init_db

    db = get_settings().database_path if hasattr(get_settings(), "database_path") else None
    if db is None:
        db = next(Path(get_settings().storage_dir).rglob("*.db"))
    with sqlite3.connect(db) as con:
        columns = {row[1] for row in con.execute("PRAGMA table_info(renders)")}
        values = {"id": "stuck", "project_id": "p", "status": "running", "progress": 0.4, "created_at": "2026", "updated_at": "2026"}
        values = {k: v for k, v in values.items() if k in columns}
        con.execute(f"INSERT INTO renders ({','.join(values)}) VALUES ({','.join('?' * len(values))})", list(values.values()))
    con.close()
    asyncio.run(init_db())
    assert client.get("/api/render/stuck").json()["status"] == "error"


@pytest.mark.parametrize(
    ("raw", "say"),
    [
        ("ERROR: [youtube] x: Private video. Sign in", "private"),
        ("ERROR: Sign in to confirm you’re not a bot", "upload the clip"),
        ("ERROR: [youtube] x: Video unavailable", "isn't available"),
        ("<urlopen error [Errno 11001] getaddrinfo failed>", "internet"),
        ("something new", "Update Onbeat"),
    ],
)
def test_youtube_problems_say_what_to_do(raw, say):
    assert say in downloader._friendly(raw)


def test_failed_downloads_leave_nothing_behind(monkeypatch):
    folder = get_settings().footage_upload_dir
    before = set(folder.glob("*"))

    class Broken:
        def __init__(self, options):
            self.out = options["outtmpl"]

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def extract_info(self, _url, download):  # noqa: ARG002
            Path(self.out.replace("%(ext)s", "mp4.part")).write_bytes(b"half")
            raise RuntimeError("connection reset")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", Broken)
    with pytest.raises(downloader.DownloadError, match="internet"):
        downloader.download_youtube_video("https://youtu.be/abc")
    assert set(folder.glob("*")) == before


def test_finished_videos_are_listed_watched_and_deleted(client, files):
    song = _upload(client, "audio", files["song"]).json()["id"]
    clip = _upload(client, "footage", files["video"]).json()["id"]
    _, preview = _render(client, song, [clip])
    _, final = _render(client, song, [clip], quality="final")
    assert final["status"] == "done", final["error"]

    listed = client.get("/api/render").json()
    ids = [v["id"] for v in listed]
    assert ids[0] == final["id"] and preview["id"] not in ids, "newest first, previews left out"
    video = listed[0]
    assert video["title"] == "it's my song" and video["lyrics"] == "HELLO"
    assert video["duration"] == pytest.approx(4, abs=0.1) and video["size"] > 1000

    assert client.get(f"/api/render/{video['id']}/thumb").content[:2] == b"\xff\xd8"
    assert client.get(f"/api/render/{video['id']}/video", headers={"Range": "bytes=0-9"}).status_code == 206
    assert "it%27s%20my%20song" in client.get(f"/api/render/{video['id']}/download").headers["content-disposition"]

    assert client.delete(f"/api/render/{preview['id']}").status_code == 404
    assert client.delete(f"/api/render/{video['id']}").status_code == 204
    assert not Path(final["outputPath"]).exists()
    assert video["id"] not in [v["id"] for v in client.get("/api/render").json()]
    assert client.get(f"/api/render/{video['id']}/video").status_code == 404


def test_a_video_deleted_by_hand_drops_off_the_list(client, files):
    song = _upload(client, "audio", files["song"]).json()["id"]
    clip = _upload(client, "footage", files["video"]).json()["id"]
    _, final = _render(client, song, [clip], quality="final")
    Path(final["outputPath"]).unlink()
    assert final["id"] not in [v["id"] for v in client.get("/api/render").json()]


@pytest.mark.parametrize(("shape", "size"), [("1:1", (1080, 1080)), ("16:9", (1920, 1080))])
def test_square_and_wide_videos_and_their_cover(client, files, shape, size):
    song = _upload(client, "audio", files["song"]).json()["id"]
    clip = _upload(client, "footage", files["video"]).json()["id"]
    _, job = _render(client, song, [clip], quality="final", format=shape)
    assert job["status"] == "done", job["error"]
    info = media.probe_video(job["outputPath"])
    assert (info.width, info.height) == size
    listed = next(v for v in client.get("/api/render").json() if v["id"] == job["id"])
    assert (listed["width"], listed["height"]) == size
    r = client.get(f"/api/render/{job['id']}/cover", params={"at": 99})
    assert r.status_code == 200 and r.content[:2] == b"\xff\xd8" and "cover.jpg" in r.headers["content-disposition"]


def test_look_previews_are_real_and_remembered(client, files):
    clip = _upload(client, "footage", files["video"]).json()["id"]
    params = {
        "footage_ids": [clip], "audio_start": 1, "target_duration": 8, "lyric_preset": "hero-word",
        "words": [{"text": "HELLO", "start": 4, "end": 5}], "beats": [i * 0.5 for i in range(20)], "bpm": 120,
    }  # fmt: skip
    first = client.post("/api/timeline/look", json={"template": "beat_cut", "params": params})
    assert first.status_code == 200, first.text
    url = f"/api/timeline/look/{first.json()['id']}"
    assert client.get(url).content[4:8] == b"ftyp"
    path = next((get_settings().cache_dir / "looks").glob(f"{first.json()['id']}.mp4"))
    made = path.stat().st_mtime_ns
    assert media.probe_video(path).width == 270 and media.duration(path) == pytest.approx(3, abs=0.1)
    assert client.post("/api/timeline/look", json={"template": "beat_cut", "params": params}).json() == first.json()
    assert path.stat().st_mtime_ns == made
    other = client.post("/api/timeline/look", json={"template": "beat_cut", "params": {**params, "palette": ["#FF0000", "", ""]}}).json()
    assert other != first.json()
    assert client.get("/api/timeline/look/..%2Fx").status_code == 404


def test_clips_with_different_colour_tags_join_up(client, files, tmp_path):
    """A phone clip next to a YouTube clip: one has colour tags, one doesn't."""
    song = _upload(client, "audio", files["song"]).json()["id"]
    ids = [_upload(client, "footage", files["video"]).json()["id"]]
    for name, tags in {
        "hd.mp4": "range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709",
        "phone.mp4": "range=pc:colorspace=smpte170m:color_primaries=smpte170m:color_trc=smpte170m",
    }.items():
        path = tmp_path / name
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=6",
            "-vf", f"format=yuv420p,setparams={tags}", str(path),
        ], check=True)  # fmt: skip
        ids.append(_upload(client, "footage", path).json()["id"])
    for transition in ("none", "mix"):
        _, job = _render(client, song, ids, transition=transition)
        assert job["status"] == "done", job["error"]
