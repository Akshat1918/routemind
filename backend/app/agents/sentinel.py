"""Agent 1 — Sentinel: Triage, geo-mapping, and structured disruption parsing."""

import time

from app.agents.llm import structured_llm_call
from app.agents.presets import PRESETS_BY_ID
from app.data.seed_network import haversine_km
from app.schemas import ExecutionMode, LiveHazardEvent, ParsedDisruption, SupplyNodeSchema

# Keyword aliases mapping free-text mentions to verified node codes
_KEYWORD_NODES: list[tuple[tuple[str, ...], str]] = [
    (("suez", "port said", "ever given", "red sea", "bab el mandeb", "bab-el-mandeb"), "EGPSD"),
    (("rotterdam", "nlrtm"), "NLRTM"),
    (("hamburg", "deham", "elbe"), "DEHAM"),
    (("antwerp", "bruges", "beanr"), "BEANR"),
    (("felixstowe", "gbfxt"), "GBFXT"),
    (("singapore", "sgsin", "malacca"), "SGSIN"),
    (("shanghai", "cnsha", "yangshan"), "CNSHA"),
    (("kaohsiung", "twkhh"), "TWKHH"),
    (("taiwan", "hsinchu", "tsmc", "fab"), "SUP-TWN"),
    (("busan", "krpus", "korea"), "KRPUS"),
    (("tokyo", "jptyo", "japan"), "JPTYO"),
    (("colombo", "lkcmb", "sri lanka"), "LKCMB"),
    (("mumbai", "nhava sheva", "innsa", "jnpt"), "INNSA"),
    (("hyderabad", "pharma api"), "SUP-IND"),
    (("dubai", "jebel ali", "aejea"), "AEJEA"),
    (("los angeles", "uslax", "long beach", "socal"), "USLAX"),
    (("savannah", "ussav"), "USSAV"),
    (("vancouver", "cavan"), "CAVAN"),
    (("panama", "balboa", "papty"), "PAPTY"),
    (("santos", "brssz", "brazil"), "BRSSZ"),
    (("durban", "zadur", "cape of good hope", "south africa"), "ZADUR"),
    (("frankfurt", "fra "), "FRA"),
    (("hong kong", "hkg"), "HKG"),
    (("chicago", "ord"), "ORD"),
    (("munich", "bavaria"), "FAC-DEU"),
    (("warsaw", "waw"), "WAW"),
    (("xian", "xi'an", "xiy"), "XIY"),
    (("almaty", "kazakhstan", "ala "), "ALA"),
    (("new york", "newark", "usnyc", "ny/nj"), "USNYC"),
    (("sydney", "ausyd", "botany"), "AUSYD"),
    (("tanger", "tangier", "maptm", "morocco"), "MAPTM"),
    (("genoa", "itgoa", "italy"), "ITGOA"),
    (("lagos", "apapa", "ngapp", "nigeria"), "NGAPP"),
    (("manzanillo", "mxzlo", "mexico"), "MXZLO"),
    (("jakarta", "tanjung priok", "idtpp", "indonesia"), "IDTPP"),
    (("ho chi minh", "saigon", "cat lai", "vnsgn", "vietnam"), "VNSGN"),
    (("port klang", "mypkg", "malaysia"), "MYPKG"),
    (("chennai", "inmaa", "madras"), "INMAA"),
    (("jeddah", "sajed", "saudi"), "SAJED"),
    (("piraeus", "grpir", "athens", "greece"), "GRPIR"),
    (("valencia", "esvlc", "spain"), "ESVLC"),
    (("houston", "ushou", "texas"), "USHOU"),
    (("callao", "lima", "pecll", "peru"), "PECLL"),
    (("auckland", "nzakl", "new zealand"), "NZAKL"),
    (("paris", "charles de gaulle", "cdg"), "CDG"),
    (("narita", "nrt"), "NRT"),
    (("istanbul", "ist ", "turkey", "türkiye"), "IST"),
    (("johannesburg", "jnb", "o.r. tambo"), "JNB"),
]


