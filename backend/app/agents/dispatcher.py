"""Agent 5 — Dispatcher: Atomic ledger mutation, HITL gate, rollback snapshots & Markdown audit packet."""

from datetime import datetime, timezone
import json

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.llm import structured_llm_call
from app.models import AuditEvent, IncidentRun, ShipmentOrder
from app.schemas import (
    BlastRadiusResponse,
    ExecutionMode,
    ParsedDisruption,
    RunPolicy,
    ShipmentRecommendation,
)


class _ExecSummaryPayload(BaseModel):
    summary: str


async def generate_executive_summary(
    *,
    disruption: ParsedDisruption,
    blast: BlastRadiusResponse,
    recommendations: list[ShipmentRecommendation],
    status: str,
    hitl_reason: str | None,
    force_deterministic: bool,
) -> tuple[str, ExecutionMode, float]:
    total_saved = sum(r.sla_saved_usd for r in recommendations)
    total_cost = sum(r.recommended_cost_usd for r in recommendations)
    splits = sum(1 for r in recommendations if r.selected_strategy == "split_shipment")
    holds = sum(1 for r in recommendations if r.selected_strategy == "hold_escalation")

    prompt = (
        "You are Dispatcher, writing a crisp 3-sentence executive supply chain ops brief (no markdown headings).\n"
        f"Disruption: {disruption.title} (severity={disruption.severity}, hubs={disruption.blocked_nodes}).\n"
        f"Impacted shipments: {len(recommendations)}; Cargo Value-at-Risk: ${blast.cargo_value_at_risk_usd:,.0f}.\n"
        f"Recommended freight cost: ${total_cost:,.0f}; Estimated SLA penalty avoided: ${total_saved:,.0f}; "
        f"Split shipments: {splits}; Escalations/holds: {holds}; Run status: {status}; HITL reason: {hitl_reason or 'none'}.\n"
        "Mention exact dollar figures accurately and do not invent extra facts."
    )
    parsed, mode, latency, _ = await structured_llm_call(
        prompt, _ExecSummaryPayload, force_deterministic=force_deterministic
    )
    if parsed and parsed.summary.strip():
        return parsed.summary.strip(), mode, latency

    action_phrase = (
        "Autonomous reroutes executed atomically on the ledger with rollback snapshots."
        if status == "executed"
        else f"Execution paused at HITL gate ({hitl_reason or 'operator sign-off required'})."
    )
    text = (
        f"Detected {disruption.severity.upper()} disruption '{disruption.title}' affecting "
        f"{', '.join(disruption.blocked_nodes)} and {len(recommendations)} active shipment(s) "
        f"(${blast.cargo_value_at_risk_usd:,.0f} cargo Value-at-Risk). "
        f"Multi-agent optimization recommends ${total_cost:,.0f} in rerouted freight "
        f"({splits} split-shipment plan(s), {holds} escalation(s)), avoiding an estimated "
        f"${total_saved:,.0f} in SLA penalties. {action_phrase}"
    )
    return text, "deterministic_fallback", latency


