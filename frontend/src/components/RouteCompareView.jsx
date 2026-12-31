import { useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ArrowRight, GitCompareArrows, Search } from 'lucide-react';
import { evaluateRoutesApi } from '../api/client.js';
import NodeCodeBadge from './NodeCodeBadge.jsx';

export default function RouteCompareView({ theme = 'light', nodes = [] }) {
  const [origin, setOrigin] = useState('INNSA');
  const [dest, setDest] = useState('USNYC');
  const [weight, setWeight] = useState(15);
  const [blockedNode, setBlockedNode] = useState('');
  const [cold, setCold] = useState(false);
  const [hazmat, setHazmat] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const nodesByCode = useMemo(() => {
    const m = {};
    nodes.forEach((n) => { m[n.code] = n; });
    return m;
  }, [nodes]);

  const handleCompare = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const res = await evaluateRoutesApi({
        origin_code: origin,
        dest_code: dest,
        weight_tonnes: Number(weight),
        sla_max_hours: 1000,
        budget_cap_usd: 250000,
        requires_cold_chain: cold,
        is_hazmat: hazmat,
        blocked_nodes: blockedNode ? [blockedNode] : [],
        priority: 'balanced',
        k_paths: 6,
      });
      setResult(res);
    } catch (err) {
      setError(err.message || 'Route evaluation failed.');
    } finally {
      setLoading(false);
    }
  };

  const isDark = theme === 'dark';
  const gridColor = isDark ? '#302c26' : '#cfc7b8';
  const axisColor = isDark ? '#c2bab0' : '#4f4a42';
  const chartData = (result?.options || []).slice(0, 5).map((o, idx) => ({
    name: `#${idx + 1} ${o.modes_used.join('+')}`,
    cost: Math.round(o.freight_cost_usd),
    days: o.total_transit_days,
    co2: Math.round(o.co2e_kg),
  }));

  return (
    <div className="space-y-5">
      <div>
        <h2 className="flex items-center gap-2 text-xl font-bold tracking-tight" style={{ color: 'var(--rm-text)' }}>
          <GitCompareArrows className="h-5 w-5" style={{ color: 'var(--rm-accent)' }} />
          Compare Routes (Any Port to Port)
        </h2>
        <p className="mt-1 text-xs" style={{ color: 'var(--rm-text-muted)' }}>
          Compare Ocean, Air, Rail &amp; Intermodal options side by side with official UK DEFRA/DESNZ CO₂e math—no disruption needed.
        </p>
      </div>

      <form onSubmit={handleCompare} className="rm-card grid gap-3 rounded-2xl p-4 sm:grid-cols-2 lg:grid-cols-6 items-end text-xs">
        <label className="space-y-1 font-semibold" style={{ color: 'var(--rm-text)' }}>
          From
          <select value={origin} onChange={(e) => setOrigin(e.target.value)} className="w-full rounded-lg border px-2.5 py-2" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}>
            {nodes.map((n) => <option key={n.code} value={n.code}>{n.code} · {n.name.replace(/^Port of /, '')}</option>)}
          </select>
        </label>
        <label className="space-y-1 font-semibold" style={{ color: 'var(--rm-text)' }}>
          To
          <select value={dest} onChange={(e) => setDest(e.target.value)} className="w-full rounded-lg border px-2.5 py-2" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}>
            {nodes.map((n) => <option key={n.code} value={n.code}>{n.code} · {n.name.replace(/^Port of /, '')}</option>)}
          </select>
        </label>
        <label className="space-y-1 font-semibold" style={{ color: 'var(--rm-text)' }}>
          Weight (tonnes)
          <input type="number" min="0.5" step="0.5" value={weight} onChange={(e) => setWeight(e.target.value)} className="w-full rounded-lg border px-2.5 py-2" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }} />
        </label>
        <label className="space-y-1 font-semibold" style={{ color: 'var(--rm-text)' }}>
          Avoid Hub (optional)
          <select value={blockedNode} onChange={(e) => setBlockedNode(e.target.value)} className="w-full rounded-lg border px-2.5 py-2" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}>
            <option value="">None</option>
            {nodes.map((n) => <option key={n.code} value={n.code}>{n.code} · {n.name.replace(/^Port of /, '')}</option>)}
          </select>
        </label>
        <div className="flex items-center gap-3 pb-2 font-semibold" style={{ color: 'var(--rm-text)' }}>
          <label className="inline-flex cursor-pointer items-center gap-1"><input type="checkbox" checked={cold} onChange={(e) => setCold(e.target.checked)} style={{ accentColor: 'var(--rm-accent)' }} /> Cold</label>
          <label className="inline-flex cursor-pointer items-center gap-1"><input type="checkbox" checked={hazmat} onChange={(e) => setHazmat(e.target.checked)} style={{ accentColor: 'var(--rm-rose)' }} /> Hazmat</label>
        </div>
        <button type="submit" disabled={loading} className="rm-btn-primary inline-flex items-center justify-center gap-1.5 rounded-xl px-4 py-2 font-bold disabled:opacity-50">
          <Search className="h-3.5 w-3.5" /> {loading ? 'Comparing...' : 'Compare'}
        </button>
      </form>

      {error && <div className="rounded-xl border px-4 py-3 text-xs font-semibold" style={{ backgroundColor: 'var(--rm-rose-soft)', borderColor: 'var(--rm-rose)', color: 'var(--rm-rose)' }}>{error}</div>}

      {result && (
        <>
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="rm-card rounded-2xl p-4">
              <p className="text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-text)' }}>Freight Cost (USD · MODEL)</p>
              <div className="mt-3 h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
                    <XAxis dataKey="name" stroke={axisColor} fontSize={10} />
                    <YAxis stroke={axisColor} fontSize={10} tickFormatter={(v) => `$${Math.round(v / 1000)}k`} />
                    <Tooltip contentStyle={{ backgroundColor: isDark ? '#1b1916' : '#fcfaf6', borderColor: gridColor, fontSize: '12px' }} />
                    <Bar dataKey="cost" fill={isDark ? '#2dd4bf' : '#0f766e'} radius={[5, 5, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
            <div className="rm-card rounded-2xl p-4">
              <p className="text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-text)' }}>Emissions (kg CO₂e · UK DEFRA REF)</p>
              <div className="mt-3 h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
                    <XAxis dataKey="name" stroke={axisColor} fontSize={10} />
                    <YAxis stroke={axisColor} fontSize={10} tickFormatter={(v) => `${Math.round(v / 1000)}t`} />
                    <Tooltip contentStyle={{ backgroundColor: isDark ? '#1b1916' : '#fcfaf6', borderColor: gridColor, fontSize: '12px' }} />
                    <Bar dataKey="co2" fill={isDark ? '#c084fc' : '#7e22ce'} radius={[5, 5, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            {result.options.map((o, idx) => (
              <div key={o.option_id} className="rm-card rounded-2xl p-4 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded px-2 py-0.5 text-[10px] font-extrabold uppercase" style={{ backgroundColor: idx === 0 ? 'var(--rm-emerald-soft)' : 'var(--rm-surface-2)', color: idx === 0 ? 'var(--rm-emerald)' : 'var(--rm-text-muted)' }}>
                    {idx === 0 ? '★ Recommended' : `Option #${idx + 1}`} · {o.modes_used.join(' + ')}
                  </span>
                  <span className="rounded px-2 py-0.5 text-[10px] font-bold" style={{ backgroundColor: o.constraints.all_passed ? 'var(--rm-emerald-soft)' : 'var(--rm-rose-soft)', color: o.constraints.all_passed ? 'var(--rm-emerald)' : 'var(--rm-rose)' }}>
                    {o.constraints.all_passed ? 'PASS' : 'FLAGGED'}
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-1 font-mono text-xs font-semibold" style={{ color: 'var(--rm-text)' }}>
                  {o.node_path.map((c, i) => (
                    <span key={`${c}-${i}`} className="inline-flex items-center gap-1">
                      <NodeCodeBadge code={c} nodesByCode={nodesByCode} />
                      {i < o.node_path.length - 1 && <ArrowRight className="h-3 w-3 opacity-50" />}
                    </span>
                  ))}
                </div>
                <div className="rm-card-muted grid grid-cols-4 gap-2 rounded-xl p-2 text-center text-[11px]">
                  <div><p className="text-[9px]" style={{ color: 'var(--rm-text-subtle)' }}>Cost</p><p className="font-bold">${Math.round(o.freight_cost_usd).toLocaleString()}</p></div>
                  <div><p className="text-[9px]" style={{ color: 'var(--rm-text-subtle)' }}>Time</p><p className="font-bold">{o.total_transit_days}d</p></div>
                  <div><p className="text-[9px]" style={{ color: 'var(--rm-text-subtle)' }}>Distance</p><p className="font-bold">{Math.round(o.total_distance_km).toLocaleString()} km</p></div>
                  <div><p className="text-[9px]" style={{ color: 'var(--rm-text-subtle)' }}>CO₂e</p><p className="font-bold">{Math.round(o.co2e_kg).toLocaleString()} kg</p></div>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
