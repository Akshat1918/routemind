"""Agent 2 — Cartographer: Multi-tier supply graph & BOM blast-radius analyzer."""

import time

from app.engine.graph import compute_blast_radius
from app.schemas import (
    BlastRadiusResponse,
    ParsedDisruption,
    ShipmentOrderSchema,
    SupplyDependencySchema,
    SupplyNodeSchema,
    TransportLaneSchema,
)


def run_cartographer(
    *,
    disruption: ParsedDisruption,
    nodes_by_code: dict[str, SupplyNodeSchema],
    lanes_by_id: dict[str, TransportLaneSchema],
    dependencies: list[SupplyDependencySchema],
    shipments: list[ShipmentOrderSchema],
) -> tuple[BlastRadiusResponse, float]:
    """Traverse active shipments and downstream multi-tier BOM dependencies."""
    start = time.perf_counter()
    blast = compute_blast_radius(
        nodes_by_code,
        lanes_by_id,
        dependencies,
        shipments,
        blocked_nodes=disruption.blocked_nodes,
        blocked_lanes=disruption.blocked_lanes,
    )
    latency = round((time.perf_counter() - start) * 1000, 1)
    return blast, latency
