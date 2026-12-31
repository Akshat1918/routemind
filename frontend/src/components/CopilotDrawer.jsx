import { useEffect, useRef, useState } from 'react';
import { MessageSquare, Send, Sparkles, X } from 'lucide-react';
import { askRunCopilot } from '../api/client.js';

const QUICK_PROMPTS = [
  'Why did you pick this route?',
  'Which order has the highest fine risk if I reject?',
  'What is the CO₂e tradeoff?',
  'Should I approve or wait?',
];

export default function CopilotDrawer({ open, onClose, activeRun }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const endRef = useRef(null);

  useEffect(() => {
    setMessages([]);
  }, [activeRun?.id]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  if (!open) return null;

  const sendQuestion = async (text) => {
    const q = (text || input).trim();
    if (!q || !activeRun || loading) return;
    setInput('');
    const history = messages.map((m) => ({ role: m.role, content: m.content }));
    setMessages((prev) => [...prev, { role: 'user', content: q }]);
    setLoading(true);
    try {
      const res = await askRunCopilot(activeRun.id, { question: q, history });
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: res.answer,
          mode: res.mode,
          latencyMs: res.latency_ms,
          cited: res.cited_shipments || [],
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `Error: ${err.message}`, mode: 'error', cited: [] },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div className="flex-1 bg-black/35 backdrop-blur-[1px]" onClick={onClose} />
      <aside className="rm-card flex h-full w-full max-w-md flex-col border-l shadow-2xl" style={{ borderColor: 'var(--rm-border)' }}>
        <div className="flex items-center justify-between border-b px-4 py-3.5" style={{ borderColor: 'var(--rm-border)' }}>
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl" style={{ backgroundColor: 'var(--rm-plum-soft)', color: 'var(--rm-plum)' }}>
              <Sparkles className="h-4 w-4" />
            </span>
            <div>
              <p className="text-sm font-extrabold" style={{ color: 'var(--rm-text)' }}>Ask RouteMind Copilot</p>
              <p className="text-[10px] font-medium" style={{ color: 'var(--rm-text-muted)' }}>
                {activeRun ? `Grounded in ${activeRun.id}` : 'Run a disruption scenario first'}
              </p>
            </div>
          </div>
          <button onClick={onClose} className="rounded-lg p-1.5" style={{ backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text-muted)' }}>
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-3 overflow-y-auto p-4 text-xs">
          {!activeRun ? (
            <div className="py-16 text-center">
              <MessageSquare className="mx-auto h-8 w-8" style={{ color: 'var(--rm-text-subtle)' }} />
              <p className="mt-2 font-bold" style={{ color: 'var(--rm-text)' }}>No active run yet</p>
              <p className="mt-1" style={{ color: 'var(--rm-text-muted)' }}>Run any scenario on the Map first, then ask follow-up questions here.</p>
            </div>
          ) : messages.length === 0 ? (
            <div className="space-y-3">
              <p className="leading-relaxed" style={{ color: 'var(--rm-text-muted)' }}>
                Ask anything about <strong>{activeRun.title}</strong>. Answers are strictly grounded in the run&apos;s real numbers and tool outputs—powered by live Gemini.
              </p>
              <div className="flex flex-wrap gap-2">
                {QUICK_PROMPTS.map((q) => (
                  <button
                    key={q}
                    onClick={() => sendQuestion(q)}
                    className="rounded-xl border px-3 py-1.5 text-left text-[11px] font-semibold transition hover:opacity-80"
                    style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m, i) => (
              <div
                key={i}
                className={`rounded-2xl p-3 leading-relaxed ${m.role === 'user' ? 'ml-8 font-medium' : 'mr-4'}`}
                style={
                  m.role === 'user'
                    ? { backgroundColor: 'var(--rm-accent-soft)', color: 'var(--rm-text)' }
                    : { backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }
                }
              >
                {m.role === 'assistant' && m.mode && (
                  <div className="mb-1.5 flex items-center gap-2 text-[9px] font-bold uppercase">
                    <span
                      className="rounded px-1.5 py-0.5"
                      style={
                        m.mode === 'llm'
                          ? { backgroundColor: 'var(--rm-plum-soft)', color: 'var(--rm-plum)' }
                          : { backgroundColor: 'var(--rm-amber-soft)', color: 'var(--rm-amber)' }
                      }
                    >
                      {m.mode === 'llm' ? 'GEMINI LIVE' : m.mode === 'error' ? 'ERROR' : 'RULE SUMMARY'}
                    </span>
                    {m.latencyMs > 0 && <span style={{ color: 'var(--rm-text-subtle)' }}>{Math.round(m.latencyMs)} ms</span>}
                  </div>
                )}
                <p>{m.content}</p>
                {m.cited?.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1">
                    {m.cited.map((sid) => (
                      <span key={sid} className="rounded px-1.5 py-0.5 font-mono text-[9px] font-bold" style={{ backgroundColor: 'var(--rm-surface)', color: 'var(--rm-accent-text)' }}>
                        {sid}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))
          )}
          {loading && (
            <div className="mr-8 rounded-2xl p-3 text-xs italic" style={{ backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text-muted)' }}>
              Thinking with run context...
            </div>
          )}
          <div ref={endRef} />
        </div>

        <form
          onSubmit={(e) => { e.preventDefault(); sendQuestion(); }}
          className="flex items-center gap-2 border-t p-3"
          style={{ borderColor: 'var(--rm-border)' }}
        >
          <input
            disabled={!activeRun || loading}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={activeRun ? 'Ask about costs, risk, CO₂e, or orders...' : 'Run a scenario first...'}
            className="flex-1 rounded-xl border px-3 py-2 text-xs font-medium focus:outline-none disabled:opacity-50"
            style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}
          />
          <button
            type="submit"
            disabled={!activeRun || loading || !input.trim()}
            className="rm-btn-primary inline-flex h-9 w-9 items-center justify-center rounded-xl disabled:opacity-40"
          >
            <Send className="h-4 w-4" />
          </button>
        </form>
      </aside>
    </div>
  );
}
