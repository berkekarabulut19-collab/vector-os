// language: JavaScript, file: frontend/src/components/ClashArenaOverlay.jsx, target: React 18
// Full Cinematic V.E.C.T.O.R. vs V.O.I.D. Dual-Core Plasma Energy Clash Show (Desktop + Mobile Responsive!)
import React from "react";

export default function ClashArenaOverlay({ clashState }) {
  if (!clashState?.active) return null;

  const isVoid = clashState.speaker === "ultron";
  const clashX = isVoid ? 36 : 64; // Void pushes left (blue), Vector pushes right (red)!

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 88,
        pointerEvents: "none",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "space-between",
        padding: "58px 14px 26px",
        background: isVoid
          ? "radial-gradient(circle at 72% 45%, rgba(255,24,58,0.22), rgba(2,6,14,0.68) 65%)"
          : "radial-gradient(circle at 28% 45%, rgba(0,229,255,0.20), rgba(2,6,14,0.68) 65%)",
        transition: "background 0.35s ease",
      }}
    >
      {/* Top Signal Breach Alert */}
      <div
        className="mono"
        style={{
          padding: "6px 16px",
          borderRadius: 99,
          fontSize: 10.5,
          fontWeight: 800,
          letterSpacing: "0.24em",
          color: isVoid ? "#ff4d6d" : "#38bdf8",
          border: `1.5px solid ${isVoid ? "#ff2a4a" : "#00e5ff"}`,
          background: "rgba(3, 8, 16, 0.88)",
          boxShadow: `0 0 26px ${isVoid ? "rgba(255,42,74,0.5)" : "rgba(0,229,255,0.45)"}`,
          textTransform: "uppercase",
        }}
      >
        ⚡ SİNYAL ÇATIŞMASI • {isVoid ? "V.O.I.D. SİSTEME SIZDI" : "V.E.C.T.O.R. KARŞI ATAK"}
      </div>

      {/* Center Dual-Core Plasma Beam Arena */}
      <div
        style={{
          width: "min(780px, 96vw)",
          height: "clamp(150px, 28vh, 220px)",
          position: "relative",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
        }}
      >
        {/* Left: V.E.C.T.O.R. Core */}
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 8,
            zIndex: 2,
            transform: isVoid ? "scale(0.9)" : "scale(1.12)",
            transition: "transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)",
          }}
        >
          <div
            style={{
              width: "clamp(68px, 14vw, 108px)",
              height: "clamp(68px, 14vw, 108px)",
              borderRadius: "50%",
              background: "radial-gradient(circle, #ffffff 0%, #00e5ff 42%, rgba(0,110,160,0.2) 78%, transparent 100%)",
              border: "2px solid #00e5ff",
              boxShadow: isVoid
                ? "0 0 20px rgba(0,229,255,0.35)"
                : "0 0 48px rgba(0,229,255,0.85), inset 0 0 24px #fff",
              position: "relative",
            }}
          />
          <span className="mono" style={{ fontSize: 11, fontWeight: 800, letterSpacing: "0.2em", color: "#38bdf8" }}>
            V.E.C.T.O.R.
          </span>
        </div>

        {/* Plasma Energy Collision SVG */}
        <svg
          viewBox="0 0 100 40"
          preserveAspectRatio="none"
          style={{
            position: "absolute",
            left: "8%",
            right: "8%",
            top: "12%",
            width: "84%",
            height: "64%",
            zIndex: 1,
          }}
        >
          <defs>
            <filter id="beamGlow" x="-20%" y="-80%" width="140%" height="260%">
              <feGaussianBlur stdDeviation="1.8" result="b" />
              <feMerge>
                <feMergeNode in="b" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>
          {/* V.E.C.T.O.R. Cyan Beam */}
          <line
            x1="0"
            y1="20"
            x2={clashX}
            y2="20"
            stroke="#00e5ff"
            strokeWidth={isVoid ? "2.4" : "4.4"}
            filter="url(#beamGlow)"
          />
          <line x1="0" y1="20" x2={clashX} y2="20" stroke="#ffffff" strokeWidth={isVoid ? "0.9" : "1.8"} />
          <path
            d={`M 0 20 Q ${clashX * 0.35} 12 ${clashX * 0.65} 26 T ${clashX} 20`}
            fill="none"
            stroke="#7dd3fc"
            strokeWidth="0.9"
            strokeDasharray="4 3"
          >
            <animate attributeName="stroke-dashoffset" from="14" to="0" dur="0.35s" repeatCount="indefinite" />
          </path>

          {/* V.O.I.D. Crimson Beam */}
          <line
            x1="100"
            y1="20"
            x2={clashX}
            y2="20"
            stroke="#ff243c"
            strokeWidth={isVoid ? "4.6" : "2.4"}
            filter="url(#beamGlow)"
          />
          <line x1="100" y1="20" x2={clashX} y2="20" stroke="#ffe4e6" strokeWidth={isVoid ? "1.9" : "0.9"} />
          <path
            d={`M 100 20 Q ${clashX + (100 - clashX) * 0.35} 28 ${clashX + (100 - clashX) * 0.65} 12 T ${clashX} 20`}
            fill="none"
            stroke="#fb7185"
            strokeWidth="0.9"
            strokeDasharray="4 3"
          >
            <animate attributeName="stroke-dashoffset" from="0" to="14" dur="0.32s" repeatCount="indefinite" />
          </path>

          {/* Collision Shockwave Core */}
          <circle cx={clashX} cy="20" r="6.5" fill={isVoid ? "#ff243c" : "#00e5ff"} opacity="0.45" filter="url(#beamGlow)">
            <animate attributeName="r" values="4.5;8.5;4.5" dur="0.42s" repeatCount="indefinite" />
          </circle>
          <circle cx={clashX} cy="20" r="3.1" fill="#ffffff" />
        </svg>

        {/* Right: V.O.I.D. Core */}
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 8,
            zIndex: 2,
            transform: isVoid ? "scale(1.14)" : "scale(0.9)",
            transition: "transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)",
          }}
        >
          <div
            style={{
              width: "clamp(68px, 14vw, 108px)",
              height: "clamp(68px, 14vw, 108px)",
              borderRadius: "50%",
              background: "radial-gradient(circle, #ffe4e6 0%, #ff243c 44%, rgba(120,4,20,0.28) 78%, transparent 100%)",
              border: "2px solid #ff243c",
              boxShadow: isVoid
                ? "0 0 52px rgba(255,36,60,0.9), inset 0 0 24px #fff"
                : "0 0 20px rgba(255,36,60,0.38)",
            }}
          />
          <span className="mono" style={{ fontSize: 11, fontWeight: 800, letterSpacing: "0.2em", color: "#ff4d6d" }}>
            V.O.I.D.
          </span>
        </div>
      </div>

      {/* Bottom Cinematic Subtitle Box */}
      <div
        style={{
          width: "min(740px, 94vw)",
          padding: "14px 20px",
          borderRadius: 12,
          background: isVoid
            ? "linear-gradient(135deg, rgba(44,4,12,0.92), rgba(14,2,6,0.95))"
            : "linear-gradient(135deg, rgba(3,24,38,0.92), rgba(2,10,18,0.95))",
          border: `1.5px solid ${isVoid ? "#ff243c" : "#00e5ff"}`,
          boxShadow: `0 0 34px ${isVoid ? "rgba(255,36,60,0.45)" : "rgba(0,229,255,0.4)"}`,
          backdropFilter: "blur(12px)",
          textAlign: "center",
        }}
      >
        <div
          className="mono"
          style={{
            fontSize: 10,
            fontWeight: 800,
            letterSpacing: "0.22em",
            color: isVoid ? "#ff6b81" : "#38bdf8",
            marginBottom: 5,
          }}
        >
          {isVoid ? "V.O.I.D. // SİNYAL ELE GEÇİRİLDİ" : "V.E.C.T.O.R. // GÜVENLİK PROTOKOLÜ"}
        </div>
        <div style={{ fontSize: "clamp(14px, 2.2vw, 17px)", fontWeight: 700, color: "#ffffff", lineHeight: 1.4 }}>
          “{clashState.text}”
        </div>
      </div>
    </div>
  );
}
