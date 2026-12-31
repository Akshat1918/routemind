"""Run-grounded multi-turn 'Ask RouteMind' Copilot powered by Gemini Interactions API."""

import time

from pydantic import BaseModel, Field

from app.agents.llm import structured_llm_call
from app.schemas import CopilotAskResponse, CopilotMessage, IncidentRunSchema


class _CopilotPayload(BaseModel):
    answer: str
    cited_shipments: list[str] = Field(default_factory=list)


def _deterministic_answer(run: IncidentRunSchema, question: str) -> tuple[str, list[str]]:
    q = question.lower()
    recs = run.recommendations
    cited = [r.shipment_id for r in recs[:4]]
    if not recs:
        return (
            f"Run {run.id} ({run.title}) blocked {', '.join(run.blocked_nodes)}, "
            f"but no active shipment routes were impacted.",
            [],
        )

    if any(w in q for w in ("co2", "carbon", "emission", "pollution", "green")):
        worst = max(recs, key=lambda r: r.co2e_delta_kg)
        return (
            f"Total Scope 3 CO₂e delta across {len(recs)} shipment(s) is {run.total_co2e_delta_kg:+,.0f} kg "
            f"(UK DEFRA/DESNZ 2024/2025 factors). Largest increase is {worst.shipment_id} "
            f"({worst.co2e_delta_kg:+,.0f} kg CO₂e) using {worst.selected_strategy.replace('_', ' ')}.",
            [worst.shipment_id],
        )

    if any(w in q for w in ("reject", "wait", "nothing", "risk", "fine", "penalty")):
        top = max(recs, key=lambda r: r.baseline_sla_penalty_usd)
        return (
            f"If you reject this plan and wait out the disruption, estimated SLA penalties total "
            f"${sum(r.baseline_sla_penalty_usd for r in recs):,.0f} (vs. ${run.total_sla_saved_usd:,.0f} avoided by RouteMind). "
            f"Highest individual exposure is {top.shipment_id} ({top.reference_name}) at "
            f"${top.baseline_sla_penalty_usd:,.0f} penalty.",
            [top.shipment_id],
        )

    if any(w in q for w in ("split", "why", "air", "rail", "ocean")):
        splits = [r for r in recs if r.selected_strategy == "split_shipment" and r.split_plan]
        if splits:
            s = splits[0]
            return (
                f"RouteMind split {s.shipment_id} because: {s.split_plan.rationale} "
                f"Arbiter verdict: {s.arbiter_verdict}",
                [s.shipment_id],
            )
        r0 = recs[0]
        return (
            f"For {r0.shipment_id} ({r0.origin_code}→{r0.dest_code}), RouteMind chose "
            f"{r0.selected_strategy.replace('_', ' ')}. {r0.arbiter_verdict}",
            [r0.shipment_id],
        )

    return (
        run.executive_summary
        or f"Run {run.id} impacted {len(recs)} shipment(s), saving ${run.total_sla_saved_usd:,.0f} in SLA penalties.",
        cited,
    )


async def answer_run_question(
    run: IncidentRunSchema,
    question: str,
    history: list[CopilotMessage],
    *,
    force_deterministic: bool = False,
) -> CopilotAskResponse:
    """Answer a follow-up question strictly grounded in the persisted run facts."""
    rec_lines = []
    for r in run.recommendations:
        extra = f" | split={r.split_plan.rationale}" if r.split_plan and r.selected_strategy == "split_shipment" else ""
        rec_lines.append(
            f"- {r.shipment_id} ({r.reference_name}, {r.origin_code}->{r.dest_code}): "
            f"strategy={r.selected_strategy}, freight=${r.recommended_cost_usd:,.0f}, "
            f"baseline_penalty=${r.baseline_sla_penalty_usd:,.0f}, sla_saved=${r.sla_saved_usd:,.0f}, "
            f"co2e_delta={r.co2e_delta_kg:+,.0f}kg, pass={r.all_constraints_passed}, verdict='{r.arbiter_verdict}'{extra}"
        )

    hist_text = "\n".join(f"{m.role.upper()}: {m.content}" for m in history[-6:])
    prompt = (
        "You are RouteMind Copilot, answering a supply chain operator's question strictly from the verified run facts below.\n"
        "Rules: Be concise (2-4 sentences). Use exact numbers from the facts. Do NOT invent carrier quotes, dates, or orders not listed.\n"
        f"Run ID: {run.id} | Title: {run.title} | Status: {run.status} | Blocked: {run.blocked_nodes}\n"
        f"Total impacted: {run.total_shipments_impacted} | Cargo VaR: ${(run.blast_radius.cargo_value_at_risk_usd if run.blast_radius else 0):,.0f} | "
        f"SLA saved: ${run.total_sla_saved_usd:,.0f} | Recommended freight: ${run.total_recommended_cost_usd:,.0f} | "
        f"CO2e delta: {run.total_co2e_delta_kg:+,.0f} kg | HITL reason: {run.hitl_reason or 'none'}\n"
        "Per-shipment facts:\n" + ("\n".join(rec_lines) or "- None impacted") + "\n"
        + (f"Conversation so far:\n{hist_text}\n" if hist_text else "")
        + f"Operator question: {question}\n"
        "List any shipment IDs you reference in cited_shipments."
    )

    start = time.perf_counter()
    parsed, mode, llm_lat, _ = await structured_llm_call(
        prompt, _CopilotPayload, force_deterministic=force_deterministic
    )
    if parsed and parsed.answer.strip():
        valid_ids = {r.shipment_id for r in run.recommendations}
        cited = [sid for sid in parsed.cited_shipments if sid in valid_ids]
        return CopilotAskResponse(
            run_id=run.id,
            answer=parsed.answer.strip(),
            mode=mode,
            latency_ms=llm_lat,
            cited_shipments=cited,
        )

    ans, cited = _deterministic_answer(run, question)
    return CopilotAskResponse(
        run_id=run.id,
        answer=ans,
        mode="deterministic_fallback",
        latency_ms=round((time.perf_counter() - start) * 1000, 1),
        cited_shipments=cited,
    )
