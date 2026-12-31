"""Strict Pydantic v2 schemas for provenance, live hazards, and port marine weather."""

from typing import Literal
from pydantic import BaseModel, Field

ProvenanceBadge = Literal["LIVE", "REF", "USER", "MODEL"]
SourceStatus = Literal["ok", "cached", "error", "empty"]
SeverityLevel = Literal["low", "medium", "high", "critical"]
PortRiskLevel = Literal["normal", "advisory", "elevated", "severe", "unknown"]


class Provenance(BaseModel):
    """Source attribution attached to every live or reference record."""

    source_id: str
    source_name: str
    badge: ProvenanceBadge = "LIVE"
    source_url: str
    fetched_at: str
    status: SourceStatus = "ok"
    http_status: int | None = None
    latency_ms: float | None = None
    cached: bool = False
    error_message: str | None = None
    record_count: int = 0
    note: str | None = None


class LiveHazardEvent(BaseModel):
    """Normalized global hazard event from NASA EONET, USGS, or GDACS."""

    id: str
    external_id: str
    source_id: str
    source_name: str
    badge: ProvenanceBadge = "LIVE"
    title: str
    category: str
    severity: SeverityLevel
    alert_level: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    magnitude: float | None = None
    magnitude_unit: str | None = None
    region: str | None = None
    description: str | None = None
    event_time: str | None = None
    source_url: str
    is_active: bool = True
    fetched_at: str


class MonitoredPort(BaseModel):
    """Verified real-world UN/LOCODE port metadata."""

    unlocode: str
    name: str
    country: str
    region: str
    latitude: float
    longitude: float
    marine_latitude: float
    marine_longitude: float
    badge: ProvenanceBadge = "REF"


class PortMarineWeather(BaseModel):
    """Live weather & sea-state conditions for a monitored port from Open-Meteo."""

    unlocode: str
    port_name: str
    country: str
    region: str
    latitude: float
    longitude: float
    badge: ProvenanceBadge = "LIVE"
    temperature_c: float | None = None
    wind_speed_kmh: float | None = None
    wind_gusts_kmh: float | None = None
    wind_direction_deg: float | None = None
    precipitation_mm: float | None = None
    weather_code: int | None = None
    wave_height_m: float | None = None
    wave_direction_deg: float | None = None
    wave_period_s: float | None = None
    swell_wave_height_m: float | None = None
    risk_level: PortRiskLevel = "unknown"
    risk_reasons: list[str] = Field(default_factory=list)
    observed_at: str | None = None
    weather_source_url: str
    marine_source_url: str
    fetched_at: str


class LiveHazardsResponse(BaseModel):
    """Envelope returned by GET /api/live/hazards."""

    total_events: int
    counts_by_source: dict[str, int]
    counts_by_severity: dict[str, int]
    sources: list[Provenance]
    events: list[LiveHazardEvent]
    generated_at: str


class LiveWeatherResponse(BaseModel):
    """Envelope returned by GET /api/live/weather."""

    total_ports: int
    counts_by_risk: dict[str, int]
    sources: list[Provenance]
    ports: list[PortMarineWeather]
    generated_at: str


class LiveSourcesResponse(BaseModel):
    """Envelope returned by GET /api/live/sources."""

    sources: list[Provenance]
    monitored_ports: list[MonitoredPort]
    generated_at: str


class HealthResponse(BaseModel):
    """Response for GET /api/health."""

    status: Literal["ok"] = "ok"
    service: str
    version: str
    phase: str = "Phase 6 — Production Ready"
    environment: str
    database: str
    llm_configured: bool
    timestamp: str


# ---------------------------------------------------------------------------
# Phase 2: Digital Twin, Multi-Modal Routing, Emissions & Guardrail Schemas
# ---------------------------------------------------------------------------

TransportMode = Literal["ocean", "air", "rail", "road"]
NodeType = Literal["port", "air_hub", "rail_hub", "supplier", "factory", "dc"]
CargoType = Literal["standard", "pharma_cold_chain", "semiconductors", "hazmat", "automotive"]
OptimizationPriority = Literal["balanced", "cheapest", "fastest", "lowest_co2"]


