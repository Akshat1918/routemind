"""Open-Meteo Weather & Marine API connector for verified global port coordinates."""

import asyncio
import time
from typing import Any

import httpx

from app.connectors.base import MONITORED_PORTS, safe_float, safe_int, utc_now_iso
from app.schemas import MonitoredPort, PortMarineWeather, PortRiskLevel, Provenance

WEATHER_SOURCE_ID = "open_meteo_weather"
WEATHER_SOURCE_NAME = "Open-Meteo Weather"
WEATHER_BASE_URL = "https://api.open-meteo.com/v1/forecast"

MARINE_SOURCE_ID = "open_meteo_marine"
MARINE_SOURCE_NAME = "Open-Meteo Marine"
MARINE_BASE_URL = "https://marine-api.open-meteo.com/v1/marine"


def _normalize_batch(payload: Any) -> list[dict[str, Any]]:
    """Open-Meteo returns a dict for 1 coordinate and a list of dicts for multiple coordinates."""
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        return [payload]
    return []


def assess_port_weather_risk(
    wind_speed_kmh: float | None,
    wind_gusts_kmh: float | None,
    wave_height_m: float | None,
    precipitation_mm: float | None,
) -> tuple[PortRiskLevel, list[str]]:
    """Transparent maritime port operational risk thresholds (Beaufort/wave-state heuristics)."""
    reasons: list[str] = []
    score = 0

    if wave_height_m is not None:
        if wave_height_m >= 4.0:
            score = max(score, 3)
            reasons.append(f"High sea state ({wave_height_m:.1f} m waves)")
        elif wave_height_m >= 2.5:
            score = max(score, 2)
            reasons.append(f"Rough waves ({wave_height_m:.1f} m)")
        elif wave_height_m >= 1.5:
            score = max(score, 1)
            reasons.append(f"Moderate swell ({wave_height_m:.1f} m)")

    if wind_gusts_kmh is not None:
        if wind_gusts_kmh >= 75.0:
            score = max(score, 3)
            reasons.append(f"Storm-force gusts ({wind_gusts_kmh:.0f} km/h)")
        elif wind_gusts_kmh >= 55.0:
            score = max(score, 2)
            reasons.append(f"Gale-force gusts ({wind_gusts_kmh:.0f} km/h)")
        elif wind_gusts_kmh >= 40.0:
            score = max(score, 1)
            reasons.append(f"Strong wind gusts ({wind_gusts_kmh:.0f} km/h)")

    if wind_speed_kmh is not None and wind_speed_kmh >= 62.0:
        score = max(score, 3)
        reasons.append(f"Sustained gale winds ({wind_speed_kmh:.0f} km/h)")
    elif wind_speed_kmh is not None and wind_speed_kmh >= 40.0 and not any("wind" in r.lower() or "gust" in r.lower() for r in reasons):
        score = max(score, 2)
        reasons.append(f"Strong sustained winds ({wind_speed_kmh:.0f} km/h)")

    if precipitation_mm is not None:
        if precipitation_mm >= 15.0:
            score = max(score, 2)
            reasons.append(f"Heavy precipitation ({precipitation_mm:.1f} mm/h)")
        elif precipitation_mm >= 5.0:
            score = max(score, 1)
            reasons.append(f"Active rainfall ({precipitation_mm:.1f} mm/h)")

    if wind_speed_kmh is None and wind_gusts_kmh is None and wave_height_m is None:
        return "unknown", ["No live observation returned"]

    level_map: dict[int, PortRiskLevel] = {
        0: "normal",
        1: "advisory",
        2: "elevated",
        3: "severe",
    }
    return level_map[score], reasons


