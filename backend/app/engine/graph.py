"""NetworkX multi-modal supply graph, k-shortest path routing, and BOM blast-radius analysis."""

import json
from collections import deque

import networkx as nx
from sqlalchemy.orm import Session

from app.engine.pricing import (
    EMISSION_FACTORS_REF,
    build_split_shipment_plan,
    rank_route_options,
    score_route_option,
)
from app.models import ShipmentOrder, SupplyDependency, SupplyNode, TransportLane
from app.schemas import (
    BlastRadiusResponse,
    ImpactedDependencySummary,
    ImpactedShipmentSummary,
    OptimizationPriority,
    RouteOption,
    RouteQueryResponse,
    ShipmentOrderSchema,
    SupplyDependencySchema,
    SupplyNodeSchema,
    TransportLaneSchema,
    TransportMode,
)


def node_to_schema(row: SupplyNode) -> SupplyNodeSchema:
    return SupplyNodeSchema(
        code=row.code,
        name=row.name,
        node_type=row.node_type,  # type: ignore[arg-type]
        tier=row.tier,
        country=row.country,
        region=row.region,
        latitude=row.latitude,
        longitude=row.longitude,
        modes=json.loads(row.modes_json or "[]"),
        supports_cold_chain=row.supports_cold_chain,
        supports_hazmat=row.supports_hazmat,
        dwell_hours=row.dwell_hours,
        reliability_score=row.reliability_score,
        badge=row.badge,  # type: ignore[arg-type]
        source_note=row.source_note,
    )


def lane_to_schema(row: TransportLane) -> TransportLaneSchema:
    return TransportLaneSchema(
        id=row.id,
        origin_code=row.origin_code,
        dest_code=row.dest_code,
        mode=row.mode,  # type: ignore[arg-type]
        corridor_name=row.corridor_name,
        distance_km=row.distance_km,
        avg_speed_kmh=row.avg_speed_kmh,
        base_rate_usd_per_tonne_km=row.base_rate_usd_per_tonne_km,
        capacity_tonnes=row.capacity_tonnes,
        utilization_pct=row.utilization_pct,
        supports_cold_chain=row.supports_cold_chain,
        supports_hazmat=row.supports_hazmat,
        reliability_score=row.reliability_score,
        waypoints=json.loads(row.waypoints_json or "[]"),
        badge=row.badge,  # type: ignore[arg-type]
    )


def dep_to_schema(row: SupplyDependency) -> SupplyDependencySchema:
    return SupplyDependencySchema(
        id=row.id,
        upstream_code=row.upstream_code,
        downstream_code=row.downstream_code,
        component_name=row.component_name,
        criticality=row.criticality,  # type: ignore[arg-type]
        daily_downtime_cost_usd=row.daily_downtime_cost_usd,
        badge=row.badge,  # type: ignore[arg-type]
    )


def shipment_to_schema(row: ShipmentOrder) -> ShipmentOrderSchema:
    return ShipmentOrderSchema(
        id=row.id,
        reference_name=row.reference_name,
        origin_code=row.origin_code,
        dest_code=row.dest_code,
        current_route=json.loads(row.current_route_json or "[]"),
        cargo_type=row.cargo_type,  # type: ignore[arg-type]
        weight_tonnes=row.weight_tonnes,
        cargo_value_usd=row.cargo_value_usd,
        sla_max_hours=row.sla_max_hours,
        sla_penalty_per_day_usd=row.sla_penalty_per_day_usd,
        budget_cap_usd=row.budget_cap_usd,
        co2_cap_kg=row.co2_cap_kg,
        requires_cold_chain=row.requires_cold_chain,
        is_hazmat=row.is_hazmat,
        priority=row.priority,  # type: ignore[arg-type]
        status=row.status,  # type: ignore[arg-type]
        badge=row.badge,  # type: ignore[arg-type]
        notes=row.notes,
    )


def load_twin_state(
    db: Session,
) -> tuple[
    dict[str, SupplyNodeSchema],
    dict[str, TransportLaneSchema],
    list[SupplyDependencySchema],
    list[ShipmentOrderSchema],
]:
    nodes = {r.code: node_to_schema(r) for r in db.query(SupplyNode).all()}
    lanes = {r.id: lane_to_schema(r) for r in db.query(TransportLane).all()}
    deps = [dep_to_schema(r) for r in db.query(SupplyDependency).all()]
    shipments = [shipment_to_schema(r) for r in db.query(ShipmentOrder).all()]
    return nodes, lanes, deps, shipments


