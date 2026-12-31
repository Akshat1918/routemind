"""Shared helpers, TTL cache, HTTP fetcher, and verified UN/LOCODE port coordinates."""

from dataclasses import dataclass
from datetime import datetime, timezone
import ssl
import time
from typing import Any

import httpx
import truststore

from app.config import get_settings
from app.schemas import MonitoredPort, Provenance

# Verified real-world major global maritime ports (UN/LOCODE).
# `marine_latitude`/`marine_longitude` sit slightly offshore in open coastal water
# so Open-Meteo Marine API returns real sea-state wave observations instead of land nulls.
MONITORED_PORTS: tuple[MonitoredPort, ...] = (
    MonitoredPort(unlocode="CNSHA", name="Port of Shanghai", country="China", region="East Asia", latitude=31.2304, longitude=121.4737, marine_latitude=30.63, marine_longitude=122.35),
    MonitoredPort(unlocode="SGSIN", name="Port of Singapore", country="Singapore", region="Southeast Asia", latitude=1.2644, longitude=103.8220, marine_latitude=1.18, marine_longitude=103.85),
    MonitoredPort(unlocode="NLRTM", name="Port of Rotterdam", country="Netherlands", region="Europe", latitude=51.9244, longitude=4.4777, marine_latitude=52.00, marine_longitude=3.85),
    MonitoredPort(unlocode="DEHAM", name="Port of Hamburg", country="Germany", region="Europe", latitude=53.5461, longitude=9.9661, marine_latitude=54.05, marine_longitude=8.25),
    MonitoredPort(unlocode="BEANR", name="Port of Antwerp-Bruges", country="Belgium", region="Europe", latitude=51.2600, longitude=4.4000, marine_latitude=51.45, marine_longitude=3.15),
    MonitoredPort(unlocode="GBFXT", name="Port of Felixstowe", country="United Kingdom", region="Europe", latitude=51.9540, longitude=1.3510, marine_latitude=51.95, marine_longitude=1.60),
    MonitoredPort(unlocode="EGPSD", name="Port Said (Suez North)", country="Egypt", region="Middle East & North Africa", latitude=31.2653, longitude=32.3019, marine_latitude=31.50, marine_longitude=32.35),
    MonitoredPort(unlocode="AEJEA", name="Jebel Ali (Dubai)", country="UAE", region="Middle East & North Africa", latitude=24.9857, longitude=55.0273, marine_latitude=25.15, marine_longitude=54.85),
    MonitoredPort(unlocode="INNSA", name="Nhava Sheva (Mumbai)", country="India", region="South Asia", latitude=18.9499, longitude=72.9512, marine_latitude=18.90, marine_longitude=72.60),
    MonitoredPort(unlocode="LKCMB", name="Port of Colombo", country="Sri Lanka", region="South Asia", latitude=6.9530, longitude=79.8442, marine_latitude=6.95, marine_longitude=79.60),
    MonitoredPort(unlocode="KRPUS", name="Port of Busan", country="South Korea", region="East Asia", latitude=35.1028, longitude=129.0403, marine_latitude=35.00, marine_longitude=129.20),
    MonitoredPort(unlocode="JPTYO", name="Port of Tokyo", country="Japan", region="East Asia", latitude=35.6167, longitude=139.7764, marine_latitude=35.20, marine_longitude=139.95),
    MonitoredPort(unlocode="TWKHH", name="Port of Kaohsiung", country="Taiwan", region="East Asia", latitude=22.6163, longitude=120.2656, marine_latitude=22.55, marine_longitude=120.10),
    MonitoredPort(unlocode="USLAX", name="Port of Los Angeles", country="United States", region="North America", latitude=33.7405, longitude=-118.2720, marine_latitude=33.65, marine_longitude=-118.45),
    MonitoredPort(unlocode="USSAV", name="Port of Savannah", country="United States", region="North America", latitude=32.1296, longitude=-81.1407, marine_latitude=31.95, marine_longitude=-80.60),
    MonitoredPort(unlocode="CAVAN", name="Port of Vancouver", country="Canada", region="North America", latitude=49.2888, longitude=-123.1111, marine_latitude=49.20, marine_longitude=-123.60),
    MonitoredPort(unlocode="PAPTY", name="Port of Balboa (Panama)", country="Panama", region="Latin America", latitude=8.9500, longitude=-79.5667, marine_latitude=8.70, marine_longitude=-79.55),
    MonitoredPort(unlocode="BRSSZ", name="Port of Santos", country="Brazil", region="Latin America", latitude=-23.9608, longitude=-46.3336, marine_latitude=-24.15, marine_longitude=-46.20),
    MonitoredPort(unlocode="ZADUR", name="Port of Durban", country="South Africa", region="Africa", latitude=-29.8719, longitude=31.0289, marine_latitude=-29.90, marine_longitude=31.25),
    MonitoredPort(unlocode="AUSYD", name="Port of Sydney (Botany)", country="Australia", region="Oceania", latitude=-33.9710, longitude=151.2130, marine_latitude=-34.02, marine_longitude=151.40),
    MonitoredPort(unlocode="MAPTM", name="Port of Tanger-Med", country="Morocco", region="Middle East & North Africa", latitude=35.8903, longitude=-5.4979, marine_latitude=35.96, marine_longitude=-5.45),
    MonitoredPort(unlocode="ITGOA", name="Port of Genoa", country="Italy", region="Europe", latitude=44.4056, longitude=8.9463, marine_latitude=44.28, marine_longitude=8.88),
    MonitoredPort(unlocode="NGAPP", name="Port of Lagos (Apapa)", country="Nigeria", region="Africa", latitude=6.4474, longitude=3.3623, marine_latitude=6.28, marine_longitude=3.40),
    MonitoredPort(unlocode="MXZLO", name="Port of Manzanillo", country="Mexico", region="Latin America", latitude=19.0514, longitude=-104.3188, marine_latitude=18.95, marine_longitude=-104.45),
    MonitoredPort(unlocode="USNYC", name="Port of New York / Newark", country="United States", region="North America", latitude=40.6681, longitude=-74.0451, marine_latitude=40.48, marine_longitude=-73.78),
    MonitoredPort(unlocode="IDTPP", name="Port of Tanjung Priok (Jakarta)", country="Indonesia", region="Southeast Asia", latitude=-6.1025, longitude=106.8810, marine_latitude=-5.92, marine_longitude=106.88),
    MonitoredPort(unlocode="VNSGN", name="Port of Ho Chi Minh (Cat Lai)", country="Vietnam", region="Southeast Asia", latitude=10.7610, longitude=106.7940, marine_latitude=10.30, marine_longitude=107.15),
    MonitoredPort(unlocode="MYPKG", name="Port Klang", country="Malaysia", region="Southeast Asia", latitude=2.9990, longitude=101.3920, marine_latitude=2.95, marine_longitude=101.10),
    MonitoredPort(unlocode="INMAA", name="Port of Chennai", country="India", region="South Asia", latitude=13.0844, longitude=80.2990, marine_latitude=13.08, marine_longitude=80.55),
    MonitoredPort(unlocode="SAJED", name="Jeddah Islamic Port", country="Saudi Arabia", region="Middle East & North Africa", latitude=21.4858, longitude=39.1725, marine_latitude=21.45, marine_longitude=38.85),
    MonitoredPort(unlocode="GRPIR", name="Port of Piraeus (Athens)", country="Greece", region="Europe", latitude=37.9420, longitude=23.6465, marine_latitude=37.82, marine_longitude=23.58),
    MonitoredPort(unlocode="ESVLC", name="Port of Valencia", country="Spain", region="Europe", latitude=39.4420, longitude=-0.3160, marine_latitude=39.42, marine_longitude=-0.05),
    MonitoredPort(unlocode="USHOU", name="Port of Houston", country="United States", region="North America", latitude=29.7355, longitude=-95.2650, marine_latitude=29.10, marine_longitude=-94.75),
    MonitoredPort(unlocode="PECLL", name="Port of Callao (Lima)", country="Peru", region="Latin America", latitude=-12.0540, longitude=-77.1430, marine_latitude=-12.10, marine_longitude=-77.45),
    MonitoredPort(unlocode="NZAKL", name="Port of Auckland", country="New Zealand", region="Oceania", latitude=-36.8425, longitude=174.7730, marine_latitude=-36.60, marine_longitude=175.05),
)

