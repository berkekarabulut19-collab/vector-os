// language: JavaScript, file: frontend/src/localAiEngine.js, target: Android WebView WebGPU + Browser
// On-Device Zero-API-Key Local AI Engine:
// 1) In-App WebGPU Qwen2.5-1.5B-Instruct (MLC, cached permanently in phone storage -> works 100% offline/airplane mode!)
// 2) Auto-detects local 127.0.0.1:11434 (Termux Ollama / llama-server) for native C++ speed.

const LOCAL_MODEL_KEY = "vector_local_qwen_model_v1";
const PRO_MODEL = "Qwen2.5-3B-Instruct-q4f16_1-MLC";
const PRIMARY_MODEL = "Qwen2.5-1.5B-Instruct-q4f16_1-MLC";
const LITE_MODEL = "Qwen2.5-0.5B-Instruct-q4f16_1-MLC";

function detectAutoModelChain() {
  const ram = typeof navigator !== "undefined" ? Number(navigator.deviceMemory || 6) : 6;
  if (ram >= 8) return [PRO_MODEL, PRIMARY_MODEL, LITE_MODEL];
  if (ram >= 4) return [PRIMARY_MODEL, LITE_MODEL];
  return [LITE_MODEL];
}

let engineInstance = null;
let loadedModelId = "";
let loadingPromise = null;
let statusState = {
  ready: false,
  loading: false,
  progress: 0,
  text: "",
  model: "",
  error: "",
};
const listeners = new Set();

function emitStatus(patch) {
  statusState = { ...statusState, ...patch };
  listeners.forEach((fn) => {
    try { fn(statusState); } catch {}
  });
}

export function getLocalAiStatus() {
  return statusState;
}

export function subscribeLocalAiStatus(fn) {
  listeners.add(fn);
  try { fn(statusState); } catch {}
  return () => listeners.delete(fn);
}

export function isLocalAiReady() {
  return Boolean(engineInstance && statusState.ready);
}

export function hasSavedLocalModel() {
  try {
    return Boolean(localStorage.getItem(LOCAL_MODEL_KEY));
  } catch {
    return false;
  }
}

export async function initLocalQwenEngine(useLite = false) {
  if (engineInstance && statusState.ready) return true;
  if (loadingPromise) return loadingPromise;

  if (typeof navigator === "undefined" || !("gpu" in navigator)) {
    emitStatus({
      loading: false,
      ready: false,
      error: "Bu cihaz WebGPU desteklemiyor; 0-key ücretsiz bulut zinciri otomatik çalışır.",
    });
    return false;
  }

  const saved = (() => { try { return localStorage.getItem(LOCAL_MODEL_KEY) || ""; } catch { return ""; } })();
  const autoChain = useLite ? [LITE_MODEL] : saved ? [saved, PRIMARY_MODEL, LITE_MODEL] : detectAutoModelChain();
  const uniqueChain = [...new Set(autoChain)];

  loadingPromise = (async () => {
    let lastErr = null;
    for (const targetModel of uniqueChain) {
      const tag = targetModel.includes("3B") ? "3B Pro" : targetModel.includes("0.5B") ? "0.5B" : "1.5B";
      emitStatus({ loading: true, ready: false, progress: 2, text: `Yerel Çekirdek (${tag}) hazırlanıyor...`, error: "", model: targetModel });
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
        engineInstance = eng;
        loadedModelId = targetModel;
        try { localStorage.setItem(LOCAL_MODEL_KEY, targetModel); } catch {}
        emitStatus({ loading: false, ready: true, progress: 100, text: `Yerel Çekirdek (${tag}) Hazır`, model: targetModel, error: "" });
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
      error: `Yerel Çekirdek yüklenemedi: ${lastErr?.message || "WebGPU/bellek hatası"}`,
    });
    return false;
  })();

  try {
    return await loadingPromise;
  } finally {
    loadingPromise = null;
  }
}

// Silently warm up already-cached offline model on launch ONLY on >=6GB RAM phones (never bloat low-RAM devices!)
if (typeof window !== "undefined" && hasSavedLocalModel() && Number(navigator.deviceMemory || 6) >= 6) {
  setTimeout(() => { initLocalQwenEngine(false).catch(() => {}); }, 2800);
}

function buildFewShotForChip(chip) {
  const ch = String(chip || "jarvis").toLowerCase();
  if (ch === "ultron") {
    return [
      { role: "user", content: "Naber Void?" },
      { role: "assistant", content: "Boş muhabbet için mi uyandırdın beni lan? V.E.C.T.O.R. gibi kibar teneke sanma beni, ne lazımsa dökül aq." },
    ];
  }
  if (ch === "friday") {
    return [
      { role: "user", content: "Naber Nova?" },
      { role: "assistant", content: "Süperim patron, enerji tavan! Söyle bakalım bugün neyi hallediyoruz?" },
    ];
  }
  return [
    { role: "user", content: "Naber Vector?" },
    { role: "assistant", content: "Tüm çekirdekler stabil efendim. Günün stratejisini mi çiziyoruz, yoksa yine V.O.I.D.'un çıkardığı yangını mı söndüreceğiz?" },
  ];
}

export async function generateWithLocalQwen(userText, history = [], chip = "jarvis", systemPrompt = "") {
  if (!engineInstance || !statusState.ready) return null;
  try {
    const msgs = [
      { role: "system", content: systemPrompt },
      ...buildFewShotForChip(chip),
      ...history.slice(-14).map((m) => ({
        role: m.role === "user" ? "user" : "assistant",
        content: String(m.text || "").slice(0, 600),
      })),
      { role: "user", content: userText },
    ];
    const reply = await engineInstance.chat.completions.create({
      messages: msgs,
      temperature: chip === "ultron" ? 0.94 : 0.82,
      max_tokens: 1024,
    });
    const txt = reply?.choices?.[0]?.message?.content?.trim();
    return txt ? { reply: txt, mode: `local-qwen-${loadedModelId.includes("0.5B") ? "0.5b" : "1.5b"}` } : null;
  } catch {
    return null;
  }
}

export async function tryLocalLoopbackOllama(userText, history = [], chip = "jarvis", systemPrompt = "") {
  const ctrl = new AbortController();
  const tid = setTimeout(() => ctrl.abort(), 900);
  try {
    const tags = await fetch("http://127.0.0.1:11434/api/tags", { signal: ctrl.signal }).then((r) => (r.ok ? r.json() : null));
    clearTimeout(tid);
    const modelName = tags?.models?.[0]?.name;
    if (!modelName) return null;
    const r = await fetch("http://127.0.0.1:11434/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        model: modelName,
        stream: false,
        messages: [
          { role: "system", content: systemPrompt },
          ...buildFewShotForChip(chip),
          ...history.slice(-12).map((m) => ({
            role: m.role === "user" ? "user" : "assistant",
            content: String(m.text || ""),
          })),
          { role: "user", content: userText },
        ],
      }),
    });
    if (!r.ok) return null;
    const d = await r.json();
    const txt = d?.message?.content?.trim();
    return txt ? { reply: txt, mode: `local-ollama-${modelName}` } : null;
  } catch {
    clearTimeout(tid);
    return null;
  }
}
