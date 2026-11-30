// language: JavaScript, file: frontend/src/components/HoloRouteModal.jsx, target: React 18
// Cinematic Holographic In-App Route & Live Traffic Projection Overlay (ZERO external browser popups!)
import React, { useMemo, useState } from "react";
import { X, Navigation, MapPin, Clock, Activity, Search } from "lucide-react";
import { apiFetch, fetchStandaloneHoloRoute, getApiUrl, getStoredToken, isEmbeddedLocalOrigin, isNativeAndroid } from "../api.js";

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

export default function HoloRouteModal({ routeData, chip = "jarvis", onUpdateRoute, onClose }) {
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);

  const accent = chip === "ultron" ? "#ff2a4a" : chip === "friday" ? "#ff9f1c" : "#00e5ff";
  const accentGlow =
    chip === "ultron"
      ? "rgba(255,42,74,0.45)"
      : chip === "friday"
      ? "rgba(255,159,28,0.42)"
      : "rgba(0,229,255,0.42)";
  const mapFilter =
    chip === "ultron"
      ? "sepia(1) hue-rotate(312deg) saturate(4.2) brightness(0.75) contrast(1.28)"
      : chip === "friday"
      ? "sepia(1) hue-rotate(355deg) saturate(3.2) brightness(0.8) contrast(1.22)"
      : "sepia(1) hue-rotate(142deg) saturate(3.2) brightness(0.82) contrast(1.24)";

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
    const zoom = chooseZoom(minLat, maxLat, minLon, maxLon);
    const center = projectWebMercator(midLat, midLon, zoom);
    const baseTx = Math.floor(center.x);
    const baseTy = Math.floor(center.y);

    // 5x3 tile grid centered around (baseTx, baseTy) -> 1280x768 virtual space
    const tileCols = [-2, -1, 0, 1, 2];
    const tileRows = [-1, 0, 1];
    const leftX = baseTx - 2;
    const topY = baseTy - 1;
    const totalW = 5 * 256;
    const totalH = 3 * 256;

    const toSvg = (la, lo) => {
      const p = projectWebMercator(la, lo, zoom);
      return {
        x: (p.x - leftX) * 256,
        y: (p.y - topY) * 256,
      };
    };

    const svgPts = rawPts.map(([la, lo]) => toSvg(la, lo));
    const polyStr = svgPts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const startPt = svgPts[0];
    const endPt = svgPts[svgPts.length - 1];

    return { zoom, baseTx, baseTy, tileCols, tileRows, totalW, totalH, polyStr, startPt, endPt };
  }, [routeData]);

  if (!routeData || !geo) return null;

  const isTrafficOnly = !routeData.distance_km && Boolean(routeData.location);
  const titleText = isTrafficOnly
    ? `${String(routeData.location || "").toUpperCase()} CANLI TRAFİK RADARI`
    : `${String(routeData.origin || "KONUM").toUpperCase()}  ➔  ${String(routeData.destination || "HEDEF").toUpperCase()}`;

  const lvl = String(routeData.traffic_level || "ORTA").toUpperCase();
  const lvlColor = lvl.includes("YOĞUN") ? "#ff3b5c" : lvl.includes("AKICI") ? "#00f5a0" : "#ffb020";

  const handleQuickRoute = async (e) => {
    e.preventDefault();
    if (!query.trim() || loading) return;
    setLoading(true);
    try {
      const res = isEmbeddedLocalOrigin()
        ? await fetchStandaloneHoloRoute(query.trim())
        : await apiFetch("/api/holo-route", {
            method: "POST",
            body: JSON.stringify({ destination: query.trim() }),
          }).catch(() => fetchStandaloneHoloRoute(query.trim()));
      if (res?.ok) {
        onUpdateRoute?.(res);
        setQuery("");
      }
    } catch {}
    setLoading(false);
  };

  return (
    <div
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose?.();
      }}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 92,
        background: "rgba(2, 6, 12, 0.72)",
        backdropFilter: "blur(10px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 14,
      }}
    >
      <div
        style={{
          width: "min(920px, 96vw)",
          maxHeight: "90vh",
          display: "flex",
          flexDirection: "column",
          borderRadius: 14,
          overflow: "hidden",
          background: "linear-gradient(160deg, rgba(4, 14, 22, 0.94), rgba(2, 7, 13, 0.97))",
          border: `1.5px solid ${accent}`,
          boxShadow: `0 0 42px ${accentGlow}, inset 0 0 28px rgba(0, 229, 255, 0.08)`,
          position: "relative",
        }}
      >
        {/* Holographic Header */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "11px 16px",
            borderBottom: `1px solid ${accent}44`,
            background: "rgba(0, 12, 20, 0.78)",
            gap: 10,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0 }}>
            <Navigation size={16} color={accent} />
            <div style={{ minWidth: 0 }}>
              <div
                className="mono"
                style={{
                  fontSize: 12,
                  fontWeight: 800,
                  letterSpacing: "0.18em",
                  color: "#fff",
                  whiteSpace: "nowrap",
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                }}
              >
                {titleText}
              </div>
              {routeData.address && (
                <div
                  style={{
                    fontSize: 10.5,
                    color: "#94a3b8",
                    whiteSpace: "nowrap",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                    maxWidth: 520,
                  }}
                >
                  {routeData.address}
                </div>
              )}
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span
              className="mono"
              style={{
                fontSize: 10,
                fontWeight: 800,
                padding: "3px 9px",
                borderRadius: 99,
                border: `1px solid ${lvlColor}`,
                color: lvlColor,
                background: `${lvlColor}18`,
              }}
            >
              TRAFİK: {lvl}
            </span>
            <button className="hud-btn" style={{ padding: "5px 8px" }} onClick={onClose} title="Kapat (ESC)">
              <X size={14} />
            </button>
          </div>
        </div>

        {/* Holographic 3D-Tilt Map Stage with Real OSRM Neon Polyline */}
        <div
          style={{
            position: "relative",
            width: "100%",
            aspectRatio: "16 / 8.2",
            minHeight: 240,
            maxHeight: "52vh",
            overflow: "hidden",
            background: "#020810",
          }}
        >
          {/* CartoDB Dark Matter Tiles via Local Proxy */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              display: "grid",
              gridTemplateColumns: "repeat(5, 1fr)",
              gridTemplateRows: "repeat(3, 1fr)",
              filter: mapFilter,
              opacity: 0.9,
            }}
          >
            {geo.tileRows.map((dy) =>
              geo.tileCols.map((dx) => (
                <img
                  key={`${geo.zoom}-${geo.baseTx + dx}-${geo.baseTy + dy}`}
                  src={
                    isEmbeddedLocalOrigin()
                      ? `https://a.basemaps.cartocdn.com/dark_all/${geo.zoom}/${geo.baseTx + dx}/${geo.baseTy + dy}.png`
                      : getApiUrl(
                          `/api/map/tile/${geo.zoom}/${geo.baseTx + dx}/${geo.baseTy + dy}.png?token=${encodeURIComponent(
                            getStoredToken()
                          )}`
                        )
                  }
                  alt=""
                  draggable={false}
                  style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }}
                />
              ))
            )}
          </div>

          {/* Neon Hologram Scan Grid */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              backgroundImage: `linear-gradient(${accent}14 1px, transparent 1px), linear-gradient(90deg, ${accent}14 1px, transparent 1px)`,
              backgroundSize: "34px 34px",
              pointerEvents: "none",
            }}
          />

          {/* SVG Real GPS Route Polyline + Animated Energy Flow + Pins */}
          <svg
            viewBox={`0 0 ${geo.totalW} ${geo.totalH}`}
            preserveAspectRatio="none"
            style={{ position: "absolute", inset: 0, width: "100%", height: "100%", pointerEvents: "none" }}
          >
            <defs>
              <filter id="holoGlow" x="-30%" y="-30%" width="160%" height="160%">
                <feGaussianBlur stdDeviation="5" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>

            {!isTrafficOnly && (
              <>
                {/* Outer neon aura */}
                <polyline
                  points={geo.polyStr}
                  fill="none"
                  stroke={accent}
                  strokeWidth="12"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  opacity="0.28"
                  filter="url(#holoGlow)"
                />
                {/* Crisp core route */}
                <polyline
                  points={geo.polyStr}
                  fill="none"
                  stroke="#ffffff"
                  strokeWidth="4.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  opacity="0.92"
                />
                {/* Animated telemetry dash */}
                <polyline
                  points={geo.polyStr}
                  fill="none"
                  stroke={accent}
                  strokeWidth="5"
                  strokeDasharray="16 14"
                  strokeLinecap="round"
                >
                  <animate attributeName="stroke-dashoffset" from="60" to="0" dur="1.1s" repeatCount="indefinite" />
                </polyline>

                {/* Origin Node */}
                <circle cx={geo.startPt.x} cy={geo.startPt.y} r="13" fill="rgba(0,0,0,0.65)" stroke="#00f5a0" strokeWidth="3.5" />
                <circle cx={geo.startPt.x} cy={geo.startPt.y} r="5" fill="#00f5a0" />
              </>
            )}

            {/* Destination Radar Target */}
            <circle cx={geo.endPt.x} cy={geo.endPt.y} r="28" fill="none" stroke={accent} strokeWidth="2" opacity="0.55">
              <animate attributeName="r" values="14;34;14" dur="2.1s" repeatCount="indefinite" />
              <animate attributeName="opacity" values="0.85;0.1;0.85" dur="2.1s" repeatCount="indefinite" />
            </circle>
            <circle cx={geo.endPt.x} cy={geo.endPt.y} r="14" fill="rgba(0,0,0,0.75)" stroke={accent} strokeWidth="3.5" />
            <circle cx={geo.endPt.x} cy={geo.endPt.y} r="5.5" fill="#ffffff" />
          </svg>

          {/* Corner HUD Reticle Marks */}
          <div style={{ position: "absolute", top: 10, left: 12, fontSize: 10, color: accent }} className="mono">
            HOLO-NAV // OSRM LIVE VECTOR
          </div>
          <div style={{ position: "absolute", bottom: 10, right: 12, fontSize: 10, color: "#94a3b8" }} className="mono">
            {Number(routeData.latitude || 0).toFixed(4)}°N · {Number(routeData.longitude || 0).toFixed(4)}°E
          </div>
        </div>

        {/* Telemetry Strip + Quick Search */}
        <div
          style={{
            padding: "12px 16px",
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 10,
            borderTop: `1px solid ${accent}33`,
            background: "rgba(3, 10, 18, 0.92)",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 14, flexWrap: "wrap" }}>
            {!isTrafficOnly && (
              <>
                <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <MapPin size={14} color={accent} />
                  <div>
                    <div className="mono" style={{ fontSize: 9, color: "#94a3b8" }}>MESAFE</div>
                    <div className="mono" style={{ fontSize: 15, fontWeight: 800, color: "#fff" }}>
                      {routeData.distance_km} km
                    </div>
                  </div>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <Clock size={14} color="#00f5a0" />
                  <div>
                    <div className="mono" style={{ fontSize: 9, color: "#94a3b8" }}>NORMAL</div>
                    <div className="mono" style={{ fontSize: 15, fontWeight: 800, color: "#e2e8f0" }}>
                      {routeData.base_minutes} dk
                    </div>
                  </div>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <Activity size={14} color={lvlColor} />
                  <div>
                    <div className="mono" style={{ fontSize: 9, color: "#94a3b8" }}>TRAFİKLİ ETA</div>
                    <div className="mono" style={{ fontSize: 15, fontWeight: 800, color: lvlColor }}>
                      {routeData.traffic_minutes} dk
                    </div>
                  </div>
                </div>
              </>
            )}
            {isTrafficOnly && (
              <div style={{ fontSize: 12.5, color: "#e2e8f0", maxWidth: 460 }}>{routeData.summary}</div>
            )}
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
            <form onSubmit={handleQuickRoute} style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <input
                className="hud-input"
                style={{ width: 175, padding: "6px 10px", fontSize: 11.5 }}
                placeholder="Başka hedef yaz..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
              <button type="submit" className="hud-btn active" style={{ padding: "6px 10px", fontSize: 11 }} disabled={loading}>
                <Search size={12} /> {loading ? "..." : "Rota"}
              </button>
            </form>

            {isNativeAndroid() && routeData.destination && (
              <button
                className="hud-btn emerald"
                style={{ padding: "6px 10px", fontSize: 11 }}
                onClick={() => window.AndroidJarvis?.openNavigation?.(routeData.destination)}
              >
                <Navigation size={12} /> Navigasyon
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
