import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BookOpen,
  ChevronDown,
  ClipboardCheck,
  FlaskConical,
  GitCompareArrows,
  Globe2,
  HelpCircle,
  History,
  LayoutDashboard,
  LogOut,
  Map as MapIcon,
  Menu,
  Moon,
  Network,
  Package,
  Play,
  RefreshCw,
  Satellite,
  SlidersHorizontal,
  Sparkles,
  Sun,
  X,
  Zap,
} from 'lucide-react';
import {
  approveRun,
  fetchAuditLog,
  fetchCurrentUser,
  fetchHealth,
  fetchLiveHazards,
  fetchLiveNews,
  fetchLiveWeather,
  fetchNetwork,
  fetchPresets,
  fetchRun,
  fetchRuns,
  logoutUser,
  refreshAllLiveFeeds,
  rejectRun,
  rollbackRun,
  startAgentRun,
  subscribeRunStream,
} from './api/client.js';
import WorldMap from './components/WorldMap.jsx';
import LeafletMap from './components/LeafletMap.jsx';
import AuthPage from './components/AuthPage.jsx';
import AgentTracePanel from './components/AgentTracePanel.jsx';
import DecisionsView from './components/DecisionsView.jsx';
import LiveSignalsView from './components/LiveSignalsView.jsx';
import ShipmentsView from './components/ShipmentsView.jsx';
import AuditView from './components/AuditView.jsx';
import EvalView from './components/EvalView.jsx';
import TransparencyView from './components/TransparencyView.jsx';
import GuideModal from './components/GuideModal.jsx';
import CopilotDrawer from './components/CopilotDrawer.jsx';
import BomGraphView from './components/BomGraphView.jsx';
import RouteCompareView from './components/RouteCompareView.jsx';
import OverviewView from './components/OverviewView.jsx';

const PRIMARY_NAV = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'map', label: 'Map & Agents', icon: Globe2 },
  { id: 'decisions', label: 'Decisions', icon: ClipboardCheck },
  { id: 'compare', label: 'Compare', icon: GitCompareArrows },
  { id: 'bom', label: 'BOM Graph', icon: Network },
  { id: 'signals', label: 'Alerts', icon: Activity },
  { id: 'shipments', label: 'Orders', icon: Package },
];

const MORE_NAV = [
  { id: 'eval', label: 'Benchmarks', hint: 'Safe speed & safety tests', icon: FlaskConical },
  { id: 'transparency', label: 'Data Sources', hint: 'APIs, DEFRA math & licenses', icon: BookOpen },
  { id: 'audit', label: 'History Log', hint: 'Past runs & actions', icon: History },
];

const NAV_ITEMS = [...PRIMARY_NAV, ...MORE_NAV];

