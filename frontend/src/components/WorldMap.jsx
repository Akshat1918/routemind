import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  geoArea,
  geoCentroid,
  geoDistance,
  geoGraticule10,
  geoInterpolate,
  geoNaturalEarth1,
  geoOrthographic,
  geoPath,
} from 'd3-geo';
import { feature } from 'topojson-client';
import countriesAtlas from 'world-atlas/countries-110m.json';
import indiaComposite from '../data/india-composite.json';
import {
  ArrowRight,
  Camera,
  Compass,
  ExternalLink,
  Globe2,
  Map as MapIcon,
  Minus,
  Pause,
  Play,
  Plus,
  RotateCcw,
  Waves,
  Wind,
  Zap,
} from 'lucide-react';
import NodeCodeBadge from './NodeCodeBadge.jsx';

// Warm editorial palettes — ZERO generic SaaS blue!
const PALETTES = {
  light: {
    backdrop: '#dfd9cc',
    oceanInner: '#f1ede3',
    oceanMid: '#dfe4db',
    oceanOuter: '#c8d1c5',
    haloInner: 'rgba(15, 118, 110, 0.22)',
    haloOuter: 'rgba(15, 118, 110, 0)',
    rim: 'rgba(15, 118, 110, 0.55)',
    graticule: 'rgba(71, 85, 76, 0.16)',
    land: '#b9c6b4',
    landStroke: '#6d7f69',
    countryLabel: 'rgba(34, 46, 35, 0.80)',
    nodeStroke: '#fcfaf6',
    label: '#161513',
    labelShadow: 'rgba(252, 250, 246, 0.94)',
    blockedLabel: '#9f1239',
    oceanLane: '#0f766e',
    airLane: '#7e22ce',
    railLane: '#b45309',
    roadLane: '#57534e',
    oldRoute: '#be123c',
    newRoute: '#047857',
    splitUrg: '#7e22ce',
    splitBulk: '#b45309',
    hazardHigh: '#be123c',
    hazardMed: '#b45309',
    stars: false,
  },
  dark: {
    backdrop: '#12110f',
    oceanInner: '#24211c',
    oceanMid: '#181613',
    oceanOuter: '#0e0d0b',
    haloInner: 'rgba(45, 212, 191, 0.18)',
    haloOuter: 'rgba(0, 0, 0, 0)',
    rim: 'rgba(45, 212, 191, 0.42)',
    graticule: 'rgba(194, 186, 176, 0.09)',
    land: '#2f2a23',
    landStroke: '#4f483c',
    countryLabel: 'rgba(214, 207, 196, 0.54)',
    nodeStroke: '#11100e',
    label: '#faf7f2',
    labelShadow: 'rgba(12, 11, 9, 0.95)',
    blockedLabel: '#fda4af',
    oceanLane: '#2dd4bf',
    airLane: '#c084fc',
    railLane: '#fbbf24',
    roadLane: '#a8a29e',
    oldRoute: '#fb7185',
    newRoute: '#34d399',
    splitUrg: '#c084fc',
    splitBulk: '#fbbf24',
    hazardHigh: '#fb7185',
    hazardMed: '#fbbf24',
    stars: true,
  },
};

const NODE_COLORS = {
  port: { light: '#0f766e', dark: '#2dd4bf' },
  air_hub: { light: '#7e22ce', dark: '#c084fc' },
  rail_hub: { light: '#b45309', dark: '#fbbf24' },
  supplier: { light: '#c2410c', dark: '#fb923c' },
  factory: { light: '#047857', dark: '#34d399' },
  dc: { light: '#44403c', dark: '#e7e5e4' },
};

const CAMERA_PRESETS = [
  { id: 'global', label: 'Global', lon: 25, lat: 20, zoom: 1.05 },
  { id: 'suez', label: 'Suez / Med', lon: 18, lat: 36, zoom: 2.3 },
  { id: 'asia', label: 'Asia-Pac', lon: 120, lat: 10, zoom: 1.8 },
  { id: 'americas', label: 'Americas', lon: -84, lat: 20, zoom: 1.75 },
  { id: 'africa', label: 'Africa / Cape', lon: 16, lat: -8, zoom: 1.85 },
];

const ALWAYS_LABELED = new Set([
  'CNSHA', 'SGSIN', 'NLRTM', 'EGPSD', 'USLAX', 'USNYC', 'USHOU', 'INNSA', 'INMAA',
  'PAPTY', 'ZADUR', 'JNB', 'AUSYD', 'NZAKL', 'BRSSZ', 'PECLL', 'MAPTM', 'NGAPP', 'IST',
]);

const STARS = Array.from({ length: 85 }, (_, i) => {
  const s1 = Math.sin(i * 127.1 + 311.7) * 43758.5453;
  const s2 = Math.sin(i * 269.5 + 183.3) * 43758.5453;
  const s3 = Math.sin(i * 419.2 + 71.1) * 43758.5453;
  return {
    x: s1 - Math.floor(s1),
    y: s2 - Math.floor(s2),
    r: 0.55 + (s3 - Math.floor(s3)) * 1.1,
    a: 0.14 + (s3 - Math.floor(s3)) * 0.35,
  };
});

function clamp(v, min, max) {
  return Math.max(min, Math.min(max, v));
}

function shortenLonDelta(from, to) {
  let d = ((to - from + 540) % 360) - 180;
  if (d < -180) d += 360;
  return d;
}

function routeNodesFromLanes(laneIds, lanesById) {
  const path = [];
  laneIds.forEach((lid, idx) => {
    const l = lanesById[lid];
    if (!l) return;
    if (idx === 0) path.push(l.origin_code);
    path.push(l.dest_code);
  });
  return path;
}

