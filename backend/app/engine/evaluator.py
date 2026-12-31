"""Isolated Evaluation Sandbox comparing RouteMind vs. Do-Nothing & Naive Shortest-Path baselines.

Strictly read-only against SQLite: loads an in-memory snapshot of the digital twin and never
mutates ShipmentOrder, IncidentRun, or AuditEvent tables.
"""

import asyncio
import time

from sqlalchemy.orm import Session

from app.agents.arbiter import evaluate_with_arbiter
from app.agents.optimizer import compute_baseline_metrics, run_carrier_swarm_for_shipment
from app.agents.presets import DISRUPTION_PRESETS
from app.connectors.base import utc_now_iso
from app.engine.graph import compute_blast_radius, evaluate_routes, load_twin_state
from app.engine.pricing import EMISSION_FACTORS_REF
from app.schemas import (
    EvalAggregateSummary,
    EvalRunRequest,
    EvalScenarioResult,
    TransparencyResponse,
    TransparencySourceItem,
)


async def run_isolated_eval(db: Session, req: EvalRunRequest) -> EvalAggregateSummary:
    """Benchmark RouteMind across all stress-test presets without mutating database state."""
    nodes, lanes, deps, shipments = load_twin_state(db)
    shipments_by_id = {s.id: s for s in shipments}

    scenario_results: list[EvalScenarioResult] = []
    total_shipments = 0
    total_wait_usd = 0.0
    total_naive_usd = 0.0
    total_rm_usd = 0.0
    total_sla_saved = 0.0
    total_wait_penalty = 0.0
    total_naive_pass = 0
    total_rm_pass = 0
    total_splits = 0
    total_retries = 0
    total_latency = 0.0

    for preset in DISRUPTION_PRESETS:
        s_start = time.perf_counter()
        blast = compute_blast_radius(
            nodes,
            lanes,
            deps,
            shipments,
            blocked_nodes=preset.blocked_nodes,
            blocked_lanes=preset.blocked_lanes,
        )
        diverted_ratio = min(0.35, 0.04 * len(blast.impacted_shipments))

        s_wait = 0.0
        s_naive = 0.0
        s_naive_viol = 0
        s_rm = 0.0
        s_rm_viol = 0
        s_sla_saved = 0.0
        s_co2_delta = 0.0
        s_splits = 0
        s_retries = 0

        for imp in blast.impacted_shipments:
            shp = shipments_by_id[imp.shipment_id]
            total_shipments += 1

            # 1. Do-Nothing Baseline (wait out the disruption)
            base_cost, _, base_pen, base_co2 = compute_baseline_metrics(
                shp, nodes, lanes, preset.estimated_duration_days
            )
            wait_landed = base_cost + base_pen
            s_wait += wait_landed
            total_wait_penalty += base_pen

            # 2. Naive Fastest/Shortest-Path Baseline (ignores guardrails when picking route)
            naive_q = evaluate_routes(
                nodes,
                lanes,
                origin_code=shp.origin_code,
                dest_code=shp.dest_code,
                weight_tonnes=shp.weight_tonnes,
                sla_max_hours=shp.sla_max_hours,
                sla_penalty_per_day_usd=shp.sla_penalty_per_day_usd,
                budget_cap_usd=shp.budget_cap_usd,
                co2_cap_kg=shp.co2_cap_kg,
                requires_cold_chain=shp.requires_cold_chain,
                is_hazmat=shp.is_hazmat,
                min_reliability=req.min_reliability,
                blocked_nodes=preset.blocked_nodes,
                blocked_lanes=preset.blocked_lanes,
                priority="fastest",
                diverted_load_ratio=diverted_ratio,
                k_paths=1,
            )
            if naive_q.options:
                # Naive picks purely shortest transit hours regardless of budget/hazmat/CO2e violations
                naive_pick = min(naive_q.options, key=lambda o: o.total_transit_hours)
                s_naive += naive_pick.total_landed_cost_usd
                if naive_pick.constraints.all_passed:
                    total_naive_pass += 1
                else:
                    s_naive_viol += 1
            else:
                s_naive += wait_landed
                s_naive_viol += 1

            # 3. RouteMind Parallel Carrier Swarm + Arbiter Critic Retry Loop
            curr_rel = req.min_reliability
            curr_budget = shp.budget_cap_usd
            allow_split = req.allow_split_shipments
            final_arb = None

            for attempt in range(1, req.max_retries + 2):
                ranked, split_plan, _ = await run_carrier_swarm_for_shipment(
                    shipment=shp,
                    nodes_by_code=nodes,
                    lanes_by_id=lanes,
                    blocked_nodes=preset.blocked_nodes,
                    blocked_lanes=preset.blocked_lanes,
                    priority=req.priority,
                    min_reliability=curr_rel,
                    budget_cap_override=curr_budget,
                    diverted_load_ratio=diverted_ratio,
                    allow_split_shipments=allow_split,
                )
                arb = evaluate_with_arbiter(
                    shipment=shp,
                    ranked_options=ranked,
                    split_plan=split_plan,
                    attempt=attempt,
                    max_retries=req.max_retries,
                    allow_split_shipments=allow_split,
                )
                final_arb = arb
                if arb.accepted or not arb.feedback_for_retry:
                    break
                s_retries += 1
                if attempt == 1:
                    allow_split = True
                    curr_rel = max(0.75, curr_rel - 0.05)
                else:
                    curr_budget = round(shp.budget_cap_usd * 1.35, 2)

            assert final_arb is not None
            if final_arb.strategy == "split_shipment" and final_arb.chosen_split:
                sp = final_arb.chosen_split
                rm_cost = sp.combined_freight_cost_usd
                rm_pen = sp.combined_sla_penalty_usd
                rm_co2 = sp.combined_co2e_kg
                rm_ok = sp.constraints.all_passed
                s_splits += 1
            elif final_arb.chosen_option:
                op = final_arb.chosen_option
                rm_cost = op.freight_cost_usd
                rm_pen = op.sla_penalty_usd
                rm_co2 = op.co2e_kg
                rm_ok = op.constraints.all_passed
            else:
                rm_cost = base_cost
                rm_pen = base_pen
                rm_co2 = base_co2
                rm_ok = False

            s_rm += rm_cost + rm_pen
            if rm_ok:
                total_rm_pass += 1
            else:
                s_rm_viol += 1
            s_sla_saved += max(0.0, base_pen - rm_pen)
            s_co2_delta += rm_co2 - base_co2

        s_lat = round((time.perf_counter() - s_start) * 1000, 1)
        total_latency += s_lat
        total_wait_usd += s_wait
        total_naive_usd += s_naive
        total_rm_usd += s_rm
        total_sla_saved += s_sla_saved
        total_splits += s_splits
        total_retries += s_retries

        scenario_results.append(
            EvalScenarioResult(
                preset_id=preset.id,
                title=preset.title,
                blocked_nodes=list(preset.blocked_nodes),
                impacted_shipments=len(blast.impacted_shipments),
                do_nothing_total_usd=round(s_wait, 2),
                naive_total_usd=round(s_naive, 2),
                naive_violations=s_naive_viol,
                routemind_total_usd=round(s_rm, 2),
                routemind_violations=s_rm_viol,
                sla_saved_vs_wait_usd=round(s_sla_saved, 2),
                cost_saved_vs_naive_usd=round(s_naive - s_rm, 2),
                co2e_delta_kg=round(s_co2_delta, 2),
                split_plans_used=s_splits,
                retry_attempts_used=s_retries,
                latency_ms=s_lat,
            )
        )

    denom = max(total_shipments, 1)
    sla_rate = round((total_sla_saved / total_wait_penalty) * 100.0, 1) if total_wait_penalty > 0 else 0.0

    return EvalAggregateSummary(
        scenarios_evaluated=len(scenario_results),
        shipments_evaluated=total_shipments,
        total_do_nothing_usd=round(total_wait_usd, 2),
        total_naive_usd=round(total_naive_usd, 2),
        total_routemind_usd=round(total_rm_usd, 2),
        total_sla_saved_usd=round(total_sla_saved, 2),
        sla_save_rate_pct=sla_rate,
        naive_constraint_compliance_pct=round((total_naive_pass / denom) * 100.0, 1),
        routemind_constraint_compliance_pct=round((total_rm_pass / denom) * 100.0, 1),
        total_split_plans_used=total_splits,
        total_retry_attempts_used=total_retries,
        total_latency_ms=round(total_latency, 1),
        avg_scenario_latency_ms=round(total_latency / max(len(scenario_results), 1), 1),
        isolated_sandbox=True,
        generated_at=utc_now_iso(),
        methodology_note=(
            "Computed live inside an isolated read-only sandbox against the current SQLite shipment ledger "
            "(starter MODEL samples + any USER uploaded orders) using verified UK DEFRA/DESNZ 2024/2025 "
            "Scope 3 CO₂e factors and parametric freight unit rates. Retry step 2 allows a temporary +35% "
            "emergency budget envelope solely for recovery benchmarking; production runs flag it for HITL approval."
        ),
        scenarios=scenario_results,
    )


