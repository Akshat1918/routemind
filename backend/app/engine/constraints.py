"""Hard business & safety guardrail verification for candidate routes and split plans."""

from app.schemas import ConstraintCheckItem, ConstraintCheckResult, SupplyNodeSchema, TransportLaneSchema


def evaluate_constraints(
    *,
    lanes: list[TransportLaneSchema],
    nodes_by_code: dict[str, SupplyNodeSchema],
    weight_tonnes: float,
    freight_cost_usd: float,
    total_transit_hours: float,
    co2e_kg: float,
    min_reliability: float,
    budget_cap_usd: float,
    sla_max_hours: float,
    co2_cap_kg: float | None,
    requires_cold_chain: bool,
    is_hazmat: bool,
    min_reliability_threshold: float,
) -> ConstraintCheckResult:
    """Evaluate all hard operational, regulatory, and policy guardrails on a single route."""
    checks: list[ConstraintCheckItem] = []

    # 1. Budget cap
    budget_ok = freight_cost_usd <= budget_cap_usd
    checks.append(
        ConstraintCheckItem(
            rule="budget_cap",
            passed=budget_ok,
            actual=f"${freight_cost_usd:,.0f}",
            limit=f"<= ${budget_cap_usd:,.0f}",
            detail="Freight cost within budget cap." if budget_ok else f"Exceeds budget by ${freight_cost_usd - budget_cap_usd:,.0f}.",
        )
    )

    # 2. SLA delivery window
    sla_ok = total_transit_hours <= sla_max_hours
    checks.append(
        ConstraintCheckItem(
            rule="sla_window",
            passed=sla_ok,
            actual=f"{total_transit_hours:.1f}h ({total_transit_hours/24:.1f}d)",
            limit=f"<= {sla_max_hours:.1f}h ({sla_max_hours/24:.1f}d)",
            detail="Arrives inside SLA window." if sla_ok else f"Misses SLA by {total_transit_hours - sla_max_hours:.1f}h ({(total_transit_hours - sla_max_hours)/24:.1f}d).",
        )
    )

    # 3. Cold-chain capability
    if requires_cold_chain:
        bad_lanes = [l.id for l in lanes if not l.supports_cold_chain]
        bad_nodes = [
            code
            for code in {l.origin_code for l in lanes} | {l.dest_code for l in lanes}
            if code in nodes_by_code and not nodes_by_code[code].supports_cold_chain
        ]
        cold_ok = not bad_lanes and not bad_nodes
        checks.append(
            ConstraintCheckItem(
                rule="cold_chain",
                passed=cold_ok,
                actual="supported" if cold_ok else f"unsupported ({','.join(bad_lanes + bad_nodes)})",
                limit="reefer/temp-controlled required",
                detail="All legs and hubs support cold-chain." if cold_ok else "Route contains non-cold-chain leg or hub.",
            )
        )

    # 4. Hazmat eligibility
    if is_hazmat:
        bad_haz = [l.id for l in lanes if not l.supports_hazmat]
        haz_ok = not bad_haz
        checks.append(
            ConstraintCheckItem(
                rule="hazmat_clearance",
                passed=haz_ok,
                actual="cleared" if haz_ok else f"restricted ({','.join(bad_haz)})",
                limit="hazmat-cleared lanes required",
                detail="All legs cleared for hazmat cargo." if haz_ok else f"Hazmat forbidden on {', '.join(bad_haz)} (e.g. passenger-restricted air).",
            )
        )

    # 5. Lane available capacity
    tight_lanes = []
    for l in lanes:
        free_t = l.capacity_tonnes * max(0.05, (100.0 - l.utilization_pct) / 100.0)
        if weight_tonnes > free_t:
            tight_lanes.append(f"{l.id} ({free_t:.0f}t free)")
    cap_ok = not tight_lanes
    checks.append(
        ConstraintCheckItem(
            rule="lane_capacity",
            passed=cap_ok,
            actual=f"{weight_tonnes:.1f}t needed",
            limit="available slot >= shipment weight",
            detail="Sufficient slot capacity on all legs." if cap_ok else f"Insufficient capacity on {', '.join(tight_lanes)}.",
        )
    )

    # 6. Carrier/lane reliability
    rel_ok = min_reliability >= min_reliability_threshold
    checks.append(
        ConstraintCheckItem(
            rule="reliability",
            passed=rel_ok,
            actual=f"{min_reliability:.2f}",
            limit=f">= {min_reliability_threshold:.2f}",
            detail="Meets minimum reliability score." if rel_ok else f"Weakest leg reliability {min_reliability:.2f} below {min_reliability_threshold:.2f}.",
        )
    )

    # 7. Scope 3 CO2e cap (when configured)
    if co2_cap_kg is not None:
        co2_ok = co2e_kg <= co2_cap_kg
        checks.append(
            ConstraintCheckItem(
                rule="co2e_cap",
                passed=co2_ok,
                actual=f"{co2e_kg:,.0f} kg CO2e",
                limit=f"<= {co2_cap_kg:,.0f} kg CO2e",
                detail="Within Scope 3 emissions budget." if co2_ok else f"Exceeds CO2e cap by {co2e_kg - co2_cap_kg:,.0f} kg.",
            )
        )

    violations = [f"[{c.rule}] {c.detail}" for c in checks if not c.passed]
    return ConstraintCheckResult(all_passed=len(violations) == 0, violations=violations, checks=checks)


