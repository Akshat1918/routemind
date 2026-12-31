"""Live hazard & marine weather endpoints (all real, keyless public APIs)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.connectors.aggregator import (
    clear_live_cache,
    get_live_hazards,
    get_live_sources_status,
    get_live_weather,
)
from app.connectors.maritime_news import clear_news_cache, get_live_maritime_news
from app.database import get_db
from app.schemas import LiveHazardsResponse, LiveNewsResponse, LiveSourcesResponse, LiveWeatherResponse

router = APIRouter(prefix="/api/live", tags=["live-data"])


@router.get("/hazards", response_model=LiveHazardsResponse)
async def read_live_hazards(
    source: str | None = Query(default=None, description="Optional filter: nasa_eonet, usgs_earthquakes, gdacs_rss"),
    severity: str | None = Query(default=None, description="Optional filter: critical, high, medium, low"),
    category: str | None = Query(default=None, description="Optional filter by normalized hazard category"),
    refresh: bool = Query(default=False, description="Bypass TTL cache and pull fresh data from public APIs"),
    db: Session = Depends(get_db),
) -> LiveHazardsResponse:
    """Return real-time global hazards from NASA EONET v3, USGS, and GDACS."""
    payload = await get_live_hazards(db, force_refresh=refresh)
    events = payload.events
    if source:
        events = [e for e in events if e.source_id == source]
    if severity:
        events = [e for e in events if e.severity == severity]
    if category:
        events = [e for e in events if e.category == category]
    if len(events) != len(payload.events):
        payload = payload.model_copy(update={"events": events, "total_events": len(events)})
    return payload


@router.get("/weather", response_model=LiveWeatherResponse)
async def read_live_weather(
    risk: str | None = Query(default=None, description="Optional filter: severe, elevated, advisory, normal, unknown"),
    refresh: bool = Query(default=False, description="Bypass TTL cache and pull fresh data from Open-Meteo"),
    db: Session = Depends(get_db),
) -> LiveWeatherResponse:
    """Return real-time weather and sea-state observations for verified UN/LOCODE ports."""
    payload = await get_live_weather(db, force_refresh=refresh)
    if risk:
        filtered = [p for p in payload.ports if p.risk_level == risk]
        payload = payload.model_copy(update={"ports": filtered, "total_ports": len(filtered)})
    return payload


@router.get("/sources", response_model=LiveSourcesResponse)
async def read_live_sources(
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> LiveSourcesResponse:
    """Return live feed provenance metadata and the list of verified monitored UN/LOCODE ports."""
    return await get_live_sources_status(db, force_refresh=refresh)


@router.get("/news", response_model=LiveNewsResponse)
async def read_live_news(
    signals_only: bool = Query(default=False, description="If true, return only articles matching disruption keywords"),
    refresh: bool = Query(default=False),
) -> LiveNewsResponse:
    """Return live maritime & shipping news RSS from gCaptain and The Maritime Executive."""
    payload = await get_live_maritime_news(force_refresh=refresh)
    if signals_only:
        filtered = [it for it in payload.items if it.disruption_signal]
        payload = payload.model_copy(update={"items": filtered, "total_items": len(filtered)})
    return payload


@router.post("/refresh", response_model=LiveSourcesResponse)
async def refresh_all_live_feeds(db: Session = Depends(get_db)) -> LiveSourcesResponse:
    """Clear TTL cache and fetch fresh observations from every live public feed."""
    clear_live_cache()
    clear_news_cache()
    return await get_live_sources_status(db, force_refresh=True)
