from __future__ import annotations

AUTHENTICATION_REQUIRED = "Authentication or platform access required"
COOKIES_REQUIRED = "Cookies required — export a cookies.txt from your browser and set it in Options"

_AUTHENTICATION_MARKERS: tuple[str, ...] = (
    "login required", "requires login", "log in", "sign in", "authentication required",
    "requires authentication", "cookie", "captcha", "forbidden",
    "access denied", "blocked", "unable to extract", "private video",
    "private account",
)

_COOKIES_MARKERS: tuple[str, ...] = (
    "fresh cookies", "cookies are needed", "cookies (not necessarily logged in)",
)


def classify_extraction_error(error: str) -> str:
    """Classify access failures without suggesting an access-control bypass."""
    normalized = error.casefold()
    if any(marker in normalized for marker in _COOKIES_MARKERS):
        return COOKIES_REQUIRED
    if any(marker in normalized for marker in _AUTHENTICATION_MARKERS):
        return AUTHENTICATION_REQUIRED
    return error
