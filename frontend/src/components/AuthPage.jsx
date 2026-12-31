import { useState } from 'react';
import {
  ArrowRight,
  Eye,
  EyeOff,
  Globe2,
  Lock,
  Mail,
  Moon,
  Play,
  ShieldCheck,
  Sparkles,
  Sun,
  User,
  Building2,
} from 'lucide-react';
import { loginUser, signupUser, startDemoSession } from '../api/client.js';

export default function AuthPage({ theme, setTheme, onAuthenticated }) {
  const [mode, setMode] = useState('login'); // 'login' | 'signup'
  const [name, setName] = useState('');
  const [company, setCompany] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPwd, setShowPwd] = useState(false);
  const [busy, setBusy] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      const res =
        mode === 'signup'
          ? await signupUser({ name: name.trim(), email: email.trim(), password, company: company.trim() || undefined })
          : await loginUser({ email: email.trim(), password });
      onAuthenticated(res);
    } catch (err) {
      let msg = err.message || 'Authentication failed.';
      try {
        const jsonPart = msg.split(': ').slice(1).join(': ');
        const parsed = JSON.parse(jsonPart);
        if (parsed.detail) msg = parsed.detail;
      } catch {
        // keep raw message
      }
      setError(msg);
    } finally {
      setBusy(false);
    }
  };

  const handleDemo = async () => {
    setError('');
    setDemoBusy(true);
    try {
      const res = await startDemoSession();
      onAuthenticated(res);
    } catch (err) {
      setError(err.message || 'Could not start demo session.');
    } finally {
      setDemoBusy(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col" style={{ color: 'var(--rm-text)' }}>
      {/* Slim Top Utility Bar */}
      <div className="mx-auto flex w-full max-w-[1320px] items-center justify-between px-4 py-4 sm:px-6">
        <div className="flex items-center gap-2.5">
          <div
            className="flex h-9 w-9 items-center justify-center rounded-xl shadow-sm"
            style={{ backgroundColor: 'var(--rm-sidebar)', color: '#5eead4' }}
          >
            <Globe2 className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-extrabold tracking-tight leading-none">RouteMind</p>
            <p className="text-[10px] font-semibold" style={{ color: 'var(--rm-text-muted)' }}>
              Autonomous Supply Chain Ops
            </p>
          </div>
        </div>

        <div
          className="inline-flex items-center rounded-full border p-0.5"
          style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface)' }}
          role="group"
          aria-label="Theme mode"
        >
          <button
            onClick={() => setTheme('light')}
            className="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-bold transition"
            style={theme === 'light' ? { backgroundColor: 'var(--rm-sidebar)', color: '#fcfaf6' } : { color: 'var(--rm-text-muted)' }}
          >
            <Sun className="h-3 w-3" /> Light
          </button>
          <button
            onClick={() => setTheme('dark')}
            className="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-bold transition"
            style={theme === 'dark' ? { backgroundColor: '#2dd4bf', color: '#0d2624' } : { color: 'var(--rm-text-muted)' }}
          >
            <Moon className="h-3 w-3" /> Dark
          </button>
        </div>
      </div>

      {/* Main Split Editorial Layout */}
      <div className="mx-auto flex w-full max-w-[1220px] flex-1 items-center justify-center px-4 pb-10 sm:px-6">
        <div className="grid w-full gap-6 lg:grid-cols-12 items-stretch">
          {/* Left Hero Showcase Panel */}
          <div
            className="rm-page-enter relative hidden lg:flex lg:col-span-7 flex-col justify-between overflow-hidden rounded-3xl p-8 xl:p-10 text-[#f5f2eb] shadow-xl"
            style={{
              background:
                theme === 'dark'
                  ? 'linear-gradient(145deg, #102624 0%, #171512 60%, #261b2e 100%)'
                  : 'linear-gradient(145deg, #13312e 0%, #0f4c46 58%, #1d3c37 100%)',
            }}
          >
            <div
              className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full opacity-25 blur-3xl"
              style={{ backgroundColor: '#5eead4' }}
            />
            <div
              className="pointer-events-none absolute -bottom-24 -left-16 h-64 w-64 rounded-full opacity-20 blur-3xl"
              style={{ backgroundColor: '#fbbf24' }}
            />

            <div className="relative space-y-5">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-white/20 bg-white/10 px-3 py-1 text-[11px] font-bold tracking-wide text-[#5eead4]">
                <Sparkles className="h-3.5 w-3.5" /> 5-Agent Live Supply Chain Platform
              </span>
              <h1 className="text-4xl xl:text-5xl font-extrabold leading-[1.08] tracking-tight text-white">
                See global risk live.
                <br />
                <span className="text-[#5eead4]">Reroute before fines hit.</span>
              </h1>
              <p className="max-w-lg text-sm leading-relaxed text-[#d7e5e2]">
                Combining real NASA, USGS, UN &amp; Open-Meteo feeds with a 3D globe, Satellite/Terrain maps, BOM bottleneck graphs, and a glass-box 5-agent team with human approvals and instant rollback.
              </p>
            </div>

            <div className="relative mt-8 grid grid-cols-3 gap-3">
              {[
                { label: 'Verified Hubs', value: '50', sub: '35 live sea ports' },
                { label: 'Live Public Feeds', value: '7', sub: 'NASA · USGS · Marine' },
                { label: 'Constraint Pass', value: '78.9%', sub: 'vs 15.8% naive path' },
              ].map((stat) => (
                <div key={stat.label} className="rounded-2xl border border-white/15 bg-white/10 p-3.5 backdrop-blur-sm">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-[#b6cbc8]">{stat.label}</p>
                  <p className="mt-1 text-2xl font-extrabold text-white">{stat.value}</p>
                  <p className="text-[10px] text-[#d7e5e2]">{stat.sub}</p>
                </div>
              ))}
            </div>

            <div className="relative mt-6 flex flex-wrap items-center gap-3 text-[11px] text-[#b6cbc8]">
              <span className="inline-flex items-center gap-1.5"><ShieldCheck className="h-3.5 w-3.5 text-[#5eead4]" /> Salted scrypt auth</span>
              <span>·</span>
              <span>Signed bearer tokens</span>
              <span>·</span>
              <span>1-click Demo Guest</span>
            </div>
          </div>

          {/* Right Auth Card */}
          <div className="rm-card rm-page-enter lg:col-span-5 flex flex-col justify-center rounded-3xl p-6 sm:p-8 space-y-5">
            <div>
              <h2 className="text-2xl font-extrabold tracking-tight" style={{ color: 'var(--rm-text)' }}>
                {mode === 'login' ? 'Welcome back' : 'Create your account'}
              </h2>
              <p className="mt-1 text-xs" style={{ color: 'var(--rm-text-muted)' }}>
                {mode === 'login'
                  ? 'Sign in to your control tower or jump straight in with our instant demo.'
                  : 'Register a workspace account (free) or test everything immediately in Demo mode.'}
              </p>
            </div>

            {/* Instant 1-Click Demo Button (Prominent for judges & visitors) */}
            <button
              type="button"
              onClick={handleDemo}
              disabled={demoBusy}
              className="rm-cta-glow flex w-full items-center justify-between gap-3 rounded-2xl border px-4 py-3.5 text-left transition hover:scale-[1.01] disabled:opacity-60"
              style={{
                backgroundColor: 'var(--rm-accent-soft)',
                borderColor: 'var(--rm-accent)',
                color: 'var(--rm-accent-text)',
              }}
            >
              <div className="flex items-center gap-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-white" style={{ backgroundColor: 'var(--rm-accent)' }}>
                  <Play className="h-4 w-4" />
                </span>
                <div>
                  <p className="text-xs font-extrabold">{demoBusy ? 'Launching Demo Workspace...' : 'Explore Instant Live Demo'}</p>
                  <p className="text-[11px] opacity-85">No sign-up needed · Full 3D globe, Satellite map &amp; AI agents</p>
                </div>
              </div>
              <ArrowRight className="h-4 w-4 shrink-0" />
            </button>

            <div className="flex items-center gap-3 text-[10px] font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>
              <div className="h-px flex-1" style={{ backgroundColor: 'var(--rm-border)' }} />
              <span>or use your account</span>
              <div className="h-px flex-1" style={{ backgroundColor: 'var(--rm-border)' }} />
            </div>

            {/* Mode Switch Pills */}
            <div className="grid grid-cols-2 gap-1 rounded-xl p-1" style={{ backgroundColor: 'var(--rm-surface-2)' }}>
              <button
                type="button"
                onClick={() => { setMode('login'); setError(''); }}
                className="rounded-lg py-2 text-xs font-bold transition"
                style={mode === 'login' ? { backgroundColor: 'var(--rm-surface)', color: 'var(--rm-text)', boxShadow: '0 1px 4px rgba(0,0,0,0.08)' } : { color: 'var(--rm-text-muted)' }}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => { setMode('signup'); setError(''); }}
                className="rounded-lg py-2 text-xs font-bold transition"
                style={mode === 'signup' ? { backgroundColor: 'var(--rm-surface)', color: 'var(--rm-text)', boxShadow: '0 1px 4px rgba(0,0,0,0.08)' } : { color: 'var(--rm-text-muted)' }}
              >
                Sign Up
              </button>
            </div>

            {error && (
              <div className="rounded-xl border px-3.5 py-2.5 text-xs font-semibold" style={{ backgroundColor: 'var(--rm-rose-soft)', borderColor: 'var(--rm-rose)', color: 'var(--rm-rose)' }}>
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-3 text-xs">
              {mode === 'signup' && (
                <>
                  <label className="block space-y-1 font-semibold">
                    <span>Full Name</span>
                    <div className="relative">
                      <User className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 opacity-50" />
                      <input
                        required
                        minLength={2}
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        placeholder="Alex Rivera"
                        className="w-full rounded-xl border py-2.5 pl-9 pr-3 focus:outline-none"
                        style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}
                      />
                    </div>
                  </label>
                  <label className="block space-y-1 font-semibold">
                    <span>Company / Team <span className="font-normal opacity-60">(optional)</span></span>
                    <div className="relative">
                      <Building2 className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 opacity-50" />
                      <input
                        value={company}
                        onChange={(e) => setCompany(e.target.value)}
                        placeholder="Global Freight Ops"
                        className="w-full rounded-xl border py-2.5 pl-9 pr-3 focus:outline-none"
                        style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}
                      />
                    </div>
                  </label>
                </>
              )}

              <label className="block space-y-1 font-semibold">
                <span>Email Address</span>
                <div className="relative">
                  <Mail className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 opacity-50" />
                  <input
                    required
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@company.com"
                    className="w-full rounded-xl border py-2.5 pl-9 pr-3 focus:outline-none"
                    style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}
                  />
                </div>
              </label>

              <label className="block space-y-1 font-semibold">
                <span>Password</span>
                <div className="relative">
                  <Lock className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 opacity-50" />
                  <input
                    required
                    type={showPwd ? 'text' : 'password'}
                    minLength={mode === 'signup' ? 8 : 1}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={mode === 'signup' ? 'At least 8 characters' : 'Enter password'}
                    className="w-full rounded-xl border py-2.5 pl-9 pr-10 focus:outline-none"
                    style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPwd((v) => !v)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 opacity-60 hover:opacity-100"
                    aria-label="Toggle password visibility"
                  >
                    {showPwd ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </label>

              <button
                type="submit"
                disabled={busy}
                className="rm-btn-primary mt-1 flex w-full items-center justify-center gap-2 rounded-xl py-2.5 text-xs font-bold shadow-sm transition disabled:opacity-60"
              >
                {busy
                  ? mode === 'login' ? 'Signing in...' : 'Creating account...'
                  : mode === 'login' ? 'Sign In to RouteMind' : 'Create Account & Launch'}
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </form>

            <p className="text-center text-[10px]" style={{ color: 'var(--rm-text-subtle)' }}>
              Accounts are stored locally in SQLite with salted <code>scrypt</code> hashes. Use <strong>Instant Live Demo</strong> anytime without registering.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
