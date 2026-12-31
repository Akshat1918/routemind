"""Official Scope 3 freight emissions (UK DEFRA/DESNZ 2024/2025), pricing, congestion surge, and split-shipment math."""

from app.schemas import (
    EmissionFactorRef,
    OptimizationPriority,
    RouteLeg,
    RouteOption,
    SplitShipmentPlan,
    SupplyNodeSchema,
    TransportLaneSchema,
    TransportMode,
)
from app.engine.constraints import evaluate_constraints, evaluate_split_constraints

DESNZ_SOURCE_URL = "https://www.gov.uk/government/collections/government-conversion-factors-for-company-reporting"

# Verified UK DEFRA/DESNZ 2024/2025 GHG Conversion Factors (direct operational Scope 3 Cat 4).
# Values stored in both g CO2e/tonne-km and kg CO2e/tonne-km for transparency.
EMISSION_FACTORS_REF: dict[TransportMode, EmissionFactorRef] = {
    "ocean": EmissionFactorRef(
        mode="ocean",
        g_co2e_per_tonne_km=16.12,
        kg_co2e_per_tonne_km=0.01612,
        includes_radiative_forcing=False,
        source_name="UK DEFRA/DESNZ 2024/2025",
        source_url=DESNZ_SOURCE_URL,
        badge="REF",
        note="Average container ship (direct operational).",
    ),
    "rail": EmissionFactorRef(
        mode="rail",
        g_co2e_per_tonne_km=27.79,
        kg_co2e_per_tonne_km=0.02779,
        includes_radiative_forcing=False,
        source_name="UK DEFRA/DESNZ 2024/2025",
        source_url=DESNZ_SOURCE_URL,
        badge="REF",
        note="Freight train (average diesel/electric mix).",
    ),
    "road": EmissionFactorRef(
        mode="road",
        g_co2e_per_tonne_km=102.6,
        kg_co2e_per_tonne_km=0.1026,
        includes_radiative_forcing=False,
        source_name="UK DEFRA/DESNZ 2024/2025",
        source_url=DESNZ_SOURCE_URL,
        badge="REF",
        note="Average non-refrigerated diesel HGV (midpoint of 101.6–103.6 g/t-km).",
    ),
    "air": EmissionFactorRef(
        mode="air",
        g_co2e_per_tonne_km=899.39,
        kg_co2e_per_tonne_km=0.89939,
        includes_radiative_forcing=True,
        source_name="UK DEFRA/DESNZ 2024/2025",
        source_url=DESNZ_SOURCE_URL,
        badge="REF",
        note="International air cargo incl. radiative forcing (531.30 g/t-km without RF).",
    ),
}


def compute_surge_multiplier(utilization_pct: float, diverted_load_ratio: float = 0.0) -> float:
    """Estimate dynamic spot-rate surge multiplier when lane utilization climbs under reroute diversion.

    Transparent parametric MODEL: linear up to 75% utilization, accelerating smoothly above 75%.
    """
    eff_util = min(115.0, max(0.0, utilization_pct + diverted_load_ratio * 100.0))
    if eff_util <= 70.0:
        return 1.0
    if eff_util <= 85.0:
        return round(1.0 + (eff_util - 70.0) * 0.015, 3)  # up to 1.225x
    return round(1.225 + (eff_util - 85.0) * 0.032, 3)   # up to ~2.18x during severe crunch


def compute_co2e_kg(mode: TransportMode, weight_tonnes: float, distance_km: float) -> float:
    factor = EMISSION_FACTORS_REF[mode]
    return round(weight_tonnes * distance_km * factor.kg_co2e_per_tonne_km, 2)


def _priority_weights(priority: OptimizationPriority) -> tuple[float, float, float, float]:
    """Weights for (cost, delay_hours, co2e_kg, reliability_penalty)."""
    if priority == "cheapest":
        return (0.65, 0.15, 0.10, 0.10)
    if priority == "fastest":
        return (0.15, 0.65, 0.05, 0.15)
    if priority == "lowest_co2":
        return (0.15, 0.15, 0.60, 0.10)
    return (0.35, 0.30, 0.15, 0.20)


