"""Unit and integration tests for Phase 3 5-agent orchestrator, SSE stream, HITL approval, and rollback."""

from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.schemas import LiveHazardEvent, LiveHazardsResponse, Provenance


def test_presets_endpoint():
    with TestClient(app) as client:
        resp = client.get("/api/runs/presets")
        assert resp.status_code == 200
        presets = resp.json()
        assert len(presets) >= 5
        assert any(p["id"] == "suez_blockage" for p in presets)


def test_suez_preset_full_5_agent_pipeline_hitl_approve_and_rollback():
    with TestClient(app) as client:
        # Low auto-approve cap guarantees HITL approval gate triggers so we can test approve + rollback
        create = client.post(
            "/api/runs",
            json={
                "source_type": "preset",
                "preset_id": "suez_blockage",
                "policy": {
                    "priority": "balanced",
                    "auto_approve_budget_usd": 10000.0,
                    "allow_split_shipments": True,
                    "max_retries": 2,
                    "force_deterministic": True,
                },
            },
        )
        assert create.status_code == 200
        run = create.json()
        run_id = run["id"]

        assert run["status"] == "awaiting_approval"
        assert run["total_shipments_impacted"] >= 4
        assert run["total_sla_saved_usd"] > 0
        assert run["execution_mode"] == "deterministic_fallback"
        assert len(run["recommendations"]) >= 4

        # Verify all 5 agents appear in trace steps (including parallel swarm group!)
        agent_ids = {t["agent_id"] for t in run["traces"]}
        assert "sentinel" in agent_ids
        assert "cartographer" in agent_ids
        assert "arbiter" in agent_ids
        assert "dispatcher" in agent_ids
        assert any(t["parallel_group"] and t["parallel_group"].startswith("swarm:") for t in run["traces"])

        # Verify SSE stream replays completed trace cleanly
        sse = client.get(f"/api/runs/{run_id}/stream")
        assert sse.status_code == 200
        assert "event: trace_step" in sse.text
        assert "event: run_completed" in sse.text

        # Export Markdown audit packet
        audit_md = client.get(f"/api/runs/{run_id}/audit")
        assert audit_md.status_code == 200
        assert "RouteMind Audit Packet" in audit_md.text
        assert "UK DEFRA/DESNZ" in audit_md.text

        # Capture SHP-1001 original route before approval
        before_shipments = {s["id"]: s for s in client.get("/api/shipments").json()}
        orig_route = before_shipments["SHP-1001"]["current_route"]

        # Approve via HITL gate -> executes atomically
        approved = client.post(
            f"/api/runs/{run_id}/approve",
            json={"actor": "ops-lead", "note": "Approved for immediate Cape/rail diversion"},
        )
        assert approved.status_code == 200
        assert approved.json()["status"] == "executed"

        after_shipments = {s["id"]: s for s in client.get("/api/shipments").json()}
        assert after_shipments["SHP-1001"]["status"] in {"rerouted", "held"}

        # Rollback restores exact pre-run route & status!
        rolled = client.post(
            f"/api/runs/{run_id}/rollback",
            json={"actor": "ops-lead", "note": "Canal reopened"},
        )
        assert rolled.status_code == 200
        assert rolled.json()["status"] == "rolled_back"

        restored_shipments = {s["id"]: s for s in client.get("/api/shipments").json()}
        assert restored_shipments["SHP-1001"]["current_route"] == orig_route
        assert restored_shipments["SHP-1001"]["status"] == "in_transit"

        # Global audit log records create -> awaiting -> approved -> rolled_back
        logs = client.get("/api/runs/audit/log").json()
        run_events = [l["event_type"] for l in logs if l["run_id"] == run_id]
        assert "human_approved" in run_events
        assert "rolled_back" in run_events


def test_custom_text_disruption_triggers_sentinel_keyword_parser():
    with TestClient(app) as client:
        resp = client.post(
            "/api/runs",
            json={
                "source_type": "custom_text",
                "text": "Port worker strike closes Rotterdam for 5 days and stalls EU automotive deliveries",
                "policy": {"auto_approve_budget_usd": 500000.0, "force_deterministic": True},
            },
        )
        assert resp.status_code == 200
        run = resp.json()
        assert "NLRTM" in run["blocked_nodes"]
        assert run["parsed_disruption"]["category"] == "labor_strike"
        assert run["parsed_disruption"]["estimated_duration_days"] == 5

        # Roll back immediately if auto-executed so starter DB stays clean
        if run["status"] == "executed":
            assert client.post(f"/api/runs/{run['id']}/rollback", json={"actor": "pytest"}).status_code == 200


def test_run_from_live_hazard_maps_coordinates_to_nearest_hub():
    fake_event = LiveHazardEvent(
        id="nasa_eonet:TEST_TYPHOON",
        external_id="TEST_TYPHOON",
        source_id="nasa_eonet",
        source_name="NASA EONET v3",
        badge="LIVE",
        title="Super Typhoon Near Singapore Strait",
        category="severe_storm",
        severity="critical",
        latitude=1.6,
        longitude=104.2,
        magnitude=120,
        magnitude_unit="kts",
        source_url="https://eonet.gsfc.nasa.gov/api/v3/events/TEST_TYPHOON",
        fetched_at="2026-12-28T12:00:00+00:00",
    )
    mock_resp = LiveHazardsResponse(
        total_events=1,
        counts_by_source={"nasa_eonet": 1},
        counts_by_severity={"critical": 1, "high": 0, "medium": 0, "low": 0},
        sources=[
            Provenance(
                source_id="nasa_eonet",
                source_name="NASA EONET v3",
                badge="LIVE",
                source_url="https://eonet.gsfc.nasa.gov/api/v3/events/geojson",
                fetched_at="2026-12-28T12:00:00+00:00",
                status="ok",
                http_status=200,
                record_count=1,
            )
        ],
        events=[fake_event],
        generated_at="2026-12-28T12:00:00+00:00",
    )

    with patch("app.agents.orchestrator.get_live_hazards", new=AsyncMock(return_value=mock_resp)):
        with TestClient(app) as client:
            resp = client.post(
                "/api/runs/from-live-hazard/nasa_eonet:TEST_TYPHOON",
                json={"auto_approve_budget_usd": 1000.0, "force_deterministic": True},
            )
            assert resp.status_code == 200
            run = resp.json()
            assert run["source_badge"] == "LIVE"
            assert run["source_url"] == fake_event.source_url
            assert "SGSIN" in run["blocked_nodes"]