PORTS_BY_CODE: dict[str, MonitoredPort] = {p.unlocode: p for p in MONITORED_PORTS}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class FetchResult:
    """Normalized outcome from a single connector fetch attempt."""

    items: list[Any]
    provenance: Provenance


class SimpleTTLCache:
    """Lightweight in-memory TTL cache to avoid hammering public APIs."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str, ttl_seconds: int) -> Any | None:
        entry = self._store.get(key)
        if not entry:
            return None
        ts, value = entry
        if (time.monotonic() - ts) > ttl_seconds:
            return None
        return value

    def get_stale(self, key: str) -> Any | None:
        entry = self._store.get(key)
        return entry[1] if entry else None

    def set(self, key: str, value: Any) -> None:
        self._store[key] = (time.monotonic(), value)

    def clear(self) -> None:
        self._store.clear()


def build_http_client(timeout_seconds: float | None = None) -> httpx.AsyncClient:
    settings = get_settings()
    ssl_context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    return httpx.AsyncClient(
        timeout=httpx.Timeout(timeout_seconds or settings.http_timeout_seconds),
        headers={"User-Agent": settings.http_user_agent},
        verify=ssl_context,
        follow_redirects=True,
    )


def mark_cached_provenance(provenance: Provenance, note: str | None = None, status: str = "cached", error_message: str | None = None) -> Provenance:
    """Clone provenance metadata and flag it honestly as cached."""
    return provenance.model_copy(
        update={
            "status": status,
            "cached": True,
            "note": note or provenance.note,
            "error_message": error_message or provenance.error_message,
        }
    )


def safe_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        num = float(value)
        if num != num:  # NaN guard
            return None
        return num
    except (TypeError, ValueError):
        return None


def safe_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
