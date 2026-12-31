"""Digital twin network, multi-modal routing, blast-radius, and real CSV/JSON shipment upload API."""

import csv
import io
import json
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.data.seed_network import reset_starter_shipments
from app.database import get_db
from app.engine.graph import (
    compute_blast_radius,
    evaluate_routes,
    load_twin_state,
    shipment_to_schema,
)
from app.engine.pricing import EMISSION_FACTORS_REF
from app.models import ShipmentOrder
from app.schemas import (
    BlastRadiusRequest,
    BlastRadiusResponse,
    EmissionFactorRef,
    NetworkSnapshotResponse,
    RouteQueryRequest,
    RouteQueryResponse,
    ShipmentCreateRequest,
    ShipmentOrderSchema,
    ShipmentUploadResponse,
)

network_router = APIRouter(prefix="/api/network", tags=["digital-twin"])
shipments_router = APIRouter(prefix="/api/shipments", tags=["shipments"])

_ALLOWED_CARGO = {"standard", "pharma_cold_chain", "semiconductors", "hazmat", "automotive"}
_ALLOWED_PRIORITY = {"low", "normal", "high", "critical"}

CSV_TEMPLATE = """id,reference_name,origin_code,dest_code,cargo_type,weight_tonnes,cargo_value_usd,sla_max_hours,sla_penalty_per_day_usd,budget_cap_usd,co2_cap_kg,requires_cold_chain,is_hazmat,priority,notes
ORD-2001,Real Medical Device Batch,SUP-IND,FRA,pharma_cold_chain,6.5,450000,480,15000,75000,90000,true,false,critical,Temperature sensitive cargo
ORD-2002,Real Auto Components,CNSHA,DEHAM,automotive,25,380000,840,6000,45000,50000,false,false,high,Uploaded order
"""


def _parse_bool(val: object) -> bool:
    if isinstance(val, bool):
        return val
    return str(val or "").strip().lower() in {"1", "true", "yes", "y"}


def _auto_assign_route(db: Session, origin_code: str, dest_code: str, weight: float, sla_h: float, penalty: float, budget: float, co2_cap: float | None, cold: bool, hazmat: bool) -> list[str]:
    nodes, lanes, _, _ = load_twin_state(db)
    res = evaluate_routes(
        nodes,
        lanes,
        origin_code=origin_code,
        dest_code=dest_code,
        weight_tonnes=weight,
        sla_max_hours=sla_h,
        sla_penalty_per_day_usd=penalty,
        budget_cap_usd=budget,
        co2_cap_kg=co2_cap,
        requires_cold_chain=cold,
        is_hazmat=hazmat,
        priority="balanced",
        k_paths=3,
    )
    if res.recommended_option:
        return res.recommended_option.lane_ids
    return []


@network_router.get("", response_model=NetworkSnapshotResponse)
def get_network_snapshot(db: Session = Depends(get_db)) -> NetworkSnapshotResponse:
    """Return full multi-tier digital twin (verified hubs, lanes, BOM deps, shipments, emission refs)."""
    nodes, lanes, deps, shipments = load_twin_state(db)
    node_list = list(nodes.values())
    lane_list = list(lanes.values())
    return NetworkSnapshotResponse(
        nodes=node_list,
        lanes=lane_list,
        dependencies=deps,
        shipments=shipments,
        emission_factors=list(EMISSION_FACTORS_REF.values()),
        summary={
            "nodes": len(node_list),
            "lanes": len(lane_list),
            "dependencies": len(deps),
            "shipments": len(shipments),
            "user_shipments": sum(1 for s in shipments if s.badge == "USER"),
            "sample_shipments": sum(1 for s in shipments if s.badge == "MODEL"),
        },
    )


@network_router.post("/reset-demo")
def reset_demo_data(db: Session = Depends(get_db)) -> dict[str, int | str]:
    """Restore starter MODEL sample shipments to their original routes without removing USER uploads."""
    counts = reset_starter_shipments(db)
    return {"status": "ok", **counts}


@network_router.get("/emission-factors", response_model=list[EmissionFactorRef])
def get_emission_factors() -> list[EmissionFactorRef]:
    """Return official published UK DEFRA/DESNZ 2024/2025 Scope 3 freight conversion factors."""
    return list(EMISSION_FACTORS_REF.values())


