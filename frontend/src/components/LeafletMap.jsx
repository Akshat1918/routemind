import { useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import {
  Anchor,
  Compass,
  Crosshair,
  Layers,
  Maximize2,
  Minimize2,
  Minus,
  Mountain,
  Plane,
  Plus,
  Search,
  TrainFront,
  AlertTriangle,
  Waves,
  Map as MapIcon,
  Satellite,
  Moon,
  X,
} from 'lucide-react';
import indiaComposite from '../data/india-composite.json';

const BASEMAPS = {
  street: {
    id: 'street',
    label: 'Street',
    icon: MapIcon,
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',
    attribution: 'Tiles &copy; Esri — Source: Esri, TomTom, Garmin, FAO, NOAA, USGS',
    maxZoom: 18,
  },
  satellite: {
    id: 'satellite',
    label: 'Satellite',
    icon: Satellite,
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    attribution: 'Tiles &copy; Esri — Maxar, Earthstar Geographics, GIS User Community',
    maxZoom: 18,
  },
  hybrid: {
    id: 'hybrid',
    label: 'Hybrid',
    icon: Layers,
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    overlay: 'https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',
    attribution: 'Tiles &copy; Esri — World Imagery &amp; Boundaries',
    maxZoom: 18,
  },
  terrain: {
    id: 'terrain',
    label: 'Terrain',
    icon: Mountain,
    url: 'https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png',
    attribution: 'Map data &copy; OpenStreetMap contributors &copy; OpenTopoMap (CC-BY-SA)',
    maxZoom: 17,
  },
  ocean: {
    id: 'ocean',
    label: 'Ocean',
    icon: Waves,
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/{z}/{y}/{x}',
    overlay: 'https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',
    attribution: 'Tiles &copy; Esri — GEBCO, NOAA, Garmin, NGS',
    maxZoom: 13,
  },
  dark: {
    id: 'dark',
    label: 'Dark Ops',
    icon: Moon,
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}',
    overlay: 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}',
    attribution: 'Tiles &copy; Esri — HERE, Garmin, OpenStreetMap',
    maxZoom: 16,
  },
};

function modeColor(mode, isDark) {
  if (mode === 'air') return isDark ? '#c084fc' : '#7e22ce';
  if (mode === 'rail') return isDark ? '#fbbf24' : '#b45309';
  if (mode === 'road') return isDark ? '#a8a29e' : '#57534e';
  return isDark ? '#2dd4bf' : '#0f766e';
}

