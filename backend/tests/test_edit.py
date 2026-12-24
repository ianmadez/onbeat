"""Which moments get used, where the cuts land, and projects."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api import timeline as api
from app.main import app
from app.services.audio.beat_detector import Beat
from app.services.audio.transcriber import Word
from app.services.footage import scan
from app.templates.base import EDGE, TEMPLATES, ClipAsset, TemplateContext, cut_slots, footage_track, source_moment


def beats(strengths, step=0.5):
    return [Beat(i, i * step, 60 / step, strength=s) for i, s in enumerate(strengths)]


# ── cuts ───────────────────────────────────────────────────────────────────


def test_automatic_cuts_move_to_the_hardest_hits():
    # snares on 2, 5, 9, 12... : never exactly "every two beats"
    hard = {3, 5, 8, 10, 13, 15, 18}
    grid = beats([1.0 if i in hard else 0.1 for i in range(20)])
    cuts = [round(end / 0.5) for _, end in cut_slots(grid, 10.0)[:-1]]
    assert set(cuts) >= hard - {18, 3} and len([c for c in cuts if c in hard]) >= len(cuts) * 0.7
    lengths = [b - a for a, b in cut_slots(grid, 10.0)]
    assert max(lengths) <= 2.0 and min(lengths) >= 0.3


def test_cuts_without_hits_are_as_before():
    grid = beats([0.0] * 20)
    assert [end for _, end in cut_slots(grid, 10.0)] == [float(i) for i in range(1, 11)]
    assert cut_slots(beats([1.0, 0.1] * 10), 10.0, "every_beat") == cut_slots(beats([0.0] * 20), 10.0, "every_beat")


def _track(**kw):
    params = {"transition": "mix", **kw.pop("params", {})}
    ctx = TemplateContext(footage_clips=[ClipAsset("a", "a.mp4", 60.0, **kw)], target_duration=10.0, params=params)
    ctx.beat_grid = beats([1.0, 0.1, 0.5, 0.1] * 5)
    return footage_track(ctx)


def test_big_transitions_land_on_the_hard_hits():
    clips = _track().clips
    strength = {round(b.time, 4): b.strength for b in beats([1.0, 0.1, 0.5, 0.1] * 5)}
    moved = [strength[c.end] for c in clips[:-1] if c.transition]
    plain = [strength[c.end] for c in clips[:-1] if not c.transition]
    assert moved and plain and min(moved) >= max(plain)


# ── moments ────────────────────────────────────────────────────────────────


def test_shots_stay_inside_the_favourite_moments():
    marks = ((5.0, 9.0), (40.0, 44.0))
    clips = _track(spans=marks).clips
    for c in clips:
        length = c.end - c.start
        assert any(a - 0.01 <= c.source_in and c.source_in + length <= b + 0.01 for a, b in marks), c
    assert {c.source_in < 20 for c in clips} == {True, False}, "uses both"


def test_a_moment_shorter_than_the_shot_is_centred():
    asset = ClipAsset("a", "a", 30.0, spans=((10.0, 10.5),))
    assert source_moment(asset, 2.0, 0.4) == pytest.approx(9.25)
    assert source_moment(ClipAsset("a", "a", 30.0, spans=((29.8, 30.0),)), 2.0, 0.4) <= 30 - 2 - EDGE
    assert source_moment(ClipAsset("a", "a", 1.0), 2.0, 0.4) == 0.0


def test_shuffle_changes_every_shot_but_not_the_cuts():
    first, again, other = _track(), _track(), _track(params={"shuffle": 1})
    assert first == again
    assert [c.end for c in first.clips] == [c.end for c in other.clips]
    assert all(abs(a.source_in - b.source_in) > 0.5 for a, b in zip(first.clips, other.clips))
    assert all(0 <= c.source_in <= 60 for n in range(12) for c in _track(params={"shuffle": n}).clips)


def test_black_and_blurred_stretches_are_left_out():
    found = [(float(t), 2.0 if 10 <= t < 20 else 90.0, 0.3 if 30 <= t < 35 else 8.0) for t in range(60)]
    spans = scan.good_spans(found, 60.0)
    assert spans == [(0.0, 9.0), (20.0, 29.0), (35.0, 60.0)]
    assert scan.good_spans([(float(t), 90.0, 8.0) for t in range(60)], 60.0) == []
    assert scan.good_spans([(float(t), 3.0, 8.0) for t in range(60)], 60.0) == [], "a dark film is a choice"


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_scan_reads_a_real_file(tmp_path):
    clip = tmp_path / "x.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=4", "-f", "lavfi", "-i", "color=black:s=320x180:r=24:d=4",
        "-filter_complex", "[0][1][0]concat=n=3", "-g", "12", "-pix_fmt", "yuv420p", str(clip),
    ], check=True)  # fmt: skip
    spans = scan.usable_spans("scan-test", clip, 12.0)
    assert len(spans) == 2 and spans[0][1] <= 4.1 and spans[1][0] >= 7.9
    clip.unlink()
    assert scan.usable_spans("scan-test", clip, 12.0) == spans, "remembered"
    assert scan.usable_spans("scan-gone", clip, 12.0) == [], "a file that can't be read is used whole"


# ── words with their own settings, in every cut style ──────────────────────


@pytest.mark.parametrize("name", sorted(TEMPLATES))
def test_big_words_fonts_colours_and_shape_reach_the_timeline(name):
    words = [{"text": t, "start": i * 0.4, "end": i * 0.4 + 0.3} for i, t in enumerate("one two three four".split())]
    words[2] |= {"big": True, "font": "Anton"}
    tl = api._generate(TEMPLATES[name], {
        "words": words, "beats": [{"time": i * 0.5, "strength": 0.5} for i in range(8)], "target_duration": 4,
        "format": "16:9", "palette": ["#112233", "nonsense", ""],
    })  # fmt: skip
    got = [w for line in tl.scenes[0].lyric_tracks[0].lines for w in line.words]
    assert [w.big for w in got] == [False, False, True, False] and got[2].font_family == "Anton"
    assert (tl.width, tl.height) == (1920, 1080)
    assert tl.scenes[0].lyric_tracks[0].style.palette == ["#112233", "", ""]


def test_look_preview_starts_where_the_words_are():
    words = [Word("a", 10, 10.2), *[Word("b", 15 + i * 0.3, 15.2 + i * 0.3) for i in range(8)]]
    at = api.look_window(words, 8.0, 15.0)
    assert at == pytest.approx(14.9)
    assert api.look_window([], 8.0, 15.0) == 8.0
    assert api.look_window([Word("z", 22.5, 22.9)], 8.0, 15.0) == 20.0, "stays inside the part"


# ── projects ───────────────────────────────────────────────────────────────


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def test_projects_save_list_open_and_delete(client):
    song = client.post("/api/audio/upload", files={"file": ("My Song.mp3", b"ID3" + b"0" * 100)}).json()
    data = {"audioId": song["id"], "step": 4, "selected": ["gone"], "words": [{"text": "hé", "start": 1, "end": 2}]}
    pid = "11111111-2222-3333-4444-555555555555"
    assert client.put(f"/api/projects/{pid}", json={"name": "My Song", "data": data}).status_code == 200
    listed = [p for p in client.get("/api/projects").json() if p["id"] == pid]
    assert listed and listed[0]["name"] == "My Song" and listed[0]["step"] == 4 and "data" not in listed[0]
    got = client.get(f"/api/projects/{pid}").json()["data"]
    assert got["words"] == data["words"] and got["song"]["filename"] == "My Song.mp3"
    assert got["selected"] == [], "clips that were deleted are dropped"

    Path(song["path"]).unlink()
    assert pid not in [p["id"] for p in client.get("/api/projects").json()]
    assert client.get(f"/api/projects/{pid}").status_code == 410
    assert client.delete(f"/api/projects/{pid}").status_code == 204
    assert client.get(f"/api/projects/{pid}").status_code == 404


def test_project_ids_cannot_leave_the_folder(client):
    for bad in ("..%2F..%2Fonbeat", "a.b.c.d.e", "short"):
        assert client.put(f"/api/projects/{bad}", json={"data": {}}).status_code in (404, 405)
    assert client.put("/api/projects/12345678-aaaa", json={"data": {"x": "y" * 5_100_000}}).status_code == 413


def test_hearing_info_without_a_graphics_card(client, monkeypatch):
    def none(*_a, **_k):
        raise OSError

    monkeypatch.setattr("app.api.audio.media.run", none)
    assert client.get("/api/audio/hearing").json() == {"gpu": None, "memoryGb": 0.0, "recommended": "standard"}