def score_route_option(
    option_id: str,
    lanes: list[TransportLaneSchema],
    nodes_by_code: dict[str, SupplyNodeSchema],
    *,
    weight_tonnes: float,
    sla_max_hours: float,
    sla_penalty_per_day_usd: float,
    budget_cap_usd: float,
    co2_cap_kg: float | None,
    requires_cold_chain: bool,
    is_hazmat: bool,
    min_reliability: float,
    diverted_load_ratio: float = 0.0,
    mode_rate_multipliers: dict[str, float] | None = None,
) -> RouteOption:
    """Compute exact distance, transit time, dwell time, surge cost, SLA penalty, CO2e, and guardrails."""
    legs: list[RouteLeg] = []
    modes_used: list[TransportMode] = []
    node_path: list[str] = [lanes[0].origin_code] if lanes else []

    total_dist = 0.0
    total_hours = 0.0
    freight_cost = 0.0
    total_co2 = 0.0
    min_rel = 1.0
    surge_sum = 0.0

    for idx, lane in enumerate(lanes):
        surge = compute_surge_multiplier(lane.utilization_pct, diverted_load_ratio=diverted_load_ratio)
        transit_h = lane.distance_km / max(lane.avg_speed_kmh, 1.0)
        # Apply transshipment dwell at intermediate hubs (not after final delivery)
        dest_node = nodes_by_code.get(lane.dest_code)
        dwell_h = 0.0
        if idx < len(lanes) - 1 and dest_node is not None:
            dwell_h = dest_node.dwell_hours
            if idx > 0 and lanes[idx - 1].mode != lane.mode:
                # Extra transfer handling when switching transport mode (e.g., sea -> rail or air -> road)
                dwell_h += 6.0

        rate_mult = max(0.25, min(5.0, float((mode_rate_multipliers or {}).get(lane.mode, 1.0))))
        cost = round(weight_tonnes * lane.distance_km * lane.base_rate_usd_per_tonne_km * surge * rate_mult, 2)
        co2 = compute_co2e_kg(lane.mode, weight_tonnes, lane.distance_km)

        legs.append(
            RouteLeg(
                lane_id=lane.id,
                origin_code=lane.origin_code,
                dest_code=lane.dest_code,
                mode=lane.mode,
                corridor_name=lane.corridor_name,
                distance_km=round(lane.distance_km, 1),
                transit_hours=round(transit_h, 1),
                dwell_hours=round(dwell_h, 1),
                cost_usd=cost,
                surge_multiplier=surge,
                co2e_kg=co2,
                reliability_score=lane.reliability_score,
                waypoints=lane.waypoints,
            )
        )

        if lane.mode not in modes_used:
            modes_used.append(lane.mode)
        node_path.append(lane.dest_code)
        total_dist += lane.distance_km
        total_hours += transit_h + dwell_h
        freight_cost += cost
        total_co2 += co2
        min_rel = min(min_rel, lane.reliability_score)
        surge_sum += surge

    sla_delay_h = max(0.0, total_hours - sla_max_hours)
    sla_penalty = round((sla_delay_h / 24.0) * sla_penalty_per_day_usd, 2)
    total_landed = round(freight_cost + sla_penalty, 2)
    avg_surge = round(surge_sum / max(len(lanes), 1), 3)

    mode_label = " + ".join(m.title() for m in modes_used)
    label = f"{mode_label} via {' → '.join(node_path)}"

    constraints = evaluate_constraints(
        lanes=lanes,
        nodes_by_code=nodes_by_code,
        weight_tonnes=weight_tonnes,
        freight_cost_usd=freight_cost,
        total_transit_hours=total_hours,
        co2e_kg=total_co2,
        min_reliability=min_rel,
        budget_cap_usd=budget_cap_usd,
        sla_max_hours=sla_max_hours,
        co2_cap_kg=co2_cap_kg,
        requires_cold_chain=requires_cold_chain,
        is_hazmat=is_hazmat,
        min_reliability_threshold=min_reliability,
    )

    return RouteOption(
        option_id=option_id,
        label=label,
        modes_used=modes_used,
        node_path=node_path,
        lane_ids=[l.id for l in lanes],
        legs=legs,
        total_distance_km=round(total_dist, 1),
        total_transit_hours=round(total_hours, 1),
        total_transit_days=round(total_hours / 24.0, 2),
        freight_cost_usd=round(freight_cost, 2),
        sla_delay_hours=round(sla_delay_h, 1),
        sla_penalty_usd=sla_penalty,
        total_landed_cost_usd=total_landed,
        co2e_kg=round(total_co2, 2),
        min_reliability=round(min_rel, 3),
        avg_surge_multiplier=avg_surge,
        composite_score=0.0,
        constraints=constraints,
    )


