// language: JavaScript, file: frontend/src/components/HoloRouteModal.jsx, target: React 18
// HOLO-NAV v3 — Stark 3D Holographic Map: Turn-by-Turn Steps, 3 Modes (Car/Walk/Bike), Fuel/Kcal, Voice Briefing, Nearby POI Radar & Satellite Layer
import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  X,
  Navigation,
  MapPin,
  Clock,
  Activity,
  Search,
  Plus,
  Minus,
  Layers,
  Box,
  Compass,
  List,
  Volume2,
  Copy,
  Flame,
  Crosshair,
} from "lucide-react";
import { executeClientAction, fetchStandaloneHoloRoute, isNativeAndroid, speakBrowserLocal } from "../api.js";

function metersBetween(la1, lo1, la2, lo2) {
  const R = 6371000;
  const dLat = ((la2 - la1) * Math.PI) / 180;
  const dLon = ((lo2 - lo1) * Math.PI) / 180;
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos((la1 * Math.PI) / 180) * Math.cos((la2 * Math.PI) / 180) * Math.sin(dLon / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function projectWebMercator(lat, lon, zoom) {
  const n = 2 ** zoom;
  const x = ((lon + 180) / 360) * n;
  const latRad = (Math.max(-85, Math.min(85, lat)) * Math.PI) / 180;
  const y = ((1 - Math.log(Math.tan(latRad) + 1 / Math.cos(latRad)) / Math.PI) / 2) * n;
  return { x, y };
}

function chooseZoom(minLat, maxLat, minLon, maxLon) {
  const dLat = Math.abs(maxLat - minLat);
  const dLon = Math.abs(maxLon - minLon);
  const span = Math.max(dLat, dLon, 0.015);
  if (span > 4.0) return 6;
  if (span > 2.0) return 7;
  if (span > 1.0) return 8;
  if (span > 0.45) return 9;
  if (span > 0.22) return 10;
  if (span > 0.1) return 11;
  if (span > 0.045) return 12;
  return 13;
}

function tileUrlForLayer(layer, z, x, y) {
  const maxT = 2 ** z;
  const tx = ((x % maxT) + maxT) % maxT;
  const ty = Math.max(0, Math.min(maxT - 1, y));
  if (layer === "sat") {
    return `https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/${z}/${ty}/${tx}`;
  }
  const sub = ["a", "b", "c", "d"][(tx + ty) & 3];
  return `https://${sub}.basemaps.cartocdn.com/dark_all/${z}/${tx}/${ty}.png`;
}

export default function HoloRouteModal({ routeData, chip = "jarvis", onUpdateRoute, onClose }) {
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [errMsg, setErrMsg] = useState("");
  const [zoomOffset, setZoomOffset] = useState(0);
  const [layer, setLayer] = useState("holo"); // holo | sat | dark
  const [tilt3d, setTilt3d] = useState(true);
  const [showSteps, setShowSteps] = useState(false);
  const [copied, setCopied] = useState(false);
  const [liveTrack, setLiveTrack] = useState(false);
  const [livePos, setLivePos] = useState(null);
  const announcedStepRef = useRef(new Set());

  useEffect(() => {
    if (!liveTrack || !routeData) return;
    announcedStepRef.current = new Set();
    let watchId = null;

    const handlePos = (la, lo) => {
      if (!Number.isFinite(la) || !Number.isFinite(lo) || (Math.abs(la) < 0.01 && Math.abs(lo) < 0.01)) return;
      setLivePos({ lat: la, lon: lo });
      const steps = Array.isArray(routeData.steps) ? routeData.steps : [];
      steps.forEach((st, idx) => {
        if (announcedStepRef.current.has(idx) || st.lat == null || st.lon == null) return;
        const dist = metersBetween(la, lo, st.lat, st.lon);
        if (dist <= 160) {
          announcedStepRef.current.add(idx);
          speakBrowserLocal(`${Math.max(20, Math.round(dist))} metre sonra: ${st.text}`, null, null, chip);
        }
      });
    };

    const pollNative = setInterval(() => {
      try {
        if (window.AndroidJarvis?.getGpsStatusJson) {
          const g = JSON.parse(window.AndroidJarvis.getGpsStatusJson());
          handlePos(Number(g.lat), Number(g.lon));
        }
      } catch {}
    }, 1500);

    if (navigator.geolocation?.watchPosition) {
      try {
        watchId = navigator.geolocation.watchPosition(
          (pos) => handlePos(pos.coords.latitude, pos.coords.longitude),
          () => {},
          { enableHighAccuracy: true, maximumAge: 2000 }
        );
      } catch {}
    }
    return () => {
      clearInterval(pollNative);
      if (watchId != null && navigator.geolocation?.clearWatch) {
        try { navigator.geolocation.clearWatch(watchId); } catch {}
      }
    };
  }, [liveTrack, routeData, chip]);

  const activeProfile = routeData?.profile || "driving";
  const accent = chip === "ultron" ? "#ff2a4a" : chip === "friday" ? "#ff9f1c" : "#00e5ff";
  const accentGlow =
    chip === "ultron"
      ? "rgba(255,42,74,0.48)"
      : chip === "friday"
      ? "rgba(255,159,28,0.44)"
      : "rgba(0,229,255,0.45)";

  const mapFilter =
    layer === "sat"
      ? "saturate(1.15) contrast(1.12) brightness(0.86)"
      : layer === "dark"
      ? "contrast(1.18) brightness(0.95)"
      : chip === "ultron"
      ? "sepia(1) hue-rotate(312deg) saturate(4.4) brightness(0.76) contrast(1.32)"
      : chip === "friday"
      ? "sepia(1) hue-rotate(355deg) saturate(3.4) brightness(0.82) contrast(1.25)"
      : "sepia(1) hue-rotate(142deg) saturate(3.6) brightness(0.84) contrast(1.28)";

  const geo = useMemo(() => {
    if (!routeData) return null;
    const destLat = Number(routeData.latitude ?? 41.0082);
    const destLon = Number(routeData.longitude ?? 28.9784);
    const origLat = Number(routeData.origin_lat ?? destLat);
    const origLon = Number(routeData.origin_lon ?? destLon);
    const rawPts =
      Array.isArray(routeData.route_coords) && routeData.route_coords.length >= 2
        ? routeData.route_coords
        : [
            [origLat, origLon],
            [destLat, destLon],
          ];

    let minLat = destLat,
      maxLat = destLat,
      minLon = destLon,
      maxLon = destLon;
    for (const [la, lo] of rawPts) {
      if (la < minLat) minLat = la;
      if (la > maxLat) maxLat = la;
      if (lo < minLon) minLon = lo;
      if (lo > maxLon) maxLon = lo;
    }
    const midLat = (minLat + maxLat) / 2;
    const midLon = (minLon + maxLon) / 2;
    const baseZoom = chooseZoom(minLat, maxLat, minLon, maxLon);
    const zoom = Math.max(4, Math.min(16, baseZoom + zoomOffset));
    const center = projectWebMercator(midLat, midLon, zoom);
    const baseTx = Math.floor(center.x);
    const baseTy = Math.floor(center.y);

    const tileCols = [-2, -1, 0, 1, 2];
    const tileRows = [-1, 0, 1];
    const leftX = baseTx - 2;
    const topY = baseTy - 1;
    const totalW = 5 * 256;
    const totalH = 3 * 256;

    const toSvg = (la, lo) => {
      const p = projectWebMercator(la, lo, zoom);
      return { x: (p.x - leftX) * 256, y: (p.y - topY) * 256 };
    };

    const svgPts = rawPts.map(([la, lo]) => toSvg(la, lo));
    const polyStr = svgPts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const livePt = livePos ? toSvg(livePos.lat, livePos.lon) : null;
    return {
      zoom,
      baseTx,
      baseTy,
      tileCols,
      tileRows,
      totalW,
      totalH,
      polyStr,
      startPt: svgPts[0],
      endPt: svgPts[svgPts.length - 1],
      livePt,
    };
  }, [routeData, zoomOffset, livePos]);

  if (!routeData || !geo) return null;

  const isTrafficOnly = !routeData.distance_km && Boolean(routeData.location);
  const titleText = isTrafficOnly
    ? `${String(routeData.location || "").toUpperCase()} CANLI TRAFİK RADARI`
    : `${String(routeData.origin || "KONUM").toUpperCase()}  ➔  ${String(routeData.destination || "HEDEF").toUpperCase()}`;

  const lvl = String(routeData.traffic_level || "ORTA").toUpperCase();
  const lvlColor = lvl.includes("YOĞUN") ? "#ff3b5c" : lvl.includes("AKICI") || lvl.includes("SERBEST") ? "#00f5a0" : "#ffb020";

  const etaClock = (() => {
    const mins = Number(routeData.traffic_minutes || routeData.base_minutes || 0);
    if (!mins) return "";
    return new Date(Date.now() + mins * 60000).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
  })();

  const runRoute = async (destText, nextProfile = activeProfile) => {
    if (!destText || loading) return;
    setLoading(true);
    setErrMsg("");
    try {
      const res = await fetchStandaloneHoloRoute(destText, "", nextProfile);
      if (res?.ok) {
        setZoomOffset(0);
        onUpdateRoute?.(res);
      } else {
        setErrMsg(`"${destText}" haritada bulunamadı.`);
      }
    } catch {
      setErrMsg("Rota hesaplanamadı, bağlantını kontrol et.");
    }
    setLoading(false);
  };

  const handleQuickRoute = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;
    const q = query.trim();
    await runRoute(q, activeProfile);
    setQuery("");
  };

  const openMapsNav = () => {
    const dest = routeData.destination || `${routeData.latitude},${routeData.longitude}`;
    if (isNativeAndroid() && typeof window.AndroidJarvis?.openNavigation === "function") {
      window.AndroidJarvis.openNavigation(dest);
    } else if (isNativeAndroid() && typeof window.AndroidJarvis?.openExternalUrl === "function") {
      window.AndroidJarvis.openExternalUrl(`https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(dest)}`);
    } else {
      window.open(`https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(dest)}`, "_blank", "noopener,noreferrer");
    }
  };

  const speakBriefing = () => {
    const firstTurns = Array.isArray(routeData.steps)
      ? routeData.steps.slice(0, 3).map((s) => `${s.text} (${s.distance})`).join(". ")
      : "";
    const msg = `${routeData.summary || "Rota hazır"}. ${firstTurns}`;
    speakBrowserLocal(msg, null, null, chip);
  };

  const copyRoute = () => {
    const txt = `${routeData.origin || "Konum"} -> ${routeData.destination || "Hedef"} | ${routeData.distance_km} km | ${routeData.traffic_minutes} dk | https://maps.google.com/?q=${routeData.latitude},${routeData.longitude}`;
    executeClientAction({ type: "clipboard", text: txt });
    try { navigator.clipboard?.writeText?.(txt); } catch {}
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const stepsList = Array.isArray(routeData.steps) ? routeData.steps : [];

  return (
    <div
      onClick={(e) => { if (e.target === e.currentTarget) onClose?.(); }}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 92,
        background: "rgba(2, 6, 12, 0.82)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 8,
      }}
    >
      <div
        style={{
          width: "min(960px, 98vw)",
          maxHeight: "94vh",
          display: "flex",
          flexDirection: "column",
          borderRadius: 16,
          overflow: "hidden",
          background: "linear-gradient(160deg, rgba(4, 14, 24, 0.97), rgba(2, 7, 14, 0.99))",
          border: `1.5px solid ${accent}`,
          boxShadow: `0 0 48px ${accentGlow}`,
          position: "relative",
        }}
      >
        {/* Header */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "9px 12px",
            borderBottom: `1px solid ${accent}44`,
            background: "rgba(0, 12, 22, 0.9)",
            gap: 8,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 8, minWidth: 0 }}>
            <Compass size={16} color={accent} style={{ flexShrink: 0 }} />
            <div style={{ minWidth: 0 }}>
              <div
                className="mono"
                style={{
                  fontSize: 11.5,
                  fontWeight: 800,
                  letterSpacing: "0.12em",
                  color: "#fff",
                  whiteSpace: "nowrap",
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                }}
              >
                {titleText}
              </div>
              {routeData.address && (
                <div style={{ fontSize: 9.5, color: "#94a3b8", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", maxWidth: 420 }}>
                  {routeData.address}
                </div>
              )}
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 5, flexShrink: 0 }}>
            <span
              className="mono"
              style={{
                fontSize: 9,
                fontWeight: 800,
                padding: "3px 7px",
                borderRadius: 99,
                border: `1px solid ${lvlColor}`,
                color: lvlColor,
                background: `${lvlColor}1a`,
              }}
            >
              {lvl}
            </span>
            <button className="hud-btn" style={{ padding: "5px 7px" }} onClick={speakBriefing} title="Rotayı Sesli Anlat">
              <Volume2 size={13} />
            </button>
            <button className="hud-btn" style={{ padding: "5px 7px" }} onClick={copyRoute} title="Rotayı Kopyala">
              <Copy size={13} />
            </button>
            <button className="hud-btn" style={{ padding: "5px 7px" }} onClick={onClose} title="Kapat">
              <X size={14} />
            </button>
          </div>
        </div>

        {/* 3 Transport Modes + Nearby POI Radar Bar */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 6,
            padding: "6px 12px",
            background: "rgba(2, 10, 18, 0.92)",
            borderBottom: `1px solid ${accent}26`,
            overflowX: "auto",
            flexShrink: 0,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 4, flexShrink: 0 }}>
            {[
              { id: "driving", lbl: "🚗 Araç" },
              { id: "foot", lbl: "🚶 Yürüyüş" },
              { id: "cycling", lbl: "🚲 Bisiklet" },
            ].map((m) => (
              <button
                key={m.id}
                type="button"
                className={`hud-btn ${activeProfile === m.id ? "active" : ""}`}
                style={{ padding: "4px 8px", fontSize: 10, borderRadius: 999 }}
                disabled={loading}
                onClick={() => runRoute(routeData.destination || "Kadıköy", m.id)}
              >
                {m.lbl}
              </button>
            ))}
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 4, flexShrink: 0 }}>
            {[
              { lbl: "⛽ Benzin", q: "benzin istasyonu" },
              { lbl: "💊 Eczane", q: "eczane" },
              { lbl: "🏥 Hastane", q: "hastane" },
              { lbl: "☕ Kafe", q: "kafe" },
              { lbl: "🅿️ Otopark", q: "otopark" },
            ].map((p) => (
              <button
                key={p.lbl}
                type="button"
                className="hud-btn"
                style={{ padding: "4px 7px", fontSize: 9.5, borderRadius: 999 }}
                disabled={loading}
                onClick={() => runRoute(`${routeData.destination || "İstanbul"} ${p.q}`, activeProfile)}
              >
                {p.lbl}
              </button>
            ))}
          </div>
        </div>

        {/* Interactive 3D Hologram Map Stage */}
        <div
          style={{
            position: "relative",
            width: "100%",
            minHeight: 240,
            height: showSteps ? "30vh" : "min(44vh, 390px)",
            overflow: "hidden",
            background: "radial-gradient(circle at center, #061826 0%, #020810 100%)",
            perspective: "920px",
            transition: "height 0.25s ease",
          }}
        >
          <div
            style={{
              position: "absolute",
              inset: tilt3d ? "-8% -4%" : 0,
              transform: tilt3d ? "rotateX(22deg) scale(1.08)" : "none",
              transformOrigin: "center 62%",
              transition: "transform 0.4s cubic-bezier(0.22, 1, 0.36, 1)",
            }}
          >
            <div
              style={{
                position: "absolute",
                inset: 0,
                display: "grid",
                gridTemplateColumns: "repeat(5, 1fr)",
                gridTemplateRows: "repeat(3, 1fr)",
                filter: mapFilter,
                opacity: 0.94,
              }}
            >
              {geo.tileRows.map((dy) =>
                geo.tileCols.map((dx) => (
                  <img
                    key={`${layer}-${geo.zoom}-${geo.baseTx + dx}-${geo.baseTy + dy}`}
                    src={tileUrlForLayer(layer, geo.zoom, geo.baseTx + dx, geo.baseTy + dy)}
                    onError={(e) => {
                      if (!e.currentTarget.dataset.fb) {
                        e.currentTarget.dataset.fb = "1";
                        e.currentTarget.src = tileUrlForLayer("dark", geo.zoom, geo.baseTx + dx, geo.baseTy + dy);
                      }
                    }}
                    alt=""
                    draggable={false}
                    style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }}
                  />
                ))
              )}
            </div>

            <div
              style={{
                position: "absolute",
                inset: 0,
                backgroundImage: `linear-gradient(${accent}18 1px, transparent 1px), linear-gradient(90deg, ${accent}18 1px, transparent 1px)`,
                backgroundSize: "30px 30px",
                pointerEvents: "none",
              }}
            />

            <svg
              viewBox={`0 0 ${geo.totalW} ${geo.totalH}`}
              preserveAspectRatio="none"
              style={{ position: "absolute", inset: 0, width: "100%", height: "100%", pointerEvents: "none" }}
            >
              <defs>
                <filter id="holoGlow" x="-30%" y="-30%" width="160%" height="160%">
                  <feGaussianBlur stdDeviation="6" result="blur" />
                  <feMerge>
                    <feMergeNode in="blur" />
                    <feMergeNode in="SourceGraphic" />
                  </feMerge>
                </filter>
                <radialGradient id="radarCone">
                  <stop offset="0%" stopColor={accent} stopOpacity="0.34" />
                  <stop offset="100%" stopColor={accent} stopOpacity="0" />
                </radialGradient>
              </defs>

              {!isTrafficOnly && (
                <>
                  <polyline points={geo.polyStr} fill="none" stroke={accent} strokeWidth="15" strokeLinecap="round" strokeLinejoin="round" opacity="0.32" filter="url(#holoGlow)" />
                  <polyline points={geo.polyStr} fill="none" stroke="#ffffff" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" opacity="0.95" />
                  <polyline points={geo.polyStr} fill="none" stroke={accent} strokeWidth="5.5" strokeDasharray="18 14" strokeLinecap="round">
                    <animate attributeName="stroke-dashoffset" from="64" to="0" dur="0.95s" repeatCount="indefinite" />
                  </polyline>
                  <circle cx={geo.startPt.x} cy={geo.startPt.y} r="15" fill="rgba(0,0,0,0.72)" stroke="#00f5a0" strokeWidth="3.5" />
                  <circle cx={geo.startPt.x} cy={geo.startPt.y} r="6" fill="#00f5a0" />
                </>
              )}

              <circle cx={geo.endPt.x} cy={geo.endPt.y} r="64" fill="url(#radarCone)" opacity="0.55">
                <animate attributeName="r" values="24;84;24" dur="2.6s" repeatCount="indefinite" />
                <animate attributeName="opacity" values="0.7;0.05;0.7" dur="2.6s" repeatCount="indefinite" />
              </circle>
              <circle cx={geo.endPt.x} cy={geo.endPt.y} r="28" fill="none" stroke={accent} strokeWidth="2.2" opacity="0.65">
                <animate attributeName="r" values="14;40;14" dur="1.9s" repeatCount="indefinite" />
                <animate attributeName="opacity" values="0.9;0.1;0.9" dur="1.9s" repeatCount="indefinite" />
              </circle>
              <circle cx={geo.endPt.x} cy={geo.endPt.y} r="15" fill="rgba(0,0,0,0.8)" stroke={accent} strokeWidth="4" />
              <circle cx={geo.endPt.x} cy={geo.endPt.y} r="6" fill="#ffffff" />
              {liveTrack && geo.livePt && (
                <>
                  <circle cx={geo.livePt.x} cy={geo.livePt.y} r="22" fill="none" stroke="#00f5a0" strokeWidth="2.5" opacity="0.8">
                    <animate attributeName="r" values="10;30;10" dur="1.4s" repeatCount="indefinite" />
                    <animate attributeName="opacity" values="0.9;0.1;0.9" dur="1.4s" repeatCount="indefinite" />
                  </circle>
                  <circle cx={geo.livePt.x} cy={geo.livePt.y} r="9" fill="#00f5a0" stroke="#ffffff" strokeWidth="2.5" />
                </>
              )}
            </svg>
          </div>

          {/* Floating Map Controls */}
          <div style={{ position: "absolute", top: 8, right: 8, display: "flex", flexDirection: "column", gap: 5, zIndex: 4 }}>
            <button type="button" className="hud-btn" style={{ padding: "5px 7px", background: "rgba(2,10,18,0.88)" }} onClick={() => setZoomOffset((z) => Math.min(4, z + 1))}>
              <Plus size={13} />
            </button>
            <button type="button" className="hud-btn" style={{ padding: "5px 7px", background: "rgba(2,10,18,0.88)" }} onClick={() => setZoomOffset((z) => Math.max(-3, z - 1))}>
              <Minus size={13} />
            </button>
            <button
              type="button"
              className={`hud-btn ${layer === "sat" ? "emerald" : ""}`}
              style={{ padding: "5px 7px", fontSize: 9, background: "rgba(2,10,18,0.88)" }}
              onClick={() => setLayer((prev) => (prev === "holo" ? "sat" : prev === "sat" ? "dark" : "holo"))}
            >
              <Layers size={11} /> {layer === "holo" ? "HOLO" : layer === "sat" ? "UYDU" : "GECE"}
            </button>
            <button
              type="button"
              className={`hud-btn ${tilt3d ? "active" : ""}`}
              style={{ padding: "5px 7px", fontSize: 9, background: "rgba(2,10,18,0.88)" }}
              onClick={() => setTilt3d((v) => !v)}
            >
              <Box size={11} /> 3D
            </button>
            <button
              type="button"
              className={`hud-btn ${liveTrack ? "emerald" : ""}`}
              style={{ padding: "5px 7px", fontSize: 9, background: "rgba(2,10,18,0.88)" }}
              onClick={() => setLiveTrack((v) => !v)}
              title="Canlı GPS Takip + Sesli Dönüş Anonsu"
            >
              <Crosshair size={11} /> {liveTrack ? "CANLI" : "TAKİP"}
            </button>
          </div>

          <div
            className="mono"
            style={{
              position: "absolute",
              top: 8,
              left: 10,
              fontSize: 9,
              color: accent,
              background: "rgba(2,10,18,0.75)",
              padding: "3px 7px",
              borderRadius: 6,
              border: `1px solid ${accent}44`,
            }}
          >
            HOLO-NAV v3 // Z{geo.zoom} · {copied ? "KOPYALANDI!" : layer.toUpperCase()}
          </div>
          <div
            className="mono"
            style={{
              position: "absolute",
              bottom: 8,
              left: 10,
              fontSize: 9,
              color: "#cbd5e1",
              background: "rgba(2,10,18,0.75)",
              padding: "3px 7px",
              borderRadius: 6,
            }}
          >
            {Number(routeData.latitude || 0).toFixed(4)}°N · {Number(routeData.longitude || 0).toFixed(4)}°E
          </div>
        </div>

        {/* Turn-by-Turn Steps Drawer */}
        {showSteps && stepsList.length > 0 && (
          <div
            style={{
              maxHeight: 145,
              overflowY: "auto",
              padding: "8px 12px",
              background: "rgba(1, 7, 13, 0.96)",
              borderTop: `1px solid ${accent}33`,
              display: "flex",
              flexDirection: "column",
              gap: 5,
            }}
          >
            {stepsList.map((st, idx) => (
              <div
                key={idx}
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  fontSize: 11.5,
                  color: "#e2e8f0",
                  padding: "4px 8px",
                  borderRadius: 7,
                  background: "rgba(255,255,255,0.03)",
                }}
              >
                <span>
                  <strong className="mono" style={{ color: accent, marginRight: 6 }}>{idx + 1}.</strong>
                  {st.text}
                </span>
                <span className="mono" style={{ fontSize: 10, color: "#94a3b8", flexShrink: 0, marginLeft: 8 }}>
                  {st.distance}
                </span>
              </div>
            ))}
          </div>
        )}

        {/* Telemetry Strip + Quick Search */}
        <div
          style={{
            padding: "10px 12px",
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 8,
            borderTop: `1px solid ${accent}33`,
            background: "rgba(3, 10, 18, 0.97)",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
            {!isTrafficOnly && (
              <>
                <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
                  <MapPin size={13} color={accent} />
                  <div>
                    <div className="mono" style={{ fontSize: 8, color: "#94a3b8" }}>MESAFE</div>
                    <div className="mono" style={{ fontSize: 14, fontWeight: 800, color: "#fff" }}>{routeData.distance_km} km</div>
                  </div>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
                  <Clock size={13} color="#00f5a0" />
                  <div>
                    <div className="mono" style={{ fontSize: 8, color: "#94a3b8" }}>VARIŞ</div>
                    <div className="mono" style={{ fontSize: 14, fontWeight: 800, color: "#00f5a0" }}>{etaClock || `${routeData.base_minutes} dk`}</div>
                  </div>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
                  <Activity size={13} color={lvlColor} />
                  <div>
                    <div className="mono" style={{ fontSize: 8, color: "#94a3b8" }}>SÜRE</div>
                    <div className="mono" style={{ fontSize: 14, fontWeight: 800, color: lvlColor }}>{routeData.traffic_minutes} dk</div>
                  </div>
                </div>
                {(routeData.fuel_try > 0 || routeData.kcal > 0) && (
                  <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
                    <Flame size={13} color="#ffb020" />
                    <div>
                      <div className="mono" style={{ fontSize: 8, color: "#94a3b8" }}>
                        {routeData.fuel_try > 0 ? "YAKIT" : "KALORİ"}
                      </div>
                      <div className="mono" style={{ fontSize: 13.5, fontWeight: 800, color: "#ffb020" }}>
                        {routeData.fuel_try > 0 ? `~${routeData.fuel_try} ₺` : `~${routeData.kcal} kcal`}
                      </div>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
            {stepsList.length > 0 && (
              <button
                type="button"
                className={`hud-btn ${showSteps ? "active" : ""}`}
                style={{ padding: "6px 9px", fontSize: 10.5 }}
                onClick={() => setShowSteps((v) => !v)}
              >
                <List size={12} /> Adımlar ({stepsList.length})
              </button>
            )}
            <form onSubmit={handleQuickRoute} style={{ display: "flex", alignItems: "center", gap: 5 }}>
              <input
                className="hud-input"
                style={{ width: 145, padding: "6px 8px", fontSize: 11 }}
                placeholder="Hedef ara..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
              <button type="submit" className="hud-btn active" style={{ padding: "6px 9px", fontSize: 10.5 }} disabled={loading}>
                <Search size={12} /> {loading ? "..." : "Rota"}
              </button>
            </form>
            <button className="hud-btn emerald" style={{ padding: "6px 9px", fontSize: 10.5 }} onClick={openMapsNav}>
              <Navigation size={12} /> Nav
            </button>
          </div>

          {errMsg && (
            <div style={{ width: "100%", fontSize: 11, color: "#ff5c7a" }} className="mono">
              {errMsg}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
