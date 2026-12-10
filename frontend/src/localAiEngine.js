// language: JavaScript, file: frontend/src/localAiEngine.js, target: React 18 + Android WebView + WebGPU/WASM
// Hybrid Auto-RAM On-Device Uncensored AI Engine for A.E.G.I.S. OS v39.0:
// 1) Local Loopback 127.0.0.1:11434 (PC/Termux Ollama or llama-server — native C++ speed!)
// 2) Auto-RAM Heretic 4B Uncensored GGUF via wllama WASM (IQ4_XS / Q3_K_S / Q2_K, n_ctx=2048, q8_0 KV-cache, OPFS cached!)
// 3) WebGPU Lightweight Fallback (for 4GB RAM devices)

const LOCAL_MODEL_KEY = "aegis_local_model_v39";
const PREFER_LOCAL_KEY = "aegis_prefer_local_v39";

export const HERETIC_REPO = "mradermacher/DeepSeek-V4-Pro-Qwen3.5-4B-UNCENSORED-heretic-GGUF";
export const HERETIC_FILES = {
  high: { file: "DeepSeek-V4-Pro-Qwen3.5-4B-UNCENSORED-heretic.IQ4_XS.gguf", label: "4B Pro (2.4 GB)" },
  mid: { file: "DeepSeek-V4-Pro-Qwen3.5-4B-UNCENSORED-heretic.Q3_K_S.gguf", label: "4B Mobil (2.0 GB)" },
  low: { file: "DeepSeek-V4-Pro-Qwen3.5-4B-UNCENSORED-heretic.Q2_K.gguf", label: "4B Lite (1.8 GB)" },
};

const WEBGPU_CHAIN_LOW = ["Qwen2.5-1.5B-Instruct-q4f16_1-MLC", "Qwen2.5-0.5B-Instruct-q4f16_1-MLC"];

let wllamaInstance = null;
let webllmInstance = null;
let activeBackend = ""; // "gguf" | "webgpu"
let loadingPromise = null;
let statusListeners = new Set();
let statusState = {
  ready: false,
  loading: false,
  progress: 0,
  model: "",
  backend: "",
  text: "",
  error: "",
};

function emitStatus(patch) {
  statusState = { ...statusState, ...patch };
  statusListeners.forEach((fn) => {
    try { fn(statusState); } catch {}
  });
}

export function getLocalAiStatus() {
  return statusState;
}

export function subscribeLocalAiStatus(fn) {
  statusListeners.add(fn);
  try { fn(statusState); } catch {}
  return () => statusListeners.delete(fn);
}

export function isLocalAiReady() {
  return Boolean((wllamaInstance || webllmInstance) && statusState.ready);
}

export function isPreferLocalEnabled() {
  try { return localStorage.getItem(PREFER_LOCAL_KEY) === "1"; } catch { return false; }
}

export function setPreferLocalEnabled(flag) {
  try { localStorage.setItem(PREFER_LOCAL_KEY, flag ? "1" : "0"); } catch {}
}

export function hasSavedLocalModel() {
  try { return Boolean(localStorage.getItem(LOCAL_MODEL_KEY)); } catch { return false; }
}

export function getDeviceRamGb() {
  try {
    if (typeof window !== "undefined" && typeof window.AndroidJarvis?.getDeviceSpecsJson === "function") {
      const d = JSON.parse(window.AndroidJarvis.getDeviceSpecsJson());
      if (d?.total_ram_mb > 0) return d.total_ram_mb / 1024;
    }
  } catch {}
  return typeof navigator !== "undefined" ? Number(navigator.deviceMemory || 6) : 6;
}

export function detectOptimalHereticProfile() {
  const ram = getDeviceRamGb();
  if (ram >= 7.2) return { tier: "high", ...HERETIC_FILES.high, ram };
  if (ram >= 5.2) return { tier: "mid", ...HERETIC_FILES.mid, ram };
  return { tier: "low", ...HERETIC_FILES.low, ram };
}

function stripThinkBlocks(text) {
  return String(text || "")
    .replace(/<think>[\s\S]*?<\/think>/gi, "")
    .replace(/<\/?think>/gi, "")
    .trim();
}