def _edge_weight(lane: TransportLaneSchema, priority: OptimizationPriority) -> float:
    transit_h = lane.distance_km / max(lane.avg_speed_kmh, 1.0)
    co2_factor = EMISSION_FACTORS_REF[lane.mode].kg_co2e_per_tonne_km
    cost_idx = lane.distance_km * lane.base_rate_usd_per_tonne_km
    if priority == "fastest":
        return transit_h + 0.01 * cost_idx
    if priority == "cheapest":
        return cost_idx + 0.05 * transit_h
    if priority == "lowest_co2":
        return lane.distance_km * co2_factor * 100.0 + 0.02 * transit_h
    # balanced
    return transit_h + 0.55 * cost_idx + lane.distance_km * co2_factor * 12.0


def build_routing_graph(
    nodes_by_code: dict[str, SupplyNodeSchema],
    lanes_by_id: dict[str, TransportLaneSchema],
    *,
    blocked_nodes: set[str] | None = None,
    blocked_lanes: set[str] | None = None,
    allowed_modes: set[TransportMode] | None = None,
    priority: OptimizationPriority = "balanced",
) -> nx.DiGraph:
    """Build a directed graph keeping the best edge per (origin, dest) pair for fast k-shortest paths."""
    blocked_n = blocked_nodes or set()
    blocked_l = blocked_lanes or set()
    modes = allowed_modes or {"ocean", "air", "rail", "road"}

    # Using MultiDiGraph-aware selection onto DiGraph lets Yen's shortest_simple_paths run fast and deterministically
    g = nx.DiGraph()
    for code, node in nodes_by_code.items():
        if code in blocked_n:
            continue
        g.add_node(code, **node.model_dump())

    for lane in lanes_by_id.values():
        if lane.id in blocked_l:
            continue
        if lane.origin_code in blocked_n or lane.dest_code in blocked_n:
            continue
        if lane.mode not in modes:
            continue
        w = _edge_weight(lane, priority)
        if g.has_edge(lane.origin_code, lane.dest_code):
            if w < g[lane.origin_code][lane.dest_code]["weight"]:
                g[lane.origin_code][lane.dest_code].update({"weight": w, "lane": lane})
        else:
            g.add_edge(lane.origin_code, lane.dest_code, weight=w, lane=lane)
    return g


def _paths_for_mode_set(
    nodes_by_code: dict[str, SupplyNodeSchema],
    lanes_by_id: dict[str, TransportLaneSchema],
    origin_code: str,
    dest_code: str,
    *,
    blocked_nodes: set[str],
    blocked_lanes: set[str],
    allowed_modes: set[TransportMode],
    priority: OptimizationPriority,
    max_paths: int = 4,
) -> list[list[TransportLaneSchema]]:
    g = build_routing_graph(
        nodes_by_code,
        lanes_by_id,
        blocked_nodes=blocked_nodes,
        blocked_lanes=blocked_lanes,
        allowed_modes=allowed_modes,
        priority=priority,
    )
    if origin_code not in g or dest_code not in g:
        return []

    found: list[list[TransportLaneSchema]] = []
    try:
        for node_path in nx.shortest_simple_paths(g, origin_code, dest_code, weight="weight"):
            lanes = [g[node_path[i]][node_path[i + 1]]["lane"] for i in range(len(node_path) - 1)]
            found.append(lanes)
            if len(found) >= max_paths:
                break
    except nx.NetworkXNoPath:
        return []
    return found


