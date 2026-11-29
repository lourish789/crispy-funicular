"""Real-time agri-news aggregator with TTL caching and graceful fallback.

Source order:
  1. NewsAPI.org (when NEWS_API_KEY is set)
  2. Google News RSS (keyless; personal/non-commercial terms — see config)
  3. Static demo articles (always available)
"""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

import httpx
from cachetools import TTLCache

from app.config import settings

# key -> list[dict]; shared process cache
_cache: TTLCache = TTLCache(maxsize=128, ttl=settings.news_cache_ttl_seconds)

GLOBAL_QUERY = "agriculture OR farming OR crops OR agribusiness"
_TAG_RE = re.compile(r"<[^>]+>")
_UA = {"User-Agent": "AgriTechSuite/1.0 (+news aggregator)"}


def _fetch_newsapi(query: str, page_size: int = 10) -> list[dict]:
    if not settings.news_api_key:
        return []
    url = "https://newsapi.org/v2/everything"
    params = {
        "q": query,
        "language": "en",
        "sortBy": "publishedAt",
        "pageSize": page_size,
        "apiKey": settings.news_api_key,
    }
    try:
        resp = httpx.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        return data.get("articles", [])
    except Exception:
        return []


def _map_article(raw: dict, scope: str) -> dict:
    source = raw.get("source") or {}
    return {
        "title": raw.get("title") or "Untitled",
        "description": raw.get("description"),
        "url": raw.get("url"),
        "source": source.get("name") if isinstance(source, dict) else str(source),
        "published_at": raw.get("publishedAt"),
        "image_url": raw.get("urlToImage"),
        "scope": scope,
    }


def _country_code(location: str | None) -> tuple[str, str]:
    """Pick a Google News edition (hl, gl) for the user's region."""
    loc = (location or "").lower()
    editions = {
        "nigeria": ("en-NG", "NG"),
        "ghana": ("en-GH", "GH"),
        "kenya": ("en-KE", "KE"),
        "south africa": ("en-ZA", "ZA"),
        "uganda": ("en-UG", "UG"),
        "tanzania": ("en-TZ", "TZ"),
        "india": ("en-IN", "IN"),
        "united kingdom": ("en-GB", "GB"),
    }
    for name, ed in editions.items():
        if name in loc:
            return ed
    return ("en-US", "US")


def _fetch_rss(query: str, location: str | None, limit: int = 8) -> list[dict]:
    """Keyless live headlines from Google News RSS."""
    if not settings.news_rss_enabled:
        return []
    hl, gl = _country_code(location)
    url = (
        f"https://news.google.com/rss/search?q={quote_plus(query + ' when:3d')}"
        f"&hl={hl}&gl={gl}&ceid={gl}:{hl.split('-')[0]}"
    )
    try:
        resp = httpx.get(url, timeout=8, headers=_UA, follow_redirects=True)
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
    except Exception:
        return []

    out: list[dict] = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        source = (item.findtext("source") or "").strip()
        # Google appends " - Source" to titles; drop it since we show the source.
        if source and title.endswith(f" - {source}"):
            title = title[: -len(f" - {source}")]
        desc = html.unescape(_TAG_RE.sub(" ", item.findtext("description") or ""))
        desc = re.sub(r"\s+", " ", desc).strip()
        if source and desc.endswith(source):
            desc = desc[: -len(source)].strip()
        if desc.startswith(title[:40]):
            desc = ""  # Google's description often just repeats the title
        published = item.findtext("pubDate")
        try:
            published = parsedate_to_datetime(published).isoformat() if published else None
        except Exception:
            pass
        if title:
            out.append(
                {
                    "title": title,
                    "description": desc or None,
                    "url": item.findtext("link"),
                    "source": source or "Google News",
                    "published_at": published,
                    "image_url": None,
                }
            )
        if len(out) >= limit:
            break
    return out


def _rss_article(raw: dict, scope: str) -> dict:
    return {**raw, "scope": scope}


def get_news(location: str | None = None) -> tuple[list[dict], bool]:
    """Return (articles, cached). Combines global + location-scoped agri news."""
    cache_key = f"news::{(location or 'global').lower()}"
    if cache_key in _cache:
        return _cache[cache_key], True

    articles: list[dict] = []
    for raw in _fetch_newsapi(GLOBAL_QUERY, page_size=8):
        articles.append(_map_article(raw, "global"))

    place = (location or "").split(",")[0].strip() if location else ""
    if location:
        local_q = f"({location}) AND (agriculture OR farming OR weather OR harvest)"
        for raw in _fetch_newsapi(local_q, page_size=8):
            articles.append(_map_article(raw, "local"))

    if not articles:
        # Keyless live fallback
        for raw in _fetch_rss("agriculture farming crops", location, limit=8):
            articles.append(_rss_article(raw, "global"))
        if location:
            country = location.split(",")[-1].strip()
            local_terms = " OR ".join(dict.fromkeys(t for t in (place, country) if t))
            local = _fetch_rss(f"({local_terms}) (agriculture OR farmers OR harvest)", location, limit=8)
            if len(local) < 3 and place and country and place != country:
                local += _fetch_rss(f"{country} agriculture", location, limit=8 - len(local))
            seen = {a["title"] for a in articles}
            for raw in local:
                if raw["title"] not in seen:
                    articles.append(_rss_article(raw, "local"))

    if not articles:
        articles = _fallback_articles(location)
        # Don't pin the demo set in cache for the full TTL; retry sooner.
        return articles, False

    _cache[cache_key] = articles
    return articles, False


def _fallback_articles(location: str | None) -> list[dict]:
    loc = location or "your region"
    return [
        {
            "title": "Live headlines are unavailable right now",
            "description": "The news service could not be reached. Add a NewsAPI.org "
            "key (NEWS_API_KEY) or check the server's internet access.",
            "url": None,
            "source": "AgriTech Suite",
            "published_at": None,
            "image_url": None,
            "scope": "global",
        },
        {
            "title": f"Seasonal advisory for {loc}",
            "description": "Monitor local weather forecasts, plan planting around the "
            "rains, and check soil moisture before irrigating.",
            "url": None,
            "source": "AgriTech Suite",
            "published_at": None,
            "image_url": None,
            "scope": "local",
        },
    ]
