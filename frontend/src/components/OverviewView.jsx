import { useMemo } from 'react';
import {
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
} from 'recharts';
import {
  Activity,
  ArrowRight,
  BookOpen,
  FlaskConical,
  GitCompareArrows,
  Globe2,
  History,
  Network,
  Newspaper,
  Package,
  Play,
  ShieldCheck,
  Waves,
} from 'lucide-react';

function fmtUsd(val) {
  return `$${Number(val || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}`;
}

export default function OverviewView({
  theme = 'light',
  network,
  hazards,
  weather,
  news,
  runs = [],
  onNavigate,
  onStartDemo,
  onInvestigateHazard,
  onAnalyzeNews,
  onSimulatePort,
  onSelectRun,
}) {
  const shipments = network?.shipments || [];
  const ports = weather?.ports || [];
  const roughPorts = useMemo(
    () => ports.filter((p) => p.risk_level && p.risk_level !== 'normal' && p.risk_level !== 'unknown'),
    [ports]
  );
  const highAlerts = useMemo(
    () => (hazards?.events || []).filter((e) => e.severity === 'critical' || e.severity === 'high'),
    [hazards]
  );
  const totalFinesSaved = useMemo(
    () => runs.reduce((acc, r) => acc + (r.total_sla_saved_usd || 0), 0),
    [runs]
  );
  const totalCargoValue = useMemo(
    () => shipments.reduce((acc, s) => acc + (s.cargo_value_usd || 0), 0),
    [shipments]
  );

  // Real cargo-value distribution by category for Recharts Donut
  const isDark = theme === 'dark';
  const cargoPalette = {
    semiconductors: isDark ? '#2dd4bf' : '#0f766e',
    pharma_cold_chain: isDark ? '#c084fc' : '#7e22ce',
    hazmat: isDark ? '#fb7185' : '#be123c',
    automotive: isDark ? '#fbbf24' : '#b45309',
    standard: isDark ? '#a8a29e' : '#78716c',
  };
  const cargoChartData = useMemo(() => {
    const totals = {};
    shipments.forEach((s) => {
      totals[s.cargo_type] = (totals[s.cargo_type] || 0) + (s.cargo_value_usd || 0);
    });
    return Object.entries(totals)
      .map(([type, value]) => ({
        key: type,
        name: type.replace(/_/g, ' '),
        value: Math.round(value),
        color: cargoPalette[type] || (isDark ? '#34d399' : '#047857'),
      }))
      .sort((a, b) => b.value - a.value);
  }, [shipments, isDark]);

  const statusCounts = useMemo(() => {
    const c = { in_transit: 0, rerouted: 0, held: 0 };
    shipments.forEach((s) => {
      if (s.status in c) c[s.status] += 1;
      else c.in_transit += 1;
    });
    return c;
  }, [shipments]);

  // Combine top real live threats from hazards, ocean weather & maritime news
  const topThreats = useMemo(() => {
    const list = [];
    if (roughPorts[0]) {
      const p = roughPorts[0];
      list.push({
        id: `wx-${p.unlocode}`,
        kind: 'SEA WEATHER',
        source: 'Open-Meteo Marine',
        title: `${p.port_name} (${p.unlocode}) — ${p.wave_height_m ?? '—'}m waves, ${p.wind_gusts_kmh != null ? Math.round(p.wind_gusts_kmh) : '—'} km/h gusts`,
        severity: p.risk_level,
        color: 'var(--rm-amber)',
        bg: 'var(--rm-amber-soft)',
        onAction: () => onSimulatePort?.({ code: p.unlocode, name: p.port_name, country: p.country }),
      });
    }
    highAlerts.slice(0, 2).forEach((ev) => {
      list.push({
        id: ev.id,
        kind: ev.category.replace(/_/g, ' ').toUpperCase(),
        source: ev.source_name,
        title: ev.title,
        severity: ev.severity,
        color: 'var(--rm-rose)',
        bg: 'var(--rm-rose-soft)',
        onAction: () => onInvestigateHazard?.(ev),
      });
    });
    (news?.items || [])
      .filter((it) => it.disruption_signal)
      .slice(0, 2)
      .forEach((item) => {
        list.push({
          id: item.id,
          kind: 'SHIPPING NEWS',
          source: item.source_name,
          title: item.title,
          severity: 'signal',
          color: 'var(--rm-plum)',
          bg: 'var(--rm-plum-soft)',
          onAction: () => onAnalyzeNews?.(item),
        });
      });
    return list.slice(0, 5);
  }, [roughPorts, highAlerts, news, onSimulatePort, onInvestigateHazard, onAnalyzeNews]);

  return (
    <div className="space-y-5">
      {/* Clean Hero Welcome */}
      <div className="rm-card flex flex-wrap items-center justify-between gap-4 rounded-2xl p-6">
        <div className="max-w-2xl space-y-1.5">
          <div className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[10px] font-extrabold uppercase tracking-wider" style={{ backgroundColor: 'var(--rm-emerald-soft)', color: 'var(--rm-emerald)' }}>
            <ShieldCheck className="h-3.5 w-3.5" /> Live Supply Chain Command Center
          </div>
          <h2 className="text-2xl font-extrabold tracking-tight" style={{ color: 'var(--rm-text)' }}>
            Spot disruptions early. Let 5 AI agents reroute safely.
          </h2>
          <p className="text-xs leading-relaxed" style={{ color: 'var(--rm-text-muted)' }}>
            Tracking <strong>{network?.summary?.nodes ?? 36} verified global hubs</strong>, <strong>{ports.length || 25} live-monitored ports</strong>, and <strong>{fmtUsd(totalCargoValue)}</strong> in active cargo using real NASA, USGS, UN, Open-Meteo, gCaptain &amp; FreightWaves data.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={onStartDemo}
            className="rm-btn-primary rm-cta-glow inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold transition hover:scale-[1.02]"
          >
            <Play className="h-3.5 w-3.5" /> Demo: Block Suez Canal
          </button>
          <button
            onClick={() => onNavigate('map')}
            className="rm-hover-lift inline-flex items-center gap-2 rounded-xl border px-4 py-2.5 text-xs font-bold"
            style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}
          >
            <Globe2 className="h-4 w-4" style={{ color: 'var(--rm-accent)' }} /> Open 3D Globe
          </button>
        </div>
      </div>

      {/* 5 Real-Data KPI Tiles */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <button onClick={() => onNavigate('shipments')} className="rm-card rm-hover-lift rounded-2xl p-4 text-left">
          <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>
            <span>Active Orders</span>
            <Package className="h-4 w-4" style={{ color: 'var(--rm-accent)' }} />
          </div>
          <p className="mt-2 text-2xl font-extrabold" style={{ color: 'var(--rm-text)' }}>{shipments.length}</p>
          <p className="mt-0.5 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>
            {network?.summary?.user_shipments || 0} uploaded · {network?.summary?.sample_shipments || 0} sample
          </p>
        </button>

        <button onClick={() => onNavigate('signals')} className="rm-card rm-hover-lift rounded-2xl p-4 text-left">
          <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>
            <span>Live Alerts</span>
            <Activity className="h-4 w-4" style={{ color: 'var(--rm-rose)' }} />
          </div>
          <p className="mt-2 text-2xl font-extrabold" style={{ color: 'var(--rm-text)' }}>{hazards?.total_events ?? '—'}</p>
          <p className="mt-0.5 text-[11px]" style={{ color: 'var(--rm-rose)' }}>
            {highAlerts.length} critical / high
          </p>
        </button>

        <button onClick={() => onNavigate('signals')} className="rm-card rm-hover-lift rounded-2xl p-4 text-left">
          <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>
            <span>Rough-Sea Ports</span>
            <Waves className="h-4 w-4" style={{ color: 'var(--rm-amber)' }} />
          </div>
          <p className="mt-2 text-2xl font-extrabold" style={{ color: 'var(--rm-text)' }}>{roughPorts.length}</p>
          <p className="mt-0.5 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>
            of {ports.length || 25} monitored live
          </p>
        </button>

        <button onClick={() => onNavigate('signals')} className="rm-card rm-hover-lift rounded-2xl p-4 text-left">
          <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>
            <span>News Signals</span>
            <Newspaper className="h-4 w-4" style={{ color: 'var(--rm-plum)' }} />
          </div>
          <p className="mt-2 text-2xl font-extrabold" style={{ color: 'var(--rm-text)' }}>{news?.signal_count ?? '—'}</p>
          <p className="mt-0.5 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>
            of {news?.total_items ?? 0} live articles
          </p>
        </button>

        <button onClick={() => onNavigate('audit')} className="rm-card rm-hover-lift rounded-2xl p-4 text-left">
          <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>
            <span>Fines Avoided</span>
            <ShieldCheck className="h-4 w-4" style={{ color: 'var(--rm-emerald)' }} />
          </div>
          <p className="mt-2 text-2xl font-extrabold" style={{ color: 'var(--rm-emerald)' }}>{fmtUsd(totalFinesSaved)}</p>
          <p className="mt-0.5 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>
            across {runs.length} run(s)
          </p>
        </button>
      </div>

      {/* Main Row: Live Threats | Fleet Exposure Chart */}
      <div className="grid gap-5 lg:grid-cols-12">
        <section className="rm-card lg:col-span-7 overflow-hidden rounded-2xl">
          <div className="flex items-center justify-between border-b px-5 py-3.5" style={{ borderColor: 'var(--rm-border)', backgroundColor: 'var(--rm-surface-2)' }}>
            <div>
              <h3 className="text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-text)' }}>
                Top Real-World Threats Right Now
              </h3>
              <p className="text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>
                Pulled live — click Analyze to launch 5 AI agents on any event
              </p>
            </div>
            <button onClick={() => onNavigate('signals')} className="text-xs font-bold hover:opacity-75" style={{ color: 'var(--rm-accent-text)' }}>
              View all →
            </button>
          </div>
          <div className="divide-y" style={{ borderColor: 'var(--rm-border)' }}>
            {topThreats.length === 0 ? (
              <p className="px-5 py-10 text-center text-xs" style={{ color: 'var(--rm-text-muted)' }}>Loading live threat feeds...</p>
            ) : (
              topThreats.map((item) => (
                <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 text-xs">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded px-1.5 py-0.5 text-[9px] font-bold" style={{ backgroundColor: item.bg, color: item.color }}>
                        {item.kind}
                      </span>
                      <span className="text-[11px] font-medium" style={{ color: 'var(--rm-text-subtle)' }}>{item.source}</span>
                    </div>
                    <p className="truncate font-bold" style={{ color: 'var(--rm-text)' }}>{item.title}</p>
                  </div>
                  <button
                    onClick={item.onAction}
                    className="rm-btn-primary inline-flex shrink-0 items-center gap-1 rounded-lg px-3 py-1.5 text-[11px] font-bold"
                  >
                    Analyze <ArrowRight className="h-3 w-3" />
                  </button>
                </div>
              ))
            )}
          </div>
        </section>

        <section className="rm-card lg:col-span-5 flex flex-col rounded-2xl p-5">
          <h3 className="text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-text)' }}>
            Cargo Value by Category
          </h3>
          <p className="text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>
            Total portfolio: <strong>{fmtUsd(totalCargoValue)}</strong>
          </p>

          <div className="mt-2 h-48 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={cargoChartData} dataKey="value" nameKey="name" innerRadius={48} outerRadius={78} paddingAngle={3}>
                  {cargoChartData.map((entry) => (
                    <Cell key={entry.key} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{ backgroundColor: isDark ? '#1b1916' : '#fcfaf6', borderColor: isDark ? '#302c26' : '#cfc7b8', borderRadius: '10px', fontSize: '12px' }}
                  formatter={(v) => fmtUsd(v)}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>

          <div className="mt-2 flex flex-wrap gap-1.5 text-[10px] font-bold">
            {cargoChartData.map((entry) => (
              <span key={entry.key} className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 capitalize" style={{ backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}>
                <span className="h-2 w-2 rounded-full" style={{ backgroundColor: entry.color }} />
                {entry.name}
              </span>
            ))}
          </div>

          <div className="mt-auto grid grid-cols-3 gap-2 border-t pt-3 text-center text-xs" style={{ borderColor: 'var(--rm-border)' }}>
            <div>
              <p className="text-[10px]" style={{ color: 'var(--rm-text-subtle)' }}>In Transit</p>
              <p className="font-extrabold" style={{ color: 'var(--rm-text)' }}>{statusCounts.in_transit}</p>
            </div>
            <div>
              <p className="text-[10px]" style={{ color: 'var(--rm-text-subtle)' }}>Rerouted</p>
              <p className="font-extrabold" style={{ color: 'var(--rm-emerald)' }}>{statusCounts.rerouted}</p>
            </div>
            <div>
              <p className="text-[10px]" style={{ color: 'var(--rm-text-subtle)' }}>On Hold</p>
              <p className="font-extrabold" style={{ color: 'var(--rm-amber)' }}>{statusCounts.held}</p>
            </div>
          </div>
        </section>
      </div>

      {/* Bottom Row: Recent Runs | Explore Tools Launchpad */}
      <div className="grid gap-5 lg:grid-cols-12">
        <section className="rm-card lg:col-span-6 rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-text)' }}>
              <History className="h-4 w-4" style={{ color: 'var(--rm-accent)' }} /> Recent 5-Agent Runs
            </h3>
            <button onClick={() => onNavigate('audit')} className="text-xs font-bold hover:opacity-75" style={{ color: 'var(--rm-accent-text)' }}>All runs →</button>
          </div>
          {runs.length === 0 ? (
            <p className="py-6 text-center text-xs" style={{ color: 'var(--rm-text-muted)' }}>No runs yet — click <strong>Demo: Block Suez Canal</strong> above to run your first one!</p>
          ) : (
            <div className="space-y-2">
              {runs.slice(0, 4).map((r) => (
                <button
                  key={r.id}
                  onClick={() => onSelectRun(r.id)}
                  className="rm-card-muted flex w-full items-center justify-between gap-3 rounded-xl p-3 text-left text-xs transition hover:opacity-85"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[10px] font-bold" style={{ color: 'var(--rm-accent-text)' }}>{r.id}</span>
                      <span className="rounded px-1.5 py-0.5 text-[9px] font-bold uppercase" style={{ backgroundColor: 'var(--rm-surface)', color: 'var(--rm-text-muted)' }}>
                        {r.execution_mode}
                      </span>
                    </div>
                    <p className="mt-0.5 truncate font-bold" style={{ color: 'var(--rm-text)' }}>{r.title}</p>
                  </div>
                  <span className="shrink-0 font-bold" style={{ color: 'var(--rm-emerald)' }}>{fmtUsd(r.total_sla_saved_usd)}</span>
                </button>
              ))}
            </div>
          )}
        </section>

        <section className="rm-card lg:col-span-6 rounded-2xl p-5 space-y-3">
          <h3 className="text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-text)' }}>
            Explore All RouteMind Tools
          </h3>
          <div className="grid gap-2.5 sm:grid-cols-2">
            {[
              { id: 'compare', icon: GitCompareArrows, title: 'Compare Routes', desc: 'Sea vs. Air vs. Rail cost & CO₂e', color: 'var(--rm-accent-text)', bg: 'var(--rm-accent-soft)' },
              { id: 'bom', icon: Network, title: 'Supply Chain BOM', desc: 'Factory domino & downtime map', color: 'var(--rm-plum)', bg: 'var(--rm-plum-soft)' },
              { id: 'eval', icon: FlaskConical, title: 'Benchmarks', desc: 'Safe sandbox vs. Naive routing', color: 'var(--rm-amber)', bg: 'var(--rm-amber-soft)' },
              { id: 'transparency', icon: BookOpen, title: 'Data Sources', desc: 'Verify APIs, DEFRA math & licenses', color: 'var(--rm-emerald)', bg: 'var(--rm-emerald-soft)' },
            ].map(({ id, icon: Icon, title, desc, color, bg }) => (
              <button
                key={id}
                onClick={() => onNavigate(id)}
                className="rm-card-muted rm-hover-lift flex items-start gap-3 rounded-xl p-3 text-left"
              >
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg" style={{ backgroundColor: bg, color }}>
                  <Icon className="h-4 w-4" />
                </span>
                <div>
                  <p className="text-xs font-bold" style={{ color: 'var(--rm-text)' }}>{title}</p>
                  <p className="text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>{desc}</p>
                </div>
              </button>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
