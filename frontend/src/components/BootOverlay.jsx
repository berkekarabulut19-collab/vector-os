// language: JavaScript, file: frontend/src/components/BootOverlay.jsx, target: React 18
// Fullscreen Cinematic Stark / Ultron Neural Core Boot Sequence (smooth 2.0s ignition, click to skip)
import React, { useEffect, useState } from "react";
import { playBoot } from "../soundFx.js";

export default function BootOverlay({ chip = "jarvis", customName = "", onDone }) {
  const [phase, setPhase] = useState(0); // 0=spark, 1=expand+title, 2=fadeout

  const isUltron = chip === "ultron";
  const isFriday = chip === "friday";
  const accent = isUltron ? "#ff2438" : isFriday ? "#ff9518" : "#00e2d6";
  const glow = isUltron ? "rgba(255, 36, 56, 0.48)" : isFriday ? "rgba(255, 149, 24, 0.44)" : "rgba(0, 226, 214, 0.44)";
  const title = customName || (isUltron ? "V . O . I . D" : isFriday ? "N . O . V . A" : "V . E . C . T . O . R");

  useEffect(() => {
    playBoot(chip);
    const t1 = setTimeout(() => setPhase(1), 260);
    const t2 = setTimeout(() => setPhase(2), 1680);
    const t3 = setTimeout(() => onDone?.(), 2180);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
      clearTimeout(t3);
    };
  }, []);

  return (
    <div
      onClick={() => onDone?.()}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 120,
        background: `radial-gradient(circle at 50% 50%, ${phase >= 1 ? glow.replace("0.4", "0.14") : "rgba(0,0,0,0)"}, #020408 68%)`,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: 28,
        opacity: phase === 2 ? 0 : 1,
        transition: "opacity 0.5s ease, background 0.8s ease",
        cursor: "pointer",
        overflow: "hidden",
      }}
    >
      {/* Expanding Luminous Ignition Rings */}
      <div style={{ position: "relative", width: 220, height: 220, display: "flex", alignItems: "center", justifyContent: "center" }}>
        <div
          style={{
            position: "absolute",
            width: phase >= 1 ? 210 : 18,
            height: phase >= 1 ? 210 : 18,
            borderRadius: "50%",
            border: `1.5px solid ${accent}`,
            opacity: phase >= 1 ? 0.55 : 0.95,
            boxShadow: `0 0 36px ${glow}`,
            transition: "all 0.85s cubic-bezier(0.16, 1, 0.3, 1)",
          }}
        />
        <div
          style={{
            position: "absolute",
            width: phase >= 1 ? 152 : 12,
            height: phase >= 1 ? 152 : 12,
            borderRadius: "50%",
            border: `2px dashed ${accent}`,
            opacity: phase >= 1 ? 0.78 : 0,
            animation: "chipSpinCW 10s linear infinite",
            transition: "all 0.75s cubic-bezier(0.16, 1, 0.3, 1)",
          }}
        />
        <div
          style={{
            width: phase >= 1 ? 42 : 14,
            height: phase >= 1 ? 42 : 14,
            borderRadius: "50%",
            background: `radial-gradient(circle, #ffffff 0%, ${accent} 58%, transparent 100%)`,
            boxShadow: `0 0 48px ${accent}`,
            transition: "all 0.6s cubic-bezier(0.16, 1, 0.3, 1)",
          }}
        />
      </div>

      {/* Cinematic Letter-Spaced Title Reveal */}
      <div
        style={{
          textAlign: "center",
          opacity: phase >= 1 ? 1 : 0,
          transform: phase >= 1 ? "translateY(0)" : "translateY(14px)",
          transition: "all 0.65s cubic-bezier(0.16, 1, 0.3, 1)",
        }}
      >
        <div
          className="mono"
          style={{
            fontSize: 28,
            fontWeight: 800,
            letterSpacing: "0.34em",
            color: "#ffffff",
            textShadow: `0 0 26px ${accent}`,
          }}
        >
          {title}
        </div>
        <div
          className="mono"
          style={{
            fontSize: 10.5,
            letterSpacing: "0.28em",
            color: accent,
            marginTop: 10,
            opacity: 0.88,
          }}
        >
          NÖRAL ÇEKİRDEK SENKRONİZE · V.E.C.T.O.R. NEURAL ENGINE
        </div>
      </div>
    </div>
  );
}
