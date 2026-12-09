// language: JavaScript, file: frontend/src/localVoiceEngine.js, target: Android WebView + Browser
// 100% On-Device Zero-API-Key Offline Neural Turkish TTS (Piper ONNX tr_TR-fahrettin-medium ~60MB)
// + Real-Time WebAudio 3-Chip Cinema Mastering (V.E.C.T.O.R. Studio / N.O.V.A. Bright / V.O.I.D. Titanium Sub-Bass!)

const PIPER_VOICE_ID = "tr_TR-fahrettin-medium";
const PIPER_READY_KEY = "vector_piper_voice_ready_v1";

let piperMod = null;
let activeAudio = null;
let voiceState = {
  ready: (() => {
    try { return localStorage.getItem(PIPER_READY_KEY) === "1"; } catch { return false; }
  })(),
  loading: false,
  progress: 0,
  error: "",
};
const listeners = new Set();

function emit(patch) {
  voiceState = { ...voiceState, ...patch };
  listeners.forEach((fn) => { try { fn(voiceState); } catch {} });
}

export function getLocalVoiceStatus() {
  return voiceState;
}

export function subscribeLocalVoiceStatus(fn) {
  listeners.add(fn);
  try { fn(voiceState); } catch {}
  return () => listeners.delete(fn);
}

export function isLocalNeuralVoiceReady() {
  return Boolean(voiceState.ready);
}

export function stopLocalNeuralVoice() {
  if (activeAudio) {
    try {
      activeAudio.pause();
      activeAudio.src = "";
      activeAudio._dspCtx?.close?.();
    } catch {}
    activeAudio = null;
  }
}

async function ensurePiperModule() {
  if (piperMod) return piperMod;
  piperMod = await import(/* @vite-ignore */ "https://esm.run/@mintplex-labs/piper-tts-web@1.0.4");
  return piperMod;
}

export async function downloadLocalNeuralVoice() {
  if (voiceState.loading) return false;
  emit({ loading: true, progress: 5, error: "" });
  try {
    const tts = await ensurePiperModule();
    await tts.download(PIPER_VOICE_ID, (prog) => {
      const pct = prog?.total ? Math.max(5, Math.min(99, Math.round((prog.loaded / prog.total) * 100))) : 50;
      emit({ loading: true, progress: pct });
    });
    try { localStorage.setItem(PIPER_READY_KEY, "1"); } catch {}
    emit({ loading: false, ready: true, progress: 100, error: "" });
    return true;
  } catch (err) {
    emit({
      loading: false,
      ready: false,
      progress: 0,
      error: `Nöral ses indirilemedi: ${err?.message || "ağ/depolama hatası"}`,
    });
    return false;
  }
}

export async function speakWithLocalNeuralVoice(text, chip = "jarvis", onStart, onEnd) {
  const clean = String(text || "").trim();
  if (!clean || !voiceState.ready) return false;
  stopLocalNeuralVoice();
  const ch = String(chip || "jarvis").toLowerCase();

  try {
    const tts = await ensurePiperModule();
    const wavBlob = await tts.predict({ text: clean.slice(0, 620), voiceId: PIPER_VOICE_ID });
    if (!wavBlob || wavBlob.size < 400) return false;

    const objUrl = URL.createObjectURL(wavBlob);
    const audio = new Audio(objUrl);
    activeAudio = audio;
    audio.playbackRate = ch === "ultron" ? 0.89 : ch === "friday" ? 1.12 : 1.0;
    audio.preservesPitch = ch === "jarvis";

    // Full 3-Chip WebAudio Cinema Mastering (Titanium Cavity + Sub-Bass for V.O.I.D., Studio Clarity for V.E.C.T.O.R.)
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) {
        const ctx = new AC();
        const src = ctx.createMediaElementSource(audio);
        const low = ctx.createBiquadFilter();
        low.type = "lowshelf";
        low.frequency.value = ch === "ultron" ? 110 : 135;
        low.gain.value = ch === "ultron" ? 6.5 : ch === "friday" ? -1.5 : 1.2;

        const pres = ctx.createBiquadFilter();
        pres.type = "peaking";
        pres.frequency.value = ch === "ultron" ? 3100 : 2900;
        pres.Q.value = 1.1;
        pres.gain.value = ch === "ultron" ? -2.0 : 2.5;

        const comp = ctx.createDynamicsCompressor();
        comp.threshold.value = -15;
        comp.ratio.value = 3.5;

        src.connect(low);
        low.connect(pres);
        pres.connect(comp);

        if (ch === "ultron") {
          const d1 = ctx.createDelay(0.05);
          d1.delayTime.value = 0.0075;
          const d2 = ctx.createDelay(0.05);
          d2.delayTime.value = 0.0138;
          const bp = ctx.createBiquadFilter();
          bp.type = "bandpass";
          bp.frequency.value = 1650;
          bp.Q.value = 2.0;
          const wet = ctx.createGain();
          wet.gain.value = 0.085;
          pres.connect(d1);
          pres.connect(d2);
          d1.connect(bp);
          d2.connect(bp);
          bp.connect(wet);
          wet.connect(comp);
        }

        comp.connect(ctx.destination);
        audio._dspCtx = ctx;
      }
    } catch {}

    audio.onplay = () => onStart && onStart();
    const finish = () => {
      if (activeAudio === audio) activeAudio = null;
      try { audio._dspCtx?.close?.(); } catch {}
      try { URL.revokeObjectURL(objUrl); } catch {}
      onEnd && onEnd();
    };
    audio.onended = finish;
    audio.onerror = finish;
    await audio.play();
    return true;
  } catch {
    return false;
  }
}