def _nearest_nodes(lat: float, lon: float, nodes_by_code: dict[str, SupplyNodeSchema], max_km: float = 1600.0, limit: int = 2) -> list[tuple[str, float]]:
    distances = []
    for code, node in nodes_by_code.items():
        d = haversine_km(lon, lat, node.longitude, node.latitude)
        if d <= max_km:
            distances.append((code, round(d, 1)))
    distances.sort(key=lambda item: item[1])
    return distances[:limit]


def _infer_severity(text: str) -> str:
    low = text.lower()
    if any(w in low for w in ("block", "closure", "closed", "typhoon", "cyclone", "tsunami", "red ", "catastrophic", "critical", "fire")):
        return "critical"
    if any(w in low for w in ("strike", "outage", "storm", "hurricane", "flood", "earthquake", "drought", "orange", "halt")):
        return "high"
    if any(w in low for w in ("delay", "congestion", "advisory", "moderate", "slow")):
        return "medium"
    return "high"


def _infer_category(text: str) -> str:
    low = text.lower()
    if "strike" in low or "labor" in low:
        return "labor_strike"
    if "suez" in low or "panama" in low or "canal" in low:
        return "canal_closure"
    if any(w in low for w in ("typhoon", "cyclone", "hurricane", "storm")):
        return "severe_storm"
    if "earthquake" in low or "seismic" in low:
        return "earthquake"
    if "volcano" in low or "ash" in low:
        return "volcano"
    if "flood" in low:
        return "flood"
    if "drought" in low or "low water" in low:
        return "canal_closure"
    if "outage" in low or "power" in low:
        return "port_outage"
    return "supply_disruption"


def _infer_duration_days(text: str) -> int:
    import re

    m = re.search(r"(\d{1,2})\s*(?:day|days)", text.lower())
    if m:
        return max(1, min(30, int(m.group(1))))
    return 6


