// language: JavaScript, file: frontend/src/components/LiveVoiceWave.jsx, target: React 18
// Ultra-Light 24-Bar Real-Time Cinema Voice Spectrum Bar (60fps, zero shadowBlur, pauses when hidden)
import React, { useEffect, useRef } from "react";
import { voicePlayer } from "../api.js";
import { activeLivePlayerRef } from "../useGeminiLive.js";

export default function LiveVoiceWave({ state = "idle", chip = "jarvis", micLevel = 0, width = 220, height = 28 }) {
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
    const ctx = canvas.getContext("2d", { alpha: true });
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.scale(dpr, dpr);

    const bars = 24;
    const smooth = new Float32Array(bars);
    let raf = 0;
    let phase = 0;
    let last = 0;

    const isLowEnd = typeof navigator !== "undefined" && Number(navigator.deviceMemory || 6) <= 4;
    const minInterval = isLowEnd ? 34 : 22;

    const draw = (now) => {
      raf = requestAnimationFrame(draw);
      if (document.hidden || now - last < minInterval) return;
      last = now;
      phase += 0.14;

      const st = stateRef.current;
      const ch = chipRef.current;
      const color = ch === "ultron" ? "#ff2438" : ch === "friday" ? "#ff9518" : "#00e5ff";
      const freq = activeLivePlayerRef?.getFrequencyData?.() || voicePlayer.getFrequencyData();

      ctx.clearRect(0, 0, width, height);
      const gap = 3;
      const bw = (width - gap * (bars - 1)) / bars;
      const mid = bars / 2;

      for (let i = 0; i < bars; i++) {
        const dist = Math.abs(i - mid + 0.5) / mid;
        const env = Math.max(0.18, 1 - dist * 0.78);
        let target = 0.08;
        if (freq && freq.length > i) {
          target = Math.max(0.08, (freq[i] / 255) * env);
        } else if (st === "speaking") {
          target = (0.28 + 0.65 * Math.abs(Math.sin(phase * 1.4 + i * 0.45))) * env;
        } else if (st === "thinking" || st === "executing") {
          target = (0.22 + 0.45 * Math.abs(Math.sin(phase * 1.9 - i * 0.35))) * env;
        } else if (st === "listening") {
          const m = Math.max(0.12, micRef.current || 0);
          target = (0.14 + m * 0.85 * Math.abs(Math.sin(phase + i * 0.6))) * env;
        } else {
          target = (0.08 + 0.06 * Math.sin(phase * 0.4 + i * 0.5)) * env;
        }
        smooth[i] += (target - smooth[i]) * 0.28;
        const h = Math.max(2.5, smooth[i] * (height - 2));
        const x = i * (bw + gap);
        const y = (height - h) / 2;
        ctx.fillStyle = color;
        ctx.globalAlpha = 0.35 + smooth[i] * 0.65;
        ctx.beginPath();
        ctx.roundRect ? ctx.roundRect(x, y, bw, h, 2) : ctx.rect(x, y, bw, h);
        ctx.fill();
      }
      ctx.globalAlpha = 1;
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [width, height]);

  return <canvas ref={canvasRef} style={{ width, height, display: "block", pointerEvents: "none" }} />;
}
