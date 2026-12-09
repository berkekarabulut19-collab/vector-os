// language: JavaScript, file: frontend/src/soundFx.js, target: React 18 WebAudio
// 100% Original Zero-Asset Cinematic Stark Lab Atmosphere & SFX Engine
// Per-chip continuous ambient hum (auto-ducks while speaking) + boot / think / done / hover / chip-insert / error SFX

let _fxCtx = null;
let _ambientState = null;
let _ambientLevel = (() => {
  try {
    const v = Number(localStorage.getItem("jarvis_ambient_vol"));
    return Number.isFinite(v) && v >= 0 && v <= 1 ? v : 0.45;
  } catch {
    return 0.45;
  }
})();
let _sfxLevel = (() => {
  try {
    const v = Number(localStorage.getItem("jarvis_sfx_vol"));
    return Number.isFinite(v) && v >= 0 && v <= 1 ? v : 0.7;
  } catch {
    return 0.7;
  }
})();
let _ambientEnabled = (() => {
  try {
    return localStorage.getItem("jarvis_ambient") !== "0";
  } catch {
    return true;
  }
})();

export function getAmbientVolume() { return _ambientLevel; }
export function getSfxVolume() { return _sfxLevel; }
export function setAmbientVolume(v) {
  _ambientLevel = Math.max(0, Math.min(1, Number(v)));
  try { localStorage.setItem("jarvis_ambient_vol", String(_ambientLevel)); } catch {}
  if (_ambientState) {
    try {
      const { master, ctx } = _ambientState;
      master.gain.setTargetAtTime(0.055 * _ambientLevel, ctx.currentTime, 0.08);
    } catch {}
  }
}
export function setSfxVolume(v) {
  _sfxLevel = Math.max(0, Math.min(1, Number(v)));
  try { localStorage.setItem("jarvis_sfx_vol", String(_sfxLevel)); } catch {}
}

function getFxCtx() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return null;
    if (!_fxCtx || _fxCtx.state === "closed") _fxCtx = new AudioCtx();
    if (_fxCtx.state === "suspended") _fxCtx.resume().catch(() => {});
    return _fxCtx;
  } catch {
    return null;
  }
}

export function isAmbientEnabled() {
  return _ambientEnabled;
}

export function setAmbientEnabled(enabled) {
  _ambientEnabled = Boolean(enabled);
  try {
    localStorage.setItem("jarvis_ambient", _ambientEnabled ? "1" : "0");
  } catch {}
  if (!_ambientEnabled) stopAmbient();
}

export function stopAmbient() {
  if (!_ambientState) return;
  try {
    const { master, ctx, oscs, lfo } = _ambientState;
    const now = ctx.currentTime;
    master.gain.cancelScheduledValues(now);
    master.gain.setTargetAtTime(0.0001, now, 0.12);
    setTimeout(() => {
      try {
        oscs.forEach((o) => o.stop());
        lfo?.stop();
        master.disconnect();
      } catch {}
    }, 450);
  } catch {}
  _ambientState = null;
}

export function startAmbient(chip = "jarvis") {
  if (!_ambientEnabled) return;
  const ch = String(chip || "jarvis").toLowerCase();
  if (_ambientState && _ambientState.chip === ch) return;
  stopAmbient();

  const ctx = getFxCtx();
  if (!ctx) return;

  const master = ctx.createGain();
  master.gain.setValueAtTime(0.0001, ctx.currentTime);
  master.gain.linearRampToValueAtTime(0.055 * _ambientLevel, ctx.currentTime + 1.2);

  const lp = ctx.createBiquadFilter();
  lp.type = "lowpass";
  lp.frequency.value = ch === "ultron" ? 190 : ch === "friday" ? 360 : 280;
  lp.Q.value = 1.4;

  // Gentle breathing LFO on filter cutoff so the Stark Lab hum feels alive
  const lfo = ctx.createOscillator();
  const lfoGain = ctx.createGain();
  lfo.frequency.value = ch === "ultron" ? 0.22 : ch === "friday" ? 0.35 : 0.18;
  lfoGain.gain.value = ch === "ultron" ? 35 : 55;
  lfo.connect(lfoGain);
  lfoGain.connect(lp.frequency);
  lfo.start();

  const freqs =
    ch === "ultron"
      ? [41.2, 82.4, 83.1]       // Dark ominous sub-drone with subtle beating
      : ch === "friday"
      ? [65.4, 130.8, 196.0]     // Bright tactical command bridge hum
      : [55.0, 110.0, 165.0];    // Warm crystalline Stark Lab reactor hum

  const oscs = freqs.map((f, idx) => {
    const osc = ctx.createOscillator();
    osc.type = ch === "ultron" && idx === 2 ? "triangle" : "sine";
    osc.frequency.value = f;
    const g = ctx.createGain();
    g.gain.value = idx === 0 ? 0.55 : idx === 1 ? 0.3 : 0.15;
    osc.connect(g);
    g.connect(lp);
    osc.start();
    return osc;
  });

  lp.connect(master);
  master.connect(ctx.destination);
  _ambientState = { chip: ch, ctx, master, oscs, lfo };
}