// Initialize Auto-RAM Optimized Heretic 4B Uncensored GGUF (via wllama WASM, OPFS cached, q8_0 KV-cache!)
export async function initHereticGgufEngine() {
  if (wllamaInstance && statusState.ready) return true;
  if (loadingPromise) return loadingPromise;

  const prof = detectOptimalHereticProfile();
  const threads = Math.max(2, Math.min(6, (typeof navigator !== "undefined" ? navigator.hardwareConcurrency || 4 : 4) - 1));

  loadingPromise = (async () => {
    emitStatus({
      loading: true,
      ready: false,
      progress: 2,
      text: `Heretic ${prof.label} hazırlanıyor (${threads} çekirdek)...`,
      error: "",
      model: prof.file,
      backend: "gguf",
    });
    try {
      const mod = await import(/* @vite-ignore */ "https://esm.run/@wllama/wllama@2.3.5");
      const Wllama = mod.Wllama || mod.default?.Wllama;
      if (!Wllama) throw new Error("WASM motoru yüklenemedi");

      const wasmBase = "https://cdn.jsdelivr.net/npm/@wllama/wllama@2.3.5/esm";
      const wllama = new Wllama({
        "single-thread/wllama.wasm": `${wasmBase}/single-thread/wllama.wasm`,
        "multi-thread/wllama.wasm": `${wasmBase}/multi-thread/wllama.wasm`,
      });

      const modelUrl = `https://huggingface.co/${HERETIC_REPO}/resolve/main/${prof.file}`;
      await wllama.loadModelFromUrl(modelUrl, {
        n_ctx: 2048,
        n_batch: 256,
        n_threads: threads,
        cache_type_k: "q8_0",
        cache_type_v: "q8_0",
        useCache: true,
        progressCallback: ({ loaded, total }) => {
          if (total > 0) {
            const pct = Math.max(2, Math.min(99, Math.round((loaded / total) * 100)));
            const mbDone = Math.round(loaded / (1024 * 1024));
            const mbTot = Math.round(total / (1024 * 1024));
            emitStatus({
              loading: true,
              progress: pct,
              text: `Heretic ${prof.label} indiriliyor %${pct} (${mbDone}/${mbTot} MB)`,
            });
          }
        },
      });

      wllamaInstance = wllama;
      activeBackend = "gguf";
      try { localStorage.setItem(LOCAL_MODEL_KEY, `gguf:${prof.file}`); } catch {}
      emitStatus({
        loading: false,
        ready: true,
        progress: 100,
        text: `Heretic ${prof.label} Hazır (Sansürsüz Offline)`,
        model: prof.file,
        backend: "gguf",
        error: "",
      });
      return true;
    } catch (err) {
      emitStatus({
        loading: false,
        ready: false,
        progress: 0,
        text: "",
        error: `Heretic 4B yüklenemedi: ${err?.message || "RAM/ağ hatası"} — hafif çekirdek deneniyor...`,
      });
      return false;
    }
  })();

  try {
    return await loadingPromise;
  } finally {
    loadingPromise = null;
  }
}

// Unified Auto-RAM Local Engine Initializer:
// >= 5.2 GB RAM -> Heretic 4B Uncensored GGUF first, fallback to WebGPU
// < 5.2 GB RAM (4 GB phones) -> Lightweight WebGPU first so Android LMK never kills the app!
export async function initLocalQwenEngine(forceHeretic = false) {
  if (isLocalAiReady()) return true;
  const ram = getDeviceRamGb();
  if (forceHeretic || ram >= 5.2) {
    const ok = await initHereticGgufEngine();
    if (ok) return true;
  }

  if (typeof navigator === "undefined" || !("gpu" in navigator)) {
    // No WebGPU -> try Heretic GGUF WASM even on 4GB if user tapped explicitly
    if (!forceHeretic) return initHereticGgufEngine();
    return false;
  }

  if (loadingPromise) return loadingPromise;
  loadingPromise = (async () => {
    let lastErr = null;
    for (const targetModel of WEBGPU_CHAIN_LOW) {
      const tag = targetModel.includes("0.5B") ? "Lite" : "Standart";
      emitStatus({ loading: true, ready: false, progress: 2, text: `Yerel Çekirdek (${tag}) hazırlanıyor...`, error: "", model: targetModel, backend: "webgpu" });
      try {
        const webllm = await import(/* @vite-ignore */ "https://esm.run/@mlc-ai/web-llm@0.2.79");
        const eng = await webllm.CreateMLCEngine(targetModel, {
          initProgressCallback: (rep) => {
            const pct = Math.max(2, Math.min(99, Math.round(Number(rep?.progress || 0) * 100)));
            emitStatus({
              loading: true,
              progress: pct,
              text: rep?.text ? String(rep.text).slice(0, 80) : `Yerel Çekirdek indiriliyor %${pct}...`,
            });
          },
        });
        webllmInstance = eng;
        activeBackend = "webgpu";
        try { localStorage.setItem(LOCAL_MODEL_KEY, `webgpu:${targetModel}`); } catch {}
        emitStatus({ loading: false, ready: true, progress: 100, text: `Yerel Çekirdek (${tag}) Hazır`, model: targetModel, backend: "webgpu", error: "" });
        return true;
      } catch (err) {
        lastErr = err;
      }
    }
    emitStatus({
      loading: false,
      ready: false,
      progress: 0,
      text: "",
      error: `Yerel Çekirdek yüklenemedi: ${lastErr?.message || "bellek hatası"}`,
    });
    return false;
  })();

  try {
    return await loadingPromise;
  } finally {
    loadingPromise = null;
  }
}

