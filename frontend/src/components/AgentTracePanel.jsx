import { useState } from 'react';
import {
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Cpu,
  GitBranch,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  Wrench,
} from 'lucide-react';

function groupTraces(traces) {
  const blocks = [];
  let idx = 0;
  while (idx < traces.length) {
    const t = traces[idx];
    if (t.parallel_group) {
      const groupKey = t.parallel_group;
      const members = [];
      while (idx < traces.length && traces[idx].parallel_group === groupKey) {
        members.push(traces[idx]);
        idx += 1;
      }
      blocks.push({ type: 'parallel', key: groupKey, items: members });
    } else {
      blocks.push({ type: 'single', key: `s-${t.step_index}`, item: t });
      idx += 1;
    }
  }
  return blocks;
}

function getStatusColors(status) {
  if (status === 'rejected') return { bg: 'var(--rm-rose-soft)', color: 'var(--rm-rose)' };
  if (status === 'retried') return { bg: 'var(--rm-amber-soft)', color: 'var(--rm-amber)' };
  return { bg: 'var(--rm-emerald-soft)', color: 'var(--rm-emerald)' };
}

function getModeColors(mode) {
  if (mode === 'llm') return { label: 'GEMINI', bg: 'var(--rm-plum-soft)', color: 'var(--rm-plum)' };
  if (mode === 'deterministic_fallback') return { label: 'RULE PLANNER', bg: 'var(--rm-amber-soft)', color: 'var(--rm-amber)' };
  return { label: 'TOOL', bg: 'var(--rm-accent-soft)', color: 'var(--rm-accent-text)' };
}

function TraceCard({ step }) {
  const [open, setOpen] = useState(false);
  const st = getStatusColors(step.status);
  const md = getModeColors(step.mode);
  const Icon =
    step.status === 'retried'
      ? RotateCcw
      : step.status === 'rejected'
      ? ShieldAlert
      : step.mode === 'llm'
      ? Sparkles
      : step.agent_id === 'sentinel'
      ? Bot
      : step.agent_id === 'cartographer'
      ? Cpu
      : CheckCircle2;

  return (
    <div className="rm-card-muted rounded-xl p-3 text-xs">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-2 min-w-0">
          <Icon className="mt-0.5 h-3.5 w-3.5 shrink-0" style={{ color: st.color }} />
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-bold" style={{ color: 'var(--rm-text)' }}>{step.agent_name}</span>
              <span className="rounded px-1.5 py-0.5 text-[9px] font-bold" style={{ backgroundColor: md.bg, color: md.color }}>
                {md.label}
              </span>
            </div>
            <p className="mt-1 text-[11px] leading-relaxed" style={{ color: 'var(--rm-text-muted)' }}>
              {step.summary}
            </p>
          </div>
        </div>
        <div className="flex shrink-0 flex-col items-end gap-1">
          <span className="rounded px-1.5 py-0.5 text-[9px] font-bold uppercase" style={{ backgroundColor: st.bg, color: st.color }}>
            {step.status}
          </span>
          <span className="font-mono text-[10px]" style={{ color: 'var(--rm-text-subtle)' }}>
            {Math.round(step.latency_ms)} ms
          </span>
        </div>
      </div>

      {(step.tool_name || step.reasoning) && (
        <button
          onClick={() => setOpen((v) => !v)}
          className="mt-2 inline-flex items-center gap-1 text-[10px] font-bold hover:opacity-75"
          style={{ color: 'var(--rm-accent-text)' }}
        >
          {open ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
          <Wrench className="h-3 w-3" />
          Details
        </button>
      )}

      {open && (
        <div className="rm-card mt-2 space-y-2 rounded-lg p-2.5 text-[10px]">
          {step.reasoning && (
            <div>
              <p className="font-bold uppercase tracking-wide" style={{ color: 'var(--rm-text-subtle)' }}>Why</p>
              <p className="mt-0.5" style={{ color: 'var(--rm-text)' }}>{step.reasoning}</p>
            </div>
          )}
          {step.tool_output && (
            <div>
              <p className="font-bold uppercase tracking-wide" style={{ color: 'var(--rm-text-subtle)' }}>Output</p>
              <pre className="mt-0.5 max-h-28 max-w-full overflow-auto font-mono" style={{ color: 'var(--rm-accent-text)' }}>
                {JSON.stringify(step.tool_output, null, 2)}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function AgentTracePanel({ traces = [], running = false, activeRun = null }) {
  const blocks = groupTraces(traces);

  return (
    <div className="rm-card flex h-full min-h-[465px] max-h-[640px] flex-col rounded-2xl">
      <div className="flex items-center justify-between border-b px-4 py-3" style={{ borderColor: 'var(--rm-border)' }}>
        <div>
          <h3 className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-text)' }}>
            <Bot className="h-4 w-4" style={{ color: 'var(--rm-accent)' }} />
            What the 5 AI Agents Did
          </h3>
          <p className="mt-0.5 text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>
            {running
              ? 'Working live right now...'
              : activeRun
              ? `${traces.length} step(s) logged for ${activeRun.id}`
              : 'Pick a disruption button below to start'}
          </p>
        </div>
        {running && (
          <span className="inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[10px] font-bold" style={{ backgroundColor: 'var(--rm-accent-soft)', color: 'var(--rm-accent-text)' }}>
            <span className="h-1.5 w-1.5 animate-pulse rounded-full" style={{ backgroundColor: 'var(--rm-accent)' }} />
            LIVE
          </span>
        )}
      </div>

      <div className="flex-1 space-y-2.5 overflow-y-auto p-3">
        {blocks.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center rounded-xl border border-dashed px-6 py-12 text-center" style={{ borderColor: 'var(--rm-border-strong)' }}>
            <GitBranch className="h-8 w-8" style={{ color: 'var(--rm-text-subtle)' }} />
            <p className="mt-3 text-sm font-bold" style={{ color: 'var(--rm-text)' }}>Waiting for a scenario</p>
            <p className="mt-1 text-xs leading-relaxed" style={{ color: 'var(--rm-text-muted)' }}>
              Click <strong>Suez Canal Blockage</strong> below (or tap any pulsing red dot on the globe) and you&apos;ll watch all 5 agents think, check safety rules, and pick a new route step-by-step right here.
            </p>
          </div>
        ) : (
          blocks.map((block) =>
            block.type === 'parallel' ? (
              <div
                key={block.key}
                className="space-y-1.5 rounded-xl border p-2"
                style={{ borderColor: 'var(--rm-accent)', backgroundColor: 'var(--rm-accent-soft)' }}
              >
                <p className="px-1 text-[10px] font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-accent-text)' }}>
                  Parallel Search · Ocean, Air &amp; Rail together
                </p>
                <div className="space-y-1.5">
                  {block.items.map((item) => (
                    <TraceCard key={`${item.step_index}-${item.agent_id}`} step={item} />
                  ))}
                </div>
              </div>
            ) : (
              <TraceCard key={`${block.item.step_index}-${block.item.agent_id}`} step={block.item} />
            )
          )
        )}
      </div>
    </div>
  );
}
