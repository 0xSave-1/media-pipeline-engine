"""URL extraction and canonicalization for social media short-form links."""

from __future__ import annotations

import re

INSTAGRAM_URL_RE = re.compile(
    r"https?://(?:(?:www|m|dd)\.)?"
    r"(?:instagram\.com/(?:(?:[A-Za-z0-9_.]+/)?(?:reel|reels|p|tv)|share(?:/(?:reel|p|tv))?)"
    r"/[A-Za-z0-9_\-]+|instagr\.am/(?:reel|p|share)/[A-Za-z0-9_\-]+)[^\s<>'\"`]*",
    re.IGNORECASE,
)


def is_share_link(url: str) -> bool:
    """Return True for Instagram mobile /share/<token> redirect URLs."""
    return "/share/" in (url or "").lower()


def normalize_instagram_url(url: str) -> str:
    """Strip tracking params and normalize /username/reel/ and /reels/ forms.

    Preserves /share/<token> redirect links verbatim so downstream resolvers
    can follow HTTP redirects before fetching media metadata.
    """
    cleaned = (url or "").strip().rstrip(").,;!?>]")
    cleaned = re.sub(r"\?.*$", "", cleaned)
    cleaned = re.sub(
        r"https?://(?:www\.|m\.|dd\.)?instagram\.com/(?!share/)(?:[A-Za-z0-9_.]+/)?reels?/",
        "https://www.instagram.com/reel/",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"https?://(?:www\.|m\.|dd\.)?instagram\.com/(?!share/)(?:[A-Za-z0-9_.]+/)?p/",
        "https://www.instagram.com/p/",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"https?://(?:www\.|m\.|dd\.)?instagram\.com/(?!share/)(?:[A-Za-z0-9_.]+/)?tv/",
        "https://www.instagram.com/tv/",
        cleaned,
        flags=re.IGNORECASE,
    )
    if cleaned and not cleaned.endswith("/"):
        cleaned += "/"
    return cleaned


def extract_instagram_url(text: str) -> str | None:
    """Extract and normalize the first supported Instagram URL from free text."""
    match = INSTAGRAM_URL_RE.search(text or "")
    return normalize_instagram_url(match.group(0)) if match else None
