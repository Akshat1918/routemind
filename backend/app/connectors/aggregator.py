"""Aggregates all live connectors with TTL caching, honest fallback, and SQLite persistence."""

import asyncio
from datetime import datetime
import json

from sqlalchemy.orm import Session

from app.config import get_settings
from app.connectors.base import (
    MONITORED_PORTS,
    SimpleTTLCache,
    build_http_client,
    mark_cached_provenance,
    utc_now_iso,
)
from app.connectors.gdacs import fetch_gdacs_rss
from app.connectors.nasa_eonet import fetch_nasa_eonet
from app.connectors.open_meteo import fetch_open_meteo_ports
from app.connectors.usgs import fetch_usgs_earthquakes
from app.models import LiveEventRecord, LiveSourceSnapshot, PortWeatherRecord
from app.schemas import (
    LiveHazardEvent,
    LiveHazardsResponse,
    LiveSourcesResponse,
    LiveWeatherResponse,
    PortMarineWeather,
    Provenance,
)

_cache = SimpleTTLCache()
_HAZARDS_KEY = "live:hazards"
_WEATHER_KEY = "live:weather"

_SEVERITY_RANK = {"critical": 3, "high": 2, "medium": 1, "low": 0}


def clear_live_cache() -> None:
    _cache.clear()


def _parse_iso_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _persist_snapshot(db: Session, prov: Provenance) -> None:
    db.add(
        LiveSourceSnapshot(
            source_id=prov.source_id,
            source_name=prov.source_name,
            badge=prov.badge,
            status=prov.status,
            http_status=prov.http_status,
            source_url=prov.source_url,
            record_count=prov.record_count,
            latency_ms=prov.latency_ms,
            error_message=prov.error_message,
            fetched_at=_parse_iso_dt(prov.fetched_at) or datetime.now().astimezone(),
        )
    )


def _persist_hazards(db: Session, events: list[LiveHazardEvent], provenances: list[Provenance]) -> None:
    for prov in provenances:
        _persist_snapshot(db, prov)

    # Deduplicate by primary key before merging to guarantee clean SQLite upserts
    deduped = {ev.id: ev for ev in events}
    for ev in deduped.values():
        db.merge(
            LiveEventRecord(
                id=ev.id,
                source_id=ev.source_id,
                external_id=ev.external_id,
                title=ev.title[:300],
                category=ev.category[:64],
                severity=ev.severity,
                alert_level=ev.alert_level,
                latitude=ev.latitude,
                longitude=ev.longitude,
                magnitude=ev.magnitude,
                magnitude_unit=ev.magnitude_unit,
                region=ev.region[:200] if ev.region else None,
                description=ev.description,
                event_time=_parse_iso_dt(ev.event_time),
                source_url=ev.source_url[:512],
                is_active=ev.is_active,
                badge=ev.badge,
                fetched_at=_parse_iso_dt(ev.fetched_at) or datetime.now().astimezone(),
            )
        )
    db.commit()


def _persist_weather(db: Session, ports: list[PortMarineWeather], provenances: list[Provenance]) -> None:
    for prov in provenances:
        _persist_snapshot(db, prov)

    for p in ports:
        db.merge(
            PortWeatherRecord(
                unlocode=p.unlocode,
                port_name=p.port_name,
                country=p.country,
                latitude=p.latitude,
                longitude=p.longitude,
                temperature_c=p.temperature_c,
                wind_speed_kmh=p.wind_speed_kmh,
                wind_gusts_kmh=p.wind_gusts_kmh,
                wind_direction_deg=p.wind_direction_deg,
                precipitation_mm=p.precipitation_mm,
                weather_code=p.weather_code,
                wave_height_m=p.wave_height_m,
                wave_direction_deg=p.wave_direction_deg,
                wave_period_s=p.wave_period_s,
                swell_wave_height_m=p.swell_wave_height_m,
                risk_level=p.risk_level,
                risk_reasons_json=json.dumps(p.risk_reasons),
                weather_source_url=p.weather_source_url[:512],
                marine_source_url=p.marine_source_url[:512],
                observed_at=p.observed_at,
                fetched_at=_parse_iso_dt(p.fetched_at) or datetime.now().astimezone(),
            )
        )
    db.commit()


def _build_hazards_response(events: list[LiveHazardEvent], sources: list[Provenance]) -> LiveHazardsResponse:
    events_sorted = sorted(
        events,
        key=lambda e: (_SEVERITY_RANK.get(e.severity, 0), e.event_time or ""),
        reverse=True,
    )
    by_source: dict[str, int] = {}
    by_severity: dict[str, int] = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for e in events_sorted:
        by_source[e.source_id] = by_source.get(e.source_id, 0) + 1
        by_severity[e.severity] = by_severity.get(e.severity, 0) + 1

    return LiveHazardsResponse(
        total_events=len(events_sorted),
        counts_by_source=by_source,
        counts_by_severity=by_severity,
        sources=sources,
        events=events_sorted,
        generated_at=utc_now_iso(),
    )