def get_transparency_report() -> TransparencyResponse:
    """Return full documentation of real APIs, reference factors, parametric assumptions & disclosures."""
    return TransparencyResponse(
        badge_legend={
            "LIVE": "Real-time data fetched directly from free, keyless public APIs with clickable source URLs and HTTP status/timestamps.",
            "REF": "Published authoritative reference data (UN/LOCODE & IATA coordinates, Haversine/waypoint km, UK DEFRA/DESNZ 2024/2025 Scope 3 factors).",
            "USER": "Data uploaded or submitted directly by the operator (CSV/JSON shipments or custom disruption text).",
            "MODEL": "Transparent parametric baseline estimates (carrier unit rates, surge curve, capacities, starter sample orders, stress-test presets).",
        },
        live_apis=[
            TransparencySourceItem(
                name="NASA EONET v3",
                badge="LIVE",
                category="Natural Hazards",
                url="https://eonet.gsfc.nasa.gov/api/v3/events/geojson?status=open&limit=60",
                auth_required="None (Free Public API)",
                description="Active global severe storms, wildfires, volcanoes, floods, and sea ice with GeoJSON coordinates (track points deduplicated to latest).",
            ),
            TransparencySourceItem(
                name="USGS Earthquake Hazards",
                badge="LIVE",
                category="Seismic Events",
                url="https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/significant_day.geojson",
                auth_required="None (Free Public API)",
                description="Real-time seismic alerts with magnitude, depth, PAGER alert color, and tsunami flag (transparent fallback to 4.5_week when empty).",
            ),
            TransparencySourceItem(
                name="GDACS (UN/EC)",
                badge="LIVE",
                category="Global Disasters",
                url="https://www.gdacs.org/xml/rss.xml",
                auth_required="None (Free Public RSS)",
                description="UN/European Commission disaster alert levels (Green/Orange/Red) for cyclones, earthquakes, floods, volcanoes, and droughts.",
            ),
            TransparencySourceItem(
                name="Open-Meteo Weather API",
                badge="LIVE",
                category="Port Meteorology",
                url="https://api.open-meteo.com/v1/forecast",
                auth_required="None (Free Non-Commercial)",
                description="Live wind speed, wind gusts, temperature, and precipitation at 35 verified UN/LOCODE port coordinates.",
            ),
            TransparencySourceItem(
                name="Open-Meteo Marine API",
                badge="LIVE",
                category="Sea State",
                url="https://marine-api.open-meteo.com/v1/marine",
                auth_required="None (Free Non-Commercial)",
                description="Live significant wave height, wave period, direction, and swell at offshore approach coordinates near all 35 monitored ports.",
            ),
            TransparencySourceItem(
                name="gCaptain RSS",
                badge="LIVE",
                category="Shipping News",
                url="https://gcaptain.com/feed/",
                auth_required="None (Public RSS)",
                description="Real-time maritime operations headlines with automated disruption-keyword flagging.",
            ),
            TransparencySourceItem(
                name="FreightWaves RSS",
                badge="LIVE",
                category="Shipping News",
                url="https://www.freightwaves.com/feed",
                auth_required="None (Public RSS)",
                description="Real-time global freight, ocean carrier, and supply-chain news feed with disruption-keyword flagging.",
            ),
        ],
        emission_factors=list(EMISSION_FACTORS_REF.values()),
        parametric_assumptions=[
            {"parameter": "Ocean Container Speed / Rate", "value": "34 km/h (~18.4 kn) · $0.022 / tonne-km", "note": "Representative mainline container benchmark (MODEL)."},
            {"parameter": "Widebody Air Freight Speed / Rate", "value": "780 km/h · $0.680 / tonne-km", "note": "Representative spot air cargo benchmark (MODEL)."},
            {"parameter": "Freight Rail Speed / Rate", "value": "52 km/h · $0.075 / tonne-km", "note": "Eurasian & US intermodal benchmark (MODEL)."},
            {"parameter": "Road HGV Feeder Speed / Rate", "value": "68 km/h · $0.140 / tonne-km", "note": "Regional drayage/autobahn benchmark (MODEL)."},
            {"parameter": "Dynamic Congestion Surge Curve", "value": "1.0x (≤70% util) → 1.225x (85%) → ~2.18x (115%)", "note": "Models spot-rate tightening when rerouted volume fills alternate corridors."},
            {"parameter": "Transshipment Dwell Time", "value": "6.5h–24h per intermediate hub (+6h mode change)", "note": "Penalizes unnecessary multi-hop transfers and intermodal handoffs."},
        ],
        limitations=[
            "Private B2B carrier spot quotes (Maersk, MSC, FedEx) and private corporate ERP shipment ledgers require paid enterprise contracts and are NOT scraped or fabricated.",
            "When GEMINI_API_KEY is unset or unavailable, LLM steps transparently switch to `deterministic_fallback` and label every trace step explicitly.",
            "Evaluation sandbox benchmarks reflect the deterministic parametric digital twin on stress-test scenarios rather than historical carrier invoice settlements.",
        ],
        third_party_disclosures=[
            {"component": "FastAPI, Pydantic v2, SQLAlchemy, Uvicorn, httpx, truststore", "license": "MIT / BSD", "purpose": "Python API server, validation, ORM, TLS-verified HTTP ingestion"},
            {"component": "NetworkX", "license": "BSD-3-Clause", "purpose": "Multi-modal directed graph & Yen's k-shortest simple paths"},
            {"component": "google-genai SDK", "license": "Apache-2.0", "purpose": "Optional Gemini Interactions API structured JSON reasoning"},
            {"component": "React, Vite, Tailwind CSS, Lucide Icons", "license": "MIT / ISC", "purpose": "Command-center web UI & styling"},
            {"component": "d3-geo, topojson-client, world-atlas (Natural Earth)", "license": "ISC / Public Domain", "purpose": "Client-side 60 FPS 3D orthographic globe & 2D map geometry"},
            {"component": "Data{Meet} Maps (india-composite.geojson, simplified)", "license": "CC BY 4.0", "purpose": "Official complete composite India boundary including Jammu & Kashmir and Ladakh"},
            {"component": "Leaflet + Esri World Imagery + OpenStreetMap + OpenTopoMap + CARTO", "license": "BSD-2 / ODbL / CC BY-SA / Esri Attribution", "purpose": "Interactive Satellite, Hybrid, Terrain/Topo, Street & Dark basemap layers (keyless)"},
            {"component": "Recharts", "license": "MIT", "purpose": "Cost, SLA, Treemap heatmap & evaluation benchmark charts"},
        ],
    )