def build_audit_markdown(
    *,
    run_id: str,
    disruption: ParsedDisruption,
    source_type: str,
    source_url: str | None,
    source_badge: str,
    execution_mode: str,
    status: str,
    policy: RunPolicy,
    blast: BlastRadiusResponse,
    recommendations: list[ShipmentRecommendation],
    executive_summary: str,
    hitl_reason: str | None,
) -> str:
    lines = [
        f"# RouteMind Audit Packet — `{run_id}`",
        "",
        f"- **Disruption:** {disruption.title}",
        f"- **Severity:** {disruption.severity.upper()} | **Category:** `{disruption.category}`",
        f"- **Blocked Hubs:** `{', '.join(disruption.blocked_nodes)}`",
        f"- **Source Provenance:** `{source_badge}` (`{source_type}`)" + (f" — {source_url}" if source_url else ""),
        f"- **Agent Execution Mode:** `{execution_mode}`",
        f"- **Final Status:** `{status}`",
        f"- **Policy:** priority=`{policy.priority}`, auto_approve_cap=`${policy.auto_approve_budget_usd:,.0f}`, max_retries=`{policy.max_retries}`",
        "",
        "## Executive Summary",
        executive_summary,
        "",
    ]
    if hitl_reason:
        lines += [f"> **HITL Gate Reason:** {hitl_reason}", ""]

    lines += [
        "## Blast Radius & Exposure",
        f"- **Impacted Shipments:** {len(blast.impacted_shipments)}",
        f"- **Cargo Value-at-Risk:** ${blast.cargo_value_at_risk_usd:,.0f}",
        f"- **Daily SLA Exposure:** ${blast.daily_sla_exposure_usd:,.0f}/day",
        f"- **Downstream BOM Downtime Exposure:** ${blast.daily_downtime_exposure_usd:,.0f}/day",
        "",
        "## Per-Shipment Reroute Decisions",
        "",
        "| Shipment | Strategy | Freight Cost | SLA Saved | CO₂e Δ (kg) | Guardrails | Verdict |",
        "|---|---|---:|---:|---:|---|---|",
    ]
    for r in recommendations:
        lines.append(
            f"| `{r.shipment_id}` ({r.reference_name}) | `{r.selected_strategy}` | "
            f"${r.recommended_cost_usd:,.0f} | ${r.sla_saved_usd:,.0f} | {r.co2e_delta_kg:+,.0f} | "
            f"{'PASS' if r.all_constraints_passed else 'HITL'} | {r.arbiter_verdict} |"
        )
    lines += [
        "",
        "---",
        "*Emissions factors: UK DEFRA/DESNZ 2024/2025 Scope 3 conversion factors (`REF`). Cost rates: transparent parametric model (`MODEL`).*",
    ]
    return "\n".join(lines)


def apply_reroutes_atomically(
    db: Session,
    run: IncidentRun,
    recommendations: list[ShipmentRecommendation],
    actor: str,
    event_type: str,
    note: str | None = None,
) -> dict:
    """Save pre-mutation route/status snapshot for rollback, then mutate shipment orders."""
    snapshot: dict[str, dict] = {}
    mutated_count = 0

    for rec in recommendations:
        row = db.query(ShipmentOrder).filter(ShipmentOrder.id == rec.shipment_id).first()
        if not row:
            continue
        snapshot[rec.shipment_id] = {
            "current_route_json": row.current_route_json,
            "status": row.status,
        }
        if rec.selected_strategy == "single_route" and rec.selected_option:
            row.current_route_json = json.dumps(rec.selected_option.lane_ids)
            row.status = "rerouted"
            mutated_count += 1
        elif rec.selected_strategy == "split_shipment" and rec.split_plan:
            row.current_route_json = json.dumps(rec.split_plan.urgent_route.lane_ids)
            row.status = "rerouted"
            mutated_count += 1
        elif rec.selected_strategy == "hold_escalation":
            row.status = "held"

    run.rollback_snapshot_json = json.dumps(snapshot)
    run.status = "executed"
    run.decided_by = actor
    run.decided_at = datetime.now(timezone.utc)
    db.add(
        AuditEvent(
            run_id=run.id,
            event_type=event_type,
            actor=actor,
            detail=f"Applied reroutes to {mutated_count}/{len(recommendations)} shipment(s). {note or ''}".strip(),
        )
    )
    db.commit()
    return snapshot


def rollback_run_atomically(db: Session, run: IncidentRun, actor: str, note: str | None = None) -> int:
    """Restore every shipment touched by `run` to its exact pre-execution route and status."""
    snapshot: dict[str, dict] = json.loads(run.rollback_snapshot_json or "{}")
    restored = 0
    for sid, prev in snapshot.items():
        row = db.query(ShipmentOrder).filter(ShipmentOrder.id == sid).first()
        if row:
            row.current_route_json = prev["current_route_json"]
            row.status = prev["status"]
            restored += 1

    run.status = "rolled_back"
    run.decided_by = actor
    run.decided_at = datetime.now(timezone.utc)
    db.add(
        AuditEvent(
            run_id=run.id,
            event_type="rolled_back",
            actor=actor,
            detail=f"Rolled back {restored} shipment(s) to pre-run snapshot. {note or ''}".strip(),
        )
    )
    db.commit()
    return restored