export default function WorldMap({
  theme = 'light',
  nodes = [],
  lanes = [],
  hazards = [],
  weatherPorts = [],
  activeRun = null,
  onInvestigateHazard,
  onSimulateNodeOutage,
}) {
  const [viewMode, setViewMode] = useState('3d');
  const [autoRotate, setAutoRotate] = useState(true);
  // Progressive disclosure: clean Sea-only idle default (hovering any port reveals ALL its corridors!)
  const [showModes, setShowModes] = useState({ ocean: true, air: false, rail: false, road: false });
  const [showHazards, setShowHazards] = useState(true);
  const [selected, setSelected] = useState(null); // pinned or hovered info card
  const [zoomPct, setZoomPct] = useState(105);
  const [focusedShipmentId, setFocusedShipmentId] = useState('ALL');

  const containerRef = useRef(null);
  const canvasRef = useRef(null);
  const sizeRef = useRef({ width: 960, height: 470, dpr: 1 });
  const cameraRef = useRef({
    lon: 25,
    lat: 20,
    zoom: 1.05,
    panX: 0,
    panY: 0,
    velLon: 0,
    velLat: 0,
    target: null,
  });
  const dragRef = useRef({ active: false, lastX: 0, lastY: 0, moved: false });
  const screenItemsRef = useRef([]);
  const screenLanesRef = useRef([]); // hit-test segments for lane hover tooltips
  const hoveredIdRef = useRef(null);
  const pinnedRef = useRef(false);
  const lastRunIdRef = useRef(null);

  const geoData = useMemo(() => {
    const geo = feature(countriesAtlas, countriesAtlas.objects.countries);
    // Replace default Natural Earth India feature (id '356') with official complete
    // composite India boundary (including full Jammu & Kashmir, Ladakh & Arunachal Pradesh).
    const otherCountries = geo.features.filter(
      (c) => String(c.id) !== '356' && c.properties?.name !== 'India'
    );
    const allCountries = [...otherCountries, indiaComposite];
    const labels = allCountries
      .map((c) => {
        const name = c.properties?.name;
        if (!name || name === 'Antarctica') return null;
        const area = geoArea(c);
        const centroid = geoCentroid(c);
        if (!centroid || Number.isNaN(centroid[0]) || Number.isNaN(centroid[1])) return null;
        return { name, area, lon: centroid[0], lat: centroid[1] };
      })
      .filter(Boolean)
      .sort((a, b) => b.area - a.area);
    return { countries: otherCountries, india: indiaComposite, labels, graticule: geoGraticule10() };
  }, []);

  const weatherByCode = useMemo(() => {
    const m = {};
    weatherPorts.forEach((p) => {
      m[p.unlocode] = p;
    });
    return m;
  }, [weatherPorts]);

  const roughSeaCount = useMemo(
    () => weatherPorts.filter((p) => p.risk_level && p.risk_level !== 'normal' && p.risk_level !== 'unknown').length,
    [weatherPorts]
  );
  const portCount = useMemo(() => nodes.filter((n) => n.node_type === 'port').length, [nodes]);

  const nodesByCode = useMemo(() => {
    const m = {};
    nodes.forEach((n) => {
      m[n.code] = n;
    });
    return m;
  }, [nodes]);

  const lanesById = useMemo(() => {
    const m = {};
    lanes.forEach((l) => {
      m[l.id] = l;
    });
    return m;
  }, [lanes]);

  const uniqueLanes = useMemo(() => lanes.filter((l) => !l.id.endsWith('-REV')), [lanes]);

  // Adjacency map so hovering/clicking a port highlights ONLY its direct corridors
  const connectedCountByCode = useMemo(() => {
    const counts = {};
    uniqueLanes.forEach((l) => {
      counts[l.origin_code] = (counts[l.origin_code] || 0) + 1;
      counts[l.dest_code] = (counts[l.dest_code] || 0) + 1;
    });
    return counts;
  }, [uniqueLanes]);

  const blockedNodes = useMemo(() => new Set(activeRun?.blocked_nodes || []), [activeRun]);
  const blockedLanes = useMemo(() => new Set(activeRun?.blocked_lanes || []), [activeRun]);

  useEffect(() => {
    if (activeRun?.recommendations?.length) {
      setFocusedShipmentId(activeRun.recommendations[0].shipment_id);
    } else {
      setFocusedShipmentId('ALL');
    }
  }, [activeRun?.id]);

  const activeRecs = useMemo(() => {
    const recs = activeRun?.recommendations || [];
    if (focusedShipmentId === 'ALL') return recs;
    return recs.filter((r) => r.shipment_id === focusedShipmentId);
  }, [activeRun, focusedShipmentId]);

  const focusedRec = activeRecs.length === 1 ? activeRecs[0] : null;

  const overlaySets = useMemo(() => {
    const prev = new Set();
    const rec = new Set();
    const sUrg = new Set();
    const sBlk = new Set();
    activeRecs.forEach((r) => {
      (r.previous_route || []).forEach((id) => prev.add(id));
      if (r.selected_strategy === 'split_shipment' && r.split_plan) {
        r.split_plan.urgent_route.lane_ids.forEach((id) => sUrg.add(id));
        r.split_plan.bulk_route.lane_ids.forEach((id) => sBlk.add(id));
      } else if (r.selected_option) {
        r.selected_option.lane_ids.forEach((id) => rec.add(id));
      }
    });
    return { prev, rec, sUrg, sBlk };
  }, [activeRecs]);

  const flyTo = useCallback((lon, lat, zoom) => {
    cameraRef.current.velLon = 0;
    cameraRef.current.velLat = 0;
    cameraRef.current.target = { lon, lat: clamp(lat, -68, 68), zoom: clamp(zoom, 0.85, 7.5) };
  }, []);

  useEffect(() => {
    if (!activeRun || !activeRun.blocked_nodes?.length) return;
    if (lastRunIdRef.current === activeRun.id) return;
    lastRunIdRef.current = activeRun.id;
    const hub = nodesByCode[activeRun.blocked_nodes[0]];
    if (hub) {
      setAutoRotate(false);
      flyTo(hub.longitude, hub.latitude, viewMode === '3d' ? 1.9 : 1.95);
    }
  }, [activeRun, nodesByCode, flyTo, viewMode]);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const resize = () => {
      const rect = el.getBoundingClientRect();
      const width = Math.max(320, Math.floor(rect.width));
      const height = Math.max(360, Math.floor(rect.height));
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      sizeRef.current = { width, height, dpr };
      const canvas = canvasRef.current;
      if (canvas) {
        canvas.width = Math.floor(width * dpr);
        canvas.height = Math.floor(height * dpr);
      }
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const propsRef = useRef({});
  propsRef.current = {
    theme,
    viewMode,
    autoRotate,
    showModes,
    showHazards,
    nodes,
    uniqueLanes,
    lanesById,
    hazards,
    weatherByCode,
    blockedNodes,
    blockedLanes,
    overlaySets,
    activeRun,
    geoData,
    selectedCode: selected?.type === 'node' ? selected.data.code : null,
  };

  useEffect(() => {
    let rafId = 0;
    let lastTs = performance.now();
    let lastZoomReport = 0;

    const frame = (now) => {
      const dt = Math.min((now - lastTs) / 1000, 0.05);
      lastTs = now;
      const t = now / 1000;

      const {
        theme: th,
        viewMode: mode,
        autoRotate: spin,
        showModes: sm,
        showHazards: sh,
        nodes: nodeList,
        uniqueLanes: laneList,
        lanesById: laneMap,
        hazards: hazardList,
        weatherByCode: wxMap,
        blockedNodes: blkNodes,
        blockedLanes: blkLanes,
        overlaySets: ov,
        activeRun: run,
        geoData: gd,
        selectedCode,
      } = propsRef.current;

      const pal = PALETTES[th] || PALETTES.light;
      const cam = cameraRef.current;
      const { width, height, dpr } = sizeRef.current;

      if (cam.target) {
        const ease = 1 - Math.exp(-dt * 5.2);
        cam.lon += shortenLonDelta(cam.lon, cam.target.lon) * ease;
        cam.lat += (cam.target.lat - cam.lat) * ease;
        cam.zoom += (cam.target.zoom - cam.zoom) * ease;
        cam.panX += (0 - cam.panX) * ease;
        cam.panY += (0 - cam.panY) * ease;
        if (
          Math.abs(shortenLonDelta(cam.lon, cam.target.lon)) < 0.08 &&
          Math.abs(cam.target.lat - cam.lat) < 0.08 &&
          Math.abs(cam.target.zoom - cam.zoom) < 0.01
        ) {
          cam.lon = cam.target.lon;
          cam.lat = cam.target.lat;
          cam.zoom = cam.target.zoom;
          cam.target = null;
        }
      } else if (!dragRef.current.active) {
        const friction = Math.exp(-dt * 4.5);
        if (mode === '3d') {
          cam.lon += cam.velLon * dt;
          cam.lat = clamp(cam.lat + cam.velLat * dt, -72, 72);
          cam.velLon *= friction;
          cam.velLat *= friction;
          if (Math.abs(cam.velLon) < 0.05) cam.velLon = 0;
          if (Math.abs(cam.velLat) < 0.05) cam.velLat = 0;
          if (spin && cam.velLon === 0 && cam.velLat === 0 && !hoveredIdRef.current && !pinnedRef.current) {
            cam.lon += dt * 3.0;
          }
        }
      }

      if (now - lastZoomReport > 120) {
        const nextPct = Math.round(cam.zoom * 100);
        setZoomPct((prev) => (prev === nextPct ? prev : nextPct));
        lastZoomReport = now;
      }

      const canvas = canvasRef.current;
      if (!canvas) {
        rafId = requestAnimationFrame(frame);
        return;
      }
      const ctx = canvas.getContext('2d');
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = pal.backdrop;
      ctx.fillRect(0, 0, width, height);

      const cx = width / 2;
      const cy = height / 2;

      if (mode === '3d' && pal.stars) {
        for (let i = 0; i < STARS.length; i++) {
          const st = STARS[i];
          ctx.fillStyle = `rgba(231, 225, 215, ${st.a})`;
          ctx.beginPath();
          ctx.arc(st.x * width, st.y * height, st.r, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      const baseRadius = Math.min(width, height) * 0.435;
      const radius = baseRadius * cam.zoom;
      const projection =
        mode === '3d'
          ? geoOrthographic()
              .translate([cx, cy])
              .scale(radius)
              .rotate([-cam.lon, -cam.lat, 0])
              .clipAngle(90)
          : geoNaturalEarth1()
              .translate([cx + cam.panX, cy + cam.panY])
              .scale(Math.min(width / 5.4, height / 2.75) * cam.zoom);

      const pathGen = geoPath(projection, ctx);
      const centerGeo = mode === '3d' ? [cam.lon, cam.lat] : null;
      const isVisible3D = (lon, lat) => !centerGeo || geoDistance([lon, lat], centerGeo) <= Math.PI / 2 - 0.02;

      const projectElevated = (lon, lat, altFrac) => {
        if (mode !== '3d' || altFrac <= 0) return projection([lon, lat]);
        return geoOrthographic()
          .translate([cx, cy])
          .scale(radius * (1 + altFrac))
          .rotate([-cam.lon, -cam.lat, 0])([lon, lat]);
      };

      if (mode === '3d') {
        const halo = ctx.createRadialGradient(cx, cy, radius * 0.94, cx, cy, radius * 1.15);
        halo.addColorStop(0, pal.haloInner);
        halo.addColorStop(1, pal.haloOuter);
        ctx.fillStyle = halo;
        ctx.beginPath();
        ctx.arc(cx, cy, radius * 1.15, 0, Math.PI * 2);
        ctx.fill();

        const ocean = ctx.createRadialGradient(
          cx - radius * 0.32,
          cy - radius * 0.3,
          radius * 0.08,
          cx,
          cy,
          radius
        );
        ocean.addColorStop(0, pal.oceanInner);
        ocean.addColorStop(0.58, pal.oceanMid);
        ocean.addColorStop(1, pal.oceanOuter);
        ctx.fillStyle = ocean;
        ctx.beginPath();
        ctx.arc(cx, cy, radius, 0, Math.PI * 2);
        ctx.fill();
      } else {
        ctx.beginPath();
        pathGen({ type: 'Sphere' });
        ctx.fillStyle = pal.oceanInner;
        ctx.fill();
        ctx.strokeStyle = pal.landStroke;
        ctx.lineWidth = 1;
        ctx.stroke();
      }

      ctx.beginPath();
      pathGen(gd.graticule);
      ctx.strokeStyle = pal.graticule;
      ctx.lineWidth = 0.6;
      ctx.stroke();

      ctx.beginPath();
      gd.countries.forEach((c) => pathGen(c));
      ctx.fillStyle = pal.land;
      ctx.fill();
      ctx.strokeStyle = pal.landStroke;
      ctx.lineWidth = cam.zoom > 2 ? 0.9 : 0.6;
      ctx.stroke();

      // Render official composite India boundary ON TOP so J&K / Ladakh / Arunachal
      // borders appear completely intact without overlapping neighbor LoC cuts.
      ctx.beginPath();
      pathGen(gd.india);
      ctx.fillStyle = pal.land;
      ctx.fill();
      ctx.strokeStyle = pal.landStroke;
      ctx.lineWidth = cam.zoom > 2 ? 0.95 : 0.65;
      ctx.stroke();

      if (mode === '3d') {
        ctx.beginPath();
        ctx.arc(cx, cy, radius, 0, Math.PI * 2);
        ctx.strokeStyle = pal.rim;
        ctx.lineWidth = 1.25;
        ctx.stroke();
      }

      // Country labels (zoom-aware, collision-avoiding)
      const minArea = cam.zoom >= 3.2 ? 0.0008 : cam.zoom >= 2.0 ? 0.004 : cam.zoom >= 1.35 ? 0.015 : 0.04;
      const placedBoxes = [];
      ctx.save();
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.font = `600 ${cam.zoom >= 2.2 ? 9.5 : 8.5}px "Plus Jakarta Sans", Inter, sans-serif`;
      for (let i = 0; i < gd.labels.length; i++) {
        const lbl = gd.labels[i];
        if (lbl.area < minArea) break;
        if (!isVisible3D(lbl.lon, lbl.lat)) continue;
        if (centerGeo && geoDistance([lbl.lon, lbl.lat], centerGeo) > Math.PI / 2 - 0.16) continue;
        const p = projection([lbl.lon, lbl.lat]);
        if (!p) continue;
        const [lx, ly] = p;
        if (lx < 16 || lx > width - 16 || ly < 16 || ly > height - 16) continue;
        const shortName = lbl.name === 'United States of America' ? 'United States' : lbl.name === 'United Kingdom' ? 'UK' : lbl.name;
        const tw = shortName.length * 5.6;
        let overlaps = false;
        for (let j = 0; j < placedBoxes.length; j++) {
          const b = placedBoxes[j];
          if (Math.abs(lx - b.x) < (tw + b.w) * 0.55 && Math.abs(ly - b.y) < 11) {
            overlaps = true;
            break;
          }
        }
        if (overlaps) continue;
        placedBoxes.push({ x: lx, y: ly, w: tw });
        ctx.fillStyle = pal.countryLabel;
        ctx.fillText(shortName.toUpperCase(), lx, ly);
      }
      ctx.restore();

      const modeColor = {
        ocean: pal.oceanLane,
        air: pal.airLane,
        rail: pal.railLane,
        road: pal.roadLane,
      };

      const hitLanes = [];

      const drawLane = (lane, stroke, lw, { dash = null, elevated = false, packetColor = null, speed = 0.24, phaseOffset = 0, opacity = 0.85, trackHit = false } = {}) => {
        if (!lane?.waypoints || lane.waypoints.length < 2) return;
        ctx.save();
        ctx.globalAlpha = opacity;
        ctx.strokeStyle = stroke;
        ctx.lineWidth = lw;
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        if (dash) {
          ctx.setLineDash(dash);
          ctx.lineDashOffset = -t * 24;
        }

        const isAirArc = elevated && lane.mode === 'air' && mode === '3d';
        if (isAirArc && lane.waypoints.length === 2) {
          const [startPt, endPt] = lane.waypoints;
          const interp = geoInterpolate(startPt, endPt);
          const maxAlt = clamp(geoDistance(startPt, endPt) * 0.14, 0.04, 0.22);
          ctx.beginPath();
          let drawing = false;
          for (let i = 0; i <= 30; i++) {
            const u = i / 30;
            const [lon, lat] = interp(u);
            const p = projectElevated(lon, lat, Math.sin(u * Math.PI) * maxAlt);
            if (!p || !isVisible3D(lon, lat)) {
              drawing = false;
              continue;
            }
            if (!drawing) {
              ctx.moveTo(p[0], p[1]);
              drawing = true;
            } else {
              ctx.lineTo(p[0], p[1]);
            }
          }
          ctx.stroke();

          if (trackHit) {
            const mid = interp(0.5);
            if (isVisible3D(mid[0], mid[1])) {
              const mp = projectElevated(mid[0], mid[1], maxAlt);
              if (mp) hitLanes.push({ id: lane.id, pts: [projection(startPt), mp, projection(endPt)].filter(Boolean), data: lane });
            }
          }

          if (packetColor) {
            const u = (t * speed + phaseOffset) % 1;
            const [lon, lat] = interp(u);
            if (isVisible3D(lon, lat)) {
              const p = projectElevated(lon, lat, Math.sin(u * Math.PI) * maxAlt);
              if (p) {
                ctx.setLineDash([]);
                ctx.fillStyle = packetColor;
                ctx.beginPath();
                ctx.arc(p[0], p[1], 3.8, 0, Math.PI * 2);
                ctx.fill();
              }
            }
          }
        } else {
          ctx.beginPath();
          pathGen({ type: 'LineString', coordinates: lane.waypoints });
          ctx.stroke();

          if (trackHit) {
            const pts = [];
            for (let i = 0; i < lane.waypoints.length; i++) {
              const wp = lane.waypoints[i];
              if (isVisible3D(wp[0], wp[1])) {
                const sp = projection(wp);
                if (sp) pts.push(sp);
              }
            }
            if (pts.length >= 2) hitLanes.push({ id: lane.id, pts, data: lane });
          }

          if (packetColor) {
            const wps = lane.waypoints;
            const segCount = wps.length - 1;
            const totalU = ((t * speed + phaseOffset) % 1) * segCount;
            const segIdx = Math.min(segCount - 1, Math.floor(totalU));
            const interp = geoInterpolate(wps[segIdx], wps[segIdx + 1]);
            const [lon, lat] = interp(totalU - segIdx);
            if (isVisible3D(lon, lat)) {
              const p = projection([lon, lat]);
              if (p) {
                ctx.setLineDash([]);
                ctx.fillStyle = packetColor;
                ctx.beginPath();
                ctx.arc(p[0], p[1], 3.6, 0, Math.PI * 2);
                ctx.fill();
              }
            }
          }
        }
        ctx.restore();
      };

      // Focus node = hovered/pinned port to reveal its direct corridors cleanly!
      const focusNode = selectedCode || (hoveredIdRef.current && !String(hoveredIdRef.current).includes(':') && !String(hoveredIdRef.current).startsWith('lane:') ? hoveredIdRef.current : null);

      for (let i = 0; i < laneList.length; i++) {
        const lane = laneList[i];
        const touchesFocus = focusNode && (lane.origin_code === focusNode || lane.dest_code === focusNode);
        if (touchesFocus) {
          drawLane(lane, modeColor[lane.mode], 2.1, {
            elevated: lane.mode === 'air',
            packetColor: modeColor[lane.mode],
            speed: lane.mode === 'air' ? 0.35 : 0.2,
            phaseOffset: (i * 0.17) % 1,
            opacity: 0.92,
            trackHit: true,
          });
        } else if (sm[lane.mode]) {
          const op = run ? 0.11 : focusNode ? 0.08 : 0.34;
          drawLane(lane, modeColor[lane.mode], lane.mode === 'ocean' ? 1.05 : 0.85, {
            elevated: lane.mode === 'air',
            opacity: op,
            trackHit: !run,
          });
        }
      }

      // Highlighted OLD vs NEW routes when a disruption run is active
      if (run) {
        let idx = 0;
        ov.prev.forEach((id) => drawLane(laneMap[id], pal.oldRoute, 2.5, { dash: [5, 5], opacity: 0.85 }));
        blkLanes.forEach((id) => drawLane(laneMap[id], pal.oldRoute, 3.6, { dash: [7, 4], opacity: 1.0 }));
        ov.sBlk.forEach((id) =>
          drawLane(laneMap[id], pal.splitBulk, 3.2, { dash: [8, 5], packetColor: pal.splitBulk, speed: 0.25, phaseOffset: (idx++ * 0.23) % 1, opacity: 0.96 })
        );
        ov.sUrg.forEach((id) =>
          drawLane(laneMap[id], pal.splitUrg, 3.2, { dash: [6, 4], elevated: true, packetColor: pal.splitUrg, speed: 0.42, phaseOffset: (idx++ * 0.17) % 1, opacity: 0.98 })
        );
        ov.rec.forEach((id) =>
          drawLane(laneMap[id], pal.newRoute, 3.6, { dash: [9, 5], elevated: true, packetColor: pal.newRoute, speed: 0.28, phaseOffset: (idx++ * 0.19) % 1, opacity: 1.0 })
        );
      }

      const hitItems = [];

      // Live Hazards
      if (sh) {
        const cap = Math.min(hazardList.length, 85);
        for (let i = 0; i < cap; i++) {
          const h = hazardList[i];
          if (h.latitude == null || h.longitude == null) continue;
          if (!isVisible3D(h.longitude, h.latitude)) continue;
          const p = projection([h.longitude, h.latitude]);
          if (!p) continue;
          const [x, y] = p;
          const isHigh = h.severity === 'critical' || h.severity === 'high';
          const color = isHigh ? pal.hazardHigh : pal.hazardMed;
          if (isHigh) {
            const pulse = (t * 0.72 + i * 0.13) % 1;
            ctx.beginPath();
            ctx.arc(x, y, 4 + pulse * 13, 0, Math.PI * 2);
            ctx.strokeStyle = color;
            ctx.globalAlpha = (1 - pulse) * 0.7;
            ctx.lineWidth = 1.4;
            ctx.stroke();
            ctx.globalAlpha = 1;
          }
          ctx.beginPath();
          ctx.arc(x, y, h.severity === 'critical' ? 4.3 : 3.0, 0, Math.PI * 2);
          ctx.fillStyle = color;
          ctx.fill();
          ctx.strokeStyle = pal.nodeStroke;
          ctx.lineWidth = 1;
          ctx.stroke();
          hitItems.push({ id: h.id, type: 'hazard', x, y, r: 10, data: h });
        }
      }

      // Verified Nodes (36 hubs incl. 25 monitored UN/LOCODE ports)
      for (let i = 0; i < nodeList.length; i++) {
        const n = nodeList[i];
        if (!isVisible3D(n.longitude, n.latitude)) continue;
        const p = projection([n.longitude, n.latitude]);
        if (!p) continue;
        const [x, y] = p;
        const isBlocked = blkNodes.has(n.code);
        const isFocus = n.code === focusNode;
        const wx = wxMap[n.code];
        const fill = isBlocked ? pal.oldRoute : (NODE_COLORS[n.node_type]?.[th] || pal.oceanLane);
        const isRoughSea = wx && wx.risk_level && wx.risk_level !== 'normal' && wx.risk_level !== 'unknown';

        if (isBlocked) {
          const pulse = (t * 0.85) % 1;
          ctx.beginPath();
          ctx.arc(x, y, 6 + pulse * 18, 0, Math.PI * 2);
          ctx.strokeStyle = pal.oldRoute;
          ctx.globalAlpha = (1 - pulse) * 0.9;
          ctx.lineWidth = 2.2;
          ctx.stroke();
          ctx.globalAlpha = 1;
        } else if (isFocus) {
          ctx.beginPath();
          ctx.arc(x, y, 9.5, 0, Math.PI * 2);
          ctx.strokeStyle = fill;
          ctx.globalAlpha = 0.65;
          ctx.lineWidth = 2;
          ctx.stroke();
          ctx.globalAlpha = 1;
        } else if (isRoughSea) {
          ctx.beginPath();
          ctx.arc(x, y, 7.2, 0, Math.PI * 2);
          ctx.strokeStyle = pal.railLane;
          ctx.globalAlpha = 0.65;
          ctx.lineWidth = 1.3;
          ctx.stroke();
          ctx.globalAlpha = 1;
        }

        const dotR = (isBlocked ? 6 : isFocus ? 5.6 : 4) + (cam.zoom > 2.5 ? 1 : 0);
        ctx.beginPath();
        ctx.arc(x, y, dotR, 0, Math.PI * 2);
        ctx.fillStyle = fill;
        ctx.fill();
        ctx.strokeStyle = pal.nodeStroke;
        ctx.lineWidth = 1.5;
        ctx.stroke();

        if (isBlocked || isFocus || cam.zoom >= 1.55 || ALWAYS_LABELED.has(n.code)) {
          ctx.font = `${isBlocked || isFocus ? '700' : '600'} ${isBlocked ? 10.5 : 9.2}px "Plus Jakarta Sans", sans-serif`;
          ctx.lineWidth = 3;
          ctx.strokeStyle = pal.labelShadow;
          const shortName = n.name.replace(/^Port of /, '');
          const label = cam.zoom >= 2.2 || isFocus ? `${n.code} · ${shortName}` : n.code;
          ctx.strokeText(label, x + dotR + 4, y + 3.2);
          ctx.fillStyle = isBlocked ? pal.blockedLabel : pal.label;
          ctx.fillText(label, x + dotR + 4, y + 3.2);
        }

        hitItems.push({ id: n.code, type: 'node', x, y, r: Math.max(11, dotR + 6), data: n, weather: wx });
      }

      screenItemsRef.current = hitItems;
      screenLanesRef.current = hitLanes;
      rafId = requestAnimationFrame(frame);
    };

    rafId = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(rafId);
  }, []);

  const distToSegment = (px, py, x1, y1, x2, y2) => {
    const dx = x2 - x1;
    const dy = y2 - y1;
    const lenSq = dx * dx + dy * dy;
    if (lenSq === 0) return Math.hypot(px - x1, py - y1);
    const u = clamp(((px - x1) * dx + (py - y1) * dy) / lenSq, 0, 1);
    return Math.hypot(px - (x1 + u * dx), py - (y1 + u * dy));
  };

  const pickItem = (clientX, clientY) => {
    const canvas = canvasRef.current;
    if (!canvas) return null;
    const rect = canvas.getBoundingClientRect();
    const x = clientX - rect.left;
    const y = clientY - rect.top;
    const items = screenItemsRef.current;
    let best = null;
    let bestDist = Infinity;
    for (let i = items.length - 1; i >= 0; i--) {
      const it = items[i];
      const d = Math.hypot(x - it.x, y - it.y);
      if (d <= it.r && d < bestDist) {
        best = it;
        bestDist = d;
      }
    }
    if (best) return best;

    // Fallback: pick nearest visible shipping corridor line (lane tooltip)
    const lanesHit = screenLanesRef.current;
    let bestLane = null;
    let bestLaneDist = 8.5;
    for (let i = 0; i < lanesHit.length; i++) {
      const hl = lanesHit[i];
      for (let j = 0; j < hl.pts.length - 1; j++) {
        const p1 = hl.pts[j];
        const p2 = hl.pts[j + 1];
        const d = distToSegment(x, y, p1[0], p1[1], p2[0], p2[1]);
        if (d < bestLaneDist) {
          bestLaneDist = d;
          bestLane = { id: `lane:${hl.id}`, type: 'lane', data: hl.data };
        }
      }
    }
    return bestLane;
  };

  const exportMapPng = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const url = canvas.toDataURL('image/png');
    const a = document.createElement('a');
    a.href = url;
    a.download = activeRun ? `routemind_${activeRun.id}_map.png` : 'routemind_globe.png';
    a.click();
  };

  const handlePointerDown = (e) => {
    cameraRef.current.target = null;
    dragRef.current = { active: true, lastX: e.clientX, lastY: e.clientY, moved: false };
    e.currentTarget.setPointerCapture?.(e.pointerId);
  };

  const handlePointerMove = (e) => {
    const cam = cameraRef.current;
    if (dragRef.current.active) {
      const dx = e.clientX - dragRef.current.lastX;
      const dy = e.clientY - dragRef.current.lastY;
      if (Math.abs(dx) + Math.abs(dy) > 1.5) dragRef.current.moved = true;
      dragRef.current.lastX = e.clientX;
      dragRef.current.lastY = e.clientY;
      if (viewMode === '3d') {
        const sens = 0.24 / Math.max(cam.zoom * 0.85, 0.8);
        cam.lon -= dx * sens;
        cam.lat = clamp(cam.lat + dy * sens, -72, 72);
        cam.velLon = -dx * sens * 26;
        cam.velLat = dy * sens * 26;
      } else {
        cam.panX += dx;
        cam.panY += dy;
      }
      return;
    }
    const hit = pickItem(e.clientX, e.clientY);
    const nextId = hit?.id || null;
    if (nextId !== hoveredIdRef.current) {
      hoveredIdRef.current = nextId;
      if (!pinnedRef.current) {
        setSelected(hit ? { type: hit.type, data: hit.data, weather: hit.weather } : null);
      }
    }
  };

  const handlePointerUp = (e) => {
    const wasMoved = dragRef.current.moved;
    dragRef.current.active = false;
    e.currentTarget.releasePointerCapture?.(e.pointerId);
    if (!wasMoved) {
      const hit = pickItem(e.clientX, e.clientY);
      if (hit) {
        pinnedRef.current = true;
        hoveredIdRef.current = hit.id;
        setSelected({ type: hit.type, data: hit.data, weather: hit.weather });
        setAutoRotate(false);
        if (hit.type === 'node') {
          flyTo(hit.data.longitude, hit.data.latitude, Math.max(cameraRef.current.zoom, 2.2));
        }
      } else {
        pinnedRef.current = false;
        setSelected(null);
      }
    }
  };

  const handleWheel = useCallback((e) => {
    e.preventDefault();
    const cam = cameraRef.current;
    cam.target = null;
    cam.zoom = clamp(cam.zoom * (e.deltaY < 0 ? 1.14 : 0.88), 0.85, 7.5);
  }, []);

  useEffect(() => {
    const el = canvasRef.current;
    if (!el) return;
    el.addEventListener('wheel', handleWheel, { passive: false });
    return () => el.removeEventListener('wheel', handleWheel);
  }, [handleWheel]);

  const adjustZoom = (mult) => {
    const cam = cameraRef.current;
    cam.target = null;
    cam.zoom = clamp(cam.zoom * mult, 0.85, 7.5);
  };

  const resetView = () => {
    pinnedRef.current = false;
    setSelected(null);
    setAutoRotate(viewMode === '3d');
    flyTo(25, 20, 1.05);
  };

  const oldPath = focusedRec ? routeNodesFromLanes(focusedRec.previous_route || [], lanesById) : [];
  const newPath =
    focusedRec?.selected_strategy === 'split_shipment' && focusedRec.split_plan
      ? focusedRec.split_plan.urgent_route.node_path
      : focusedRec?.selected_option?.node_path || [];

  return (
    <div className="space-y-3">
      <div className="rm-card overflow-hidden rounded-2xl">
        {/* Clean Minimal Toolbar */}
        <div
          className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-2.5"
          style={{ borderColor: 'var(--rm-border)' }}
        >
          <div className="flex flex-wrap items-center gap-2">
            <div
              className="inline-flex overflow-hidden rounded-lg border p-0.5"
              style={{ borderColor: 'var(--rm-border)', backgroundColor: 'var(--rm-surface-2)' }}
            >
              <button
                onClick={() => setViewMode('3d')}
                className="inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-[11px] font-bold transition"
                style={
                  viewMode === '3d'
                    ? { backgroundColor: 'var(--rm-surface)', color: 'var(--rm-accent-text)', boxShadow: '0 1px 2px rgba(0,0,0,0.08)' }
                    : { color: 'var(--rm-text-muted)' }
                }
              >
                <Globe2 className="h-3.5 w-3.5" /> 3D Globe
              </button>
              <button
                onClick={() => setViewMode('2d')}
                className="inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-[11px] font-bold transition"
                style={
                  viewMode === '2d'
                    ? { backgroundColor: 'var(--rm-surface)', color: 'var(--rm-accent-text)', boxShadow: '0 1px 2px rgba(0,0,0,0.08)' }
                    : { color: 'var(--rm-text-muted)' }
                }
              >
                <MapIcon className="h-3.5 w-3.5" /> 2D Map
              </button>
            </div>
            <span className="font-mono text-[11px] font-semibold" style={{ color: 'var(--rm-text-subtle)' }}>
              {zoomPct}%
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
            {[
              { id: 'ocean', color: 'var(--rm-accent)', label: 'Sea' },
              { id: 'air', color: 'var(--rm-plum)', label: 'Air' },
              { id: 'rail', color: 'var(--rm-amber)', label: 'Rail' },
            ].map((m) => (
              <button
                key={m.id}
                onClick={() => setShowModes((p) => ({ ...p, [m.id]: !p[m.id] }))}
                className="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-semibold transition"
                style={{
                  borderColor: showModes[m.id] ? m.color : 'var(--rm-border)',
                  color: showModes[m.id] ? 'var(--rm-text)' : 'var(--rm-text-subtle)',
                  backgroundColor: showModes[m.id] ? 'var(--rm-surface)' : 'transparent',
                }}
              >
                <span className="h-2 w-2 rounded-full" style={{ backgroundColor: showModes[m.id] ? m.color : 'var(--rm-border-strong)' }} />
                {m.label}
              </button>
            ))}
            <button
              onClick={() => setShowHazards((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-semibold transition"
              style={{
                borderColor: showHazards ? 'var(--rm-rose)' : 'var(--rm-border)',
                color: showHazards ? 'var(--rm-rose)' : 'var(--rm-text-subtle)',
                backgroundColor: showHazards ? 'var(--rm-rose-soft)' : 'transparent',
              }}
            >
              Alerts ({hazards.length})
            </button>
          </div>
        </div>

        {/* Jump Presets & Route Picker */}
        <div
          className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-2 text-[11px]"
          style={{ borderColor: 'var(--rm-border)', backgroundColor: 'var(--rm-surface-2)' }}
        >
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="inline-flex items-center gap-1 font-bold uppercase tracking-wider" style={{ color: 'var(--rm-text-subtle)' }}>
              <Compass className="h-3 w-3" /> Jump:
            </span>
            {CAMERA_PRESETS.map((p) => (
              <button
                key={p.id}
                onClick={() => { setAutoRotate(false); flyTo(p.lon, p.lat, p.zoom); }}
                className="rounded-md border px-2 py-0.5 font-semibold transition hover:opacity-80"
                style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface)', color: 'var(--rm-text)' }}
              >
                {p.label}
              </button>
            ))}
          </div>

          {activeRun?.recommendations?.length > 0 && (
            <div className="flex items-center gap-1.5">
              <span className="font-bold" style={{ color: 'var(--rm-text-muted)' }}>Show Route:</span>
              <select
                value={focusedShipmentId}
                onChange={(e) => setFocusedShipmentId(e.target.value)}
                className="max-w-full min-w-0 rounded-md border px-2 py-0.5 text-[11px] font-semibold"
                style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface)', color: 'var(--rm-text)' }}
              >
                <option value="ALL">All {activeRun.recommendations.length} impacted</option>
                {activeRun.recommendations.map((r) => (
                  <option key={r.shipment_id} value={r.shipment_id}>
                    {r.shipment_id} · {r.origin_code} → {r.dest_code}
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        {/* HiDPI 60 FPS Canvas */}
        <div ref={containerRef} className="relative h-[430px] w-full cursor-grab active:cursor-grabbing sm:h-[490px]">
          <canvas
            ref={canvasRef}
            className="block h-full w-full touch-none"
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
            onPointerCancel={handlePointerUp}
            onPointerLeave={() => {
              dragRef.current.active = false;
              hoveredIdRef.current = null;
            }}
          />

          {/* Compact Always-On Live Info Pill (Top-Left) */}
          <div
            className="rm-card pointer-events-none absolute left-3 top-3 hidden flex-wrap items-center gap-x-3 gap-y-1 rounded-xl px-3 py-1.5 text-[11px] font-bold sm:flex"
            style={{ color: 'var(--rm-text)' }}
          >
            <span>
              <span style={{ color: 'var(--rm-accent-text)' }}>{portCount}</span> Ports
            </span>
            <span className="opacity-25">·</span>
            <span>
              <span style={{ color: 'var(--rm-amber)' }}>{roughSeaCount}</span> Rough Sea
            </span>
            <span className="opacity-25">·</span>
            <span>
              <span style={{ color: 'var(--rm-rose)' }}>{hazards.length}</span> Live Alerts
            </span>
            <span className="opacity-25">·</span>
            <span style={{ color: 'var(--rm-text-subtle)' }}>{nodes.length} Hubs</span>
          </div>

          {/* Floating "What Changed" Delta Badge when a run is active */}
          {activeRun && (
            <div
              className="rm-card pointer-events-none absolute right-14 top-3 hidden items-center gap-3 rounded-xl px-3.5 py-2 text-[11px] font-bold md:flex"
              style={{ color: 'var(--rm-text)' }}
            >
              <span className="font-mono" style={{ color: 'var(--rm-rose)' }}>
                {activeRun.blocked_nodes?.join(', ')} Blocked
              </span>
              <span className="opacity-25">·</span>
              <span>{activeRun.total_shipments_impacted} Orders</span>
              <span className="opacity-25">·</span>
              <span style={{ color: 'var(--rm-emerald)' }}>
                Saved ${Math.round(activeRun.total_sla_saved_usd || 0).toLocaleString()}
              </span>
              {activeRun.retry_count > 0 && (
                <>
                  <span className="opacity-25">·</span>
                  <span style={{ color: 'var(--rm-amber)' }}>{activeRun.retry_count} Retries</span>
                </>
              )}
            </div>
          )}

          {/* Floating Camera Controls */}
          <div className="absolute right-3 top-3 flex flex-col gap-1.5">
            <button onClick={() => adjustZoom(1.32)} className="rm-card flex h-8 w-8 items-center justify-center rounded-lg transition hover:opacity-80" style={{ color: 'var(--rm-text)' }} title="Zoom in"><Plus className="h-4 w-4" /></button>
            <button onClick={() => adjustZoom(0.76)} className="rm-card flex h-8 w-8 items-center justify-center rounded-lg transition hover:opacity-80" style={{ color: 'var(--rm-text)' }} title="Zoom out"><Minus className="h-4 w-4" /></button>
            {viewMode === '3d' && (
              <button
                onClick={() => setAutoRotate((v) => !v)}
                className="rm-card flex h-8 w-8 items-center justify-center rounded-lg transition hover:opacity-80"
                style={{ color: autoRotate ? 'var(--rm-accent)' : 'var(--rm-text-muted)' }}
                title={autoRotate ? 'Pause spin' : 'Spin globe'}
              >
                {autoRotate ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              </button>
            )}
            <button onClick={resetView} className="rm-card flex h-8 w-8 items-center justify-center rounded-lg transition hover:opacity-80" style={{ color: 'var(--rm-text)' }} title="Reset view"><RotateCcw className="h-3.5 w-3.5" /></button>
            <button onClick={exportMapPng} className="rm-card flex h-8 w-8 items-center justify-center rounded-lg transition hover:opacity-80" style={{ color: 'var(--rm-accent-text)' }} title="Export map as PNG"><Camera className="h-3.5 w-3.5" /></button>
          </div>

          {/* Rich Progressive-Disclosure Inspector Card (Click to pin, hover to peek!) */}
          {selected && (
            <div className="rm-card absolute bottom-3 left-3 z-10 w-[calc(100%-24px)] max-w-[295px] rounded-2xl p-3.5 text-xs">
              {selected.type === 'lane' ? (
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded px-1.5 py-0.5 text-[9px] font-bold uppercase" style={{ backgroundColor: 'var(--rm-accent-soft)', color: 'var(--rm-accent-text)' }}>
                      {selected.data.mode} corridor
                    </span>
                    <button onClick={() => { pinnedRef.current = false; hoveredIdRef.current = null; setSelected(null); }} className="text-xs font-bold" style={{ color: 'var(--rm-text-subtle)' }}>✕</button>
                  </div>
                  <p className="text-sm font-bold" style={{ color: 'var(--rm-text)' }}>{selected.data.corridor_name}</p>
                  <p className="font-mono text-[11px]" style={{ color: 'var(--rm-accent-text)' }}>{selected.data.origin_code} ⇄ {selected.data.dest_code}</p>
                  <div className="flex flex-wrap gap-3 border-t pt-2 text-[11px] font-semibold" style={{ borderColor: 'var(--rm-border)', color: 'var(--rm-text-muted)' }}>
                    <span>{Math.round(selected.data.distance_km).toLocaleString()} km</span>
                    <span>Util: {Math.round(selected.data.utilization_pct)}%</span>
                    <span style={{ color: 'var(--rm-emerald)' }}>Rel: {Math.round(selected.data.reliability_score * 100)}%</span>
                  </div>
                </div>
              ) : selected.type === 'node' ? (
                <div className="space-y-2.5">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-1.5">
                        <span className="font-mono text-[11px] font-bold" style={{ color: 'var(--rm-accent-text)' }}>{selected.data.code}</span>
                        <span className="rounded px-1.5 py-0.5 text-[9px] font-bold uppercase" style={{ backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text-muted)' }}>
                          {selected.data.node_type.replace('_', ' ')}
                        </span>
                      </div>
                      <p className="mt-0.5 text-sm font-bold leading-snug" style={{ color: 'var(--rm-text)' }}>{selected.data.name}</p>
                      <p className="text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>{selected.data.country} · {selected.data.region}</p>
                    </div>
                    <button onClick={() => { pinnedRef.current = false; hoveredIdRef.current = null; setSelected(null); }} className="text-xs font-bold" style={{ color: 'var(--rm-text-subtle)' }}>✕</button>
                  </div>

                  {/* Quick Hub Metrics */}
                  <div className="flex items-center justify-between rounded-lg px-2.5 py-1.5 text-[11px]" style={{ backgroundColor: 'var(--rm-surface-2)' }}>
                    <span style={{ color: 'var(--rm-text-muted)' }}>Connected lanes: <strong style={{ color: 'var(--rm-text)' }}>{connectedCountByCode[selected.data.code] || 0}</strong></span>
                    <span style={{ color: 'var(--rm-text-muted)' }}>Reliability: <strong style={{ color: 'var(--rm-emerald)' }}>{Math.round((selected.data.reliability_score || 0.9) * 100)}%</strong></span>
                  </div>

                  {/* Live Open-Meteo Telemetry (for all 25 monitored ports!) */}
                  {selected.weather && (
                    <div className="space-y-1.5 border-t pt-2" style={{ borderColor: 'var(--rm-border)' }}>
                      <div className="flex items-center justify-between text-[10px] font-bold uppercase tracking-wider">
                        <span style={{ color: 'var(--rm-text-subtle)' }}>Live Sea &amp; Weather</span>
                        <span className="rounded px-1.5 py-0.5" style={{ backgroundColor: selected.weather.risk_level === 'normal' ? 'var(--rm-emerald-soft)' : 'var(--rm-amber-soft)', color: selected.weather.risk_level === 'normal' ? 'var(--rm-emerald)' : 'var(--rm-amber)' }}>
                          {selected.weather.risk_level}
                        </span>
                      </div>
                      <div className="grid grid-cols-3 gap-1.5 text-center text-[11px]">
                        <div className="rounded-lg p-1.5" style={{ backgroundColor: 'var(--rm-surface-2)' }}>
                          <p className="text-[9px]" style={{ color: 'var(--rm-text-subtle)' }}>Waves</p>
                          <p className="inline-flex items-center gap-0.5 font-bold" style={{ color: 'var(--rm-accent-text)' }}>
                            <Waves className="h-3 w-3" /> {selected.weather.wave_height_m ?? '—'}m
                          </p>
                        </div>
                        <div className="rounded-lg p-1.5" style={{ backgroundColor: 'var(--rm-surface-2)' }}>
                          <p className="text-[9px]" style={{ color: 'var(--rm-text-subtle)' }}>Wind</p>
                          <p className="inline-flex items-center gap-0.5 font-bold" style={{ color: 'var(--rm-text)' }}>
                            <Wind className="h-3 w-3" /> {selected.weather.wind_speed_kmh != null ? Math.round(selected.weather.wind_speed_kmh) : '—'}
                          </p>
                        </div>
                        <div className="rounded-lg p-1.5" style={{ backgroundColor: 'var(--rm-surface-2)' }}>
                          <p className="text-[9px]" style={{ color: 'var(--rm-text-subtle)' }}>Temp</p>
                          <p className="font-bold" style={{ color: 'var(--rm-text)' }}>
                            {selected.weather.temperature_c != null ? `${selected.weather.temperature_c.toFixed(0)}°C` : '—'}
                          </p>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Actions */}
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-0.5">
                    {onSimulateNodeOutage && (
                      <button
                        onClick={() => {
                          onSimulateNodeOutage(selected.data);
                          pinnedRef.current = false;
                          hoveredIdRef.current = null;
                          setSelected(null);
                        }}
                        className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-[11px] font-bold transition hover:opacity-85"
                        style={{ backgroundColor: 'var(--rm-rose)', color: '#ffffff' }}
                      >
                        <Zap className="h-3 w-3" /> Simulate Outage
                      </button>
                    )}
                    {selected.weather && (
                      <a href={selected.weather.marine_source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[10px] font-semibold underline" style={{ color: 'var(--rm-accent-text)' }}>
                        Verify <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                </div>
              ) : (
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded px-1.5 py-0.5 text-[9px] font-bold" style={{ backgroundColor: 'var(--rm-rose-soft)', color: 'var(--rm-rose)' }}>
                      LIVE · {selected.data.source_name}
                    </span>
                    <button onClick={() => { pinnedRef.current = false; hoveredIdRef.current = null; setSelected(null); }} className="text-xs font-bold" style={{ color: 'var(--rm-text-subtle)' }}>✕</button>
                  </div>
                  <p className="text-sm font-bold leading-snug" style={{ color: 'var(--rm-text)' }}>{selected.data.title}</p>
                  <p className="text-[11px] capitalize" style={{ color: 'var(--rm-text-muted)' }}>
                    {selected.data.category.replace(/_/g, ' ')} · <strong>{selected.data.severity}</strong>
                    {selected.data.magnitude != null ? ` · ${selected.data.magnitude} ${selected.data.magnitude_unit || ''}` : ''}
                  </p>
                  {selected.data.latitude != null && (
                    <p className="font-mono text-[10px]" style={{ color: 'var(--rm-text-subtle)' }}>
                      {selected.data.latitude.toFixed(2)}, {selected.data.longitude.toFixed(2)}
                    </p>
                  )}
                  <div className="flex items-center gap-2 pt-1">
                    {onInvestigateHazard && (
                      <button
                        onClick={() => { onInvestigateHazard(selected.data); pinnedRef.current = false; hoveredIdRef.current = null; setSelected(null); }}
                        className="rm-btn-primary inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-[11px] font-bold"
                      >
                        <Play className="h-3 w-3" /> Run 5 Agents
                      </button>
                    )}
                    <a href={selected.data.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[11px] font-semibold underline" style={{ color: 'var(--rm-accent-text)' }}>
                      Verify <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Subtle Hint When Idle */}
          {!selected && (
            <div
              className="rm-card pointer-events-none absolute bottom-3 left-3 rounded-lg px-2.5 py-1 text-[10px] font-semibold"
              style={{ color: 'var(--rm-text-muted)' }}
            >
              Hover or click any port to see routes &amp; live waves
            </div>
          )}

          {/* Compact Legend */}
          <div
            className="rm-card pointer-events-none absolute bottom-3 right-3 hidden items-center gap-3 rounded-lg px-3 py-1.5 text-[10px] font-semibold sm:flex"
            style={{ color: 'var(--rm-text-muted)' }}
          >
            <span className="inline-flex items-center gap-1.5"><span className="h-1.5 w-3 rounded-full" style={{ backgroundColor: 'var(--rm-rose)' }} /> Old / Blocked</span>
            <span className="inline-flex items-center gap-1.5"><span className="h-1.5 w-3 rounded-full" style={{ backgroundColor: 'var(--rm-emerald)' }} /> Rerouted</span>
            <span className="inline-flex items-center gap-1.5"><span className="h-1.5 w-3 rounded-full" style={{ backgroundColor: 'var(--rm-plum)' }} /> Urgent Air</span>
          </div>
        </div>
      </div>

      {/* Step-by-Step Route Strip (Directly Below Map) */}
      {focusedRec && (
        <div className="rm-card rounded-2xl p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="text-xs font-bold" style={{ color: 'var(--rm-text)' }}>
                Route Comparison — <span className="font-mono" style={{ color: 'var(--rm-accent-text)' }}>{focusedRec.shipment_id}</span> · {focusedRec.reference_name}
              </p>
              <p className="text-[11px]" style={{ color: 'var(--rm-text-muted)' }}>
                Strategy: <strong className="capitalize">{focusedRec.selected_strategy.replace('_', ' ')}</strong> · {focusedRec.arbiter_verdict}
              </p>
            </div>
            <div className="flex items-center gap-3 text-xs font-bold">
              <span style={{ color: 'var(--rm-emerald)' }}>SLA Saved: ${Math.round(focusedRec.sla_saved_usd).toLocaleString()}</span>
              <span style={{ color: 'var(--rm-text-muted)' }}>Freight: ${Math.round(focusedRec.recommended_cost_usd).toLocaleString()}</span>
            </div>
          </div>

          <div className="grid gap-2.5 md:grid-cols-2">
            <div className="rounded-xl border p-3" style={{ backgroundColor: 'var(--rm-rose-soft)', borderColor: 'var(--rm-rose)' }}>
              <p className="text-[10px] font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-rose)' }}>✕ Old Route (Blocked / Delayed)</p>
              <div className="mt-1.5 flex flex-wrap items-center gap-1">
                {oldPath.map((code, i) => (
                  <span key={`${code}-${i}`} className="inline-flex items-center gap-1">
                    <NodeCodeBadge code={code} nodesByCode={nodesByCode} highlight={blockedNodes.has(code)} />
                    {i < oldPath.length - 1 && <ArrowRight className="h-3 w-3 opacity-50" />}
                  </span>
                ))}
              </div>
            </div>

            <div className="rounded-xl border p-3" style={{ backgroundColor: 'var(--rm-emerald-soft)', borderColor: 'var(--rm-emerald)' }}>
              <p className="text-[10px] font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-emerald)' }}>
                {focusedRec.selected_strategy === 'split_shipment' && focusedRec.split_plan
                  ? `✓ Split Urgent Leg (${focusedRec.split_plan.urgent_share_pct}% · ${focusedRec.split_plan.urgent_route.modes_used.join('/')})`
                  : '✓ New Route (Recommended)'}
              </p>
              <div className="mt-1.5 flex flex-wrap items-center gap-1">
                {newPath.map((code, i) => (
                  <span key={`${code}-${i}`} className="inline-flex items-center gap-1">
                    <NodeCodeBadge code={code} nodesByCode={nodesByCode} />
                    {i < newPath.length - 1 && <ArrowRight className="h-3 w-3 opacity-50" />}
                  </span>
                ))}
              </div>
            </div>
          </div>

          {focusedRec.selected_strategy === 'split_shipment' && focusedRec.split_plan && (
            <div className="rounded-xl border p-3" style={{ backgroundColor: 'var(--rm-amber-soft)', borderColor: 'var(--rm-amber)' }}>
              <p className="text-[10px] font-extrabold uppercase tracking-wider" style={{ color: 'var(--rm-amber)' }}>
                ✓ Split Bulk Leg ({focusedRec.split_plan.bulk_share_pct}% · {focusedRec.split_plan.bulk_route.modes_used.join('/')} · {focusedRec.split_plan.bulk_route.total_transit_days}d)
              </p>
              <div className="mt-1.5 flex flex-wrap items-center gap-1">
                {focusedRec.split_plan.bulk_route.node_path.map((code, i) => (
                  <span key={`blk-${code}-${i}`} className="inline-flex items-center gap-1">
                    <NodeCodeBadge code={code} nodesByCode={nodesByCode} />
                    {i < focusedRec.split_plan.bulk_route.node_path.length - 1 && <ArrowRight className="h-3 w-3 opacity-50" />}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