// Local Loopback Ollama / llama-server (127.0.0.1:11434 — PC or Termux native C++ speed!)
export async function tryLocalLoopbackOllama(userText, history = [], chip = "jarvis", systemPrompt = "") {
  try {
    const ctrl = new AbortController();
    const tid = setTimeout(() => ctrl.abort(), 900);
    const tagsRes = await fetch("http://127.0.0.1:11434/api/tags", { signal: ctrl.signal });
    clearTimeout(tid);
    if (!tagsRes.ok) return null;
    const tags = await tagsRes.json();
    const models = tags?.models || [];
    // Prefer aegis-heretic / heretic / deepseek / qwen uncensored model if installed!
    const preferred =
      models.find((m) => /heretic|aegis|uncensored|deepseek|qwen3/i.test(m.name || "")) || models[0];
    const modelName = preferred?.name;
    if (!modelName) return null;

    const messages = [
      { role: "system", content: systemPrompt },
      ...history.slice(-10).map((m) => ({ role: m.role === "user" ? "user" : "assistant", content: String(m.text || "") })),
      { role: "user", content: userText },
    ];
    const r = await fetch("http://127.0.0.1:11434/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        model: modelName,
        messages,
        stream: false,
        options: { temperature: chip === "ultron" ? 0.8 : 0.65, num_ctx: 4096 },
      }),
    });
    if (!r.ok) return null;
    const d = await r.json();
    const txt = stripThinkBlocks(d?.message?.content || "");
    if (!txt) return null;
    return { reply: txt, mode: `local-native-${chip}` };
  } catch {
    return null;
  }
}

export async function generateWithLocalQwen(userText, history = [], chip = "jarvis", systemPrompt = "", onToken = null) {
  if (!isLocalAiReady()) return null;

  // Backend A: Mobile-Optimized Heretic 4B Uncensored GGUF (wllama WASM)
  if (activeBackend === "gguf" && wllamaInstance) {
    try {
      const histBlock = history
        .slice(-6)
        .map((m) => `<|im_start|>${m.role === "user" ? "user" : "assistant"}\n${String(m.text || "").slice(0, 420)}<|im_end|>`)
        .join("\n");
      const prompt =
        `<|im_start|>system\n${systemPrompt.slice(0, 1400)}<|im_end|>\n` +
        (histBlock ? `${histBlock}\n` : "") +
        `<|im_start|>user\n${userText}<|im_end|>\n<|im_start|>assistant\n`;

      let acc = "";
      const out = await wllamaInstance.createCompletion(prompt, {
        nPredict: 640,
        sampling: {
          temp: chip === "ultron" ? 0.78 : 0.65,
          top_p: 0.9,
          top_k: 40,
          penalty_repeat: 1.12,
        },
        stopTokens: ["<|im_end|>", "<|endoftext|>"],
        onNewToken: (_token, _piece, currentText) => {
          acc = stripThinkBlocks(currentText);
          if (acc && typeof onToken === "function") onToken(acc.replace(/\[\[ACTION:[\s\S]*$/g, "").trim());
        },
      });
      const finalTxt = stripThinkBlocks(out || acc);
      if (finalTxt) return { reply: finalTxt, mode: `local-heretic-${chip}`, streamed: Boolean(onToken) };
    } catch {}
  }

  // Backend B: WebGPU Lightweight Fallback
  if (activeBackend === "webgpu" && webllmInstance) {
    try {
      const messages = [
        { role: "system", content: systemPrompt },
        ...history.slice(-8).map((m) => ({ role: m.role === "user" ? "user" : "assistant", content: String(m.text || "") })),
        { role: "user", content: userText },
      ];
      const out = await webllmInstance.chat.completions.create({
        messages,
        temperature: chip === "ultron" ? 0.8 : 0.68,
        max_tokens: 768,
      });
      const txt = stripThinkBlocks(out?.choices?.[0]?.message?.content || "");
      if (txt) return { reply: txt, mode: `local-webgpu-${chip}` };
    } catch {}
  }
  return null;
}
