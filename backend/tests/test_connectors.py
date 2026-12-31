"""Unit tests for Phase 1 live data connectors, provenance metadata, and FastAPI routes."""

from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
import httpx
import pytest

from app.connectors.aggregator import clear_live_cache
from app.connectors.base import MONITORED_PORTS, FetchResult
from app.connectors.gdacs import parse_gdacs_rss
from app.connectors.nasa_eonet import fetch_nasa_eonet, parse_eonet_geojson
from app.connectors.open_meteo import assess_port_weather_risk, parse_open_meteo_batch
from app.connectors.usgs import fetch_usgs_earthquakes, parse_usgs_geojson
from app.main import app
from app.schemas import Provenance


SAMPLE_EONET_GEOJSON = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "id": "EONET_1001",
            "geometry": {"type": "Point", "coordinates": [125.5, 18.2]},
            "properties": {
                "id": "EONET_1001",
                "title": "Typhoon Sample Alpha",
                "link": "https://eonet.gsfc.nasa.gov/api/v3/events/EONET_1001",
                "date": "2026-12-28T06:00:00Z",
                "magnitudeValue": 110,
                "magnitudeUnit": "kts",
                "categories": [{"id": "severeStorms", "title": "Severe Storms"}],
                "sources": [{"id": "JTWC", "url": "https://www.metoc.navy.mil/jtwc/jtwc.html"}],
                "closed": None,
            },
        },
        {
            "type": "Feature",
            "id": "EONET_1002",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[10.0, 40.0], [12.0, 40.0], [12.0, 42.0], [10.0, 42.0], [10.0, 40.0]]],
            },
            "properties": {
                "id": "EONET_1002",
                "title": "Mediterranean Wildfire",
                "link": "https://eonet.gsfc.nasa.gov/api/v3/events/EONET_1002",
                "categories": [{"id": "wildfires", "title": "Wildfires"}],
                "sources": [],
                "geometry": [{"date": "2026-12-27T12:00:00Z", "magnitudeValue": 6200, "magnitudeUnit": "acres"}],
                "closed": None,
            },
        },
    ],
}

SAMPLE_USGS_GEOJSON = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "id": "us7000abcd",
            "properties": {
                "mag": 6.4,
                "place": "120 km E of Sendai, Japan",
                "time": 1766901600000,
                "url": "https://earthquake.usgs.gov/earthquakes/eventpage/us7000abcd/executive",
                "title": "M 6.4 - 120 km E of Sendai, Japan",
                "alert": "orange",
                "tsunami": 1,
            },
            "geometry": {"type": "Point", "coordinates": [142.3, 38.2, 34.5]},
        }
    ],
}

SAMPLE_GDACS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"
     xmlns:gdacs="http://www.gdacs.org"
     xmlns:geo="http://www.w3.org/2003/01/geo/wgs84_pos#"
     xmlns:georss="http://www.georss.org/georss">
  <channel>
    <title>GDACS</title>
    <item>
      <title>Red Tropical Cyclone alert in Philippines</title>
      <description>High wind and surge risk near Manila corridor.</description>
      <link>https://www.gdacs.org/report.aspx?eventid=1234&amp;eventtype=TC</link>
      <pubDate>Mon, 28 Dec 2026 08:00:00 GMT</pubDate>
      <gdacs:eventtype>TC</gdacs:eventtype>
      <gdacs:eventid>1234</gdacs:eventid>
      <gdacs:episodeid>5</gdacs:episodeid>
      <gdacs:alertlevel>Red</gdacs:alertlevel>
      <gdacs:country>Philippines</gdacs:country>
      <gdacs:iscurrent>true</gdacs:iscurrent>
      <gdacs:severity unit="km/h" value="185">185 km/h</gdacs:severity>
      <geo:lat>14.5</geo:lat>
      <geo:long>121.0</geo:long>
    </item>
    <item>
      <title>Green Flood alert in Region X</title>
      <link>https://www.gdacs.org/report.aspx?eventid=5678&amp;eventtype=FL</link>
      <gdacs:eventtype>FL</gdacs:eventtype>
      <gdacs:eventid>5678</gdacs:eventid>
      <gdacs:episodeid>1</gdacs:episodeid>
      <gdacs:alertlevel>Green</gdacs:alertlevel>
      <gdacs:iscurrent>false</gdacs:iscurrent>
      <georss:point>23.5 90.4</georss:point>
    </item>
  </channel>