@network_router.post("/routes/evaluate", response_model=RouteQueryResponse)
def evaluate_candidate_routes(req: RouteQueryRequest, db: Session = Depends(get_db)) -> RouteQueryResponse:
    """Evaluate k-shortest multi-modal paths, guardrails, surge pricing, and split-shipment plans."""
    nodes, lanes, _, shipments = load_twin_state(db)

    origin = req.origin_code
    dest = req.dest_code
    weight = req.weight_tonnes
    sla_h = req.sla_max_hours
    sla_pen = req.sla_penalty_per_day_usd
    budget = req.budget_cap_usd
    co2_cap = req.co2_cap_kg
    cold = req.requires_cold_chain
    hazmat = req.is_hazmat

    if req.shipment_id:
        match = next((s for s in shipments if s.id == req.shipment_id), None)
        if not match:
            raise HTTPException(status_code=404, detail=f"Shipment '{req.shipment_id}' not found.")
        origin = origin or match.origin_code
        dest = dest or match.dest_code
        weight = match.weight_tonnes
        sla_h = match.sla_max_hours
        sla_pen = match.sla_penalty_per_day_usd
        budget = match.budget_cap_usd
        co2_cap = match.co2_cap_kg
        cold = match.requires_cold_chain
        hazmat = match.is_hazmat

    if not origin or not dest:
        raise HTTPException(status_code=400, detail="Provide either shipment_id or both origin_code and dest_code.")
    if origin not in nodes:
        raise HTTPException(status_code=400, detail=f"Unknown origin node '{origin}'.")
    if dest not in nodes:
        raise HTTPException(status_code=400, detail=f"Unknown destination node '{dest}'.")
    if origin == dest:
        raise HTTPException(status_code=400, detail="Origin and destination must differ.")

    return evaluate_routes(
        nodes,
        lanes,
        origin_code=origin,
        dest_code=dest,
        weight_tonnes=weight,
        sla_max_hours=sla_h,
        sla_penalty_per_day_usd=sla_pen,
        budget_cap_usd=budget,
        co2_cap_kg=co2_cap,
        requires_cold_chain=cold,
        is_hazmat=hazmat,
        min_reliability=req.min_reliability,
        blocked_nodes=req.blocked_nodes,
        blocked_lanes=req.blocked_lanes,
        allowed_modes=req.allowed_modes,
        priority=req.priority,
        diverted_load_ratio=req.diverted_load_ratio,
        mode_rate_multipliers=req.mode_rate_multipliers,
        k_paths=req.k_paths,
    )


@network_router.post("/blast-radius", response_model=BlastRadiusResponse)
def evaluate_blast_radius(req: BlastRadiusRequest, db: Session = Depends(get_db)) -> BlastRadiusResponse:
    """Compute affected shipments, downstream BOM dependencies, and daily financial exposure."""
    nodes, lanes, deps, shipments = load_twin_state(db)
    return compute_blast_radius(
        nodes,
        lanes,
        deps,
        shipments,
        blocked_nodes=req.blocked_nodes,
        blocked_lanes=req.blocked_lanes,
    )


@shipments_router.get("", response_model=list[ShipmentOrderSchema])
def list_shipments(
    badge: str | None = Query(default=None, description="Optional filter: USER or MODEL"),
    db: Session = Depends(get_db),
) -> list[ShipmentOrderSchema]:
    query = db.query(ShipmentOrder)
    if badge:
        query = query.filter(ShipmentOrder.badge == badge.upper())
    return [shipment_to_schema(r) for r in query.order_by(ShipmentOrder.created_at.desc()).all()]


@shipments_router.get("/template.csv", response_class=PlainTextResponse)
def download_shipment_csv_template() -> PlainTextResponse:
    return PlainTextResponse(
        content=CSV_TEMPLATE,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=routemind_shipments_template.csv"},
    )