def rank_route_options(options: list[RouteOption], priority: OptimizationPriority = "balanced") -> list[RouteOption]:
    """Normalize cost/delay/CO2e/reliability and sort feasible options ahead of constrained ones."""
    if not options:
        return []
    w_cost, w_delay, w_co2, w_rel = _priority_weights(priority)
    max_cost = max(o.total_landed_cost_usd for o in options) or 1.0
    max_hours = max(o.total_transit_hours for o in options) or 1.0
    max_co2 = max(o.co2e_kg for o in options) or 1.0

    scored: list[RouteOption] = []
    for opt in options:
        norm_cost = opt.total_landed_cost_usd / max_cost
        norm_time = opt.total_transit_hours / max_hours
        norm_co2 = opt.co2e_kg / max_co2
        rel_pen = 1.0 - opt.min_reliability
        # Lower composite score is better; add penalty if hard constraints failed
        penalty = 0.0 if opt.constraints.all_passed else 2.0 + 0.25 * len(opt.constraints.violations)
        score = round(w_cost * norm_cost + w_delay * norm_time + w_co2 * norm_co2 + w_rel * rel_pen + penalty, 4)
        scored.append(opt.model_copy(update={"composite_score": score}))

    scored.sort(key=lambda o: (0 if o.constraints.all_passed else 1, o.composite_score, o.total_landed_cost_usd))
    return scored


