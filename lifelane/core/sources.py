"""Rank web sources: government first, then relief organisations, news, everything else."""

from __future__ import annotations

from urllib.parse import urlparse

from .models import SourceType

# Social posts (easy to fake, quickly stale) and commercial lookalike sites are never searched.
EXCLUDED_DOMAINS = ["facebook.com", "instagram.com", "x.com", "twitter.com", "tiktok.com", "reddit.com", "pinterest.com", "youtube.com", "foodstampsoffice.org", "drrefills.com"]
OFFICIAL_DOMAINS = ["*.gov"]
_NEWS = ("cbsnews.com", "nbcnews.com", "abcnews.go.com", "cnn.com", "apnews.com", "reuters.com", "npr.org", "fox5atlanta.com", "11alive.com", "wsbtv.com", "ajc.com", "atlantanewsfirst.com")
RANK = {SourceType.official: 0, SourceType.organization: 1, SourceType.news: 2, SourceType.other: 3}


def source_type(url: str) -> SourceType:
    host = (urlparse(url).hostname or "").lower()
    if host.endswith((".gov", ".mil")):
        return SourceType.official
    if any(host == d or host.endswith("." + d) for d in _NEWS):
        return SourceType.news
    if host.endswith(".org"):
        return SourceType.organization
    return SourceType.other
