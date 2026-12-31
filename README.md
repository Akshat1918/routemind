# RouteMind — Autonomous Supply Chain Disruption & Rerouting Platform

[![CI](https://github.com/Akshat1918/routemind/actions/workflows/ci.yml/badge.svg)](https://github.com/Akshat1918/routemind/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-0f766e.svg)](LICENSE)

Built for the **Zyrelyx Global AI Hackathon** (Submission Deadline: Dec 31, 2026 @ 8:45 PM IST).

**RouteMind** monitors **real live global hazards, marine weather, and maritime news**, maps blast radius across a multi-tier global supply graph (**50 verified hubs**, **35 live-monitored ports**, **216 directed multi-modal lanes**, **11 BOM dependencies**), orchestrates a **5-agent AI team** with parallel carrier quoting and a Critic/retry loop, enforces hard business & safety guardrails (budget, SLA, cold-chain, hazmat, capacity, reliability, Scope 3 CO₂e), and executes or escalates reroutes with **Human-in-the-Loop (HITL) control, atomic rollback snapshots, webhook alerting, and exportable audit packets**.

---

## Key Highlights

- **6 Real Live Public Feeds (Zero Mock Feeds):** Ingests live data from **NASA EONET v3**, **USGS Earthquakes**, **GDACS (UN/EC) RSS**, **Open-Meteo Weather & Marine** across **35 verified UN/LOCODE global ports**, and **gCaptain + FreightWaves maritime news RSS** with clickable verification URLs, HTTP statuses, and latency telemetry.
- **60 FPS 3D Globe + Google-Maps-Style Satellite & Terrain Map:** Switch instantly between the HiDPI `<canvas>` orthographic **3D Globe** (`d3-geo` + `world-atlas` + **official Data{Meet} Maps composite India boundary**, CC BY 4.0) and a **keyless Leaflet slippy map** offering **Satellite** (Esri World Imagery), **Hybrid** (Imagery + Esri Boundaries), **Street** (Esri World Street Map), **Ocean** (Esri Ocean Bathymetry), **Terrain/Topo** (OpenTopoMap), and **Dark Ops** (Esri Dark Gray Canvas) layers — zero API key required, with hub search, vertical mode-layer rail, fullscreen, scale bar, and live lat/lon readout.
- **Real Auth + 1-Click Instant Demo:** Backend-backed Sign Up / Sign In (`POST /api/auth/signup`, `POST /api/auth/login`, salted `scrypt` password hashing + HMAC-SHA256 bearer tokens) plus a prominent **Explore Instant Live Demo** guest mode (`POST /api/auth/demo`).
- **Best-in-Class Blended Command UI (Light, Dark & Mobile App Dock):** Combines a calm greeting & impact strip, **Cargo Exposure Treemap** heatmap, segmented live severity bar, **1–20 Incident Risk Score** table with a slide-over **affected-hubs drawer**, **vertical multimodal route timeline** in Decisions, **Top Bottleneck (SPOF)** BOM callout, warm botanical Light / Carbon Dark themes, and a fixed **mobile bottom tab bar** for phone-sized screens.
- **Real Multi-Agent Orchestration:** `Sentinel` → `Cartographer` → parallel **Ocean / Air / Rail & Intermodal Carrier Swarm** (`asyncio.gather`) → `Arbiter` Guardrail Critic (max 2 retry loops + split-shipment recovery) → `Dispatcher` (HITL approval gate, rollback snapshots, Markdown audit packet).
- **Live SSE Streaming Trace Waterfall:** Every agent step streams in real time over Server-Sent Events (`text/event-stream`), showing parallel groups, latency, retry loops, `LLM` / `FALLBACK` / `TOOL` badges, and expandable tool JSON I/O.
- **Multi-Turn "Ask RouteMind" Copilot & Guarded Webhooks:** Run-grounded Q&A drawer (`POST /api/runs/{id}/ask`) plus Slack/Discord/Generic webhook alert preview & SSRF-guarded outbound delivery (`POST /api/runs/{id}/webhook` — HTTPS only, blocks private/loopback/link-local IPs).
- **Executive Dashboard, BOM Graph & Route Compare:** Default landing Overview dashboard, interactive multi-tier Supplier → Hub → Factory/DC BOM cascade graph, Sea vs. Air vs. Rail port-to-port comparator with UK DEFRA CO₂e math, and warm Light / Dark mode toggle with responsive top pill navigation.
- **Real Verified Emissions Math:** Scope 3 CO₂e calculated from published **UK DEFRA/DESNZ 2024/2025** conversion factors (`ocean: 16.12`, `rail: 27.79`, `road: 102.6`, `air w/ RF: 899.39 g CO₂e/tonne-km`).
- **Real CSV/JSON Shipment Upload & Demo Reset:** Operators can download a CSV template, add orders via modal, upload real shipments (`USER`, guarded at `2 MB` / `500 rows`), or click **Reset Demo** (`POST /api/network/reset-demo`) to restore `MODEL` starter orders without touching `USER` uploads.
- **Production Hardening:** Per-IP sliding-window rate limits on `/api/runs` & `/api/runs/{id}/ask`, SSRF-guarded HTTPS webhooks (blocking IPv4, loopback, link-local & IPv4-mapped IPv6 targets), safe async failure finalization (`failed` status instead of hanging SSE), and `$PORT`-aware Docker startup.
- **Isolated Read-Only Eval Sandbox:** Benchmarks `RouteMind` vs. **Do-Nothing Wait** and **Naive Shortest-Path** baselines live without mutating SQLite state.

---

## 5-Agent Architecture

```text
Live Feeds (NASA / USGS / GDACS / Open-Meteo / RSS) · Presets · Custom Text
                                  │
                                  ▼
  1. Sentinel (Triage Agent)      — Parses disruption, severity, geo-maps nearest hub(s)
                                  │
                                  ▼
  2. Cartographer (Impact Agent)  — NetworkX blast radius + BOM Value-at-Risk traversal
                                  │
              ┌───────────────────┼───────────────────┐
              ▼                   ▼                   ▼   (Parallel Fan-Out via asyncio.gather)
      3a. Ocean Agent      3b. Air Freight     3c. Rail & Intermodal
              └───────────────────┼───────────────────┘
                                  │ (Fan-In: k-shortest paths, surge curve, split plans)
                                  ▼
  4. Arbiter (Guardrail Critic)   — Checks budget, SLA, cold-chain, hazmat, capacity, CO₂e
        │ PASS                    │ FAIL (up to 2 structured retries; never relaxes safety!)
        ▼                         └──────────────► Re-runs Swarm with split/relaxed envelope
  5. Dispatcher (Exec & Audit)    — Auto-executes below cap OR pauses at HITL approval gate;
                                    atomic ledger update, rollback snapshot, .md audit packet
```

---

## Data Provenance Badges (Zero Fabricated Claims)

Every figure displayed in the UI carries an explicit provenance badge:

| Badge | Meaning |
|---|---|
| `LIVE` | Real-time data fetched directly from free, keyless public APIs (NASA EONET v3, USGS, GDACS, Open-Meteo Weather & Marine, gCaptain & FreightWaves RSS) with clickable verification links. |
| `REF` | Verified reference data: UN/LOCODE & IATA coordinates, Haversine/maritime waypoint distances, and **UK DEFRA/DESNZ 2024/2025** Scope 3 freight emission factors. |
| `USER` | Operator-uploaded CSV/JSON shipment orders or custom disruption text. |
| `MODEL` | Transparent parametric baseline estimates (carrier unit rates, dynamic congestion surge curve, capacities, starter sample orders, stress-test presets). |

> **LLM Transparency:** When `GEMINI_API_KEY` is configured, `Sentinel`, `Dispatcher`, and the `Ask RouteMind` Copilot invoke the official `google-genai` Interactions API (`gemini-3.5-flash-lite`) with strict JSON schema output and explicit timeouts (`12s` HTTP / `15s` async). Without a key (or on API errors), agents switch cleanly to `deterministic_fallback` and label every trace step honestly.

---

## Isolated Eval Sandbox Results (Measured Live)

Measured directly via `run_isolated_eval` (`POST /api/eval/run`) against the freshly seeded 50-hub digital twin (read-only sandbox, `balanced` priority, split shipments enabled, max 2 retries):

- **Scenarios evaluated:** `5` (`suez_blockage`, `rotterdam_strike`, `singapore_typhoon`, `panama_drought`, `mumbai_coldchain_outage`)
- **Shipment evaluations:** `19`
- **Constraint Compliance:** **`RouteMind` `78.9%` vs. Naive Shortest-Path `15.8%`** *(remaining escalated honestly to HITL instead of silently violating hard constraints)*
- **Estimated Total Cost:** `RouteMind` **`$413,141`** vs. Do-Nothing **`$675,080`** vs. Naive Shortest-Path **`$4,027,971`**
- **Estimated SLA Penalties Avoided:** **`$435,900`** (`100.0%` save rate vs. waiting out disruptions)
- **Arbiter Retries / Split-Shipment Recoveries:** `2` retry loops · `1` split plan
- **Total Runtime:** **`115.0 ms`** (`23.0 ms` avg/scenario)

---

## Quick Start

### Option 1 — Local Development (Python 3.12 + Node 20+)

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

*(If ports `8000`/`5173` are occupied, run backend on `--port 8001` and frontend with `VITE_PROXY_TARGET=http://127.0.0.1:8001 npm run dev -- --port 5174`.)*

### Option 2 — Single-Container Docker Production Run

```bash
docker compose up --build
```

Open **http://localhost:8000** — FastAPI serves both the API (`/api/*`, `/docs`) and the built React SPA from one container.

### Option 3 — Separate Frontend Deploy on Vercel (Optional)

`frontend/vercel.json` is included for SPA routing if you choose to deploy `frontend/` to Vercel (set `VITE_API_BASE` to your persistent FastAPI host URL and configure `CORS_ORIGINS` on the backend).

---

## Running Tests & Verification

```bash
# Full backend unit + integration suite (29 tests)
cd backend && .venv/bin/python -m pytest -v

# Frontend production build
cd frontend && npm run build
```

---

## Project Structure

```text
routemind/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, CORS, SPA static mount, /api/health
│   │   ├── config.py            # Environment settings (GEMINI_API_KEY, TTL, CORS)
│   │   ├── database.py          # SQLite + SQLAlchemy setup
│   │   ├── models.py            # Live snaps, twin graph, shipments, runs, traces, audits
│   │   ├── schemas.py           # Strict Pydantic v2 schemas
│   │   ├── connectors/          # nasa_eonet, usgs, gdacs, open_meteo, maritime_news, aggregator
│   │   ├── data/seed_network.py # 50 hubs, 216 lanes (real waypoints), 11 BOM deps, 12 samples
│   │   ├── engine/              # graph (NetworkX), pricing (DEFRA CO₂e), constraints, evaluator
│   │   ├── agents/              # llm, presets, sentinel, cartographer, optimizer, arbiter, dispatcher, copilot, orchestrator
│   │   └── routers/             # live, network (+ shipments upload), runs (+ SSE & webhooks), eval (+ transparency)
│   ├── tests/                   # test_connectors, test_engine, test_agents, test_eval, test_extensions (28 tests)
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.js        # REST + EventSource SSE client
│   │   ├── components/          # OverviewView, WorldMap (3D Globe), AgentTracePanel, DecisionsView,
│   │   │                        # RouteCompareView, BomGraphView, LiveSignalsView, ShipmentsView,
│   │   │                        # EvalView, TransparencyView, AuditView, CopilotDrawer, GuideModal, NodeCodeBadge
│   │   ├── data/india-composite.json
│   │   ├── App.jsx              # Warm editorial Light/Dark layout & top pill navigation
│   │   └── index.css            # Tailwind v4 tokens & dynamic UI motion utilities
│   ├── vercel.json              # Optional SPA rewrite config for Vercel
│   └── vite.config.js
├── Dockerfile                   # Multi-stage production build (Node 20 + Python 3.12)
├── docker-compose.yml
└── README.md
```

---

## Third-Party Open-Source, Model & Public API Disclosures

Required disclosure per Zyrelyx Global AI Hackathon rules:

- **Foundation Model / AI SDK:** Google Gemini (`gemini-3.5-flash-lite`, optional via `GEMINI_API_KEY`) accessed through the official `google-genai` Interactions API. Explicit `deterministic_fallback` is used whenever unconfigured or unavailable.
- **Live Public APIs & Feeds (keyless — 7 endpoints):** NASA EONET v3, USGS Earthquake Hazards GeoJSON, GDACS (UN/EC) RSS, Open-Meteo Weather API, Open-Meteo Marine API, gCaptain RSS, and FreightWaves RSS.
- **License:** MIT ([LICENSE](LICENSE)).
- **Reference Data & Maps:** UN/LOCODE & IATA hub coordinates; UK DEFRA/DESNZ 2024/2025 GHG Conversion Factors for freight transport; Natural Earth country boundaries (`world-atlas`); Data{Meet} Maps `india-composite.geojson` (CC BY 4.0, simplified locally) for official complete India boundaries including Jammu & Kashmir, Ladakh, and Arunachal Pradesh.
- **Backend Libraries:** FastAPI, Uvicorn, Pydantic v2, pydantic-settings, SQLAlchemy, NetworkX, `httpx`, `truststore`, `google-genai`, `python-multipart`, `pytest`, `pytest-asyncio`.
- **Frontend Libraries:** React, Vite, Tailwind CSS, Leaflet, `d3-geo`, `topojson-client`, `world-atlas`, Recharts, `lucide-react`.
- **Map Tile Layers (100% keyless, verified):** Esri ArcGIS REST (World Imagery, World Street Map, World Ocean Base, Dark Gray Canvas, Boundaries & Places) and OpenTopoMap (Terrain/Topo).
- **Auth Cryptography:** Python stdlib salted `hashlib.scrypt` password hashing + HMAC-SHA256 signed bearer tokens (set `AUTH_SECRET` env var in production).
