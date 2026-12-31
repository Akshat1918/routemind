"""Agent 4 — Arbiter: Guardrail Critic that validates plans or triggers structured retry feedback."""

from dataclasses import dataclass

from app.schemas import RouteOption, ShipmentOrderSchema, SplitShipmentPlan


@dataclass
class ArbiterEvaluation:
    accepted: bool
    strategy: str  # "single_route" | "split_shipment" | "hold_escalation"
    chosen_option: RouteOption | None
    chosen_split: SplitShipmentPlan | None
    verdict: str
    feedback_for_retry: str | None


def evaluate_with_arbiter(
    *,
    shipment: ShipmentOrderSchema,
    ranked_options: list[RouteOption],
    split_plan: SplitShipmentPlan | None,
    attempt: int,
    max_retries: int,
    allow_split_shipments: bool,
) -> ArbiterEvaluation:
    """Strictly inspect hard constraints (budget, SLA, cold-chain, hazmat, capacity, reliability, CO2e)."""
    feasible_single = [o for o in ranked_options if o.constraints.all_passed]
    best_single = feasible_single[0] if feasible_single else None

    split_feasible = bool(allow_split_shipments and split_plan and split_plan.constraints.all_passed)

    # Prefer feasible split if it meaningfully beats feasible single route on total landed cost
    if split_feasible and best_single is not None:
        if split_plan.combined_total_cost_usd < best_single.total_landed_cost_usd * 0.96:
            return ArbiterEvaluation(
                accepted=True,
                strategy="split_shipment",
                chosen_option=best_single,
                chosen_split=split_plan,
                verdict=f"PASS (Split): All guardrails satisfied; split saves ${best_single.total_landed_cost_usd - split_plan.combined_total_cost_usd:,.0f} vs. single route.",
                feedback_for_retry=None,
            )

    if best_single is not None:
        return ArbiterEvaluation(
            accepted=True,
            strategy="single_route",
            chosen_option=best_single,
            chosen_split=split_plan,
            verdict=f"PASS: All hard constraints cleared on {best_single.label} (${best_single.freight_cost_usd:,.0f}, {best_single.total_transit_days:.1f}d).",
            feedback_for_retry=None,
        )

    if split_feasible:
        return ArbiterEvaluation(
            accepted=True,
            strategy="split_shipment",
            chosen_option=ranked_options[0] if ranked_options else None,
            chosen_split=split_plan,
            verdict=f"PASS (Split Recovery): No single route cleared constraints; split plan satisfied all rules ({split_plan.rationale}).",
            feedback_for_retry=None,
        )

    # No feasible route found on this attempt
    top_violations = ranked_options[0].constraints.violations if ranked_options else ["No alternate corridor exists between origin and destination."]
    violation_text = "; ".join(top_violations[:3])

    if attempt <= max_retries and ranked_options:
        # Never relax hazmat or cold-chain safety rules!
        has_safety_only = all(("hazmat" in v or "cold_chain" in v) for v in top_violations)
        if not has_safety_only:
            if attempt == 1:
                feedback = f"REJECT (attempt {attempt}): {violation_text}. Retry with split-shipment optimization and reliability floor -0.05."
            else:
                feedback = f"REJECT (attempt {attempt}): {violation_text}. Retry with +35% temporary emergency budget envelope (strictly flagged for HITL approval)."
            return ArbiterEvaluation(
                accepted=False,
                strategy="hold_escalation",
                chosen_option=ranked_options[0],
                chosen_split=split_plan,
                verdict=f"REJECT: {violation_text}",
                feedback_for_retry=feedback,
            )

    return ArbiterEvaluation(
        accepted=False,
        strategy="hold_escalation",
        chosen_option=ranked_options[0] if ranked_options else None,
        chosen_split=split_plan,
        verdict=f"ESCALATE (HITL required): {violation_text}",
        feedback_for_retry=None,
    )
