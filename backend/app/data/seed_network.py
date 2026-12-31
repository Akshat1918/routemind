"""Verified UN/LOCODE & IATA global supply nodes, multi-modal lanes, BOM dependencies, and starter sample shipments.

Provenance honesty:
- Node locations (lat/lon, UN/LOCODE, IATA) are verified real-world hubs (`badge='REF'`).
- Lane distances are computed via Haversine great-circle / realistic maritime waypoint polylines (`badge='REF'`).
- Lane unit rates, capacities, reliability scores, BOM dependencies, and starter sample orders are
  transparent parametric baseline estimates (`badge='MODEL'`) so the system works out of the box without
  private carrier contracts. Users can upload their own real CSV/JSON shipments (`badge='USER'`).
"""

import json
import math
from typing import Any

from sqlalchemy.orm import Session

from app.connectors.base import MONITORED_PORTS
from app.models import ShipmentOrder, SupplyDependency, SupplyNode, TransportLane


def haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Great-circle distance in kilometers between two (lon, lat) coordinates."""
    r = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def polyline_distance_km(points: list[list[float]]) -> float:
    """Total distance in km along an ordered [[lon, lat], ...] polyline."""
    if len(points) < 2:
        return 0.0
    total = 0.0
    for i in range(len(points) - 1):
        total += haversine_km(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1])
    return round(total, 1)


def _build_nodes() -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    # 1. All 19 verified UN/LOCODE maritime ports from Phase 1 live Open-Meteo monitoring
    for p in MONITORED_PORTS:
        nodes.append(
            {
                "code": p.unlocode,
                "name": p.name,
                "node_type": "port",
                "tier": 0,
                "country": p.country,
                "region": p.region,
                "latitude": p.latitude,
                "longitude": p.longitude,
                "modes": ["ocean", "road", "rail"] if p.unlocode in {"NLRTM", "DEHAM", "BEANR", "USLAX", "USSAV", "CAVAN", "CNSHA"} else ["ocean", "road"],
                "supports_cold_chain": True,
                "supports_hazmat": True,
                "dwell_hours": 24.0,
                "reliability_score": 0.93 if p.unlocode in {"SGSIN", "NLRTM", "KRPUS", "JPTYO", "DEHAM"} else 0.89,
                "badge": "REF",
                "source_note": "Verified UN/LOCODE port coordinates (monitored live by Open-Meteo).",
            }
        )

    # 2. Additional verified IATA air cargo hubs, Eurasian rail hubs, suppliers, factory, DC
    extra_nodes: list[dict[str, Any]] = [
        {"code": "FRA", "name": "Frankfurt Air Cargo Hub", "node_type": "air_hub", "tier": 0, "country": "Germany", "region": "Europe", "latitude": 50.0379, "longitude": 8.5622, "modes": ["air", "road", "rail"], "dwell_hours": 8.0, "reliability_score": 0.96, "badge": "REF", "source_note": "IATA FRA cargo hub coordinates."},
        {"code": "DXB", "name": "Dubai Air Cargo (DXB/DWC)", "node_type": "air_hub", "tier": 0, "country": "UAE", "region": "Middle East & North Africa", "latitude": 25.2532, "longitude": 55.3657, "modes": ["air", "road"], "dwell_hours": 7.0, "reliability_score": 0.95, "badge": "REF", "source_note": "IATA DXB cargo hub coordinates."},
        {"code": "HKG", "name": "Hong Kong Intl Air Cargo", "node_type": "air_hub", "tier": 0, "country": "Hong Kong", "region": "East Asia", "latitude": 22.3080, "longitude": 113.9185, "modes": ["air", "road", "ocean"], "dwell_hours": 6.5, "reliability_score": 0.96, "badge": "REF", "source_note": "IATA HKG cargo hub coordinates."},
        {"code": "ORD", "name": "Chicago O'Hare Air/Rail Hub", "node_type": "air_hub", "tier": 0, "country": "United States", "region": "North America", "latitude": 41.9742, "longitude": -87.9073, "modes": ["air", "rail", "road"], "dwell_hours": 8.0, "reliability_score": 0.94, "badge": "REF", "source_note": "IATA ORD intermodal hub coordinates."},
        {"code": "XIY", "name": "Xi'an Eurasian Rail Terminal", "node_type": "rail_hub", "tier": 0, "country": "China", "region": "East Asia", "latitude": 34.3416, "longitude": 108.9398, "modes": ["rail", "road"], "dwell_hours": 14.0, "reliability_score": 0.88, "badge": "REF", "source_note": "China-Europe Railway Express gateway."},
        {"code": "ALA", "name": "Almaty Rail Interchange", "node_type": "rail_hub", "tier": 0, "country": "Kazakhstan", "region": "Central Asia", "latitude": 43.2389, "longitude": 76.8897, "modes": ["rail", "road"], "dwell_hours": 16.0, "reliability_score": 0.85, "badge": "REF", "source_note": "Middle Corridor / Eurasian rail interchange."},
        {"code": "WAW", "name": "Warsaw Rail & DC Hub", "node_type": "dc", "tier": -1, "country": "Poland", "region": "Europe", "latitude": 52.2297, "longitude": 21.0122, "modes": ["rail", "road", "air"], "dwell_hours": 10.0, "reliability_score": 0.91, "badge": "REF", "source_note": "Central European rail & distribution hub."},
        {"code": "SUP-TWN", "name": "Hsinchu Fab Cluster (Tier-2)", "node_type": "supplier", "tier": 2, "country": "Taiwan", "region": "East Asia", "latitude": 24.8138, "longitude": 120.9675, "modes": ["road", "air"], "dwell_hours": 10.0, "reliability_score": 0.95, "badge": "REF", "source_note": "Real semiconductor cluster location; BOM edges are MODEL."},
        {"code": "SUP-IND", "name": "Hyderabad Pharma API Cluster (Tier-2)", "node_type": "supplier", "tier": 2, "country": "India", "region": "South Asia", "latitude": 17.3850, "longitude": 78.4867, "modes": ["road", "air", "rail"], "dwell_hours": 10.0, "reliability_score": 0.91, "badge": "REF", "source_note": "Real pharma API cluster location; BOM edges are MODEL."},
        {"code": "FAC-DEU", "name": "Munich Assembly Plant (Tier-1)", "node_type": "factory", "tier": 1, "country": "Germany", "region": "Europe", "latitude": 48.1351, "longitude": 11.5820, "modes": ["road", "rail"], "dwell_hours": 12.0, "reliability_score": 0.94, "badge": "REF", "source_note": "Real industrial location; BOM edges are MODEL."},
        {"code": "DC-USW", "name": "Inland Empire Regional DC", "node_type": "dc", "tier": -1, "country": "United States", "region": "North America", "latitude": 34.0522, "longitude": -117.6509, "modes": ["road", "rail"], "dwell_hours": 8.0, "reliability_score": 0.95, "badge": "REF", "source_note": "Major US West Coast logistics cluster."},
        {"code": "CDG", "name": "Paris CDG Air Cargo Hub", "node_type": "air_hub", "tier": 0, "country": "France", "region": "Europe", "latitude": 49.0097, "longitude": 2.5479, "modes": ["air", "road", "rail"], "dwell_hours": 7.5, "reliability_score": 0.95, "badge": "REF", "source_note": "IATA CDG cargo hub coordinates."},
        {"code": "NRT", "name": "Tokyo Narita Air Cargo", "node_type": "air_hub", "tier": 0, "country": "Japan", "region": "East Asia", "latitude": 35.7720, "longitude": 140.3929, "modes": ["air", "road"], "dwell_hours": 7.0, "reliability_score": 0.96, "badge": "REF", "source_note": "IATA NRT cargo hub coordinates."},
        {"code": "IST", "name": "Istanbul Air & Rail Bridge", "node_type": "air_hub", "tier": 0, "country": "Turkey", "region": "Europe / Middle East", "latitude": 41.2753, "longitude": 28.7519, "modes": ["air", "rail", "road"], "dwell_hours": 8.0, "reliability_score": 0.93, "badge": "REF", "source_note": "IATA IST intercontinental cargo hub."},
        {"code": "JNB", "name": "Johannesburg Inland Hub", "node_type": "rail_hub", "tier": 0, "country": "South Africa", "region": "Africa", "latitude": -26.2041, "longitude": 28.0473, "modes": ["rail", "road", "air"], "dwell_hours": 11.0, "reliability_score": 0.89, "badge": "REF", "source_note": "Southern Africa rail & air cargo gateway."},
    ]
    for n in extra_nodes:
        n.setdefault("supports_cold_chain", True)
        n.setdefault("supports_hazmat", True)
        nodes.append(n)
    return nodes


_NODE_COORDS: dict[str, tuple[float, float]] = {
    n["code"]: (n["longitude"], n["latitude"]) for n in _build_nodes()
}

# Parametric mode baselines (clearly documented MODEL estimates)
_MODE_DEFAULTS: dict[str, dict[str, float]] = {
    "ocean": {"speed_kmh": 34.0, "rate": 0.022, "capacity": 1800.0},   # ~18.4 knots container ship
    "air": {"speed_kmh": 780.0, "rate": 0.68, "capacity": 110.0},      # widebody freighter
    "rail": {"speed_kmh": 52.0, "rate": 0.075, "capacity": 650.0},     # intermodal freight train
    "road": {"speed_kmh": 68.0, "rate": 0.14, "capacity": 280.0},      # HGV corridor feeder
}


def _lane(
    lane_id: str,
    origin: str,
    dest: str,
    mode: str,
    corridor: str,
    via: list[list[float]] | None = None,
    *,
    bidirectional: bool = True,
    rate_mult: float = 1.0,
    capacity: float | None = None,
    utilization_pct: float = 64.0,
    cold_chain: bool = True,
    hazmat: bool = True,
    reliability: float = 0.92,
) -> list[dict[str, Any]]:
    o_pt = list(_NODE_COORDS[origin])
    d_pt = list(_NODE_COORDS[dest])
    pts = [o_pt, *(via or []), d_pt]
    dist_km = polyline_distance_km(pts)
    cfg = _MODE_DEFAULTS[mode]
    out = [
        {
            "id": lane_id,
            "origin_code": origin,
            "dest_code": dest,
            "mode": mode,
            "corridor_name": corridor,
            "distance_km": dist_km,
            "avg_speed_kmh": cfg["speed_kmh"],
            "base_rate_usd_per_tonne_km": round(cfg["rate"] * rate_mult, 4),
            "capacity_tonnes": capacity if capacity is not None else cfg["capacity"],
            "utilization_pct": utilization_pct,
            "supports_cold_chain": cold_chain,
            "supports_hazmat": hazmat,
            "reliability_score": reliability,
            "waypoints": pts,
            "badge": "MODEL",
        }
    ]
    if bidirectional:
        rev_pts = list(reversed(pts))
        out.append(
            {
                **out[0],
                "id": f"{lane_id}-REV",
                "origin_code": dest,
                "dest_code": origin,
                "waypoints": rev_pts,
            }
        )
    return out


def _build_lanes() -> list[dict[str, Any]]:
    lanes: list[dict[str, Any]] = []

    # ---- OCEAN CORRIDORS (with realistic maritime waypoints) ----
    lanes += _lane("OCN-SHA-SIN", "CNSHA", "SGSIN", "ocean", "East Asia – Malacca Feeder", via=[[120.5, 22.0], [113.5, 11.0]], utilization_pct=72.0, reliability=0.93)
    lanes += _lane("OCN-SHA-PUS", "CNSHA", "KRPUS", "ocean", "Yellow Sea Loop", via=[[125.0, 33.2]], utilization_pct=60.0, reliability=0.94)
    lanes += _lane("OCN-PUS-TYO", "KRPUS", "JPTYO", "ocean", "Korea Strait – Pacific", via=[[134.5, 33.0]], utilization_pct=58.0, reliability=0.95)
    lanes += _lane("OCN-SHA-KHH", "CNSHA", "TWKHH", "ocean", "Taiwan Strait Maritime", utilization_pct=66.0, reliability=0.92)
    lanes += _lane("OCN-KHH-SIN", "TWKHH", "SGSIN", "ocean", "South China Sea Mainline", via=[[114.0, 12.0]], utilization_pct=70.0, reliability=0.91)
    lanes += _lane("OCN-SIN-CMB", "SGSIN", "LKCMB", "ocean", "Strait of Malacca – Bay of Bengal", via=[[98.0, 5.5]], utilization_pct=74.0, reliability=0.92)
    lanes += _lane("OCN-CMB-NSA", "LKCMB", "INNSA", "ocean", "Arabian Sea Feeder", via=[[75.0, 9.0]], utilization_pct=62.0, reliability=0.90)
    lanes += _lane("OCN-CMB-JEA", "LKCMB", "AEJEA", "ocean", "Indian Ocean – Hormuz", via=[[64.0, 15.0], [58.5, 23.0], [56.3, 26.5]], utilization_pct=68.0, reliability=0.90)
    lanes += _lane("OCN-NSA-JEA", "INNSA", "AEJEA", "ocean", "West India – Gulf Express", via=[[62.0, 22.8], [56.3, 26.4]], utilization_pct=65.0, reliability=0.91)

    # Suez Canal Corridor (CMB/JEA -> EGPSD -> NLRTM/DEHAM)
    lanes += _lane("OCN-CMB-SUEZ", "LKCMB", "EGPSD", "ocean", "Bab-el-Mandeb – Red Sea – Suez Canal", via=[[51.0, 12.0], [43.4, 12.6], [39.0, 20.0], [33.0, 29.5]], utilization_pct=79.0, reliability=0.84)
    lanes += _lane("OCN-JEA-SUEZ", "AEJEA", "EGPSD", "ocean", "Gulf – Arabian Sea – Suez Canal", via=[[59.8, 22.4], [51.0, 12.2], [43.4, 12.6], [39.0, 20.0], [33.0, 29.5]], utilization_pct=73.0, reliability=0.85)
    lanes += _lane("OCN-SUEZ-RTM", "EGPSD", "NLRTM", "ocean", "Mediterranean – Gibraltar – North Sea", via=[[15.0, 36.2], [-5.5, 35.9], [-9.8, 39.0], [-4.8, 48.5], [1.5, 51.0]], utilization_pct=76.0, reliability=0.91)
    lanes += _lane("OCN-SUEZ-HAM", "EGPSD", "DEHAM", "ocean", "Mediterranean – North Sea – Elbe", via=[[15.0, 36.2], [-5.5, 35.9], [-9.8, 39.0], [-4.8, 48.5], [4.5, 53.6]], utilization_pct=71.0, reliability=0.90)

    # Cape of Good Hope Diversion Corridor (critical alternate when Suez is blocked!)
    lanes += _lane("OCN-SIN-DUR", "SGSIN", "ZADUR", "ocean", "South Indian Ocean – Cape Route", via=[[78.0, -8.0], [52.0, -24.0]], utilization_pct=52.0, reliability=0.91)
    lanes += _lane("OCN-CMB-DUR", "LKCMB", "ZADUR", "ocean", "Indian Ocean – Durban Corridor", via=[[63.0, -10.0], [45.0, -24.0]], utilization_pct=48.0, reliability=0.91)
    lanes += _lane("OCN-DUR-RTM", "ZADUR", "NLRTM", "ocean", "Cape of Good Hope – Atlantic – Rotterdam", via=[[18.4, -34.8], [5.0, -18.0], [-16.0, 10.0], [-15.0, 32.0], [-5.0, 48.5], [1.5, 51.0]], utilization_pct=56.0, reliability=0.90)
    lanes += _lane("OCN-DUR-SSZ", "ZADUR", "BRSSZ", "ocean", "South Atlantic Bridge", via=[[18.0, -34.6], [-18.0, -30.0]], utilization_pct=44.0, reliability=0.90)
    lanes += _lane("OCN-SSZ-RTM", "BRSSZ", "NLRTM", "ocean", "South America – Europe Mainline", via=[[-35.0, -6.0], [-16.0, 18.0], [-5.0, 48.5], [1.5, 51.0]], utilization_pct=61.0, reliability=0.91)

    # North Europe Intra-Port Feeders
    lanes += _lane("OCN-RTM-HAM", "NLRTM", "DEHAM", "ocean", "North Sea Short-Sea Feeder", via=[[6.5, 53.7]], utilization_pct=55.0, reliability=0.95)
    lanes += _lane("OCN-RTM-ANR", "NLRTM", "BEANR", "ocean", "Rhine-Scheldt Shuttle", utilization_pct=50.0, reliability=0.96)
    lanes += _lane("OCN-RTM-FXT", "NLRTM", "GBFXT", "ocean", "North Sea UK Shuttle", utilization_pct=54.0, reliability=0.95)

    # Trans-Pacific & Trans-Atlantic & Panama
    lanes += _lane("OCN-SHA-LAX", "CNSHA", "USLAX", "ocean", "Trans-Pacific Express", via=[[145.0, 36.0], [-170.0, 39.0], [-140.0, 36.0]], utilization_pct=78.0, reliability=0.89)
    lanes += _lane("OCN-TYO-LAX", "JPTYO", "USLAX", "ocean", "North Pacific Mainline", via=[[170.0, 40.0], [-145.0, 37.0]], utilization_pct=67.0, reliability=0.92)
    lanes += _lane("OCN-PUS-VAN", "KRPUS", "CAVAN", "ocean", "Great Circle Pacific – Vancouver", via=[[165.0, 47.0], [-150.0, 50.0]], utilization_pct=62.0, reliability=0.93)
    lanes += _lane("OCN-LAX-PTY", "USLAX", "PAPTY", "ocean", "Pacific Coast – Panama Canal", via=[[-108.0, 18.0], [-90.0, 10.0]], utilization_pct=69.0, reliability=0.88)
    lanes += _lane("OCN-PTY-SAV", "PAPTY", "USSAV", "ocean", "Panama – Caribbean – US East Coast", via=[[-79.9, 9.4], [-74.5, 20.5], [-78.5, 28.0]], utilization_pct=72.0, reliability=0.89)
    lanes += _lane("OCN-RTM-SAV", "NLRTM", "USSAV", "ocean", "Trans-Atlantic South", via=[[-5.0, 48.5], [-40.0, 40.0], [-68.0, 34.0]], utilization_pct=63.0, reliability=0.92)
    lanes += _lane("OCN-SSZ-SAV", "BRSSZ", "USSAV", "ocean", "Americas Coastal", via=[[-38.0, -5.0], [-62.0, 16.0], [-74.0, 26.0]], utilization_pct=52.0, reliability=0.90)

    # New strategic global ports (Oceania, Mediterranean, Gibraltar, West Africa, Mexico, US Northeast)
    lanes += _lane("OCN-SIN-SYD", "SGSIN", "AUSYD", "ocean", "Singapore – Australia Express", via=[[115.0, -8.5], [112.0, -24.0], [116.0, -35.5], [142.0, -39.0]], utilization_pct=58.0, reliability=0.93)
    lanes += _lane("OCN-SYD-LAX", "AUSYD", "USLAX", "ocean", "Trans-Pacific South – Oceania", via=[[174.0, -22.0], [-155.0, 4.0], [-132.0, 24.0]], utilization_pct=54.0, reliability=0.91)
    lanes += _lane("OCN-SUEZ-GOA", "EGPSD", "ITGOA", "ocean", "Eastern Med – Genoa Trunk", via=[[19.0, 35.8], [15.5, 38.2]], utilization_pct=64.0, reliability=0.92)
    lanes += _lane("OCN-GOA-TNG", "ITGOA", "MAPTM", "ocean", "Western Med – Gibraltar", via=[[4.0, 40.2]], utilization_pct=59.0, reliability=0.93)
    lanes += _lane("OCN-TNG-RTM", "MAPTM", "NLRTM", "ocean", "Gibraltar – North Europe", via=[[-9.8, 39.2], [-4.8, 48.5], [1.5, 51.0]], utilization_pct=67.0, reliability=0.93)
    lanes += _lane("OCN-TNG-APP", "MAPTM", "NGAPP", "ocean", "West Africa Coastal Trunk", via=[[-16.8, 22.0], [-17.5, 13.0], [-6.0, 4.0]], utilization_pct=52.0, reliability=0.86)
    lanes += _lane("OCN-APP-DUR", "NGAPP", "ZADUR", "ocean", "Gulf of Guinea – Cape – Durban", via=[[5.0, -5.0], [11.0, -20.0], [18.4, -34.8]], utilization_pct=47.0, reliability=0.88)
    lanes += _lane("OCN-LAX-ZLO", "USLAX", "MXZLO", "ocean", "North America Pacific Coastal", via=[[-114.0, 25.0]], utilization_pct=61.0, reliability=0.92)
    lanes += _lane("OCN-ZLO-PTY", "MXZLO", "PAPTY", "ocean", "Mexico – Panama Canal Feeder", via=[[-93.0, 12.5]], utilization_pct=58.0, reliability=0.90)
    lanes += _lane("OCN-SAV-NYC", "USSAV", "USNYC", "ocean", "US East Coast Mainline", via=[[-74.5, 35.5]], utilization_pct=69.0, reliability=0.94)
    lanes += _lane("OCN-RTM-NYC", "NLRTM", "USNYC", "ocean", "North Atlantic Express", via=[[-5.0, 49.0], [-36.0, 46.5], [-62.0, 42.5]], utilization_pct=71.0, reliability=0.93)
    lanes += _lane("OCN-TNG-NYC", "MAPTM", "USNYC", "ocean", "Med – US East Coast Direct", via=[[-32.0, 36.5], [-58.0, 38.5]], utilization_pct=63.0, reliability=0.92)
    lanes += _lane("RAIL-NYC-ORD", "USNYC", "ORD", "rail", "US Northeast – Midwest Rail", utilization_pct=65.0, reliability=0.93)
    lanes += _lane("RAIL-GOA-FAC", "ITGOA", "FAC-DEU", "rail", "Alpine Gotthard Freight Rail", utilization_pct=60.0, reliability=0.94)
    lanes += _lane("RAIL-GOA-FRA", "ITGOA", "FRA", "rail", "Med-Rhine Intermodal Rail", utilization_pct=57.0, reliability=0.94)

    # Expanded global spots (SE Asia, East India, Red Sea, East/West Med, US Gulf, Peru, NZ, Air/Rail bridges)
    lanes += _lane("OCN-SIN-TPP", "SGSIN", "IDTPP", "ocean", "Java Sea Feeder", via=[[105.5, -2.5]], utilization_pct=63.0, reliability=0.91)
    lanes += _lane("OCN-TPP-SYD", "IDTPP", "AUSYD", "ocean", "Indonesia – Australia Mainline", via=[[114.0, -21.0], [115.0, -35.5], [142.0, -39.0]], utilization_pct=54.0, reliability=0.92)
    lanes += _lane("OCN-SIN-SGN", "SGSIN", "VNSGN", "ocean", "South China Sea Feeder", via=[[106.5, 6.0]], utilization_pct=66.0, reliability=0.92)
    lanes += _lane("OCN-SGN-KHH", "VNSGN", "TWKHH", "ocean", "Indochina – Taiwan Shuttle", via=[[114.0, 16.5]], utilization_pct=61.0, reliability=0.91)
    lanes += _lane("OCN-SIN-PKG", "SGSIN", "MYPKG", "ocean", "Malacca Shuttle", utilization_pct=68.0, reliability=0.94)
    lanes += _lane("OCN-PKG-CMB", "MYPKG", "LKCMB", "ocean", "Malacca – Sri Lanka Express", via=[[92.0, 6.0]], utilization_pct=65.0, reliability=0.92)
    lanes += _lane("OCN-PKG-MAA", "MYPKG", "INMAA", "ocean", "Bay of Bengal Trunk", via=[[91.0, 9.0]], utilization_pct=60.0, reliability=0.90)
    lanes += _lane("OCN-MAA-CMB", "INMAA", "LKCMB", "ocean", "Coromandel – Colombo Feeder", via=[[81.5, 9.0]], utilization_pct=57.0, reliability=0.91)
    lanes += _lane("OCN-CMB-JED", "LKCMB", "SAJED", "ocean", "Arabian Sea – Red Sea", via=[[55.0, 12.0], [43.4, 12.6]], utilization_pct=70.0, reliability=0.84)
    lanes += _lane("OCN-JED-SUEZ", "SAJED", "EGPSD", "ocean", "Red Sea – Suez North", via=[[34.0, 27.8]], utilization_pct=72.0, reliability=0.86)
    lanes += _lane("OCN-SUEZ-PIR", "EGPSD", "GRPIR", "ocean", "Levant – Aegean Feeder", via=[[27.5, 34.5]], utilization_pct=63.0, reliability=0.92)
    lanes += _lane("OCN-PIR-GOA", "GRPIR", "ITGOA", "ocean", "Adriatic – Ligurian Sea", via=[[18.5, 36.5], [14.5, 39.2]], utilization_pct=59.0, reliability=0.92)
    lanes += _lane("OCN-GOA-VLC", "ITGOA", "ESVLC", "ocean", "West Med Express", via=[[4.5, 41.2]], utilization_pct=58.0, reliability=0.93)
    lanes += _lane("OCN-VLC-TNG", "ESVLC", "MAPTM", "ocean", "Iberia – Gibraltar Shuttle", via=[[-2.5, 36.4]], utilization_pct=60.0, reliability=0.94)
    lanes += _lane("OCN-PTY-HOU", "PAPTY", "USHOU", "ocean", "Panama – Gulf of Mexico", via=[[-81.0, 14.0], [-86.5, 22.5]], utilization_pct=62.0, reliability=0.90)
    lanes += _lane("OCN-HOU-SAV", "USHOU", "USSAV", "ocean", "Gulf – Florida – Atlantic", via=[[-82.5, 24.2], [-79.2, 27.5]], utilization_pct=58.0, reliability=0.92)
    lanes += _lane("OCN-PTY-CLL", "PAPTY", "PECLL", "ocean", "Andean Pacific Coastal", via=[[-81.5, -2.5]], utilization_pct=54.0, reliability=0.89)
    lanes += _lane("OCN-ZLO-CLL", "MXZLO", "PECLL", "ocean", "LatAm West Coast Express", via=[[-94.0, 4.0]], utilization_pct=51.0, reliability=0.89)
    lanes += _lane("OCN-SYD-AKL", "AUSYD", "NZAKL", "ocean", "Tasman Sea Shuttle", via=[[163.0, -36.5]], utilization_pct=52.0, reliability=0.94)
    lanes += _lane("OCN-AKL-LAX", "NZAKL", "USLAX", "ocean", "Oceania – California Pacific", via=[[-165.0, -10.0], [-142.0, 14.0]], utilization_pct=49.0, reliability=0.91)
    lanes += _lane("AIR-CDG-FRA", "CDG", "FRA", "air", "Paris-Frankfurt Cargo Shuttle", hazmat=False, utilization_pct=55.0, reliability=0.97)
    lanes += _lane("AIR-CDG-NYC", "CDG", "USNYC", "air", "Trans-Atlantic Paris-NYC Air", hazmat=False, utilization_pct=66.0, reliability=0.96)
    lanes += _lane("AIR-IST-FRA", "IST", "FRA", "air", "Istanbul-Frankfurt Air Bridge", hazmat=True, utilization_pct=60.0, reliability=0.95)
    lanes += _lane("AIR-IST-DXB", "IST", "DXB", "air", "Bosphorus-Gulf Air Express", hazmat=True, utilization_pct=62.0, reliability=0.95)
    lanes += _lane("AIR-NRT-LAX", "NRT", "USLAX", "air", "Narita-Los Angeles Freighter", hazmat=True, utilization_pct=68.0, reliability=0.96)
    lanes += _lane("AIR-NRT-HKG", "NRT", "HKG", "air", "Japan-HK Semiconductor Air", hazmat=True, utilization_pct=61.0, reliability=0.96)
    lanes += _lane("RAIL-DUR-JNB", "ZADUR", "JNB", "rail", "Natal Corridor Rail", utilization_pct=64.0, reliability=0.86)
    lanes += _lane("RAIL-IST-WAW", "IST", "WAW", "rail", "Balkan-Poland Freight Rail", utilization_pct=52.0, reliability=0.89)
    lanes += _lane("RAIL-HOU-ORD", "USHOU", "ORD", "rail", "US Gulf-Midwest Rail Spine", utilization_pct=61.0, reliability=0.92)
    lanes += _lane("RD-TYO-NRT", "JPTYO", "NRT", "road", "Tokyo Bay-Narita Drayage", utilization_pct=58.0, reliability=0.96)
    lanes += _lane("RD-SUPIND-MAA", "SUP-IND", "INMAA", "road", "Deccan-Chennai Express", utilization_pct=56.0, reliability=0.91)

    # ---- AIR CARGO CORRIDORS (fast, expensive, high CO2e; some hazmat-restricted!) ----
    lanes += _lane("AIR-HKG-FRA", "HKG", "FRA", "air", "Asia-Europe Air Freighter", hazmat=False, utilization_pct=71.0, reliability=0.96)
    lanes += _lane("AIR-HKG-DXB", "HKG", "DXB", "air", "South Asia Air Bridge", hazmat=True, utilization_pct=66.0, reliability=0.95)
    lanes += _lane("AIR-DXB-FRA", "DXB", "FRA", "air", "Gulf-Europe Air Express", hazmat=True, utilization_pct=68.0, reliability=0.96)
    lanes += _lane("AIR-SIN-FRA", "SGSIN", "FRA", "air", "Singapore-Frankfurt Pharma Air", hazmat=False, utilization_pct=64.0, reliability=0.96)
    lanes += _lane("AIR-NSA-DXB", "INNSA", "DXB", "air", "India-Dubai Air Shuttle", hazmat=False, utilization_pct=59.0, reliability=0.94)
    lanes += _lane("AIR-HKG-LAX", "HKG", "USLAX", "air", "Trans-Pacific Cargo Flight", hazmat=False, utilization_pct=75.0, reliability=0.95)
    lanes += _lane("AIR-TYO-ORD", "JPTYO", "ORD", "air", "Tokyo-Chicago Freighter", hazmat=True, utilization_pct=61.0, reliability=0.95)
    lanes += _lane("AIR-FRA-ORD", "FRA", "ORD", "air", "Trans-Atlantic Air Bridge", hazmat=False, utilization_pct=63.0, reliability=0.96)
    lanes += _lane("AIR-DXB-WAW", "DXB", "WAW", "air", "Gulf-Central Europe Air", hazmat=True, utilization_pct=54.0, reliability=0.94)
    lanes += _lane("AIR-KHH-HKG", "TWKHH", "HKG", "air", "Taiwan-HK Semiconductor Air", hazmat=True, utilization_pct=60.0, reliability=0.96)
    lanes += _lane("AIR-SHA-HKG", "CNSHA", "HKG", "air", "East China Air Feeder", hazmat=True, utilization_pct=62.0, reliability=0.95)

    # ---- EURASIAN & NORTH AMERICAN RAIL CORRIDORS ----
    lanes += _lane("RAIL-SHA-XIY", "CNSHA", "XIY", "rail", "China Inland Express Rail", via=[[115.0, 33.5]], utilization_pct=60.0, reliability=0.92)
    lanes += _lane("RAIL-XIY-ALA", "XIY", "ALA", "rail", "Trans-Eurasian Westbound Rail", via=[[93.5, 42.8]], cold_chain=True, utilization_pct=58.0, reliability=0.87)
    lanes += _lane("RAIL-ALA-WAW", "ALA", "WAW", "rail", "Middle Corridor Rail Bridge", via=[[51.2, 43.6], [42.0, 42.2], [29.0, 45.2]], cold_chain=True, utilization_pct=54.0, reliability=0.84)
    lanes += _lane("RAIL-WAW-DEHAM", "WAW", "DEHAM", "rail", "Central EU Freight Rail", utilization_pct=52.0, reliability=0.93)
    lanes += _lane("RAIL-WAW-NLRTM", "WAW", "NLRTM", "rail", "EU East-West Rail Spine", utilization_pct=56.0, reliability=0.93)
    lanes += _lane("RAIL-WAW-FAC", "WAW", "FAC-DEU", "rail", "Poland-Bavaria Rail Link", utilization_pct=48.0, reliability=0.94)
    lanes += _lane("RAIL-LAX-ORD", "USLAX", "ORD", "rail", "US Intermodal Landbridge", via=[[-106.0, 35.1], [-94.6, 39.1]], utilization_pct=70.0, reliability=0.92)
    lanes += _lane("RAIL-VAN-ORD", "CAVAN", "ORD", "rail", "Canadian-US Midwest Rail", via=[[-114.0, 51.0], [-97.1, 49.9]], utilization_pct=55.0, reliability=0.91)
    lanes += _lane("RAIL-ORD-SAV", "ORD", "USSAV", "rail", "US Midwest-Southeast Rail", utilization_pct=58.0, reliability=0.92)
    lanes += _lane("RAIL-RTM-FRA", "NLRTM", "FRA", "rail", "Rhine Rail Corridor", utilization_pct=62.0, reliability=0.95)
    lanes += _lane("RAIL-FRA-FAC", "FRA", "FAC-DEU", "rail", "German Industrial Rail", utilization_pct=55.0, reliability=0.96)

    # ---- ROAD / INTERMODAL FEEDERS (connecting Suppliers, Factories, Air/Sea Hubs, DCs) ----
    lanes += _lane("RD-SUPTWN-KHH", "SUP-TWN", "TWKHH", "road", "Taiwan High-Speed Drayage", utilization_pct=52.0, reliability=0.96)
    lanes += _lane("RD-SUPTWN-HKG", "SUP-TWN", "HKG", "air", "Hsinchu-HK Direct Air Charter", hazmat=True, rate_mult=1.15, capacity=65.0, utilization_pct=55.0, reliability=0.95)
    lanes += _lane("RD-SUPIND-NSA", "SUP-IND", "INNSA", "road", "Deccan-Mumbai Reefer Highway", utilization_pct=60.0, reliability=0.90)
    lanes += _lane("RD-SUPIND-DXB", "SUP-IND", "DXB", "air", "Hyderabad-Dubai Pharma Air", hazmat=False, capacity=85.0, utilization_pct=57.0, reliability=0.95)
    lanes += _lane("RD-RTM-FAC", "NLRTM", "FAC-DEU", "road", "Benelux-Bavaria Truck Corridor", utilization_pct=58.0, reliability=0.93)
    lanes += _lane("RD-HAM-FAC", "DEHAM", "FAC-DEU", "road", "Elbe-Bavaria Autobahn Freight", utilization_pct=54.0, reliability=0.94)
    lanes += _lane("RD-ANR-FRA", "BEANR", "FRA", "road", "Antwerp-Frankfurt Feeder", utilization_pct=51.0, reliability=0.95)
    lanes += _lane("RD-DXB-JEA", "DXB", "AEJEA", "road", "Dubai Sea-Air Transfer", utilization_pct=45.0, reliability=0.97)
    lanes += _lane("RD-LAX-DC", "USLAX", "DC-USW", "road", "SoCal Port Drayage", utilization_pct=68.0, reliability=0.93)
    lanes += _lane("RD-ORD-DC", "ORD", "DC-USW", "rail", "Midwest-West Rail Replenishment", utilization_pct=50.0, reliability=0.92)
    lanes += _lane("RD-SHA-HKG", "CNSHA", "HKG", "road", "East-South China Express", utilization_pct=62.0, reliability=0.91)
    lanes += _lane("RD-FRA-WAW", "FRA", "WAW", "road", "Trans-German-Polish Highway", utilization_pct=53.0, reliability=0.94)

    return lanes


def _build_dependencies() -> list[dict[str, Any]]:
    return [
        {"id": "DEP-1", "upstream_code": "SUP-TWN", "downstream_code": "TWKHH", "component_name": "7nm/5nm Automotive SoC Wafers", "criticality": "critical", "daily_downtime_cost_usd": 45000.0},
        {"id": "DEP-2", "upstream_code": "TWKHH", "downstream_code": "CNSHA", "component_name": "Packaged Semiconductor Modules", "criticality": "critical", "daily_downtime_cost_usd": 52000.0},
        {"id": "DEP-3", "upstream_code": "CNSHA", "downstream_code": "EGPSD", "component_name": "Asia-EU Electronics Trunk", "criticality": "high", "daily_downtime_cost_usd": 38000.0},
        {"id": "DEP-4", "upstream_code": "EGPSD", "downstream_code": "NLRTM", "component_name": "Suez-Rotterdam Industrial Feed", "criticality": "high", "daily_downtime_cost_usd": 41000.0},
        {"id": "DEP-5", "upstream_code": "NLRTM", "downstream_code": "FAC-DEU", "component_name": "EV Powertrain & ECU Sub-assemblies", "criticality": "critical", "daily_downtime_cost_usd": 95000.0},
        {"id": "DEP-6", "upstream_code": "SUP-IND", "downstream_code": "INNSA", "component_name": "Sterile Oncology APIs", "criticality": "critical", "daily_downtime_cost_usd": 60000.0},
        {"id": "DEP-7", "upstream_code": "INNSA", "downstream_code": "AEJEA", "component_name": "Temperature-Controlled Pharma Trunk", "criticality": "high", "daily_downtime_cost_usd": 32000.0},
        {"id": "DEP-8", "upstream_code": "AEJEA", "downstream_code": "FRA", "component_name": "Cold-Chain EU Distribution Feed", "criticality": "high", "daily_downtime_cost_usd": 40000.0},
        {"id": "DEP-9", "upstream_code": "SGSIN", "downstream_code": "LKCMB", "component_name": "Malacca Transshipment Feed", "criticality": "medium", "daily_downtime_cost_usd": 18000.0},
        {"id": "DEP-10", "upstream_code": "USLAX", "downstream_code": "DC-USW", "component_name": "West Coast Retail & Consumer Stock", "criticality": "high", "daily_downtime_cost_usd": 35000.0},
        {"id": "DEP-11", "upstream_code": "PAPTY", "downstream_code": "USSAV", "component_name": "East Coast Industrial Components", "criticality": "medium", "daily_downtime_cost_usd": 24000.0},
    ]


def _build_starter_shipments() -> list[dict[str, Any]]:
    """Starter example shipments clearly marked `badge='MODEL'` so users can test immediately or upload real CSVs."""
    return [
        {
            "id": "SHP-1001",
            "reference_name": "EU Automotive ECU Lot #44 (Sample)",
            "origin_code": "SUP-TWN",
            "dest_code": "FAC-DEU",
            "current_route": ["RD-SUPTWN-KHH", "OCN-KHH-SIN", "OCN-SIN-CMB", "OCN-CMB-SUEZ", "OCN-SUEZ-RTM", "RD-RTM-FAC"],
            "cargo_type": "semiconductors",
            "weight_tonnes": 14.0,
            "cargo_value_usd": 1850000.0,
            "sla_max_hours": 820.0,
            "sla_penalty_per_day_usd": 18000.0,
            "budget_cap_usd": 115000.0,
            "co2_cap_kg": 180000.0,
            "requires_cold_chain": False,
            "is_hazmat": False,
            "priority": "critical",
            "status": "in_transit",
            "badge": "MODEL",
            "notes": "Sample shipment transiting Suez Canal corridor; replace by uploading your own CSV/JSON orders.",
        },
        {
            "id": "SHP-1002",
            "reference_name": "Biologics Cold-Chain Batch B12 (Sample)",
            "origin_code": "SUP-IND",
            "dest_code": "FRA",
            "current_route": ["RD-SUPIND-NSA", "OCN-NSA-JEA", "OCN-JEA-SUEZ", "OCN-SUEZ-RTM", "RAIL-RTM-FRA"],
            "cargo_type": "pharma_cold_chain",
            "weight_tonnes": 8.5,
            "cargo_value_usd": 920000.0,
            "sla_max_hours": 540.0,
            "sla_penalty_per_day_usd": 22000.0,
            "budget_cap_usd": 90000.0,
            "co2_cap_kg": 95000.0,
            "requires_cold_chain": True,
            "is_hazmat": False,
            "priority": "critical",
            "status": "in_transit",
            "badge": "MODEL",
            "notes": "Strict cold-chain reefer/air requirement (2-8°C).",
        },
        {
            "id": "SHP-1003",
            "reference_name": "Lithium-Ion Battery Packs (Hazmat Sample)",
            "origin_code": "CNSHA",
            "dest_code": "NLRTM",
            "current_route": ["OCN-SHA-SIN", "OCN-SIN-CMB", "OCN-CMB-SUEZ", "OCN-SUEZ-RTM"],
            "cargo_type": "hazmat",
            "weight_tonnes": 42.0,
            "cargo_value_usd": 640000.0,
            "sla_max_hours": 900.0,
            "sla_penalty_per_day_usd": 9500.0,
            "budget_cap_usd": 65000.0,
            "co2_cap_kg": 40000.0,
            "requires_cold_chain": False,
            "is_hazmat": True,
            "priority": "high",
            "status": "in_transit",
            "badge": "MODEL",
            "notes": "UN3480 Class 9 hazmat — blocked on passenger-restricted air lanes.",
        },
        {
            "id": "SHP-1004",
            "reference_name": "Consumer Apparel Seasonal Drop (Sample)",
            "origin_code": "CNSHA",
            "dest_code": "DEHAM",
            "current_route": ["OCN-SHA-SIN", "OCN-SIN-CMB", "OCN-CMB-SUEZ", "OCN-SUEZ-HAM"],
            "cargo_type": "standard",
            "weight_tonnes": 65.0,
            "cargo_value_usd": 410000.0,
            "sla_max_hours": 980.0,
            "sla_penalty_per_day_usd": 5500.0,
            "budget_cap_usd": 55000.0,
            "co2_cap_kg": 45000.0,
            "requires_cold_chain": False,
            "is_hazmat": False,
            "priority": "normal",
            "status": "in_transit",
            "badge": "MODEL",
            "notes": "Cost-sensitive retail replenishment order.",
        },
        {
            "id": "SHP-1005",
            "reference_name": "US West Coast Electronics (Sample)",
            "origin_code": "CNSHA",
            "dest_code": "DC-USW",
            "current_route": ["OCN-SHA-LAX", "RD-LAX-DC"],
            "cargo_type": "semiconductors",
            "weight_tonnes": 22.0,
            "cargo_value_usd": 1120000.0,
            "sla_max_hours": 420.0,
            "sla_penalty_per_day_usd": 14000.0,
            "budget_cap_usd": 95000.0,
            "co2_cap_kg": 180000.0,
            "requires_cold_chain": False,
            "is_hazmat": False,
            "priority": "high",
            "status": "in_transit",
            "badge": "MODEL",
            "notes": "Trans-Pacific trunk feeding California regional DC.",
        },
        {
            "id": "SHP-1006",
            "reference_name": "East Coast Industrial Turbines (Sample)",
            "origin_code": "JPTYO",
            "dest_code": "USSAV",
            "current_route": ["OCN-TYO-LAX", "OCN-LAX-PTY", "OCN-PTY-SAV"],
            "cargo_type": "automotive",
            "weight_tonnes": 36.0,
            "cargo_value_usd": 780000.0,
            "sla_max_hours": 860.0,
            "sla_penalty_per_day_usd": 11000.0,
            "budget_cap_usd": 85000.0,
            "co2_cap_kg": 60000.0,
            "requires_cold_chain": False,
            "is_hazmat": False,
            "priority": "high",
            "status": "in_transit",
            "badge": "MODEL",
            "notes": "Panama Canal corridor — alternate is US intermodal rail landbridge via ORD.",
        },
        {
            "id": "SHP-1007",
            "reference_name": "Central Europe Medical Kits (Sample)",
            "origin_code": "SGSIN",
            "dest_code": "WAW",
            "current_route": ["OCN-SIN-CMB", "OCN-CMB-SUEZ", "OCN-SUEZ-HAM", "RAIL-WAW-DEHAM-REV"],
            "cargo_type": "pharma_cold_chain",
            "weight_tonnes": 11.0,
            "cargo_value_usd": 530000.0,
            "sla_max_hours": 760.0,
            "sla_penalty_per_day_usd": 12000.0,
            "budget_cap_usd": 78000.0,
            "co2_cap_kg": 110000.0,
            "requires_cold_chain": True,
            "is_hazmat": False,
            "priority": "high",
            "status": "in_transit",
            "badge": "MODEL",
            "notes": "Cold-chain hospital supplies.",
        },
        {
            "id": "SHP-1008",
            "reference_name": "UK Retail Home Goods (Sample)",
            "origin_code": "LKCMB",
            "dest_code": "GBFXT",
            "current_route": ["OCN-CMB-SUEZ", "OCN-SUEZ-RTM", "OCN-RTM-FXT"],
            "cargo_type": "standard",
            "weight_tonnes": 54.0,
            "cargo_value_usd": 290000.0,
            "sla_max_hours": 780.0,
            "sla_penalty_per_day_usd": 4000.0,
            "budget_cap_usd": 48000.0,
            "co2_cap_kg": 35000.0,
            "requires_cold_chain": False,
            "is_hazmat": False,
            "priority": "normal",
            "status": "in_transit",
            "badge": "MODEL",
            "notes": "Standard ocean feeder transiting Suez & Rotterdam.",
        },
        {
            "id": "SHP-1009",
            "reference_name": "Gulf Solar Inverters (Sample)",
            "origin_code": "CNSHA",
            "dest_code": "AEJEA",
            "current_route": ["OCN-SHA-SIN", "OCN-SIN-CMB", "OCN-CMB-JEA"],
            "cargo_type": "standard",
            "weight_tonnes": 48.0,
            "cargo_value_usd": 510000.0,
            "sla_max_hours": 580.0,
            "sla_penalty_per_day_usd": 7000.0,
            "budget_cap_usd": 45000.0,
            "co2_cap_kg": 30000.0,
            "requires_cold_chain": False,
            "is_hazmat": False,
            "priority": "normal",
            "status": "in_transit",
            "badge": "MODEL",
            "notes": "South Asia / Malacca corridor.",
        },
        {
            "id": "SHP-1010",
            "reference_name": "Brazil Coffee & Specialty Cocoa (Sample)",
            "origin_code": "BRSSZ",
            "dest_code": "NLRTM",
            "current_route": ["OCN-SSZ-RTM"],
            "cargo_type": "standard",
            "weight_tonnes": 60.0,
            "cargo_value_usd": 360000.0,
            "sla_max_hours": 500.0,
            "sla_penalty_per_day_usd": 4500.0,
            "budget_cap_usd": 42000.0,
            "co2_cap_kg": 32000.0,
            "requires_cold_chain": False,
            "is_hazmat": False,
            "priority": "normal",
            "status": "in_transit",
            "badge": "MODEL",
            "notes": "South Atlantic direct mainline.",
        },
        {
            "id": "SHP-1011",
            "reference_name": "Midwest EV Sensors (Sample)",
            "origin_code": "KRPUS",
            "dest_code": "ORD",
            "current_route": ["OCN-PUS-VAN", "RAIL-VAN-ORD"],
            "cargo_type": "automotive",
            "weight_tonnes": 19.0,
            "cargo_value_usd": 670000.0,
            "sla_max_hours": 520.0,
            "sla_penalty_per_day_usd": 9000.0,
            "budget_cap_usd": 62000.0,
            "co2_cap_kg": 60000.0,
            "requires_cold_chain": False,
            "is_hazmat": False,
            "priority": "high",
            "status": "in_transit",
            "badge": "MODEL",
            "notes": "Pacific-Vancouver-Midwest intermodal corridor.",
        },
        {
            "id": "SHP-1012",
            "reference_name": "Bavaria Precision Robotics (Sample)",
            "origin_code": "FAC-DEU",
            "dest_code": "USSAV",
            "current_route": ["RD-RTM-FAC-REV", "OCN-RTM-SAV"],
            "cargo_type": "automotive",
            "weight_tonnes": 26.0,
            "cargo_value_usd": 840000.0,
            "sla_max_hours": 480.0,
            "sla_penalty_per_day_usd": 13500.0,
            "budget_cap_usd": 78000.0,
            "co2_cap_kg": 80000.0,
            "requires_cold_chain": False,
            "is_hazmat": False,
            "priority": "high",
            "status": "in_transit",
            "badge": "MODEL",
            "notes": "Reverse-direction EU->US export corridor.",
        },
    ]


def seed_digital_twin(db: Session) -> dict[str, int]:
    """Idempotently seed/update reference hubs, lanes, BOM deps, and starter orders (preserves USER rows)."""
    counts = {"nodes": 0, "lanes": 0, "dependencies": 0, "shipments": 0}

    existing_nodes = {r[0] for r in db.query(SupplyNode.code).all()}
    for n in _build_nodes():
        if n["code"] not in existing_nodes:
            db.add(
                SupplyNode(
                    code=n["code"],
                    name=n["name"],
                    node_type=n["node_type"],
                    tier=n["tier"],
                    country=n["country"],
                    region=n["region"],
                    latitude=n["latitude"],
                    longitude=n["longitude"],
                    modes_json=json.dumps(n["modes"]),
                    supports_cold_chain=n["supports_cold_chain"],
                    supports_hazmat=n["supports_hazmat"],
                    dwell_hours=n["dwell_hours"],
                    reliability_score=n["reliability_score"],
                    badge=n["badge"],
                    source_note=n.get("source_note"),
                )
            )
            counts["nodes"] += 1

    existing_lanes = {r[0] for r in db.query(TransportLane.id).all()}
    for l in _build_lanes():
        if l["id"] not in existing_lanes:
            db.add(
                TransportLane(
                    id=l["id"],
                    origin_code=l["origin_code"],
                    dest_code=l["dest_code"],
                    mode=l["mode"],
                    corridor_name=l["corridor_name"],
                    distance_km=l["distance_km"],
                    avg_speed_kmh=l["avg_speed_kmh"],
                    base_rate_usd_per_tonne_km=l["base_rate_usd_per_tonne_km"],
                    capacity_tonnes=l["capacity_tonnes"],
                    utilization_pct=l["utilization_pct"],
                    supports_cold_chain=l["supports_cold_chain"],
                    supports_hazmat=l["supports_hazmat"],
                    reliability_score=l["reliability_score"],
                    waypoints_json=json.dumps(l["waypoints"]),
                    badge=l["badge"],
                )
            )
            counts["lanes"] += 1

    existing_deps = {r[0] for r in db.query(SupplyDependency.id).all()}
    for d in _build_dependencies():
        if d["id"] not in existing_deps:
            db.add(
                SupplyDependency(
                    id=d["id"],
                    upstream_code=d["upstream_code"],
                    downstream_code=d["downstream_code"],
                    component_name=d["component_name"],
                    criticality=d["criticality"],
                    daily_downtime_cost_usd=d["daily_downtime_cost_usd"],
                    badge="MODEL",
                )
            )
            counts["dependencies"] += 1

    if db.query(ShipmentOrder).count() == 0:
        for s in _build_starter_shipments():
            db.add(
                ShipmentOrder(
                    id=s["id"],
                    reference_name=s["reference_name"],
                    origin_code=s["origin_code"],
                    dest_code=s["dest_code"],
                    current_route_json=json.dumps(s["current_route"]),
                    cargo_type=s["cargo_type"],
                    weight_tonnes=s["weight_tonnes"],
                    cargo_value_usd=s["cargo_value_usd"],
                    sla_max_hours=s["sla_max_hours"],
                    sla_penalty_per_day_usd=s["sla_penalty_per_day_usd"],
                    budget_cap_usd=s["budget_cap_usd"],
                    co2_cap_kg=s["co2_cap_kg"],
                    requires_cold_chain=s["requires_cold_chain"],
                    is_hazmat=s["is_hazmat"],
                    priority=s["priority"],
                    status=s["status"],
                    badge=s["badge"],
                    notes=s["notes"],
                )
            )
            counts["shipments"] += 1

    db.commit()
    return counts


def reset_starter_shipments(db: Session) -> dict[str, int]:
    """Restore starter MODEL shipments to original routes/statuses without deleting USER uploads."""
    restored = 0
    for s in _build_starter_shipments():
        db.merge(
            ShipmentOrder(
                id=s["id"],
                reference_name=s["reference_name"],
                origin_code=s["origin_code"],
                dest_code=s["dest_code"],
                current_route_json=json.dumps(s["current_route"]),
                cargo_type=s["cargo_type"],
                weight_tonnes=s["weight_tonnes"],
                cargo_value_usd=s["cargo_value_usd"],
                sla_max_hours=s["sla_max_hours"],
                sla_penalty_per_day_usd=s["sla_penalty_per_day_usd"],
                budget_cap_usd=s["budget_cap_usd"],
                co2_cap_kg=s["co2_cap_kg"],
                requires_cold_chain=s["requires_cold_chain"],
                is_hazmat=s["is_hazmat"],
                priority=s["priority"],
                status=s["status"],
                badge=s["badge"],
                notes=s["notes"],
            )
        )
        restored += 1
    db.commit()
    return {"restored_model_shipments": restored}
