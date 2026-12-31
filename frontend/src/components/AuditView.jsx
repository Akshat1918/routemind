import { History, ShieldCheck } from 'lucide-react';

function fmtTime(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString();
}

export default function AuditView({ runs = [], auditLog = [], onSelectRun }) {
  return (
    <div className="grid min-w-0 gap-5 lg:grid-cols-2">
      <section className="rm-card min-w-0 rounded-2xl p-4">
        <h3 className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-text)' }}>
          <History className="h-4 w-4" style={{ color: 'var(--rm-accent)' }} />
          Past Runs ({runs.length})
        </h3>
        <div className="mt-3 space-y-2 max-h-[540px] overflow-y-auto pr-1">
          {runs.length === 0 ? (
            <p className="py-10 text-center text-xs" style={{ color: 'var(--rm-text-subtle)' }}>No runs yet. Try Suez Canal Blockage on the home map!</p>
          ) : (
            runs.map((r) => (
              <button
                key={r.id}
                onClick={() => onSelectRun(r.id)}
                className="rm-card-muted w-full rounded-xl p-3 text-left transition hover:opacity-85"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] font-bold" style={{ color: 'var(--rm-accent-text)' }}>{r.id}</span>
                  <span className="rounded px-2 py-0.5 text-[10px] font-bold uppercase" style={{ backgroundColor: 'var(--rm-surface)', color: 'var(--rm-text-muted)' }}>
                    {r.status.replace('_', ' ')}
                  </span>
                </div>
                <p className="mt-1 text-xs font-bold" style={{ color: 'var(--rm-text)' }}>{r.title}</p>
                <p className="mt-1 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>
                  {r.total_shipments_impacted} order(s) · <span style={{ color: 'var(--rm-emerald)' }} className="font-bold">Saved ${Math.round(r.total_sla_saved_usd).toLocaleString()}</span>
                </p>
              </button>
            ))
          )}
        </div>
      </section>

      <section className="rm-card min-w-0 rounded-2xl p-4">
        <h3 className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-text)' }}>
          <ShieldCheck className="h-4 w-4" style={{ color: 'var(--rm-emerald)' }} />
          Action Log ({auditLog.length})
        </h3>
        <div className="mt-3 space-y-2 max-h-[540px] overflow-y-auto pr-1">
          {auditLog.length === 0 ? (
            <p className="py-10 text-center text-xs" style={{ color: 'var(--rm-text-subtle)' }}>No actions recorded yet.</p>
          ) : (
            auditLog.map((ev) => (
              <div key={ev.id} className="rm-card-muted rounded-xl p-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[10px] font-bold uppercase" style={{ color: 'var(--rm-emerald)' }}>{ev.event_type}</span>
                  <span className="text-[10px]" style={{ color: 'var(--rm-text-subtle)' }}>{fmtTime(ev.created_at)}</span>
                </div>
                <p className="mt-1 font-medium" style={{ color: 'var(--rm-text)' }}>{ev.detail}</p>
                <p className="mt-1 text-[10px]" style={{ color: 'var(--rm-text-subtle)' }}>Run {ev.run_id} · By {ev.actor}</p>
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  );
}