class EmissionFactorRef(BaseModel):
    """Official published Scope 3 freight emission factor."""

    mode: TransportMode
    g_co2e_per_tonne_km: float
    kg_co2e_per_tonne_km: float
    includes_radiative_forcing: bool = False
    source_name: str
    source_url: str
    badge: ProvenanceBadge = "REF"
    note: str


class SupplyNodeSchema(BaseModel):
    code: str
    name: str
    node_type: NodeType
    tier: int
    country: str
    region: str
    latitude: float
    longitude: float
    modes: list[TransportMode]
    supports_cold_chain: bool = True
    supports_hazmat: bool = True
    dwell_hours: float = 18.0
    reliability_score: float = 0.92
    badge: ProvenanceBadge = "REF"
    source_note: str | None = None


class TransportLaneSchema(BaseModel):
    id: str
    origin_code: str
    dest_code: str
    mode: TransportMode
    corridor_name: str
    distance_km: float
    avg_speed_kmh: float
    base_rate_usd_per_tonne_km: float
    capacity_tonnes: float
    utilization_pct: float
    supports_cold_chain: bool = True
    supports_hazmat: bool = True
    reliability_score: float = 0.92
    waypoints: list[list[float]] = Field(default_factory=list)  # [[lon, lat], ...]
    badge: ProvenanceBadge = "MODEL"


class SupplyDependencySchema(BaseModel):
    id: str
    upstream_code: str
    downstream_code: str
    component_name: str
    criticality: Literal["low", "medium", "high", "critical"]
    daily_downtime_cost_usd: float
    badge: ProvenanceBadge = "MODEL"


class ShipmentOrderSchema(BaseModel):
    id: str
    reference_name: str
    origin_code: str
    dest_code: str
    current_route: list[str] = Field(default_factory=list)
    cargo_type: CargoType = "standard"
    weight_tonnes: float
    cargo_value_usd: float
    sla_max_hours: float
    sla_penalty_per_day_usd: float
    budget_cap_usd: float
    co2_cap_kg: float | None = None
    requires_cold_chain: bool = False
    is_hazmat: bool = False
    priority: Literal["low", "normal", "high", "critical"] = "normal"
    status: Literal["in_transit", "delayed", "rerouted", "held"] = "in_transit"
    badge: ProvenanceBadge = "MODEL"
    notes: str | None = None


class NetworkSnapshotResponse(BaseModel):
    nodes: list[SupplyNodeSchema]
    lanes: list[TransportLaneSchema]
    dependencies: list[SupplyDependencySchema]
    shipments: list[ShipmentOrderSchema]
    emission_factors: list[EmissionFactorRef]
    summary: dict[str, int]


class RouteLeg(BaseModel):
    lane_id: str
    origin_code: str
    dest_code: str
    mode: TransportMode
    corridor_name: str
    distance_km: float
    transit_hours: float
    dwell_hours: float
    cost_usd: float
    surge_multiplier: float
    co2e_kg: float
    reliability_score: float
    waypoints: list[list[float]] = Field(default_factory=list)


class ConstraintCheckItem(BaseModel):
    rule: str
    passed: bool
    actual: str
    limit: str
    detail: str


class ConstraintCheckResult(BaseModel):
    all_passed: bool
    violations: list[str] = Field(default_factory=list)
    checks: list[ConstraintCheckItem] = Field(default_factory=list)


class RouteOption(BaseModel):
    option_id: str
    label: str
    modes_used: list[TransportMode]
    node_path: list[str]
    lane_ids: list[str]
    legs: list[RouteLeg]
    total_distance_km: float
    total_transit_hours: float
    total_transit_days: float
    freight_cost_usd: float
    sla_delay_hours: float
    sla_penalty_usd: float
    total_landed_cost_usd: float
    co2e_kg: float
    min_reliability: float
    avg_surge_multiplier: float
    composite_score: float
    constraints: ConstraintCheckResult
    cost_badge: ProvenanceBadge = "MODEL"
    emissions_badge: ProvenanceBadge = "REF"


