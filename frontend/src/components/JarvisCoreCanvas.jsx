// language: JavaScript, file: frontend/src/components/JarvisCoreCanvas.jsx, target: React 18
// Cinema-Grade Organic Wavy Neural Core (matching Iron Man / Age of Ultron Fluid Energy Rings + Volumetric Core Glow)
import React, { useEffect, useRef } from "react";
import { voicePlayer } from "../api.js";
import { activeLivePlayerRef } from "../useGeminiLive.js";

function getPalette(chip, state) {
  const isFriday = chip === "friday";
  const isUltron = chip === "ultron";
  const speedBoost = state === "speaking" ? 1.85 : state === "thinking" || state === "executing" ? 2.3 : state === "listening" ? 1.25 : 0.85;

  if (isUltron) {
    return {
      primary: "#ff2438",
      secondary: "#a80d1a",
      accent: "#e8b44c",
      glow: "rgba(255, 32, 48, 0.52)",
      coreGlow: "rgba(255, 65, 70, 0.85)",
      speed: speedBoost * 1.1,
    };
  }
  if (isFriday) {
    return {
      primary: "#ff9518",
      secondary: "#b84e00",
      accent: "#ffe08a",
      glow: "rgba(255, 148, 24, 0.46)",
      coreGlow: "rgba(255, 175, 64, 0.82)",
      speed: speedBoost,
    };
  }
  return {
    primary: "#00e2d6",
    secondary: "#006e75",
    accent: "#9ffeff",
    glow: "rgba(0, 226, 214, 0.46)",
    coreGlow: "rgba(110, 255, 248, 0.84)",
    speed: speedBoost,
  };
}

