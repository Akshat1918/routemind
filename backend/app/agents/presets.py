"""Realistic global supply chain disruption stress-test presets (labeled MODEL)."""

from app.schemas import DisruptionPreset

DISRUPTION_PRESETS: tuple[DisruptionPreset, ...] = (
    DisruptionPreset(
        id="suez_blockage",
        title="Suez Canal Blockage (Ever Given–style)",
        category="canal_closure",
        severity="critical",
        description="Grounding blocks Port Said / Suez Canal corridor for 10 days, impacting Asia-Europe ocean trunks and forcing Cape of Good Hope, Eurasian rail, or air/split reroutes.",
        blocked_nodes=["EGPSD"],
        blocked_lanes=["OCN-CMB-SUEZ", "OCN-JEA-SUEZ"],
        estimated_duration_days=10,
        badge="MODEL",
    ),
    DisruptionPreset(
        id="rotterdam_strike",
        title="Port of Rotterdam Dockworker Strike",
        category="labor_strike",
        severity="high",
        description="Port-wide terminal labor halt suspends vessel berthing at Rotterdam (NLRTM) for 6 days, pressuring Hamburg, Antwerp, and EU automotive supply lines.",
        blocked_nodes=["NLRTM"],
        blocked_lanes=[],
        estimated_duration_days=6,
        badge="MODEL",
    ),
    DisruptionPreset(
        id="singapore_typhoon",
        title="Severe Typhoon — Singapore & Malacca Strait",
        category="severe_storm",
        severity="critical",
        description="Category-4 cyclone halts transshipment at Port of Singapore (SGSIN) for 5 days, disrupting East Asia to South Asia, Gulf, and Europe corridors.",
        blocked_nodes=["SGSIN"],
        blocked_lanes=["OCN-SIN-CMB"],
        estimated_duration_days=5,
        badge="MODEL",
    ),
    DisruptionPreset(
        id="panama_drought",
        title="Panama Canal Low-Water Transit Cap",
        category="canal_closure",
        severity="high",
        description="Severe El Niño drought halts large-vessel slots at Balboa / Panama Canal (PAPTY) for 12 days, diverting Asia-US East Coast cargo to US West Coast intermodal rail.",
        blocked_nodes=["PAPTY"],
        blocked_lanes=[],
        estimated_duration_days=12,
        badge="MODEL",
    ),
    DisruptionPreset(
        id="mumbai_coldchain_outage",
        title="Nhava Sheva Port Outage (Pharma Corridor)",
        category="port_outage",
        severity="high",
        description="Grid and reefer-yard failure suspends cold-chain handling at Nhava Sheva / Mumbai (INNSA) for 4 days, threatening sterile pharma shipments.",
        blocked_nodes=["INNSA"],
        blocked_lanes=[],
        estimated_duration_days=4,
        badge="MODEL",
    ),
)

PRESETS_BY_ID: dict[str, DisruptionPreset] = {p.id: p for p in DISRUPTION_PRESETS}