async def run_sentinel(
    *,
    raw_text: str,
    nodes_by_code: dict[str, SupplyNodeSchema],
    preset_id: str | None = None,
    live_event: LiveHazardEvent | None = None,
    explicit_blocked_nodes: list[str] | None = None,
    explicit_blocked_lanes: list[str] | None = None,
    force_deterministic: bool = False,
) -> tuple[ParsedDisruption, ExecutionMode, float, dict]:
    """Parse an incoming hazard/preset/free-text event into structured blocked hubs & severity."""
    start = time.perf_counter()

    # 1. Exact preset path
    if preset_id and preset_id in PRESETS_BY_ID:
        p = PRESETS_BY_ID[preset_id]
        parsed = ParsedDisruption(
            title=p.title,
            category=p.category,
            severity=p.severity,
            estimated_duration_days=p.estimated_duration_days,
            blocked_nodes=list(p.blocked_nodes),
            blocked_lanes=list(p.blocked_lanes),
            confidence=0.98,
            rationale=f"Matched verified stress-test preset '{p.id}'.",
        )
        latency = round((time.perf_counter() - start) * 1000, 1)
        return parsed, "deterministic_tool", latency, {"preset_id": p.id, "blocked_nodes": p.blocked_nodes}

    # 2. Try Gemini structured extraction for live hazard or custom free-text when key exists
    node_catalog = ", ".join(f"{n.code} ({n.name}, {n.country})" for n in nodes_by_code.values())
    prompt = (
        "You are Sentinel, a global supply chain disruption triage agent.\n"
        f"Available verified hub codes: {node_catalog}\n"
        f"Event text: {raw_text}\n"
        "Identify severity (low|medium|high|critical), category, estimated_duration_days (1-30), "
        "and the exact hub codes from the list above directly impacted (blocked_nodes). "
        "Only output hub codes present in the list. Give a concise rationale."
    )
    if live_event and live_event.latitude is not None and live_event.longitude is not None:
        nearest = _nearest_nodes(live_event.latitude, live_event.longitude, nodes_by_code, max_km=2500.0, limit=3)
        prompt += f"\nReal event coordinates: lat={live_event.latitude}, lon={live_event.longitude}. Nearest hubs: {nearest}."

    llm_parsed, llm_mode, llm_latency, llm_err = await structured_llm_call(
        prompt, ParsedDisruption, force_deterministic=force_deterministic
    )
    if llm_parsed is not None:
        valid_nodes = [c for c in llm_parsed.blocked_nodes if c in nodes_by_code]
        if explicit_blocked_nodes:
            valid_nodes = list(dict.fromkeys([*valid_nodes, *[c for c in explicit_blocked_nodes if c in nodes_by_code]]))
        if not valid_nodes and live_event and live_event.latitude is not None and live_event.longitude is not None:
            near = _nearest_nodes(live_event.latitude, live_event.longitude, nodes_by_code, max_km=4000.0, limit=1)
            valid_nodes = [near[0][0]] if near else ["SGSIN"]
        if not valid_nodes:
            valid_nodes = ["EGPSD"]
        parsed = llm_parsed.model_copy(
            update={
                "blocked_nodes": valid_nodes,
                "blocked_lanes": list(dict.fromkeys([*llm_parsed.blocked_lanes, *(explicit_blocked_lanes or [])])),
            }
        )
        return parsed, llm_mode, llm_latency, {"gemini_used": True, "nearest_geo": bool(live_event)}

    # 3. Transparent deterministic fallback (geo proximity for real hazards + keyword matching for text)
    matched_nodes: list[str] = [c for c in (explicit_blocked_nodes or []) if c in nodes_by_code]
    geo_hits: list[tuple[str, float]] = []

    if live_event and live_event.latitude is not None and live_event.longitude is not None:
        geo_hits = _nearest_nodes(live_event.latitude, live_event.longitude, nodes_by_code, max_km=2200.0, limit=2)
        if not geo_hits:
            # Find globally nearest hub honestly so user sees distance in rationale
            geo_hits = _nearest_nodes(live_event.latitude, live_event.longitude, nodes_by_code, max_km=20000.0, limit=1)
        for code, _ in geo_hits:
            if code not in matched_nodes:
                matched_nodes.append(code)

    low_text = raw_text.lower()
    for aliases, code in _KEYWORD_NODES:
        if any(alias in low_text for alias in aliases) and code in nodes_by_code and code not in matched_nodes:
            matched_nodes.append(code)

    if not matched_nodes:
        matched_nodes = ["EGPSD"]
        fallback_note = "No specific hub code matched; defaulted to Suez Canal corridor (EGPSD) for triage."
        confidence = 0.45
    elif geo_hits:
        closest = ", ".join(f"{c} ({km:.0f} km)" for c, km in geo_hits)
        fallback_note = f"Mapped real hazard coordinates ({live_event.latitude:.2f}, {live_event.longitude:.2f}) to nearest hub(s): {closest}."
        confidence = 0.86 if geo_hits[0][1] <= 1200 else 0.68
    else:
        fallback_note = f"Deterministic keyword match mapped disruption text to {', '.join(matched_nodes)}."
        confidence = 0.84

    title = live_event.title if live_event else (raw_text.strip()[:90] if raw_text.strip() else "Custom Disruption Event")
    category = live_event.category if live_event else _infer_category(raw_text)
    severity = live_event.severity if live_event else _infer_severity(raw_text)  # type: ignore[assignment]
    if severity == "low":
        severity = "medium"

    parsed = ParsedDisruption(
        title=title,
        category=category,
        severity=severity,
        estimated_duration_days=_infer_duration_days(raw_text),
        blocked_nodes=matched_nodes,
        blocked_lanes=list(explicit_blocked_lanes or []),
        confidence=confidence,
        rationale=f"{fallback_note} ({llm_err})" if llm_err else fallback_note,
    )
    latency = round((time.perf_counter() - start) * 1000, 1)
    return parsed, "deterministic_fallback", latency, {"geo_hits": geo_hits, "fallback_reason": llm_err}