def evaluate_routes(
    nodes_by_code: dict[str, SupplyNodeSchema],
    lanes_by_id: dict[str, TransportLaneSchema],
    *,
    origin_code: str,
    dest_code: str,
    weight_tonnes: float,
    sla_max_hours: float,
    sla_penalty_per_day_usd: float,
    budget_cap_usd: float,
    co2_cap_kg: float | None = None,
    requires_cold_chain: bool = False,
    is_hazmat: bool = False,
    min_reliability: float = 0.80,
    blocked_nodes: list[str] | None = None,
    blocked_lanes: list[str] | None = None,
    allowed_modes: list[TransportMode] | None = None,
    priority: OptimizationPriority = "balanced",
    diverted_load_ratio: float = 0.0,
    mode_rate_multipliers: dict[str, float] | None = None,
    k_paths: int = 6,
) -> RouteQueryResponse:
    """Find diverse multi-modal candidate routes (ocean, air, rail, intermodal), check guardrails, and propose split plans."""
    blocked_n = set(blocked_nodes or [])
    blocked_l = set(blocked_lanes or [])
    base_modes: set[TransportMode] = set(allowed_modes or ["ocean", "air", "rail", "road"])

    # Gather diverse candidates across the full graph PLUS mode-focused subgraphs
    candidate_lane_lists: list[list[TransportLaneSchema]] = []
    seen_sigs: set[tuple[str, ...]] = set()

    def _add(lane_list: list[TransportLaneSchema]) -> None:
        sig = tuple(l.id for l in lane_list)
        if sig and sig not in seen_sigs:
            seen_sigs.add(sig)
            candidate_lane_lists.append(lane_list)

    # Full multi-modal shortest paths
    for p in _paths_for_mode_set(
        nodes_by_code,
        lanes_by_id,
        origin_code,
        dest_code,
        blocked_nodes=blocked_n,
        blocked_lanes=blocked_l,
        allowed_modes=base_modes,
        priority=priority,
        max_paths=k_paths,
    ):
        _add(p)

    # Focused mode-family sweeps so Ocean, Air, and Rail/Intermodal alternatives are always surfaced
    mode_families: list[set[TransportMode]] = [
        base_modes & {"ocean", "road"},
        base_modes & {"air", "road"},
        base_modes & {"rail", "road", "ocean"},
        base_modes & {"rail", "road"},
    ]
    for fam in mode_families:
        if not fam:
            continue
        for p in _paths_for_mode_set(
            nodes_by_code,
            lanes_by_id,
            origin_code,
            dest_code,
            blocked_nodes=blocked_n,
            blocked_lanes=blocked_l,
            allowed_modes=fam,
            priority=priority,
            max_paths=2,
        ):
            _add(p)

    raw_options: list[RouteOption] = []
    for idx, lane_list in enumerate(candidate_lane_lists, start=1):
        opt = score_route_option(
            option_id=f"OPT-{idx}",
            lanes=lane_list,
            nodes_by_code=nodes_by_code,
            weight_tonnes=weight_tonnes,
            sla_max_hours=sla_max_hours,
            sla_penalty_per_day_usd=sla_penalty_per_day_usd,
            budget_cap_usd=budget_cap_usd,
            co2_cap_kg=co2_cap_kg,
            requires_cold_chain=requires_cold_chain,
            is_hazmat=is_hazmat,
            min_reliability=min_reliability,
            diverted_load_ratio=diverted_load_ratio,
            mode_rate_multipliers=mode_rate_multipliers,
        )
        raw_options.append(opt)

    ranked = rank_route_options(raw_options, priority=priority)
    top_options = ranked[: max(k_paths, 6)]
    feasible_count = sum(1 for o in top_options if o.constraints.all_passed)
    recommended = next((o for o in top_options if o.constraints.all_passed), top_options[0] if top_options else None)

    split_plan = build_split_shipment_plan(
        options=ranked,
        lanes_by_id=lanes_by_id,
        nodes_by_code=nodes_by_code,
        weight_tonnes=weight_tonnes,
        sla_max_hours=sla_max_hours,
        sla_penalty_per_day_usd=sla_penalty_per_day_usd,
        budget_cap_usd=budget_cap_usd,
        co2_cap_kg=co2_cap_kg,
        requires_cold_chain=requires_cold_chain,
        is_hazmat=is_hazmat,
        min_reliability=min_reliability,
        diverted_load_ratio=diverted_load_ratio,
        mode_rate_multipliers=mode_rate_multipliers,
    )

    modes_present = {m for o in top_options for m in o.modes_used} or base_modes
    factors_used = [EMISSION_FACTORS_REF[m] for m in sorted(modes_present)]

    return RouteQueryResponse(
        origin_code=origin_code,
        dest_code=dest_code,
        priority=priority,
        blocked_nodes=sorted(blocked_n),
        blocked_lanes=sorted(blocked_l),
        feasible_options=feasible_count,
        total_options=len(top_options),
        options=top_options,
        recommended_option=recommended,
        split_plan=split_plan,
        emission_factors_used=factors_used,
    )


