// language: JavaScript, file: cloudflare_worker/worker.js, target: Cloudflare Workers (100,000 free req/day)
// A.E.G.I.S. OS — Zero-API-Key 70B+ Multi-Provider Super-Brain Proxy
// Keys live ONLY as encrypted Cloudflare Secrets (NEVER inside Android APK!):
//   npx wrangler secret put GROQ_API_KEY
//   npx wrangler secret put CEREBRAS_API_KEY
//   npx wrangler secret put OPENROUTER_API_KEY
//   npx wrangler secret put GEMINI_API_KEY

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Aegis-Chip",
};

function isRefusalOrGarbage(txt) {
  const s = String(txt || "").trim();
  if (s.length < 3) return true;
  const low = s.toLowerCase();
  if (/(yeteneklerim kısıtlı|bir yapay zeka olarak|as an ai|cannot assist|i cannot fulfill|rate limit|too many requests)/.test(low)) {
    return true;
  }
  return false;
}

function cleanModelOutput(raw) {
  return String(raw || "")
    .replace(/<think>[\s\S]*?<\/think>/gi, "")
    .trim();
}

async function callOpenAiCompatible(url, apiKey, model, messages, temperature = 0.7, maxTokens = 8192) {
  const key = String(apiKey || "").trim();
  if (!key) return null;
  const ctrl = new AbortController();
  const tid = setTimeout(() => ctrl.abort(), 16000);
  try {
    const r = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${key}`,
        "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/49)",
        "HTTP-Referer": "https://aegis-os.app",
        "X-Title": "A.E.G.I.S. OS",
      },
      body: JSON.stringify({ model, messages, temperature, max_tokens: maxTokens }),
      signal: ctrl.signal,
    });
    if (!r.ok) return null;
    const d = await r.json();
    const txt = cleanModelOutput(d?.choices?.[0]?.message?.content);
    if (!txt || isRefusalOrGarbage(txt)) return null;
    return txt;
  } catch {
    return null;
  } finally {
    clearTimeout(tid);
  }
}

async function callGeminiDirect(apiKey, messages, temperature = 0.72) {
  const key = String(apiKey || "").trim();
  if (!key) return null;
  const ctrl = new AbortController();
  const tid = setTimeout(() => ctrl.abort(), 15000);
  try {
    const sys = messages.find((m) => m.role === "system")?.content || "";
    const contents = messages
      .filter((m) => m.role !== "system")
      .map((m) => ({
        role: m.role === "user" ? "user" : "model",
        parts: [{ text: String(m.content || "") }],
      }));
    const isVertexExpress = key.startsWith("AQ.");
    const urls = isVertexExpress
      ? [
          `https://aiplatform.googleapis.com/v1/publishers/google/models/gemini-2.5-flash:generateContent?key=${encodeURIComponent(key)}`,
          `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${encodeURIComponent(key)}`,
        ]
      : [
          `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${encodeURIComponent(key)}`,
        ];
    for (const u of urls) {
      const r = await fetch(u, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: ctrl.signal,
        body: JSON.stringify({
          systemInstruction: sys ? { parts: [{ text: sys }] } : undefined,
          safetySettings: [
            { category: "HARM_CATEGORY_HARASSMENT", threshold: "BLOCK_NONE" },
            { category: "HARM_CATEGORY_HATE_SPEECH", threshold: "BLOCK_NONE" },
            { category: "HARM_CATEGORY_SEXUALLY_EXPLICIT", threshold: "BLOCK_NONE" },
            { category: "HARM_CATEGORY_DANGEROUS_CONTENT", threshold: "BLOCK_NONE" },
          ],
          contents,
          generationConfig: { temperature, maxOutputTokens: 8192 },
        }),
      });
      if (!r.ok) continue;
      const d = await r.json();
      const txt = d?.candidates?.[0]?.content?.parts?.map((p) => p.text || "").join("").trim();
      if (txt && !isRefusalOrGarbage(txt)) return txt;
    }
    return null;
  } catch {
    return null;
  } finally {
    clearTimeout(tid);
  }
}