class SplitShipmentPlan(BaseModel):
    """Splits urgent cargo onto a fast route and remaining bulk onto an economical route."""

    urgent_share_pct: float
    bulk_share_pct: float
    urgent_weight_tonnes: float
    bulk_weight_tonnes: float
    urgent_route: RouteOption
    bulk_route: RouteOption
    combined_freight_cost_usd: float
    combined_sla_penalty_usd: float
    combined_total_cost_usd: float
    combined_co2e_kg: float
    effective_sla_hours: float
    constraints: ConstraintCheckResult
    rationale: str


class RouteQueryRequest(BaseModel):
    shipment_id: str | None = None
    origin_code: str | None = None
    dest_code: str | None = None
    weight_tonnes: float = 18.0
    cargo_type: CargoType = "standard"
    sla_max_hours: float = 360.0
    sla_penalty_per_day_usd: float = 8000.0
    budget_cap_usd: float = 95000.0
    co2_cap_kg: float | None = None
    requires_cold_chain: bool = False
    is_hazmat: bool = False
    min_reliability: float = 0.80
    blocked_nodes: list[str] = Field(default_factory=list)
    blocked_lanes: list[str] = Field(default_factory=list)
    allowed_modes: list[TransportMode] = Field(default_factory=lambda: ["ocean", "air", "rail", "road"])
    priority: OptimizationPriority = "balanced"
    diverted_load_ratio: float = 0.0
    mode_rate_multipliers: dict[str, float] = Field(default_factory=dict)
    k_paths: int = Field(default=6, ge=1, le=12)


class RouteQueryResponse(BaseModel):
    origin_code: str
    dest_code: str
    priority: OptimizationPriority
    blocked_nodes: list[str]
    blocked_lanes: list[str]
    feasible_options: int
    total_options: int
    options: list[RouteOption]
    recommended_option: RouteOption | None = None
    split_plan: SplitShipmentPlan | None = None
    emission_factors_used: list[EmissionFactorRef]


class BlastRadiusRequest(BaseModel):
    blocked_nodes: list[str] = Field(default_factory=list)
    blocked_lanes: list[str] = Field(default_factory=list)


class ImpactedShipmentSummary(BaseModel):
    shipment_id: str
    reference_name: str
    origin_code: str
    dest_code: str
    cargo_type: CargoType
    cargo_value_usd: float
    sla_penalty_per_day_usd: float
    priority: str
    matched_reason: str
    badge: ProvenanceBadge


class ImpactedDependencySummary(BaseModel):
    dependency_id: str
    upstream_code: str
    downstream_code: str
    component_name: str
    criticality: str
    daily_downtime_cost_usd: float
    hop_distance: int


class BlastRadiusResponse(BaseModel):
    blocked_nodes: list[str]
    blocked_lanes: list[str]
    impacted_node_codes: list[str]
    impacted_shipments: list[ImpactedShipmentSummary]
    impacted_dependencies: list[ImpactedDependencySummary]
    cargo_value_at_risk_usd: float
    daily_sla_exposure_usd: float
    daily_downtime_exposure_usd: float
    total_daily_exposure_usd: float


class ShipmentCreateRequest(BaseModel):
    id: str | None = None
    reference_name: str = Field(..., min_length=2, max_length=200)
    origin_code: str
    dest_code: str
    cargo_type: CargoType = "standard"
    weight_tonnes: float = Field(..., gt=0, le=50000)
    cargo_value_usd: float = Field(..., ge=0)
    sla_max_hours: float = Field(..., gt=0)
    sla_penalty_per_day_usd: float = Field(default=0.0, ge=0)
    budget_cap_usd: float = Field(..., gt=0)
    co2_cap_kg: float | None = Field(default=None, gt=0)
    requires_cold_chain: bool = False
    is_hazmat: bool = False
    priority: Literal["low", "normal", "high", "critical"] = "normal"
    notes: str | None = None


class ShipmentUploadResponse(BaseModel):
    imported_count: int
    rejected_count: int
    imported_ids: list[str]
    errors: list[str]
    badge: ProvenanceBadge = "USER"


# ---------------------------------------------------------------------------
# Phase 3: 5-Agent Orchestrator, Trace Waterfall, HITL & Audit Schemas
# ---------------------------------------------------------------------------

