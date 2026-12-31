"""Unit and API tests for Phase 2 digital twin, NetworkX routing, DEFRA emissions, guardrails, and CSV/JSON uploads."""

import io
import json

from fastapi.testclient import TestClient

from app.data.seed_network import haversine_km, seed_digital_twin
from app.database import SessionLocal, init_db
from app.engine.constraints import evaluate_constraints
from app.engine.graph import compute_blast_radius, evaluate_routes, load_twin_state
from app.engine.pricing import EMISSION_FACTORS_REF, compute_co2e_kg, compute_surge_multiplier
from app.main import app


def _load_seeded_state():
    init_db()
    with SessionLocal() as db:
        seed_digital_twin(db)
        return load_twin_state(db)


def test_defra_emission_factors_and_math():
    assert EMISSION_FACTORS_REF["ocean"].g_co2e_per_tonne_km == 16.12
    assert EMISSION_FACTORS_REF["rail"].g_co2e_per_tonne_km == 27.79
    assert EMISSION_FACTORS_REF["air"].g_co2e_per_tonne_km == 899.39
    assert EMISSION_FACTORS_REF["air"].includes_radiative_forcing is True

    # 10 tonnes * 1000 km * 0.01612 kg/t-km = 161.2 kg CO2e
    assert compute_co2e_kg("ocean", 10.0, 1000.0) == 161.2
    # Air cargo emits > 55x more CO2e per tonne-km than ocean
    assert compute_co2e_kg("air", 10.0, 1000.0) > 50 * compute_co2e_kg("ocean", 10.0, 1000.0)


def test_haversine_sanity():
    # Shanghai (121.47, 31.23) to Singapore (103.82, 1.26) is ~3,800 km straight-line
    d = haversine_km(121.4737, 31.2304, 103.8220, 1.2644)
    assert 3700 < d < 3900


def test_surge_multiplier_escalates_above_70_pct():
    assert compute_surge_multiplier(60.0) == 1.0
    assert compute_surge_multiplier(80.0) > 1.0
    assert compute_surge_multiplier(95.0) > compute_surge_multiplier(80.0)
    assert compute_surge_multiplier(65.0, diverted_load_ratio=0.25) > 1.2


def test_mode_rate_multipliers_scale_costs_accurately():
    nodes, lanes, _, _ = _load_seeded_state()
    base = evaluate_routes(
        nodes,
        lanes,
        origin_code="CNSHA",
        dest_code="NLRTM",
        weight_tonnes=20.0,
        sla_max_hours=1100.0,
        sla_penalty_per_day_usd=5000.0,
        budget_cap_usd=200000.0,
        allowed_modes=["ocean"],
        priority="cheapest",
    )
    doubled = evaluate_routes(
        nodes,
        lanes,
        origin_code="CNSHA",
        dest_code="NLRTM",
        weight_tonnes=20.0,
        sla_max_hours=1100.0,
        sla_penalty_per_day_usd=5000.0,
        budget_cap_usd=200000.0,
        allowed_modes=["ocean"],
        priority="cheapest",
        mode_rate_multipliers={"ocean": 2.0},
    )
    ratio = doubled.recommended_option.freight_cost_usd / base.recommended_option.freight_cost_usd
    assert abs(ratio - 2.0) < 0.01


def test_suez_blockage_reroutes_around_cape_or_air_rail():
    nodes, lanes, deps, shipments = _load_seeded_state()
    assert len(nodes) >= 29
    assert len(lanes) >= 60

    # Normal ocean route CNSHA -> NLRTM goes through EGPSD (Suez)
    normal = evaluate_routes(
        nodes,
        lanes,
        origin_code="CNSHA",
        dest_code="NLRTM",
        weight_tonnes=20.0,
        sla_max_hours=1100.0,
        sla_penalty_per_day_usd=5000.0,
        budget_cap_usd=80000.0,
        allowed_modes=["ocean"],
        priority="cheapest",
    )
    assert normal.total_options >= 1
    assert "EGPSD" in normal.recommended_option.node_path

    # Block Suez (EGPSD) -> ocean route must divert via ZADUR (Cape of Good Hope) and be longer!
    blocked = evaluate_routes(
        nodes,
        lanes,
        origin_code="CNSHA",
        dest_code="NLRTM",
        weight_tonnes=20.0,
        sla_max_hours=1500.0,
        sla_penalty_per_day_usd=5000.0,
        budget_cap_usd=80000.0,
        blocked_nodes=["EGPSD"],
        allowed_modes=["ocean"],
        priority="cheapest",
    )
    assert blocked.total_options >= 1
    assert "EGPSD" not in blocked.recommended_option.node_path
    assert "ZADUR" in blocked.recommended_option.node_path
    assert blocked.recommended_option.total_distance_km > normal.recommended_option.total_distance_km


