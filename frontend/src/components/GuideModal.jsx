import {
  Activity,
  Bot,
  CheckCircle2,
  ClipboardCheck,
  FlaskConical,
  Globe2,
  History,
  Package,
  Play,
  ShieldCheck,
  X,
} from 'lucide-react';

const SECTIONS = [
  {
    icon: Globe2,
    color: 'var(--rm-accent)',
    bg: 'var(--rm-accent-soft)',
    title: '1. Map & Agents (Home)',
    desc: 'Interactive 3D globe showing real ports, real disasters (NASA, USGS, UN), and shipping routes. Click any disruption button to watch 5 AI agents reroute stuck cargo live.',
  },
  {
    icon: ClipboardCheck,
    color: 'var(--rm-emerald)',
    bg: 'var(--rm-emerald-soft)',
    title: '2. Decisions & Approvals',
    desc: 'Clear Before vs. After comparison for every affected shipment—cost, delivery time, pollution, and safety checks. Approve changes, roll them back safely, or download a report.',
  },
  {
    icon: Activity,
    color: 'var(--rm-amber)',
    bg: 'var(--rm-amber-soft)',
    title: '3. Real World Alerts',
    desc: 'Live storms, earthquakes, floods, and ocean wave heights pulled directly from public government APIs—with clickable links so you can verify every single event.',
  },
  {
    icon: Package,
    color: 'var(--rm-plum)',
    bg: 'var(--rm-plum-soft)',
    title: '4. Your Orders (Shipments)',
    desc: 'View starter sample shipments (labeled MODEL) or upload your own real CSV/JSON file (labeled USER) to test RouteMind on real cargo.',
  },
  {
    icon: FlaskConical,
    color: 'var(--rm-rose)',
    bg: 'var(--rm-rose-soft)',
    title: '5. Benchmarks',
    desc: 'Runs all 5 major disruption scenarios inside a safe sandbox and compares RouteMind against waiting around or picking the naive shortest path.',
  },
  {
    icon: ShieldCheck,
    color: 'var(--rm-accent)',
    bg: 'var(--rm-accent-soft)',
    title: '6. Data Sources & History',
    desc: 'Shows where every number comes from (LIVE, REF, USER, MODEL), official CO₂e math sources, and a permanent log of every action taken.',
  },
];

export default function GuideModal({ open, onClose, onStartDemo }) {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/50 backdrop-blur-sm" onClick={onClose} />
      <div className="rm-card relative z-10 max-h-[88vh] w-full max-w-2xl overflow-y-auto rounded-2xl p-6">
        <div className="flex items-start justify-between gap-4 border-b pb-4" style={{ borderColor: 'var(--rm-border)' }}>
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold" style={{ backgroundColor: 'var(--rm-accent-soft)', color: 'var(--rm-accent-text)' }}>
              <Bot className="h-3.5 w-3.5" /> Quick Start Guide
            </div>
            <h2 className="mt-2 text-xl font-bold tracking-tight" style={{ color: 'var(--rm-text)' }}>
              What is RouteMind &amp; How to Use It
            </h2>
            <p className="mt-1 text-sm" style={{ color: 'var(--rm-text-muted)' }}>
              Think of it as <strong>Google Maps + a 5-agent operations team</strong> for global cargo ships, planes, and trains.
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 transition hover:opacity-75"
            style={{ backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text-muted)' }}
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-5 grid gap-3 sm:grid-cols-2">
          {SECTIONS.map(({ icon: Icon, color, bg, title, desc }) => (
            <div key={title} className="rm-card-muted rounded-xl p-3.5">
              <div className="flex items-center gap-2">
                <span className="flex h-7 w-7 items-center justify-center rounded-lg" style={{ backgroundColor: bg, color }}>
                  <Icon className="h-4 w-4" />
                </span>
                <p className="text-xs font-bold" style={{ color: 'var(--rm-text)' }}>
                  {title}
                </p>
              </div>
              <p className="mt-2 text-xs leading-relaxed" style={{ color: 'var(--rm-text-muted)' }}>
                {desc}
              </p>
            </div>
          ))}
        </div>

        <div className="mt-5 rounded-xl border p-4" style={{ backgroundColor: 'var(--rm-emerald-soft)', borderColor: 'var(--rm-border)' }}>
          <p className="flex items-center gap-1.5 text-xs font-bold" style={{ color: 'var(--rm-emerald)' }}>
            <CheckCircle2 className="h-4 w-4" /> Easiest way to understand it in 10 seconds
          </p>
          <p className="mt-1 text-xs" style={{ color: 'var(--rm-text)' }}>
            Click below to block the <strong>Suez Canal</strong> — watch the globe zoom straight to Egypt, see the old route turn dashed red, and watch a brand-new route animate around South Africa while the 5 AI agents explain every decision live.
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              onClick={() => {
                onClose();
                onStartDemo?.();
              }}
              className="rm-btn-primary inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-bold transition"
            >
              <Play className="h-3.5 w-3.5" /> Try Demo: Block Suez Canal
            </button>
            <button
              onClick={onClose}
              className="rounded-lg border px-4 py-2 text-xs font-semibold transition"
              style={{ borderColor: 'var(--rm-border-strong)', color: 'var(--rm-text)' }}
            >
              Explore on my own
            </button>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3 text-[11px]" style={{ color: 'var(--rm-text-subtle)' }}>
          <span className="inline-flex items-center gap-1">
            <History className="h-3.5 w-3.5" /> Every action is logged and reversible via Rollback.
          </span>
        </div>
      </div>
    </div>
  );
}
