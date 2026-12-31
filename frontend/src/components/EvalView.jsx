import { useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { FlaskConical, Play, ShieldCheck } from 'lucide-react';
import { runEvalBenchmark } from '../api/client.js';

function fmtUsd(val) {
  return `$${Number(val || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}`;
}

export default function EvalView({ theme = 'light' }) {
  const [result, setResult] = useState(null);
  const [running, setRunning] = useState(false);
  const [priority, setPriority] = useState('balanced');
  const [allowSplit, setAllowSplit] = useState(true);
  const [error, setError] = useState('');

  const handleRun = async () => {
    setRunning(true);
    setError('');
    try {
      setResult(await runEvalBenchmark({ priority, allow_split_shipments: allowSplit, max_retries: 2 }));
    } catch (err) {
      setError(err.message || 'Evaluation failed.');
    } finally {
      setRunning(false);
    }
  };

  const chartData = (result?.scenarios || []).map((s) => ({
    name: s.title.split('(')[0].trim().slice(0, 20),
    'Wait Baseline': Math.round(s.do_nothing_total_usd),
    'Naive Shortest': Math.round(s.naive_total_usd),
    RouteMind: Math.round(s.routemind_total_usd),
  }));

  const isDark = theme === 'dark';
  const gridColor = isDark ? '#302c26' : '#e0dad0';
  const axisColor = isDark ? '#c2bab0' : '#57524a';
  const tooltipBg = isDark ? '#1b1916' : '#ffffff';

  return (
    <div className="space-y-5">
      <div className="rm-card flex flex-wrap items-center justify-between gap-4 rounded-2xl p-5">
        <div>
          <div className="flex items-center gap-2">
            <FlaskConical className="h-5 w-5" style={{ color: 'var(--rm-accent)' }} />
            <h2 className="text-xl font-bold tracking-tight" style={{ color: 'var(--rm-text)' }}>Benchmarks (Safe Sandbox)</h2>
          </div>
          <p className="mt-1 text-xs" style={{ color: 'var(--rm-text-muted)' }}>
            Tests all 5 global disasters live vs. waiting around or naive shortest path—zero fake numbers, zero changes to your orders.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select value={priority} onChange={(e) => setPriority(e.target.value)} className="rounded-lg border px-2.5 py-2 text-xs font-semibold" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface)', color: 'var(--rm-text)' }}>
            <option value="balanced">Balanced</option>
            <option value="fastest">Fastest</option>
            <option value="cheapest">Cheapest</option>
            <option value="lowest_co2">Lowest CO₂e</option>
          </select>
          <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-semibold" style={{ color: 'var(--rm-text)' }}>
            <input type="checkbox" checked={allowSplit} onChange={(e) => setAllowSplit(e.target.checked)} style={{ accentColor: 'var(--rm-accent)' }} />
            Splits
          </label>
          <button onClick={handleRun} disabled={running} className="rm-btn-primary inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-bold disabled:opacity-50">
            <Play className="h-3.5 w-3.5" />
            {running ? 'Testing...' : 'Run Benchmark'}
          </button>
        </div>
      </div>

      {error && <div className="rounded-xl border px-4 py-3 text-xs font-semibold" style={{ backgroundColor: 'var(--rm-rose-soft)', borderColor: 'var(--rm-rose)', color: 'var(--rm-rose)' }}>{error}</div>}

      {!result && !running && (
        <div className="rm-card rounded-2xl border-dashed p-14 text-center">
          <ShieldCheck className="mx-auto h-10 w-10" style={{ color: 'var(--rm-text-subtle)' }} />
          <p className="mt-3 text-base font-bold" style={{ color: 'var(--rm-text)' }}>Click Run Benchmark to test RouteMind</p>
          <p className="mt-1 text-xs" style={{ color: 'var(--rm-text-muted)' }}>Takes less than 1 second to compute real results across all 5 scenarios.</p>
        </div>
      )}

      {result && (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rm-card rounded-2xl p-4">
              <p className="text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>Rule Safety Score</p>
              <p className="mt-1 text-2xl font-extrabold" style={{ color: 'var(--rm-emerald)' }}>{result.routemind_constraint_compliance_pct}%</p>
              <p className="mt-1 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>Naive shortest: {result.naive_constraint_compliance_pct}%</p>
            </div>
            <div className="rm-card rounded-2xl p-4">
              <p className="text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>Late Fines Avoided</p>
              <p className="mt-1 text-2xl font-extrabold" style={{ color: 'var(--rm-text)' }}>{fmtUsd(result.total_sla_saved_usd)}</p>
              <p className="mt-1 text-[11px]" style={{ color: 'var(--rm-emerald)' }}>{result.sla_save_rate_pct}% save rate</p>
            </div>
            <div className="rm-card rounded-2xl p-4">
              <p className="text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>Retries / Splits</p>
              <p className="mt-1 text-2xl font-extrabold" style={{ color: 'var(--rm-plum)' }}>{result.total_retry_attempts_used} / {result.total_split_plans_used}</p>
              <p className="mt-1 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>{result.shipments_evaluated} shipment checks</p>
            </div>
            <div className="rm-card rounded-2xl p-4">
              <p className="text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>Total Run Time</p>
              <p className="mt-1 text-2xl font-extrabold" style={{ color: 'var(--rm-accent-text)' }}>{Math.round(result.total_latency_ms)} ms</p>
              <p className="mt-1 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>{result.scenarios_evaluated} scenarios</p>
            </div>
          </div>

          <div className="rm-card rounded-2xl p-5">
            <h3 className="text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-text)' }}>Cost Comparison by Disaster (USD)</h3>
            <div className="mt-4 h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
                  <XAxis dataKey="name" stroke={axisColor} fontSize={11} />
                  <YAxis stroke={axisColor} fontSize={11} tickFormatter={(v) => `$${Math.round(v / 1000)}k`} />
                  <Tooltip contentStyle={{ backgroundColor: tooltipBg, borderColor: gridColor, borderRadius: '10px', fontSize: '12px' }} formatter={(v) => fmtUsd(v)} />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Bar dataKey="Wait Baseline" fill={isDark ? '#fb7185' : '#e11d48'} radius={[6, 6, 0, 0]} />
                  <Bar dataKey="Naive Shortest" fill={isDark ? '#fbbf24' : '#d97706'} radius={[6, 6, 0, 0]} />
                  <Bar dataKey="RouteMind" fill={isDark ? '#34d399' : '#0f766e'} radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
