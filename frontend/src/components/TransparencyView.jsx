import { useEffect, useState } from 'react';
import { BookOpen, ExternalLink, Info, ShieldCheck } from 'lucide-react';
import { fetchTransparency } from '../api/client.js';

function badgeStyle(badge) {
  if (badge === 'LIVE') return { bg: 'var(--rm-emerald-soft)', color: 'var(--rm-emerald)' };
  if (badge === 'REF') return { bg: 'var(--rm-accent-soft)', color: 'var(--rm-accent-text)' };
  if (badge === 'USER') return { bg: 'var(--rm-plum-soft)', color: 'var(--rm-plum)' };
  return { bg: 'var(--rm-amber-soft)', color: 'var(--rm-amber)' };
}

export default function TransparencyView() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    fetchTransparency().then(setData).catch((err) => setError(err.message));
  }, []);

  if (error) return <div className="rounded-xl border p-4 text-xs font-semibold" style={{ backgroundColor: 'var(--rm-rose-soft)', borderColor: 'var(--rm-rose)', color: 'var(--rm-rose)' }}>{error}</div>;
  if (!data) return <div className="rm-card h-48 animate-pulse rounded-2xl" />;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="flex items-center gap-2 text-xl font-bold tracking-tight" style={{ color: 'var(--rm-text)' }}>
          <BookOpen className="h-5 w-5" style={{ color: 'var(--rm-accent)' }} /> Data Sources &amp; Honesty
        </h2>
        <p className="mt-1 text-xs" style={{ color: 'var(--rm-text-muted)' }}>
          Every single number in RouteMind tells you exactly where it came from.
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {Object.entries(data.badge_legend).map(([badge, desc]) => {
          const st = badgeStyle(badge);
          return (
            <div key={badge} className="rm-card rounded-2xl p-4">
              <span className="inline-block rounded px-2 py-0.5 text-[10px] font-bold" style={{ backgroundColor: st.bg, color: st.color }}>{badge}</span>
              <p className="mt-2 text-xs leading-relaxed" style={{ color: 'var(--rm-text-muted)' }}>{desc}</p>
            </div>
          );
        })}
      </div>

      <section className="rm-card overflow-hidden rounded-2xl">
        <div className="border-b px-4 py-3 text-xs font-extrabold uppercase tracking-wider" style={{ borderColor: 'var(--rm-border)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}>
          Free Live Public APIs
        </div>
        <div className="divide-y" style={{ borderColor: 'var(--rm-border)' }}>
          {data.live_apis.map((api) => (
            <div key={api.name} className="flex flex-wrap items-start justify-between gap-3 px-4 py-3 text-xs">
              <div className="max-w-3xl">
                <p className="font-bold" style={{ color: 'var(--rm-text)' }}>
                  {api.name}{' '}
                  <span className="ml-1.5 rounded px-1.5 py-0.5 text-[9px] font-bold" style={{ backgroundColor: 'var(--rm-emerald-soft)', color: 'var(--rm-emerald)' }}>LIVE</span>
                </p>
                <p className="mt-0.5" style={{ color: 'var(--rm-text-muted)' }}>{api.description}</p>
              </div>
              <a href={api.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-semibold underline" style={{ color: 'var(--rm-accent-text)' }}>
                Open API <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          ))}
        </div>
      </section>

      <section className="rm-card min-w-0 overflow-hidden rounded-2xl">
        <div className="border-b px-4 py-3 text-xs font-extrabold uppercase tracking-wider" style={{ borderColor: 'var(--rm-border)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}>
          Official CO₂e Math (UK DEFRA/DESNZ 2024/2025)
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-xs">
            <thead className="text-[11px] uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>
              <tr>
                <th className="px-4 py-2.5">Mode</th>
                <th className="px-4 py-2.5 text-right">g CO₂e / tonne-km</th>
                <th className="px-4 py-2.5">Notes</th>
                <th className="px-4 py-2.5 text-right">Source</th>
              </tr>
            </thead>
            <tbody className="divide-y" style={{ borderColor: 'var(--rm-border)' }}>
              {data.emission_factors.map((ef) => (
                <tr key={ef.mode}>
                  <td className="px-4 py-2.5 font-bold capitalize" style={{ color: 'var(--rm-text)' }}>{ef.mode}</td>
                  <td className="px-4 py-2.5 text-right font-mono font-bold" style={{ color: 'var(--rm-accent-text)' }}>{ef.g_co2e_per_tonne_km}</td>
                  <td className="px-4 py-2.5" style={{ color: 'var(--rm-text-muted)' }}>{ef.note}</td>
                  <td className="px-4 py-2.5 text-right">
                    <a href={ef.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-semibold underline" style={{ color: 'var(--rm-accent-text)' }}>
                      GOV.UK <ExternalLink className="h-3 w-3" />
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="rm-card rounded-2xl p-4 space-y-2.5">
          <h3 className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-amber)' }}>
            <Info className="h-4 w-4" /> Model Assumptions (MODEL)
          </h3>
          {data.parametric_assumptions.map((a) => (
            <div key={a.parameter} className="rm-card-muted rounded-lg p-2.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-bold" style={{ color: 'var(--rm-text)' }}>{a.parameter}</span>
                <span className="font-mono text-[11px] font-semibold" style={{ color: 'var(--rm-amber)' }}>{a.value}</span>
              </div>
              <p className="mt-0.5 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>{a.note}</p>
            </div>
          ))}
        </section>

        <section className="rm-card rounded-2xl p-4 space-y-3">
          <h3 className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-rose)' }}>
            <ShieldCheck className="h-4 w-4" /> Honest Limitations &amp; Open-Source Credits
          </h3>
          <ul className="list-disc pl-4 space-y-1.5 text-xs" style={{ color: 'var(--rm-text-muted)' }}>
            {data.limitations.map((lim, i) => <li key={i}>{lim}</li>)}
          </ul>
          <div className="border-t pt-3 space-y-1.5 text-xs" style={{ borderColor: 'var(--rm-border)' }}>
            {data.third_party_disclosures.map((d) => (
              <div key={d.component} className="flex items-start justify-between gap-2">
                <span className="font-semibold" style={{ color: 'var(--rm-text)' }}>{d.component}</span>
                <span className="shrink-0 rounded px-1.5 py-0.5 text-[10px] font-bold" style={{ backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text-muted)' }}>{d.license}</span>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
