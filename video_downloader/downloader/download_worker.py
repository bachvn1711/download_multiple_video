from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse
from PySide6.QtCore import QObject, Signal, Slot
import yt_dlp
from video_downloader.downloader.error_classifier import classify_extraction_error
from video_downloader.utils.validators import detect_platform, normalize_url

ProgressHook = Callable[[dict[str, object]], None]


@dataclass(frozen=True)
class ChannelVideo:
    """A public video entry returned by a channel extractor."""

    url: str
    title: str
    video_id: str
    upload_date: str
    duration: int | None
    thumbnail: str


class ChannelScanError(RuntimeError):
    """Raised when a public channel cannot be enumerated."""

QUALITY_FORMATS: dict[str, str] = {
    "best": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
    "1080p": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
    "720p": "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
    "audio": "bestaudio/best",
}


# A realistic browser User-Agent helps bypass bot-detection on platforms like Douyin.
_DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/127.0.0.0 Safari/537.36"
)


def build_ydl_options(output_folder: str | Path, options: dict[str, object], progress_hooks: list[ProgressHook] | None = None) -> dict[str, object]:
    quality = str(options.get("quality", "best"))
    fmt = QUALITY_FORMATS.get(quality, QUALITY_FORMATS["best"])
    opts: dict[str, object] = {
        "format": fmt,
        "outtmpl": str(Path(output_folder) / "%(title)s [%(id)s].%(ext)s"),
        "progress_hooks": list(progress_hooks or []),
        "noplaylist": True,
        "retries": int(options.get("retries", 3)),
        "socket_timeout": int(options.get("timeout", 30)),
        "continuedl": True,
        "writethumbnail": bool(options.get("thumbnail", False)),
        "embedmetadata": bool(options.get("metadata", False)),
        "quiet": True,
        "no_warnings": True,
        "http_headers": {"User-Agent": _DEFAULT_USER_AGENT},
    }
    # Optional Netscape-format cookies file (required for Douyin and other gated platforms).
    cookiefile = options.get("cookiefile", "")
    if cookiefile:
        opts["cookiefile"] = str(cookiefile)
    return opts


def download_video(url: str, output_folder: str | Path, options: dict[str, object], progress_hook: ProgressHook | None = None) -> dict[str, object]:
    """Download a single public video with yt-dlp. Raises on failure."""
    output_path = Path(output_folder)
    output_path.mkdir(parents=True, exist_ok=True)
    ydl_opts = build_ydl_options(output_path, options, [progress_hook] if progress_hook else None)
    with yt_dlp.YoutubeDL(ydl_opts) as downloader:
        info = downloader.extract_info(url, download=True)
    return {
        "url": url,
        "title": info.get("title", ""),
        "id": info.get("id", ""),
        "duration": info.get("duration", ""),
        "path": str(downloader.prepare_filename(info)),
    }


def scan_public_channel(channel_url: str, max_videos: int = 100) -> list[ChannelVideo]:
    """Enumerate public channel entries without authentication or downloading media."""
    if isinstance(max_videos, bool) or not isinstance(max_videos, int) or not 1 <= max_videos <= 1_000:
        raise ValueError("max_videos must be an integer between 1 and 1000")
    normalized_url = normalize_url(channel_url)
    hostname = urlparse(normalized_url).hostname or ""
    if hostname.casefold() == "l.facebook.com" or detect_platform(normalized_url) == "Unknown":
        raise ValueError("Channel URL must be a direct TikTok, Facebook, or Douyin URL")

    scan_options: dict[str, object] = {
        "skip_download": True,
        "extract_flat": "in_playlist",
        "playlistend": max_videos,
        "quiet": True,
        "no_warnings": True,
        "http_headers": {"User-Agent": _DEFAULT_USER_AGENT},
    }
    try:
        with yt_dlp.YoutubeDL(scan_options) as downloader:
            info = downloader.extract_info(normalized_url, download=False)
    except Exception as exc:
        raise ChannelScanError(classify_extraction_error(str(exc))) from exc

    raw_entries = info.get("entries") if isinstance(info, dict) else None
    if not isinstance(raw_entries, Iterable) or isinstance(raw_entries, (str, bytes, dict)):
        raise ChannelScanError("The URL did not produce a public channel listing")

    videos: list[ChannelVideo] = []
    for raw_entry in raw_entries:
        if not isinstance(raw_entry, dict):
            continue
        webpage_url = raw_entry.get("webpage_url") or raw_entry.get("original_url") or raw_entry.get("url")
        if not isinstance(webpage_url, str) or not webpage_url.startswith(("http://", "https://")):
            continue
        duration = raw_entry.get("duration")
        videos.append(
            ChannelVideo(
                url=webpage_url,
                title=str(raw_entry.get("title") or "Untitled"),
                video_id=str(raw_entry.get("id") or ""),
                upload_date=str(raw_entry.get("upload_date") or ""),
                duration=duration if isinstance(duration, int) else None,
                thumbnail=str(raw_entry.get("thumbnail") or ""),
            )
        )

    if not videos:
        raise ChannelScanError("No downloadable public videos were returned by the platform extractor")
    return videos


class DownloadWorker(QObject):
    progress = Signal(dict)
    finished = Signal(dict)
    failed = Signal(str)

    def __init__(self, url: str, output_folder: str, options: dict[str, object]) -> None:
        super().__init__(); self.url = url; self.output_folder = Path(output_folder); self.options = options; self._cancelled = False

    def cancel(self) -> None: self._cancelled = True

    @Slot()
    def run(self) -> None:
        def hook(data: dict[str, object]) -> None:
            if self._cancelled: raise RuntimeError("Cancelled by user")
            self.progress.emit(data)
        try:
            self.finished.emit(download_video(self.url, self.output_folder, self.options, hook))
        except Exception as exc:
            self.failed.emit(classify_extraction_error(str(exc)))