@shipments_router.post("", response_model=ShipmentOrderSchema, status_code=201)
def create_shipment(req: ShipmentCreateRequest, db: Session = Depends(get_db)) -> ShipmentOrderSchema:
    nodes, _, _, _ = load_twin_state(db)
    if req.origin_code not in nodes or req.dest_code not in nodes:
        raise HTTPException(status_code=400, detail="Origin or destination code is not in the verified node registry.")
    if req.origin_code == req.dest_code:
        raise HTTPException(status_code=400, detail="Origin and destination must differ.")

    sid = (req.id or f"USR-{uuid.uuid4().hex[:6].upper()}").strip()
    if db.query(ShipmentOrder).filter(ShipmentOrder.id == sid).first():
        raise HTTPException(status_code=409, detail=f"Shipment ID '{sid}' already exists.")

    route_ids = _auto_assign_route(
        db,
        req.origin_code,
        req.dest_code,
        req.weight_tonnes,
        req.sla_max_hours,
        req.sla_penalty_per_day_usd,
        req.budget_cap_usd,
        req.co2_cap_kg,
        req.requires_cold_chain,
        req.is_hazmat,
    )

    row = ShipmentOrder(
        id=sid,
        reference_name=req.reference_name,
        origin_code=req.origin_code,
        dest_code=req.dest_code,
        current_route_json=json.dumps(route_ids),
        cargo_type=req.cargo_type,
        weight_tonnes=req.weight_tonnes,
        cargo_value_usd=req.cargo_value_usd,
        sla_max_hours=req.sla_max_hours,
        sla_penalty_per_day_usd=req.sla_penalty_per_day_usd,
        budget_cap_usd=req.budget_cap_usd,
        co2_cap_kg=req.co2_cap_kg,
        requires_cold_chain=req.requires_cold_chain,
        is_hazmat=req.is_hazmat,
        priority=req.priority,
        status="in_transit",
        badge="USER",
        notes=req.notes,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return shipment_to_schema(row)


_MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB
_MAX_UPLOAD_ROWS = 500


@shipments_router.post("/upload", response_model=ShipmentUploadResponse)
async def upload_shipments(file: UploadFile = File(...), db: Session = Depends(get_db)) -> ShipmentUploadResponse:
    """Upload real user shipments via CSV or JSON; validates every row and tags imported records USER."""
    raw_bytes = await file.read(_MAX_UPLOAD_BYTES + 1)
    if len(raw_bytes) > _MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds the 2 MB limit.")
    text = raw_bytes.decode("utf-8-sig", errors="replace").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    filename = (file.filename or "").lower()
    rows: list[dict[str, object]] = []
    if filename.endswith(".json") or text.startswith("[") or text.startswith("{"):
        try:
            parsed = json.loads(text)
            rows = parsed if isinstance(parsed, list) else [parsed]
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid JSON: {exc}") from exc
    else:
        reader = csv.DictReader(io.StringIO(text))
        rows = [dict(r) for r in reader]

    if len(rows) > _MAX_UPLOAD_ROWS:
        raise HTTPException(status_code=400, detail=f"Too many rows ({len(rows)}); max is {_MAX_UPLOAD_ROWS} shipments per upload.")

    nodes, _, _, _ = load_twin_state(db)
    imported_ids: list[str] = []
    errors: list[str] = []

    for idx, item in enumerate(rows, start=1):
        try:
            ref_name = str(item.get("reference_name") or "").strip()
            origin = str(item.get("origin_code") or "").strip().upper()
            dest = str(item.get("dest_code") or "").strip().upper()
            if not ref_name or origin not in nodes or dest not in nodes or origin == dest:
                raise ValueError(f"Invalid reference_name/origin/dest ({origin} -> {dest}).")

            cargo_type = str(item.get("cargo_type") or "standard").strip().lower()
            if cargo_type not in _ALLOWED_CARGO:
                raise ValueError(f"Unsupported cargo_type '{cargo_type}'.")

            priority = str(item.get("priority") or "normal").strip().lower()
            if priority not in _ALLOWED_PRIORITY:
                priority = "normal"

            weight = float(item["weight_tonnes"])
            value = float(item.get("cargo_value_usd") or 0.0)
            sla_h = float(item["sla_max_hours"])
            sla_pen = float(item.get("sla_penalty_per_day_usd") or 0.0)
            budget = float(item["budget_cap_usd"])
            co2_raw = item.get("co2_cap_kg")
            co2_cap = float(co2_raw) if co2_raw not in (None, "") else None
            if weight <= 0 or sla_h <= 0 or budget <= 0:
                raise ValueError("weight_tonnes, sla_max_hours, and budget_cap_usd must be > 0.")

            cold = _parse_bool(item.get("requires_cold_chain"))
            hazmat = _parse_bool(item.get("is_hazmat"))
            sid = str(item.get("id") or f"USR-{uuid.uuid4().hex[:6].upper()}").strip()

            route_ids = _auto_assign_route(db, origin, dest, weight, sla_h, sla_pen, budget, co2_cap, cold, hazmat)

            db.merge(
                ShipmentOrder(
                    id=sid,
                    reference_name=ref_name[:200],
                    origin_code=origin,
                    dest_code=dest,
                    current_route_json=json.dumps(route_ids),
                    cargo_type=cargo_type,
                    weight_tonnes=weight,
                    cargo_value_usd=value,
                    sla_max_hours=sla_h,
                    sla_penalty_per_day_usd=sla_pen,
                    budget_cap_usd=budget,
                    co2_cap_kg=co2_cap,
                    requires_cold_chain=cold,
                    is_hazmat=hazmat,
                    priority=priority,
                    status="in_transit",
                    badge="USER",
                    notes=str(item.get("notes") or "") or None,
                )
            )
            imported_ids.append(sid)
        except Exception as exc:
            errors.append(f"Row {idx}: {exc}")

    db.commit()
    return ShipmentUploadResponse(
        imported_count=len(imported_ids),
        rejected_count=len(errors),
        imported_ids=imported_ids,
        errors=errors,
        badge="USER",
    )


@shipments_router.delete("/{shipment_id}")
def delete_shipment(shipment_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    row = db.query(ShipmentOrder).filter(ShipmentOrder.id == shipment_id).first()
    if not row:
        raise HTTPException(status_code=404, detail=f"Shipment '{shipment_id}' not found.")
    db.delete(row)
    db.commit()
    return {"deleted": shipment_id}
