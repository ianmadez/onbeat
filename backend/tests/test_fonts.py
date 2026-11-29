"""Font library: install (network mocked), upload, serving, render fontsdir."""

from __future__ import annotations

import io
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


def test_render_fonts_dir_merges_everything(font_roots, tmp_path):
    (font_roots["user"]).mkdir(parents=True)
    (font_roots["user"] / "u.ttf").write_bytes(BUNDLED_TTF.read_bytes())
    out = fonts.render_fonts_dir(tmp_path / "work")
    names = [p.name for p in out.iterdir()]
    assert any(n.endswith("u.ttf") for n in names)
    assert len(names) == len(fonts.font_files())


def test_catalog_search_offline_uses_cache(monkeypatch):
    monkeypatch.setattr(fonts, "catalog", lambda refresh=False: [
        {"id": "anton", "family": "Anton", "category": "sans-serif", "weights": [400]},
        {"id": "bebas-neue", "family": "Bebas Neue", "category": "display", "weights": [400]},
        {"id": "santon", "family": "Santon", "category": "serif", "weights": [400]},
    ])
    assert [f["id"] for f in fonts.search("ant")] == ["anton", "santon"]
    assert [f["id"] for f in fonts.search("", category="display")] == ["bebas-neue"]
