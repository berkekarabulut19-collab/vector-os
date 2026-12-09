// language: JavaScript, file: frontend/src/components/JarvisCoreCanvas.jsx, target: React 18 + WebGL2/WebGL1
// Cinema-Grade GPU WebGL Volumetric Plasma Core (Zero CPU shadowBlur, 60fps Mobile, 3-Band Audio Reactive)
import React, { useEffect, useRef } from "react";
import { voicePlayer } from "../api.js";
import { activeLivePlayerRef } from "../useGeminiLive.js";

const VERT_SRC = `
attribute vec2 a_pos;
varying vec2 v_uv;
void main() {
  v_uv = a_pos * 0.5 + 0.5;
  gl_Position = vec4(a_pos, 0.0, 1.0);
}
`;

const FRAG_SRC = `
precision highp float;
varying vec2 v_uv;
uniform float u_time;
uniform float u_energy;
uniform float u_bass;
uniform float u_mid;
uniform float u_high;
uniform vec3 u_primary;
uniform vec3 u_secondary;
uniform vec3 u_accent;
uniform float u_chipMode; // 0=VECTOR, 1=NOVA, 2=VOID

float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
    mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
    u.y
  );
}

float fbm(vec2 p) {
  float v = 0.0;
  float a = 0.5;
  mat2 rot = mat2(0.8, 0.6, -0.6, 0.8);
  for (int i = 0; i < 4; i++) {
    v += a * noise(p);
    p = rot * p * 2.05;
    a *= 0.5;
  }
  return v;
}

void main() {
  vec2 uv = (v_uv - 0.5) * 2.0;
  float r = length(uv);
  if (r > 1.02) {
    gl_FragColor = vec4(0.0);
    return;
  }

  float a = atan(uv.y, uv.x);
  float t = u_time;
  float en = u_energy;

  // Organic FBM plasma distortion modulated by audio energy
  float warpFreq = u_chipMode > 1.5 ? 5.0 : 3.2;
  float n1 = fbm(uv * warpFreq + vec2(cos(t * 0.6), sin(t * 0.5)) * 1.4);
  float n2 = fbm(uv * (warpFreq * 1.7) - vec2(sin(t * 0.9), cos(t * 0.7)) * 1.8);
  float plasma = (n1 * 0.6 + n2 * 0.4);

  // Inner volumetric reactor core
  float coreRad = 0.21 + en * 0.09 + u_bass * 0.06;
  float coreGlow = exp(-pow(r / max(0.08, coreRad), 2.1));
  float hotCenter = exp(-pow(r / (0.075 + en * 0.03), 2.4));

  // Primary organic undulating wave ring 1 (sub-bass + mid reactive)
  float lobes1 = u_chipMode > 1.5 ? 9.0 : (u_chipMode > 0.5 ? 6.0 : 7.0);
  float wave1 = sin(a * lobes1 + t * 2.2) * (0.025 + en * 0.055 + u_bass * 0.04)
              + cos(a * (lobes1 - 3.0) - t * 2.9) * (0.014 + u_mid * 0.035);
  float ring1R = 0.52 + wave1 + (plasma - 0.5) * (0.04 + en * 0.06);
  float ring1 = exp(-abs(r - ring1R) * (42.0 - en * 10.0));

  // Secondary counter-rotating filament ring 2 (mid + treble reactive)
  float wave2 = cos(a * (lobes1 + 4.0) - t * 3.1) * (0.018 + u_high * 0.045)
              + sin(a * 3.0 + t * 1.7) * 0.016;
  float ring2R = 0.65 + wave2;
  float ring2 = exp(-abs(r - ring2R) * 58.0) * (0.55 + u_mid * 0.45);

  // Outer precision HUD segmented arc
  float outerArcR = 0.84;
  float arcMask = smoothstep(0.15, 0.35, sin(a * 2.0 + t * 0.7)) * 0.75 + 0.25;
  float ticks = step(0.86, sin(a * 36.0 - t * 0.5)) * smoothstep(0.88, 0.85, r) * smoothstep(0.79, 0.82, r);
  float outerRing = exp(-abs(r - outerArcR) * 75.0) * arcMask;

  // Ambient bloom halo
  float halo = exp(-r * 2.65) * (0.42 + en * 0.48) * (0.75 + 0.45 * plasma);

  // Subtle chromatic edge shift for cinema lens feel
  float rShift = exp(-abs(r - (ring1R + 0.012)) * 46.0) * 0.35;
  float bShift = exp(-abs(r - (ring1R - 0.012)) * 46.0) * 0.35;

  vec3 col = vec3(0.0);
  col += u_secondary * halo * 0.95;
  col += u_primary * (coreGlow * 0.85 + ring1 * 1.15 + outerRing * 0.85 + ticks * 0.55);
  col += u_accent * (hotCenter * 1.35 + ring2 * 0.95);
  col.r += rShift * u_primary.r;
  col.b += bShift * u_accent.b;

  // V.O.I.D. aggressive red shockwave pulses
  if (u_chipMode > 1.5) {
    float shockR = fract(t * 0.45) * 0.92;
    float shock = exp(-abs(r - shockR) * 34.0) * (1.0 - shockR) * (0.35 + en * 0.8);
    col += vec3(1.0, 0.14, 0.22) * shock;
  }

  float edgeFade = smoothstep(1.0, 0.88, r);
  float alpha = clamp((halo + coreGlow + ring1 + ring2 + outerRing + ticks) * edgeFade, 0.0, 1.0);
  gl_FragColor = vec4(col * edgeFade, alpha);
}
`;

