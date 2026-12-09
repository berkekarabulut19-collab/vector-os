// language: JavaScript, file: frontend/src/useGeminiLive.js, target: React 18 + WebView2 + Android APK v4.0
// Zero-Glitch AudioWorklet Real-Time Thread PCM Player (Desktop/HTTPS) + Native Android AudioRecord/AudioTrack Bridge (APK LAN HTTP!)
import { useCallback, useEffect, useRef, useState } from "react";
import {
  addMobileMemory,
  buildMobileChipPersona,
  executeClientAction,
  fetchStandaloneEarthquakes,
  fetchStandaloneFinance,
  fetchStandaloneHoloRoute,
  fetchStandaloneNews,
  fetchStandaloneWeather,
  fetchStandaloneWebSearch,
  getStoredToken,
  getWsBase,
  isNativeAndroid,
  runStandaloneMobileClash,
  voicePlayer,
} from "./api.js";

const DIRECT_MOBILE_LIVE_TOOLS = [
  {
    functionDeclarations: [
      {
        name: "get_finance",
        description: "Anlık canlı Dolar (USD), Euro (EUR), Sterlin (GBP), Gram Altın, Bitcoin (BTC) ve Ethereum (ETH) fiyatlarını getirir.",
        parameters: {
          type: "OBJECT",
          properties: {
            asset: { type: "STRING", description: "USD | EUR | GBP | GOLD | BTC | ETH | ALL" },
          },
          required: ["asset"],
        },
      },
      {
        name: "get_weather",
        description: "Belirtilen şehrin anlık canlı hava durumunu, sıcaklığını, nemini ve rüzgarını getirir.",
        parameters: {
          type: "OBJECT",
          properties: {
            city: { type: "STRING", description: "Şehir adı (ör: Istanbul, Ankara, Izmir)" },
          },
          required: ["city"],
        },
      },
      {
        name: "get_directions",
        description: "Canlı GPS veya başlangıç noktasından hedefe yol tarifi, mesafe (km), trafik süresi hesaplar ve ekranda hologram harita rotasını açar.",
        parameters: {
          type: "OBJECT",
          properties: {
            destination: { type: "STRING", description: "Hedef yer veya adres (ör: Kadıköy, Taksim, Ankara)" },
            origin: { type: "STRING", description: "Başlangıç yeri (boş bırakılırsa telefonun canlı GPS konumu kullanılır)" },
          },
          required: ["destination"],
        },
      },
      {
        name: "web_search",
        description: "Her türlü güncel olay, maç skoru, ürün fiyatı, kişi, teknoloji, tarih veya bilgi sorusunda 5 canlı kaynaktan (Wiki TR/EN, Google News, DuckDuckGo, Reddit) derin internet taraması yapar. Güncel veya emin olmadığın HER soruda MUTLAKA çağır.",
        parameters: {
          type: "OBJECT",
          properties: {
            query: { type: "STRING", description: "Arama sorgusu" },
          },
          required: ["query"],
        },
      },
      {
        name: "phone_action",
        description: "Telefonun donanım ve uygulamalarını kontrol eder: el feneri, uygulama açma, SMS (ekran açmadan sessiz arka plan — varsayılan 'mesaj at'), WhatsApp (sadece kullanıcı özellikle WhatsApp derse), arama, ses düzeyi, zil modu, alarm, sayaç, Google Maps navigasyon veya pil durumu.",
        parameters: {
          type: "OBJECT",
          properties: {
            action: {
              type: "STRING",
              description: "flashlight_on | flashlight_off | open_app | sms | whatsapp | call | volume | ringer | alarm | timer | navigation | play_music | battery",
            },
            target: { type: "STRING", description: "Kişi adı, telefon no, uygulama adı veya hedef adres" },
            value: { type: "STRING", description: "Mesaj metni, ses yüzdesi (0-100), zil modu (normal/vibrate/silent), alarm saati (HH:MM) veya saniye" },
          },
          required: ["action"],
        },
      },
      {
        name: "switch_chip",
        description: "Aktif yapay zekâ çekirdeğini değiştirir: jarvis (V.E.C.T.O.R.), friday (N.O.V.A.), ultron (V.O.I.D.).",
        parameters: {
          type: "OBJECT",
          properties: {
            chip: { type: "STRING", description: "jarvis | friday | ultron" },
          },
          required: ["chip"],
        },
      },
      {
        name: "start_chip_clash",
        description: "V.E.C.T.O.R. ile V.O.I.D. arasında canlı kapışma başlatır.",
        parameters: {
          type: "OBJECT",
          properties: {
            topic: { type: "STRING", description: "Kapışma konusu" },
          },
        },
      },
      {
        name: "get_datetime",
        description: "Şu anki kesin yerel tarih, gün ve saati döndürür.",
      },
      {
        name: "get_earthquakes",
        description: "Türkiye'deki son canlı depremleri (Kandilli/AFAD) büyüklük ve yer bilgisiyle getirir.",
      },
      {
        name: "get_news",
        description: "Türkiye'den canlı son dakika haber başlıklarını getirir (isteğe bağlı konu: spor, ekonomi, teknoloji).",
        parameters: {
          type: "OBJECT",
          properties: {
            topic: { type: "STRING", description: "Konu (boş bırakılırsa genel gündem)" },
          },
        },
      },
      {
        name: "save_memory",
        description: "Kullanıcının adını, şehrini, tercihlerini veya 'aklımda tut / unutma' dediği bilgileri kalıcı telefon hafızasına kaydeder.",
        parameters: {
          type: "OBJECT",
          properties: {
            fact: { type: "STRING", description: "Hatırlanacak bilgi" },
          },
          required: ["fact"],
        },
      },
    ],
  },
];
import { duckAmbient, playBoot, playErrorFx, startAmbient, stopAmbient } from "./soundFx.js";

