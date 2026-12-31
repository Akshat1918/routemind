<div align="center">

<a href="https://youtu.be/VJxFk48KvsA">
  <img src="docs/screenshots/hero_banner.jpg" alt="RouteMind — Autonomous 5-Agent Supply Chain AI Demo" width="100%" />
</a>

<h1>RouteMind</h1>

<p><strong>Spot global supply chain disruptions live — and let 5 AI agents reroute your cargo safely.</strong></p>

<p>
  <a href="https://routemind-n9wo.onrender.com"><img src="https://img.shields.io/badge/Live%20Demo-Open%20App-0f766e?style=for-the-badge" alt="Live Demo" /></a>
  <a href="https://youtu.be/VJxFk48KvsA"><img src="https://img.shields.io/badge/YouTube-Watch%202%3A43%20Demo-be123c?style=for-the-badge&logo=youtube&logoColor=white" alt="Watch Demo Video" /></a>
  <a href="https://github.com/Akshat1918/routemind/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Akshat1918/routemind/ci.yml?branch=main&style=for-the-badge&label=CI" alt="CI Status" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-b45309?style=for-the-badge" alt="MIT License" /></a>
</p>

<p>
  <a href="https://routemind-n9wo.onrender.com"><strong>Try Live Demo</strong></a> ·
  <a href="https://youtu.be/VJxFk48KvsA"><strong>Watch Video (2:43)</strong></a> ·
  <a href="https://routemind-n9wo.onrender.com/docs"><strong>API Docs</strong></a>
</p>

<sub>Built for the <strong>Zyrelyx Global AI Hackathon</strong> · Click <strong>Explore Instant Live Demo</strong> on launch (no sign-up needed). <em>Hosted on Render Free — allow ~30–45s if waking from idle.</em></sub>

</div>

---

## What is RouteMind?

When a canal closes, a storm hits a port, or dockworkers strike, logistics teams lose hours scrambling across spreadsheets while late-delivery fines pile up.

**RouteMind** replaces that chaos with an open, glass-box command center that:
1. **Monitors real live risks** from NASA, USGS, UN (GDACS), Open-Meteo Marine & Weather, and maritime RSS news across **50 global hubs & 35 live ports**.
2. **Runs 5 specialized AI agents** in real time to find impacted orders, quote Ocean/Air/Rail alternatives in parallel, and enforce strict budget, SLA, cold-chain, hazmat & CO₂e rules.
3. **Keeps humans in control** with approval gates, live Gemini Q&A, Slack/Discord webhooks, downloadable audit reports, and **1-click rollback**.

> **Zero fake data:** Every number in RouteMind carries a badge (`LIVE`, `REF`, `USER`, or `MODEL`) so you always know what came from a real public API vs. a reference factor or parametric model.

---

## Watch the Demo (`2:43`)