export default function App() {
  const [theme, setTheme] = useState(() => localStorage.getItem('rm-theme') || 'dark');
  const [authToken, setAuthToken] = useState(() => localStorage.getItem('rm-token') || '');
  const [user, setUser] = useState(null);
  const [authChecked, setAuthChecked] = useState(() => !localStorage.getItem('rm-token'));
  const [mapEngine, setMapEngine] = useState('globe'); // 'globe' | 'leaflet'
  const [nav, setNav] = useState('overview');
  const [mobileMenu, setMobileMenu] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const [guideOpen, setGuideOpen] = useState(false);
  const [copilotOpen, setCopilotOpen] = useState(false);
  const [showWelcome, setShowWelcome] = useState(true);

  const [health, setHealth] = useState(null);
  const [network, setNetwork] = useState(null);
  const [hazards, setHazards] = useState(null);
  const [weather, setWeather] = useState(null);
  const [news, setNews] = useState(null);
  const [presets, setPresets] = useState([]);
  const [runs, setRuns] = useState([]);
  const [auditLog, setAuditLog] = useState([]);

  const [activeRun, setActiveRun] = useState(null);
  const [liveTraces, setLiveTraces] = useState([]);
  const [runInProgress, setRunInProgress] = useState(false);
  const [busyAction, setBusyAction] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');

  const [customText, setCustomText] = useState('');
  const [priority, setPriority] = useState('balanced');
  const [autoCap, setAutoCap] = useState(60000);
  const [allowSplit, setAllowSplit] = useState(true);
  const [rateMults, setRateMults] = useState({ ocean: 1.0, air: 1.0, rail: 1.0 });
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [dismissedWeatherAlert, setDismissedWeatherAlert] = useState(false);

  const unsubRef = useRef(null);

  useEffect(() => {
    const root = document.documentElement;
    if (theme === 'dark') {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
    localStorage.setItem('rm-theme', theme);
  }, [theme]);

  useEffect(() => {
    const tok = localStorage.getItem('rm-token');
    if (!tok) {
      setAuthChecked(true);
      return;
    }
    fetchCurrentUser(tok)
      .then((u) => {
        setUser(u);
        setAuthToken(tok);
      })
      .catch(() => {
        localStorage.removeItem('rm-token');
        setAuthToken('');
        setUser(null);
      })
      .finally(() => setAuthChecked(true));
  }, []);

  const handleAuthenticated = ({ token, user: nextUser }) => {
    localStorage.setItem('rm-token', token);
    setAuthToken(token);
    setUser(nextUser);
    if (nextUser?.is_demo) {
      setTheme('dark');
    }
    setNav('overview');
  };

  const handleSignOut = async () => {
    try {
      await logoutUser();
    } catch {
      // ignore
    }
    localStorage.removeItem('rm-token');
    setAuthToken('');
    setUser(null);
  };

  const loadWorkspace = useCallback(async () => {
    setError('');
    try {
      const [h, net, hz, wt, nw, pr, rList, aLog] = await Promise.all([
        fetchHealth(),
        fetchNetwork(),
        fetchLiveHazards(),
        fetchLiveWeather(),
        fetchLiveNews(),
        fetchPresets(),
        fetchRuns(),
        fetchAuditLog(),
      ]);
      setHealth(h);
      setNetwork(net);
      setHazards(hz);
      setWeather(wt);
      setNews(nw);
      setPresets(pr);
      setRuns(rList);
      setAuditLog(aLog);
    } catch (err) {
      setError(err.message || 'Could not reach RouteMind backend API.');
    }
  }, []);

  useEffect(() => {
    loadWorkspace();
    return () => {
      if (unsubRef.current) unsubRef.current();
    };
  }, [loadWorkspace]);

  const reloadRunsAndTwin = useCallback(async () => {
    const [net, rList, aLog] = await Promise.all([fetchNetwork(), fetchRuns(), fetchAuditLog()]);
    setNetwork(net);
    setRuns(rList);
    setAuditLog(aLog);
  }, []);

  const launchRun = async (payload) => {
    setError('');
    setRunInProgress(true);
    setLiveTraces([]);
    setShowWelcome(false);
    setNav('map');
    if (unsubRef.current) unsubRef.current();

    try {
      const created = await startAgentRun(
        {
          ...payload,
          policy: {
            priority,
            auto_approve_budget_usd: Number(autoCap),
            allow_split_shipments: allowSplit,
            max_retries: 2,
            mode_rate_multipliers: { ...rateMults, road: 1.0 },
          },
        },
        { asyncMode: true }
      );
      setActiveRun(created);
      unsubRef.current = subscribeRunStream(created.id, {
        onTrace: (step) => {
          setLiveTraces((prev) => (prev.some((s) => s.step_index === step.step_index) ? prev : [...prev, step]));
        },
        onCompleted: async (completedRun) => {
          setActiveRun(completedRun);
          setLiveTraces(completedRun.traces || []);
          setRunInProgress(false);
          await reloadRunsAndTwin();
        },
        onError: async () => {
          try {
            const finalRun = await fetchRun(created.id);
            setActiveRun(finalRun);
            setLiveTraces(finalRun.traces || []);
          } catch {
            // ignore
          }
          setRunInProgress(false);
          await reloadRunsAndTwin();
        },
      });
    } catch (err) {
      setError(err.message || 'Failed to launch agent run.');
      setRunInProgress(false);
    }
  };

  const handleInvestigateHazard = (ev) => launchRun({ source_type: 'live_hazard', live_event_id: ev.id, title: ev.title });
  const handleAnalyzeNews = (item) =>
    launchRun({
      source_type: 'custom_text',
      title: item.title,
      text: `${item.title}. ${item.summary || ''}`.trim(),
    });
  const handleSimulateNodeOutage = (node) =>
    launchRun({
      source_type: 'custom_text',
      title: `Simulated Outage — ${node.name}`,
      text: `Major disruption shuts down ${node.name} (${node.code}) in ${node.country} for 7 days.`,
      blocked_nodes: [node.code],
    });
  const handlePreset = (presetId) => launchRun({ source_type: 'preset', preset_id: presetId });
  const handleCustomSubmit = (e) => {
    e.preventDefault();
    if (!customText.trim()) return;
    launchRun({ source_type: 'custom_text', text: customText.trim() });
  };

  const handleRefreshFeeds = async () => {
    setRefreshing(true);
    setError('');
    try {
      await refreshAllLiveFeeds();
      await loadWorkspace();
    } catch (err) {
      setError(err.message);
    } finally {
      setRefreshing(false);
    }
  };

  const handleSelectRun = async (runId) => {
    const r = await fetchRun(runId);
    setActiveRun(r);
    setLiveTraces(r.traces || []);
    setNav('decisions');
  };

  const handleApprove = async (runId) => {
    setBusyAction(true);
    try {
      setActiveRun(await approveRun(runId, { actor: 'operator', note: 'Approved from RouteMind' }));
      await reloadRunsAndTwin();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyAction(false);
    }
  };

  const handleReject = async (runId) => {
    setBusyAction(true);
    try {
      setActiveRun(await rejectRun(runId, { actor: 'operator', note: 'Rejected from RouteMind' }));
      await reloadRunsAndTwin();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyAction(false);
    }
  };

  const handleRollback = async (runId) => {
    setBusyAction(true);
    try {
      setActiveRun(await rollbackRun(runId, { actor: 'operator', note: 'Rolled back safely' }));
      await reloadRunsAndTwin();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyAction(false);
    }
  };

  // Pick the highest real-world Open-Meteo marine risk port for the live advisory banner
  const topWeatherRiskPort = (weather?.ports || []).find(
    (p) => p.risk_level === 'severe' || p.risk_level === 'elevated' || p.risk_level === 'advisory'
  );

  if (!authChecked) {
    return (
      <div className="flex min-h-screen items-center justify-center text-xs font-bold" style={{ color: 'var(--rm-text-muted)' }}>
        Loading RouteMind...
      </div>
    );
  }

  if (!user || !authToken) {
    return <AuthPage theme={theme} setTheme={setTheme} onAuthenticated={handleAuthenticated} />;
  }

  const userInitials = (user.name || 'U')
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="flex min-h-screen min-w-0 flex-col overflow-x-clip" style={{ color: 'var(--rm-text)' }}>
      {/* Sleek Full-Width Top Navigation Bar (Deep Botanical Teal in Light / Warm Carbon in Dark) */}
      <header className="rm-topbar sticky top-0 z-30 border-b backdrop-blur-md">
        <div className="mx-auto flex max-w-[1520px] items-center justify-between gap-2 px-3 py-2.5 sm:gap-3 sm:px-6">
          {/* Brand + Live Pulse */}
          <button
            onClick={() => { setNav('overview'); setMoreOpen(false); }}
            className="flex shrink-0 items-center gap-2.5 text-left transition hover:opacity-90"
          >
            <div
              className="flex h-9 w-9 items-center justify-center rounded-xl shadow-sm"
              style={{ backgroundColor: 'var(--rm-sb-active-text)', color: '#0d2624' }}
            >
              <Globe2 className="h-5 w-5" />
            </div>
            <div className="hidden sm:block">
              <p className="text-sm font-extrabold leading-none tracking-tight" style={{ color: 'var(--rm-sb-text)' }}>
                RouteMind
              </p>
              <p className="mt-0.5 flex items-center gap-1.5 text-[10px] font-semibold" style={{ color: 'var(--rm-sb-muted)' }}>
                <span className={`inline-block h-1.5 w-1.5 rounded-full ${health?.status === 'ok' ? 'bg-emerald-400 rm-live-dot' : 'bg-rose-400'}`} />
                {network?.summary?.nodes ?? 50} hubs · {hazards?.total_events ?? 0} alerts
              </p>
            </div>
          </button>

          {/* Center Floating Pill Nav (Desktop) */}
          <nav className="hidden items-center gap-1 rounded-full border p-1 xl:flex" style={{ borderColor: 'var(--rm-sb-border)', backgroundColor: 'rgba(0,0,0,0.16)' }}>
            {PRIMARY_NAV.map(({ id, label, icon: Icon }) => {
              const active = nav === id;
              return (
                <button
                  key={id}
                  onClick={() => { setNav(id); setMoreOpen(false); }}
                  className="inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-bold transition-all duration-150"
                  style={
                    active
                      ? { backgroundColor: 'var(--rm-sb-active-text)', color: '#0d2624', boxShadow: '0 2px 8px rgba(0,0,0,0.2)' }
                      : { color: 'var(--rm-sb-text)' }
                  }
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                  {id === 'decisions' && activeRun?.status === 'awaiting_approval' && (
                    <span className="h-2 w-2 rounded-full bg-amber-400" />
                  )}
                </button>
              );
            })}

            {/* More Dropdown for Secondary Tools */}
            <div className="relative">
              <button
                onClick={() => setMoreOpen((v) => !v)}
                className="inline-flex items-center gap-1 rounded-full px-3 py-1.5 text-xs font-bold transition"
                style={
                  MORE_NAV.some((m) => m.id === nav)
                    ? { backgroundColor: 'var(--rm-sb-active-text)', color: '#0d2624' }
                    : { color: 'var(--rm-sb-muted)' }
                }
              >
                More <ChevronDown className={`h-3.5 w-3.5 transition-transform ${moreOpen ? 'rotate-180' : ''}`} />
              </button>
              {moreOpen && (
                <div
                  className="rm-card rm-page-enter absolute right-0 top-full z-40 mt-2 w-60 rounded-2xl p-1.5"
                  style={{ color: 'var(--rm-text)' }}
                >
                  {MORE_NAV.map(({ id, label, hint, icon: Icon }) => (
                    <button
                      key={id}
                      onClick={() => { setNav(id); setMoreOpen(false); }}
                      className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left transition hover:opacity-85"
                      style={nav === id ? { backgroundColor: 'var(--rm-accent-soft)', color: 'var(--rm-accent-text)' } : undefined}
                    >
                      <Icon className="h-4 w-4 shrink-0" style={{ color: 'var(--rm-accent)' }} />
                      <div>
                        <p className="text-xs font-bold">{label}</p>
                        <p className="text-[10px]" style={{ color: 'var(--rm-text-muted)' }}>{hint}</p>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </nav>

          {/* Right Utility Actions */}
          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            <button
              onClick={() => setCopilotOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1.5 text-xs font-bold transition hover:scale-[1.03] sm:px-3"
              style={{ borderColor: '#c084fc', backgroundColor: 'rgba(192,132,252,0.18)', color: '#f3e8ff' }}
              title="Ask RouteMind Copilot"
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span className="hidden md:inline">Ask Copilot</span>
            </button>

            <div
              className="inline-flex items-center rounded-full border p-0.5"
              style={{ borderColor: 'var(--rm-sb-border)', backgroundColor: 'rgba(0,0,0,0.22)' }}
              role="group"
              aria-label="Theme mode"
            >
              <button
                onClick={() => setTheme('light')}
                className="inline-flex items-center gap-1 rounded-full px-2 py-1 text-[11px] font-bold transition sm:px-2.5"
                style={
                  theme === 'light'
                    ? { backgroundColor: '#fcfaf6', color: '#1a1917' }
                    : { color: 'var(--rm-sb-muted)' }
                }
                aria-label="Light mode"
              >
                <Sun className="h-3 w-3" /> <span className="hidden sm:inline">Light</span>
              </button>
              <button
                onClick={() => setTheme('dark')}
                className="inline-flex items-center gap-1 rounded-full px-2 py-1 text-[11px] font-bold transition sm:px-2.5"
                style={
                  theme === 'dark'
                    ? { backgroundColor: '#2dd4bf', color: '#0d2624' }
                    : { color: 'var(--rm-sb-muted)' }
                }
                aria-label="Dark mode"
              >
                <Moon className="h-3 w-3" /> <span className="hidden sm:inline">Dark</span>
              </button>
            </div>

            <button
              onClick={() => setGuideOpen(true)}
              className="flex h-7 w-7 items-center justify-center rounded-full border transition hover:opacity-80 sm:h-8 sm:w-8"
              style={{ borderColor: 'var(--rm-sb-border)', color: 'var(--rm-sb-text)' }}
              title="Quick Start Guide"
            >
              <HelpCircle className="h-3.5 w-3.5 sm:h-4 sm:w-4" />
            </button>

            <button
              onClick={handleRefreshFeeds}
              disabled={refreshing}
              className="hidden sm:flex h-8 w-8 items-center justify-center rounded-full border transition hover:opacity-80 disabled:opacity-50"
              style={{ borderColor: 'var(--rm-sb-border)', color: 'var(--rm-sb-text)' }}
              title="Sync live feeds"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
            </button>

            {/* User Pill + Sign Out */}
            <div
              className="hidden sm:inline-flex items-center gap-1.5 rounded-full border py-0.5 pl-1 pr-2"
              style={{ borderColor: 'var(--rm-sb-border)', backgroundColor: 'rgba(255,255,255,0.08)' }}
              title={`${user.name} (${user.email})`}
            >
              <span
                className="flex h-6 w-6 items-center justify-center rounded-full text-[10px] font-extrabold"
                style={{ backgroundColor: user.is_demo ? '#fbbf24' : '#5eead4', color: '#0d2624' }}
              >
                {userInitials}
              </span>
              <span className="hidden lg:inline max-w-[92px] truncate text-[11px] font-bold" style={{ color: 'var(--rm-sb-text)' }}>
                {user.is_demo ? 'Demo' : user.name.split(' ')[0]}
              </span>
              <button
                onClick={handleSignOut}
                className="ml-0.5 opacity-75 hover:opacity-100"
                style={{ color: 'var(--rm-sb-text)' }}
                title="Sign out"
                aria-label="Sign out"
              >
                <LogOut className="h-3.5 w-3.5" />
              </button>
            </div>

            <button
              onClick={() => setMobileMenu((v) => !v)}
              className="flex h-8 w-8 items-center justify-center rounded-full border xl:hidden"
              style={{ borderColor: 'var(--rm-sb-border)', color: 'var(--rm-sb-text)' }}
              aria-label="Open menu"
            >
              {mobileMenu ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {/* Dynamic Activity Shimmer Bar while syncing or agents running */}
        {(runInProgress || refreshing) && <div className="rm-progress-shimmer" />}

        {/* Compact Scrollable Tablet/Mobile Pill Row */}
        {mobileMenu && (
          <div className="flex flex-wrap gap-1.5 border-t px-4 py-3 xl:hidden" style={{ borderColor: 'var(--rm-sb-border)' }}>
              {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
              const active = nav === id;
              return (
                <button
                  key={id}
                  onClick={() => { setNav(id); setMobileMenu(false); }}
                  className="inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-bold"
                  style={
                    active
                      ? { backgroundColor: 'var(--rm-sb-active-text)', color: '#0d2624' }
                      : { backgroundColor: 'rgba(255,255,255,0.08)', color: 'var(--rm-sb-text)' }
                  }
                >
                  <Icon className="h-3.5 w-3.5" /> {label}
                </button>
              );
            })}
            <button
              onClick={handleSignOut}
              className="inline-flex items-center gap-1.5 rounded-full border border-rose-400/50 px-3 py-1.5 text-xs font-bold text-rose-200"
            >
              <LogOut className="h-3.5 w-3.5" /> Sign Out ({user.is_demo ? 'Demo' : user.name.split(' ')[0]})
            </button>
          </div>
        )}
      </header>

      {/* Full-Width Main Content with Smooth Page Entrance (+ bottom pad for mobile app nav) */}
      <main
        key={nav}
        className="rm-page-enter mx-auto w-full min-w-0 max-w-[1520px] flex-1 space-y-5 overflow-x-clip px-3 py-4 pb-24 sm:p-6 lg:pb-6"
        onClick={() => moreOpen && setMoreOpen(false)}
      >
        {error && (
          <div className="flex items-center gap-2 rounded-xl border px-4 py-3 text-xs font-semibold" style={{ backgroundColor: 'var(--rm-rose-soft)', borderColor: 'var(--rm-rose)', color: 'var(--rm-rose)' }}>
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

          {nav === 'overview' && (
            <OverviewView
              theme={theme}
              user={user}
              network={network}
              hazards={hazards}
              weather={weather}
              news={news}
              runs={runs}
              onNavigate={setNav}
              onStartDemo={() => handlePreset('suez_blockage')}
              onInvestigateHazard={handleInvestigateHazard}
              onAnalyzeNews={handleAnalyzeNews}
              onSimulatePort={handleSimulateNodeOutage}
              onSelectRun={handleSelectRun}
            />
          )}

          {nav === 'map' && (
            <div className="space-y-4">
              {/* Live Real-World Weather Alert Bridge (Auto-detected from Open-Meteo) */}
              {topWeatherRiskPort && !dismissedWeatherAlert && (
                <div
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-2.5 text-xs"
                  style={{ backgroundColor: 'var(--rm-amber-soft)', borderColor: 'var(--rm-amber)', color: 'var(--rm-text)' }}
                >
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4 shrink-0" style={{ color: 'var(--rm-amber)' }} />
                    <span>
                      <strong>LIVE Sea Advisory:</strong> {topWeatherRiskPort.port_name} ({topWeatherRiskPort.unlocode}) has{' '}
                      <strong>{topWeatherRiskPort.wave_height_m ?? '—'}m waves</strong> and{' '}
                      <strong>{topWeatherRiskPort.wind_gusts_kmh != null ? Math.round(topWeatherRiskPort.wind_gusts_kmh) : '—'} km/h gusts</strong> right now.
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() =>
                        handleSimulateNodeOutage({
                          code: topWeatherRiskPort.unlocode,
                          name: topWeatherRiskPort.port_name,
                          country: topWeatherRiskPort.country,
                        })
                      }
                      className="rounded-lg px-3 py-1 font-bold text-white transition hover:opacity-90"
                      style={{ backgroundColor: 'var(--rm-amber)' }}
                    >
                      Assess Impact →
                    </button>
                    <button onClick={() => setDismissedWeatherAlert(true)} className="px-1 font-bold opacity-60 hover:opacity-100">✕</button>
                  </div>
                </div>
              )}

              {/* Friendly 3-Step Onboarding Strip so anyone understands in 5 seconds */}
              {showWelcome && !activeRun && (
                <div className="rm-card flex flex-wrap items-center justify-between gap-4 rounded-2xl p-4">
                  <div className="space-y-1 max-w-2xl">
                    <p className="text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-accent-text)' }}>
                      New here? Try it in 1 click
                    </p>
                    <p className="text-sm font-bold" style={{ color: 'var(--rm-text)' }}>
                      1. Break a route &nbsp;→&nbsp; 2. Watch 5 AI agents pick a new path &nbsp;→&nbsp; 3. Approve or undo
                    </p>
                    <p className="text-xs" style={{ color: 'var(--rm-text-muted)' }}>
                      Powered by live NASA, USGS, UN disaster alerts &amp; Open-Meteo port wave data.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      onClick={() => handlePreset('suez_blockage')}
                      className="rm-btn-primary inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold shadow-sm transition"
                    >
                      <Play className="h-3.5 w-3.5" /> Demo: Block Suez Canal
                    </button>
                    <button
                      onClick={() => setGuideOpen(true)}
                      className="rounded-xl border px-3.5 py-2.5 text-xs font-bold"
                      style={{ borderColor: 'var(--rm-border-strong)', color: 'var(--rm-text)' }}
                    >
                      How it works
                    </button>
                    <button onClick={() => setShowWelcome(false)} className="p-1.5" style={{ color: 'var(--rm-text-subtle)' }} aria-label="Dismiss">
                      <X className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              )}

              {/* Step 1: Simple Disruption Picker Bar */}
              <div className="rm-card rounded-2xl p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-text)' }}>
                    <Zap className="h-4 w-4" style={{ color: 'var(--rm-amber)' }} />
                    Step 1 — Pick a Disruption (or type your own)
                  </h2>
                  <button
                    onClick={() => setShowAdvanced((v) => !v)}
                    className="inline-flex items-center gap-1 text-[11px] font-bold hover:opacity-75"
                    style={{ color: 'var(--rm-accent-text)' }}
                  >
                    <SlidersHorizontal className="h-3.5 w-3.5" />
                    {showAdvanced ? 'Hide Rules' : 'Settings'}
                  </button>
                </div>

                <div className="flex flex-wrap gap-2">
                  {presets.map((p) => (
                    <button
                      key={p.id}
                      disabled={runInProgress}
                      onClick={() => handlePreset(p.id)}
                      className="inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-bold transition hover:opacity-85 disabled:opacity-50"
                      style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}
                    >
                      <Play className="h-3 w-3" style={{ color: 'var(--rm-accent)' }} />
                      {p.title.split('(')[0].trim()}
                    </button>
                  ))}
                </div>

                <form onSubmit={handleCustomSubmit} className="flex flex-col gap-2 sm:flex-row">
                  <input
                    value={customText}
                    onChange={(e) => setCustomText(e.target.value)}
                    placeholder="Or type any problem (e.g. 'Port strike closes Rotterdam for 6 days')..."
                    className="flex-1 rounded-xl border px-3.5 py-2.5 text-xs font-medium focus:outline-none"
                    style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}
                  />
                  <button
                    type="submit"
                    disabled={runInProgress || !customText.trim()}
                    className="rm-btn-primary inline-flex items-center justify-center gap-2 rounded-xl px-5 py-2.5 text-xs font-bold disabled:opacity-50"
                  >
                    <Play className="h-3.5 w-3.5" /> Run Agents
                  </button>
                </form>

                {showAdvanced && (
                  <div className="flex flex-wrap items-center gap-4 border-t pt-3 text-xs" style={{ borderColor: 'var(--rm-border)', color: 'var(--rm-text-muted)' }}>
                    <label className="inline-flex items-center gap-2 font-semibold">
                      Priority:
                      <select
                        value={priority}
                        onChange={(e) => setPriority(e.target.value)}
                        className="rounded-md border px-2 py-1 text-xs font-bold"
                        style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface)', color: 'var(--rm-text)' }}
                      >
                        <option value="balanced">Balanced</option>
                        <option value="fastest">Fastest (SLA)</option>
                        <option value="cheapest">Cheapest</option>
                        <option value="lowest_co2">Lowest CO₂e</option>
                      </select>
                    </label>
                    <label className="inline-flex items-center gap-2 font-semibold">
                      Auto-approve limit: ${Math.round(autoCap / 1000)}k
                      <input type="range" min={10000} max={200000} step={5000} value={autoCap} onChange={(e) => setAutoCap(Number(e.target.value))} style={{ accentColor: 'var(--rm-accent)' }} />
                    </label>
                    <label className="inline-flex cursor-pointer items-center gap-1.5 font-semibold">
                      <input type="checkbox" checked={allowSplit} onChange={(e) => setAllowSplit(e.target.checked)} style={{ accentColor: 'var(--rm-accent)' }} />
                      Allow split shipments
                    </label>
                    <div className="flex w-full flex-wrap items-center gap-3 pt-1 sm:w-auto sm:border-l sm:pl-3 sm:pt-0" style={{ borderColor: 'var(--rm-border)' }}>
                      <span className="font-bold uppercase tracking-wider text-[10px]" style={{ color: 'var(--rm-text-subtle)' }}>Rate Spike What-If:</span>
                      {['ocean', 'air', 'rail'].map((mode) => (
                        <label key={mode} className="inline-flex items-center gap-1.5 font-semibold capitalize">
                          {mode} {rateMults[mode].toFixed(1)}×
                          <input
                            type="range"
                            min={0.5}
                            max={3.0}
                            step={0.1}
                            value={rateMults[mode]}
                            onChange={(e) => setRateMults((prev) => ({ ...prev, [mode]: Number(e.target.value) }))}
                            className="w-16"
                            style={{ accentColor: mode === 'air' ? 'var(--rm-plum)' : mode === 'rail' ? 'var(--rm-amber)' : 'var(--rm-accent)' }}
                          />
                        </label>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Step 2: Dual Map Engine (3D Globe OR Google-Maps-style Satellite/Terrain Leaflet) | Live 5-Agent Log */}
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div
                  className="inline-flex items-center rounded-xl border p-1"
                  style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface)' }}
                >
                  <button
                    onClick={() => setMapEngine('globe')}
                    className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold transition"
                    style={mapEngine === 'globe' ? { backgroundColor: 'var(--rm-sidebar)', color: '#5eead4' } : { color: 'var(--rm-text-muted)' }}
                  >
                    <Globe2 className="h-3.5 w-3.5" /> 3D Globe
                  </button>
                  <button
                    onClick={() => setMapEngine('leaflet')}
                    className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold transition"
                    style={mapEngine === 'leaflet' ? { backgroundColor: 'var(--rm-accent)', color: '#ffffff' } : { color: 'var(--rm-text-muted)' }}
                  >
                    <Satellite className="h-3.5 w-3.5" /> Satellite · Terrain · Street
                  </button>
                </div>
                <span className="text-[11px] font-medium inline-flex items-center gap-1.5" style={{ color: 'var(--rm-text-muted)' }}>
                  <MapIcon className="h-3.5 w-3.5" />
                  {mapEngine === 'globe'
                    ? 'Interactive WebGL-free 3D vector globe · Official India boundary'
                    : 'Esri Satellite, OpenTopoMap Terrain, Hybrid, Street & Dark Ops + Hub Search'}
                </span>
              </div>

              <div className="grid min-w-0 gap-5 xl:grid-cols-12">
                <div className="min-w-0 xl:col-span-8">
                  {mapEngine === 'globe' ? (
                    <WorldMap
                      theme={theme}
                      nodes={network?.nodes || []}
                      lanes={network?.lanes || []}
                      hazards={hazards?.events || []}
                      weatherPorts={weather?.ports || []}
                      activeRun={activeRun}
                      onInvestigateHazard={handleInvestigateHazard}
                      onSimulateNodeOutage={handleSimulateNodeOutage}
                    />
                  ) : (
                    <LeafletMap
                      theme={theme}
                      nodes={network?.nodes || []}
                      lanes={network?.lanes || []}
                      hazards={hazards?.events || []}
                      weatherPorts={weather?.ports || []}
                      activeRun={activeRun}
                      onInvestigateHazard={handleInvestigateHazard}
                      onSimulateNodeOutage={handleSimulateNodeOutage}
                      onSwitchToGlobe={() => setMapEngine('globe')}
                    />
                  )}
                </div>
                <div className="min-w-0 xl:col-span-4">
                  <AgentTracePanel traces={liveTraces} running={runInProgress} activeRun={activeRun} />
                </div>
              </div>

              {/* Step 3: Next-Action Bar */}
              {activeRun && (
                <div className="rm-card flex flex-wrap items-center justify-between gap-3 rounded-2xl px-5 py-4">
                  <div>
                    <p className="text-[11px] font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-accent-text)' }}>
                      Step 3 — Review Decision
                    </p>
                    <p className="text-sm font-bold" style={{ color: 'var(--rm-text)' }}>
                      {activeRun.total_shipments_impacted} order(s) analyzed · Estimated fines avoided:{' '}
                      <span style={{ color: 'var(--rm-emerald)' }}>${Math.round(activeRun.total_sla_saved_usd || 0).toLocaleString()}</span>
                    </p>
                  </div>
                  <button
                    onClick={() => setNav('decisions')}
                    className="rm-btn-primary inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold"
                  >
                    Open Decisions &amp; Approvals <ArrowRight className="h-4 w-4" />
                  </button>
                </div>
              )}
            </div>
          )}

          {nav === 'decisions' && (
            <DecisionsView theme={theme} nodes={network?.nodes || []} activeRun={activeRun} busyAction={busyAction} onApprove={handleApprove} onReject={handleReject} onRollback={handleRollback} />
          )}

          {nav === 'compare' && <RouteCompareView theme={theme} nodes={network?.nodes || []} />}

          {nav === 'bom' && (
            <BomGraphView
              nodes={network?.nodes || []}
              dependencies={network?.dependencies || []}
              onSimulateNodeOutage={handleSimulateNodeOutage}
            />
          )}

          {nav === 'signals' && (
            <LiveSignalsView
              hazards={hazards}
              weather={weather}
              news={news}
              nodes={network?.nodes || []}
              refreshing={refreshing}
              onRefresh={handleRefreshFeeds}
              onInvestigateHazard={handleInvestigateHazard}
              onAnalyzeNews={handleAnalyzeNews}
            />
          )}

          {nav === 'shipments' && (
            <ShipmentsView shipments={network?.shipments || []} nodes={network?.nodes || []} onReload={reloadRunsAndTwin} />
          )}
          {nav === 'eval' && <EvalView theme={theme} />}
          {nav === 'transparency' && <TransparencyView />}
          {nav === 'audit' && <AuditView runs={runs} auditLog={auditLog} onSelectRun={handleSelectRun} />}
      </main>

      <GuideModal open={guideOpen} onClose={() => setGuideOpen(false)} onStartDemo={() => handlePreset('suez_blockage')} />
      <CopilotDrawer open={copilotOpen} onClose={() => setCopilotOpen(false)} activeRun={activeRun} />

      {/* Mobile App-Style Fixed Bottom Navigation Dock (visible on phones & tablets < lg) */}
      <nav
        aria-label="Mobile navigation"
        className="rm-mobile-nav fixed inset-x-0 bottom-0 z-40 grid grid-cols-5 border-t px-1 pt-1.5 backdrop-blur-md lg:hidden"
      >
        {[
          { id: 'overview', label: 'Home', icon: LayoutDashboard },
          { id: 'map', label: 'Map', icon: Globe2 },
          { id: 'signals', label: 'Alerts', icon: Activity },
          { id: 'decisions', label: 'Decide', icon: ClipboardCheck },
          { id: '__more', label: 'More', icon: Menu },
        ].map(({ id, label, icon: Icon }) => {
          const active = id === '__more' ? mobileMenu : nav === id;
          return (
            <button
              key={id}
              onClick={() => {
                if (id === '__more') {
                  setMobileMenu((v) => !v);
                  window.scrollTo({ top: 0, behavior: 'smooth' });
                } else {
                  setNav(id);
                  setMobileMenu(false);
                }
              }}
              className="relative flex flex-col items-center justify-center gap-0.5 rounded-xl py-1.5 text-[10px] font-bold transition"
              style={{ color: active ? '#5eead4' : 'var(--rm-sb-muted)' }}
            >
              <Icon className="h-5 w-5" />
              <span>{label}</span>
              {id === 'decisions' && activeRun?.status === 'awaiting_approval' && (
                <span className="absolute right-4 top-1 h-2 w-2 rounded-full bg-amber-400" />
              )}
            </button>
          );
        })}
      </nav>
    </div>
  );
}
