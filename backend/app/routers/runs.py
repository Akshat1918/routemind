"""5-agent disruption runs, real-time SSE trace streaming, HITL approvals, rollbacks & audit export API."""

import asyncio
from collections import defaultdict, deque
from datetime import datetime, timezone
import ipaddress
import json
import socket
import time
from urllib.parse import urlparse
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.agents.copilot import answer_run_question
from app.agents.dispatcher import apply_reroutes_atomically, rollback_run_atomically
from app.agents.orchestrator import event_bus, execute_incident_run, load_run_schema, run_row_to_summary
from app.agents.presets import DISRUPTION_PRESETS
from app.connectors.base import build_http_client
from app.database import SessionLocal, get_db
from app.models import AuditEvent, IncidentRun
from app.schemas import (
    AuditEventSchema,
    CopilotAskRequest,
    CopilotAskResponse,
    CreateRunRequest,
    DisruptionPreset,
    HumanDecisionRequest,
    IncidentRunSchema,
    IncidentRunSummary,
    RunPolicy,
    ShipmentRecommendation,
    WebhookDispatchRequest,
    WebhookDispatchResponse,
)

router = APIRouter(prefix="/api/runs", tags=["agent-runs"])


class _SlidingWindowRateLimiter:
    """Lightweight per-IP sliding-window limiter protecting live LLM/agent routes."""

    def __init__(self, max_requests: int, window_seconds: float) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, request: Request) -> None:
        client_ip = (request.client.host if request.client else "unknown") or "unknown"
        now = time.monotonic()
        bucket = self._hits[client_ip]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded ({self.max_requests} requests per {int(self.window_seconds)}s). Please wait and retry.",
            )
        bucket.append(now)


_run_limiter = _SlidingWindowRateLimiter(max_requests=20, window_seconds=60.0)
_copilot_limiter = _SlidingWindowRateLimiter(max_requests=30, window_seconds=60.0)


def _run_in_background(run_id: str, req: CreateRunRequest) -> None:
    async def _runner():
        with SessionLocal() as bg_db:
            try:
                await execute_incident_run(bg_db, req, run_id=run_id)
            except Exception as exc:
                row = bg_db.query(IncidentRun).filter(IncidentRun.id == run_id).first()
                if row:
                    row.status = "failed"
                    row.executive_summary = f"Run failed safely due to an internal error: {type(exc).__name__}: {exc}"
                    row.completed_at = datetime.now(timezone.utc)
                    bg_db.add(
                        AuditEvent(
                            run_id=run_id,
                            event_type="run_failed",
                            actor="orchestrator",
                            detail=f"{type(exc).__name__}: {exc}",
                        )
                    )
                    bg_db.commit()
                    schema = load_run_schema(bg_db, run_id)
                    if schema:
                        event_bus.publish(run_id, "run_completed", schema.model_dump())

    asyncio.run(_runner())


@router.get("/presets", response_model=list[DisruptionPreset])
def list_disruption_presets() -> list[DisruptionPreset]:
    """Return 1-click realistic stress-test disruption presets."""
    return list(DISRUPTION_PRESETS)