export function duckAmbient(speaking) {
  if (!_ambientState) return;
  try {
    const { master, ctx } = _ambientState;
    const now = ctx.currentTime;
    const base = 0.055 * _ambientLevel;
    master.gain.cancelScheduledValues(now);
    master.gain.setTargetAtTime(speaking ? base * 0.25 : base, now, 0.15);
  } catch {}
}

export function playBoot(chip = "jarvis") {
  const ctx = getFxCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  const ch = String(chip || "jarvis").toLowerCase();
  const notes =
    ch === "ultron"
      ? [110, 130.8, 98]
      : ch === "friday"
      ? [392, 523.3, 659.3]
      : [261.6, 392.0, 523.3];

  notes.forEach((f, i) => {
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = ch === "ultron" ? "triangle" : "sine";
    const t = now + i * 0.07;
    osc.frequency.setValueAtTime(f * 0.96, t);
    osc.frequency.exponentialRampToValueAtTime(f, t + 0.16);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(0.055, t + 0.03);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.52);
    osc.connect(g);
    g.connect(ctx.destination);
    osc.start(t);
    osc.stop(t + 0.55);
  });
}

export function playHover() {
  const ctx = getFxCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  const osc = ctx.createOscillator();
  const g = ctx.createGain();
  osc.type = "sine";
  osc.frequency.setValueAtTime(920, now);
  osc.frequency.exponentialRampToValueAtTime(1240, now + 0.035);
  g.gain.setValueAtTime(0.0001, now);
  g.gain.linearRampToValueAtTime(0.022, now + 0.008);
  g.gain.exponentialRampToValueAtTime(0.0001, now + 0.045);
  osc.connect(g);
  g.connect(ctx.destination);
  osc.start(now);
  osc.stop(now + 0.05);
}

export function playThinkPulse(chip = "jarvis") {
  const ctx = getFxCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  const ch = String(chip || "jarvis").toLowerCase();
  const osc = ctx.createOscillator();
  const g = ctx.createGain();
  osc.type = "sine";
  const base = ch === "ultron" ? 185 : ch === "friday" ? 540 : 420;
  osc.frequency.setValueAtTime(base, now);
  osc.frequency.exponentialRampToValueAtTime(base * 1.28, now + 0.12);
  g.gain.setValueAtTime(0.0001, now);
  g.gain.linearRampToValueAtTime(0.032, now + 0.02);
  g.gain.exponentialRampToValueAtTime(0.0001, now + 0.18);
  osc.connect(g);
  g.connect(ctx.destination);
  osc.start(now);
  osc.stop(now + 0.2);
}

export function playErrorFx() {
  const ctx = getFxCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  [220, 165].forEach((f, i) => {
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = "triangle";
    const t = now + i * 0.09;
    osc.frequency.setValueAtTime(f, t);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(0.05, t + 0.015);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.12);
    osc.connect(g);
    g.connect(ctx.destination);
    osc.start(t);
    osc.stop(t + 0.13);
  });
}

export function playChipOpen() {
  const ctx = getFxCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = "sine";
  osc.frequency.setValueAtTime(340, now);
  osc.frequency.exponentialRampToValueAtTime(880, now + 0.14);
  gain.gain.setValueAtTime(0.0001, now);
  gain.gain.linearRampToValueAtTime(0.065, now + 0.02);
  gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.18);
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(now);
  osc.stop(now + 0.19);
}

