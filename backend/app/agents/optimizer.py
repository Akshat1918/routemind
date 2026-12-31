"""Agent 3 — Carrier Swarm: Runs Ocean, Air, and Rail/Intermodal sub-agents in parallel."""

import asyncio
import time

from app.engine.graph import evaluate_routes
from app.engine.pricing import build_split_shipment_plan, rank_route_options, score_route_option
from app.schemas import (
    OptimizationPriority,
    RouteOption,
    ShipmentOrderSchema,
    SplitShipmentPlan,
    SupplyNodeSchema,
    TransportLaneSchema,
    TransportMode,
)


def _evaluate_mode_agent(
    agent_label: str,
    allowed_modes: list[TransportMode],
    shipment: ShipmentOrderSchema,
    nodes_by_code: dict[str, SupplyNodeSchema],
    lanes_by_id: dict[str, TransportLaneSchema],
    blocked_nodes: list[str],
    blocked_lanes: list[str],
    priority: OptimizationPriority,
    min_reliability: float,
    budget_cap_override: float,
    diverted_load_ratio: float,
    mode_rate_multipliers: dict[str, float] | None = None,
) -> dict:
    start = time.perf_counter()
    res = evaluate_routes(
        nodes_by_code,
        lanes_by_id,
        origin_code=shipment.origin_code,
        dest_code=shipment.dest_code,
        weight_tonnes=shipment.weight_tonnes,
        sla_max_hours=shipment.sla_max_hours,
        sla_penalty_per_day_usd=shipment.sla_penalty_per_day_usd,
        budget_cap_usd=budget_cap_override,
        co2_cap_kg=shipment.co2_cap_kg,
        requires_cold_chain=shipment.requires_cold_chain,
        is_hazmat=shipment.is_hazmat,
        min_reliability=min_reliability,
        blocked_nodes=blocked_nodes,
        blocked_lanes=blocked_lanes,
        allowed_modes=allowed_modes,
        priority=priority,
        diverted_load_ratio=diverted_load_ratio,
        mode_rate_multipliers=mode_rate_multipliers,
        k_paths=3,
    )
    latency = round((time.perf_counter() - start) * 1000, 1)
    return {
        "agent_label": agent_label,
        "modes": allowed_modes,
        "options": res.options,
        "latency_ms": latency,
    }


async def run_carrier_swarm_for_shipment(
    *,
    shipment: ShipmentOrderSchema,
    nodes_by_code: dict[str, SupplyNodeSchema],
    lanes_by_id: dict[str, TransportLaneSchema],
    blocked_nodes: list[str],
    blocked_lanes: list[str],
    priority: OptimizationPriority,
    min_reliability: float,
    budget_cap_override: float,
    diverted_load_ratio: float,
    allow_split_shipments: bool,
    mode_rate_multipliers: dict[str, float] | None = None,
) -> tuple[list[RouteOption], SplitShipmentPlan | None, list[dict]]:
    """Fan out concurrently to Ocean, Air, and Rail/Intermodal sub-agents, then merge & rank."""
    ocean_task = asyncio.to_thread(
        _evaluate_mode_agent,
        "Ocean Carrier Agent",
        ["ocean", "road"],
        shipment,
        nodes_by_code,
        lanes_by_id,
        blocked_nodes,
        blocked_lanes,
        priority,
        min_reliability,
        budget_cap_override,
        diverted_load_ratio,
        mode_rate_multipliers,
    )
    air_task = asyncio.to_thread(
        _evaluate_mode_agent,
        "Air Freight Agent",
        ["air", "road"],
        shipment,
        nodes_by_code,
        lanes_by_id,
        blocked_nodes,
        blocked_lanes,
        priority,
        min_reliability,
        budget_cap_override,
        diverted_load_ratio,
        mode_rate_multipliers,
    )
    rail_task = asyncio.to_thread(
        _evaluate_mode_agent,
        "Rail & Intermodal Agent",
        ["rail", "road", "ocean"],
        shipment,
        nodes_by_code,
        lanes_by_id,
        blocked_nodes,
        blocked_lanes,
        priority,
        min_reliability,
        budget_cap_override,
        diverted_load_ratio,
        mode_rate_multipliers,
    )

    ocean_res, air_res, rail_res = await asyncio.gather(ocean_task, air_task, rail_task)
    worker_reports = [ocean_res, air_res, rail_res]

    # Deduplicate options by exact lane signature
    deduped: list[RouteOption] = []
    seen: set[tuple[str, ...]] = set()
    for rep in worker_reports:
        for opt in rep["options"]:
            sig = tuple(opt.lane_ids)
            if sig not in seen:
                seen.add(sig)
                deduped.append(opt.model_copy(update={"option_id": f"{shipment.id}-OPT-{len(deduped)+1}"}))

    ranked = rank_route_options(deduped, priority=priority)
    split_plan: SplitShipmentPlan | None = None
    if allow_split_shipments and len(ranked) >= 2:
        split_plan = build_split_shipment_plan(
            options=ranked,
            lanes_by_id=lanes_by_id,
            nodes_by_code=nodes_by_code,
            weight_tonnes=shipment.weight_tonnes,
            sla_max_hours=shipment.sla_max_hours,
            sla_penalty_per_day_usd=shipment.sla_penalty_per_day_usd,
            budget_cap_usd=budget_cap_override,
            co2_cap_kg=shipment.co2_cap_kg,
            requires_cold_chain=shipment.requires_cold_chain,
            is_hazmat=shipment.is_hazmat,
            min_reliability=min_reliability,
            diverted_load_ratio=diverted_load_ratio,
            mode_rate_multipliers=mode_rate_multipliers,
        )

    return ranked, split_plan, worker_reports


def compute_baseline_metrics(
    shipment: ShipmentOrderSchema,
    nodes_by_code: dict[str, SupplyNodeSchema],
    lanes_by_id: dict[str, TransportLaneSchema],
    disruption_duration_days: int,
) -> tuple[float, float, float, float]:
    """Compute realistic 'Do-Nothing' baseline cost, transit days, SLA penalty, and CO2e."""
    current_lanes = [lanes_by_id[lid] for lid in shipment.current_route if lid in lanes_by_id]
    if not current_lanes:
        # Approximate using unblocked optimal cost
        return 0.0, 0.0, float(disruption_duration_days * shipment.sla_penalty_per_day_usd), 0.0

    base_opt = score_route_option(
        f"{shipment.id}-BASE",
        current_lanes,
        nodes_by_code,
        weight_tonnes=shipment.weight_tonnes,
        sla_max_hours=shipment.sla_max_hours,
        sla_penalty_per_day_usd=shipment.sla_penalty_per_day_usd,
        budget_cap_usd=shipment.budget_cap_usd,
        co2_cap_kg=shipment.co2_cap_kg,
        requires_cold_chain=shipment.requires_cold_chain,
        is_hazmat=shipment.is_hazmat,
        min_reliability=0.0,
        diverted_load_ratio=0.0,
    )
    # Waiting out the disruption adds full disruption delay hours on top of baseline transit
    delayed_hours = base_opt.total_transit_hours + disruption_duration_days * 24.0
    extra_delay_h = max(0.0, delayed_hours - shipment.sla_max_hours)
    baseline_penalty = round((extra_delay_h / 24.0) * shipment.sla_penalty_per_day_usd, 2)
    return (
        base_opt.freight_cost_usd,
        round(delayed_hours / 24.0, 2),
        baseline_penalty,
        base_opt.co2e_kg,
    )
