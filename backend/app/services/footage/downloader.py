"""YouTube footage downloader using yt-dlp.

Downloads video clips from YouTube directly into the footage upload storage,
probes metadata, and registers them into the asset library.
"""

from __future__ import annotations

import re
import uuid
from pathlib import Path

from ...core.config import get_settings
from .. import library

try:
    import yt_dlp
except ImportError:
    yt_dlp = None


class DownloadError(RuntimeError):
    pass


def _sanitize_title(title: str) -> str:
    cleaned = re.sub(r'[\\/*?:"<>|]', "", title)
    return cleaned.strip()[:60] or "youtube_clip"


def download_youtube_video(url: str) -> library.AssetRef:
    """Download a video from YouTube up to 1080p and stage it into footage uploads."""
    if yt_dlp is None:
        raise DownloadError(
            "yt-dlp is not installed in the backend environment. "
            "Install it via: pip install yt-dlp"
        )

    clean_url = url.strip()
    if not clean_url.startswith(("http://", "https://")):
        raise DownloadError("Invalid YouTube URL provided.")

    settings = get_settings()
    settings.footage_upload_dir.mkdir(parents=True, exist_ok=True)

    asset_id = uuid.uuid4().hex[:12]
    out_template = str(settings.footage_upload_dir / f"{asset_id}.%(ext)s")

    ydl_opts = {
        "format": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best[ext=mp4]/best",
        "outtmpl": out_template,
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "postprocessors": [
            {
                "key": "FFmpegVideoConvertor",
                "preferedformat": "mp4",
            }
        ],
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(clean_url, download=True)
            if not info:
                raise DownloadError("Could not extract video metadata from URL.")
    except Exception as exc:
        raise DownloadError(f"YouTube download failed: {exc}") from exc

    downloaded_path = settings.footage_upload_dir / f"{asset_id}.mp4"
    if not downloaded_path.exists() or downloaded_path.stat().st_size == 0:
        candidates = list(settings.footage_upload_dir.glob(f"{asset_id}.*"))
        if candidates and candidates[0].suffix != ".json":
            downloaded_path = candidates[0]
        else:
            raise DownloadError("Downloaded file could not be located on disk.")

    raw_title = info.get("title") or "youtube_clip"
    safe_title = f"{_sanitize_title(raw_title)}.mp4"

    return library.register_file(
        kind=library.FOOTAGE_KIND,
        path=downloaded_path,
        filename=safe_title,
        mime="video/mp4",
    )
