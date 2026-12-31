"""GDACS (UN/EC Global Disaster Alert and Coordination System) RSS XML connector."""

from email.utils import parsedate_to_datetime
import time
import xml.etree.ElementTree as ET

import httpx

from app.connectors.base import FetchResult, safe_float, utc_now_iso
from app.schemas import LiveHazardEvent, Provenance, SeverityLevel

SOURCE_ID = "gdacs_rss"
SOURCE_NAME = "GDACS (UN/EC)"
DEFAULT_URL = "https://www.gdacs.org/xml/rss.xml"

_NS = {
    "gdacs": "http://www.gdacs.org",
    "geo": "http://www.w3.org/2003/01/geo/wgs84_pos#",
    "georss": "http://www.georss.org/georss",
}

_EVENT_TYPE_MAP: dict[str, str] = {
    "TC": "severe_storm",
    "EQ": "earthquake",
    "FL": "flood",
    "VO": "volcano",
    "WF": "wildfire",
    "DR": "drought",
}


def _find_text(element: ET.Element, tag: str) -> str | None:
    node = element.find(tag, _NS)
    if node is None or node.text is None:
        return None
    text = node.text.strip()
    return text or None


def _parse_pub_date(raw: str | None) -> str | None:
    if not raw:
        return None
    try:
        return parsedate_to_datetime(raw).isoformat()
    except (TypeError, ValueError):
        return raw


def _classify_alert(alert_level: str | None) -> SeverityLevel:
    level = (alert_level or "").strip().lower()
    if level == "red":
        return "critical"
    if level == "orange":
        return "high"
    if level == "green":
        return "low"
    return "medium"


def _extract_coords(item: ET.Element) -> tuple[float | None, float | None]:
    lat = safe_float(_find_text(item, "geo:lat"))
    lon = safe_float(_find_text(item, "geo:long"))
    if lat is not None and lon is not None:
        return lat, lon

    georss_point = _find_text(item, "georss:point")
    if georss_point:
        parts = georss_point.split()
        if len(parts) >= 2:
            return safe_float(parts[0]), safe_float(parts[1])
    return None, None


def parse_gdacs_rss(xml_text: str, fetched_at: str | None = None, limit: int = 40) -> list[LiveHazardEvent]:
    """Parse GDACS RSS XML feed into normalized LiveHazardEvent records."""
    ts = fetched_at or utc_now_iso()
    root = ET.fromstring(xml_text)
    events: list[LiveHazardEvent] = []

    for item in root.findall("./channel/item"):
        title = _find_text(item, "title")
        if not title:
            continue

        event_type = (_find_text(item, "gdacs:eventtype") or "").upper()
        event_id = _find_text(item, "gdacs:eventid")
        episode_id = _find_text(item, "gdacs:episodeid")
        guid = _find_text(item, "guid")
        ext_id = f"{event_type}-{event_id}-{episode_id}" if (event_type and event_id) else (guid or title[:64])

        alert_level = _find_text(item, "gdacs:alertlevel")
        severity = _classify_alert(alert_level)
        lat, lon = _extract_coords(item)

        sev_node = item.find("gdacs:severity", _NS)
        mag_val = safe_float(sev_node.attrib.get("value")) if sev_node is not None else None
        mag_unit = sev_node.attrib.get("unit") if sev_node is not None else None

        is_current_raw = (_find_text(item, "gdacs:iscurrent") or "true").lower()
        is_active = is_current_raw not in {"false", "0", "no"}

        events.append(
            LiveHazardEvent(
                id=f"{SOURCE_ID}:{ext_id}",
                external_id=ext_id,
                source_id=SOURCE_ID,
                source_name=SOURCE_NAME,
                badge="LIVE",
                title=title,
                category=_EVENT_TYPE_MAP.get(event_type, event_type.lower() or "disaster"),
                severity=severity,
                alert_level=alert_level.lower() if alert_level else None,
                latitude=lat,
                longitude=lon,
                magnitude=mag_val,
                magnitude_unit=mag_unit,
                region=_find_text(item, "gdacs:country"),
                description=_find_text(item, "description"),
                event_time=_parse_pub_date(_find_text(item, "pubDate")),
                source_url=_find_text(item, "link") or DEFAULT_URL,
                is_active=is_active,
                fetched_at=ts,
            )
        )

    rank = {"critical": 3, "high": 2, "medium": 1, "low": 0}
    events.sort(key=lambda e: (rank.get(e.severity, 0), e.event_time or ""), reverse=True)
    return events[:limit]


async def fetch_gdacs_rss(client: httpx.AsyncClient, url: str = DEFAULT_URL) -> FetchResult:
    """Fetch live global disaster alerts from GDACS RSS."""
    fetched_at = utc_now_iso()
    start = time.perf_counter()
    try:
        response = await client.get(url)
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        response.raise_for_status()
        events = parse_gdacs_rss(response.text, fetched_at=fetched_at)
        return FetchResult(
            items=events,
            provenance=Provenance(
                source_id=SOURCE_ID,
                source_name=SOURCE_NAME,
                badge="LIVE",
                source_url=url,
                fetched_at=fetched_at,
                status="ok" if events else "empty",
                http_status=response.status_code,
                latency_ms=latency_ms,
                record_count=len(events),
                note="UN/EC global disaster alert feed (cyclones, earthquakes, floods, volcanoes).",
            ),
        )
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        http_status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
        return FetchResult(
            items=[],
            provenance=Provenance(
                source_id=SOURCE_ID,
                source_name=SOURCE_NAME,
                badge="LIVE",
                source_url=url,
                fetched_at=fetched_at,
                status="error",
                http_status=http_status,
                latency_ms=latency_ms,
                error_message=str(exc),
                record_count=0,
            ),
        )
