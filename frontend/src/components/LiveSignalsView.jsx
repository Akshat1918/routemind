import { useMemo, useState } from 'react';
import {
  Activity,
  ExternalLink,
  MapPin,
  Newspaper,
  Play,
  RefreshCw,
  ShieldAlert,
  Waves,
  Wind,
  X,
} from 'lucide-react';

function fmtTime(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? iso
    : d.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

/* Everstream-style numeric 1–20 risk score computed deterministically from real feed metadata */
function computeRiskScore(ev) {
  let score = 4;
  if (ev.severity === 'critical') score = 17;
  else if (ev.severity === 'high') score = 13;
  else if (ev.severity === 'medium') score = 8;
  if (ev.alert_level === 'red') score = Math.max(score, 19);
  else if (ev.alert_level === 'orange') score = Math.max(score, 14);
  if (ev.category === 'severe_storm' || ev.category === 'earthquake' || ev.category === 'volcano') score += 2;
  return Math.min(20, Math.max(1, score));
}

function scoreColor(score) {
  if (score >= 16) return { bg: '#be123c', soft: 'var(--rm-rose-soft)', text: 'var(--rm-rose)' };
  if (score >= 12) return { bg: '#b45309', soft: 'var(--rm-amber-soft)', text: 'var(--rm-amber)' };
  if (score >= 8) return { bg: '#7e22ce', soft: 'var(--rm-plum-soft)', text: 'var(--rm-plum)' };
  return { bg: '#0f766e', soft: 'var(--rm-accent-soft)', text: 'var(--rm-accent-text)' };
}

function haversineKm(lat1, lon1, lat2, lon2) {
  const R = 6371;
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLon = ((lon2 - lon1) * Math.PI) / 180;
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos((lat1 * Math.PI) / 180) *
      Math.cos((lat2 * Math.PI) / 180) *
      Math.sin(dLon / 2) ** 2;
  return Math.round(R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a)));
}