def build_split_shipment_plan(
    options: list[RouteOption],
    lanes_by_id: dict[str, TransportLaneSchema],
    nodes_by_code: dict[str, SupplyNodeSchema],
    *,
    weight_tonnes: float,
    sla_max_hours: float,
    sla_penalty_per_day_usd: float,
    budget_cap_usd: float,
    co2_cap_kg: float | None,
    requires_cold_chain: bool,
    is_hazmat: bool,
    min_reliability: float,
    diverted_load_ratio: float = 0.0,
    mode_rate_multipliers: dict[str, float] | None = None,
) -> SplitShipmentPlan | None:
    """Search split-shipment allocations (10%–40% urgent on fastest route, rest on lowest-cost route)."""
    if len(options) < 2:
        return None

    fastest = min(options, key=lambda o: o.total_transit_hours)
    cheapest = min(options, key=lambda o: o.freight_cost_usd)
    if fastest.lane_ids == cheapest.lane_ids:
        return None
    if fastest.total_transit_hours >= cheapest.total_transit_hours:
        return None

    urgent_lanes = [lanes_by_id[lid] for lid in fastest.lane_ids if lid in lanes_by_id]
    bulk_lanes = [lanes_by_id[lid] for lid in cheapest.lane_ids if lid in lanes_by_id]
    if len(urgent_lanes) != len(fastest.lane_ids) or len(bulk_lanes) != len(cheapest.lane_ids):
        return None

    best_plan: SplitShipmentPlan | None = None

    for urgent_pct in (20.0, 25.0, 30.0, 15.0, 35.0, 40.0, 10.0):
        bulk_pct = 100.0 - urgent_pct
        u_weight = round(weight_tonnes * urgent_pct / 100.0, 2)
        b_weight = round(weight_tonnes - u_weight, 2)

        u_opt = score_route_option(
            f"SPLIT-URG-{int(urgent_pct)}",
            urgent_lanes,
            nodes_by_code,
            weight_tonnes=u_weight,
            sla_max_hours=sla_max_hours,
            sla_penalty_per_day_usd=sla_penalty_per_day_usd * (urgent_pct / 100.0),
            budget_cap_usd=budget_cap_usd,
            co2_cap_kg=co2_cap_kg,
            requires_cold_chain=requires_cold_chain,
            is_hazmat=is_hazmat,
            min_reliability=min_reliability,
            diverted_load_ratio=diverted_load_ratio,
            mode_rate_multipliers=mode_rate_multipliers,
        )
        b_opt = score_route_option(
            f"SPLIT-BLK-{int(bulk_pct)}",
            bulk_lanes,
            nodes_by_code,
            weight_tonnes=b_weight,
            sla_max_hours=sla_max_hours,
            sla_penalty_per_day_usd=sla_penalty_per_day_usd * (bulk_pct / 100.0),
            budget_cap_usd=budget_cap_usd,
            co2_cap_kg=co2_cap_kg,
            requires_cold_chain=requires_cold_chain,
            is_hazmat=is_hazmat,
            min_reliability=min_reliability,
            diverted_load_ratio=diverted_load_ratio,
            mode_rate_multipliers=mode_rate_multipliers,
        )

        combined_freight = round(u_opt.freight_cost_usd + b_opt.freight_cost_usd, 2)
        # Urgent stock covers immediate customer/line demand, protecting half the bulk SLA penalty rate
        combined_sla_penalty = round(u_opt.sla_penalty_usd + b_opt.sla_penalty_usd * 0.5, 2)
        combined_total = round(combined_freight + combined_sla_penalty, 2)
        combined_co2 = round(u_opt.co2e_kg + b_opt.co2e_kg, 2)

        checks = evaluate_split_constraints(
            urgent_lanes=urgent_lanes,
            bulk_lanes=bulk_lanes,
            urgent_weight_tonnes=u_weight,
            bulk_weight_tonnes=b_weight,
            combined_freight_cost_usd=combined_freight,
            combined_co2e_kg=combined_co2,
            urgent_transit_hours=u_opt.total_transit_hours,
            min_reliability=min(u_opt.min_reliability, b_opt.min_reliability),
            budget_cap_usd=budget_cap_usd,
            sla_max_hours=sla_max_hours,
            co2_cap_kg=co2_cap_kg,
            requires_cold_chain=requires_cold_chain,
            is_hazmat=is_hazmat,
            min_reliability_threshold=min_reliability,
        )

        candidate = SplitShipmentPlan(
            urgent_share_pct=urgent_pct,
            bulk_share_pct=bulk_pct,
            urgent_weight_tonnes=u_weight,
            bulk_weight_tonnes=b_weight,
            urgent_route=u_opt,
            bulk_route=b_opt,
            combined_freight_cost_usd=combined_freight,
            combined_sla_penalty_usd=combined_sla_penalty,
            combined_total_cost_usd=combined_total,
            combined_co2e_kg=combined_co2,
            effective_sla_hours=u_opt.total_transit_hours,
            constraints=checks,
            rationale=(
                f"Split {int(urgent_pct)}% ({u_weight:.1f}t) via {'/'.join(u_opt.modes_used)} "
                f"({u_opt.total_transit_days:.1f}d) to protect urgent SLA, and {int(bulk_pct)}% "
                f"({b_weight:.1f}t) via {'/'.join(b_opt.modes_used)} ({b_opt.total_transit_days:.1f}d) "
                f"to keep cost & CO₂e under limits."
            ),
        )

        if best_plan is None:
            best_plan = candidate
        elif candidate.constraints.all_passed and not best_plan.constraints.all_passed:
            best_plan = candidate
        elif candidate.constraints.all_passed == best_plan.constraints.all_passed and candidate.combined_total_cost_usd < best_plan.combined_total_cost_usd:
            best_plan = candidate

    return best_plan
