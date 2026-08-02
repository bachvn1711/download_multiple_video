from __future__ import annotations

AUTHENTICATION_REQUIRED = "Authentication or platform access required"

_AUTHENTICATION_MARKERS: tuple[str, ...] = (
    "login required", "requires login", "log in", "sign in", "authentication required",
    "requires authentication", "cookie", "captcha", "forbidden",
    "access denied", "blocked", "unable to extract", "private video",
    "private account",
)


def classify_extraction_error(error: str) -> str:
    """Classify access failures without suggesting an access-control bypass."""
    normalized = error.casefold()
    if any(marker in normalized for marker in _AUTHENTICATION_MARKERS):
        return AUTHENTICATION_REQUIRED
    return error
