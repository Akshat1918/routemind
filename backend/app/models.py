"""SQLAlchemy ORM models for live-data snapshots and the multi-tier supply network."""

from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LiveSourceSnapshot(Base):
    """Tracks fetch status, HTTP code, cache state, and provenance for each live feed."""

    __tablename__ = "live_source_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_id: Mapped[str] = mapped_column(String(64), index=True)
    source_name: Mapped[str] = mapped_column(String(128))
    badge: Mapped[str] = mapped_column(String(16), default="LIVE")
    status: Mapped[str] = mapped_column(String(32))  # ok | cached | error | empty
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_url: Mapped[str] = mapped_column(String(512))
    record_count: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class LiveEventRecord(Base):
    """Persisted live hazard events ingested from NASA EONET, USGS, and GDACS."""

    __tablename__ = "live_event_records"

    id: Mapped[str] = mapped_column(String(160), primary_key=True)  # "<source_id>:<external_id>"
    source_id: Mapped[str] = mapped_column(String(64), index=True)
    external_id: Mapped[str] = mapped_column(String(128), index=True)
    title: Mapped[str] = mapped_column(String(300))
    category: Mapped[str] = mapped_column(String(64), index=True)
    severity: Mapped[str] = mapped_column(String(32), index=True)
    alert_level: Mapped[str | None] = mapped_column(String(32), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    magnitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    magnitude_unit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    region: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_url: Mapped[str] = mapped_column(String(512))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    badge: Mapped[str] = mapped_column(String(16), default="LIVE")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class PortWeatherRecord(Base):
    """Latest real Open-Meteo marine & weather observation per verified UN/LOCODE port."""

    __tablename__ = "port_weather_records"

    unlocode: Mapped[str] = mapped_column(String(10), primary_key=True)
    port_name: Mapped[str] = mapped_column(String(128))
    country: Mapped[str] = mapped_column(String(64))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_speed_kmh: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_gusts_kmh: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_direction_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    precipitation_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    weather_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    wave_height_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    wave_direction_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    wave_period_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    swell_wave_height_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_level: Mapped[str] = mapped_column(String(32), default="unknown")
    risk_reasons_json: Mapped[str] = mapped_column(Text, default="[]")
    weather_source_url: Mapped[str] = mapped_column(String(512))
    marine_source_url: Mapped[str] = mapped_column(String(512))
    observed_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SupplyNode(Base):
    """Verified global hub, supplier, factory, or regional distribution center."""

    __tablename__ = "supply_nodes"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    node_type: Mapped[str] = mapped_column(String(32), index=True)  # port | air_hub | rail_hub | supplier | factory | dc
    tier: Mapped[int] = mapped_column(Integer, default=0)  # 2=supplier, 1=factory, 0=logistics hub, -1=dc
    country: Mapped[str] = mapped_column(String(64))
    region: Mapped[str] = mapped_column(String(64))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    modes_json: Mapped[str] = mapped_column(Text, default="[]")
    supports_cold_chain: Mapped[bool] = mapped_column(Boolean, default=True)
    supports_hazmat: Mapped[bool] = mapped_column(Boolean, default=True)
    dwell_hours: Mapped[float] = mapped_column(Float, default=18.0)
    reliability_score: Mapped[float] = mapped_column(Float, default=0.92)
    badge: Mapped[str] = mapped_column(String(16), default="REF")
    source_note: Mapped[str | None] = mapped_column(String(256), nullable=True)


class TransportLane(Base):
    """Directed multi-modal corridor connecting two supply nodes."""

    __tablename__ = "transport_lanes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    origin_code: Mapped[str] = mapped_column(String(16), index=True)
    dest_code: Mapped[str] = mapped_column(String(16), index=True)
    mode: Mapped[str] = mapped_column(String(16), index=True)  # ocean | air | rail | road
    corridor_name: Mapped[str] = mapped_column(String(160))
    distance_km: Mapped[float] = mapped_column(Float)
    avg_speed_kmh: Mapped[float] = mapped_column(Float)
    base_rate_usd_per_tonne_km: Mapped[float] = mapped_column(Float)
    capacity_tonnes: Mapped[float] = mapped_column(Float)
    utilization_pct: Mapped[float] = mapped_column(Float, default=65.0)
    supports_cold_chain: Mapped[bool] = mapped_column(Boolean, default=True)
    supports_hazmat: Mapped[bool] = mapped_column(Boolean, default=True)
    reliability_score: Mapped[float] = mapped_column(Float, default=0.92)
    waypoints_json: Mapped[str] = mapped_column(Text, default="[]")  # [[lon, lat], ...]
    badge: Mapped[str] = mapped_column(String(16), default="MODEL")


class SupplyDependency(Base):
    """Multi-tier BOM / operational dependency edge (upstream -> downstream)."""

    __tablename__ = "supply_dependencies"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    upstream_code: Mapped[str] = mapped_column(String(16), index=True)
    downstream_code: Mapped[str] = mapped_column(String(16), index=True)
    component_name: Mapped[str] = mapped_column(String(160))
    criticality: Mapped[str] = mapped_column(String(16), default="high")  # low | medium | high | critical
    daily_downtime_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    badge: Mapped[str] = mapped_column(String(16), default="MODEL")


class ShipmentOrder(Base):
    """Active shipment order (starter samples labeled MODEL; uploaded rows labeled USER)."""

    __tablename__ = "shipment_orders"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    reference_name: Mapped[str] = mapped_column(String(200))
    origin_code: Mapped[str] = mapped_column(String(16), index=True)
    dest_code: Mapped[str] = mapped_column(String(16), index=True)
    current_route_json: Mapped[str] = mapped_column(Text, default="[]")  # list of lane_ids
    cargo_type: Mapped[str] = mapped_column(String(32), default="standard")  # standard | pharma_cold_chain | semiconductors | hazmat | automotive
    weight_tonnes: Mapped[float] = mapped_column(Float)
    cargo_value_usd: Mapped[float] = mapped_column(Float)
    sla_max_hours: Mapped[float] = mapped_column(Float)
    sla_penalty_per_day_usd: Mapped[float] = mapped_column(Float)
    budget_cap_usd: Mapped[float] = mapped_column(Float)
    co2_cap_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    requires_cold_chain: Mapped[bool] = mapped_column(Boolean, default=False)
    is_hazmat: Mapped[bool] = mapped_column(Boolean, default=False)
    priority: Mapped[str] = mapped_column(String(16), default="normal")  # low | normal | high | critical
    status: Mapped[str] = mapped_column(String(24), default="in_transit")  # in_transit | delayed | rerouted | held
    badge: Mapped[str] = mapped_column(String(16), default="MODEL")  # MODEL (starter sample) | USER (uploaded)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class IncidentRun(Base):
    """Persisted state for a single 5-agent disruption investigation & rerouting run."""

    __tablename__ = "incident_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(240))
    source_type: Mapped[str] = mapped_column(String(32), index=True)  # live_hazard | preset | custom_text
    source_ref: Mapped[str | None] = mapped_column(String(160), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    source_badge: Mapped[str] = mapped_column(String(16), default="MODEL")
    raw_input_text: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(16), default="high")
    status: Mapped[str] = mapped_column(String(32), default="running", index=True)  # running | awaiting_approval | executed | rejected | rolled_back | failed
    execution_mode: Mapped[str] = mapped_column(String(32), default="deterministic_fallback")  # llm | hybrid | deterministic_fallback
    policy_json: Mapped[str] = mapped_column(Text, default="{}")
    parsed_disruption_json: Mapped[str] = mapped_column(Text, default="{}")
    blocked_nodes_json: Mapped[str] = mapped_column(Text, default="[]")
    blocked_lanes_json: Mapped[str] = mapped_column(Text, default="[]")
    blast_radius_json: Mapped[str] = mapped_column(Text, default="{}")
    recommendations_json: Mapped[str] = mapped_column(Text, default="[]")
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    total_shipments_impacted: Mapped[int] = mapped_column(Integer, default=0)
    total_baseline_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    total_recommended_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    total_sla_saved_usd: Mapped[float] = mapped_column(Float, default=0.0)
    total_co2e_delta_kg: Mapped[float] = mapped_column(Float, default=0.0)
    hitl_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    executive_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    audit_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    rollback_snapshot_json: Mapped[str] = mapped_column(Text, default="{}")
    decided_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AgentTraceStep(Base):
    """Granular, ordered execution trace for every agent & tool invocation in an IncidentRun."""

    __tablename__ = "agent_trace_steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    step_index: Mapped[int] = mapped_column(Integer)
    agent_id: Mapped[str] = mapped_column(String(48))
    agent_name: Mapped[str] = mapped_column(String(80))
    parallel_group: Mapped[str | None] = mapped_column(String(64), nullable=True)
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(24))  # running | completed | rejected | retried | error
    mode: Mapped[str] = mapped_column(String(32), default="deterministic_tool")  # llm | deterministic_fallback | deterministic_tool
    tool_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    tool_input_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    tool_output_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str] = mapped_column(Text)
    reasoning: Mapped[str | None] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AuditEvent(Base):
    """Immutable audit log of state-changing run decisions (auto-exec, HITL approve/reject, rollback)."""

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    event_type: Mapped[str] = mapped_column(String(48), index=True)
    actor: Mapped[str] = mapped_column(String(128))
    detail: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class UserAccount(Base):
    """Registered operator account for RouteMind auth (passwords stored as salted scrypt hashes)."""

    __tablename__ = "user_accounts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    company: Mapped[str | None] = mapped_column(String(160), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


