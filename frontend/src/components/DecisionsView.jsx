import { useEffect, useState } from 'react';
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
import {
  CheckCircle2,
  Copy,
  Download,
  RotateCcw,
  Send,
  ShieldAlert,
  ShieldCheck,
  Webhook,
  XCircle,
} from 'lucide-react';
import { dispatchRunWebhook, previewRunWebhook, runAuditUrl } from '../api/client.js';
import RouteTimeline from './RouteTimeline.jsx';

function fmtUsd(val) {
  return `$${Number(val || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}`;
}

export default function DecisionsView({
  theme = 'light',
  nodes = [],
  activeRun,
  busyAction,
  onApprove,
  onReject,
  onRollback,
}) {
  const nodesByCode = Object.fromEntries(nodes.map((n) => [n.code, n]));
  const [whFormat, setWhFormat] = useState('slack');
  const [whPreview, setWhPreview] = useState(null);
  const [whUrl, setWhUrl] = useState('');
  const [whResult, setWhResult] = useState(null);
  const [whBusy, setWhBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!activeRun?.id) return;
    previewRunWebhook(activeRun.id, whFormat)
      .then(setWhPreview)
      .catch(() => setWhPreview(null));
  }, [activeRun?.id, activeRun?.status, whFormat]);

  if (!activeRun) {
    return (
      <div className="rm-card rounded-2xl border-dashed p-16 text-center">
        <ShieldCheck className="mx-auto h-10 w-10" style={{ color: 'var(--rm-text-subtle)' }} />
        <p className="mt-3 text-base font-bold" style={{ color: 'var(--rm-text)' }}>No decision to review yet</p>
        <p className="mt-1 text-xs" style={{ color: 'var(--rm-text-muted)' }}>
          Go to <strong>Map &amp; Agents</strong> and click a disruption button first—your cost comparison and approval controls will appear here.
        </p>
      </div>
    );
  }

  const recs = activeRun.recommendations || [];
  const chartData = recs.map((r) => ({
    name: r.shipment_id,
    'If We Wait (Baseline + Fine)': Math.round(r.baseline_cost_usd + r.baseline_sla_penalty_usd),
    'With RouteMind': Math.round(r.recommended_cost_usd + r.recommended_sla_penalty_usd),
  }));

  const isDark = theme === 'dark';
  const gridColor = isDark ? '#302c26' : '#e0dad0';
  const axisColor = isDark ? '#c2bab0' : '#57524a';
  const tooltipBg = isDark ? '#1b1916' : '#ffffff';

  return (
    <div className="space-y-5">
      <div className="rm-card flex flex-wrap items-start justify-between gap-4 rounded-2xl p-5">
        <div className="space-y-1.5 max-w-3xl">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs font-bold" style={{ color: 'var(--rm-accent-text)' }}>{activeRun.id}</span>
            <span className="rounded px-2 py-0.5 text-[10px] font-bold uppercase" style={{ backgroundColor: 'var(--rm-emerald-soft)', color: 'var(--rm-emerald)' }}>
              {activeRun.source_badge}
            </span>
            <span className="rounded px-2 py-0.5 text-[10px] font-bold uppercase" style={{ backgroundColor: activeRun.status === 'awaiting_approval' ? 'var(--rm-amber-soft)' : 'var(--rm-accent-soft)', color: activeRun.status === 'awaiting_approval' ? 'var(--rm-amber)' : 'var(--rm-accent-text)' }}>
              {activeRun.status.replace('_', ' ')}
            </span>
          </div>
          <h2 className="text-xl font-bold tracking-tight" style={{ color: 'var(--rm-text)' }}>{activeRun.title}</h2>
          <p className="text-xs leading-relaxed" style={{ color: 'var(--rm-text-muted)' }}>{activeRun.executive_summary}</p>
          {activeRun.hitl_reason && (
            <p className="mt-2 inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs font-semibold" style={{ backgroundColor: 'var(--rm-amber-soft)', borderColor: 'var(--rm-amber)', color: 'var(--rm-amber)' }}>
              <ShieldAlert className="h-4 w-4 shrink-0" />
              Needs your approval: {activeRun.hitl_reason}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {activeRun.status === 'awaiting_approval' && (
            <>
              <button
                disabled={busyAction}
                onClick={() => onApprove(activeRun.id)}
                className="rm-btn-primary inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold disabled:opacity-50"
              >
                <CheckCircle2 className="h-4 w-4" /> Approve &amp; Reroute
              </button>
              <button
                disabled={busyAction}
                onClick={() => onReject(activeRun.id)}
                className="inline-flex items-center gap-1.5 rounded-lg border px-4 py-2 text-xs font-bold disabled:opacity-50"
                style={{ backgroundColor: 'var(--rm-rose-soft)', borderColor: 'var(--rm-rose)', color: 'var(--rm-rose)' }}
              >
                <XCircle className="h-4 w-4" /> Reject
              </button>
            </>
          )}
          {activeRun.status === 'executed' && (
            <button
              disabled={busyAction}
              onClick={() => onRollback(activeRun.id)}
              className="inline-flex items-center gap-1.5 rounded-lg border px-4 py-2 text-xs font-bold disabled:opacity-50"
              style={{ backgroundColor: 'var(--rm-plum-soft)', borderColor: 'var(--rm-plum)', color: 'var(--rm-plum)' }}
            >
              <RotateCcw className="h-4 w-4" /> Undo / Rollback
            </button>
          )}
          <a
            href={runAuditUrl(activeRun.id)}
            className="inline-flex items-center gap-1.5 rounded-lg border px-4 py-2 text-xs font-semibold"
            style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}
          >
            <Download className="h-4 w-4" /> Download Report (.md)
          </a>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rm-card rounded-2xl p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>Cargo Value at Risk</p>
          <p className="mt-1 text-2xl font-extrabold" style={{ color: 'var(--rm-text)' }}>{fmtUsd(activeRun.blast_radius?.cargo_value_at_risk_usd)}</p>
          <p className="mt-1 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>{activeRun.total_shipments_impacted} order(s) affected</p>
        </div>
        <div className="rm-card rounded-2xl p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>Late Fines Avoided</p>
          <p className="mt-1 text-2xl font-extrabold" style={{ color: 'var(--rm-emerald)' }}>{fmtUsd(activeRun.total_sla_saved_usd)}</p>
          <p className="mt-1 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>Compared to doing nothing</p>
        </div>
        <div className="rm-card rounded-2xl p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>New Freight Cost</p>
          <p className="mt-1 text-2xl font-extrabold" style={{ color: 'var(--rm-accent-text)' }}>{fmtUsd(activeRun.total_recommended_cost_usd)}</p>
          <p className="mt-1 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>Old base: {fmtUsd(activeRun.total_baseline_cost_usd)} (MODEL)</p>
        </div>
        <div className="rm-card rounded-2xl p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>CO₂e Change</p>
          <p className="mt-1 text-2xl font-extrabold" style={{ color: activeRun.total_co2e_delta_kg > 0 ? 'var(--rm-amber)' : 'var(--rm-emerald)' }}>
            {activeRun.total_co2e_delta_kg >= 0 ? '+' : ''}{Math.round(activeRun.total_co2e_delta_kg).toLocaleString()} kg
          </p>
          <p className="mt-1 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>Official UK DEFRA factors (REF)</p>
        </div>
      </div>

      {/* Cost Chart */}
      {chartData.length > 0 && (
        <div className="rm-card rounded-2xl p-5">
          <h3 className="text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-text)' }}>
            Total Cost Comparison — Waiting vs. RouteMind (USD)
          </h3>
          <div className="mt-4 h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
                <XAxis dataKey="name" stroke={axisColor} fontSize={11} />
                <YAxis stroke={axisColor} fontSize={11} tickFormatter={(v) => `$${Math.round(v / 1000)}k`} />
                <Tooltip contentStyle={{ backgroundColor: tooltipBg, borderColor: gridColor, borderRadius: '10px', fontSize: '12px' }} formatter={(v) => fmtUsd(v)} />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Bar dataKey="If We Wait (Baseline + Fine)" fill={isDark ? '#fb7185' : '#e11d48'} radius={[6, 6, 0, 0]} />
                <Bar dataKey="With RouteMind" fill={isDark ? '#34d399' : '#0f766e'} radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Per-Shipment Cards */}
      <div className="grid min-w-0 gap-4 lg:grid-cols-2">
        {recs.map((r) => {
          const checks =
            r.selected_strategy === 'split_shipment' && r.split_plan
              ? r.split_plan.constraints.checks
              : r.selected_option?.constraints.checks || [];
          return (
            <div key={r.shipment_id} className="rm-card min-w-0 rounded-2xl p-4 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-mono text-xs font-bold" style={{ color: 'var(--rm-accent-text)' }}>{r.shipment_id}</span>
                    <span className="rounded px-1.5 py-0.5 text-[10px] font-semibold" style={{ backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text-muted)' }}>
                      {r.origin_code} → {r.dest_code}
                    </span>
                    <span className="rounded px-1.5 py-0.5 text-[10px] font-bold capitalize" style={{ backgroundColor: 'var(--rm-plum-soft)', color: 'var(--rm-plum)' }}>
                      {r.selected_strategy.replace('_', ' ')}
                    </span>
                  </div>
                  <h4 className="mt-1 text-sm font-bold" style={{ color: 'var(--rm-text)' }}>{r.reference_name}</h4>
                </div>
                <span className="rounded px-2 py-0.5 text-[10px] font-bold uppercase" style={{ backgroundColor: r.all_constraints_passed ? 'var(--rm-emerald-soft)' : 'var(--rm-amber-soft)', color: r.all_constraints_passed ? 'var(--rm-emerald)' : 'var(--rm-amber)' }}>
                  {r.all_constraints_passed ? 'SAFE' : 'REVIEW'}
                </span>
              </div>

              <div className="rm-card-muted grid grid-cols-3 gap-2 rounded-xl p-2.5 text-center text-xs">
                <div>
                  <p className="text-[10px] font-semibold" style={{ color: 'var(--rm-text-subtle)' }}>New Cost</p>
                  <p className="font-bold" style={{ color: 'var(--rm-text)' }}>{fmtUsd(r.recommended_cost_usd)}</p>
                </div>
                <div>
                  <p className="text-[10px] font-semibold" style={{ color: 'var(--rm-text-subtle)' }}>Fine Avoided</p>
                  <p className="font-bold" style={{ color: 'var(--rm-emerald)' }}>{fmtUsd(r.sla_saved_usd)}</p>
                </div>
                <div>
                  <p className="text-[10px] font-semibold" style={{ color: 'var(--rm-text-subtle)' }}>CO₂e Change</p>
                  <p className="font-bold" style={{ color: 'var(--rm-amber)' }}>{r.co2e_delta_kg >= 0 ? '+' : ''}{Math.round(r.co2e_delta_kg).toLocaleString()} kg</p>
                </div>
              </div>

              <p className="text-xs leading-relaxed" style={{ color: 'var(--rm-text-muted)' }}>
                {r.selected_strategy === 'split_shipment' && r.split_plan
                  ? r.split_plan.rationale
                  : r.selected_option
                  ? `${r.selected_option.label} (${r.selected_option.total_transit_days} days · ${Math.round(r.selected_option.total_distance_km).toLocaleString()} km)`
                  : r.arbiter_verdict}
              </p>

              {/* project44-style Vertical Multimodal Route Timeline */}
              {r.selected_strategy === 'split_shipment' && r.split_plan ? (
                <div className="space-y-2">
                  <RouteTimeline option={r.split_plan.urgent_option} previousRoute={r.previous_route} blockedNodes={activeRun.blocked_nodes || []} nodesByCode={nodesByCode} />
                  <RouteTimeline option={r.split_plan.bulk_option} previousRoute={r.previous_route} blockedNodes={activeRun.blocked_nodes || []} nodesByCode={nodesByCode} />
                </div>
              ) : (
                r.selected_option && (
                  <RouteTimeline option={r.selected_option} previousRoute={r.previous_route} blockedNodes={activeRun.blocked_nodes || []} nodesByCode={nodesByCode} />
                )
              )}

              <div className="flex flex-wrap gap-1.5">
                {checks.map((c) => (
                  <span
                    key={c.rule}
                    title={c.detail}
                    className="rounded px-2 py-0.5 text-[10px] font-bold"
                    style={{
                      backgroundColor: c.passed ? 'var(--rm-emerald-soft)' : 'var(--rm-rose-soft)',
                      color: c.passed ? 'var(--rm-emerald)' : 'var(--rm-rose)',
                    }}
                  >
                    {c.passed ? '✓' : '✕'} {c.rule.replace(/_/g, ' ')}
                  </span>
                ))}
              </div>
            </div>
          );
        })}
      </div>

      {/* Outbound Alert Webhook Dispatch & Preview */}
      <div className="rm-card min-w-0 rounded-2xl p-4 sm:p-5 space-y-3 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-text)' }}>
            <Webhook className="h-4 w-4 shrink-0" style={{ color: 'var(--rm-accent)' }} />
            Outbound Ops Alert Webhook
          </h3>
          <div className="flex flex-wrap items-center gap-1.5">
            {['slack', 'discord', 'generic'].map((f) => (
              <button
                key={f}
                onClick={() => setWhFormat(f)}
                className="rounded-md border px-2.5 py-1 text-[10px] font-bold uppercase"
                style={
                  whFormat === f
                    ? { backgroundColor: 'var(--rm-accent-soft)', borderColor: 'var(--rm-accent)', color: 'var(--rm-accent-text)' }
                    : { backgroundColor: 'var(--rm-surface-2)', borderColor: 'var(--rm-border)', color: 'var(--rm-text-muted)' }
                }
              >
                {f}
              </button>
            ))}
            <button
              onClick={() => {
                navigator.clipboard?.writeText(JSON.stringify(whPreview || {}, null, 2));
                setCopied(true);
                setTimeout(() => setCopied(false), 1600);
              }}
              className="inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-[10px] font-bold"
              style={{ borderColor: 'var(--rm-border-strong)', color: 'var(--rm-text)' }}
            >
              <Copy className="h-3 w-3" /> {copied ? 'Copied!' : 'Copy JSON'}
            </button>
          </div>
        </div>

        {whPreview && (
          <pre className="rm-card-muted max-h-40 w-full max-w-full overflow-auto rounded-xl p-3 font-mono text-[10px]" style={{ color: 'var(--rm-text)' }}>
            {JSON.stringify(whPreview, null, 2)}
          </pre>
        )}

        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!whUrl.trim()) return;
            setWhBusy(true);
            setWhResult(null);
            try {
              setWhResult(await dispatchRunWebhook(activeRun.id, { webhook_url: whUrl.trim(), format: whFormat }));
            } catch (err) {
              setWhResult({ sent: false, detail: err.message });
            } finally {
              setWhBusy(false);
            }
          }}
          className="flex flex-col gap-2 sm:flex-row"
        >
          <input
            type="url"
            value={whUrl}
            onChange={(e) => setWhUrl(e.target.value)}
            placeholder="Optional: paste a real public https:// Slack/Discord webhook URL..."
            className="flex-1 rounded-xl border px-3 py-2 font-medium focus:outline-none"
            style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}
          />
          <button
            type="submit"
            disabled={whBusy || !whUrl.trim()}
            className="rm-btn-primary inline-flex items-center justify-center gap-1.5 rounded-xl px-4 py-2 font-bold disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" /> {whBusy ? 'Sending...' : 'Send Alert'}
          </button>
        </form>
        {whResult && (
          <p className="font-semibold" style={{ color: whResult.sent ? 'var(--rm-emerald)' : 'var(--rm-rose)' }}>
            {whResult.detail}
          </p>
        )}
      </div>
    </div>
  );
}