def parse_open_meteo_batch(
    ports: tuple[MonitoredPort, ...],
    weather_payload: Any,
    marine_payload: Any,
    weather_url: str,
    marine_url: str,
    fetched_at: str | None = None,
) -> list[PortMarineWeather]:
    """Combine Open-Meteo Weather & Marine batch payloads aligned to `ports`."""
    ts = fetched_at or utc_now_iso()
    weather_rows = _normalize_batch(weather_payload)
    marine_rows = _normalize_batch(marine_payload)
    results: list[PortMarineWeather] = []

    for idx, port in enumerate(ports):
        w_current = (weather_rows[idx].get("current") or {}) if idx < len(weather_rows) else {}
        m_current = (marine_rows[idx].get("current") or {}) if idx < len(marine_rows) else {}

        temp_c = safe_float(w_current.get("temperature_2m"))
        wind_kmh = safe_float(w_current.get("wind_speed_10m"))
        gusts_kmh = safe_float(w_current.get("wind_gusts_kmh") if "wind_gusts_kmh" in w_current else w_current.get("wind_gusts_10m"))
        wind_dir = safe_float(w_current.get("wind_direction_10m"))
        precip = safe_float(w_current.get("precipitation"))
        w_code = safe_int(w_current.get("weather_code"))

        wave_h = safe_float(m_current.get("wave_height"))
        wave_dir = safe_float(m_current.get("wave_direction"))
        wave_period = safe_float(m_current.get("wave_period"))
        swell_h = safe_float(m_current.get("swell_wave_height"))

        observed_at = w_current.get("time") or m_current.get("time")
        risk_level, risk_reasons = assess_port_weather_risk(wind_kmh, gusts_kmh, wave_h, precip)

        results.append(
            PortMarineWeather(
                unlocode=port.unlocode,
                port_name=port.name,
                country=port.country,
                region=port.region,
                latitude=port.latitude,
                longitude=port.longitude,
                badge="LIVE",
                temperature_c=temp_c,
                wind_speed_kmh=wind_kmh,
                wind_gusts_kmh=gusts_kmh,
                wind_direction_deg=wind_dir,
                precipitation_mm=precip,
                weather_code=w_code,
                wave_height_m=wave_h,
                wave_direction_deg=wave_dir,
                wave_period_s=wave_period,
                swell_wave_height_m=swell_h,
                risk_level=risk_level,
                risk_reasons=risk_reasons,
                observed_at=str(observed_at) if observed_at else None,
                weather_source_url=f"{WEATHER_BASE_URL}?latitude={port.latitude}&longitude={port.longitude}&current=temperature_2m,precipitation,weather_code,wind_speed_10m,wind_gusts_10m,wind_direction_10m&timezone=UTC",
                marine_source_url=f"{MARINE_BASE_URL}?latitude={port.marine_latitude}&longitude={port.marine_longitude}&current=wave_height,wave_direction,wave_period,swell_wave_height&timezone=UTC",
                fetched_at=ts,
            )
        )

    return results


async def _fetch_json(client: httpx.AsyncClient, url: str) -> tuple[Any, int | None, float, str | None]:
    start = time.perf_counter()
    try:
        resp = await client.get(url)
        latency = round((time.perf_counter() - start) * 1000, 1)
        resp.raise_for_status()
        return resp.json(), resp.status_code, latency, None
    except Exception as exc:
        latency = round((time.perf_counter() - start) * 1000, 1)
        status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
        return None, status, latency, str(exc)


async def fetch_open_meteo_ports(
    client: httpx.AsyncClient,
    ports: tuple[MonitoredPort, ...] = MONITORED_PORTS,
) -> tuple[list[PortMarineWeather], list[Provenance]]:
    """Fetch live wind/weather and offshore wave/swell data for all monitored UN/LOCODE ports."""
    fetched_at = utc_now_iso()
    lats = ",".join(f"{p.latitude:.4f}" for p in ports)
    lons = ",".join(f"{p.longitude:.4f}" for p in ports)
    m_lats = ",".join(f"{p.marine_latitude:.4f}" for p in ports)
    m_lons = ",".join(f"{p.marine_longitude:.4f}" for p in ports)

    weather_url = (
        f"{WEATHER_BASE_URL}?latitude={lats}&longitude={lons}"
        "&current=temperature_2m,precipitation,weather_code,wind_speed_10m,wind_gusts_10m,wind_direction_10m"
        "&timezone=UTC"
    )
    marine_url = (
        f"{MARINE_BASE_URL}?latitude={m_lats}&longitude={m_lons}"
        "&current=wave_height,wave_direction,wave_period,swell_wave_height"
        "&timezone=UTC"
    )

    (w_data, w_code, w_lat, w_err), (m_data, m_code, m_lat, m_err) = await asyncio.gather(
        _fetch_json(client, weather_url),
        _fetch_json(client, marine_url),
    )

    records = parse_open_meteo_batch(
        ports=ports,
        weather_payload=w_data,
        marine_payload=m_data,
        weather_url=weather_url,
        marine_url=marine_url,
        fetched_at=fetched_at,
    )

    weather_ok = sum(1 for r in records if r.wind_speed_kmh is not None or r.temperature_c is not None)
    marine_ok = sum(1 for r in records if r.wave_height_m is not None or r.swell_wave_height_m is not None)

    provenances = [
        Provenance(
            source_id=WEATHER_SOURCE_ID,
            source_name=WEATHER_SOURCE_NAME,
            badge="LIVE",
            source_url=weather_url,
            fetched_at=fetched_at,
            status="error" if w_err else ("ok" if weather_ok else "empty"),
            http_status=w_code,
            latency_ms=w_lat,
            error_message=w_err,
            record_count=weather_ok,
            note="Current wind, gusts, temperature & precipitation at verified UN/LOCODE ports.",
        ),
        Provenance(
            source_id=MARINE_SOURCE_ID,
            source_name=MARINE_SOURCE_NAME,
            badge="LIVE",
            source_url=marine_url,
            fetched_at=fetched_at,
            status="error" if m_err else ("ok" if marine_ok else "empty"),
            http_status=m_code,
            latency_ms=m_lat,
            error_message=m_err,
            record_count=marine_ok,
            note="Current wave height, swell & period at offshore approach points near each port.",
        ),
    ]
    return records, provenances
