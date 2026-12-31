import { useMemo, useState } from 'react';
import { Activity, ExternalLink, Newspaper, Play, RefreshCw, Waves, Wind } from 'lucide-react';

function fmtTime(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? iso
    : d.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

function sevStyle(sev) {
  if (sev === 'critical') return { bg: 'var(--rm-rose-soft)', color: 'var(--rm-rose)' };
  if (sev === 'high') return { bg: 'var(--rm-amber-soft)', color: 'var(--rm-amber)' };
  if (sev === 'medium') return { bg: 'var(--rm-plum-soft)', color: 'var(--rm-plum)' };
  return { bg: 'var(--rm-accent-soft)', color: 'var(--rm-accent-text)' };
}

export default function LiveSignalsView({ hazards, weather, news, refreshing, onRefresh, onInvestigateHazard, onAnalyzeNews }) {
  const [sourceFilter, setSourceFilter] = useState('');
  const [severityFilter, setSeverityFilter] = useState('');
  const [subTab, setSubTab] = useState('hazards');

  const sources = [...(hazards?.sources || []), ...(weather?.sources || []), ...(news?.sources || [])];
  const filtered = useMemo(
    () =>
      (hazards?.events || []).filter((e) => {
        if (sourceFilter && e.source_id !== sourceFilter) return false;
        if (severityFilter && e.severity !== severityFilter) return false;
        return true;
      }),
    [hazards, sourceFilter, severityFilter]
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold tracking-tight" style={{ color: 'var(--rm-text)' }}>Real World Alerts &amp; Port Weather</h2>
          <p className="text-xs" style={{ color: 'var(--rm-text-muted)' }}>
            100% real public data from NASA, USGS, UN (GDACS) &amp; Open-Meteo. Click any link to verify yourself.
          </p>
        </div>
        <button onClick={onRefresh} disabled={refreshing} className="rm-btn-primary inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-bold disabled:opacity-50">
          <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
          {refreshing ? 'Updating...' : 'Refresh Live Data'}
        </button>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {sources.map((src) => (
          <div key={src.source_id} className="rm-card rounded-xl p-3.5">
            <div className="flex items-start justify-between gap-2">
              <span
                className="rounded px-1.5 py-0.5 text-[9px] font-bold uppercase"
                style={{
                  backgroundColor: src.status === 'error' ? 'var(--rm-rose-soft)' : 'var(--rm-emerald-soft)',
                  color: src.status === 'error' ? 'var(--rm-rose)' : 'var(--rm-emerald)',
                }}
              >
                LIVE · {src.cached ? 'cached' : src.status}
              </span>
              <a href={src.source_url} target="_blank" rel="noreferrer" style={{ color: 'var(--rm-accent-text)' }} title="Open raw source">
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
            </div>
            <p className="mt-2 text-sm font-bold" style={{ color: 'var(--rm-text)' }}>{src.source_name}</p>
            <p className="mt-1 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>
              {src.record_count} records · {src.http_status ? `HTTP ${src.http_status}` : 'err'}
            </p>
          </div>
        ))}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setSubTab('hazards')}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-bold transition"
            style={
              subTab === 'hazards'
                ? { backgroundColor: 'var(--rm-accent-soft)', borderColor: 'var(--rm-accent)', color: 'var(--rm-accent-text)' }
                : { backgroundColor: 'var(--rm-surface)', borderColor: 'var(--rm-border)', color: 'var(--rm-text-muted)' }
            }
          >
            <Activity className="h-3.5 w-3.5" /> Disasters ({hazards?.total_events ?? 0})
          </button>
          <button
            onClick={() => setSubTab('weather')}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-bold transition"
            style={
              subTab === 'weather'
                ? { backgroundColor: 'var(--rm-accent-soft)', borderColor: 'var(--rm-accent)', color: 'var(--rm-accent-text)' }
                : { backgroundColor: 'var(--rm-surface)', borderColor: 'var(--rm-border)', color: 'var(--rm-text-muted)' }
            }
          >
            <Waves className="h-3.5 w-3.5" /> Port Waves &amp; Wind ({weather?.total_ports ?? 0})
          </button>
          <button
            onClick={() => setSubTab('news')}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-bold transition"
            style={
              subTab === 'news'
                ? { backgroundColor: 'var(--rm-accent-soft)', borderColor: 'var(--rm-accent)', color: 'var(--rm-accent-text)' }
                : { backgroundColor: 'var(--rm-surface)', borderColor: 'var(--rm-border)', color: 'var(--rm-text-muted)' }
            }
          >
            <Newspaper className="h-3.5 w-3.5" /> Shipping News ({news?.signal_count ?? 0} alerts)
          </button>
        </div>

        {subTab === 'hazards' && (
          <div className="flex items-center gap-2 text-xs">
            <select value={sourceFilter} onChange={(e) => setSourceFilter(e.target.value)} className="rounded-lg border px-2.5 py-1.5 font-medium" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface)', color: 'var(--rm-text)' }}>
              <option value="">All sources</option>
              <option value="nasa_eonet">NASA EONET v3</option>
              <option value="usgs_earthquakes">USGS Earthquakes</option>
              <option value="gdacs_rss">GDACS (UN/EC)</option>
            </select>
            <select value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)} className="rounded-lg border px-2.5 py-1.5 font-medium" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface)', color: 'var(--rm-text)' }}>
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
        <div className="rm-card overflow-hidden rounded-2xl">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[780px] text-left text-xs">
              <thead className="border-b text-[11px] uppercase tracking-wider" style={{ borderColor: 'var(--rm-border)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text-subtle)' }}>
                <tr>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Event</th>
                  <th className="px-4 py-3">Source</th>
                  <th className="px-4 py-3">Observed</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y" style={{ borderColor: 'var(--rm-border)' }}>
                {filtered.slice(0, 50).map((ev) => {
                  const s = sevStyle(ev.severity);
                  return (
                    <tr key={ev.id}>
                      <td className="px-4 py-3">
                        <span className="rounded px-2 py-0.5 text-[10px] font-bold uppercase" style={{ backgroundColor: s.bg, color: s.color }}>{ev.severity}</span>
                      </td>
                      <td className="px-4 py-3">
                        <p className="font-bold" style={{ color: 'var(--rm-text)' }}>{ev.title}</p>
                        <p className="text-[11px] capitalize" style={{ color: 'var(--rm-text-muted)' }}>{ev.category.replace(/_/g, ' ')}{ev.region ? ` · ${ev.region}` : ''}</p>
                      </td>
                      <td className="px-4 py-3 font-medium" style={{ color: 'var(--rm-text-muted)' }}>{ev.source_name}</td>
                      <td className="px-4 py-3" style={{ color: 'var(--rm-text-subtle)' }}>{fmtTime(ev.event_time)}</td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-2">
                          <button onClick={() => onInvestigateHazard(ev)} className="rm-btn-primary inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-[11px] font-bold">
                            <Play className="h-3 w-3" /> Analyze
                          </button>
                          <a href={ev.source_url} target="_blank" rel="noreferrer" className="font-semibold underline" style={{ color: 'var(--rm-accent-text)' }}>
                            <ExternalLink className="h-3.5 w-3.5" />
                          </a>
                        </div>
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
                  <button onClick={() => onAnalyzeNews(item)} className="rm-btn-primary inline-flex items-center gap-1 rounded-md px-2.5 py-1.5 text-[11px] font-bold">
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
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {(weather?.ports || []).map((p) => {
            const isNormal = p.risk_level === 'normal';
            return (
              <div key={p.unlocode} className="rm-card rounded-xl p-4">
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
                <div className="rm-card-muted mt-3 grid grid-cols-3 gap-2 rounded-lg p-2.5 text-center text-xs">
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
    </div>
  );
}