export default function LiveSignalsView({
  hazards,
  weather,
  news,
  nodes = [],
  refreshing,
  onRefresh,
  onInvestigateHazard,
  onAnalyzeNews,
}) {
  const [sourceFilter, setSourceFilter] = useState('');
  const [severityFilter, setSeverityFilter] = useState('');
  const [subTab, setSubTab] = useState('hazards');
  const [selectedEvent, setSelectedEvent] = useState(null);

  const sources = [...(hazards?.sources || []), ...(weather?.sources || []), ...(news?.sources || [])];
  const filtered = useMemo(
    () =>
      (hazards?.events || [])
        .filter((e) => {
          if (sourceFilter && e.source_id !== sourceFilter) return false;
          if (severityFilter && e.severity !== severityFilter) return false;
          return true;
        })
        .map((e) => ({ ...e, _score: computeRiskScore(e) }))
        .sort((a, b) => b._score - a._score),
    [hazards, sourceFilter, severityFilter]
  );

  // Real nearby hubs computed in-browser for Everstream-style slide-over drawer
  const nearbyHubs = useMemo(() => {
    if (!selectedEvent || selectedEvent.latitude == null || selectedEvent.longitude == null) return [];
    return nodes
      .map((n) => ({
        ...n,
        km: haversineKm(selectedEvent.latitude, selectedEvent.longitude, n.latitude, n.longitude),
      }))
      .filter((n) => n.km <= 1800)
      .sort((a, b) => a.km - b.km)
      .slice(0, 4);
  }, [selectedEvent, nodes]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold tracking-tight" style={{ color: 'var(--rm-text)' }}>
            Global Incident Triage &amp; Live Feeds
          </h2>
          <p className="text-xs" style={{ color: 'var(--rm-text-muted)' }}>
            Everstream-style risk scoring across 7 live keyless sources. Click any incident row to inspect affected hubs &amp; launch 5 AI agents.
          </p>
        </div>
        <button onClick={onRefresh} disabled={refreshing} className="rm-btn-primary inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-bold disabled:opacity-50">
          <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
          {refreshing ? 'Updating...' : 'Refresh Live Data'}
        </button>
      </div>

      {/* Live Source Telemetry Pills */}
      <div className="grid gap-2.5 grid-cols-2 sm:grid-cols-3 lg:grid-cols-6">
        {sources.map((src) => (
          <div key={src.source_id} className="rm-card rounded-xl p-3">
            <div className="flex items-start justify-between gap-1">
              <span
                className="rounded px-1.5 py-0.5 text-[9px] font-bold uppercase"
                style={{
                  backgroundColor: src.status === 'error' ? 'var(--rm-rose-soft)' : 'var(--rm-emerald-soft)',
                  color: src.status === 'error' ? 'var(--rm-rose)' : 'var(--rm-emerald)',
                }}
              >
                LIVE · {src.cached ? 'cache' : src.status}
              </span>
              <a href={src.source_url} target="_blank" rel="noreferrer" style={{ color: 'var(--rm-accent-text)' }} title="Open raw source">
                <ExternalLink className="h-3 w-3" />
              </a>
            </div>
            <p className="mt-1.5 truncate text-xs font-bold" style={{ color: 'var(--rm-text)' }}>{src.source_name}</p>
            <p className="text-[10px]" style={{ color: 'var(--rm-text-muted)' }}>
              {src.record_count} rows · {src.http_status ? `${src.http_status}` : 'err'}
            </p>
          </div>
        ))}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {[
            { id: 'hazards', icon: Activity, label: `Incidents (${hazards?.total_events ?? 0})` },
            { id: 'weather', icon: Waves, label: `Port Weather (${weather?.total_ports ?? 0})` },
            { id: 'news', icon: Newspaper, label: `Shipping News (${news?.signal_count ?? 0})` },
          ].map(({ id, icon: Icon, label }) => (
            <button
              key={id}
              onClick={() => setSubTab(id)}
              className="inline-flex items-center gap-1.5 rounded-xl border px-3.5 py-2 text-xs font-bold transition"
              style={
                subTab === id
                  ? { backgroundColor: 'var(--rm-accent-soft)', borderColor: 'var(--rm-accent)', color: 'var(--rm-accent-text)' }
                  : { backgroundColor: 'var(--rm-surface)', borderColor: 'var(--rm-border)', color: 'var(--rm-text-muted)' }
              }
            >
              <Icon className="h-3.5 w-3.5" /> {label}
            </button>
          ))}
        </div>

        {subTab === 'hazards' && (
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select value={sourceFilter} onChange={(e) => setSourceFilter(e.target.value)} className="min-w-0 rounded-xl border px-2.5 py-1.5 font-medium" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface)', color: 'var(--rm-text)' }}>
              <option value="">All sources</option>
              <option value="nasa_eonet">NASA EONET v3</option>
              <option value="usgs_earthquakes">USGS Earthquakes</option>
              <option value="gdacs_rss">GDACS (UN/EC)</option>
            </select>
            <select value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)} className="min-w-0 rounded-xl border px-2.5 py-1.5 font-medium" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface)', color: 'var(--rm-text)' }}>
              <option value="">All severities</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>
        )}
      </div>

      {subTab === 'hazards' ? (
        <div className="rm-card min-w-0 overflow-hidden rounded-2xl">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-xs">
              <thead className="border-b text-[10px] uppercase tracking-wider" style={{ borderColor: 'var(--rm-border)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text-subtle)' }}>
                <tr>
                  <th className="px-4 py-3 w-20">Score</th>
                  <th className="px-4 py-3">Incident Headline</th>
                  <th className="px-4 py-3">Risk Type</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Source</th>
                  <th className="px-4 py-3">Observed</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y" style={{ borderColor: 'var(--rm-border)' }}>
                {filtered.slice(0, 60).map((ev) => {
                  const sc = scoreColor(ev._score);
                  const isSel = selectedEvent?.id === ev.id;
                  return (
                    <tr
                      key={ev.id}
                      onClick={() => setSelectedEvent(ev)}
                      className="cursor-pointer transition hover:bg-black/[0.025] dark:hover:bg-white/[0.03]"
                      style={isSel ? { backgroundColor: 'var(--rm-accent-soft)' } : undefined}
                    >
                      <td className="px-4 py-3">
                        <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg font-mono text-[11px] font-extrabold text-white" style={{ backgroundColor: sc.bg }}>
                          {ev._score}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <p className="font-bold" style={{ color: 'var(--rm-text)' }}>{ev.title}</p>
                        {ev.region && <p className="text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>{ev.region}</p>}
                      </td>
                      <td className="px-4 py-3">
                        <span className="rounded-md px-2 py-0.5 text-[10px] font-bold capitalize" style={{ backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text-muted)' }}>
                          {ev.category.replace(/_/g, ' ')}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <span className="rounded px-2 py-0.5 text-[10px] font-bold uppercase" style={{ backgroundColor: sc.soft, color: sc.text }}>{ev.severity}</span>
                      </td>
                      <td className="px-4 py-3 font-medium" style={{ color: 'var(--rm-text-muted)' }}>{ev.source_name}</td>
                      <td className="px-4 py-3" style={{ color: 'var(--rm-text-subtle)' }}>{fmtTime(ev.event_time)}</td>
                      <td className="px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>
                        <button onClick={() => onInvestigateHazard(ev)} className="rm-btn-primary inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-bold">
                          <Play className="h-3 w-3" /> Analyze
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      ) : subTab === 'news' ? (
        <div className="rm-card overflow-hidden rounded-2xl divide-y" style={{ borderColor: 'var(--rm-border)' }}>
          {(news?.items || []).map((item) => (
            <div key={item.id} className="flex flex-wrap items-start justify-between gap-3 p-4 text-xs">
              <div className="max-w-3xl space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded px-1.5 py-0.5 text-[9px] font-bold" style={{ backgroundColor: item.disruption_signal ? 'var(--rm-rose-soft)' : 'var(--rm-surface-2)', color: item.disruption_signal ? 'var(--rm-rose)' : 'var(--rm-text-muted)' }}>
                    {item.disruption_signal ? 'DISRUPTION SIGNAL' : 'LIVE NEWS'}
                  </span>
                  <span className="font-semibold" style={{ color: 'var(--rm-text-muted)' }}>{item.source_name}</span>
                  <span style={{ color: 'var(--rm-text-subtle)' }}>{fmtTime(item.published_at)}</span>
                </div>
                <p className="text-sm font-bold" style={{ color: 'var(--rm-text)' }}>{item.title}</p>
                {item.summary && <p className="leading-relaxed" style={{ color: 'var(--rm-text-muted)' }}>{item.summary}</p>}
                {item.matched_keywords?.length > 0 && (
                  <div className="flex flex-wrap gap-1 pt-0.5">
                    {item.matched_keywords.map((kw) => (
                      <span key={kw} className="rounded px-1.5 py-0.5 text-[9px] font-bold uppercase" style={{ backgroundColor: 'var(--rm-amber-soft)', color: 'var(--rm-amber)' }}>{kw}</span>
                    ))}
                  </div>
                )}
              </div>
              <div className="flex items-center gap-2">
                {onAnalyzeNews && (
                  <button onClick={() => onAnalyzeNews(item)} className="rm-btn-primary inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-[11px] font-bold">
                    <Play className="h-3 w-3" /> Analyze
                  </button>
                )}
                <a href={item.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-semibold underline" style={{ color: 'var(--rm-accent-text)' }}>
                  Read <ExternalLink className="h-3 w-3" />
                </a>
              </div>
            </div>
          ))}
          {(!news?.items || news.items.length === 0) && (
            <p className="py-10 text-center text-xs" style={{ color: 'var(--rm-text-muted)' }}>No maritime RSS stories loaded yet.</p>
          )}
        </div>
      ) : (
        <div className="grid min-w-0 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {(weather?.ports || []).map((p) => {
            const isNormal = p.risk_level === 'normal';
            return (
              <div key={p.unlocode} className="rm-card rm-hover-lift rounded-2xl p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="font-mono text-[11px] font-bold" style={{ color: 'var(--rm-accent-text)' }}>{p.unlocode}</span>
                    <h3 className="mt-0.5 text-sm font-bold" style={{ color: 'var(--rm-text)' }}>{p.port_name}</h3>
                    <p className="text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>{p.country}</p>
                  </div>
                  <span className="rounded px-2 py-0.5 text-[10px] font-bold uppercase" style={{ backgroundColor: isNormal ? 'var(--rm-emerald-soft)' : 'var(--rm-amber-soft)', color: isNormal ? 'var(--rm-emerald)' : 'var(--rm-amber)' }}>
                    {p.risk_level}
                  </span>
                </div>
                <div className="rm-card-muted mt-3 grid grid-cols-3 gap-2 rounded-xl p-2.5 text-center text-xs">
                  <div>
                    <p className="text-[10px]" style={{ color: 'var(--rm-text-subtle)' }}>Waves</p>
                    <p className="font-bold" style={{ color: 'var(--rm-accent-text)' }}>{p.wave_height_m != null ? `${p.wave_height_m.toFixed(2)}m` : '—'}</p>
                  </div>
                  <div>
                    <p className="text-[10px]" style={{ color: 'var(--rm-text-subtle)' }}>Wind</p>
                    <p className="inline-flex items-center gap-1 font-bold" style={{ color: 'var(--rm-text)' }}><Wind className="h-3 w-3" />{p.wind_speed_kmh != null ? Math.round(p.wind_speed_kmh) : '—'}</p>
                  </div>
                  <div>
                    <p className="text-[10px]" style={{ color: 'var(--rm-text-subtle)' }}>Gusts</p>
                    <p className="font-bold" style={{ color: 'var(--rm-amber)' }}>{p.wind_gusts_kmh != null ? Math.round(p.wind_gusts_kmh) : '—'}</p>
                  </div>
                </div>
                <div className="mt-2.5 flex items-center justify-between text-[11px]" style={{ color: 'var(--rm-text-subtle)' }}>
                  <span>{p.temperature_c != null ? `${p.temperature_c.toFixed(1)}°C` : '—'}</span>
                  <div className="flex gap-3 font-semibold underline" style={{ color: 'var(--rm-accent-text)' }}>
                    <a href={p.weather_source_url} target="_blank" rel="noreferrer">Weather</a>
                    <a href={p.marine_source_url} target="_blank" rel="noreferrer">Marine</a>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Everstream-style Slide-Over Incident Detail Drawer (Bottom sheet on mobile!) */}
      {selectedEvent && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-stretch sm:justify-end">
          <div className="absolute inset-0 bg-black/45 backdrop-blur-xs" onClick={() => setSelectedEvent(null)} />
          <div
            className="rm-card rm-page-enter relative z-10 flex w-full sm:max-w-md max-h-[86vh] sm:max-h-full flex-col overflow-y-auto rounded-t-3xl sm:rounded-none sm:rounded-l-3xl p-5 sm:p-6 space-y-4"
            style={{ color: 'var(--rm-text)' }}
          >
            <div className="flex items-start justify-between gap-3 border-b pb-3" style={{ borderColor: 'var(--rm-border)' }}>
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span
                    className="inline-flex h-8 w-8 items-center justify-center rounded-xl font-mono text-xs font-extrabold text-white"
                    style={{ backgroundColor: scoreColor(selectedEvent._score).bg }}
                  >
                    {selectedEvent._score}
                  </span>
                  <div>
                    <p className="text-[10px] font-bold uppercase tracking-wider" style={{ color: scoreColor(selectedEvent._score).text }}>
                      {selectedEvent.severity} · {selectedEvent.source_name}
                    </p>
                    <p className="text-[10px]" style={{ color: 'var(--rm-text-subtle)' }}>
                      Risk Score {selectedEvent._score}/20 · {fmtTime(selectedEvent.event_time)}
                    </p>
                  </div>
                </div>
              </div>
              <button onClick={() => setSelectedEvent(null)} className="rounded-lg p-1.5 opacity-60 hover:opacity-100" aria-label="Close drawer">
                <X className="h-4 w-4" />
              </button>
            </div>

            <h3 className="text-lg font-extrabold leading-snug">{selectedEvent.title}</h3>

            {/* Mini Everstream-style Impact KPI Strip */}
            <div className="grid grid-cols-3 gap-2 text-center text-xs">
              <div className="rm-card-muted rounded-xl p-2.5">
                <p className="text-[9px] font-bold uppercase" style={{ color: 'var(--rm-text-subtle)' }}>Risk Score</p>
                <p className="mt-0.5 text-lg font-extrabold" style={{ color: scoreColor(selectedEvent._score).text }}>{selectedEvent._score}</p>
              </div>
              <div className="rm-card-muted rounded-xl p-2.5">
                <p className="text-[9px] font-bold uppercase" style={{ color: 'var(--rm-text-subtle)' }}>Hubs &lt;1800km</p>
                <p className="mt-0.5 text-lg font-extrabold">{nearbyHubs.length}</p>
              </div>
              <div className="rm-card-muted rounded-xl p-2.5">
                <p className="text-[9px] font-bold uppercase" style={{ color: 'var(--rm-text-subtle)' }}>Category</p>
                <p className="mt-1 truncate text-[11px] font-bold capitalize">{selectedEvent.category.replace(/_/g, ' ')}</p>
              </div>
            </div>

            {selectedEvent.description && (
              <p className="text-xs leading-relaxed" style={{ color: 'var(--rm-text-muted)' }}>
                {selectedEvent.description}
              </p>
            )}

            {selectedEvent.latitude != null && selectedEvent.longitude != null && (
              <div className="flex items-center gap-2 text-[11px] font-mono" style={{ color: 'var(--rm-text-muted)' }}>
                <MapPin className="h-3.5 w-3.5" style={{ color: 'var(--rm-accent)' }} />
                {selectedEvent.latitude.toFixed(3)}°, {selectedEvent.longitude.toFixed(3)}°
                {selectedEvent.region ? ` · ${selectedEvent.region}` : ''}
              </div>
            )}

            {/* Nearby Potentially Exposed Hubs */}
            <div className="space-y-2">
              <p className="flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>
                <ShieldAlert className="h-3.5 w-3.5" style={{ color: 'var(--rm-amber)' }} /> Nearest Monitored Hubs
              </p>
              {nearbyHubs.length === 0 ? (
                <p className="rounded-xl p-3 text-xs" style={{ backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text-muted)' }}>
                  No RouteMind hubs within 1,800 km of this event. You can still run an agent assessment.
                </p>
              ) : (
                <div className="space-y-1.5">
                  {nearbyHubs.map((h) => (
                    <div key={h.code} className="rm-card-muted flex items-center justify-between rounded-xl px-3 py-2 text-xs">
                      <div>
                        <span className="font-mono text-[10px] font-bold" style={{ color: 'var(--rm-accent-text)' }}>{h.code}</span>
                        <p className="font-bold">{h.name}</p>
                      </div>
                      <span className="font-mono text-[11px] font-semibold" style={{ color: 'var(--rm-text-muted)' }}>{h.km.toLocaleString()} km</span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="mt-auto flex flex-col gap-2 pt-3 border-t" style={{ borderColor: 'var(--rm-border)' }}>
              <button
                onClick={() => {
                  const ev = selectedEvent;
                  setSelectedEvent(null);
                  onInvestigateHazard(ev);
                }}
                className="rm-btn-primary inline-flex w-full items-center justify-center gap-2 rounded-xl py-3 text-xs font-bold"
              >
                <Play className="h-3.5 w-3.5" /> Launch 5-Agent Investigation
              </button>
              <a
                href={selectedEvent.source_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl border py-2.5 text-xs font-bold"
                style={{ borderColor: 'var(--rm-border-strong)', color: 'var(--rm-accent-text)' }}
              >
                Verify Official Source <ExternalLink className="h-3.5 w-3.5" />
              </a>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
