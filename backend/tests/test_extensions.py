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