@router.get("/audit/log", response_model=list[AuditEventSchema])
def list_global_audit_log(limit: int = Query(default=60, ge=1, le=200), db: Session = Depends(get_db)) -> list[AuditEventSchema]:
    """Return immutable audit log entries across all runs."""
    rows = db.query(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(limit).all()
    return [
        AuditEventSchema(
            id=r.id,
            run_id=r.run_id,
            event_type=r.event_type,
            actor=r.actor,
            detail=r.detail,
            created_at=r.created_at.isoformat(),
        )
        for r in rows
    ]


@router.get("", response_model=list[IncidentRunSummary])
def list_runs(limit: int = Query(default=30, ge=1, le=100), db: Session = Depends(get_db)) -> list[IncidentRunSummary]:
    rows = db.query(IncidentRun).order_by(IncidentRun.created_at.desc()).limit(limit).all()
    return [run_row_to_summary(r) for r in rows]


@router.post("", response_model=IncidentRunSchema)
async def create_run(
    req: CreateRunRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    async_mode: bool = Query(default=False, description="If true, starts run asynchronously for live SSE streaming."),
    db: Session = Depends(get_db),
) -> IncidentRunSchema:
    """Trigger the 5-agent disruption & rerouting orchestrator."""
    _run_limiter.check(request)
    if not async_mode:
        return await execute_incident_run(db, req)

    run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
    placeholder = IncidentRun(
        id=run_id,
        title=(req.title or req.preset_id or req.text or "Disruption Investigation")[:240],
        source_type=req.source_type,
        source_ref=req.preset_id or req.live_event_id,
        source_badge="LIVE" if req.source_type == "live_hazard" else ("MODEL" if req.source_type == "preset" else "USER"),
        raw_input_text=(req.text or req.preset_id or req.live_event_id or "")[:1000],
        severity="high",
        status="running",
        execution_mode="deterministic_fallback",
        policy_json=req.policy.model_dump_json(),
        created_at=datetime.now(timezone.utc),
    )
    db.add(placeholder)
    db.commit()
    background_tasks.add_task(_run_in_background, run_id, req)
    schema = load_run_schema(db, run_id)
    assert schema is not None
    return schema


@router.post("/from-live-hazard/{event_id:path}", response_model=IncidentRunSchema)
async def create_run_from_live_hazard(
    event_id: str,
    policy: RunPolicy | None = None,
    db: Session = Depends(get_db),
) -> IncidentRunSchema:
    """Launch a 5-agent investigation directly from a real live NASA/USGS/GDACS hazard."""
    req = CreateRunRequest(
        source_type="live_hazard",
        live_event_id=event_id,
        policy=policy or RunPolicy(),
    )
    return await execute_incident_run(db, req)


@router.get("/{run_id}", response_model=IncidentRunSchema)
def get_run(run_id: str, db: Session = Depends(get_db)) -> IncidentRunSchema:
    schema = load_run_schema(db, run_id)
    if not schema:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return schema


@router.get("/{run_id}/stream")
async def stream_run_events(run_id: str, db: Session = Depends(get_db)) -> StreamingResponse:
    """Real-time Server-Sent Events (SSE) stream of agent trace steps and run completion."""
    existing = load_run_schema(db, run_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

    async def event_generator():
        # Replay any already persisted trace steps first so late subscribers never miss steps
        seen_idx: set[int] = set()
        for step in existing.traces:
            seen_idx.add(step.step_index)
            yield f"event: trace_step\ndata: {json.dumps(step.model_dump())}\n\n"

        if existing.status != "running":
            yield f"event: run_completed\ndata: {json.dumps(existing.model_dump())}\n\n"
            return

        queue = event_bus.subscribe(run_id)
        try:
            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                ev = msg["event"]
                data = msg["data"]
                if ev == "trace_step" and data.get("step_index") in seen_idx:
                    continue
                if ev == "trace_step":
                    seen_idx.add(data.get("step_index"))
                yield f"event: {ev}\ndata: {json.dumps(data)}\n\n"
                if ev == "run_completed":
                    break
        finally:
            event_bus.unsubscribe(run_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/{run_id}/approve", response_model=IncidentRunSchema)
def approve_run(run_id: str, decision: HumanDecisionRequest, db: Session = Depends(get_db)) -> IncidentRunSchema:
    """Approve an awaiting_approval run and atomically apply reroutes with a rollback snapshot."""
    run = db.query(IncidentRun).filter(IncidentRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    if run.status != "awaiting_approval":
        raise HTTPException(status_code=400, detail=f"Run status is '{run.status}'; only 'awaiting_approval' runs can be approved.")
    recs = [ShipmentRecommendation(**r) for r in json.loads(run.recommendations_json or "[]")]
    apply_reroutes_atomically(db, run, recs, actor=decision.actor, event_type="human_approved", note=decision.note)
    schema = load_run_schema(db, run_id)
    assert schema is not None
    return schema


@router.post("/{run_id}/reject", response_model=IncidentRunSchema)
def reject_run(run_id: str, decision: HumanDecisionRequest, db: Session = Depends(get_db)) -> IncidentRunSchema:
    """Reject a proposed reroute plan without mutating shipment routes."""
    run = db.query(IncidentRun).filter(IncidentRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    if run.status != "awaiting_approval":
        raise HTTPException(status_code=400, detail=f"Run status is '{run.status}'; only 'awaiting_approval' runs can be rejected.")
    run.status = "rejected"
    run.decided_by = decision.actor
    run.decided_at = datetime.now(timezone.utc)
    db.add(AuditEvent(run_id=run_id, event_type="human_rejected", actor=decision.actor, detail=decision.note or "Operator rejected reroute plan."))
    db.commit()
    schema = load_run_schema(db, run_id)
    assert schema is not None
    return schema


@router.post("/{run_id}/rollback", response_model=IncidentRunSchema)
def rollback_run(run_id: str, decision: HumanDecisionRequest, db: Session = Depends(get_db)) -> IncidentRunSchema:
    """Atomically roll back all shipment route/status mutations applied by this run."""
    run = db.query(IncidentRun).filter(IncidentRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    if run.status != "executed":
        raise HTTPException(status_code=400, detail=f"Run status is '{run.status}'; only 'executed' runs can be rolled back.")
    rollback_run_atomically(db, run, actor=decision.actor, note=decision.note)
    schema = load_run_schema(db, run_id)
    assert schema is not None
    return schema


@router.get("/{run_id}/audit", response_class=PlainTextResponse)
def export_run_audit_markdown(run_id: str, db: Session = Depends(get_db)) -> PlainTextResponse:
    """Download Markdown executive audit packet for a run."""
    run = db.query(IncidentRun).filter(IncidentRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return PlainTextResponse(
        content=run.audit_markdown or f"# RouteMind Audit Packet — {run_id}\n\nNo report available.",
        media_type="text/markdown",
        headers={"Content-Disposition": f"attachment; filename=routemind_{run_id}_audit.md"},
    )


def _build_webhook_payload(schema: IncidentRunSchema, fmt: str = "generic") -> dict:
    summary = (
        f"[RouteMind · {schema.status.upper()}] {schema.title} | "
        f"Blocked: {', '.join(schema.blocked_nodes)} | "
        f"{schema.total_shipments_impacted} order(s) | "
        f"SLA saved: ${schema.total_sla_saved_usd:,.0f} | "
        f"Freight: ${schema.total_recommended_cost_usd:,.0f}"
    )
    if fmt == "slack":
        return {"text": summary, "blocks": [{"type": "section", "text": {"type": "mrkdwn", "text": f"*{schema.title}*\nRun `{schema.id}` · Status: `{schema.status}`\n• Blocked: `{', '.join(schema.blocked_nodes)}`\n• Orders: *{schema.total_shipments_impacted}* · SLA saved: *${schema.total_sla_saved_usd:,.0f}*\n{schema.executive_summary or ''}"}}]}
    if fmt == "discord":
        return {"content": f"**{summary}**\n{schema.executive_summary or ''}"}
    return {
        "event": f"routemind.run.{schema.status}",
        "run_id": schema.id,
        "title": schema.title,
        "severity": schema.severity,
        "status": schema.status,
        "source_badge": schema.source_badge,
        "blocked_nodes": schema.blocked_nodes,
        "impacted_shipments": schema.total_shipments_impacted,
        "sla_saved_usd": schema.total_sla_saved_usd,
        "recommended_cost_usd": schema.total_recommended_cost_usd,
        "co2e_delta_kg": schema.total_co2e_delta_kg,
        "hitl_reason": schema.hitl_reason,
        "summary": schema.executive_summary,
    }


def _validate_public_https_url(raw_url: str) -> str:
    parsed = urlparse(raw_url.strip())
    if parsed.scheme != "https" or not parsed.hostname:
        raise HTTPException(status_code=400, detail="Webhook URL must use https:// with a valid public hostname.")
    host = parsed.hostname.lower()
    if host in {"localhost", "metadata.google.internal"}:
        raise HTTPException(status_code=400, detail="Internal/localhost webhook targets are blocked for security.")
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            raw_ip = ipaddress.ip_address(info[4][0])
            ip = raw_ip.ipv4_mapped if isinstance(raw_ip, ipaddress.IPv6Address) and raw_ip.ipv4_mapped else raw_ip
            if not ip.is_global or ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                raise HTTPException(status_code=400, detail=f"Private/non-public webhook IP ({raw_ip}) is blocked.")
    except socket.gaierror as exc:
        raise HTTPException(status_code=400, detail=f"Could not resolve webhook host '{host}': {exc}") from exc
    return raw_url.strip()


@router.post("/{run_id}/ask", response_model=CopilotAskResponse)
async def ask_run_copilot(run_id: str, req: CopilotAskRequest, request: Request, db: Session = Depends(get_db)) -> CopilotAskResponse:
    """Multi-turn Q&A Copilot strictly grounded in the persisted run facts."""
    _copilot_limiter.check(request)
    schema = load_run_schema(db, run_id)
    if not schema:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return await answer_run_question(schema, req.question, req.history, force_deterministic=req.force_deterministic)


@router.get("/{run_id}/webhook-preview")
def preview_run_webhook(
    run_id: str,
    format: str = Query(default="generic", pattern="^(generic|slack|discord)$"),
    db: Session = Depends(get_db),
) -> dict:
    """Preview the structured outbound alert payload (generic, Slack, or Discord)."""
    schema = load_run_schema(db, run_id)
    if not schema:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return _build_webhook_payload(schema, fmt=format)


@router.post("/{run_id}/webhook", response_model=WebhookDispatchResponse)
async def dispatch_run_webhook(
    run_id: str,
    req: WebhookDispatchRequest,
    db: Session = Depends(get_db),
) -> WebhookDispatchResponse:
    """Send an outbound HTTPS webhook alert (SSRF-guarded) to Slack, Discord, or a generic endpoint."""
    schema = load_run_schema(db, run_id)
    if not schema:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    target_url = _validate_public_https_url(req.webhook_url)
    payload = _build_webhook_payload(schema, fmt=req.format)

    start = time.perf_counter()
    try:
        async with build_http_client(timeout_seconds=8.0) as client:
            resp = await client.post(target_url, json=payload)
        latency = round((time.perf_counter() - start) * 1000, 1)
        ok = 200 <= resp.status_code < 300
        db.add(AuditEvent(run_id=run_id, event_type="webhook_sent", actor="operator", detail=f"Dispatched {req.format} webhook -> HTTP {resp.status_code}"))
        db.commit()
        return WebhookDispatchResponse(
            run_id=run_id,
            sent=ok,
            http_status=resp.status_code,
            latency_ms=latency,
            format=req.format,
            detail=f"Remote endpoint responded HTTP {resp.status_code}.",
            payload=payload,
        )
    except Exception as exc:
        latency = round((time.perf_counter() - start) * 1000, 1)
        return WebhookDispatchResponse(
            run_id=run_id,
            sent=False,
            http_status=None,
            latency_ms=latency,
            format=req.format,
            detail=f"Webhook dispatch failed: {exc}",
            payload=payload,
        )