</rss>
"""


def test_parse_eonet_point_and_polygon():
    events = parse_eonet_geojson(SAMPLE_EONET_GEOJSON, fetched_at="2026-12-28T12:00:00+00:00")
    assert len(events) == 2

    storm = events[0]
    assert storm.id == "nasa_eonet:EONET_1001"
    assert storm.category == "severe_storm"
    assert storm.severity == "critical"
    assert storm.longitude == 125.5
    assert storm.latitude == 18.2
    assert storm.badge == "LIVE"
    assert storm.source_url == "https://www.metoc.navy.mil/jtwc/jtwc.html"
    assert storm.is_active is True

    fire = events[1]
    assert fire.category == "wildfire"
    assert fire.severity == "high"
    assert fire.magnitude == 6200
    assert fire.latitude is not None and 40.0 <= fire.latitude <= 42.0
    assert fire.longitude is not None and 10.0 <= fire.longitude <= 12.0


def test_parse_eonet_deduplicates_storm_tracks_keeping_latest():
    payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": "EONET_999",
                "geometry": {"type": "Point", "coordinates": [-148.6, -12.5]},
                "properties": {
                    "id": "EONET_999",
                    "title": "Tropical Cyclone Test",
                    "date": "2026-12-23T06:00:00Z",
                    "magnitudeValue": 65,
                    "magnitudeUnit": "kts",
                    "categories": [{"id": "severeStorms", "title": "Severe Storms"}],
                },
            },
            {
                "type": "Feature",
                "id": "EONET_999",
                "geometry": {"type": "Point", "coordinates": [-148.7, -15.1]},
                "properties": {
                    "id": "EONET_999",
                    "title": "Tropical Cyclone Test",
                    "date": "2026-12-25T00:00:00Z",
                    "magnitudeValue": 35,
                    "magnitudeUnit": "kts",
                    "categories": [{"id": "severeStorms", "title": "Severe Storms"}],
                },
            },
        ],
    }
    events = parse_eonet_geojson(payload, fetched_at="2026-12-28T12:00:00+00:00")
    assert len(events) == 1
    assert events[0].event_time == "2026-12-25T00:00:00Z"
    assert events[0].latitude == -15.1
    assert events[0].magnitude == 35.0


def test_parse_usgs_geojson():
    events = parse_usgs_geojson(SAMPLE_USGS_GEOJSON, fetched_at="2026-12-28T12:00:00+00:00")
    assert len(events) == 1
    eq = events[0]
    assert eq.id == "usgs_earthquakes:us7000abcd"
    assert eq.category == "earthquake"
    assert eq.severity == "high"
    assert eq.alert_level == "orange"
    assert eq.magnitude == 6.4
    assert eq.latitude == 38.2
    assert eq.longitude == 142.3
    assert "Tsunami advisory flag set" in (eq.description or "")
    assert "Depth 34.5 km" in (eq.description or "")


def test_parse_gdacs_rss():
    events = parse_gdacs_rss(SAMPLE_GDACS_XML, fetched_at="2026-12-28T12:00:00+00:00")
    assert len(events) == 2

    # Sorted by severity descending: Red cyclone first
    cyclone = events[0]
    assert cyclone.category == "severe_storm"
    assert cyclone.severity == "critical"
    assert cyclone.alert_level == "red"
    assert cyclone.region == "Philippines"
    assert cyclone.latitude == 14.5
    assert cyclone.longitude == 121.0
    assert cyclone.magnitude == 185.0
    assert cyclone.magnitude_unit == "km/h"
    assert cyclone.is_active is True

    flood = events[1]
    assert flood.category == "flood"
    assert flood.severity == "low"
    assert flood.latitude == 23.5
    assert flood.longitude == 90.4
    assert flood.is_active is False


def test_parse_open_meteo_batch_preserves_nulls_and_risk():
    ports = MONITORED_PORTS[:2]
    weather_payload = [
        {"current": {"time": "2026-12-28T12:00", "temperature_2m": 12.4, "wind_speed_10m": 66.0, "wind_gusts_10m": 82.0, "wind_direction_10m": 190, "precipitation": 6.5, "weather_code": 63}},
        {"current": {"time": "2026-12-28T12:00", "temperature_2m": 29.1, "wind_speed_10m": 11.0, "wind_gusts_10m": 18.0, "wind_direction_10m": 90, "precipitation": 0.0, "weather_code": 1}},
    ]
    marine_payload = [
        {"current": {"wave_height": 4.3, "wave_direction": 210, "wave_period": 11.2, "swell_wave_height": 3.1}},
        {"current": {"wave_height": None, "wave_direction": None, "wave_period": None, "swell_wave_height": None}},
    ]

    results = parse_open_meteo_batch(
        ports=ports,
        weather_payload=weather_payload,
        marine_payload=marine_payload,
        weather_url="https://api.open-meteo.com/v1/forecast",
        marine_url="https://marine-api.open-meteo.com/v1/marine",
        fetched_at="2026-12-28T12:00:00+00:00",
    )
    assert len(results) == 2
    assert results[0].risk_level == "severe"
    assert any("wave" in r.lower() for r in results[0].risk_reasons)
    assert results[1].risk_level == "normal"
    # Verify missing marine readings stay None rather than getting faked to 0.0
    assert results[1].wave_height_m is None


def test_assess_port_weather_risk_unknown_when_empty():
    level, reasons = assess_port_weather_risk(None, None, None, None)
    assert level == "unknown"
    assert reasons == ["No live observation returned"]


@pytest.mark.asyncio
async def test_usgs_falls_back_to_week_feed_when_significant_day_empty():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if "significant_day.geojson" in str(request.url):
            return httpx.Response(200, json={"type": "FeatureCollection", "features": []})
        return httpx.Response(200, json=SAMPLE_USGS_GEOJSON)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        res = await fetch_usgs_earthquakes(client)

    assert len(calls) == 2
    assert res.provenance.status == "ok"
    assert "4.5_week.geojson" in res.provenance.source_url
    assert len(res.items) == 1


@pytest.mark.asyncio
async def test_connector_reports_error_honestly_on_http_failure():
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Service Unavailable")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        res = await fetch_nasa_eonet(client)

    assert res.items == []
    assert res.provenance.status == "error"
    assert res.provenance.http_status == 503
    assert res.provenance.error_message is not None


def test_health_and_live_endpoints_with_mocked_connectors():
    clear_live_cache()
    sample_events = parse_eonet_geojson(SAMPLE_EONET_GEOJSON, fetched_at="2026-12-28T12:00:00+00:00")
    sample_weather = parse_open_meteo_batch(
        ports=MONITORED_PORTS[:1],
        weather_payload={"current": {"temperature_2m": 15.0, "wind_speed_10m": 20.0, "wind_gusts_10m": 28.0, "precipitation": 0.0, "weather_code": 2}},
        marine_payload={"current": {"wave_height": 1.1, "wave_direction": 140, "wave_period": 6.5, "swell_wave_height": 0.7}},
        weather_url="https://api.open-meteo.com/v1/forecast",
        marine_url="https://marine-api.open-meteo.com/v1/marine",
        fetched_at="2026-12-28T12:00:00+00:00",
    )

    mock_eonet = FetchResult(
        items=sample_events,
        provenance=Provenance(
            source_id="nasa_eonet",
            source_name="NASA EONET v3",
            badge="LIVE",
            source_url="https://eonet.gsfc.nasa.gov/api/v3/events/geojson",
            fetched_at="2026-12-28T12:00:00+00:00",
            status="ok",
            http_status=200,
            record_count=len(sample_events),
        ),
    )
    empty_usgs = FetchResult(
        items=[],
        provenance=Provenance(
            source_id="usgs_earthquakes",
            source_name="USGS Earthquakes",
            badge="LIVE",
            source_url="https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/significant_day.geojson",
            fetched_at="2026-12-28T12:00:00+00:00",
            status="empty",
            http_status=200,
            record_count=0,
        ),
    )
    empty_gdacs = FetchResult(
        items=[],
        provenance=Provenance(
            source_id="gdacs_rss",
            source_name="GDACS (UN/EC)",
            badge="LIVE",
            source_url="https://www.gdacs.org/xml/rss.xml",
            fetched_at="2026-12-28T12:00:00+00:00",
            status="empty",
            http_status=200,
            record_count=0,
        ),
    )
    mock_meteo_provs = [
        Provenance(
            source_id="open_meteo_weather",
            source_name="Open-Meteo Weather",
            badge="LIVE",
            source_url="https://api.open-meteo.com/v1/forecast",
            fetched_at="2026-12-28T12:00:00+00:00",
            status="ok",
            http_status=200,
            record_count=1,
        ),
        Provenance(
            source_id="open_meteo_marine",
            source_name="Open-Meteo Marine",
            badge="LIVE",
            source_url="https://marine-api.open-meteo.com/v1/marine",
            fetched_at="2026-12-28T12:00:00+00:00",
            status="ok",
            http_status=200,
            record_count=1,
        ),
    ]

    with (
        patch("app.connectors.aggregator.fetch_nasa_eonet", new=AsyncMock(return_value=mock_eonet)),
        patch("app.connectors.aggregator.fetch_usgs_earthquakes", new=AsyncMock(return_value=empty_usgs)),
        patch("app.connectors.aggregator.fetch_gdacs_rss", new=AsyncMock(return_value=empty_gdacs)),
        patch("app.connectors.aggregator.fetch_open_meteo_ports", new=AsyncMock(return_value=(sample_weather, mock_meteo_provs))),
    ):
        with TestClient(app) as client:
            health = client.get("/api/health")
            assert health.status_code == 200
            assert health.json()["status"] == "ok"
            assert health.json()["database"] == "ok"

            hazards = client.get("/api/live/hazards?severity=critical")
            assert hazards.status_code == 200
            assert hazards.json()["total_events"] == 1
            assert hazards.json()["events"][0]["badge"] == "LIVE"

            weather = client.get("/api/live/weather")
            assert weather.status_code == 200
            assert weather.json()["total_ports"] == 1
            assert weather.json()["ports"][0]["wave_height_m"] == 1.1

            sources = client.get("/api/live/sources")
            assert sources.status_code == 200
            assert len(sources.json()["sources"]) == 5
            assert len(sources.json()["monitored_ports"]) == len(MONITORED_PORTS)
