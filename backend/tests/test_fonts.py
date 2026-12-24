"""Font library: install (network mocked), upload, serving, render fontsdir."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import fonts
from app.templates.base import get_available_fonts

BUNDLED_TTF = next(fonts.bundled_dir().glob("*.ttf"))


@pytest.fixture()
def font_roots(tmp_path, monkeypatch):
    roots = {"bundled": fonts.bundled_dir(), "online": tmp_path / "online", "user": tmp_path / "user"}
    monkeypatch.setattr(fonts, "roots", lambda: roots)
    return roots


def test_install_downloads_and_registers(font_roots, monkeypatch):
    data = BUNDLED_TTF.read_bytes()
    monkeypatch.setattr(fonts, "catalog", lambda refresh=False: [{"id": "demo", "family": "Demo", "weights": [400]}])
    calls = []
    monkeypatch.setattr(fonts, "_fetch", lambda url, timeout=20.0: calls.append(url) or data)
    font = fonts.install("demo")
    assert font.source == "online" and font.url.startswith("/api/fonts/file/online/demo/")
    assert (font_roots["online"] / "demo" / "demo-400.ttf").exists()
    fonts.install("demo")
    assert len(calls) == 1  # cached, no second download
    assert font.family in get_available_fonts()


def test_install_rejects_bad_id_and_non_font(font_roots, monkeypatch):
    with pytest.raises(fonts.FontError):
        fonts.install("../etc")
    monkeypatch.setattr(fonts, "catalog", lambda refresh=False: [])
    monkeypatch.setattr(fonts, "_fetch", lambda url, timeout=20.0: b"<html>nope</html>")
    with pytest.raises(fonts.FontError):
        fonts.install("demo")


def test_user_upload_and_serving(font_roots):
    client = TestClient(app)
    r = client.post("/api/fonts/upload", files={"file": ("My Font.ttf", BUNDLED_TTF.read_bytes())})
    assert r.status_code == 200, r.text
    url = r.json()["url"]
    got = client.get(url)
    assert got.status_code == 200 and got.content[:4] == BUNDLED_TTF.read_bytes()[:4]
    assert client.get("/api/fonts/file/user/../../secret.ttf").status_code == 404
    bad = client.post("/api/fonts/upload", files={"file": ("x.ttf", b"not a font")})
    assert bad.status_code == 400


def test_installed_lists_bundled_with_urls(font_roots):
    items = TestClient(app).get("/api/fonts").json()
    assert any(i["source"] == "bundled" and i["url"].startswith("/api/fonts/file/bundled/") for i in items)


def _rename(src: Path, out: Path, names: dict[int, str]) -> Path:
    from fontTools.ttLib import TTFont

    with TTFont(src) as font:
        font["name"].names = []
        for name_id, text in names.items():
            font["name"].setName(text, name_id, 3, 1, 0x409)
        out.parent.mkdir(parents=True, exist_ok=True)
        font.save(out)
    return out


def ink(tmp_path, family, text="HAMBURG", bold=0) -> tuple[bytes, int]:
    """Draw ``text`` with libass; returns the picture and the ink's width."""
    from PIL import Image

    from app.models.timeline import LyricStyle
    from app.services.compiler.ass_generator import _HEADER, style_line

    names = fonts.fonts_for_render([family], tmp_path / "fonts")
    style = LyricStyle(font_family=family, font_size=150, outline=0)
    body = _HEADER.format(width=1080, height=400, style_line=style_line(style, names[family]))
    body += f"Dialogue: 0,0:00:00.00,0:00:02.00,Default,,0,0,0,,{{\\an5\\pos(540,200)\\b{bold}}}{text}"
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "t.ass").write_text(body, encoding="utf-8")
    proc = subprocess.run(
        ["ffmpeg", "-v", "info", "-y", "-f", "lavfi", "-i", "color=c=black:s=1080x400:d=1",
         "-vf", "subtitles=t.ass:fontsdir=fonts", "-frames:v", "1", "t.png"],
        cwd=tmp_path, capture_output=True, text=True,
    )  # fmt: skip
    assert proc.returncode == 0, proc.stderr
    picked = re.findall(r"fontselect: \((.*?), .*?\) -> (\S+),", proc.stderr)
    assert picked and all(got.startswith(want) for want, got in picked), proc.stderr[-600:]
    img = Image.open(tmp_path / "t.png").convert("L").point(lambda v: 255 if v > 100 else 0)
    box = img.getbbox()
    assert box, "nothing was drawn"
    return img.tobytes(), box[2] - box[0]


needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


@needs_ffmpeg
@pytest.mark.parametrize(
    "names",
    [
        {1: "Wierd, Name: {It's}", 2: "Medium", 4: "Wierd"},  # commas and braces break ASS files
        {1: "Totally Other", 2: "Regular", 4: "Other", 16: "Marketing Name"},  # libass ignores id 16
        {1: "Arial", 2: "Bold Italic", 4: "Arial Bold Italic"},  # clashes with an installed font
        {1: "文字フォント", 2: "Regular", 4: "文字フォント"},
    ],
)
def test_awkwardly_named_fonts_are_really_used(font_roots, tmp_path, names):
    marker = fonts.bundled_dir() / "permanent-marker.ttf"
    _rename(marker, font_roots["user"] / "odd.ttf", names)
    family = fonts.faces_in(font_roots["user"] / "odd.ttf")[0].family
    odd, _ = ink(tmp_path / "a", family)
    real, _ = ink(tmp_path / "b", "Permanent Marker")
    assert odd == real


@needs_ffmpeg
def test_measured_width_matches_what_is_drawn(font_roots, tmp_path):
    from app.services.compiler.lyric_presets import Measure

    for i, face in enumerate(f for p in fonts.font_files() for f in fonts.faces_in(p)):
        for bold in (0, 1):
            _, once = ink(tmp_path / f"{i}{bold}a", face.family, "HAMN", bold)
            _, twice = ink(tmp_path / f"{i}{bold}b", face.family, "HAMNHAMN", bold)
            measured = Measure(face.family).width("HAMN", 150, bold=bool(bold))
            assert measured == pytest.approx(twice - once, abs=2), face


def test_missing_font_falls_back_to_a_bundled_one(font_roots, tmp_path):
    names = fonts.fonts_for_render(["Not Installed Anywhere"], tmp_path / "f")
    assert names["Not Installed Anywhere"].startswith("Onbeat") and len(list((tmp_path / "f").iterdir())) == 1


def test_real_bold_file_is_used_for_bold(font_roots, tmp_path):
    from fontTools.ttLib import TTFont

    for weight, src in ((400, "bebas-neue.ttf"), (700, "anton.ttf")):
        out = _rename(fonts.bundled_dir() / src, font_roots["user"] / f"duo-{weight}.ttf", {1: "Duo", 2: "x", 4: "Duo"})
        with TTFont(out) as font:
            font["OS/2"].usWeightClass = weight
            font.save(font_roots["user"] / f"w{weight}.ttf")
        out.unlink()
    fonts.fonts_for_render(["Duo"], tmp_path / "f")
    assert sorted(p.name for p in (tmp_path / "f").iterdir()) == ["00b.ttf", "00r.ttf"]


def test_fonts_installed_on_the_pc_are_listed_and_served(font_roots, tmp_path, monkeypatch):
    pc = tmp_path / "pc"
    pc.mkdir()
    shutil.copy(fonts.bundled_dir() / "bebas-neue.ttf", pc / "BEBAS & co.TTF")
    (pc / "broken.ttf").write_bytes(b"\x00\x01\x00\x00nope")
    monkeypatch.setattr(fonts, "system_dirs", lambda: [pc])
    client = TestClient(app)
    items = client.get("/api/fonts/system").json()
    assert [i["family"] for i in items] == ["Bebas Neue"]
    got = client.get(items[0]["url"])
    assert got.status_code == 200 and got.content[:4] == b"\x00\x01\x00\x00"
    assert client.get("/api/fonts/file/system/..%2Fsecret.ttf").status_code == 404


def test_catalog_search_offline_uses_cache(monkeypatch):
    monkeypatch.setattr(fonts, "catalog", lambda refresh=False: [
        {"id": "anton", "family": "Anton", "category": "sans-serif", "weights": [400]},
        {"id": "bebas-neue", "family": "Bebas Neue", "category": "display", "weights": [400]},
        {"id": "santon", "family": "Santon", "category": "serif", "weights": [400]},
    ])
    assert [f["id"] for f in fonts.search("ant")] == ["anton", "santon"]
    assert [f["id"] for f in fonts.search("", category="display")] == ["bebas-neue"]
