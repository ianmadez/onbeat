"""YouTube footage downloader using yt-dlp.

Downloads video clips from YouTube directly into the footage upload storage,
probes metadata, and registers them into the asset library.
"""

from __future__ import annotations

import re
import shutil
import uuid
from pathlib import Path

from ...core.config import get_settings
from .. import library, media

try:
    import yt_dlp
except ImportError:
    yt_dlp = None


class DownloadError(RuntimeError):
    pass


def _sanitize_title(title: str) -> str:
    cleaned = re.sub(r'[\\/*?:"<>|]', "", title)
    return cleaned.strip()[:60] or "youtube_clip"


def _js_runtimes() -> dict[str, dict]:
    """YouTube needs a JavaScript engine to hand over all its formats. Onbeat
    ships deno as a Python package; Node or Bun work too if they're around."""
    found: dict[str, dict] = {}
    try:
        import deno

        found["deno"] = {"path": str(deno.find_deno_bin())}
    except Exception:  # noqa: BLE001 - not installed: look on PATH
        if shutil.which("deno"):
            found["deno"] = {}
    for name in ("node", "bun"):
        if shutil.which(name):
            found[name] = {}
    return found


def _friendly(message: str) -> str:
    """What went wrong, in words that say what to do next."""
    text = re.sub(r"\x1b\[[\d;]*m", "", message)
    low = text.lower()
    if "private video" in low:
        return "That video is private. Pick a public one."
    if "sign in to confirm your age" in low or "age-restricted" in low:
        return "That video is age-restricted, so YouTube won't hand it over. Try another one."
    if "sign in to confirm" in low or "not a bot" in low or "429" in low:
        return "YouTube is limiting downloads from your connection right now. Wait a few minutes and try again, or upload the clip."
    if "not available" in low or "unavailable" in low or "removed" in low:
        return "That video isn't available. Check the link, or try another one."
    if "getaddrinfo" in low or "urlopen error" in low or "timed out" in low or "connection" in low:
        return "Couldn't reach YouTube. Check your internet connection and try again."
    return "YouTube wouldn't give us that video. Update Onbeat, or upload the clip instead. Details: " + (
        text.replace("ERROR: ", "").strip()[:200]
    )


def ydl_options(folder: Path, asset_id: str) -> dict:
    settings = get_settings()
    options: dict = {
        # Any codec works for the export; H.264 also plays in every browser and
        # decodes fastest, so it's preferred at up to 1080p.
        "format": "bestvideo[height<=1080]+bestaudio/best[height<=1080]/bestvideo+bestaudio/best",
        "format_sort": ["res:1080", "vcodec:h264", "hdr:SDR", "acodec:m4a"],
        "outtmpl": str(folder / f"{asset_id}.%(ext)s"),
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "retries": 5,
        "fragment_retries": 5,
        "socket_timeout": 20,
        "js_runtimes": _js_runtimes(),
        "match_filter": _reject_live,
        "postprocessors": [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}],
    }
    if Path(settings.ffmpeg_bin).is_file():
        options["ffmpeg_location"] = str(Path(settings.ffmpeg_bin).parent)
    return options


def _reject_live(info: dict, *, incomplete: bool = False) -> str | None:  # noqa: ARG001
    return "live" if info.get("is_live") else None


def download_youtube_video(url: str) -> library.AssetRef:
    """Download a video (up to 1080p) into the footage library."""
    if yt_dlp is None:
        raise DownloadError("The YouTube downloader is missing. Run \"Update Onbeat\" and start it again.")
    clean_url = url.strip()
    if not clean_url.startswith(("http://", "https://")):
        raise DownloadError("That doesn't look like a link. Copy it from YouTube's address bar or Share button.")

    folder = get_settings().footage_upload_dir
    folder.mkdir(parents=True, exist_ok=True)
    asset_id = uuid.uuid4().hex[:12]
    ok = False
    try:
        try:
            with yt_dlp.YoutubeDL(ydl_options(folder, asset_id)) as ydl:
                info = ydl.extract_info(clean_url, download=True)
        except Exception as exc:
            raise DownloadError(_friendly(str(exc))) from exc
        if not info:
            raise DownloadError("That link has no video in it.")
        files = [p for p in folder.glob(f"{asset_id}.*") if p.suffix not in (".json", ".part", ".ytdl")]
        path = next((p for p in files if media.probe_video(p) is not None), None)
        if path is None:
            if info.get("is_live"):
                raise DownloadError("That's a live stream. Pick a finished video.")
            raise DownloadError("The download didn't finish properly. Try again.")
        record = library.register_file(
            kind=library.FOOTAGE_KIND,
            path=path,
            filename=f"{_sanitize_title(info.get('title') or 'youtube_clip')}{path.suffix}",
            mime="video/mp4" if path.suffix == ".mp4" else "video/webm",
        )
        ok = True
        return record
    finally:
        if not ok:  # leave no half-downloaded files behind
            for leftover in folder.glob(f"{asset_id}.*"):
                leftover.unlink(missing_ok=True)
