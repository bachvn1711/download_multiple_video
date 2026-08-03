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

PLATFORM_FILE_PREFIXES: dict[str, str] = {
    "TikTok": "tiktok",
    "Facebook_Reels": "facebook",
    "Douyin": "douyin",
}


# A realistic browser User-Agent helps bypass bot-detection on platforms like Douyin.
_DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/127.0.0.0 Safari/537.36"
)


def build_ydl_options(
    output_folder: str | Path,
    options: dict[str, object],
    progress_hooks: list[ProgressHook] | None = None,
    filename_prefix: str = "video",
) -> dict[str, object]:
    quality = str(options.get("quality", "best"))
    fmt = QUALITY_FORMATS.get(quality, QUALITY_FORMATS["best"])
    opts: dict[str, object] = {
        "format": fmt,
        "outtmpl": str(Path(output_folder) / f"{filename_prefix}_%(id)s.%(ext)s"),
        "progress_hooks": list(progress_hooks or []),
        "noplaylist": True,
        "retries": int(options.get("retries", 3)),
        "socket_timeout": int(options.get("timeout", 30)),
        "continuedl": True,
        "writethumbnail": bool(options.get("thumbnail", False)),
        "embedmetadata": bool(options.get("metadata", False)),
        "quiet": True,
        "http_headers": {
            "User-Agent": _DEFAULT_USER_AGENT,
            "Referer": "https://www.douyin.com/",
        },
    }
    # Optional Netscape-format cookies file (required for Douyin and other gated platforms).
    cookiefile = options.get("cookiefile", "")
    if cookiefile:
        opts["cookiefile"] = str(cookiefile)
    return opts


def platform_output_folder(output_folder: str | Path, url: str) -> tuple[Path, str]:
    """Return the platform-specific output folder and filename prefix."""
    platform = detect_platform(url)
    try:
        filename_prefix = PLATFORM_FILE_PREFIXES[platform]
    except KeyError as exc:
        raise ValueError("URL must be a direct TikTok, Facebook, or Douyin URL") from exc
    return Path(output_folder) / filename_prefix, filename_prefix


def download_video(url: str, output_folder: str | Path, options: dict[str, object], progress_hook: ProgressHook | None = None) -> dict[str, object]:
    """Download a single public video with yt-dlp. Raises on failure."""
    output_path, filename_prefix = platform_output_folder(output_folder, url)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Intercept Douyin URLs to route through the cloned Evil0ctal API
    if "douyin.com" in url:
        try:
            import sys
            import os
            import asyncio
            import requests
            import re
            from urllib.parse import urlparse, parse_qs

            # Add Evil0ctal project path to sys.path
            api_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "Douyin_TikTok_Download_API"))
            if api_path not in sys.path:
                sys.path.insert(0, api_path)
            
            # Resolve redirects
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36',
            }
            r = requests.head(url, headers=headers, allow_redirects=True)
            resolved_url = r.url
            
            # Parse video_id
            video_id = None
            parsed = urlparse(resolved_url)
            queries = parse_qs(parsed.query)
            if "vid" in queries:
                video_id = queries["vid"][0]
            else:
                match = re.search(r'/video/(\d+)', resolved_url)
                if match:
                    video_id = match.group(1)
            
            if video_id:
                # Import hybrid crawler dynamically
                # Keep original working dir and restore after import/call
                orig_dir = os.getcwd()
                os.chdir(api_path)
                try:
                    from crawlers.hybrid.hybrid_crawler import HybridCrawler
                    crawler = HybridCrawler()
                    # Run asyncio loop to get result
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    result = loop.run_until_complete(crawler.hybrid_parsing_single_video(url=resolved_url, minimal=False))
                    loop.close()
                finally:
                    os.chdir(orig_dir)
                
                desc = result.get("desc", "douyin_video")
                play_addr = None
                if result.get("video") and result["video"].get("play_addr"):
                    play_addr = result["video"]["play_addr"]["url_list"][0]
                elif result.get("video") and result["video"].get("download_addr"):
                    play_addr = result["video"]["download_addr"]["url_list"][0]
                
                if play_addr:
                    # Feed the direct play address to yt-dlp
                    ydl_opts = build_ydl_options(
                        output_path,
                        options,
                        [progress_hook] if progress_hook else None,
                        filename_prefix,
                    )
                    ydl_opts["outtmpl"] = str(output_path / f"{filename_prefix}_{video_id}.%(ext)s")
                    
                    with yt_dlp.YoutubeDL(ydl_opts) as downloader:
                        info = downloader.extract_info(play_addr, download=True)
                        
                    return {
                        "url": url,
                        "title": desc,
                        "id": video_id,
                        "duration": info.get("duration", 0.0),
                        "path": str(downloader.prepare_filename(info)),
                    }
        except Exception as e:
            # Fall back to standard yt-dlp if anything fails
            pass

    ydl_opts = build_ydl_options(
        output_path,
        options,
        [progress_hook] if progress_hook else None,
        filename_prefix,
    )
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
    
    # Intercept Douyin profile scan to route through the cloned Evil0ctal API
    if "douyin.com" in normalized_url:
        try:
            import sys
            import os
            import asyncio
            import requests
            import re
            from urllib.parse import parse_qs

            # Add Evil0ctal project path to sys.path
            api_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "Douyin_TikTok_Download_API"))
            if api_path not in sys.path:
                sys.path.insert(0, api_path)
            
            # Resolve redirects
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36',
            }
            r = requests.head(normalized_url, headers=headers, allow_redirects=True)
            resolved_url = r.url

            
            sec_user_id = None
            parsed = urlparse(resolved_url)
            queries = parse_qs(parsed.query)
            match = re.search(r'/user/([^?#/]+)', resolved_url)
            if match:
                sec_user_id = match.group(1)
            elif "sec_uid" in queries:
                sec_user_id = queries["sec_uid"][0]
            
            if sec_user_id:
                # Import hybrid/douyin crawler dynamically
                orig_dir = os.getcwd()
                os.chdir(api_path)
                try:
                    from crawlers.douyin.web.web_crawler import DouyinWebCrawler
                    crawler = DouyinWebCrawler()
                    
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    
                    # Fetch first page to show latest videos
                    result = loop.run_until_complete(crawler.fetch_user_post_videos(sec_user_id=sec_user_id, max_cursor=0, count=min(max_videos, 30)))
                    loop.close()
                finally:
                    os.chdir(orig_dir)
                
                aweme_list = result.get("aweme_list", [])
                videos: list[ChannelVideo] = []
                for video in aweme_list:
                    desc = video.get("desc", "douyin_video")
                    aweme_id = video.get("aweme_id", "no_id")
                    
                    # Create a shareable/resolvable URL
                    video_url = f"https://www.douyin.com/video/{aweme_id}"
                    
                    # Get duration (milliseconds to seconds)
                    duration = video.get("duration")
                    if duration:
                        duration = int(duration / 1000)
                    
                    # Thumbnail
                    thumbnail = ""
                    if video.get("video") and video["video"].get("cover"):
                        cover_info = video["video"]["cover"]
                        if cover_info.get("url_list"):
                            thumbnail = cover_info["url_list"][0]
                            
                    videos.append(
                        ChannelVideo(
                            url=video_url,
                            title=desc,
                            video_id=aweme_id,
                            upload_date=str(video.get("create_time", "")),
                            duration=duration if isinstance(duration, int) else None,
                            thumbnail=thumbnail,
                        )
                    )
                if videos:
                    return videos
        except Exception as e:
            pass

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
