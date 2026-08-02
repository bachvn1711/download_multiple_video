from __future__ import annotations

import re
from pathlib import Path


def safe_component(value: str, fallback: str = "unknown", limit: int = 100) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value or "").strip(" .")
    return (cleaned[:limit].rstrip(" .") or fallback)


def build_filename(platform: str, uploader: str, upload_date: str, video_id: str, title: str, ext: str) -> str:
    pieces = [platform, uploader, upload_date, video_id, title]
    return safe_component("_".join(safe_component(str(piece)) for piece in pieces)) + "." + safe_component(ext, "mp4", 10)


def output_path(root: str | Path, platform: str, filename: str, uploader: str = "") -> Path:
    base = Path(root).resolve()
    target_dir = base / safe_component(platform, "Unknown")
    if uploader:
        target_dir /= safe_component(uploader)
    target = (target_dir / safe_component(filename)).resolve()
    if base not in target.parents:
        raise ValueError("Output path escapes the selected output folder")
    return target

