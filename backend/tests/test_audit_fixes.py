"""Regression tests for the 2026-11-30 audit fixes."""

from __future__ import annotations

import io
from pathlib import Path

from app.core.config import REPO_ROOT, get_settings
from app.services import library
from app.services.audio import analysis
from app.templates.base import fonts_dir, get_available_fonts, get_font_family_name, lyric_line


def test_lyric_line_empty_returns_list():
    assert lyric_line([]) == []


def test_every_bundled_font_is_listed():
    files = [p for p in fonts_dir().iterdir() if p.suffix.lower() in (".ttf", ".otf")]
    assert files
    listed = get_available_fonts()
    for f in files:
        assert get_font_family_name(f) in listed


def test_family_name_comes_from_name_table():
    names = {p.name: get_font_family_name(p) for p in fonts_dir().iterdir()}
    # At least one bundled font's family differs from its file stem, which the old parser lost.
    assert any(name != Path(f).stem for f, name in names.items()), names


def test_repo_root_is_repo():
    assert (REPO_ROOT / "backend").is_dir() and (REPO_ROOT / "frontend").is_dir()


def test_empty_stream_upload_returns_none():
    assert library.save_upload_stream(library.AUDIO_KIND, "x.mp3", io.BytesIO(b"")) is None


def test_stream_upload_writes_file():
    rec = library.save_upload_stream(library.AUDIO_KIND, "x.mp3", io.BytesIO(b"abc" * 1000))
    try:
        assert rec is not None and rec.size == 3000 and Path(rec.path).read_bytes()[:3] == b"abc"
    finally:
        library.delete_asset(library.AUDIO_KIND, rec.id)


def test_analysis_cache_key_tracks_content(tmp_path):
    a, b = tmp_path / "a.wav", tmp_path / "b.wav"
    a.write_bytes(b"one")
    b.write_bytes(b"two")
    assert analysis._cache_path(str(a), True, None) != analysis._cache_path(str(b), True, None)
    assert analysis._cache_path(str(a), True, None) == analysis._cache_path(str(a), True, None)
    assert analysis._cache_path(str(a), True, None).parent == get_settings().cache_dir / "analysis"