def compute_blast_radius(
    nodes_by_code: dict[str, SupplyNodeSchema],
    lanes_by_id: dict[str, TransportLaneSchema],
    dependencies: list[SupplyDependencySchema],
    shipments: list[ShipmentOrderSchema],
    *,
    blocked_nodes: list[str],
    blocked_lanes: list[str],
) -> BlastRadiusResponse:
    """Traverse active shipment routes and multi-tier BOM dependencies to measure exposure."""
    blocked_n = set(blocked_nodes)
    blocked_l = set(blocked_lanes)
    # Also expand reverse lane IDs automatically when user passes base lane id
    expanded_lanes = set(blocked_l)
    for lid in list(blocked_l):
        if lid.endswith("-REV"):
            expanded_lanes.add(lid[:-4])
        elif f"{lid}-REV" in lanes_by_id:
            expanded_lanes.add(f"{lid}-REV")

    # 1. Downstream BFS across multi-tier BOM dependencies
    adj: dict[str, list[SupplyDependencySchema]] = {}
    for dep in dependencies:
        adj.setdefault(dep.upstream_code, []).append(dep)

    impacted_nodes: set[str] = set(blocked_n)
    for lid in expanded_lanes:
        lane = lanes_by_id.get(lid)
        if lane:
            impacted_nodes.add(lane.origin_code)
            impacted_nodes.add(lane.dest_code)

    queue: deque[tuple[str, int]] = deque((n, 0) for n in impacted_nodes)
    visited_deps: dict[str, ImpactedDependencySummary] = {}
    seen_nodes: set[str] = set(impacted_nodes)

    while queue:
        curr, depth = queue.popleft()
        for dep in adj.get(curr, []):
            if dep.id not in visited_deps:
                visited_deps[dep.id] = ImpactedDependencySummary(
                    dependency_id=dep.id,
                    upstream_code=dep.upstream_code,
                    downstream_code=dep.downstream_code,
                    component_name=dep.component_name,
                    criticality=dep.criticality,
                    daily_downtime_cost_usd=dep.daily_downtime_cost_usd,
                    hop_distance=depth + 1,
                )
            if dep.downstream_code not in seen_nodes:
                seen_nodes.add(dep.downstream_code)
                impacted_nodes.add(dep.downstream_code)
                queue.append((dep.downstream_code, depth + 1))

    # 2. Match active shipments whose current route touches any blocked node or lane
    impacted_shipments: list[ImpactedShipmentSummary] = []
    for shp in shipments:
        matched_reason = ""
        if shp.origin_code in blocked_n:
            matched_reason = f"Origin node {shp.origin_code} disrupted"
        elif shp.dest_code in blocked_n:
            matched_reason = f"Destination node {shp.dest_code} disrupted"
        else:
            for lid in shp.current_route:
                if lid in expanded_lanes:
                    matched_reason = f"Transits disrupted lane {lid}"
                    break
                lane = lanes_by_id.get(lid)
                if lane and (lane.origin_code in blocked_n or lane.dest_code in blocked_n):
                    hit = lane.origin_code if lane.origin_code in blocked_n else lane.dest_code
                    matched_reason = f"Transits disrupted hub {hit} via {lid}"
                    break

        if matched_reason:
            impacted_shipments.append(
                ImpactedShipmentSummary(
                    shipment_id=shp.id,
                    reference_name=shp.reference_name,
                    origin_code=shp.origin_code,
                    dest_code=shp.dest_code,
                    cargo_type=shp.cargo_type,
                    cargo_value_usd=shp.cargo_value_usd,
                    sla_penalty_per_day_usd=shp.sla_penalty_per_day_usd,
                    priority=shp.priority,
                    matched_reason=matched_reason,
                    badge=shp.badge,
                )
            )

    cargo_var = round(sum(s.cargo_value_usd for s in impacted_shipments), 2)
    daily_sla = round(sum(s.sla_penalty_per_day_usd for s in impacted_shipments), 2)
    daily_downtime = round(sum(d.daily_downtime_cost_usd for d in visited_deps.values()), 2)

    return BlastRadiusResponse(
        blocked_nodes=sorted(blocked_n),
        blocked_lanes=sorted(expanded_lanes),
        impacted_node_codes=sorted(n for n in impacted_nodes if n in nodes_by_code),
        impacted_shipments=impacted_shipments,
        impacted_dependencies=sorted(visited_deps.values(), key=lambda d: (d.hop_distance, -d.daily_downtime_cost_usd)),
        cargo_value_at_risk_usd=cargo_var,
        daily_sla_exposure_usd=daily_sla,
        daily_downtime_exposure_usd=daily_downtime,
        total_daily_exposure_usd=round(daily_sla + daily_downtime, 2),
    )