def test_hazmat_constraint_blocks_restricted_air_lane():
    nodes, lanes, _, _ = _load_seeded_state()
    restricted_air = lanes["AIR-HKG-FRA"]  # hazmat=False
    assert restricted_air.supports_hazmat is False

    res = evaluate_constraints(
        lanes=[restricted_air],
        nodes_by_code=nodes,
        weight_tonnes=5.0,
        freight_cost_usd=20000.0,
        total_transit_hours=20.0,
        co2e_kg=40000.0,
        min_reliability=0.95,
        budget_cap_usd=50000.0,
        sla_max_hours=48.0,
        co2_cap_kg=100000.0,
        requires_cold_chain=False,
        is_hazmat=True,
        min_reliability_threshold=0.80,
    )
    assert res.all_passed is False
    assert any("hazmat_clearance" in v for v in res.violations)


def test_multi_modal_split_shipment_plan_generated():
    nodes, lanes, _, _ = _load_seeded_state()
    res = evaluate_routes(
        nodes,
        lanes,
        origin_code="SUP-TWN",
        dest_code="FAC-DEU",
        weight_tonnes=14.0,
        sla_max_hours=600.0,
        sla_penalty_per_day_usd=18000.0,
        budget_cap_usd=120000.0,
        blocked_nodes=["EGPSD"],
        priority="balanced",
        k_paths=6,
    )
    assert res.total_options >= 2
    assert res.split_plan is not None
    assert res.split_plan.urgent_weight_tonnes + res.split_plan.bulk_weight_tonnes == 14.0


def test_blast_radius_captures_suez_shipments_and_downstream_factory():
    nodes, lanes, deps, shipments = _load_seeded_state()
    blast = compute_blast_radius(
        nodes,
        lanes,
        deps,
        shipments,
        blocked_nodes=["EGPSD"],
        blocked_lanes=[],
    )
    assert len(blast.impacted_shipments) >= 4
    assert "NLRTM" in blast.impacted_node_codes
    assert "FAC-DEU" in blast.impacted_node_codes
    assert blast.cargo_value_at_risk_usd > 1_000_000
    assert blast.daily_downtime_exposure_usd > 0


def test_network_and_shipment_upload_api_endpoints():
    with TestClient(app) as client:
        snap = client.get("/api/network")
        assert snap.status_code == 200
        body = snap.json()
        assert body["summary"]["nodes"] >= 29
        assert body["summary"]["lanes"] >= 60
        assert len(body["emission_factors"]) == 4

        eval_resp = client.post(
            "/api/network/routes/evaluate",
            json={"shipment_id": "SHP-1001", "blocked_nodes": ["EGPSD"], "priority": "balanced"},
        )
        assert eval_resp.status_code == 200
        assert eval_resp.json()["total_options"] >= 2

        blast_resp = client.post("/api/network/blast-radius", json={"blocked_nodes": ["EGPSD"]})
        assert blast_resp.status_code == 200
        assert blast_resp.json()["total_daily_exposure_usd"] > 0

        # Upload real CSV (1 valid row + 1 invalid row)
        csv_content = (
            "id,reference_name,origin_code,dest_code,cargo_type,weight_tonnes,cargo_value_usd,"
            "sla_max_hours,sla_penalty_per_day_usd,budget_cap_usd,co2_cap_kg,requires_cold_chain,is_hazmat,priority\n"
            "TEST-CSV-1,Verified Test Order,CNSHA,NLRTM,standard,10,250000,900,4000,30000,25000,false,false,high\n"
            "TEST-CSV-BAD,Broken Node Order,INVALID,NLRTM,standard,10,1000,500,0,10000,,false,false,normal\n"
        )
        up = client.post(
            "/api/shipments/upload",
            files={"file": ("orders.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
        )
        assert up.status_code == 200
        up_json = up.json()
        assert up_json["imported_count"] == 1
        assert up_json["rejected_count"] == 1
        assert up_json["badge"] == "USER"

        # Upload JSON
        json_content = json.dumps([
            {
                "id": "TEST-JSON-1",
                "reference_name": "JSON Verified Order",
                "origin_code": "SUP-IND",
                "dest_code": "FRA",
                "cargo_type": "pharma_cold_chain",
                "weight_tonnes": 4.0,
                "cargo_value_usd": 300000,
                "sla_max_hours": 360,
                "sla_penalty_per_day_usd": 10000,
                "budget_cap_usd": 60000,
                "requires_cold_chain": True,
                "is_hazmat": False,
                "priority": "critical",
            }
        ])
        up_j = client.post(
            "/api/shipments/upload",
            files={"file": ("orders.json", io.BytesIO(json_content.encode("utf-8")), "application/json")},
        )
        assert up_j.status_code == 200
        assert up_j.json()["imported_count"] == 1

        # Clean up uploaded test shipments
        assert client.delete("/api/shipments/TEST-CSV-1").status_code == 200
        assert client.delete("/api/shipments/TEST-JSON-1").status_code == 200

        tmpl = client.get("/api/shipments/template.csv")
        assert tmpl.status_code == 200
        assert "reference_name" in tmpl.text
