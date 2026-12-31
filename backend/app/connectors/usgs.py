"""USGS real-time Earthquake GeoJSON connector."""

from datetime import datetime, timezone
import time
from typing import Any

import httpx

from app.connectors.base import FetchResult, safe_float, utc_now_iso
from app.schemas import LiveHazardEvent, Provenance, SeverityLevel

SOURCE_ID = "usgs_earthquakes"
SOURCE_NAME = "USGS Earthquakes"
PRIMARY_URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/significant_day.geojson"
WEEK_URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson"


def _classify_severity(mag: float | None, alert: str | None) -> SeverityLevel:
    alert_norm = (alert or "").lower()
    if alert_norm == "red" or (mag is not None and mag >= 7.0):
        return "critical"
    if alert_norm == "orange" or (mag is not None and mag >= 6.0):
        return "high"
    if alert_norm == "yellow" or (mag is not None and mag >= 5.0):
        return "medium"
    return "low"


def _epoch_ms_to_iso(epoch_ms: Any) -> str | None:
    if epoch_ms is None:
        return None
    try:
        return datetime.fromtimestamp(float(epoch_ms) / 1000.0, tz=timezone.utc).isoformat()
    except (TypeError, ValueError, OSError):
        return None


def parse_usgs_geojson(payload: dict[str, Any], fetched_at: str | None = None, limit: int = 40) -> list[LiveHazardEvent]:
    """Parse USGS Earthquake GeoJSON FeatureCollection into LiveHazardEvent items."""
    ts = fetched_at or utc_now_iso()
    features = payload.get("features") or []
    events: list[LiveHazardEvent] = []

    for feature in features:
        if not isinstance(feature, dict):
            continue
        props = feature.get("properties") or {}
        geom = feature.get("geometry") or {}
        coords = geom.get("coordinates") or []

        ext_id = str(feature.get("id") or "").strip()
        title = str(props.get("title") or "").strip()
        if not ext_id or not title:
            continue

        lon = safe_float(coords[0]) if len(coords) >= 2 else None
        lat = safe_float(coords[1]) if len(coords) >= 2 else None
        depth_km = safe_float(coords[2]) if len(coords) >= 3 else None

        mag = safe_float(props.get("mag"))
        alert = str(props.get("alert")).lower() if props.get("alert") else None
        tsunami = bool(props.get("tsunami"))
        severity = _classify_severity(mag, alert)

        details = []
        if depth_km is not None:
            details.append(f"Depth {depth_km:.1f} km")
        if tsunami:
            details.append("Tsunami advisory flag set")

        events.append(
            LiveHazardEvent(
                id=f"{SOURCE_ID}:{ext_id}",
                external_id=ext_id,
                source_id=SOURCE_ID,
                source_name=SOURCE_NAME,
                badge="LIVE",
                title=title,
                category="earthquake",
                severity=severity,
                alert_level=alert,
                latitude=lat,
                longitude=lon,
                magnitude=mag,
                magnitude_unit="Mw",
                region=props.get("place"),
                description="; ".join(details) if details else None,
                event_time=_epoch_ms_to_iso(props.get("time")),
                source_url=str(props.get("url") or PRIMARY_URL),
                is_active=True,
                fetched_at=ts,
            )
        )

    # Sort strongest/most recent first and cap count for UI responsiveness
    events.sort(key=lambda e: (e.magnitude or 0.0, e.event_time or ""), reverse=True)
    return events[:limit]


async def fetch_usgs_earthquakes(client: httpx.AsyncClient) -> FetchResult:
    """Fetch significant earthquakes (past day); if empty, fall back transparently to M4.5+ past week."""
    fetched_at = utc_now_iso()
    start = time.perf_counter()
    active_url = PRIMARY_URL
    note = "Significant earthquakes (past 24 hours)."
    try:
        response = await client.get(PRIMARY_URL)
        response.raise_for_status()
        events = parse_usgs_geojson(response.json(), fetched_at=fetched_at)
        http_status = response.status_code

        if not events:
            active_url = WEEK_URL
            note = "No significant-day earthquakes; showing M4.5+ past 7 days."
            week_resp = await client.get(WEEK_URL)
            week_resp.raise_for_status()
            events = parse_usgs_geojson(week_resp.json(), fetched_at=fetched_at)
            http_status = week_resp.status_code

        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return FetchResult(
            items=events,
            provenance=Provenance(
                source_id=SOURCE_ID,
                source_name=SOURCE_NAME,
                badge="LIVE",
                source_url=active_url,
                fetched_at=fetched_at,
                status="ok" if events else "empty",
                http_status=http_status,
                latency_ms=latency_ms,
                record_count=len(events),
                note=note,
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
                source_url=active_url,
                fetched_at=fetched_at,
                status="error",
                http_status=http_status,
                latency_ms=latency_ms,
                error_message=str(exc),
                record_count=0,
            ),
        )