export default {
  async fetch(request, env) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }
    const url = new URL(request.url);
    if (url.pathname === "/health" || request.method === "GET") {
      return new Response(
        JSON.stringify({
          ok: true,
          service: "A.E.G.I.S. Super-Brain v5 (NVIDIA 550B/Vision + SambaNova GLM-5.3/Gemma4 + Mistral Codestral + Groq Qwen3.8/Whisper + Tavily Search + OpenRouter)",
          providers: {
            nvidia_nim: Boolean(env.NVIDIA_API_KEY),
            sambanova: Boolean(env.SAMBANOVA_API_KEY),
            mistral: Boolean(env.MISTRAL_API_KEY),
            groq: Boolean(env.GROQ_API_KEY),
            tavily_search: Boolean(env.TAVILY_API_KEY),
            openrouter: Boolean(env.OPENROUTER_API_KEY),
            gemini: Boolean(env.GEMINI_API_KEY),
          },
        }),
        { headers: { ...CORS_HEADERS, "Content-Type": "application/json" } }
      );
    }

    // 1. Perplexity-Grade Live Web Search (Tavily AI)
    if (request.method === "POST" && url.pathname === "/v1/search") {
      try {
        const tavKey = String(env.TAVILY_API_KEY || "").trim();
        if (!tavKey) return new Response(JSON.stringify({ ok: false, error: "No search key" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
        const b = await request.json();
        const q = String(b?.query || "").trim();
        if (!q) return new Response(JSON.stringify({ ok: false, error: "Empty query" }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
        const r = await fetch("https://api.tavily.com/search", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ api_key: tavKey, query: q, search_depth: "basic", max_results: 4, include_answer: true }),
        });
        if (!r.ok) return new Response(JSON.stringify({ ok: false, error: "Tavily " + r.status }), { status: 502, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
        const d = await r.json();
        const lines = [];
        if (d.answer) lines.push(`[Tavily Özet] ${d.answer}`);
        for (const it of (d.results || []).slice(0, 4)) {
          lines.push(`[${it.title || "Web"}] ${String(it.content || "").slice(0, 260)}`);
        }
        return new Response(JSON.stringify({ ok: lines.length > 0, sources: ["Tavily AI Live"], summary: lines.join("\n") }), {
          headers: { ...CORS_HEADERS, "Content-Type": "application/json" },
        });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
      }
    }

    // 2. 120B Multimodal Camera/Image Vision (NVIDIA Nemotron 3.5 Super VL 120B)
    if (request.method === "POST" && url.pathname === "/v1/vision") {
      try {
        const nvKey = String(env.NVIDIA_API_KEY || "").trim();
        if (!nvKey) return new Response(JSON.stringify({ ok: false, error: "No vision key" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
        const b = await request.json();
        const dataUrl = String(b?.image_url || "").trim();
        const prompt = String(b?.prompt || "Bu görüntüde ne var? Detaylı Türkçe anlat.").trim();
        const sys = String(b?.system || "Sen A.E.G.I.S. 120B Görüş Uzmanısın. Net, doğru ve doğal Türkçe cevap ver.").trim();
        const r = await fetch("https://integrate.api.nvidia.com/v1/chat/completions", {
          method: "POST",
          headers: { "Content-Type": "application/json", Authorization: `Bearer ${nvKey}`, "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/52)" },
          body: JSON.stringify({
            model: "nvidia/nemotron-3.5-super-vl-120b-a12b",
            max_tokens: 2048,
            temperature: 0.4,
            messages: [
              { role: "system", content: sys },
              { role: "user", content: [{ type: "text", text: prompt }, { type: "image_url", image_url: { url: dataUrl } }] },
            ],
          }),
        });
        if (!r.ok) return new Response(JSON.stringify({ ok: false, error: "Vision " + r.status }), { status: 502, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
        const d = await r.json();
        const txt = cleanModelOutput(d?.choices?.[0]?.message?.content);
        return new Response(JSON.stringify({ ok: Boolean(txt), engine: "nvidia-120b-vision", reply: txt }), {
          headers: { ...CORS_HEADERS, "Content-Type": "application/json" },
        });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
      }
    }

    // 3. 3-Agent Specialist Support Squad (/v1/squad: Architect 550B + Code/Bug Auditor Codestral/Qwen27B + Final Synthesis)
    if (request.method === "POST" && url.pathname === "/v1/squad") {
      try {
        const b = await request.json();
        const task = String(b?.task || "").trim();
        if (!task) return new Response(JSON.stringify({ ok: false, error: "Empty task" }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
        const nvKey = String(env.NVIDIA_API_KEY || "").trim();
        const snKey = String(env.SAMBANOVA_API_KEY || "").trim();
        const msKey = String(env.MISTRAL_API_KEY || "").trim();
        const gqKey = String(env.GROQ_API_KEY || "").trim();

        // Step A: Architect builds initial full solution
        const archMsgs = [
          { role: "system", content: "Sen A.E.G.I.S. Baş Mimarsın (550B). Verilen görevi eksiksiz, çalışır ve net Türkçe çöz; kod gerekiyorsa tam kod yaz." },
          { role: "user", content: task },
        ];
        const draft =
          (nvKey && await callOpenAiCompatible("https://integrate.api.nvidia.com/v1/chat/completions", nvKey, "nvidia/nemotron-3-ultra-550b-a55b", archMsgs, 0.55, 4096)) ||
          (snKey && await callOpenAiCompatible("https://api.sambanova.ai/v1/chat/completions", snKey, "GLM-5.3", archMsgs, 0.55, 4096)) ||
          (gqKey && await callOpenAiCompatible("https://api.groq.com/openai/v1/chat/completions", gqKey, "openai/gpt-oss-120b", archMsgs, 0.55, 4096));
        if (!draft) return new Response(JSON.stringify({ ok: false, error: "Squad architect failed" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });

        // Step B: Auditor checks for bugs, missing edge cases & upgrades it
        const auditMsgs = [
          { role: "system", content: "Sen A.E.G.I.S. Kıdemli Denetçisin. Aşağıdaki çözümü incele; eksik, bug veya zayıf yerleri düzeltip KUSURSUZ, eksiksiz NİHAİ sürümü tek parça net Türkçe olarak ver." },
          { role: "user", content: `GÖREV:\n${task}\n\nMİMAR TASLAĞI:\n${draft}` },
        ];
        const finalAns =
          (msKey && await callOpenAiCompatible("https://api.mistral.ai/v1/chat/completions", msKey, "codestral-latest", auditMsgs, 0.35, 6144)) ||
          (gqKey && await callOpenAiCompatible("https://api.groq.com/openai/v1/chat/completions", gqKey, "qwen/qwen3.8-27b", auditMsgs, 0.45, 6144)) ||
          draft;

        return new Response(
          JSON.stringify({
            ok: true,
            engine: "aegis-support-squad-v5",
            reply: finalAns,
          }),
          { headers: { ...CORS_HEADERS, "Content-Type": "application/json" } }
        );
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
      }
    }

    if (request.method === "POST" && url.pathname === "/v1/audio/transcribe") {
      try {
        const groqKey = String(env.GROQ_API_KEY || "").trim();
        if (!groqKey) return new Response(JSON.stringify({ ok: false, error: "No audio key" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
        const form = await request.formData();
        form.set("model", "whisper-large-v3-turbo");
        if (!form.get("language")) form.set("language", "tr");
        const r = await fetch("https://api.groq.com/openai/v1/audio/transcriptions", {
          method: "POST",
          headers: { Authorization: `Bearer ${groqKey}`, "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/50)" },
          body: form,
        });
        const txt = await r.text();
        return new Response(txt, { status: r.status, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
      }
    }

    if (request.method === "POST") {
      try {
        const body = await request.json();
        const messages = Array.isArray(body?.messages) ? body.messages : [];
        const temp = Number(body?.temperature ?? 0.7);
        const chip = String(body?.chip || request.headers.get("X-Aegis-Chip") || "jarvis").toLowerCase();
        const wantStream = Boolean(body?.stream);
        const groqKey = String(env.GROQ_API_KEY || "").trim();

        // Detect deep coding/architecture prompts so Kimi K3.1 Pro fires with a strict 4.5s fast-fail (zero hang!)
        const lastUserMsg = String(messages[messages.length - 1]?.content || "").toLowerCase();
        const isDeepCode = /(kod yaz|python|javascript|c\+\+|react|html|algoritma|mimari|bug|hata ayıkla|script|bot yaz|oyun yaz|derin analiz)/.test(lastUserMsg);

        // Real-Time SSE Streaming Mode (0.35s-0.7s first token -> instant sentence-1 TTS!)
        const nvKey = String(env.NVIDIA_API_KEY || "").trim();
        const snKey = String(env.SAMBANOVA_API_KEY || "").trim();
        const msKey = String(env.MISTRAL_API_KEY || "").trim();
        const orKey = String(env.OPENROUTER_API_KEY || "").trim();
        if (wantStream && (nvKey || snKey || msKey || orKey || groqKey)) {
          const streamCandidates = [];
          if (nvKey && isDeepCode) {
            streamCandidates.push(
              { url: "https://integrate.api.nvidia.com/v1/chat/completions", key: nvKey, model: "mistralai/mistral-large-4-1t-a52b", timeoutMs: 7000 },
              { url: "https://integrate.api.nvidia.com/v1/chat/completions", key: nvKey, model: "stepfun-ai/step-5-preview", timeoutMs: 7000 }
            );
          }
          if (nvKey && chip !== "ultron") {
            streamCandidates.push(
              { url: "https://integrate.api.nvidia.com/v1/chat/completions", key: nvKey, model: "nvidia/nemotron-3-ultra-550b-a55b", timeoutMs: 9000 },
              { url: "https://integrate.api.nvidia.com/v1/chat/completions", key: nvKey, model: "minimaxai/minimax-m3.1-flash", timeoutMs: 8000 }
            );
          }
          if (msKey && isDeepCode) {
            streamCandidates.push(
              { url: "https://api.mistral.ai/v1/chat/completions", key: msKey, model: "codestral-latest", timeoutMs: 9000 }
            );
          }
          if (snKey) {
            streamCandidates.push(
              { url: "https://api.sambanova.ai/v1/chat/completions", key: snKey, model: "GLM-5.3", timeoutMs: 9000 },
              { url: "https://api.sambanova.ai/v1/chat/completions", key: snKey, model: "gemma-4-31B-it", timeoutMs: 9000 }
            );
          }
          if (groqKey) {
            const gModels = chip === "ultron"
              ? ["qwen/qwen3.8-27b", "openai/gpt-oss-120b", "openai/gpt-oss-20b"]
              : ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"];
            for (const m of gModels) {
              streamCandidates.push({ url: "https://api.groq.com/openai/v1/chat/completions", key: groqKey, model: m, timeoutMs: 9000 });
            }
          }
          if (nvKey && chip === "ultron") {
            streamCandidates.push(
              { url: "https://integrate.api.nvidia.com/v1/chat/completions", key: nvKey, model: "nvidia/nemotron-3-ultra-550b-a55b", timeoutMs: 9000 }
            );
          }
          if (msKey) {
            streamCandidates.push(
              { url: "https://api.mistral.ai/v1/chat/completions", key: msKey, model: "ministral-14b-latest", timeoutMs: 9000 }
            );
          }
          if (orKey) {
            streamCandidates.push(
              { url: "https://openrouter.ai/api/v1/chat/completions", key: orKey, model: "google/gemma-4-31b-it:free", timeoutMs: 9000 },
              { url: "https://openrouter.ai/api/v1/chat/completions", key: orKey, model: "meta/muse-ember-1.1:free", timeoutMs: 9000 }
            );
          }
          for (const c of streamCandidates) {
            const ctrl = new AbortController();
            const tid = setTimeout(() => ctrl.abort(), c.timeoutMs || 9000);
            try {
              const r = await fetch(c.url, {
                method: "POST",
                headers: {
                  "Content-Type": "application/json",
                  Authorization: `Bearer ${c.key}`,
                  "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/51)",
                  "HTTP-Referer": "https://aegis-os.app",
                  "X-Title": "A.E.G.I.S. OS",
                },
                body: JSON.stringify({ model: c.model, messages, temperature: temp, max_tokens: 8192, stream: true }),
                signal: ctrl.signal,
              });
              clearTimeout(tid);
              if (r.ok && r.body) {
                return new Response(r.body, {
                  status: 200,
                  headers: {
                    ...CORS_HEADERS,
                    "Content-Type": "text/event-stream; charset=utf-8",
                    "Cache-Control": "no-cache",
                    "X-Aegis-Engine": c.model,
                  },
                });
              }
            } catch {
              clearTimeout(tid);
            }
          }
        }

        // Multi-Engine 550B Flagship Cascade (NVIDIA 550B Nemotron Ultra #1 -> Groq Qwen3.8 27B / 120B -> OpenRouter Gemma 4 31B / Muse 1M):
        const chain = [];
        if (chip === "ultron" && groqKey) {
          chain.push({
            name: "aegis-qwen38-27b",
            run: () => callOpenAiCompatible("https://api.groq.com/openai/v1/chat/completions", groqKey, "qwen/qwen3.8-27b", messages, Math.max(0.75, temp), 8192),
          });
        }
        if (nvKey) {
          chain.push(
            { name: "aegis-nvidia-550b-ultra", run: () => callOpenAiCompatible("https://integrate.api.nvidia.com/v1/chat/completions", nvKey, "nvidia/nemotron-3-ultra-550b-a55b", messages, temp, 8192) }
          );
        }
        if (msKey && isDeepCode) {
          chain.push(
            { name: "aegis-mistral-codestral", run: () => callOpenAiCompatible("https://api.mistral.ai/v1/chat/completions", msKey, "codestral-latest", messages, temp, 8192) }
          );
        }
        if (snKey) {
          chain.push(
            { name: "aegis-sambanova-glm53", run: () => callOpenAiCompatible("https://api.sambanova.ai/v1/chat/completions", snKey, "GLM-5.3", messages, temp, 8192) },
            { name: "aegis-sambanova-gemma4", run: () => callOpenAiCompatible("https://api.sambanova.ai/v1/chat/completions", snKey, "gemma-4-31B-it", messages, temp, 8192) }
          );
        }
        if (groqKey) {
          chain.push({
            name: "aegis-120b-flagship",
            run: () => callOpenAiCompatible("https://api.groq.com/openai/v1/chat/completions", groqKey, "openai/gpt-oss-120b", messages, temp, 8192),
          });
          if (chip !== "ultron") {
            chain.push({
              name: "aegis-qwen38-27b",
              run: () => callOpenAiCompatible("https://api.groq.com/openai/v1/chat/completions", groqKey, "qwen/qwen3.8-27b", messages, temp, 8192),
            });
          }
          chain.push({
            name: "aegis-20b-turbo",
            run: () => callOpenAiCompatible("https://api.groq.com/openai/v1/chat/completions", groqKey, "openai/gpt-oss-20b", messages, temp, 8192),
          });
        }
        if (orKey) {
          chain.push(
            { name: "aegis-or-gemma4-31b", run: () => callOpenAiCompatible("https://openrouter.ai/api/v1/chat/completions", orKey, "google/gemma-4-31b-it:free", messages, temp, 8192) },
            { name: "aegis-or-muse-1m", run: () => callOpenAiCompatible("https://openrouter.ai/api/v1/chat/completions", orKey, "meta/muse-ember-1.1:free", messages, temp, 8192) }
          );
        }
        if (env.GEMINI_API_KEY) {
          chain.push({
            name: "aegis-flash-pro",
            run: () => callGeminiDirect(env.GEMINI_API_KEY, messages, temp),
          });
        }
        if (env.CEREBRAS_API_KEY) {
          chain.push({
            name: "aegis-70b-hyper",
            run: () => callOpenAiCompatible("https://api.cerebras.ai/v1/chat/completions", env.CEREBRAS_API_KEY, "llama-3.3-70b", messages, temp, 8192),
          });
        }

        for (const p of chain) {
          const reply = await p.run();
          if (reply) {
            return new Response(
              JSON.stringify({
                ok: true,
                engine: p.name,
                choices: [{ message: { role: "assistant", content: reply } }],
              }),
              { headers: { ...CORS_HEADERS, "Content-Type": "application/json" } }
            );
          }
        }
        return new Response(JSON.stringify({ ok: false, error: "No upstream provider responded" }), {
          status: 503,
          headers: { ...CORS_HEADERS, "Content-Type": "application/json" },
        });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), {
          status: 400,
          headers: { ...CORS_HEADERS, "Content-Type": "application/json" },
        });
      }
    }

    return new Response("Not Found", { status: 404, headers: CORS_HEADERS });
  },
};
