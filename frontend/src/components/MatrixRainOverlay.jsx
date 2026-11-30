// language: JavaScript, file: frontend/src/components/MatrixRainOverlay.jsx, target: React 18
// Zero-Lag Neon Digital Matrix Rain Show Overlay (click anywhere to dismiss)
import React, { useEffect, useRef } from "react";

export default function MatrixRainOverlay({ active, chip = "jarvis", onClose }) {
  const ref = useRef(null);

  useEffect(() => {
    if (!active) return;
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const w = (canvas.width = window.innerWidth);
    const h = (canvas.height = window.innerHeight);
    const fontSize = 15;
    const cols = Math.floor(w / fontSize);
    const drops = Array(cols).fill(1);
    const chars = "01VECTORVOIDNOVA$#@*+=<>";
    const color = chip === "ultron" ? "#ff243c" : chip === "friday" ? "#ff9f1c" : "#00f0ff";

    const id = setInterval(() => {
      ctx.fillStyle = "rgba(2, 6, 12, 0.08)";
      ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = color;
      ctx.font = `${fontSize}px monospace`;
      for (let i = 0; i < drops.length; i++) {
        const ch = chars[Math.floor(Math.random() * chars.length)];
        ctx.fillText(ch, i * fontSize, drops[i] * fontSize);
        if (drops[i] * fontSize > h && Math.random() > 0.975) drops[i] = 0;
        drops[i]++;
      }
    }, 36);
    return () => clearInterval(id);
  }, [active, chip]);

  if (!active) return null;

  return (
    <canvas
      ref={ref}
      onClick={onClose}
      title="Kapatmak için tıkla"
      style={{ position: "fixed", inset: 0, zIndex: 85, cursor: "pointer", opacity: 0.78 }}
    />
  );
}