export default function LeafletMap({
  theme = 'light',
  nodes = [],
  lanes = [],
  hazards = [],
  weatherPorts = [],
  activeRun = null,
  selectedShipmentId = '',
  onInvestigateHazard,
  onSimulateNodeOutage,
  onSwitchToGlobe,
}) {
  const isDark = theme === 'dark';
  const wrapRef = useRef(null);
  const mapElRef = useRef(null);
  const mapRef = useRef(null);
  const tileRef = useRef(null);
  const labelTileRef = useRef(null);
  const overlayGroupRef = useRef(null);
  const indiaRef = useRef(null);

  const [basemap, setBasemap] = useState(isDark ? 'dark' : 'satellite');
  const [layersOpen, setLayersOpen] = useState(false);
  const [showSea, setShowSea] = useState(true);
  const [showAir, setShowAir] = useState(false);
  const [showRail, setShowRail] = useState(false);
  const [showHazards, setShowHazards] = useState(true);
  const [showWeather, setShowWeather] = useState(true);
  const [searchQ, setSearchQ] = useState('');
  const [searchOpen, setSearchOpen] = useState(false);
  const [cursorCoords, setCursorCoords] = useState(null);
  const [fullscreen, setFullscreen] = useState(false);
  const [tileNotice, setTileNotice] = useState('');

  const weatherByCode = useMemo(() => {
    const m = {};
    weatherPorts.forEach((w) => { m[w.unlocode] = w; });
    return m;
  }, [weatherPorts]);

  const nodesByCode = useMemo(() => {
    const m = {};
    nodes.forEach((n) => { m[n.code] = n; });
    return m;
  }, [nodes]);

  const searchMatches = useMemo(() => {
    const q = searchQ.trim().toLowerCase();
    if (!q) return [];
    return nodes
      .filter(
        (n) =>
          n.code.toLowerCase().includes(q) ||
          n.name.toLowerCase().includes(q) ||
          (n.country || '').toLowerCase().includes(q)
      )
      .slice(0, 6);
  }, [nodes, searchQ]);

  // Initialize Leaflet map once
  useEffect(() => {
    if (!mapElRef.current || mapRef.current) return;
    const map = L.map(mapElRef.current, {
      center: [22, 20],
      zoom: 2.5,
      minZoom: 2,
      maxZoom: 18,
      zoomControl: false,
      worldCopyJump: true,
    });
    L.control.scale({ imperial: false, position: 'bottomleft' }).addTo(map);
    overlayGroupRef.current = L.layerGroup().addTo(map);

    map.on('mousemove', (e) => {
      setCursorCoords({ lat: e.latlng.lat.toFixed(3), lng: e.latlng.lng.toFixed(3) });
    });
    map.on('mouseout', () => setCursorCoords(null));

    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Swap basemap tiles (Street / Satellite / Hybrid / Terrain / Dark Ops)
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const cfg = BASEMAPS[basemap] || BASEMAPS.satellite;
    setTileNotice('');

    if (tileRef.current) map.removeLayer(tileRef.current);
    if (labelTileRef.current) {
      map.removeLayer(labelTileRef.current);
      labelTileRef.current = null;
    }

    const baseLayer = L.tileLayer(cfg.url, {
      attribution: cfg.attribution,
      maxZoom: cfg.maxZoom,
    });
    let errCount = 0;
    baseLayer.on('tileerror', () => {
      errCount += 1;
      if (errCount === 4) {
        setTileNotice('Some external map tiles could not load (check internet/firewall). Switch to 3D Globe for offline vector geometry.');
      }
    });
    baseLayer.addTo(map);
    tileRef.current = baseLayer;

    if (cfg.overlay) {
      labelTileRef.current = L.tileLayer(cfg.overlay, { maxZoom: cfg.maxZoom }).addTo(map);
    }

    // Re-render official India boundary crisply on top of tile layer (Data{Meet} CC BY 4.0)
    if (indiaRef.current) map.removeLayer(indiaRef.current);
    const isLightTiles = basemap === 'street' || basemap === 'terrain' || basemap === 'ocean';
    indiaRef.current = L.geoJSON(indiaComposite, {
      interactive: false,
      style: {
        color: isLightTiles ? '#0f766e' : '#5eead4',
        weight: 1.4,
        opacity: 0.72,
        fillOpacity: 0.04,
        dashArray: '',
      },
    }).addTo(map);
  }, [basemap]);

  // Draw dynamic overlays: lanes, active run reroutes, weather rings, hubs, live hazards
  useEffect(() => {
    const map = mapRef.current;
    const group = overlayGroupRef.current;
    if (!map || !group) return;
    group.clearLayers();

    const blockedSet = new Set(activeRun?.blocked_nodes || []);
    const disruptedLanes = new Set();
    const reroutedLanes = new Set();
    const activeRecs = (activeRun?.recommendations || []).filter(
      (r) => !selectedShipmentId || r.shipment_id === selectedShipmentId
    );
    activeRecs.forEach((r) => {
      (r.previous_route || []).forEach((id) => disruptedLanes.add(id));
      if (r.selected_strategy === 'split_shipment' && r.split_plan) {
        (r.split_plan.urgent_option?.lane_ids || []).forEach((id) => reroutedLanes.add(id));
        (r.split_plan.bulk_option?.lane_ids || []).forEach((id) => reroutedLanes.add(id));
      } else {
        (r.selected_option?.lane_ids || []).forEach((id) => reroutedLanes.add(id));
      }
    });

    // Draw lanes
    lanes.forEach((ln) => {
      const isHighlight = disruptedLanes.has(ln.id) || reroutedLanes.has(ln.id);
      if (!isHighlight) {
        if (ln.mode === 'ocean' && !showSea) return;
        if (ln.mode === 'air' && !showAir) return;
        if ((ln.mode === 'rail' || ln.mode === 'road') && !showRail) return;
      }
      const orig = nodesByCode[ln.origin_code];
      const dest = nodesByCode[ln.dest_code];
      if (!orig || !dest) return;

      const pts = [];
      pts.push([orig.latitude, orig.longitude]);
      (ln.waypoints || []).forEach((wp) => {
        if (Array.isArray(wp) && wp.length === 2) pts.push([wp[1], wp[0]]);
      });
      pts.push([dest.latitude, dest.longitude]);

      const color = disruptedLanes.has(ln.id)
        ? '#f43f5e'
        : reroutedLanes.has(ln.id)
        ? '#10b981'
        : modeColor(ln.mode, basemap === 'satellite' || basemap === 'hybrid' || basemap === 'dark');

      const poly = L.polyline(pts, {
        color,
        weight: isHighlight ? 3.5 : 1.5,
        opacity: isHighlight ? 0.95 : 0.48,
        dashArray: disruptedLanes.has(ln.id) ? '6,6' : ln.mode === 'air' ? '3,5' : null,
      });
      poly.bindTooltip(
        `<div style="font-size:11px;line-height:1.35"><strong>${ln.corridor_name}</strong><br/>${ln.mode.toUpperCase()} · ${Math.round(ln.distance_km).toLocaleString()} km · Util ${Math.round((ln.utilization || 0) * 100)}%</div>`,
        { sticky: true }
      );
      poly.addTo(group);
    });

    // Open-Meteo marine risk rings
    if (showWeather) {
      weatherPorts.forEach((wp) => {
        if (!wp.risk_level || wp.risk_level === 'normal' || wp.risk_level === 'unknown') return;
        const ringColor = wp.risk_level === 'severe' ? '#f43f5e' : '#f59e0b';
        L.circle([wp.latitude, wp.longitude], {
          radius: wp.risk_level === 'severe' ? 320000 : 210000,
          color: ringColor,
          fillColor: ringColor,
          fillOpacity: 0.14,
          weight: 1.5,
          dashArray: '4,4',
          interactive: false,
        }).addTo(group);
      });
    }

    // Live hazard markers
    if (showHazards) {
      hazards.slice(0, 80).forEach((ev) => {
        if (ev.latitude == null || ev.longitude == null) return;
        const sevCol = ev.severity === 'critical' ? '#f43f5e' : ev.severity === 'high' ? '#f97316' : '#fbbf24';
        const m = L.circleMarker([ev.latitude, ev.longitude], {
          radius: ev.severity === 'critical' ? 7 : 5.5,
          color: '#ffffff',
          weight: 1.2,
          fillColor: sevCol,
          fillOpacity: 0.9,
        });
        const popupEl = document.createElement('div');
        popupEl.style.minWidth = '200px';
        popupEl.style.fontSize = '12px';
        popupEl.innerHTML = `
          <div style="font-weight:800;color:#1a1917;margin-bottom:3px">${ev.title}</div>
          <div style="font-size:10px;text-transform:uppercase;color:${sevCol};font-weight:700;margin-bottom:6px">LIVE · ${ev.source_name} · ${ev.severity}</div>
        `;
        if (onInvestigateHazard) {
          const btn = document.createElement('button');
          btn.textContent = 'Analyze with 5 AI Agents →';
          btn.style.cssText = 'background:#0f766e;color:#fff;border:none;border-radius:8px;padding:6px 10px;font-size:11px;font-weight:700;cursor:pointer;width:100%';
          btn.onclick = () => onInvestigateHazard(ev);
          popupEl.appendChild(btn);
        }
        m.bindPopup(popupEl);
        m.addTo(group);
      });
    }

    // 50 verified global hub markers
    nodes.forEach((n) => {
      const blocked = blockedSet.has(n.code);
      const wx = weatherByCode[n.code];
      const fill = blocked
        ? '#f43f5e'
        : n.node_type === 'port'
        ? '#14b8a6'
        : n.node_type === 'air_hub'
        ? '#a855f7'
        : n.node_type === 'supplier'
        ? '#f59e0b'
        : '#ec4899';

      const m = L.circleMarker([n.latitude, n.longitude], {
        radius: blocked ? 8.5 : n.node_type === 'port' ? 5.5 : 6,
        color: '#ffffff',
        weight: blocked ? 2.2 : 1.5,
        fillColor: fill,
        fillOpacity: 0.96,
      });
      m.bindTooltip(`${n.code} · ${n.name}`, { direction: 'top', offset: [0, -6] });

      const popupEl = document.createElement('div');
      popupEl.style.minWidth = '210px';
      popupEl.style.fontSize = '12px';
      const wxLine = wx
        ? `<div style="margin:6px 0;padding:5px 7px;background:#f3efe6;border-radius:6px;font-size:11px;color:#1a1917">
             Waves: <strong>${wx.wave_height_m ?? '—'}m</strong> · Gusts: <strong>${wx.wind_gusts_kmh != null ? Math.round(wx.wind_gusts_kmh) : '—'} km/h</strong> · ${wx.temperature_c != null ? `${Math.round(wx.temperature_c)}°C` : '—'}
           </div>`
        : '';
      popupEl.innerHTML = `
        <div style="font-size:10px;font-weight:800;color:#0f766e">${n.code} · ${n.node_type.replace('_', ' ').toUpperCase()}</div>
        <div style="font-weight:800;color:#1a1917">${n.name}</div>
        <div style="font-size:11px;color:#57524a">${n.country} · Rel ${Math.round((n.reliability_score || 0.9) * 100)}%</div>
        ${wxLine}
      `;
      if (onSimulateNodeOutage) {
        const btn = document.createElement('button');
        btn.textContent = `Simulate Outage at ${n.code}`;
        btn.style.cssText = 'background:#be123c;color:#fff;border:none;border-radius:8px;padding:6px 10px;font-size:11px;font-weight:700;cursor:pointer;width:100%;margin-top:4px';
        btn.onclick = () => onSimulateNodeOutage(n);
        popupEl.appendChild(btn);
      }
      m.bindPopup(popupEl);
      m.addTo(group);
    });
  }, [nodes, lanes, hazards, weatherPorts, activeRun, selectedShipmentId, showSea, showAir, showRail, showHazards, showWeather, basemap, nodesByCode, weatherByCode, onInvestigateHazard, onSimulateNodeOutage]);

  // Auto-fly to blocked node when a run starts
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !activeRun?.blocked_nodes?.length) return;
    const target = nodesByCode[activeRun.blocked_nodes[0]];
    if (target) {
      map.flyTo([target.latitude, target.longitude], 4.5, { duration: 1.1 });
    }
  }, [activeRun?.id, nodesByCode]);

  // Sync fullscreen resizing
  useEffect(() => {
    const onFsChange = () => {
      setFullscreen(Boolean(document.fullscreenElement));
      setTimeout(() => mapRef.current?.invalidateSize(), 150);
    };
    document.addEventListener('fullscreenchange', onFsChange);
    return () => document.removeEventListener('fullscreenchange', onFsChange);
  }, []);

  const toggleFullscreen = () => {
    if (!wrapRef.current) return;
    if (!document.fullscreenElement) wrapRef.current.requestFullscreen?.();
    else document.exitFullscreen?.();
  };

  const jumpToHub = (n) => {
    mapRef.current?.flyTo([n.latitude, n.longitude], 7, { duration: 0.9 });
    setSearchQ(`${n.code} · ${n.name}`);
    setSearchOpen(false);
  };

  return (
    <div
      ref={wrapRef}
      className="rm-card relative overflow-hidden rounded-2xl"
      style={{ height: fullscreen ? '100vh' : '540px' }}
    >
      <div ref={mapElRef} className="h-full w-full z-0" />

      {/* Google-Maps-Style Top-Left Search Box + Hub Jump */}
      <div className="absolute left-3 top-3 z-[400] flex max-w-[calc(100%-64px)] flex-wrap items-center gap-2">
        <div className="relative max-w-full min-w-0">
          <div
            className="flex items-center gap-2 rounded-xl border px-3 py-2 shadow-lg backdrop-blur-md"
            style={{ backgroundColor: isDark ? 'rgba(27,25,22,0.92)' : 'rgba(252,250,246,0.94)', borderColor: 'var(--rm-border-strong)' }}
          >
            <Search className="h-3.5 w-3.5 shrink-0" style={{ color: 'var(--rm-accent)' }} />
            <input
              value={searchQ}
              onFocus={() => setSearchOpen(true)}
              onChange={(e) => { setSearchQ(e.target.value); setSearchOpen(true); }}
              placeholder="Search 50 hubs..."
              className="w-32 sm:w-56 min-w-0 bg-transparent text-xs font-medium focus:outline-none"
              style={{ color: 'var(--rm-text)' }}
            />
            {searchQ && (
              <button onClick={() => { setSearchQ(''); setSearchOpen(false); }} style={{ color: 'var(--rm-text-subtle)' }}>
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
          {searchOpen && searchMatches.length > 0 && (
            <div
              className="absolute left-0 top-full mt-1 w-full rounded-xl border p-1 shadow-xl backdrop-blur-md"
              style={{ backgroundColor: isDark ? 'rgba(27,25,22,0.96)' : 'rgba(252,250,246,0.97)', borderColor: 'var(--rm-border-strong)' }}
            >
              {searchMatches.map((n) => (
                <button
                  key={n.code}
                  onClick={() => jumpToHub(n)}
                  className="flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-xs hover:opacity-80"
                  style={{ color: 'var(--rm-text)' }}
                >
                  <span className="truncate font-semibold">{n.name}</span>
                  <span className="font-mono text-[10px] font-bold" style={{ color: 'var(--rm-accent-text)' }}>{n.code}</span>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Switch back to 3D Globe */}
        {onSwitchToGlobe && (
          <button
            onClick={onSwitchToGlobe}
            className="inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-bold shadow-lg backdrop-blur-md transition hover:scale-[1.02]"
            style={{ backgroundColor: 'var(--rm-sidebar)', borderColor: 'var(--rm-sb-border)', color: '#5eead4' }}
          >
            <Compass className="h-3.5 w-3.5" /> 3D Globe
          </button>
        )}
      </div>

      {/* Google-Maps-Style Vertical Mode/Layer Rail (Flexport-inspired!) */}
      <div
        className="absolute right-3 top-3 z-[400] flex flex-col gap-1.5 rounded-2xl border p-1.5 shadow-lg backdrop-blur-md"
        style={{ backgroundColor: isDark ? 'rgba(27,25,22,0.9)' : 'rgba(252,250,246,0.93)', borderColor: 'var(--rm-border-strong)' }}
      >
        <button onClick={() => setShowSea((v) => !v)} title="Toggle Sea Lanes" className="flex h-8 w-8 items-center justify-center rounded-xl transition" style={showSea ? { backgroundColor: 'var(--rm-accent)', color: '#fff' } : { color: 'var(--rm-text-muted)' }}><Anchor className="h-4 w-4" /></button>
        <button onClick={() => setShowAir((v) => !v)} title="Toggle Air Routes" className="flex h-8 w-8 items-center justify-center rounded-xl transition" style={showAir ? { backgroundColor: 'var(--rm-plum)', color: '#fff' } : { color: 'var(--rm-text-muted)' }}><Plane className="h-4 w-4" /></button>
        <button onClick={() => setShowRail((v) => !v)} title="Toggle Rail & Road" className="flex h-8 w-8 items-center justify-center rounded-xl transition" style={showRail ? { backgroundColor: 'var(--rm-amber)', color: '#fff' } : { color: 'var(--rm-text-muted)' }}><TrainFront className="h-4 w-4" /></button>
        <button onClick={() => setShowHazards((v) => !v)} title="Toggle Live Hazards" className="flex h-8 w-8 items-center justify-center rounded-xl transition" style={showHazards ? { backgroundColor: 'var(--rm-rose)', color: '#fff' } : { color: 'var(--rm-text-muted)' }}><AlertTriangle className="h-4 w-4" /></button>
        <button onClick={() => setShowWeather((v) => !v)} title="Toggle Wave Risk Rings" className="flex h-8 w-8 items-center justify-center rounded-xl transition" style={showWeather ? { backgroundColor: 'var(--rm-amber)', color: '#fff' } : { color: 'var(--rm-text-muted)' }}><Waves className="h-4 w-4" /></button>
      </div>

      {/* Bottom-Right Google Maps Controls (Zoom, Reset, Fullscreen) */}
      <div
        className="absolute right-3 bottom-7 z-[400] flex flex-col gap-1 rounded-2xl border p-1 shadow-lg backdrop-blur-md"
        style={{ backgroundColor: isDark ? 'rgba(27,25,22,0.9)' : 'rgba(252,250,246,0.93)', borderColor: 'var(--rm-border-strong)' }}
      >
        <button onClick={() => mapRef.current?.zoomIn()} title="Zoom in" className="flex h-8 w-8 items-center justify-center rounded-xl hover:opacity-75" style={{ color: 'var(--rm-text)' }}><Plus className="h-4 w-4" /></button>
        <button onClick={() => mapRef.current?.zoomOut()} title="Zoom out" className="flex h-8 w-8 items-center justify-center rounded-xl hover:opacity-75" style={{ color: 'var(--rm-text)' }}><Minus className="h-4 w-4" /></button>
        <button onClick={() => mapRef.current?.flyTo([22, 20], 2.5, { duration: 0.8 })} title="Reset Global View" className="flex h-8 w-8 items-center justify-center rounded-xl hover:opacity-75" style={{ color: 'var(--rm-text)' }}><Crosshair className="h-4 w-4" /></button>
        <button onClick={toggleFullscreen} title="Toggle Fullscreen" className="flex h-8 w-8 items-center justify-center rounded-xl hover:opacity-75" style={{ color: 'var(--rm-text)' }}>{fullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}</button>
      </div>

      {/* Bottom-Left Google Maps Layer Switcher (Street / Satellite / Hybrid / Terrain / Dark Ops) */}
      <div className="absolute bottom-7 left-3 z-[400] flex max-w-[calc(100%-68px)] flex-wrap items-center gap-1.5">
        <button
          onClick={() => setLayersOpen((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-[11px] font-bold shadow-lg backdrop-blur-md"
          style={{ backgroundColor: isDark ? 'rgba(27,25,22,0.92)' : 'rgba(252,250,246,0.94)', borderColor: 'var(--rm-border-strong)', color: 'var(--rm-text)' }}
        >
          <Layers className="h-3.5 w-3.5" style={{ color: 'var(--rm-accent)' }} />
          {BASEMAPS[basemap]?.label}
        </button>

        {layersOpen && (
          <div
            className="flex flex-wrap items-center gap-1 rounded-xl border p-1 shadow-xl backdrop-blur-md"
            style={{ backgroundColor: isDark ? 'rgba(27,25,22,0.95)' : 'rgba(252,250,246,0.96)', borderColor: 'var(--rm-border-strong)' }}
          >
            {Object.values(BASEMAPS).map((bm) => {
              const Icon = bm.icon;
              const active = basemap === bm.id;
              return (
                <button
                  key={bm.id}
                  onClick={() => { setBasemap(bm.id); setLayersOpen(false); }}
                  className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-[11px] font-bold transition"
                  style={
                    active
                      ? { backgroundColor: 'var(--rm-accent)', color: '#ffffff' }
                      : { color: 'var(--rm-text)' }
                  }
                >
                  <Icon className="h-3 w-3" /> {bm.label}
                </button>
              );
            })}
          </div>
        )}

        {cursorCoords && (
          <span
            className="hidden sm:inline-block rounded-lg border px-2 py-1 font-mono text-[10px] font-semibold backdrop-blur-md"
            style={{ backgroundColor: isDark ? 'rgba(27,25,22,0.8)' : 'rgba(252,250,246,0.85)', borderColor: 'var(--rm-border)', color: 'var(--rm-text-muted)' }}
          >
            {cursorCoords.lat}°, {cursorCoords.lng}°
          </span>
        )}
      </div>

      {tileNotice && (
        <div
          className="absolute left-1/2 top-16 z-[410] -translate-x-1/2 rounded-xl border px-3.5 py-2 text-[11px] font-semibold shadow-lg"
          style={{ backgroundColor: 'var(--rm-amber-soft)', borderColor: 'var(--rm-amber)', color: 'var(--rm-amber)' }}
        >
          {tileNotice}
        </div>
      )}
    </div>
  );
}