export function playChipInsert(chip = "jarvis") {
  const ctx = getFxCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  const ch = String(chip || "jarvis").toLowerCase();

  // 1. Crisp mechanical latch click
  const clickOsc = ctx.createOscillator();
  const clickGain = ctx.createGain();
  clickOsc.type = "triangle";
  clickOsc.frequency.setValueAtTime(ch === "ultron" ? 150 : 260, now);
  clickOsc.frequency.exponentialRampToValueAtTime(60, now + 0.045);
  clickGain.gain.setValueAtTime(0.14, now);
  clickGain.gain.exponentialRampToValueAtTime(0.0001, now + 0.055);
  clickOsc.connect(clickGain);
  clickGain.connect(ctx.destination);
  clickOsc.start(now);
  clickOsc.stop(now + 0.06);

  // 2. Neural Core power-up chord tailored per chip
  const freqs =
    ch === "ultron"
      ? [98, 146.8, 196]
      : ch === "friday"
      ? [440, 554.4, 659.3]
      : [329.6, 493.9, 659.3];

  freqs.forEach((f, idx) => {
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = ch === "ultron" ? "sawtooth" : "sine";
    const start = now + 0.055 + idx * 0.045;
    osc.frequency.setValueAtTime(f * 0.92, start);
    osc.frequency.exponentialRampToValueAtTime(f, start + 0.18);

    const lp = ctx.createBiquadFilter();
    lp.type = "lowpass";
    lp.frequency.value = ch === "ultron" ? 520 : 2800;

    g.gain.setValueAtTime(0.0001, start);
    g.gain.linearRampToValueAtTime(ch === "ultron" ? 0.045 : 0.055, start + 0.03);
    g.gain.exponentialRampToValueAtTime(0.0001, start + 0.42);

    osc.connect(lp);
    lp.connect(g);
    g.connect(ctx.destination);
    osc.start(start);
    osc.stop(start + 0.45);
  });
}

export function playPanelFocus() {
  const ctx = getFxCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  const osc = ctx.createOscillator();
  const g = ctx.createGain();
  osc.type = "sine";
  osc.frequency.setValueAtTime(620, now);
  osc.frequency.exponentialRampToValueAtTime(980, now + 0.09);
  g.gain.setValueAtTime(0.0001, now);
  g.gain.linearRampToValueAtTime(0.045, now + 0.015);
  g.gain.exponentialRampToValueAtTime(0.0001, now + 0.14);
  osc.connect(g);
  g.connect(ctx.destination);
  osc.start(now);
  osc.stop(now + 0.15);
}

export function playClashGlitch() {
  const ctx = getFxCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  const vol = 0.08 * _sfxLevel;

  // Sub-bass cinematic impact (Ultron signal breach!)
  const sub = ctx.createOscillator();
  const subG = ctx.createGain();
  sub.type = "triangle";
  sub.frequency.setValueAtTime(115, now);
  sub.frequency.exponentialRampToValueAtTime(36, now + 0.34);
  subG.gain.setValueAtTime(0.0001, now);
  subG.gain.linearRampToValueAtTime(vol * 1.4, now + 0.02);
  subG.gain.exponentialRampToValueAtTime(0.0001, now + 0.38);
  sub.connect(subG);
  subG.connect(ctx.destination);
  sub.start(now);
  sub.stop(now + 0.4);

  // Rapid dual-frequency cyber intrusion stingers (crimson vs cyan)
  [780, 290, 1140, 220].forEach((freq, i) => {
    const t = now + i * 0.055;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = i % 2 === 1 ? "sawtooth" : "sine";
    osc.frequency.setValueAtTime(freq, t);
    osc.frequency.exponentialRampToValueAtTime(freq * (i % 2 === 1 ? 0.65 : 1.35), t + 0.05);
    const lp = ctx.createBiquadFilter();
    lp.type = "lowpass";
    lp.frequency.value = 1800;
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(vol * 0.65, t + 0.008);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.055);
    osc.connect(lp);
    lp.connect(g);
    g.connect(ctx.destination);
    osc.start(t);
    osc.stop(t + 0.06);
  });
}