function float32ToBase64Pcm16(float32, inputRate, targetRate = 16000) {
  const ratio = inputRate / targetRate;
  const newLen = Math.max(1, Math.floor(float32.length / ratio));
  const pcm = new Int16Array(newLen);
  for (let i = 0; i < newLen; i++) {
    const start = Math.floor(i * ratio);
    const end = Math.min(float32.length, Math.max(start + 1, Math.floor((i + 1) * ratio)));
    let acc = 0;
    for (let j = start; j < end; j++) acc += float32[j];
    const s = Math.max(-1, Math.min(1, acc / (end - start)));
    pcm[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  const bytes = new Uint8Array(pcm.buffer);
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin);
}

function base64Pcm16ToFloat32(b64) {
  const bin = atob(b64);
  const byteLen = bin.length & ~1;
  const bytes = new Uint8Array(byteLen);
  for (let i = 0; i < byteLen; i++) bytes[i] = bin.charCodeAt(i);
  const view = new DataView(bytes.buffer);
  const sampleCount = byteLen >> 1;
  const out = new Float32Array(sampleCount);
  for (let i = 0; i < sampleCount; i++) {
    out[i] = view.getInt16(i * 2, true) / 32768.0;
  }
  return out;
}

const MIC_WORKLET_CODE = `
class JarvisMicWorklet extends AudioWorkletProcessor {
  constructor() {
    super();
    this.buf = new Float32Array(2048);
    this.idx = 0;
  }
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (!ch) return true;
    for (let i = 0; i < ch.length; i++) {
      this.buf[this.idx++] = ch[i];
      if (this.idx >= this.buf.length) {
        const copy = new Float32Array(this.buf);
        this.port.postMessage(copy, [copy.buffer]);
        this.idx = 0;
      }
    }
    return true;
  }
}
registerProcessor('jarvis-mic-worklet', JarvisMicWorklet);
`;

// Dedicated AudioWorklet processor running on real-time audio thread (immune to 60fps Canvas/React jank!)
// 100% Pure, Unwarped 24kHz Gemini Native Audio (exact unlualp.com JARVIS V4 crystal quality — zero artificial pitch/echo warping!)
const WORKLET_CODE = `
class JarvisPcmWorklet extends AudioWorkletProcessor {
  constructor(options) {
    super();
    this.srcRate = (options.processorOptions && options.processorOptions.srcRate) || 24000;
    this.step = this.srcRate / sampleRate;
    this.cap = this.srcRate * 36;
    this.ring = new Float32Array(this.cap);
    this.w = 0;
    this.r = 0;
    this.avail = 0;
    this.started = false;
    this.prebuf = Math.floor(this.srcRate * 0.065);
    this.last = 0;
    this.speaking = false;

    this.port.onmessage = (e) => {
      const msg = e.data;
      if (msg && msg.type === 'clear') {
        this.w = 0;
        this.r = 0;
        this.avail = 0;
        this.started = false;
        this.last = 0;
        if (this.speaking) {
          this.speaking = false;
          this.port.postMessage({ type: 'speaking', value: false });
        }
        return;
      }
      if (msg instanceof Float32Array) {
        const cap = this.cap;
        for (let i = 0; i < msg.length; i++) {
          this.ring[this.w] = msg[i];
          this.w = (this.w + 1) % cap;
          if (this.avail < cap - 4) {
            this.avail += 1;
          } else {
            this.r = (this.r + 1) % cap;
          }
        }
      }
    };
  }

  process(_inputs, outputs) {
    const out = outputs[0][0];
    if (!out) return true;

    if (!this.started) {
      if (this.avail >= this.prebuf) {
        this.started = true;
        if (!this.speaking) {
          this.speaking = true;
          this.port.postMessage({ type: 'speaking', value: true });
        }
      } else {
        out.fill(0);
        return true;
      }
    }

    const cap = this.cap;
    for (let i = 0; i < out.length; i++) {
      if (this.avail < 2) {
        this.last *= 0.92;
        out[i] = this.last;
        if (Math.abs(this.last) < 0.00015 && this.speaking) {
          this.started = false;
          this.speaking = false;
          this.port.postMessage({ type: 'speaking', value: false });
        }
        continue;
      }
      const i0 = Math.floor(this.r);
      const i1 = (i0 + 1) % cap;
      const frac = this.r - i0;
      const s = this.ring[i0] * (1 - frac) + this.ring[i1] * frac;
      out[i] = s;
      this.last = s;

      this.r += this.step;
      const adv = Math.floor(this.r) - i0;
      if (adv > 0) {
        this.avail = Math.max(0, this.avail - adv);
        if (this.r >= cap) this.r -= cap;
      }
    }
    return true;
  }
}
registerProcessor('jarvis-pcm-worklet', JarvisPcmWorklet);
`;

async function createLiveAudioPlayer(ctx) {
  const lp = ctx.createBiquadFilter();
  lp.type = "lowpass";
  lp.frequency.value = 11500;
  lp.Q.value = 0.7;

  // Cinematic per-chip acoustic shaping (clean studio EQ + subtle Ultron metallic resonance, zero distortion)
  const lowShelf = ctx.createBiquadFilter();
  lowShelf.type = "lowshelf";
  lowShelf.frequency.value = 135;
  lowShelf.gain.value = 1.8;

  const presence = ctx.createBiquadFilter();
  presence.type = "peaking";
  presence.frequency.value = 2400;
  presence.Q.value = 1.1;
  presence.gain.value = 2.2;

  const dryGain = ctx.createGain();
  dryGain.gain.value = 1.0;

  // Dual-tap metallic comb resonance + short chamber echo (Skywalker Sound Ultron + subtle Stark helmet air for Jarvis)
  const metalDelay1 = ctx.createDelay(0.1);
  metalDelay1.delayTime.value = 0.0075;
  const metalDelay2 = ctx.createDelay(0.1);
  metalDelay2.delayTime.value = 0.0138;
  const metalBand = ctx.createBiquadFilter();
  metalBand.type = "bandpass";
  metalBand.frequency.value = 1650;
  metalBand.Q.value = 2.0;
  const metalWet = ctx.createGain();
  metalWet.gain.value = 0.0;

  const hallDelay = ctx.createDelay(0.2);
  hallDelay.delayTime.value = 0.056;
  const hallFb = ctx.createGain();
  hallFb.gain.value = 0.0;
  const hallWet = ctx.createGain();
  hallWet.gain.value = 0.0;

  const master = ctx.createDynamicsCompressor();
  master.threshold.value = -13;
  master.knee.value = 16;
  master.ratio.value = 4.0;
  master.attack.value = 0.003;
  master.release.value = 0.11;

  const analyser = ctx.createAnalyser();
  analyser.fftSize = 128;

  lp.connect(lowShelf);
  lowShelf.connect(presence);
  presence.connect(dryGain);
  dryGain.connect(master);

  presence.connect(metalDelay1);
  presence.connect(metalDelay2);
  metalDelay1.connect(metalBand);
  metalDelay2.connect(metalBand);
  metalBand.connect(metalWet);
  metalWet.connect(master);

  presence.connect(hallDelay);
  hallDelay.connect(hallFb);
  hallFb.connect(hallDelay);
  hallDelay.connect(hallWet);
  hallWet.connect(master);

  master.connect(analyser);
  analyser.connect(ctx.destination);

  let workletNodeRef = null;
  const applyChipTone = (chipName = "jarvis") => {
    const ch = String(chipName || "jarvis").toLowerCase();
    const now = ctx.currentTime;
    hallFb.gain.setValueAtTime(0.0, now);
    hallWet.gain.setValueAtTime(0.0, now);
    if (ch === "ultron") {
      // James Spader dark heavy sub-chest baritone + ultra-clean 7% titanium cavity resonance
      lowShelf.frequency.setValueAtTime(105, now);
      lowShelf.gain.setValueAtTime(5.0, now);
      presence.frequency.setValueAtTime(3400, now);
      presence.gain.setValueAtTime(-2.0, now);
      metalWet.gain.setValueAtTime(0.07, now);
    } else if (ch === "friday") {
      lowShelf.frequency.setValueAtTime(130, now);
      lowShelf.gain.setValueAtTime(-1.2, now);
      presence.frequency.setValueAtTime(3200, now);
      presence.gain.setValueAtTime(1.8, now);
      metalWet.gain.setValueAtTime(0.0, now);
    } else {
      // Paul Bettany J.A.R.V.I.S. crisp refined studio clarity
      lowShelf.frequency.setValueAtTime(120, now);
      lowShelf.gain.setValueAtTime(-2.0, now);
      presence.frequency.setValueAtTime(2900, now);
      presence.gain.setValueAtTime(2.4, now);
      metalWet.gain.setValueAtTime(0.0, now);
    }
  };

  let isSpeaking = false;
  let onSpeakingChange = null;

  // Prefer true AudioWorklet on real-time audio thread (zero distortion / zero UI glitches!)
  if (ctx.audioWorklet && typeof AudioWorkletNode !== "undefined") {
    try {
      const blob = new Blob([WORKLET_CODE], { type: "application/javascript" });
      const modUrl = URL.createObjectURL(blob);
      await ctx.audioWorklet.addModule(modUrl);
      URL.revokeObjectURL(modUrl);

      const node = new AudioWorkletNode(ctx, "jarvis-pcm-worklet", {
        numberOfInputs: 0,
        numberOfOutputs: 1,
        outputChannelCount: [1],
        processorOptions: { srcRate: 24000 },
      });
      workletNodeRef = node;
      node.port.onmessage = (e) => {
        if (e.data?.type === "speaking") {
          isSpeaking = Boolean(e.data.value);
          onSpeakingChange?.(isSpeaking);
        }
      };
      node.connect(lp);

      return {
        get isSpeaking() { return isSpeaking; },
        set onSpeakingChange(fn) { onSpeakingChange = fn; },
        setChip: applyChipTone,
        push(floats) { node.port.postMessage(floats, [floats.buffer]); },
        clear() { node.port.postMessage({ type: "clear" }); },
        getFrequencyData() {
          if (!isSpeaking) return null;
          const arr = new Uint8Array(analyser.frequencyBinCount);
          analyser.getByteFrequencyData(arr);
          return arr;
        },
        destroy() {
          try {
            node.port.postMessage({ type: "clear" });
            node.disconnect();
            lp.disconnect();
            lowShelf.disconnect();
            presence.disconnect();
            dryGain.disconnect();
            metalDelay1.disconnect();
            metalDelay2.disconnect();
            metalBand.disconnect();
            metalWet.disconnect();
            hallDelay.disconnect();
            hallFb.disconnect();
            hallWet.disconnect();
            master.disconnect();
            analyser.disconnect();
          } catch {}
        },
      };
    } catch {}
  }

  // Fallback ScriptProcessor with generous 140ms cushion
  const step = 24000 / ctx.sampleRate;
  const cap = 24000 * 30;
  const ring = new Float32Array(cap);
  let w = 0, r = 0, avail = 0, started = false, last = 0;
  const prebuf = Math.floor(24000 * 0.14);
  const proc = ctx.createScriptProcessor(2048, 0, 1);
  proc.onaudioprocess = (ev) => {
    const out = ev.outputBuffer.getChannelData(0);
    if (!started) {
      if (avail >= prebuf) {
        started = true;
        isSpeaking = true;
        onSpeakingChange?.(true);
      } else {
        out.fill(0);
        return;
      }
    }
    for (let i = 0; i < out.length; i++) {
      if (avail < 2) {
        last *= 0.92;
        out[i] = last;
        if (Math.abs(last) < 0.00015 && isSpeaking) {
          started = false;
          isSpeaking = false;
          onSpeakingChange?.(false);
        }
        continue;
      }
      const i0 = Math.floor(r);
      const i1 = (i0 + 1) % cap;
      const frac = r - i0;
      const s = ring[i0] * (1 - frac) + ring[i1] * frac;
      out[i] = s;
      last = s;
      r += step;
      const adv = Math.floor(r) - i0;
      if (adv > 0) {
        avail = Math.max(0, avail - adv);
        if (r >= cap) r -= cap;
      }
    }
  };
  proc.connect(lp);
  return {
    get isSpeaking() { return isSpeaking; },
    set onSpeakingChange(fn) { onSpeakingChange = fn; },
    setChip: applyChipTone,
    push(floats) {
      for (let i = 0; i < floats.length; i++) {
        ring[w] = floats[i];
        w = (w + 1) % cap;
        if (avail < cap - 4) avail += 1;
        else r = (r + 1) % cap;
      }
    },
    clear() { w = 0; r = 0; avail = 0; started = false; last = 0; isSpeaking = false; onSpeakingChange?.(false); },
    getFrequencyData() {
      if (!isSpeaking) return null;
      const arr = new Uint8Array(analyser.frequencyBinCount);
      analyser.getByteFrequencyData(arr);
      return arr;
    },
    destroy() { try { proc.disconnect(); lp.disconnect(); lowShelf.disconnect(); presence.disconnect(); dryGain.disconnect(); metalDelay1.disconnect(); metalDelay2.disconnect(); metalBand.disconnect(); metalWet.disconnect(); hallDelay.disconnect(); hallFb.disconnect(); hallWet.disconnect(); master.disconnect(); analyser.disconnect(); } catch {} },
  };
}

export let activeLivePlayerRef = null;

export function useGeminiLive({
  onTranscript,
  onToolEvent,
  onChipChanged,
  onOpenBrowser,
  onHoloRoute,
  onMatrixShow,
  onClashEvent,
  onError,
  onStateChange,
}) {
  const [connected, setConnected] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [screenVision, setScreenVision] = useState(false);
  const [cameraVision, setCameraVision] = useState(false);
  const [liveMicLevel, setLiveMicLevel] = useState(0);
  const [liveStatus, setLiveStatus] = useState("");

  const cbRef = useRef({
    onTranscript,
    onToolEvent,
    onChipChanged,
    onOpenBrowser,
    onHoloRoute,
    onMatrixShow,
    onClashEvent,
    onError,
    onStateChange,
  });
  cbRef.current = {
    onTranscript,
    onToolEvent,
    onChipChanged,
    onOpenBrowser,
    onHoloRoute,
    onMatrixShow,
    onClashEvent,
    onError,
    onStateChange,
  };

  const wsRef = useRef(null);
  const streamRef = useRef(null);
  const camStreamRef = useRef(null);
  const camTimerRef = useRef(null);
  const inCtxRef = useRef(null);
  const outCtxRef = useRef(null);
  const playerRef = useRef(null);
  const procRef = useRef(null);
  const activeRef = useRef(false);
  const useNativeBridgeRef = useRef(false);
  const nativeSpeakingTimerRef = useRef(null);
  const visionTimerRef = useRef(null);
  const outTextBufRef = useRef("");
  const inTextBufRef = useRef("");
  const mp3QueueRef = useRef([]);
  const mp3AudioRef = useRef(null);
  const toggleCamRef = useRef(null);
  const announceOnReadyRef = useRef(false);
  const isDirectRef = useRef(false);
  const directChipRef = useRef("jarvis");
  const directKeyRef = useRef("");

  const stopMp3Queue = useCallback(() => {
    mp3QueueRef.current = [];
    if (mp3AudioRef.current) {
      try {
        mp3AudioRef.current.pause();
        if (mp3AudioRef.current._objUrl) URL.revokeObjectURL(mp3AudioRef.current._objUrl);
      } catch {}
      mp3AudioRef.current = null;
    }
  }, []);

  const playNextCloneMp3 = useCallback(() => {
    if (mp3AudioRef.current || !mp3QueueRef.current.length || !activeRef.current) return;
    const b64 = mp3QueueRef.current.shift();
    try {
      const bin = atob(b64);
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      const blob = new Blob([bytes], { type: "audio/mpeg" });
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audio._objUrl = url;
      mp3AudioRef.current = audio;
      cbRef.current.onStateChange?.("speaking");
      const done = () => {
        try { URL.revokeObjectURL(url); } catch {}
        if (mp3AudioRef.current === audio) mp3AudioRef.current = null;
        if (mp3QueueRef.current.length > 0 && activeRef.current) {
          playNextCloneMp3();
        } else if (activeRef.current) {
          cbRef.current.onStateChange?.("listening");
        }
      };
      audio.onended = done;
      audio.onerror = done;
      audio.play().catch(done);
    } catch {
      mp3AudioRef.current = null;
      playNextCloneMp3();
    }
  }, []);

  const stopCameraInternal = useCallback(() => {
    setCameraVision(false);
    if (camTimerRef.current) {
      clearInterval(camTimerRef.current);
      camTimerRef.current = null;
    }
    if (camStreamRef.current) {
      camStreamRef.current.getTracks().forEach((t) => t.stop());
      camStreamRef.current = null;
    }
  }, []);

  const stopLive = useCallback(() => {
    activeRef.current = false;
    setConnected(false);
    setConnecting(false);
    setScreenVision(false);
    stopCameraInternal();
    stopMp3Queue();
    stopAmbient();
    setLiveMicLevel(0);
    setLiveStatus("");
    if (visionTimerRef.current) {
      clearInterval(visionTimerRef.current);
      visionTimerRef.current = null;
    }
    if (nativeSpeakingTimerRef.current) {
      clearTimeout(nativeSpeakingTimerRef.current);
      nativeSpeakingTimerRef.current = null;
    }
    if (useNativeBridgeRef.current) {
      useNativeBridgeRef.current = false;
      try { window.AndroidJarvis?.stopNativeLiveAudio?.(); } catch {}
      delete window.__onNativeLivePcm;
    }
    if (playerRef.current) {
      playerRef.current.destroy();
      if (activeLivePlayerRef === playerRef.current) activeLivePlayerRef = null;
      playerRef.current = null;
    }
    if (procRef.current) {
      try { procRef.current.disconnect(); } catch {}
      procRef.current = null;
    }
    if (wsRef.current) {
      const oldWs = wsRef.current;
      wsRef.current = null;
      try { oldWs.close(); } catch {}
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (inCtxRef.current) {
      try { inCtxRef.current.close(); } catch {}
      inCtxRef.current = null;
    }
    if (outCtxRef.current) {
      try { outCtxRef.current.close(); } catch {}
      outCtxRef.current = null;
    }
    cbRef.current.onStateChange?.("idle");
  }, []);

  const startLive = useCallback(async (opts = {}) => {
    if (activeRef.current) {
      stopLive();
      return;
    }
    const directKey = String(opts?.directKey || "").trim();
    const directChip = String(opts?.chip || "jarvis").toLowerCase();
    const isDirectGoogle = Boolean(directKey);

    activeRef.current = true;
    voicePlayer.stop();
    setConnecting(true);
    setLiveStatus(isDirectGoogle ? "Direct Gemini 3.8 Live bağlanıyor..." : "Gemini Live (300ms) bağlanıyor...");

    // Detect Android APK v4.0 Native AudioRecord/AudioTrack Bridge (works on plain HTTP LAN without WebView getUserMedia restriction!)
    const canUseNativeAndroidLive =
      isNativeAndroid() && typeof window.AndroidJarvis?.startNativeLiveAudio === "function";

    try {
      let stream = null;
      let inCtx = null;
      let outCtx = null;
      let player = null;

      if (canUseNativeAndroidLive) {
        useNativeBridgeRef.current = true;
      } else {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
          throw new Error("Mikrofon erişimi için HTTPS bağlantısı veya JARVIS APK v4.0 gerekli.");
        }
        const savedMicId = localStorage.getItem("jarvis_mic_device_id") || "";
        const audioConstraints = savedMicId
          ? { deviceId: { exact: savedMicId }, echoCancellation: true, noiseSuppression: true, autoGainControl: true }
          : { echoCancellation: true, noiseSuppression: true, autoGainControl: true };

        stream = await navigator.mediaDevices.getUserMedia({ audio: audioConstraints });
        if (!activeRef.current) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        streamRef.current = stream;

        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        inCtx = new AudioCtx();
        outCtx = new AudioCtx();
        await inCtx.resume().catch(() => {});
        await outCtx.resume().catch(() => {});
        const unlockAudio = () => {
          if (inCtx.state === "suspended") inCtx.resume().catch(() => {});
          if (outCtx.state === "suspended") outCtx.resume().catch(() => {});
        };
        window.addEventListener("pointerdown", unlockAudio, { once: true });
        window.addEventListener("keydown", unlockAudio, { once: true });
        inCtxRef.current = inCtx;
        outCtxRef.current = outCtx;

        player = await createLiveAudioPlayer(outCtx);
        player.onSpeakingChange = (speaking) => {
          duckAmbient(speaking);
          if (activeRef.current) cbRef.current.onStateChange?.(speaking ? "speaking" : "listening");
        };
        playerRef.current = player;
        activeLivePlayerRef = player;
      }

      const token = encodeURIComponent(getStoredToken());
      const srcMode = isNativeAndroid() || window.innerWidth < 860 ? "mobile" : "desktop";
      const wsUrl = isDirectGoogle
        ? `wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent?key=${encodeURIComponent(directKey)}`
        : `${getWsBase()}/ws/live?token=${token}&source=${srcMode}`;
      const ws = new WebSocket(wsUrl);
      ws.binaryType = "arraybuffer";
      wsRef.current = ws;
      isDirectRef.current = isDirectGoogle;
      directChipRef.current = directChip;
      if (directKey) directKeyRef.current = directKey;
      if (opts?.announce) announceOnReadyRef.current = true;
      let directReady = false;

      const directVoice = directChip === "ultron" ? "Algenib" : directChip === "friday" ? "Aoede" : "Orus";
      const directPersona = buildMobileChipPersona(directChip, true);

      if (isDirectGoogle) {
        ws.onopen = () => {
          ws.send(
            JSON.stringify({
              setup: {
                model: "models/gemini-3.8-live",
                generationConfig: {
                  responseModalities: ["AUDIO"],
                  speechConfig: { voiceConfig: { prebuiltVoiceConfig: { voiceName: directVoice } } },
                },
                realtimeInputConfig: {
                  automaticActivityDetection: { disabled: false, prefixPaddingMs: 120, silenceDurationMs: 520 },
                },
                systemInstruction: { parts: [{ text: directPersona }] },
                tools: DIRECT_MOBILE_LIVE_TOOLS,
                inputAudioTranscription: {},
                outputAudioTranscription: {},
              },
            })
          );
        };
      }

      const sendPcmPacket = (b64) => {
        if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
        if (isDirectGoogle) {
          wsRef.current.send(
            JSON.stringify({ realtimeInput: { audio: { mimeType: "audio/pcm;rate=16000", data: b64 } } })
          );
        } else {
          wsRef.current.send(JSON.stringify({ type: "audio_pcm", data: b64 }));
        }
      };

      const startMicStreaming = () => {
        if (useNativeBridgeRef.current) {
          let natFloor = 0.01;
          let natHoldUntil = 0;
          let natHits = 0;
          const natSilentB64 = btoa("\0".repeat(2048));
          window.__onNativeLivePcm = (b64, rms) => {
            if (!activeRef.current || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
            const v = Number(rms || 0);
            const nowMs = Date.now();
            const thr = Math.max(0.009, natFloor * 1.9);
            if (v >= thr) {
              natHits += 1;
              if (natHits >= 1) natHoldUntil = nowMs + 550;
            } else {
              natHits = 0;
              if (nowMs > natHoldUntil) natFloor = Math.min(0.02, Math.max(0.002, natFloor * 0.95 + v * 0.05));
            }
            const open = nowMs <= natHoldUntil;
            setLiveMicLevel(open ? Math.min(1, v * 10) : 0);
            sendPcmPacket(open ? b64 : natSilentB64);
          };
          const ok = window.AndroidJarvis.startNativeLiveAudio();
          if (!ok) {
            cbRef.current.onError?.("Android mikrofon izni gerekli — Uygulama Ayarlarından Mikrofon iznini aç kral.");
            stopLive();
          }
        } else {
          const src = inCtx.createMediaStreamSource(stream);
          const silent = inCtx.createGain();
          silent.gain.value = 0;
          const silenceFrame = new Float32Array(2048);
          let webFloor = 0.008;
          let webHoldUntil = 0;
          let webHits = 0;

          const handleMicChunk = (data) => {
            if (!activeRef.current || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
            let sq = 0;
            for (let i = 0; i < data.length; i += 4) sq += data[i] * data[i];
            const rms = Math.sqrt(sq / (data.length / 4));
            const nowMs = Date.now();
            const thr = player.isSpeaking ? Math.max(0.055, webFloor * 3.6) : Math.max(0.022, webFloor * 2.6);
            if (rms >= thr) {
              webHits += 1;
              if (webHits >= 2) webHoldUntil = nowMs + 420;
            } else {
              webHits = 0;
              if (!player.isSpeaking && nowMs > webHoldUntil) {
                webFloor = Math.min(0.035, Math.max(0.003, webFloor * 0.96 + rms * 0.04));
              }
            }
            const open = nowMs <= webHoldUntil;
            setLiveMicLevel(open ? Math.min(1, rms * 14) : 0);
            const toSend = open ? data : silenceFrame;
            const b64 = float32ToBase64Pcm16(toSend, inCtx.sampleRate || 48000, 16000);
            sendPcmPacket(b64);
          };

          if (inCtx.audioWorklet && typeof AudioWorkletNode !== "undefined") {
            (async () => {
              try {
                const blob = new Blob([MIC_WORKLET_CODE], { type: "application/javascript" });
                const mUrl = URL.createObjectURL(blob);
                await inCtx.audioWorklet.addModule(mUrl);
                URL.revokeObjectURL(mUrl);
                if (!activeRef.current) return;
                const micNode = new AudioWorkletNode(inCtx, "jarvis-mic-worklet", {
                  numberOfInputs: 1,
                  numberOfOutputs: 1,
                  outputChannelCount: [1],
                });
                micNode.port.onmessage = (ev) => {
                  if (ev.data instanceof Float32Array) handleMicChunk(ev.data);
                };
                procRef.current = micNode;
                src.connect(micNode);
                micNode.connect(silent);
                silent.connect(inCtx.destination);
              } catch {
                const proc = inCtx.createScriptProcessor(2048, 1, 1);
                procRef.current = proc;
                proc.onaudioprocess = (e) => handleMicChunk(e.inputBuffer.getChannelData(0));
                src.connect(proc);
                proc.connect(silent);
                silent.connect(inCtx.destination);
              }
            })();
          } else {
            const proc = inCtx.createScriptProcessor(2048, 1, 1);
            procRef.current = proc;
            proc.onaudioprocess = (e) => handleMicChunk(e.inputBuffer.getChannelData(0));
            src.connect(proc);
            proc.connect(silent);
            silent.connect(inCtx.destination);
          }
        }
      };

      const playIncomingPcm = (b64Data) => {
        if (useNativeBridgeRef.current) {
          cbRef.current.onStateChange?.("speaking");
          if (typeof window.AndroidJarvis?.playNativeLivePcmForChip === "function") {
            window.AndroidJarvis.playNativeLivePcmForChip(b64Data, directChipRef.current);
          } else {
            window.AndroidJarvis?.playNativeLivePcm?.(b64Data);
          }
          if (nativeSpeakingTimerRef.current) clearTimeout(nativeSpeakingTimerRef.current);
          nativeSpeakingTimerRef.current = setTimeout(() => {
            if (activeRef.current) cbRef.current.onStateChange?.("listening");
          }, 450);
        } else {
          if (outCtx.state === "suspended") outCtx.resume().catch(() => {});
          const floats = base64Pcm16ToFloat32(b64Data);
          player.push(floats);
        }
      };

      ws.onmessage = async (evt) => {
        if (!activeRef.current) return;
        try {
          const rawStr =
            typeof evt.data === "string"
              ? evt.data
              : evt.data instanceof ArrayBuffer
              ? new TextDecoder("utf-8").decode(evt.data)
              : await evt.data.text();
          const msg = JSON.parse(rawStr);

          // Direct-to-Google Gemini 3.8 Live protocol (PC OFF standalone mobile voice!)
          if (isDirectGoogle) {
            if (msg.setupComplete) {
              directReady = true;
              setConnecting(false);
              setConnected(true);
              playerRef.current?.setChip?.(directChip);
              window.AndroidJarvis?.setLiveChip?.(directChip);
              const disp = directChip === "ultron" ? "V.O.I.D." : directChip === "friday" ? "N.O.V.A." : "V.E.C.T.O.R.";
              setLiveStatus(`CANLI SES AKTİF • ${disp} (${directVoice}) — Direkt konuş!`);
              cbRef.current.onStateChange?.("listening");
              if (announceOnReadyRef.current) {
                announceOnReadyRef.current = false;
                try {
                  ws.send(JSON.stringify({
                    clientContent: {
                      turns: [{ role: "user", parts: [{ text: "Çekirdek yeni yüklendi; kendi karakterinle tek kısa, havalı Türkçe cümleyle hazır olduğunu bildir." }] }],
                      turnComplete: true,
                    },
                  }));
                } catch {}
              }
              startMicStreaming();
              return;
            }
            if (msg.toolCall?.functionCalls?.length) {
              const calls = msg.toolCall.functionCalls;
              (async () => {
                const functionResponses = [];
                for (const fc of calls) {
                  const name = fc.name || "";
                  const args = fc.args || {};
                  cbRef.current.onToolEvent?.({ status: "running", tool: name });
                  let resultObj = { ok: false, info: "Bilinmeyen araç" };
                  try {
                    if (name === "get_finance") {
                      resultObj = await fetchStandaloneFinance(args.asset || "ALL");
                    } else if (name === "get_weather") {
                      resultObj = await fetchStandaloneWeather(args.city || "Istanbul");
                    } else if (name === "get_directions") {
                      const rt = await fetchStandaloneHoloRoute(args.destination || "", args.origin || "");
                      if (rt?.ok) {
                        cbRef.current.onHoloRoute?.(rt);
                        resultObj = { ok: true, summary: rt.summary, distance_km: rt.distance_km, traffic_minutes: rt.traffic_minutes, traffic_level: rt.traffic_level };
                      } else {
                        resultObj = { ok: false, summary: "Rota bulunamadı." };
                      }
                    } else if (name === "web_search") {
                      resultObj = await fetchStandaloneWebSearch(args.query || "");
                    } else if (name === "get_earthquakes") {
                      resultObj = await fetchStandaloneEarthquakes(4);
                    } else if (name === "get_news") {
                      resultObj = await fetchStandaloneNews(args.topic || "");
                    } else if (name === "save_memory") {
                      const ok = addMobileMemory(args.fact || "");
                      resultObj = { ok, saved: args.fact || "" };
                    } else if (name === "get_datetime") {
                      resultObj = {
                        ok: true,
                        datetime: new Date().toLocaleString("tr-TR", {
                          weekday: "long",
                          year: "numeric",
                          month: "long",
                          day: "numeric",
                          hour: "2-digit",
                          minute: "2-digit",
                        }),
                      };
                    } else if (name === "switch_chip") {
                      const nextCh = String(args.chip || "jarvis").toLowerCase();
                      cbRef.current.onChipChanged?.(nextCh);
                      resultObj = { ok: true, switched_to: nextCh };
                    } else if (name === "start_chip_clash") {
                      runStandaloneMobileClash(cbRef.current.onClashEvent, directChipRef.current);
                      resultObj = { ok: true, started: true };
                    } else if (name === "phone_action") {
                      const act = String(args.action || "").toLowerCase();
                      const tgt = String(args.target || "");
                      const val = String(args.value || "");
                      if (act === "flashlight_on") resultObj = { ok: executeClientAction({ type: "flashlight", on: true }) };
                      else if (act === "flashlight_off") resultObj = { ok: executeClientAction({ type: "flashlight", on: false }) };
                      else if (act === "open_app") resultObj = { ok: executeClientAction({ type: "open_phone_app", app_name: tgt }) };
                      else if (act === "sms") resultObj = { ok: executeClientAction({ type: "sms", contact: tgt, message: val }) };
                      else if (act === "whatsapp") resultObj = { ok: executeClientAction({ type: "whatsapp", contact: tgt, message: val }) };
                      else if (act === "call") resultObj = { ok: executeClientAction({ type: "call", contact: tgt }) };
                      else if (act === "volume") resultObj = { ok: executeClientAction({ type: "phone_volume", percent: Number(val || 70) }) };
                      else if (act === "ringer") resultObj = { ok: executeClientAction({ type: "ringer_mode", mode: val || "normal" }) };
                      else if (act === "navigation") resultObj = { ok: executeClientAction({ type: "navigation", destination: tgt }) };
                      else if (act === "play_music") resultObj = { ok: executeClientAction({ type: "play_music", query: tgt || val, app: val || "spotify" }) };
                      else if (act === "timer") resultObj = { ok: executeClientAction({ type: "phone_timer", seconds: Number(val || 60), label: tgt || "V.E.C.T.O.R." }) };
                      else if (act === "alarm") {
                        const [h, m] = (val || "08:00").split(":");
                        resultObj = { ok: executeClientAction({ type: "phone_alarm", hour: Number(h || 8), minute: Number(m || 0), label: tgt || "V.E.C.T.O.R." }) };
                      } else if (act === "battery" && window.AndroidJarvis?.getBatteryJson) {
                        resultObj = { ok: true, battery: JSON.parse(window.AndroidJarvis.getBatteryJson()) };
                      }
                    }
                  } catch (e) {
                    resultObj = { ok: false, error: String(e?.message || e) };
                  }
                  cbRef.current.onToolEvent?.({ status: "done", tool: name, result: resultObj.summary || JSON.stringify(resultObj) });
                  functionResponses.push({ id: fc.id, name, response: { result: resultObj } });
                }
                if (wsRef.current === ws && ws.readyState === WebSocket.OPEN) {
                  ws.send(JSON.stringify({ toolResponse: { functionResponses } }));
                }
              })();
              return;
            }
            const sc = msg.serverContent;
            if (sc) {
              if (sc.interrupted) {
                if (useNativeBridgeRef.current) window.AndroidJarvis?.clearNativeLivePlayback?.();
                else player?.clear();
                cbRef.current.onStateChange?.("listening");
              }
              const inTr = sc.inputTranscription?.text;
              if (inTr) inTextBufRef.current += inTr;
              const outTr = sc.outputTranscription?.text;
              if (outTr) outTextBufRef.current += outTr;
              for (const part of sc.modelTurn?.parts || []) {
                const inl = part.inlineData;
                if (inl?.data && String(inl.mimeType || "").includes("audio")) {
                  playIncomingPcm(inl.data);
                }
              }
              if (sc.turnComplete) {
                if (inTextBufRef.current.trim()) {
                  cbRef.current.onTranscript?.("user", inTextBufRef.current.trim());
                  inTextBufRef.current = "";
                }
                if (outTextBufRef.current.trim()) {
                  cbRef.current.onTranscript?.("assistant", outTextBufRef.current.trim());
                  outTextBufRef.current = "";
                }
              }
            }
            return;
          }

          if (msg.type === "ready") {
            setConnecting(false);
            setConnected(true);
            playerRef.current?.setChip?.(msg.chip || "jarvis");
            setLiveStatus(`CANLI SES AKTİF • ${(msg.chip || "jarvis").toUpperCase()} (${msg.voice}) — Direkt konuş!`);
            if (!useNativeBridgeRef.current) {
              playBoot(msg.chip || "jarvis");
              startAmbient(msg.chip || "jarvis");
            }
            cbRef.current.onStateChange?.("listening");
            if (announceOnReadyRef.current) {
              announceOnReadyRef.current = false;
              try {
                ws.send(JSON.stringify({
                  type: "text",
                  text: "Çip yeni yüklendi; kendi karakterinle tek kısa, havalı cümleyle hazır olduğunu bildir."
                }));
              } catch {}
            }
            startMicStreaming();
          } else if (msg.type === "audio_out" && msg.data) {
            playIncomingPcm(msg.data);
          } else if (msg.type === "audio_mp3" && msg.data) {
            mp3QueueRef.current.push(msg.data);
            playNextCloneMp3();
          } else if (msg.type === "interrupted") {
            stopMp3Queue();
            if (useNativeBridgeRef.current) window.AndroidJarvis?.clearNativeLivePlayback?.();
            else player?.clear();
            cbRef.current.onStateChange?.("listening");
          } else if (msg.type === "input_transcript" && msg.text) {
            inTextBufRef.current += msg.text;
          } else if (msg.type === "output_transcript" && msg.text) {
            outTextBufRef.current += msg.text;
          } else if (msg.type === "turn_complete") {
            if (inTextBufRef.current.trim()) {
              cbRef.current.onTranscript?.("user", inTextBufRef.current.trim());
              inTextBufRef.current = "";
            }
            if (outTextBufRef.current.trim()) {
              cbRef.current.onTranscript?.("assistant", outTextBufRef.current.trim());
              outTextBufRef.current = "";
            }
          } else if (msg.type === "tool_event") {
            cbRef.current.onToolEvent?.(msg);
          } else if (msg.type === "chip_changed" && msg.chip) {
            cbRef.current.onChipChanged?.(msg.chip);
          } else if (msg.type === "open_browser" && msg.url) {
            cbRef.current.onOpenBrowser?.(msg.url);
          } else if (msg.type === "holo_route" && msg.data) {
            cbRef.current.onHoloRoute?.(msg.data);
          } else if (msg.type === "matrix_show") {
            cbRef.current.onMatrixShow?.(Boolean(msg.enable));
          } else if (msg.type === "client_action" && msg.action) {
            executeClientAction(msg.action);
          } else if (
            msg.type === "chip_clash_start" ||
            msg.type === "chip_clash_line" ||
            msg.type === "chip_clash_end"
          ) {
            if (msg.type === "chip_clash_line" && msg.speaker) {
              playerRef.current?.setChip?.(msg.speaker);
            } else if (msg.type === "chip_clash_end" && msg.restore_chip) {
              playerRef.current?.setChip?.(msg.restore_chip);
            }
            cbRef.current.onClashEvent?.(msg);
          } else if (msg.type === "toggle_webcam") {
            if (msg.enable && !camStreamRef.current) toggleCamRef.current?.();
            else if (!msg.enable && camStreamRef.current) stopCameraInternal();
          } else if (msg.type === "vision_warn" && msg.message) {
            cbRef.current.onError?.(msg.message);
          } else if (msg.type === "error") {
            playErrorFx();
            cbRef.current.onError?.(msg.message || "Gemini Live hatası.");
            stopLive();
          }
        } catch {}
      };

      ws.onerror = () => {
        if (activeRef.current) {
          cbRef.current.onError?.("Gemini Live bağlantısı kesildi — API Key veya interneti kontrol et kral.");
          stopLive();
        }
      };
      ws.onclose = (ev) => {
        if (wsRef.current === ws && activeRef.current) {
          if (isDirectGoogle && !directReady) {
            const reason = ev?.reason ? ` (${ev.reason})` : "";
            cbRef.current.onError?.(`Direct Gemini 3.8 Live kapandı [${ev?.code || 0}]${reason} — API Key'ini kontrol et kral.`);
          }
          stopLive();
        }
      };
    } catch (err) {
      cbRef.current.onError?.(`Mikrofon veya bağlantı hatası: ${err.message}`);
      stopLive();
    }
  }, [stopLive]);

  const toggleLiveScreenVision = useCallback(() => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
    setScreenVision((prev) => {
      const next = !prev;
      if (visionTimerRef.current) {
        clearInterval(visionTimerRef.current);
        visionTimerRef.current = null;
      }
      if (next) {
        const pushFrame = () => {
          if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
            wsRef.current.send(JSON.stringify({ type: "screen_frame" }));
          }
        };
        pushFrame();
        visionTimerRef.current = setInterval(pushFrame, 3500);
      }
      return next;
    });
  }, []);

  const toggleLiveCameraVision = useCallback(async () => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
    if (camStreamRef.current) {
      stopCameraInternal();
      return;
    }
    try {
      const vStream = await navigator.mediaDevices.getUserMedia({ video: { width: 480, height: 360 } });
      camStreamRef.current = vStream;
      setCameraVision(true);
      const vid = document.createElement("video");
      vid.srcObject = vStream;
      vid.muted = true;
      await vid.play().catch(() => {});
      const canvas = document.createElement("canvas");
      canvas.width = 480;
      canvas.height = 360;
      const ctx2d = canvas.getContext("2d");

      const pushCam = () => {
        if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN || !camStreamRef.current) return;
        ctx2d.drawImage(vid, 0, 0, canvas.width, canvas.height);
        const dataUrl = canvas.toDataURL("image/jpeg", 0.62);
        const b64 = dataUrl.split(",")[1];
        if (b64) wsRef.current.send(JSON.stringify({ type: "camera_frame", data: b64 }));
      };
      setTimeout(pushCam, 300);
      camTimerRef.current = setInterval(pushCam, 1500);
    } catch {
      cbRef.current.onError?.("Kamera bulunamadı veya kamera izni verilmedi.");
      stopCameraInternal();
    }
  }, [stopCameraInternal]);
  toggleCamRef.current = toggleLiveCameraVision;

  const reconnectForChip = useCallback((announce = true, nextChip = null) => {
    if (!activeRef.current) return;
    const wasDirect = isDirectRef.current;
    const savedKey = directKeyRef.current;
    const targetChip = nextChip || directChipRef.current || "jarvis";
    stopLive();
    announceOnReadyRef.current = Boolean(announce);
    setTimeout(() => {
      if (wasDirect && savedKey) {
        startLive({ directKey: savedKey, chip: targetChip, announce: Boolean(announce) });
      } else {
        startLive();
      }
    }, 280);
  }, [startLive, stopLive]);

  const sendLiveText = useCallback((text) => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN || !text?.trim()) return false;
    if (isDirectRef.current) {
      wsRef.current.send(
        JSON.stringify({
          clientContent: {
            turns: [{ role: "user", parts: [{ text: text.trim() }] }],
            turnComplete: true,
          },
        })
      );
    } else {
      wsRef.current.send(JSON.stringify({ type: "text", text: text.trim() }));
    }
    cbRef.current.onTranscript?.("user", text.trim());
    return true;
  }, []);

  useEffect(() => () => stopLive(), [stopLive]);

  return {
    connected,
    connecting,
    screenVision,
    cameraVision,
    liveMicLevel,
    liveStatus,
    startLive,
    stopLive,
    reconnectForChip,
    sendLiveText,
    toggleLiveScreenVision,
    toggleLiveCameraVision,
  };
}