function hexToRgb01(hex) {
  const n = parseInt(hex.replace("#", ""), 16);
  return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
}

function getPalette(chip, state) {
  const isFriday = chip === "friday";
  const isUltron = chip === "ultron";
  const speedBoost = state === "speaking" ? 1.9 : state === "thinking" || state === "executing" ? 2.35 : state === "listening" ? 1.25 : 0.82;
  if (isUltron) {
    return {
      primary: "#ff2438",
      secondary: "#a80d1a",
      accent: "#ffae42",
      chipMode: 2.0,
      speed: speedBoost * 1.15,
    };
  }
  if (isFriday) {
    return {
      primary: "#ff9518",
      secondary: "#b84e00",
      accent: "#ffe08a",
      chipMode: 1.0,
      speed: speedBoost,
    };
  }
  return {
    primary: "#00e2d6",
    secondary: "#006e75",
    accent: "#9ffeff",
    chipMode: 0.0,
    speed: speedBoost,
  };
}

function compileShader(gl, type, src) {
  const sh = gl.createShader(type);
  gl.shaderSource(sh, src);
  gl.compileShader(sh);
  if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
    gl.deleteShader(sh);
    return null;
  }
  return sh;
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
    const isMobile = window.innerWidth < 860;
    const isLowEnd =
      isMobile &&
      ((typeof navigator !== "undefined" && Number(navigator.deviceMemory || 6) <= 4) ||
        (typeof navigator !== "undefined" && Number(navigator.hardwareConcurrency || 8) <= 4));
    const dpr = isLowEnd ? 1.0 : Math.min(window.devicePixelRatio || 1, isMobile ? 1.45 : 2);
    const frameIntervalMs = isLowEnd ? 32 : 16;
    canvas.width = Math.round(size * dpr);
    canvas.height = Math.round(size * dpr);

    const onContextLost = (e) => {
      e.preventDefault();
      cancelAnimationFrame(rafId);
    };
    canvas.addEventListener("webglcontextlost", onContextLost, false);

    let rafId = 0;
    let t = 0;
    let smoothEnergy = 0.1;
    let smoothBass = 0.0;
    let smoothMid = 0.0;
    let smoothHigh = 0.0;
    let lastDraw = 0;

    // Try GPU WebGL2 / WebGL1 first (10x sharper + zero CPU shadowBlur!)
    const gl =
      canvas.getContext("webgl2", { alpha: true, antialias: false, powerPreference: "high-performance" }) ||
      canvas.getContext("webgl", { alpha: true, antialias: false });

    let prog = null;
    if (gl) {
      const vs = compileShader(gl, gl.VERTEX_SHADER, VERT_SRC);
      const fs = compileShader(gl, gl.FRAGMENT_SHADER, FRAG_SRC);
      if (vs && fs) {
        prog = gl.createProgram();
        gl.attachShader(prog, vs);
        gl.attachShader(prog, fs);
        gl.linkProgram(prog);
        if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
          gl.deleteProgram(prog);
          prog = null;
        }
      }
    }

    if (gl && prog) {
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.useProgram(prog);
      const buf = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
      const posLoc = gl.getAttribLocation(prog, "a_pos");
      gl.enableVertexAttribArray(posLoc);
      gl.vertexAttribPointer(posLoc, 2, gl.FLOAT, false, 0, 0);

      const uTime = gl.getUniformLocation(prog, "u_time");
      const uEnergy = gl.getUniformLocation(prog, "u_energy");
      const uBass = gl.getUniformLocation(prog, "u_bass");
      const uMid = gl.getUniformLocation(prog, "u_mid");
      const uHigh = gl.getUniformLocation(prog, "u_high");
      const uPrimary = gl.getUniformLocation(prog, "u_primary");
      const uSecondary = gl.getUniformLocation(prog, "u_secondary");
      const uAccent = gl.getUniformLocation(prog, "u_accent");
      const uChipMode = gl.getUniformLocation(prog, "u_chipMode");

      gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);

      const renderGl = (now) => {
        rafId = requestAnimationFrame(renderGl);
        if (document.hidden) return;
        if (now - lastDraw < frameIntervalMs) return;
        lastDraw = now;

        const pal = getPalette(chipRef.current, stateRef.current);
        t += 0.017 * pal.speed;

        const freq = activeLivePlayerRef?.getFrequencyData?.() || voicePlayer.getFrequencyData();
        let targetE = micRef.current || 0;
        let b = 0, m = 0, h = 0;
        if (freq && freq.length >= 24) {
          for (let i = 0; i < 6; i++) b += freq[i];
          for (let i = 6; i < 16; i++) m += freq[i];
          for (let i = 16; i < 24; i++) h += freq[i];
          b /= 6 * 255;
          m /= 10 * 255;
          h /= 8 * 255;
          targetE = Math.max(targetE, b * 0.5 + m * 0.35 + h * 0.15);
        } else if (stateRef.current === "speaking") {
          targetE = 0.45 + 0.32 * Math.abs(Math.sin(t * 4.6)) * Math.abs(Math.cos(t * 2.2));
          b = targetE * 0.9;
          m = targetE * 0.7;
          h = targetE * 0.5;
        } else if (stateRef.current === "thinking" || stateRef.current === "executing") {
          targetE = 0.36 + 0.2 * Math.sin(t * 4.0);
          m = targetE;
        } else {
          targetE = 0.1 + 0.045 * Math.sin(t * 1.4);
        }

        smoothEnergy += (targetE - smoothEnergy) * 0.18;
        smoothBass += (b - smoothBass) * 0.22;
        smoothMid += (m - smoothMid) * 0.2;
        smoothHigh += (h - smoothHigh) * 0.2;

        const pRgb = hexToRgb01(pal.primary);
        const sRgb = hexToRgb01(pal.secondary);
        const aRgb = hexToRgb01(pal.accent);

        gl.clearColor(0, 0, 0, 0);
        gl.clear(gl.COLOR_BUFFER_BIT);
        gl.uniform1f(uTime, t);
        gl.uniform1f(uEnergy, smoothEnergy);
        gl.uniform1f(uBass, smoothBass);
        gl.uniform1f(uMid, smoothMid);
        gl.uniform1f(uHigh, smoothHigh);
        gl.uniform3f(uPrimary, pRgb[0], pRgb[1], pRgb[2]);
        gl.uniform3f(uSecondary, sRgb[0], sRgb[1], sRgb[2]);
        gl.uniform3f(uAccent, aRgb[0], aRgb[1], aRgb[2]);
        gl.uniform1f(uChipMode, pal.chipMode);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      };
      rafId = requestAnimationFrame(renderGl);
      return () => {
        cancelAnimationFrame(rafId);
        canvas.removeEventListener("webglcontextlost", onContextLost);
        try {
          gl.deleteBuffer(buf);
          gl.deleteProgram(prog);
        } catch {}
      };
    }

    // Ultra-light zero-shadowBlur 2D fallback (never drops FPS on legacy devices)
    const ctx = canvas.getContext("2d", { alpha: true });
    if (!ctx) return;
    ctx.scale(dpr, dpr);
    const render2d = (now) => {
      rafId = requestAnimationFrame(render2d);
      if (document.hidden || now - lastDraw < 20) return;
      lastDraw = now;
      const pal = getPalette(chipRef.current, stateRef.current);
      t += 0.02 * pal.speed;
      const cx = size / 2;
      const cy = size / 2;
      const targetE = stateRef.current === "speaking" ? 0.55 + 0.25 * Math.sin(t * 5) : micRef.current || 0.14;
      smoothEnergy += (targetE - smoothEnergy) * 0.18;

      ctx.clearRect(0, 0, size, size);
      ctx.globalCompositeOperation = "lighter";
      const g = ctx.createRadialGradient(cx, cy, size * 0.02, cx, cy, size * 0.48);
      g.addColorStop(0, pal.accent);
      g.addColorStop(0.28, pal.primary);
      g.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, size, size);

      ctx.strokeStyle = pal.primary;
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      const baseR = size * (0.28 + smoothEnergy * 0.06);
      for (let i = 0; i <= 72; i++) {
        const a = (i / 72) * Math.PI * 2;
        const r = baseR + Math.sin(a * 7 + t * 2.5) * (6 + smoothEnergy * 14);
        const x = cx + Math.cos(a) * r;
        const y = cy + Math.sin(a) * r;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.closePath();
      ctx.stroke();
      ctx.globalCompositeOperation = "source-over";
    };
    rafId = requestAnimationFrame(render2d);
    return () => cancelAnimationFrame(rafId);
  }, [size]);

  return (
    <div
      onClick={onClick}
      style={{
        width: size,
        height: size,
        position: "relative",
        cursor: onClick ? "pointer" : "default",
        userSelect: "none",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        willChange: "transform",
      }}
      title="Konuşmak için dokun"
    >
      <canvas ref={canvasRef} style={{ width: size, height: size, display: "block" }} />
    </div>
  );
}