// Cinema-Grade Per-Chip Swap Foley (Iron Man Arc Lock / N.O.V.A. Solar Chime / V.O.I.D. Titanium Slam)
export function playChipSwapCinema(chip = "jarvis") {
  const ctx = getFxCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  const ch = String(chip || "jarvis").toLowerCase();
  const vol = 0.085 * _sfxLevel;

  if (ch === "ultron") {
    // Heavy titanium bass slam + dark sawtooth growl
    const sub = ctx.createOscillator();
    const g = ctx.createGain();
    sub.type = "triangle";
    sub.frequency.setValueAtTime(140, now);
    sub.frequency.exponentialRampToValueAtTime(34, now + 0.36);
    g.gain.setValueAtTime(0.0001, now);
    g.gain.linearRampToValueAtTime(vol * 1.5, now + 0.015);
    g.gain.exponentialRampToValueAtTime(0.0001, now + 0.42);
    sub.connect(g);
    g.connect(ctx.destination);
    sub.start(now);
    sub.stop(now + 0.44);

    [195, 146.8].forEach((f, i) => {
      const o = ctx.createOscillator();
      const lp = ctx.createBiquadFilter();
      const og = ctx.createGain();
      o.type = "sawtooth";
      lp.type = "lowpass";
      lp.frequency.value = 950;
      const t = now + i * 0.07;
      o.frequency.setValueAtTime(f, t);
      o.frequency.exponentialRampToValueAtTime(f * 0.78, t + 0.16);
      og.gain.setValueAtTime(0.0001, t);
      og.gain.linearRampToValueAtTime(vol * 0.6, t + 0.012);
      og.gain.exponentialRampToValueAtTime(0.0001, t + 0.18);
      o.connect(lp);
      lp.connect(og);
      og.connect(ctx.destination);
      o.start(t);
      o.stop(t + 0.2);
    });
    return;
  }

  const chord = ch === "friday" ? [440, 554.4, 659.3, 880] : [329.6, 493.9, 659.3, 987.8];
  chord.forEach((f, i) => {
    const o = ctx.createOscillator();
    const g = ctx.createGain();
    o.type = "sine";
    const t = now + i * 0.045;
    o.frequency.setValueAtTime(f * 0.98, t);
    o.frequency.exponentialRampToValueAtTime(f, t + 0.09);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(vol * 0.55, t + 0.015);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.34);
    o.connect(g);
    g.connect(ctx.destination);
    o.start(t);
    o.stop(t + 0.36);
  });
}

export function playMicEngage(chip = "jarvis") {
  const ctx = getFxCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  const ch = String(chip || "jarvis").toLowerCase();
  const vol = 0.065 * _sfxLevel;
  const pair = ch === "ultron" ? [240, 380] : ch === "friday" ? [520, 780] : [440, 680];
  pair.forEach((f, i) => {
    const o = ctx.createOscillator();
    const g = ctx.createGain();
    o.type = "sine";
    const t = now + i * 0.055;
    o.frequency.setValueAtTime(f, t);
    o.frequency.exponentialRampToValueAtTime(f * 1.18, t + 0.08);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(vol, t + 0.01);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.11);
    o.connect(g);
    g.connect(ctx.destination);
    o.start(t);
    o.stop(t + 0.12);
  });
}

export function playMicDisengage() {
  const ctx = getFxCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  const o = ctx.createOscillator();
  const g = ctx.createGain();
  o.type = "sine";
  o.frequency.setValueAtTime(520, now);
  o.frequency.exponentialRampToValueAtTime(280, now + 0.09);
  g.gain.setValueAtTime(0.0001, now);
  g.gain.linearRampToValueAtTime(0.05 * _sfxLevel, now + 0.01);
  g.gain.exponentialRampToValueAtTime(0.0001, now + 0.1);
  o.connect(g);
  g.connect(ctx.destination);
  o.start(now);
  o.stop(now + 0.11);
}

export function playToolSuccessPing() {
  const ctx = getFxCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  [880, 1318.5].forEach((f, i) => {
    const o = ctx.createOscillator();
    const g = ctx.createGain();
    o.type = "sine";
    const t = now + i * 0.045;
    o.frequency.setValueAtTime(f, t);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(0.04 * _sfxLevel, t + 0.008);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.12);
    o.connect(g);
    g.connect(ctx.destination);
    o.start(t);
    o.stop(t + 0.13);
  });
}
