import { useMemo, useState } from 'react';
import { ArrowRight, Factory, Network, Zap } from 'lucide-react';

export default function BomGraphView({ nodes = [], dependencies = [], onSimulateNodeOutage }) {
  const [selectedCode, setSelectedCode] = useState('SUP-TWN');

  const nodesByCode = useMemo(() => {
    const m = {};
    nodes.forEach((n) => { m[n.code] = n; });
    return m;
  }, [nodes]);

  // BFS downstream cascade from selected node
  const { impactedNodes, impactedDeps, totalDailyDowntime } = useMemo(() => {
    if (!selectedCode) return { impactedNodes: new Set(), impactedDeps: [], totalDailyDowntime: 0 };
    const adj = {};
    dependencies.forEach((d) => {
      (adj[d.upstream_code] ||= []).push(d);
    });
    const visNodes = new Set([selectedCode]);
    const queue = [selectedCode];
    const hitDeps = [];
    while (queue.length) {
      const curr = queue.shift();
      for (const dep of adj[curr] || []) {
        hitDeps.push(dep);
        if (!visNodes.has(dep.downstream_code)) {
          visNodes.add(dep.downstream_code);
          queue.push(dep.downstream_code);
        }
      }
    }
    return {
      impactedNodes: visNodes,
      impactedDeps: hitDeps,
      totalDailyDowntime: hitDeps.reduce((acc, d) => acc + (d.daily_downtime_cost_usd || 0), 0),
    };
  }, [selectedCode, dependencies]);

  const chainNodeCodes = useMemo(() => {
    const set = new Set();
    dependencies.forEach((d) => { set.add(d.upstream_code); set.add(d.downstream_code); });
    return [...set];
  }, [dependencies]);

  const columns = useMemo(() => {
    const suppliers = [];
    const hubs = [];
    const downstream = [];
    chainNodeCodes.forEach((code) => {
      const n = nodesByCode[code];
      if (!n) return;
      if (n.node_type === 'supplier') suppliers.push(n);
      else if (n.node_type === 'factory' || n.node_type === 'dc') downstream.push(n);
      else hubs.push(n);
    });
    return [
      { title: 'Tier-2 Suppliers', items: suppliers, color: 'var(--rm-amber)' },
      { title: 'Ports & Transit Hubs', items: hubs, color: 'var(--rm-accent-text)' },
      { title: 'Factories & Regional DCs', items: downstream, color: 'var(--rm-plum)' },
    ];
  }, [chainNodeCodes, nodesByCode]);

  return (
    <div className="space-y-5">
      <div className="rm-card flex flex-wrap items-center justify-between gap-4 rounded-2xl p-5">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-bold tracking-tight" style={{ color: 'var(--rm-text)' }}>
            <Network className="h-5 w-5" style={{ color: 'var(--rm-accent)' }} />
            Multi-Tier Supply Chain (BOM Impact)
          </h2>
          <p className="mt-1 text-xs" style={{ color: 'var(--rm-text-muted)' }}>
            Click any supplier, port, or hub below to trace the downstream factory domino effect &amp; daily downtime exposure (Resilinc-style mapping).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="rounded-xl px-4 py-2 text-right" style={{ backgroundColor: 'var(--rm-rose-soft)' }}>
            <p className="text-[10px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-rose)' }}>Downstream Downtime / Day</p>
            <p className="text-lg font-extrabold" style={{ color: 'var(--rm-rose)' }}>${Math.round(totalDailyDowntime).toLocaleString()}</p>
          </div>
          {nodesByCode[selectedCode] && onSimulateNodeOutage && (
            <button
              onClick={() => onSimulateNodeOutage(nodesByCode[selectedCode])}
              className="inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-bold text-white"
              style={{ backgroundColor: 'var(--rm-rose)' }}
            >
              <Zap className="h-3.5 w-3.5" /> Simulate {selectedCode} Outage
            </button>
          )}
        </div>
      </div>

      {/* Resilinc-style Single-Point-of-Failure Bottleneck Summary Callout */}
      {(() => {
        const totals = {};
        dependencies.forEach((d) => {
          totals[d.upstream_code] = (totals[d.upstream_code] || 0) + (d.daily_downtime_cost_usd || 0);
        });
        const top = Object.entries(totals).sort((a, b) => b[1] - a[1])[0];
        if (!top) return null;
        const [topCode, topCost] = top;
        const topNode = nodesByCode[topCode];
        return (
          <button
            onClick={() => setSelectedCode(topCode)}
            className="rm-card flex w-full flex-wrap items-center justify-between gap-3 rounded-2xl border-l-4 p-4 text-left transition hover:opacity-95"
            style={{ borderLeftColor: 'var(--rm-rose)' }}
          >
            <div className="space-y-0.5">
              <p className="text-[10px] font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-rose)' }}>
                Top Bottleneck Detected (Single Point of Failure)
              </p>
              <p className="text-sm font-bold" style={{ color: 'var(--rm-text)' }}>
                <span className="font-mono" style={{ color: 'var(--rm-accent-text)' }}>{topCode}</span> · {topNode?.name || topCode} carries the highest direct downstream exposure.
              </p>
            </div>
            <span className="rounded-xl px-3 py-1.5 font-mono text-xs font-extrabold" style={{ backgroundColor: 'var(--rm-rose-soft)', color: 'var(--rm-rose)' }}>
              ${Math.round(topCost).toLocaleString()}/day risk
            </span>
          </button>
        );
      })()}

      {/* Interactive 3-Column Tier Flow */}
      <div className="grid min-w-0 gap-4 lg:grid-cols-3">
        {columns.map((col) => (
          <div key={col.title} className="rm-card rounded-2xl p-4 space-y-2.5">
            <h3 className="text-[11px] font-extrabold uppercase tracking-wider" style={{ color: col.color }}>
              {col.title} ({col.items.length})
            </h3>
            <div className="space-y-2">
              {col.items.map((n) => {
                const isRoot = n.code === selectedCode;
                const isHit = impactedNodes.has(n.code);
                return (
                  <button
                    key={n.code}
                    onClick={() => setSelectedCode(n.code)}
                    className="w-full rounded-xl border p-3 text-left transition hover:opacity-90"
                    style={
                      isRoot
                        ? { backgroundColor: 'var(--rm-rose-soft)', borderColor: 'var(--rm-rose)' }
                        : isHit
                        ? { backgroundColor: 'var(--rm-amber-soft)', borderColor: 'var(--rm-amber)' }
                        : { backgroundColor: 'var(--rm-surface-2)', borderColor: 'var(--rm-border)' }
                    }
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-bold" style={{ color: isRoot ? 'var(--rm-rose)' : 'var(--rm-accent-text)' }}>{n.code}</span>
                      {isRoot ? (
                        <span className="rounded px-1.5 py-0.5 text-[9px] font-bold uppercase text-white" style={{ backgroundColor: 'var(--rm-rose)' }}>Selected</span>
                      ) : isHit ? (
                        <span className="rounded px-1.5 py-0.5 text-[9px] font-bold uppercase" style={{ backgroundColor: 'var(--rm-surface)', color: 'var(--rm-amber)' }}>Impacted</span>
                      ) : null}
                    </div>
                    <p className="mt-1 flex items-center gap-1.5 text-xs font-bold" style={{ color: 'var(--rm-text)' }}>
                      {n.node_type === 'factory' && <Factory className="h-3.5 w-3.5" />}
                      {n.name}
                    </p>
                    <p className="text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>{n.country}</p>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>

      {/* Cascading Component Links */}
      <div className="rm-card overflow-hidden rounded-2xl">
        <div className="border-b px-4 py-3 text-xs font-extrabold uppercase tracking-wider" style={{ borderColor: 'var(--rm-border)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}>
          Affected Dependency Links from {selectedCode} ({impactedDeps.length})
        </div>
        {impactedDeps.length === 0 ? (
          <p className="px-4 py-8 text-center text-xs" style={{ color: 'var(--rm-text-muted)' }}>
            {selectedCode} is a terminal downstream node (no dependent hubs downstream).
          </p>
        ) : (
          <div className="divide-y" style={{ borderColor: 'var(--rm-border)' }}>
            {impactedDeps.map((d) => (
              <div key={d.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono font-bold" style={{ color: 'var(--rm-accent-text)' }}>{d.upstream_code}</span>
                  <ArrowRight className="h-3.5 w-3.5 opacity-50" />
                  <span className="font-mono font-bold" style={{ color: 'var(--rm-text)' }}>{d.downstream_code}</span>
                  <span className="font-semibold" style={{ color: 'var(--rm-text)' }}>{d.component_name}</span>
                </div>
                <div className="flex items-center gap-3">
                  <span className="rounded px-2 py-0.5 text-[10px] font-bold uppercase" style={{ backgroundColor: d.criticality === 'critical' ? 'var(--rm-rose-soft)' : 'var(--rm-amber-soft)', color: d.criticality === 'critical' ? 'var(--rm-rose)' : 'var(--rm-amber)' }}>
                    {d.criticality}
                  </span>
                  <span className="font-mono font-bold" style={{ color: 'var(--rm-rose)' }}>
                    ${Math.round(d.daily_downtime_cost_usd).toLocaleString()}/day
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