def _build_weather_response(ports: list[PortMarineWeather], sources: list[Provenance]) -> LiveWeatherResponse:
    risk_counts: dict[str, int] = {"severe": 0, "elevated": 0, "advisory": 0, "normal": 0, "unknown": 0}
    for p in ports:
        risk_counts[p.risk_level] = risk_counts.get(p.risk_level, 0) + 1

    risk_order = {"severe": 4, "elevated": 3, "advisory": 2, "normal": 1, "unknown": 0}
    ports_sorted = sorted(ports, key=lambda p: (risk_order.get(p.risk_level, 0), p.wave_height_m or 0.0, p.wind_gusts_kmh or 0.0), reverse=True)

    return LiveWeatherResponse(
        total_ports=len(ports_sorted),
        counts_by_risk=risk_counts,
        sources=sources,
        ports=ports_sorted,
        generated_at=utc_now_iso(),
    )


async def get_live_hazards(db: Session, force_refresh: bool = False) -> LiveHazardsResponse:
    """Fetch and aggregate live global hazard feeds (NASA EONET, USGS, GDACS)."""
    ttl = get_settings().live_cache_ttl_seconds
    if not force_refresh:
        cached: LiveHazardsResponse | None = _cache.get(_HAZARDS_KEY, ttl)
        if cached is not None:
            cached_sources = [mark_cached_provenance(s, note="Served from TTL cache.") for s in cached.sources]
            return cached.model_copy(update={"sources": cached_sources})

    async with build_http_client() as client:
        nasa_res, usgs_res, gdacs_res = await asyncio.gather(
            fetch_nasa_eonet(client),
            fetch_usgs_earthquakes(client),
            fetch_gdacs_rss(client),
        )

    events = [*nasa_res.items, *usgs_res.items, *gdacs_res.items]
    sources = [nasa_res.provenance, usgs_res.provenance, gdacs_res.provenance]

    if not events and all(s.status == "error" for s in sources):
        stale: LiveHazardsResponse | None = _cache.get_stale(_HAZARDS_KEY)
        if stale is not None:
            return stale.model_copy(
                update={
                    "sources": [
                        mark_cached_provenance(
                            s,
                            status="cached",
                            error_message="Live fetch failed; showing last cached real snapshot.",
                        )
                        for s in stale.sources
                    ]
                }
            )

    response = _build_hazards_response(events, sources)
    if any(s.status in {"ok", "empty"} for s in sources):
        _cache.set(_HAZARDS_KEY, response)
    _persist_hazards(db, response.events, response.sources)
    return response


async def get_live_weather(db: Session, force_refresh: bool = False) -> LiveWeatherResponse:
    """Fetch live Open-Meteo marine & weather observations for all verified UN/LOCODE ports."""
    ttl = get_settings().live_cache_ttl_seconds
    if not force_refresh:
        cached: LiveWeatherResponse | None = _cache.get(_WEATHER_KEY, ttl)
        if cached is not None:
            cached_sources = [mark_cached_provenance(s, note="Served from TTL cache.") for s in cached.sources]
            return cached.model_copy(update={"sources": cached_sources})

    async with build_http_client() as client:
        ports, sources = await fetch_open_meteo_ports(client, MONITORED_PORTS)

    if all(s.status == "error" for s in sources):
        stale: LiveWeatherResponse | None = _cache.get_stale(_WEATHER_KEY)
        if stale is not None:
            return stale.model_copy(
                update={
                    "sources": [
                        mark_cached_provenance(
                            s,
                            status="cached",
                            error_message="Live fetch failed; showing last cached real snapshot.",
                        )
                        for s in stale.sources
                    ]
                }
            )

    response = _build_weather_response(ports, sources)
    if any(s.status == "ok" for s in sources):
        _cache.set(_WEATHER_KEY, response)
    _persist_weather(db, response.ports, response.sources)
    return response


async def get_live_sources_status(db: Session, force_refresh: bool = False) -> LiveSourcesResponse:
    """Return provenance status for all 5 live feeds plus the verified UN/LOCODE port list."""
    hazards, weather = await asyncio.gather(
        get_live_hazards(db, force_refresh=force_refresh),
        get_live_weather(db, force_refresh=force_refresh),
    )
    return LiveSourcesResponse(
        sources=[*hazards.sources, *weather.sources],
        monitored_ports=list(MONITORED_PORTS),
        generated_at=utc_now_iso(),
    )