export default function JarvisCoreCanvas({
  state = "idle",
  chip = "jarvis",
  size = 330,
  micLevel = 0,
  onClick,
}) {
  const canvasRef = useRef(null);
  const stateRef = useRef(state);
  const chipRef = useRef(chip);
  const micRef = useRef(micLevel);

  useEffect(() => { stateRef.current = state; }, [state]);
  useEffect(() => { chipRef.current = chip; }, [chip]);
  useEffect(() => { micRef.current = micLevel; }, [micLevel]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const isMobileViewport = window.innerWidth < 860;
    const ctx = canvas.getContext("2d", { alpha: true });
    const dpr = Math.min(window.devicePixelRatio || 1, isMobileViewport ? 1.45 : 2);
    canvas.width = Math.round(size * dpr);
    canvas.height = Math.round(size * dpr);
    ctx.scale(dpr, dpr);

    let rafId = 0;
    let t = 0;
    let smoothEnergy = 0.1;
    let lastDraw = 0;

    const drawOrganicWaveRing = (cx, cy, baseR, amp, lobes, phase, rot, color, alpha, lineWidth) => {
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(rot);
      ctx.beginPath();
      const steps = isMobileViewport ? 84 : 150;
      for (let i = 0; i <= steps; i++) {
        const a = (i / steps) * Math.PI * 2;
        const w1 = Math.sin(a * lobes + phase) * amp;
        const w2 = Math.cos(a * (lobes - 3) - phase * 1.35) * (amp * 0.48);
        const w3 = Math.sin(a * (lobes + 4) + phase * 0.7) * (amp * 0.22);
        const r = baseR + w1 + w2 + w3;
        const x = Math.cos(a) * r;
        const y = Math.sin(a) * r;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.closePath();
      ctx.strokeStyle = color;
      ctx.globalAlpha = alpha;
      ctx.lineWidth = lineWidth;
      ctx.shadowColor = color;
      ctx.shadowBlur = isMobileViewport ? 5 : 10;
      ctx.stroke();
      ctx.restore();
    };

    const render = (now) => {
      rafId = requestAnimationFrame(render);
      if (document.hidden) return;
      if (now - lastDraw < 16) return;
      lastDraw = now;

      const palette = getPalette(chipRef.current, stateRef.current);
      t += 0.018 * palette.speed;

      const cx = size / 2;
      const cy = size / 2;

      const freq = activeLivePlayerRef?.getFrequencyData?.() || voicePlayer.getFrequencyData();
      let targetEnergy = micRef.current || 0;
      if (freq && freq.length) {
        let sum = 0;
        for (let i = 0; i < 24; i++) sum += freq[i];
        targetEnergy = Math.max(targetEnergy, sum / (24 * 255));
      } else if (stateRef.current === "speaking") {
        targetEnergy = 0.42 + 0.28 * Math.abs(Math.sin(t * 4.4)) * Math.abs(Math.cos(t * 2.1));
      } else if (stateRef.current === "thinking" || stateRef.current === "executing") {
        targetEnergy = 0.34 + 0.18 * Math.sin(t * 3.8);
      } else {
        targetEnergy = 0.09 + 0.04 * Math.sin(t * 1.4);
      }
      smoothEnergy += (targetEnergy - smoothEnergy) * 0.16;

      ctx.clearRect(0, 0, size, size);

      // 1. Deep volumetric ambient bloom
      const bloom = ctx.createRadialGradient(cx, cy, size * 0.02, cx, cy, size * 0.48);
      bloom.addColorStop(0, palette.coreGlow);
      bloom.addColorStop(0.24, palette.glow);
      bloom.addColorStop(0.62, "rgba(0,0,0,0)");
      ctx.fillStyle = bloom;
      ctx.fillRect(0, 0, size, size);

      // 2. Outer delicate dotted orbit ring
      const outerR = size * 0.445;
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(t * 0.12);
      ctx.fillStyle = palette.primary;
      for (let i = 0; i < 64; i++) {
        const a = (i / 64) * Math.PI * 2;
        ctx.globalAlpha = i % 4 === 0 ? 0.45 : 0.16;
        ctx.beginPath();
        ctx.arc(Math.cos(a) * outerR, Math.sin(a) * outerR, i % 4 === 0 ? 1.5 : 0.9, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();

      // 3. Two sleek opposing outer energy arcs (exact cinema HUD silhouette!)
      ctx.save();
      ctx.translate(cx, cy);
      ctx.lineCap = "round";
      ctx.lineWidth = 2.4;
      ctx.strokeStyle = palette.primary;
      ctx.globalAlpha = 0.78;
      ctx.shadowColor = palette.primary;
      ctx.shadowBlur = 12;
      ctx.beginPath();
      ctx.arc(0, 0, outerR, -Math.PI * 0.92 + t * 0.25, -Math.PI * 0.36 + t * 0.25);
      ctx.stroke();

      ctx.strokeStyle = palette.accent;
      ctx.globalAlpha = 0.72;
      ctx.shadowColor = palette.accent;
      ctx.beginPath();
      ctx.arc(0, 0, outerR, Math.PI * 0.12 - t * 0.2, Math.PI * 0.48 - t * 0.2);
      ctx.stroke();
      ctx.restore();

      // 4. Four fluid organic wavy neural rings (react directly to speech & mic!)
      const waveAmp = 4.5 + smoothEnergy * 16.0;
      drawOrganicWaveRing(cx, cy, size * 0.355, waveAmp * 1.1, 11, t * 1.9, t * 0.18, palette.primary, 0.38, 1.5);
      drawOrganicWaveRing(cx, cy, size * 0.305, waveAmp * 0.95, 9, -t * 2.3, -t * 0.24, palette.primary, 0.62, 1.9);
      drawOrganicWaveRing(cx, cy, size * 0.255, waveAmp * 0.78, 7, t * 2.7, t * 0.3, palette.accent, 0.42, 1.4);
      drawOrganicWaveRing(cx, cy, size * 0.205, waveAmp * 0.55, 8, -t * 3.1, -t * 0.16, palette.primary, 0.55, 1.6);

      // 5. Pure luminous fusion pinpoint core (bright white center + rich colored halo)
      const corePulse = 1 + smoothEnergy * 0.32 + 0.04 * Math.sin(t * 3.2);
      const haloR = size * 0.145 * corePulse;
      const halo = ctx.createRadialGradient(cx, cy, 1, cx, cy, haloR);
      halo.addColorStop(0, "#ffffff");
      halo.addColorStop(0.22, "#ffffff");
      halo.addColorStop(0.45, palette.primary);
      halo.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = halo;
      ctx.beginPath();
      ctx.arc(cx, cy, haloR, 0, Math.PI * 2);
      ctx.fill();

      ctx.globalAlpha = 1;
    };

    rafId = requestAnimationFrame(render);
    return () => cancelAnimationFrame(rafId);
  }, [size]);

  return (
    <div
      onClick={() => {
        if (navigator.vibrate) navigator.vibrate(14);
        onClick?.();
      }}
      style={{
        position: "relative",
        width: size,
        height: size,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        cursor: onClick ? "pointer" : "default",
        userSelect: "none",
      }}
      title="Mikrofonu aç / kapat (F4)"
    >
      <canvas ref={canvasRef} style={{ width: size, height: size, display: "block" }} />
    </div>
  );
}
