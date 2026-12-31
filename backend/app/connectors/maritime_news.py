"""Live maritime & supply-chain RSS news connector (gCaptain + The Maritime Executive)."""

import asyncio
from email.utils import parsedate_to_datetime
import hashlib
import html
import re
import time
import xml.etree.ElementTree as ET

import httpx

from app.config import get_settings
from app.connectors.base import SimpleTTLCache, build_http_client, mark_cached_provenance, utc_now_iso
from app.schemas import LiveNewsResponse, MaritimeNewsItem, Provenance

_FEEDS = (
    ("gcaptain_rss", "gCaptain", "https://gcaptain.com/feed/"),
    ("freightwaves_rss", "FreightWaves", "https://www.freightwaves.com/feed"),
)

_DISRUPTION_KEYWORDS = (
    "strike", "block", "blockade", "canal", "suez", "panama", "red sea",
    "houthi", "attack", "typhoon", "cyclone", "hurricane", "storm", "flood",
    "outage", "closure", "closed", "congestion", "delay", "divert", "reroute",
    "grounding", "collision", "fire", "shortage", "sanction", "tariff", "disrupt",
    "port", "shutdown", "earthquake",
)

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_news_cache = SimpleTTLCache()
_NEWS_KEY = "live:maritime_news"


def clear_news_cache() -> None:
    _news_cache.clear()


def _clean_text(raw: str | None, max_len: int = 240) -> str | None:
    if not raw:
        return None
    stripped = html.unescape(_HTML_TAG_RE.sub(" ", raw))
    normalized = " ".join(stripped.split()).strip()
    if not normalized:
        return None
    return normalized[:max_len] + ("..." if len(normalized) > max_len else "")


def _parse_date(raw: str | None) -> str | None:
    if not raw:
        return None
    try:
        return parsedate_to_datetime(raw).isoformat()
    except (TypeError, ValueError):
        return raw


def parse_rss_items(xml_text: str, source_id: str, source_name: str, limit: int = 18) -> list[MaritimeNewsItem]:
    """Parse standard RSS 2.0 XML into MaritimeNewsItem objects with disruption keyword flags."""
    root = ET.fromstring(xml_text)
    items: list[MaritimeNewsItem] = []

    for node in root.findall("./channel/item")[:limit]:
        title = _clean_text(node.findtext("title"), max_len=220)
        link = (node.findtext("link") or "").strip()
        if not title or not link:
            continue
        desc = _clean_text(node.findtext("description"), max_len=220)
        pub = _parse_date(node.findtext("pubDate"))
        haystack = f"{title} {desc or ''}".lower()
        hits = [kw for kw in _DISRUPTION_KEYWORDS if kw in haystack][:5]
        uid = hashlib.sha1(f"{source_id}:{link}".encode("utf-8")).hexdigest()[:12]
        items.append(
            MaritimeNewsItem(
                id=f"{source_id}:{uid}",
                source_id=source_id,
                source_name=source_name,
                badge="LIVE",
                title=title,
                summary=desc,
                url=link,
                published_at=pub,
                disruption_signal=bool(hits),
                matched_keywords=hits,
            )
        )
    return items


async def _fetch_feed(client: httpx.AsyncClient, source_id: str, source_name: str, url: str) -> tuple[list[MaritimeNewsItem], Provenance]:
    fetched_at = utc_now_iso()
    start = time.perf_counter()
    try:
        resp = await client.get(url)
        latency = round((time.perf_counter() - start) * 1000, 1)
        resp.raise_for_status()
        parsed = parse_rss_items(resp.text, source_id, source_name)
        return parsed, Provenance(
            source_id=source_id,
            source_name=source_name,
            badge="LIVE",
            source_url=url,
            fetched_at=fetched_at,
            status="ok" if parsed else "empty",
            http_status=resp.status_code,
            latency_ms=latency,
            record_count=len(parsed),
            note="Public maritime & global shipping RSS feed.",
        )
    except Exception as exc:
        latency = round((time.perf_counter() - start) * 1000, 1)
        http_status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
        return [], Provenance(
            source_id=source_id,
            source_name=source_name,
            badge="LIVE",
            source_url=url,
            fetched_at=fetched_at,
            status="error",
            http_status=http_status,
            latency_ms=latency,
            error_message=str(exc),
            record_count=0,
        )


async def get_live_maritime_news(force_refresh: bool = False) -> LiveNewsResponse:
    """Fetch & aggregate live maritime news RSS feeds with disruption-signal flagging."""
    ttl = get_settings().live_cache_ttl_seconds
    if not force_refresh:
        cached: LiveNewsResponse | None = _news_cache.get(_NEWS_KEY, ttl)
        if cached is not None:
            return cached.model_copy(
                update={"sources": [mark_cached_provenance(s, note="Served from TTL cache.") for s in cached.sources]}
            )

    async with build_http_client() as client:
        results = await asyncio.gather(*(_fetch_feed(client, sid, name, url) for sid, name, url in _FEEDS))

    all_items: list[MaritimeNewsItem] = []
    all_sources: list[Provenance] = []
    for items, prov in results:
        all_items.extend(items)
        all_sources.append(prov)

    # Sort disruption signals first, then newest timestamp
    all_items.sort(key=lambda it: (1 if it.disruption_signal else 0, it.published_at or ""), reverse=True)
    response = LiveNewsResponse(
        total_items=len(all_items),
        signal_count=sum(1 for it in all_items if it.disruption_signal),
        sources=all_sources,
        items=all_items,
        generated_at=utc_now_iso(),
    )
    if any(s.status in {"ok", "empty"} for s in all_sources):
        _news_cache.set(_NEWS_KEY, response)
    return response
