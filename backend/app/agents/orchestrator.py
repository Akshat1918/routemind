"""Stateful 5-agent workflow orchestrator with real-time SSE event streaming and persistence."""

import asyncio
from datetime import datetime, timezone
import json
import time
import uuid

from sqlalchemy.orm import Session

from app.agents.arbiter import evaluate_with_arbiter
from app.agents.cartographer import run_cartographer
from app.agents.dispatcher import (
    apply_reroutes_atomically,
    build_audit_markdown,
    generate_executive_summary,
)
from app.agents.optimizer import compute_baseline_metrics, run_carrier_swarm_for_shipment
from app.agents.presets import PRESETS_BY_ID
from app.agents.sentinel import run_sentinel
from app.connectors.aggregator import get_live_hazards
from app.engine.graph import load_twin_state
from app.models import AgentTraceStep, AuditEvent, IncidentRun
from app.schemas import (
    AgentTraceStepSchema,
    AuditEventSchema,
    BlastRadiusResponse,
    CreateRunRequest,
    IncidentRunSchema,
    IncidentRunSummary,
    LiveHazardEvent,
    ParsedDisruption,
    RunPolicy,
    ShipmentRecommendation,
)


class _EventBus:
    """In-memory async pub/sub bus broadcasting SSE frames per run_id."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[asyncio.Queue]] = {}

    def subscribe(self, run_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._subscribers.setdefault(run_id, []).append(q)
        return q

    def unsubscribe(self, run_id: str, q: asyncio.Queue) -> None:
        subs = self._subscribers.get(run_id, [])
        if q in subs:
            subs.remove(q)
        if not subs and run_id in self._subscribers:
            del self._subscribers[run_id]

    def publish(self, run_id: str, event_type: str, data: dict) -> None:
        for q in list(self._subscribers.get(run_id, [])):
            q.put_nowait({"event": event_type, "data": data})


event_bus = _EventBus()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _trace_row_to_schema(row: AgentTraceStep) -> AgentTraceStepSchema:
    return AgentTraceStepSchema(
        id=row.id,
        run_id=row.run_id,
        step_index=row.step_index,
        agent_id=row.agent_id,
        agent_name=row.agent_name,
        parallel_group=row.parallel_group,
        attempt=row.attempt,
        status=row.status,  # type: ignore[arg-type]
        mode=row.mode,  # type: ignore[arg-type]
        tool_name=row.tool_name,
        tool_input=json.loads(row.tool_input_json) if row.tool_input_json else None,
        tool_output=json.loads(row.tool_output_json) if row.tool_output_json else None,
        summary=row.summary,
        reasoning=row.reasoning,
        latency_ms=row.latency_ms,
        created_at=row.created_at.isoformat(),
    )


def _audit_row_to_schema(row: AuditEvent) -> AuditEventSchema:
    return AuditEventSchema(
        id=row.id,
        run_id=row.run_id,
        event_type=row.event_type,
        actor=row.actor,
        detail=row.detail,
        created_at=row.created_at.isoformat(),
    )


def run_row_to_summary(row: IncidentRun) -> IncidentRunSummary:
    return IncidentRunSummary(
        id=row.id,
        title=row.title,
        source_type=row.source_type,  # type: ignore[arg-type]
        source_badge=row.source_badge,  # type: ignore[arg-type]
        severity=row.severity,  # type: ignore[arg-type]
        status=row.status,  # type: ignore[arg-type]
        execution_mode=row.execution_mode,
        retry_count=row.retry_count,
        total_shipments_impacted=row.total_shipments_impacted,
        total_baseline_cost_usd=row.total_baseline_cost_usd,
        total_recommended_cost_usd=row.total_recommended_cost_usd,
        total_sla_saved_usd=row.total_sla_saved_usd,
        total_co2e_delta_kg=row.total_co2e_delta_kg,
        created_at=row.created_at.isoformat(),
        completed_at=row.completed_at.isoformat() if row.completed_at else None,
    )


def load_run_schema(db: Session, run_id: str) -> IncidentRunSchema | None:
    row = db.query(IncidentRun).filter(IncidentRun.id == run_id).first()
    if not row:
        return None
    traces = db.query(AgentTraceStep).filter(AgentTraceStep.run_id == run_id).order_by(AgentTraceStep.step_index.asc()).all()
    audits = db.query(AuditEvent).filter(AuditEvent.run_id == run_id).order_by(AuditEvent.created_at.desc()).all()
    parsed = ParsedDisruption(**json.loads(row.parsed_disruption_json)) if row.parsed_disruption_json and row.parsed_disruption_json != "{}" else None
    blast = BlastRadiusResponse(**json.loads(row.blast_radius_json)) if row.blast_radius_json and row.blast_radius_json != "{}" else None
    recs = [ShipmentRecommendation(**r) for r in json.loads(row.recommendations_json or "[]")]
    return IncidentRunSchema(
        **run_row_to_summary(row).model_dump(),
        source_ref=row.source_ref,
        source_url=row.source_url,
        raw_input_text=row.raw_input_text,
        policy=RunPolicy(**json.loads(row.policy_json or "{}")),
        parsed_disruption=parsed,
        blocked_nodes=json.loads(row.blocked_nodes_json or "[]"),
        blocked_lanes=json.loads(row.blocked_lanes_json or "[]"),
        blast_radius=blast,
        recommendations=recs,
        hitl_reason=row.hitl_reason,
        executive_summary=row.executive_summary,
        audit_markdown=row.audit_markdown,
        decided_by=row.decided_by,
        decided_at=row.decided_at.isoformat() if row.decided_at else None,
        traces=[_trace_row_to_schema(t) for t in traces],
        audit_events=[_audit_row_to_schema(a) for a in audits],
    )


def _record_step(
    db: Session,
    run_id: str,
    step_idx: int,
    *,
    agent_id: str,
    agent_name: str,
    status: str,
    mode: str,
    summary: str,
    tool_name: str | None = None,
    tool_input: dict | None = None,
    tool_output: dict | None = None,
    reasoning: str | None = None,
    parallel_group: str | None = None,
    attempt: int = 1,
    latency_ms: float = 0.0,
) -> AgentTraceStepSchema:
    row = AgentTraceStep(
        run_id=run_id,
        step_index=step_idx,
        agent_id=agent_id,
        agent_name=agent_name,
        parallel_group=parallel_group,
        attempt=attempt,
        status=status,
        mode=mode,
        tool_name=tool_name,
        tool_input_json=json.dumps(tool_input) if tool_input is not None else None,
        tool_output_json=json.dumps(tool_output) if tool_output is not None else None,
        summary=summary,
        reasoning=reasoning,
        latency_ms=latency_ms,
        created_at=_utcnow(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    schema = _trace_row_to_schema(row)
    event_bus.publish(run_id, "trace_step", schema.model_dump())
    return schema


async def _resolve_live_event(db: Session, event_id: str | None) -> LiveHazardEvent | None:
    if not event_id:
        return None
    hazards = await get_live_hazards(db)
    return next((e for e in hazards.events if e.id == event_id), None)


async def execute_incident_run(db: Session, req: CreateRunRequest, *, run_id: str | None = None) -> IncidentRunSchema:
    """Execute the full 5-agent disruption & rerouting pipeline and persist all traces/audits."""
    rid = run_id or f"RUN-{uuid.uuid4().hex[:8].upper()}"
    policy = req.policy

    live_event = await _resolve_live_event(db, req.live_event_id) if req.source_type == "live_hazard" else None
    preset = PRESETS_BY_ID.get(req.preset_id or "") if req.source_type == "preset" else None

    if live_event:
        source_badge = "LIVE"
        source_ref = live_event.id
        source_url = live_event.source_url
        raw_text = f"{live_event.title}. {live_event.region or ''} {live_event.description or ''}".strip()
        initial_title = live_event.title
    elif preset:
        source_badge = "MODEL"
        source_ref = preset.id
        source_url = None
        raw_text = preset.description
        initial_title = preset.title
    else:
        source_badge = "USER"
        source_ref = None
        source_url = None
        raw_text = (req.text or req.title or "Custom disruption scenario").strip()
        initial_title = req.title or raw_text[:90]

    run = IncidentRun(
        id=rid,
        title=initial_title[:240],
        source_type=req.source_type,
        source_ref=source_ref,
        source_url=source_url,
        source_badge=source_badge,
        raw_input_text=raw_text,
        severity="high",
        status="running",
        execution_mode="deterministic_fallback",
        policy_json=policy.model_dump_json(),
        created_at=_utcnow(),
    )
    db.merge(run)
    db.add(AuditEvent(run_id=rid, event_type="run_created", actor="system", detail=f"Triggered from {req.source_type} ({source_badge})."))
    db.commit()
    run = db.query(IncidentRun).filter(IncidentRun.id == rid).first()
    assert run is not None

    nodes, lanes, deps, shipments = load_twin_state(db)
    step_idx = 0
    used_llm = False
    used_fallback = False

    # ------------------------------------------------------------------
    # AGENT 1: Sentinel (Triage & Event Parsing)
    # ------------------------------------------------------------------
    disruption, s_mode, s_lat, s_meta = await run_sentinel(
        raw_text=raw_text,
        nodes_by_code=nodes,
        preset_id=req.preset_id if req.source_type == "preset" else None,
        live_event=live_event,
        explicit_blocked_nodes=req.blocked_nodes,
        explicit_blocked_lanes=req.blocked_lanes,
        force_deterministic=policy.force_deterministic,
    )
    if s_mode == "llm":
        used_llm = True
    elif s_mode == "deterministic_fallback":
        used_fallback = True

    step_idx += 1
    _record_step(
        db,
        rid,
        step_idx,
        agent_id="sentinel",
        agent_name="Sentinel (Triage Agent)",
        status="completed",
        mode=s_mode,
        tool_name="parse_and_geolocate_disruption",
        tool_input={"source_type": req.source_type, "raw_text": raw_text[:280]},
        tool_output={
            "severity": disruption.severity,
            "category": disruption.category,
            "blocked_nodes": disruption.blocked_nodes,
            "blocked_lanes": disruption.blocked_lanes,
            "estimated_duration_days": disruption.estimated_duration_days,
            "confidence": disruption.confidence,
            **s_meta,
        },
        summary=f"Classified as {disruption.severity.upper()} {disruption.category.replace('_', ' ')} affecting {', '.join(disruption.blocked_nodes)} (~{disruption.estimated_duration_days}d).",
        reasoning=disruption.rationale,
        latency_ms=s_lat,
    )

    run.title = disruption.title[:240]
    run.severity = disruption.severity
    run.parsed_disruption_json = disruption.model_dump_json()
    run.blocked_nodes_json = json.dumps(disruption.blocked_nodes)
    run.blocked_lanes_json = json.dumps(disruption.blocked_lanes)
    db.commit()

    # ------------------------------------------------------------------
    # AGENT 2: Cartographer (Blast Radius & Multi-Tier BOM Traversal)
    # ------------------------------------------------------------------
    blast, c_lat = run_cartographer(
        disruption=disruption,
        nodes_by_code=nodes,
        lanes_by_id=lanes,
        dependencies=deps,
        shipments=shipments,
    )
    step_idx += 1
    _record_step(
        db,
        rid,
        step_idx,
        agent_id="cartographer",
        agent_name="Cartographer (Impact Agent)",
        status="completed",
        mode="deterministic_tool",
        tool_name="graph_blast_radius",
        tool_input={"blocked_nodes": disruption.blocked_nodes, "blocked_lanes": disruption.blocked_lanes},
        tool_output={
            "impacted_shipments": len(blast.impacted_shipments),
            "impacted_nodes": blast.impacted_node_codes,
            "cargo_value_at_risk_usd": blast.cargo_value_at_risk_usd,
            "daily_sla_exposure_usd": blast.daily_sla_exposure_usd,
            "daily_downtime_exposure_usd": blast.daily_downtime_exposure_usd,
        },
        summary=f"Found {len(blast.impacted_shipments)} impacted shipment(s), {len(blast.impacted_dependencies)} BOM link(s), and ${blast.cargo_value_at_risk_usd:,.0f} cargo Value-at-Risk.",
        reasoning=f"Traversed NetworkX supply graph and downstream BOM dependencies from {', '.join(disruption.blocked_nodes)}.",
        latency_ms=c_lat,
    )
    run.blast_radius_json = blast.model_dump_json()
    run.total_shipments_impacted = len(blast.impacted_shipments)
    db.commit()

    # ------------------------------------------------------------------
    # AGENTS 3 & 4: Parallel Carrier Swarm + Arbiter Critic (Retry Loop)
    # ------------------------------------------------------------------
    shipments_by_id = {s.id: s for s in shipments}
    diverted_load_ratio = min(0.35, 0.04 * len(blast.impacted_shipments))
    recommendations: list[ShipmentRecommendation] = []
    total_retries = 0
    hitl_reasons: list[str] = []

    for imp in blast.impacted_shipments:
        shp = shipments_by_id[imp.shipment_id]
        base_cost, base_days, base_sla_pen, base_co2 = compute_baseline_metrics(
            shp, nodes, lanes, disruption.estimated_duration_days
        )

        curr_min_rel = policy.min_reliability
        curr_budget = shp.budget_cap_usd
        allow_split = policy.allow_split_shipments
        relaxations: list[str] = []

        final_eval = None
        ranked_opts = []
        split_plan = None
        attempts_used = 0

        for attempt in range(1, policy.max_retries + 2):
            attempts_used = attempt
            ranked_opts, split_plan, worker_reports = await run_carrier_swarm_for_shipment(
                shipment=shp,
                nodes_by_code=nodes,
                lanes_by_id=lanes,
                blocked_nodes=disruption.blocked_nodes,
                blocked_lanes=disruption.blocked_lanes,
                priority=policy.priority,
                min_reliability=curr_min_rel,
                budget_cap_override=curr_budget,
                diverted_load_ratio=diverted_load_ratio,
                allow_split_shipments=allow_split,
                mode_rate_multipliers=policy.mode_rate_multipliers,
            )

            # Log parallel carrier sub-agent executions
            pgroup = f"swarm:{shp.id}:a{attempt}"
            for rep in worker_reports:
                step_idx += 1
                _record_step(
                    db,
                    rid,
                    step_idx,
                    agent_id=rep["agent_label"].lower().replace(" ", "_").replace("&", "and"),
                    agent_name=rep["agent_label"],
                    parallel_group=pgroup,
                    attempt=attempt,
                    status="completed",
                    mode="deterministic_tool",
                    tool_name="evaluate_modal_corridors",
                    tool_input={"shipment_id": shp.id, "modes": rep["modes"], "budget_cap_usd": round(curr_budget, 0), "min_reliability": round(curr_min_rel, 2)},
                    tool_output={"candidates_found": len(rep["options"]), "best_option": rep["options"][0].label if rep["options"] else None},
                    summary=f"[{shp.id}] {rep['agent_label']} returned {len(rep['options'])} corridor option(s).",
                    latency_ms=rep["latency_ms"],
                )

            arb_start = time.perf_counter()
            arb = evaluate_with_arbiter(
                shipment=shp,
                ranked_options=ranked_opts,
                split_plan=split_plan,
                attempt=attempt,
                max_retries=policy.max_retries,
                allow_split_shipments=allow_split,
            )
            arb_lat = round((time.perf_counter() - arb_start) * 1000, 1)
            final_eval = arb

            step_idx += 1
            _record_step(
                db,
                rid,
                step_idx,
                agent_id="arbiter",
                agent_name="Arbiter (Guardrail Critic)",
                attempt=attempt,
                status="completed" if arb.accepted else ("retried" if arb.feedback_for_retry else "rejected"),
                mode="deterministic_tool",
                tool_name="check_business_and_safety_guardrails",
                tool_input={"shipment_id": shp.id, "attempt": attempt, "requires_cold_chain": shp.requires_cold_chain, "is_hazmat": shp.is_hazmat},
                tool_output={"accepted": arb.accepted, "strategy": arb.strategy, "verdict": arb.verdict},
                summary=f"[{shp.id}] {arb.verdict}",
                reasoning=arb.feedback_for_retry,
                latency_ms=arb_lat,
            )

            if arb.accepted or not arb.feedback_for_retry:
                break

            total_retries += 1
            if attempt == 1:
                allow_split = True
                curr_min_rel = max(0.75, curr_min_rel - 0.05)
                relaxations.append("Enabled split-shipment + lowered reliability floor by 0.05")
            elif policy.allow_hitl_budget_override:
                curr_budget = round(shp.budget_cap_usd * 1.35, 2)
                relaxations.append("Proposed +35% emergency budget envelope (HITL approval required)")
            else:
                break

        assert final_eval is not None
        strategy = final_eval.strategy
        chosen_opt = final_eval.chosen_option
        chosen_split = final_eval.chosen_split

        if strategy == "split_shipment" and chosen_split:
            rec_cost = chosen_split.combined_freight_cost_usd
            rec_pen = chosen_split.combined_sla_penalty_usd
            rec_co2 = chosen_split.combined_co2e_kg
            all_passed = chosen_split.constraints.all_passed
        elif chosen_opt:
            rec_cost = chosen_opt.freight_cost_usd
            rec_pen = chosen_opt.sla_penalty_usd
            rec_co2 = chosen_opt.co2e_kg
            all_passed = chosen_opt.constraints.all_passed
        else:
            rec_cost = base_cost
            rec_pen = base_sla_pen
            rec_co2 = base_co2
            all_passed = False

        requires_hitl = (not all_passed) or bool(relaxations) or (rec_cost > policy.auto_approve_budget_usd) or (strategy == "hold_escalation")
        if requires_hitl:
            if strategy == "hold_escalation":
                hitl_reasons.append(f"{shp.id}: escalated (hard constraint or corridor gap)")
            elif relaxations:
                hitl_reasons.append(f"{shp.id}: required policy relaxation")
            elif rec_cost > policy.auto_approve_budget_usd:
                hitl_reasons.append(f"{shp.id}: freight ${rec_cost:,.0f} exceeds auto-approve cap ${policy.auto_approve_budget_usd:,.0f}")

        recommendations.append(
            ShipmentRecommendation(
                shipment_id=shp.id,
                reference_name=shp.reference_name,
                origin_code=shp.origin_code,
                dest_code=shp.dest_code,
                cargo_type=shp.cargo_type,
                priority=shp.priority,
                badge=shp.badge,
                previous_route=shp.current_route,
                baseline_cost_usd=base_cost,
                baseline_transit_days=base_days,
                baseline_sla_penalty_usd=base_sla_pen,
                baseline_co2e_kg=base_co2,
                selected_strategy=strategy,  # type: ignore[arg-type]
                selected_option=chosen_opt,
                alternative_options=ranked_opts[:4],
                split_plan=chosen_split,
                recommended_cost_usd=round(rec_cost, 2),
                recommended_sla_penalty_usd=round(rec_pen, 2),
                recommended_co2e_kg=round(rec_co2, 2),
                cost_delta_usd=round(rec_cost - base_cost, 2),
                sla_saved_usd=round(max(0.0, base_sla_pen - rec_pen), 2),
                co2e_delta_kg=round(rec_co2 - base_co2, 2),
                all_constraints_passed=all_passed,
                requires_hitl=requires_hitl,
                attempts_used=attempts_used,
                arbiter_verdict=final_eval.verdict,
                applied_relaxations=relaxations,
            )
        )

    # ------------------------------------------------------------------
    # AGENT 5: Dispatcher (HITL Policy Gate, Atomic Execution & Audit Packet)
    # ------------------------------------------------------------------
    needs_approval = bool(hitl_reasons) and bool(recommendations)
    hitl_reason_text = "; ".join(hitl_reasons[:4]) if needs_approval else None
    target_status = "awaiting_approval" if needs_approval else "executed"

    exec_summary, d_mode, d_lat = await generate_executive_summary(
        disruption=disruption,
        blast=blast,
        recommendations=recommendations,
        status=target_status,
        hitl_reason=hitl_reason_text,
        force_deterministic=policy.force_deterministic,
    )
    if d_mode == "llm":
        used_llm = True
    elif d_mode == "deterministic_fallback":
        used_fallback = True

    overall_mode = "hybrid" if (used_llm and used_fallback) else ("llm" if used_llm else "deterministic_fallback")

    audit_md = build_audit_markdown(
        run_id=rid,
        disruption=disruption,
        source_type=req.source_type,
        source_url=source_url,
        source_badge=source_badge,
        execution_mode=overall_mode,
        status=target_status,
        policy=policy,
        blast=blast,
        recommendations=recommendations,
        executive_summary=exec_summary,
        hitl_reason=hitl_reason_text,
    )

    run.execution_mode = overall_mode
    run.retry_count = total_retries
    run.recommendations_json = json.dumps([r.model_dump() for r in recommendations])
    run.total_baseline_cost_usd = round(sum(r.baseline_cost_usd for r in recommendations), 2)
    run.total_recommended_cost_usd = round(sum(r.recommended_cost_usd for r in recommendations), 2)
    run.total_sla_saved_usd = round(sum(r.sla_saved_usd for r in recommendations), 2)
    run.total_co2e_delta_kg = round(sum(r.co2e_delta_kg for r in recommendations), 2)
    run.hitl_reason = hitl_reason_text
    run.executive_summary = exec_summary
    run.audit_markdown = audit_md
    run.completed_at = _utcnow()
    db.commit()

    if needs_approval:
        run.status = "awaiting_approval"
        db.add(AuditEvent(run_id=rid, event_type="awaiting_approval", actor="dispatcher", detail=hitl_reason_text or "HITL gate triggered."))
        db.commit()
    else:
        apply_reroutes_atomically(db, run, recommendations, actor="dispatcher:auto", event_type="auto_executed", note="All reroutes cleared policy auto-approve cap.")

    step_idx += 1
    _record_step(
        db,
        rid,
        step_idx,
        agent_id="dispatcher",
        agent_name="Dispatcher (Execution & Audit)",
        status="completed",
        mode=d_mode,
        tool_name="apply_hitl_gate_and_commit",
        tool_input={"auto_approve_budget_usd": policy.auto_approve_budget_usd, "shipments": len(recommendations)},
        tool_output={"status": run.status, "total_sla_saved_usd": run.total_sla_saved_usd, "hitl_reason": hitl_reason_text},
        summary=f"Run finalized as '{run.status}' — avoided ${run.total_sla_saved_usd:,.0f} in SLA penalties.",
        reasoning=exec_summary,
        latency_ms=d_lat,
    )

    final_schema = load_run_schema(db, rid)
    assert final_schema is not None
    event_bus.publish(rid, "run_completed", final_schema.model_dump())
    return final_schema
