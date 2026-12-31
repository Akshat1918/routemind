"""NASA EONET v3 GeoJSON connector (severe storms, wildfires, volcanoes, floods, sea ice)."""

import time
from typing import Any

import httpx

from app.connectors.base import FetchResult, safe_float, utc_now_iso
from app.schemas import LiveHazardEvent, Provenance, SeverityLevel

SOURCE_ID = "nasa_eonet"
SOURCE_NAME = "NASA EONET v3"
DEFAULT_URL = "https://eonet.gsfc.nasa.gov/api/v3/events/geojson?status=open&limit=60"

_CATEGORY_MAP: dict[str, str] = {
    "severeStorms": "severe_storm",
    "wildfires": "wildfire",
    "volcanoes": "volcano",
    "floods": "flood",
    "earthquakes": "earthquake",
    "landslides": "landslide",
    "seaLakeIce": "sea_ice",
    "drought": "drought",
    "tempExtremes": "extreme_temp",
    "dustHaze": "dust_haze",
    "snow": "snow_storm",
    "waterColor": "marine_event",
    "manmade": "manmade_hazard",
}


def _extract_lon_lat_and_meta(feature: dict[str, Any]) -> tuple[float | None, float | None, str | None, float | None, str | None]:
    """Extract (lon, lat, event_time, mag_value, mag_unit) from an EONET GeoJSON feature."""
    geometry = feature.get("geometry") or {}
    props = feature.get("properties") or {}

    geom_type = geometry.get("type")
    coords = geometry.get("coordinates")

    lon: float | None = None
    lat: float | None = None

    if geom_type == "Point" and isinstance(coords, list) and len(coords) >= 2:
        lon, lat = safe_float(coords[0]), safe_float(coords[1])
    elif geom_type == "Polygon" and isinstance(coords, list) and coords and isinstance(coords[0], list):
        ring = coords[0]
        lons = [safe_float(pt[0]) for pt in ring if isinstance(pt, list) and len(pt) >= 2]
        lats = [safe_float(pt[1]) for pt in ring if isinstance(pt, list) and len(pt) >= 2]
        valid_lons = [x for x in lons if x is not None]
        valid_lats = [y for y in lats if y is not None]
        if valid_lons and valid_lats:
            lon = sum(valid_lons) / len(valid_lons)
            lat = sum(valid_lats) / len(valid_lats)
    elif geom_type == "GeometryCollection":
        geometries = geometry.get("geometries") or []
        for g in reversed(geometries):
            if g.get("type") == "Point" and isinstance(g.get("coordinates"), list) and len(g["coordinates"]) >= 2:
                lon, lat = safe_float(g["coordinates"][0]), safe_float(g["coordinates"][1])
                break

    # EONET v3 geojson places date/magnitude inside properties directly (or in properties.geometry list)
    event_time = props.get("date")
    mag_value = safe_float(props.get("magnitudeValue"))
    mag_unit = props.get("magnitudeUnit")

    if not event_time and isinstance(props.get("geometry"), list) and props["geometry"]:
        last_g = props["geometry"][-1]
        if isinstance(last_g, dict):
            event_time = last_g.get("date")
            if mag_value is None:
                mag_value = safe_float(last_g.get("magnitudeValue"))
            if not mag_unit:
                mag_unit = last_g.get("magnitudeUnit")

    return lon, lat, event_time, mag_value, mag_unit


def _classify_severity(category: str, mag_value: float | None, mag_unit: str | None) -> SeverityLevel:
    unit = (mag_unit or "").lower()
    if category == "severe_storm" and mag_value is not None and ("kt" in unit or "kts" in unit):
        if mag_value >= 100:
            return "critical"
        if mag_value >= 64:
            return "high"
        if mag_value >= 40:
            return "medium"
        return "low"
    if category in {"volcano", "severe_storm"}:
        return "high"
    if category in {"flood", "earthquake", "landslide", "sea_ice"}:
        return "medium"
    if category == "wildfire" and mag_value is not None and mag_value >= 5000:
        return "high"
    return "medium" if category == "wildfire" else "low"


def parse_eonet_geojson(payload: dict[str, Any], fetched_at: str | None = None) -> list[LiveHazardEvent]:
    """Parse NASA EONET v3 GeoJSON payload into normalized LiveHazardEvent records."""
    ts = fetched_at or utc_now_iso()
    features = payload.get("features") or []
    events_by_id: dict[str, LiveHazardEvent] = {}

    for feature in features:
        if not isinstance(feature, dict):
            continue
        props = feature.get("properties") or {}
        ext_id = str(props.get("id") or feature.get("id") or "").strip()
        title = str(props.get("title") or "").strip()
        if not ext_id or not title:
            continue

        categories = props.get("categories") or []
        raw_cat_id = ""
        if categories and isinstance(categories[0], dict):
            raw_cat_id = str(categories[0].get("id") or "")
        category = _CATEGORY_MAP.get(raw_cat_id, raw_cat_id.lower() or "natural_event")

        lon, lat, event_time, mag_value, mag_unit = _extract_lon_lat_and_meta(feature)
        severity = _classify_severity(category, mag_value, mag_unit)

        sources = props.get("sources") or []
        source_url = ""
        if sources and isinstance(sources[0], dict) and sources[0].get("url"):
            source_url = str(sources[0]["url"])
        if not source_url:
            source_url = str(props.get("link") or DEFAULT_URL)

        event = LiveHazardEvent(
            id=f"{SOURCE_ID}:{ext_id}",
            external_id=ext_id,
            source_id=SOURCE_ID,
            source_name=SOURCE_NAME,
            badge="LIVE",
            title=title,
            category=category,
            severity=severity,
            alert_level=None,
            latitude=lat,
            longitude=lon,
            magnitude=mag_value,
            magnitude_unit=mag_unit,
            region=None,
            description=props.get("description"),
            event_time=str(event_time) if event_time else None,
            source_url=source_url,
            is_active=not bool(props.get("closed")),
            fetched_at=ts,
        )

        # EONET v3 GeoJSON emits one Feature per storm track point sharing the same event ID;
        # keep the most recent position/intensity observation.
        existing = events_by_id.get(event.id)
        if existing is None or (event.event_time or "") > (existing.event_time or ""):
            events_by_id[event.id] = event

    return list(events_by_id.values())


async def fetch_nasa_eonet(client: httpx.AsyncClient, url: str = DEFAULT_URL) -> FetchResult:
    """Fetch open global natural events from NASA EONET v3."""
    fetched_at = utc_now_iso()
    start = time.perf_counter()
    try:
        response = await client.get(url)
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        response.raise_for_status()
        events = parse_eonet_geojson(response.json(), fetched_at=fetched_at)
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
                note="Open natural events (storms, wildfires, volcanoes, floods, sea ice).",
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