RunSourceType = Literal["live_hazard", "preset", "custom_text"]
RunStatus = Literal["running", "awaiting_approval", "executed", "rejected", "rolled_back", "failed"]
ExecutionMode = Literal["llm", "hybrid", "deterministic_fallback", "deterministic_tool"]


class DisruptionPreset(BaseModel):
    id: str
    title: str
    category: str
    severity: SeverityLevel
    description: str
    blocked_nodes: list[str] = Field(default_factory=list)
    blocked_lanes: list[str] = Field(default_factory=list)
    estimated_duration_days: int = 7
    badge: ProvenanceBadge = "MODEL"


class RunPolicy(BaseModel):
    priority: OptimizationPriority = "balanced"
    auto_approve_budget_usd: float = Field(default=60000.0, ge=0)
    min_reliability: float = Field(default=0.82, ge=0.5, le=0.99)
    allow_split_shipments: bool = True
    max_retries: int = Field(default=2, ge=0, le=3)
    allow_hitl_budget_override: bool = True
    force_deterministic: bool = False
    mode_rate_multipliers: dict[str, float] = Field(default_factory=lambda: {"ocean": 1.0, "air": 1.0, "rail": 1.0, "road": 1.0})


class CreateRunRequest(BaseModel):
    title: str | None = None
    source_type: RunSourceType = "custom_text"
    preset_id: str | None = None
    live_event_id: str | None = None
    text: str | None = None
    blocked_nodes: list[str] = Field(default_factory=list)
    blocked_lanes: list[str] = Field(default_factory=list)
    policy: RunPolicy = Field(default_factory=RunPolicy)


class HumanDecisionRequest(BaseModel):
    actor: str = Field(default="operator", min_length=1, max_length=128)
    note: str | None = None


class ParsedDisruption(BaseModel):
    """Structured output returned by Sentinel (Agent 1)."""

    title: str
    category: str
    severity: SeverityLevel
    estimated_duration_days: int = 5
    blocked_nodes: list[str] = Field(default_factory=list)
    blocked_lanes: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)
    rationale: str


class AgentTraceStepSchema(BaseModel):
    id: int | None = None
    run_id: str
    step_index: int
    agent_id: str
    agent_name: str
    parallel_group: str | None = None
    attempt: int = 1
    status: Literal["running", "completed", "rejected", "retried", "error"]
    mode: ExecutionMode
    tool_name: str | None = None
    tool_input: dict | None = None
    tool_output: dict | None = None
    summary: str
    reasoning: str | None = None
    latency_ms: float = 0.0
    created_at: str


class ShipmentRecommendation(BaseModel):
    """Per-shipment reroute decision produced by Carrier Swarm + Arbiter Critic."""

    shipment_id: str
    reference_name: str
    origin_code: str
    dest_code: str
    cargo_type: CargoType
    priority: str
    badge: ProvenanceBadge
    previous_route: list[str] = Field(default_factory=list)
    baseline_cost_usd: float
    baseline_transit_days: float
    baseline_sla_penalty_usd: float
    baseline_co2e_kg: float
    selected_strategy: Literal["single_route", "split_shipment", "hold_escalation"]
    selected_option: RouteOption | None = None
    alternative_options: list[RouteOption] = Field(default_factory=list)
    split_plan: SplitShipmentPlan | None = None
    recommended_cost_usd: float
    recommended_sla_penalty_usd: float
    recommended_co2e_kg: float
    cost_delta_usd: float
    sla_saved_usd: float
    co2e_delta_kg: float
    all_constraints_passed: bool
    requires_hitl: bool
    attempts_used: int
    arbiter_verdict: str
    applied_relaxations: list[str] = Field(default_factory=list)


class AuditEventSchema(BaseModel):
    id: int
    run_id: str
    event_type: str
    actor: str
    detail: str
    created_at: str


class IncidentRunSummary(BaseModel):
    id: str
    title: str
    source_type: RunSourceType
    source_badge: ProvenanceBadge
    severity: SeverityLevel
    status: RunStatus
    execution_mode: str
    retry_count: int
    total_shipments_impacted: int
    total_baseline_cost_usd: float
    total_recommended_cost_usd: float
    total_sla_saved_usd: float
    total_co2e_delta_kg: float
    created_at: str
    completed_at: str | None = None


