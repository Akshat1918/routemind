"""Tests for Maritime News RSS parser, multi-turn Copilot Q&A, and SSRF-guarded Webhooks."""

from fastapi.testclient import TestClient

from app.connectors.maritime_news import parse_rss_items
from app.main import app


SAMPLE_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>gCaptain</title>
    <item>
      <title>Port Strike Halts Container Operations in Europe</title>
      <link>https://gcaptain.com/sample-strike/</link>
      <description>&lt;p&gt;Major delay and reroute expected across shipping lanes.&lt;/p&gt;</description>
      <pubDate>Mon, 28 Dec 2026 12:00:00 GMT</pubDate>
    </item>
    <item>
      <title>New LNG Tugboat Delivered to Fleet</title>
      <link>https://gcaptain.com/sample-tug/</link>
      <description>Routine vessel commissioning ceremony.</description>
      <pubDate>Mon, 28 Dec 2026 09:00:00 GMT</pubDate>
    </item>
  </channel>
</rss>
"""


def test_parse_maritime_rss_flags_disruption_signals():
    items = parse_rss_items(SAMPLE_RSS, "gcaptain_rss", "gCaptain")
    assert len(items) == 2
    assert items[0].disruption_signal is True
    assert "strike" in items[0].matched_keywords
    assert "<p>" not in (items[0].summary or "")
    assert items[1].disruption_signal is False


def test_copilot_ask_and_webhook_preview_and_ssrf_guard():
    with TestClient(app) as client:
        # Create a clean deterministic run to test Copilot + Webhook
        created = client.post(
            "/api/runs",
            json={
                "source_type": "preset",
                "preset_id": "suez_blockage",
                "policy": {"auto_approve_budget_usd": 1000.0, "force_deterministic": True},
            },
        )
        assert created.status_code == 200
        run_id = created.json()["id"]

        # Multi-turn Copilot Q&A
        ans = client.post(
            f"/api/runs/{run_id}/ask",
            json={
                "question": "What is the CO2e tradeoff?",
                "history": [{"role": "user", "content": "Give me a quick overview"}],
                "force_deterministic": True,
            },
        )
        assert ans.status_code == 200
        assert "CO₂e" in ans.json()["answer"] or "CO2" in ans.json()["answer"]
        assert ans.json()["mode"] == "deterministic_fallback"

        # Webhook previews for all 3 formats
        for fmt in ("generic", "slack", "discord"):
            prev = client.get(f"/api/runs/{run_id}/webhook-preview?format={fmt}")
            assert prev.status_code == 200
            assert isinstance(prev.json(), dict)

        # SSRF guard blocks non-HTTPS and localhost/private targets
        bad_http = client.post(f"/api/runs/{run_id}/webhook", json={"webhook_url": "http://example.com/hook", "format": "generic"})
        assert bad_http.status_code == 400
        bad_local = client.post(f"/api/runs/{run_id}/webhook", json={"webhook_url": "https://localhost/hook", "format": "generic"})
        assert bad_local.status_code == 400
        bad_ip = client.post(f"/api/runs/{run_id}/webhook", json={"webhook_url": "https://127.0.0.1/hook", "format": "generic"})
        assert bad_ip.status_code == 400
        bad_ipv6_mapped = client.post(
            f"/api/runs/{run_id}/webhook",
            json={"webhook_url": "https://[::ffff:127.0.0.1]/hook", "format": "generic"},
        )
        assert bad_ipv6_mapped.status_code == 400


def test_sentinel_maps_newly_added_hub_aliases():
    import asyncio
    from app.agents.sentinel import run_sentinel
    from app.database import SessionLocal
    from app.engine.graph import load_twin_state

    with SessionLocal() as db:
        nodes, _, _, _ = load_twin_state(db)

    for text, expected_code in (
        ("Port strike closes New York for 5 days", "USNYC"),
        ("Typhoon hits Ho Chi Minh City terminal", "VNSGN"),
        ("Jeddah closed due to severe storm", "SAJED"),
        ("Power outage halts Sydney port", "AUSYD"),
    ):
        parsed, _, _, _ = asyncio.run(
            run_sentinel(raw_text=text, nodes_by_code=nodes, force_deterministic=True)
        )
        assert expected_code in parsed.blocked_nodes


def test_upload_limits_and_reset_demo_preserves_user_orders():
    import io

    with TestClient(app) as client:
        # Reject >2 MB upload
        huge = io.BytesIO(b"a" * (2 * 1024 * 1024 + 10))
        r_big = client.post("/api/shipments/upload", files={"file": ("big.csv", huge, "text/csv")})
        assert r_big.status_code == 413

        # Reject >500 rows upload
        header = "reference_name,origin_code,dest_code,weight_tonnes,sla_max_hours,budget_cap_usd\n"
        body = header + ("Test,CNSHA,NLRTM,5,500,30000\n" * 501)
        r_rows = client.post(
            "/api/shipments/upload",
            files={"file": ("many.csv", io.BytesIO(body.encode()), "text/csv")},
        )
        assert r_rows.status_code == 400

        # Add a temporary USER order, reset demo MODEL orders, verify USER survives
        created = client.post(
            "/api/shipments",
            json={
                "reference_name": "Temp User Verification Order",
                "origin_code": "CNSHA",
                "dest_code": "USNYC",
                "cargo_type": "standard",
                "weight_tonnes": 10,
                "cargo_value_usd": 120000,
                "sla_max_hours": 700,
                "sla_penalty_per_day_usd": 5000,
                "budget_cap_usd": 45000,
            },
        )
        assert created.status_code == 201
        user_id = created.json()["id"]

        rst = client.post("/api/network/reset-demo")
        assert rst.status_code == 200
        assert rst.json()["restored_model_shipments"] == 12

        remaining_ids = {s["id"] for s in client.get("/api/shipments").json()}
        assert user_id in remaining_ids

        # Cleanup temp USER order
        assert client.delete(f"/api/shipments/{user_id}").status_code == 200