def evaluate_split_constraints(
    *,
    urgent_lanes: list[TransportLaneSchema],
    bulk_lanes: list[TransportLaneSchema],
    urgent_weight_tonnes: float,
    bulk_weight_tonnes: float,
    combined_freight_cost_usd: float,
    combined_co2e_kg: float,
    urgent_transit_hours: float,
    min_reliability: float,
    budget_cap_usd: float,
    sla_max_hours: float,
    co2_cap_kg: float | None,
    requires_cold_chain: bool,
    is_hazmat: bool,
    min_reliability_threshold: float,
) -> ConstraintCheckResult:
    """Evaluate hard guardrails across a combined urgent+bulk split shipment."""
    checks: list[ConstraintCheckItem] = []

    budget_ok = combined_freight_cost_usd <= budget_cap_usd
    checks.append(
        ConstraintCheckItem(
            rule="budget_cap",
            passed=budget_ok,
            actual=f"${combined_freight_cost_usd:,.0f}",
            limit=f"<= ${budget_cap_usd:,.0f}",
            detail="Combined split freight within budget." if budget_ok else f"Split exceeds budget by ${combined_freight_cost_usd - budget_cap_usd:,.0f}.",
        )
    )

    sla_ok = urgent_transit_hours <= sla_max_hours
    checks.append(
        ConstraintCheckItem(
            rule="sla_window_urgent_tranche",
            passed=sla_ok,
            actual=f"{urgent_transit_hours:.1f}h ({urgent_transit_hours/24:.1f}d)",
            limit=f"<= {sla_max_hours:.1f}h ({sla_max_hours/24:.1f}d)",
            detail="Urgent tranche meets SLA window." if sla_ok else "Even urgent tranche misses SLA.",
        )
    )

    all_lanes = urgent_lanes + bulk_lanes
    if requires_cold_chain:
        bad = [l.id for l in all_lanes if not l.supports_cold_chain]
        ok = not bad
        checks.append(
            ConstraintCheckItem(
                rule="cold_chain",
                passed=ok,
                actual="supported" if ok else f"unsupported ({','.join(bad)})",
                limit="reefer/temp-controlled required",
                detail="Both tranches support cold-chain." if ok else "Split includes non-cold-chain leg.",
            )
        )

    if is_hazmat:
        bad = [l.id for l in all_lanes if not l.supports_hazmat]
        ok = not bad
        checks.append(
            ConstraintCheckItem(
                rule="hazmat_clearance",
                passed=ok,
                actual="cleared" if ok else f"restricted ({','.join(bad)})",
                limit="hazmat-cleared lanes required",
                detail="Both tranches cleared for hazmat." if ok else f"Hazmat forbidden on {', '.join(bad)}.",
            )
        )

    cap_issues = []
    for l in urgent_lanes:
        free_t = l.capacity_tonnes * max(0.05, (100.0 - l.utilization_pct) / 100.0)
        if urgent_weight_tonnes > free_t:
            cap_issues.append(f"{l.id} urgent ({free_t:.0f}t free)")
    for l in bulk_lanes:
        free_t = l.capacity_tonnes * max(0.05, (100.0 - l.utilization_pct) / 100.0)
        if bulk_weight_tonnes > free_t:
            cap_issues.append(f"{l.id} bulk ({free_t:.0f}t free)")
    checks.append(
        ConstraintCheckItem(
            rule="lane_capacity",
            passed=not cap_issues,
            actual=f"{urgent_weight_tonnes:.1f}t + {bulk_weight_tonnes:.1f}t",
            limit="available slot per tranche",
            detail="Both tranches fit within available capacity." if not cap_issues else ", ".join(cap_issues),
        )
    )

    rel_ok = min_reliability >= min_reliability_threshold
    checks.append(
        ConstraintCheckItem(
            rule="reliability",
            passed=rel_ok,
            actual=f"{min_reliability:.2f}",
            limit=f">= {min_reliability_threshold:.2f}",
            detail="Both tranches meet reliability floor." if rel_ok else f"Min reliability {min_reliability:.2f} below {min_reliability_threshold:.2f}.",
        )
    )

    if co2_cap_kg is not None:
        co2_ok = combined_co2e_kg <= co2_cap_kg
        checks.append(
            ConstraintCheckItem(
                rule="co2e_cap",
                passed=co2_ok,
                actual=f"{combined_co2e_kg:,.0f} kg CO2e",
                limit=f"<= {co2_cap_kg:,.0f} kg CO2e",
                detail="Combined emissions within Scope 3 cap." if co2_ok else f"Exceeds CO2e cap by {combined_co2e_kg - co2_cap_kg:,.0f} kg.",
            )
        )

    violations = [f"[{c.rule}] {c.detail}" for c in checks if not c.passed]
    return ConstraintCheckResult(all_passed=len(violations) == 0, violations=violations, checks=checks)
