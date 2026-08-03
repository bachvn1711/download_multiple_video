from __future__ import annotations

from urllib.parse import urlparse

SUPPORTED_HOSTS = {
    "tiktok.com": "TikTok", "vm.tiktok.com": "TikTok", "vt.tiktok.com": "TikTok",
    "facebook.com": "Facebook_Reels", "fb.watch": "Facebook_Reels",
    "douyin.com": "Douyin", "v.douyin.com": "Douyin", "iesdouyin.com": "Douyin",
}


def normalize_url(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("URL must be text")
    url = value.strip()
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("URL must use http or https and include a host")
    return url


def detect_platform(url: str) -> str:
    parsed = urlparse(normalize_url(url))
    host = parsed.hostname.lower().removeprefix("www.") if parsed.hostname else ""
    for domain, platform in SUPPORTED_HOSTS.items():
        if host == domain or host.endswith("." + domain):
            return platform
    return "Unknown"
