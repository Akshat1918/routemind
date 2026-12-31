"""Tests for Phase 5 isolated Eval Sandbox and Transparency/Disclosure endpoints."""

from fastapi.testclient import TestClient

from app.main import app


def test_eval_sandbox_computes_real_metrics_without_mutating_db():
    with TestClient(app) as client:
        before_shipments = client.get("/api/shipments").json()
        before_runs_count = len(client.get("/api/runs").json())

        eval_resp = client.post(
            "/api/eval/run",
            json={"priority": "balanced", "allow_split_shipments": True, "max_retries": 2},
        )
        assert eval_resp.status_code == 200
        body = eval_resp.json()

        assert body["isolated_sandbox"] is True
        assert body["scenarios_evaluated"] == 5
        assert body["shipments_evaluated"] >= 10
        assert body["total_sla_saved_usd"] >= 0
        assert 0.0 <= body["routemind_constraint_compliance_pct"] <= 100.0
        assert body["routemind_constraint_compliance_pct"] >= body["naive_constraint_compliance_pct"]
        assert body["total_latency_ms"] > 0

        # Prove strict sandbox isolation: SQLite shipments & runs are completely untouched!
        after_shipments = client.get("/api/shipments").json()
        after_runs_count = len(client.get("/api/runs").json())
        assert after_shipments == before_shipments
        assert after_runs_count == before_runs_count


def test_transparency_endpoint_documents_real_sources_and_disclosures():
    with TestClient(app) as client:
        resp = client.get("/api/eval/transparency")
        assert resp.status_code == 200
        body = resp.json()

        assert set(body["badge_legend"].keys()) == {"LIVE", "REF", "USER", "MODEL"}
        assert len(body["live_apis"]) == 6
        assert len(body["emission_factors"]) == 4
        assert len(body["parametric_assumptions"]) >= 4
        assert len(body["limitations"]) >= 2
        assert len(body["third_party_disclosures"]) >= 4
