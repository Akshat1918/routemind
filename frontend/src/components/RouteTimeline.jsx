import { Anchor, ArrowDown, CheckCircle2, Plane, TrainFront, Truck, AlertTriangle } from 'lucide-react';
import NodeCodeBadge from './NodeCodeBadge.jsx';

function ModeIcon({ mode }) {
  if (mode === 'air') return <Plane className="h-3.5 w-3.5" />;
  if (mode === 'rail') return <TrainFront className="h-3.5 w-3.5" />;
  if (mode === 'road') return <Truck className="h-3.5 w-3.5" />;
  return <Anchor className="h-3.5 w-3.5" />;
}

/**
 * project44-inspired vertical multimodal route timeline comparing
 * disrupted legs vs. RouteMind's rerouted hops.
 */
export default function RouteTimeline({ option, previousRoute = [], blockedNodes = [], nodesByCode = {} }) {
  const legs = option?.legs || [];
  if (!legs.length) return null;
  const blocked = new Set(blockedNodes);

  return (
    <div className="space-y-2 rounded-xl border p-3" style={{ borderColor: 'var(--rm-border)', backgroundColor: 'var(--rm-surface-2)' }}>
      <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>
        <span className="inline-flex items-center gap-1">
          <CheckCircle2 className="h-3 w-3" style={{ color: 'var(--rm-emerald)' }} />
          Multimodal Itinerary ({legs.length} leg{legs.length > 1 ? 's' : ''})
        </span>
        <span>
          {option.total_transit_days}d · {Math.round(option.total_distance_km).toLocaleString()} km
        </span>
      </div>

      <div className="relative pl-5 space-y-2.5">
        <div
          className="absolute bottom-2 left-[7px] top-2 w-0.5 rounded-full"
          style={{ backgroundColor: 'var(--rm-border-strong)' }}
        />
        {legs.map((leg, i) => {
          const isOrigBlocked = blocked.has(leg.origin_code);
          const isDestBlocked = blocked.has(leg.dest_code);
          const isNew = previousRoute.length > 0 && !previousRoute.includes(leg.lane_id);
          const col = leg.mode === 'air' ? 'var(--rm-plum)' : leg.mode === 'rail' ? 'var(--rm-amber)' : 'var(--rm-accent)';
          return (
            <div key={`${leg.lane_id}-${i}`} className="relative text-[11px]">
              <span
                className="absolute -left-5 top-1 flex h-4 w-4 items-center justify-center rounded-full text-white shadow-sm"
                style={{ backgroundColor: col }}
              >
                <ModeIcon mode={leg.mode} />
              </span>
              <div className="flex flex-wrap items-center justify-between gap-1.5">
                <div className="flex flex-wrap items-center gap-1.5 font-semibold" style={{ color: 'var(--rm-text)' }}>
                  <NodeCodeBadge code={leg.origin_code} node={nodesByCode[leg.origin_code]} />
                  <ArrowDown className="h-3 w-3 -rotate-90 opacity-50" />
                  <NodeCodeBadge code={leg.dest_code} node={nodesByCode[leg.dest_code]} />
                  {isNew && (
                    <span className="rounded px-1.5 py-0.5 text-[9px] font-bold" style={{ backgroundColor: 'var(--rm-emerald-soft)', color: 'var(--rm-emerald)' }}>
                      REROUTED
                    </span>
                  )}
                  {(isOrigBlocked || isDestBlocked) && (
                    <span className="inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 text-[9px] font-bold" style={{ backgroundColor: 'var(--rm-rose-soft)', color: 'var(--rm-rose)' }}>
                      <AlertTriangle className="h-2.5 w-2.5" /> BLOCKED
                    </span>
                  )}
                </div>
                <span className="font-mono text-[10px]" style={{ color: 'var(--rm-text-muted)' }}>
                  {leg.mode.toUpperCase()} · {Math.round(leg.distance_km)} km · {Math.round(leg.transit_hours)}h
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
