from __future__ import annotations
import re
import requests
from urllib.parse import urlparse, parse_qsl, urlencode, urlunparse

SUPPORTED_DOMAINS = {
    "tiktok.com", "facebook.com", "douyin.com", "fb.watch", "v.douyin.com"
}

PLATFORM_PATTERNS = [
    (re.compile(r"douyin\.com/video/(\d+)"), "douyin"),
    (re.compile(r"tiktok\.com/@[^/]+/video/(\d+)"), "tiktok"),
    (re.compile(r"tiktok\.com/v/(\d+)"), "tiktok"),
    (re.compile(r"facebook\.com/[^/]+/videos/(\d+)"), "facebook"),
    (re.compile(r"facebook\.com/watch/\?v=(\d+)"), "facebook"),
    (re.compile(r"facebook\.com/reel/(\d+)"), "facebook"),
]

def clean_url(url: str) -> str:
    """Removes tracking query parameters and returns normalized URL."""
    parsed = urlparse(url)
    if not parsed.netloc:
        return url
    
    # Strip common tracking query params
    params = parse_qsl(parsed.query)
    cleaned_params = []
    for k, v in params:
        kl = k.lower()
        if any(kl.startswith(prefix) for prefix in ("utm_", "fbclid", "ref", "click", "aff")) or kl in {"_r", "s", "d", "p"}:
            continue
        cleaned_params.append((k, v))
        
    query = urlencode(cleaned_params)
    return urlunparse(parsed._replace(query=query, fragment=""))

def is_supported_domain(url: str) -> bool:
    parsed = urlparse(url)
    host = parsed.hostname.lower().removeprefix("www.") if parsed.hostname else ""
    for domain in SUPPORTED_DOMAINS:
        if host == domain or host.endswith("." + domain):
            return True
    return False

def detect_pipeline_platform(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.hostname.lower().removeprefix("www.") if parsed.hostname else ""
    if "tiktok.com" in host:
        return "tiktok"
    if "facebook.com" in host or "fb.watch" in host:
        return "facebook"
    if "douyin.com" in host:
        return "douyin"
    return "unknown"

def extract_video_id(url: str) -> str | None:
    for pattern, _ in PLATFORM_PATTERNS:
        match = pattern.search(url)
        if match:
            return match.group(1)
    # Parse query params if fb watch
    parsed = urlparse(url)
    if "facebook.com" in parsed.netloc and "watch" in parsed.path:
        q = dict(parse_qsl(parsed.query))
        if "v" in q:
            return q["v"]
    return None

def validate_url(url: str, allow_unknown_domain: bool = False, follow_redirects: bool = True) -> tuple[bool, str, str | None, str]:
    """
    Validates a URL.
    Returns (is_valid, cleaned_url, video_id, error_message).
    """
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        return False, url, None, "URL must use http or https"
        
    parsed = urlparse(url)
    if not parsed.netloc:
        return False, url, None, "Invalid host in URL"
        
    # Check domain
    if not allow_unknown_domain and not is_supported_domain(url):
        return False, url, None, "Unsupported domain"
        
    cleaned = clean_url(url)
    
    # Follow redirects if allowed
    if follow_redirects:
        try:
            resp = requests.head(cleaned, allow_redirects=True, timeout=5, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
            })
            if resp.status_code >= 400:
                # Try GET if HEAD fails (some servers block HEAD)
                resp = requests.get(cleaned, allow_redirects=True, timeout=5, headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
                }, stream=True)
            if resp.status_code >= 400:
                return False, cleaned, None, f"Unreachable URL: HTTP {resp.status_code}"
            cleaned = clean_url(resp.url)
        except Exception as e:
            return False, cleaned, None, f"Unreachable URL: {str(e)}"
            
    video_id = extract_video_id(cleaned)
    return True, cleaned, video_id, ""