▶️ **[Watch RouteMind Live Walkthrough on YouTube → https://youtu.be/VJxFk48KvsA](https://youtu.be/VJxFk48KvsA)**

- `0:00` Brand Landing & 1-Click Live Demo (Dark Mode + Custom Logo)
- `0:08` Overview Dashboard & Cargo Exposure Treemap
- `0:21` Live Alerts & Slide-Over Incident Risk Drawer
- `0:36` Dual Maps: 3D Globe, Esri Satellite & Terrain
- `1:05` Suez Canal Blockage — Live 5-Agent SSE + Gemini Run
- `1:36` Decisions, Route Timelines, Gemini Copilot & Rollback
- `2:09` Isolated Eval Benchmarks (`78.9%` vs. `15.8%`)

---

## Screenshots (Dark Mode)

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/desktop_login.png" alt="Login & Instant Live Demo" /><br/>
      <sub><strong>Login / Sign Up & 1-Click Demo</strong> — Salted <code>scrypt</code> auth + instant guest entry</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/desktop_overview.png" alt="Overview Dashboard" /><br/>
      <sub><strong>Executive Overview</strong> — Live KPIs, Severity Bar, Threat Queue & Cargo Treemap</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/desktop_globe_agents.png" alt="3D Globe & Live 5-Agent Trace" /><br/>
      <sub><strong>3D Globe + 5-Agent SSE Waterfall</strong> — Suez Canal Blockage live run</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/desktop_satellite.png" alt="Esri Satellite Map" /><br/>
      <sub><strong>Satellite / Terrain / Ocean Maps</strong> — Keyless Esri & OpenTopoMap (zero watermarks)</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/desktop_alerts_drawer.png" alt="Live Alerts & Risk Drawer" /><br/>
      <sub><strong>Alerts & Slide-Over Drawer</strong> — 1–20 Risk Scores + nearby exposed hubs</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/desktop_decisions_copilot.png" alt="Decisions & Gemini Copilot" /><br/>
      <sub><strong>Decisions + Gemini Copilot</strong> — Cost chart, timelines & grounded live Q&A</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/desktop_compare.png" alt="Port-to-Port Route Compare" /><br/>
      <sub><strong>Compare Routes</strong> — Side-by-side cost & UK DEFRA Scope 3 CO₂e charts</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/desktop_bom.png" alt="BOM Bottleneck Graph" /><br/>
      <sub><strong>Multi-Tier BOM Graph</strong> — Supplier → Hub → Factory domino & $/day risk</sub>
    </td>
  </tr>
  <tr>
    <td colspan="2" align="center">
      <img src="docs/screenshots/desktop_benchmarks.png" alt="Eval Sandbox Benchmarks" width="75%" /><br/>
      <sub><strong>Isolated Eval Sandbox</strong> — 78.9% vs. 15.8% compliance · $435,900 SLA penalties avoided</sub>
    </td>
  </tr>
</table>

> **Mobile Friendly:** Includes a fixed native-app-style bottom navigation bar (`Home · Map · Alerts · Decide · More`), bottom-sheet drawers, and overflow-safe responsive cards designed for phone screens *(plus both Dark & Light mode toggle)*.

---

## How the 5 AI Agents Work

```text
Live Feeds (NASA / USGS / GDACS / Open-Meteo / RSS) · Presets · Custom Text
                                  │
                                  ▼
  1. Sentinel (Triage)       — Parses disruption & geo-maps affected hub(s)
                                  │
                                  ▼
  2. Cartographer (Impact)   — NetworkX blast radius + BOM Value-at-Risk
                                  │
           ┌──────────────────────┼──────────────────────┐
           ▼                      ▼                      ▼   (Parallel via asyncio.gather)
      3a. Ocean              3b. Air Freight       3c. Rail & Intermodal
           └──────────────────────┼──────────────────────┘
                                  ▼
  4. Arbiter (Critic)        — Budget, SLA, cold-chain, hazmat, capacity & CO₂e
        │ PASS                    │ FAIL (up to 2 retries / split shipments;
        ▼                         └────► never relaxes cold-chain or hazmat!)
  5. Dispatcher (Exec/Audit) — HITL approval gate, rollback snapshot & .md report
```

---

## Measured Results (Live Eval Sandbox)

Run anytime via **More ▾ → Benchmarks** (`POST /api/eval/run`, strictly read-only — never touches your orders):

| Metric | Do-Nothing (Wait) | Naive Shortest-Path | **RouteMind** |
|---|---:|---:|---:|
| **Total Cost (5 scenarios / 19 evaluations)** | `$675,080` | `$4,027,971` | **`$413,141`** |
| **Constraint Compliance** | — | `15.8%` | **`78.9%`** |
| **SLA Penalties Avoided** | `$0` | — | **`$435,900` (`100%`)** |
| **Avg. Scenario Runtime** | — | — | **`23 ms`** *(local)* |

---

## Key Features at a Glance

- **Dual Keyless Maps:** 60 FPS WebGL-free **3D Orthographic Globe** (`d3-geo`) + **Leaflet** slippy map (**Satellite**, **Hybrid**, **Terrain**, **Ocean Bathymetry**, **Street**, **Dark Ops**) with hub search, fullscreen, wave-risk rings, and the official **Data{Meet} Maps composite India boundary (CC BY 4.0)**.
- **Real Emissions Math:** Scope 3 CO₂e from **UK DEFRA/DESNZ 2024/2025** (`ocean: 16.12`, `rail: 27.79`, `road: 102.6`, `air w/ RF: 899.39 g CO₂e/tonne-km`).
- **Your Own Data:** Upload real shipments via **CSV / JSON** (tagged `USER`, guarded at `2 MB / 500 rows`), add orders manually, or hit **Reset Demo** to restore the 12 starter `MODEL` orders without deleting uploads.
- **Security & Reliability:** Salted `scrypt` auth, HMAC bearer tokens, per-IP rate limiting, SSRF-guarded HTTPS webhooks (blocking private/loopback/IPv4-mapped IPv6 IPs), `truststore` OS TLS validation, **29/29 passing `pytest` tests**, and GitHub Actions CI.

---

## Quick Start

### Option 1 — Run Locally (Python 3.12 + Node 20+)

```bash
# Terminal 1: Backend (http://127.0.0.1:8000)
cd backend
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
cp .env.example .env   # optional: add GEMINI_API_KEY for live Gemini reasoning
.venv/bin/python -m uvicorn app.main:app --reload --port 8000

# Terminal 2: Frontend (http://localhost:5173)
cd frontend
npm install
npm run dev
```

### Option 2 — Single-Container Docker

```bash
docker compose up --build
# Open http://localhost:8000
```

### Option 3 — Deploy on Render

`render.yaml` is included for 1-click Blueprint deployment (`Docker`, Free tier, `/api/health`). Set `GEMINI_API_KEY` (optional) in the Render dashboard.

### Run Tests & Build

```bash
cd backend && .venv/bin/python -m pytest -v   # 29 tests
cd frontend && npm run build
```

---

## Third-Party & Public Data Disclosures

- **AI Models & SDK:** Google Gemini (`gemini-3.5-flash-lite`) via `google-genai` Interactions API (explicit `deterministic_fallback` when unconfigured or unreachable). Demo video narration generated with Google Gemini TTS (`gemini-3.8-flash-tts`, voice `Orus`).
- **Live Public APIs (keyless):** NASA EONET v3, USGS Earthquake Hazards GeoJSON, GDACS (UN/EC) RSS, Open-Meteo Weather & Marine APIs, gCaptain RSS, FreightWaves RSS.
- **Reference Data & Map Tiles:** UN/LOCODE & IATA coordinates; **UK DEFRA/DESNZ 2024/2025** Scope 3 GHG conversion factors; Natural Earth (`world-atlas`); **Data{Meet} Maps `india-composite.geojson` (CC BY 4.0)**; Esri ArcGIS REST basemaps & OpenTopoMap (`CC-BY-SA`).
- **Libraries:** FastAPI, Uvicorn, Pydantic v2, pydantic-settings, SQLAlchemy, NetworkX, `httpx`, `truststore`, `google-genai`, `python-multipart`, `pytest`, React, Vite, Tailwind CSS, Leaflet, `d3-geo`, `topojson-client`, `world-atlas`, Recharts, `lucide-react`.
- **License:** [MIT License](LICENSE).