class IncidentRunSchema(IncidentRunSummary):
    source_ref: str | None = None
    source_url: str | None = None
    raw_input_text: str
    policy: RunPolicy
    parsed_disruption: ParsedDisruption | None = None
    blocked_nodes: list[str] = Field(default_factory=list)
    blocked_lanes: list[str] = Field(default_factory=list)
    blast_radius: BlastRadiusResponse | None = None
    recommendations: list[ShipmentRecommendation] = Field(default_factory=list)
    hitl_reason: str | None = None
    executive_summary: str | None = None
    audit_markdown: str | None = None
    decided_by: str | None = None
    decided_at: str | None = None
    traces: list[AgentTraceStepSchema] = Field(default_factory=list)
    audit_events: list[AuditEventSchema] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Phase 5: Isolated Eval Sandbox & Transparency / Disclosure Schemas
# ---------------------------------------------------------------------------

class EvalRunRequest(BaseModel):
    priority: OptimizationPriority = "balanced"
    allow_split_shipments: bool = True
    max_retries: int = Field(default=2, ge=0, le=3)
    min_reliability: float = Field(default=0.82, ge=0.5, le=0.99)


class EvalScenarioResult(BaseModel):
    preset_id: str
    title: str
    blocked_nodes: list[str]
    impacted_shipments: int
    do_nothing_total_usd: float
    naive_total_usd: float
    naive_violations: int
    routemind_total_usd: float
    routemind_violations: int
    sla_saved_vs_wait_usd: float
    cost_saved_vs_naive_usd: float
    co2e_delta_kg: float
    split_plans_used: int
    retry_attempts_used: int
    latency_ms: float


class EvalAggregateSummary(BaseModel):
    scenarios_evaluated: int
    shipments_evaluated: int
    total_do_nothing_usd: float
    total_naive_usd: float
    total_routemind_usd: float
    total_sla_saved_usd: float
    sla_save_rate_pct: float
    naive_constraint_compliance_pct: float
    routemind_constraint_compliance_pct: float
    total_split_plans_used: int
    total_retry_attempts_used: int
    total_latency_ms: float
    avg_scenario_latency_ms: float
    isolated_sandbox: bool = True
    generated_at: str
    methodology_note: str
    scenarios: list[EvalScenarioResult]


class TransparencySourceItem(BaseModel):
    name: str
    badge: ProvenanceBadge
    category: str
    url: str
    auth_required: str
    description: str


class TransparencyResponse(BaseModel):
    badge_legend: dict[str, str]
    live_apis: list[TransparencySourceItem]
    emission_factors: list[EmissionFactorRef]
    parametric_assumptions: list[dict[str, str]]
    limitations: list[str]
    third_party_disclosures: list[dict[str, str]]


# ---------------------------------------------------------------------------
# Bonus Enterprise Extensions: Maritime News RSS, Copilot Q&A & Outbound Webhooks
# ---------------------------------------------------------------------------

class MaritimeNewsItem(BaseModel):
    id: str
    source_id: str
    source_name: str
    badge: ProvenanceBadge = "LIVE"
    title: str
    summary: str | None = None
    url: str
    published_at: str | None = None
    disruption_signal: bool = False
    matched_keywords: list[str] = Field(default_factory=list)


class LiveNewsResponse(BaseModel):
    total_items: int
    signal_count: int
    sources: list[Provenance]
    items: list[MaritimeNewsItem]
    generated_at: str


class CopilotMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)


class CopilotAskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)
    history: list[CopilotMessage] = Field(default_factory=list)
    force_deterministic: bool = False


class CopilotAskResponse(BaseModel):
    run_id: str
    answer: str
    mode: ExecutionMode
    latency_ms: float
    cited_shipments: list[str] = Field(default_factory=list)


class WebhookDispatchRequest(BaseModel):
    webhook_url: str = Field(..., min_length=12, max_length=512)
    format: Literal["generic", "slack", "discord"] = "generic"


class WebhookDispatchResponse(BaseModel):
    run_id: str
    sent: bool
    http_status: int | None = None
    latency_ms: float = 0.0
    format: str
    detail: str
    payload: dict


