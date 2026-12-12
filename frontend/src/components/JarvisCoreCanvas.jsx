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
uniform float u_chipMode; // 0=VECTOR (Quantum Lattice), 1=NOVA (Liquid Solar Corona), 2=VOID (Singularity Lightning)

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
    p = rot * p * 2.08;
    a *= 0.5;
  }
  return v;
}

float hexDist(vec2 p) {
  p = abs(p);
  return max(dot(p, normalize(vec2(1.0, 1.73205))), p.x);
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

  vec3 col = vec3(0.0);
  float alphaAcc = 0.0;

  if (u_chipMode < 0.5) {
    // ===== V.E.C.T.O.R. — QUANTUM PRISM GYRO REACTOR =====
    float c1 = cos(t * 0.55), s1 = sin(t * 0.55);
    vec2 ruv = mat2(c1, -s1, s1, c1) * uv;
    float hd = hexDist(ruv * (1.75 - en * 0.25));
    float hexRing = exp(-abs(hd - (0.56 + u_bass * 0.08)) * 34.0);
    float hexInner = exp(-abs(hd - (0.31 + u_mid * 0.06)) * 42.0);

    // Dual counter-rotating orbital ellipses (3D gyroscopic feel)
    vec2 g1 = mat2(cos(t * 0.9), -sin(t * 0.9), sin(t * 0.9), cos(t * 0.9)) * uv;
    float gyro1 = exp(-abs(length(vec2(g1.x * 1.42, g1.y * 0.88)) - (0.64 + en * 0.05)) * 52.0);
    vec2 g2 = mat2(cos(-t * 1.15), -sin(-t * 1.15), sin(-t * 1.15), cos(-t * 1.15)) * uv;
    float gyro2 = exp(-abs(length(vec2(g2.x * 0.88, g2.y * 1.42)) - (0.64 + u_high * 0.06)) * 52.0);

    // Precision orbital sweep + micro-ticks
    float sweep = smoothstep(0.65, 1.0, cos(a - t * 2.4)) * exp(-abs(r - 0.83) * 65.0);
    float ticks = step(0.84, sin(a * 48.0 + t * 0.8)) * smoothstep(0.90, 0.86, r) * smoothstep(0.78, 0.82, r);
    float core = exp(-pow(r / (0.19 + en * 0.10), 2.1));
    float spark = exp(-pow(r / (0.065 + en * 0.03), 2.5));
    float n = fbm(uv * 3.8 + vec2(t * 0.5, -t * 0.4));
    float aura = exp(-r * 2.5) * (0.42 + en * 0.55) * (0.7 + 0.5 * n);

    col += u_secondary * aura * 1.1;
    col += u_primary * (core * 0.95 + hexRing * 1.15 + gyro1 * 0.95 + ticks * 0.6);
    col += u_accent * (spark * 1.55 + hexInner * 0.9 + gyro2 * 0.95 + sweep * 1.25);
    alphaAcc = aura + core + hexRing + hexInner + gyro1 + gyro2 + sweep + ticks;
  } else if (u_chipMode < 1.5) {
    // ===== N.O.V.A. — LIQUID SOLAR CORONA & GOLDEN RIBBONS =====
    float n1 = fbm(uv * 2.8 + vec2(cos(t * 0.65), sin(t * 0.55)) * 1.5);
    float n2 = fbm(uv * 5.2 - vec2(sin(t * 0.95), cos(t * 0.8)) * 1.9);
    float liquid = n1 * 0.65 + n2 * 0.35;

    float wave1 = sin(a * 5.0 + t * 2.1 + liquid * 3.2) * (0.045 + en * 0.075 + u_bass * 0.05);
    float wave2 = cos(a * 8.0 - t * 2.7 + liquid * 2.4) * (0.028 + u_mid * 0.05);
    float corona = exp(-abs(r - (0.50 + wave1)) * (26.0 - en * 7.0));
    float ribbon = exp(-abs(r - (0.68 + wave2)) * 44.0) * (0.65 + u_high * 0.45);
    float rays = pow(max(0.0, sin(a * 12.0 + t * 1.3) * 0.5 + 0.5), 4.0) * exp(-r * 2.4) * (0.35 + en * 0.65);

    float sunCore = exp(-pow(r / (0.24 + en * 0.09), 1.9));
    float sunHot = exp(-pow(r / (0.09 + en * 0.03), 2.3));
    float aura = exp(-r * 2.2) * (0.5 + en * 0.52) * (0.75 + 0.45 * liquid);

    col += u_secondary * (aura + rays * 0.7);
    col += u_primary * (sunCore * 1.05 + corona * 1.25 + rays * 0.85);
    col += u_accent * (sunHot * 1.5 + ribbon * 1.1);
    alphaAcc = aura + sunCore + corona + ribbon + rays;
  } else {
    // ===== V.O.I.D. — SINGULARITY BLACK HOLE & CRIMSON LIGHTNING =====
    float n1 = fbm(uv * 5.8 + vec2(t * 1.2, -t * 0.9));
    float n2 = fbm(uv * 9.5 - vec2(t * 1.7, t * 1.3));
    float bolt = abs(sin(a * 7.0 + t * 4.2 + n1 * 5.5));
    float lightning = pow(1.0 - smoothstep(0.0, 0.22, bolt), 3.0) * smoothstep(0.20, 0.35, r) * smoothstep(0.92, 0.42, r) * (0.55 + en * 1.2);

    // Event horizon dark void center + blazing crimson accretion ring
    float horizonR = 0.23 + u_bass * 0.05;
    float eventHorizon = smoothstep(horizonR - 0.02, horizonR + 0.04, r);
    float accretion = exp(-abs(r - (horizonR + 0.06 + (n1 - 0.5) * 0.07)) * 28.0);
    float jaggedR = 0.58 + sin(a * 11.0 - t * 3.4) * (0.03 + en * 0.06) + (n2 - 0.5) * 0.08;
    float jaggedRing = exp(-abs(r - jaggedR) * 38.0);
    float shockR = fract(t * 0.52) * 0.94;
    float shock = exp(-abs(r - shockR) * 32.0) * (1.0 - shockR) * (0.45 + en * 0.9);
    float aura = exp(-r * 2.4) * (0.45 + en * 0.55) * (0.7 + 0.5 * n1);

    col += u_secondary * aura;
    col += u_primary * (accretion * 1.35 + jaggedRing * 1.15 + shock * 1.1);
    col += u_accent * (lightning * 1.4 + accretion * 0.45);
    col *= mix(0.08, 1.0, eventHorizon);
    alphaAcc = aura + accretion + jaggedRing + lightning + shock;
  }

  // Orbital holographic particle sparks (all 3 chips, react to voice energy!)
  float sparks = 0.0;
  for (int i = 0; i < 6; i++) {
    float fi = float(i);
    float ang = t * (0.75 + fi * 0.19) + fi * 1.0472;
    float orbR = 0.42 + 0.07 * sin(t * 1.3 + fi * 2.1) + fi * 0.065;
    vec2 p = vec2(cos(ang), sin(ang)) * orbR;
    sparks += exp(-length(uv - p) * (38.0 - en * 10.0));
  }
  col += u_accent * sparks * (0.7 + en * 0.85);
  alphaAcc += sparks * 0.7;

  float edgeFade = smoothstep(1.0, 0.86, r);
  float alpha = clamp(alphaAcc * edgeFade, 0.0, 1.0);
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
  const speedBoost = state === "speaking" ? 1.95 : state === "thinking" || state === "executing" ? 2.45 : state === "listening" ? 1.32 : 0.88;
  if (isUltron) {
    return {
      primary: "#ff1a3c",
      secondary: "#8c0622",
      accent: "#ff66c4",
      chipMode: 2.0,
      speed: speedBoost * 1.2,
    };
  }
  if (isFriday) {
    return {
      primary: "#ffaa22",
      secondary: "#c2410c",
      accent: "#fff0b3",
      chipMode: 1.0,
      speed: speedBoost,
    };
  }
  return {
    primary: "#00f0ff",
    secondary: "#1d4ed8",
    accent: "#b8f9ff",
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
