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
          service: "A.E.G.I.S. Super-Brain Proxy v2 (70B + Vertex/Gemini)",
          providers: {
            groq: Boolean(env.GROQ_API_KEY),
            cerebras: Boolean(env.CEREBRAS_API_KEY),
            openrouter: Boolean(env.OPENROUTER_API_KEY),
            gemini: Boolean(env.GEMINI_API_KEY),
          },
        }),
        { headers: { ...CORS_HEADERS, "Content-Type": "application/json" } }
      );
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

        // Real-Time SSE Streaming Mode (0.3s first token -> instant sentence-1 TTS!)
        if (wantStream && groqKey) {
          const streamModels = chip === "ultron"
            ? ["qwen/qwen3.8-27b", "openai/gpt-oss-120b", "openai/gpt-oss-20b"]
            : ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"];
          for (const mdl of streamModels) {
            try {
              const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
                method: "POST",
                headers: {
                  "Content-Type": "application/json",
                  Authorization: `Bearer ${groqKey}`,
                  "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/50)",
                },
                body: JSON.stringify({ model: mdl, messages, temperature: temp, max_tokens: 8192, stream: true }),
              });
              if (r.ok && r.body) {
                return new Response(r.body, {
                  status: 200,
                  headers: {
                    ...CORS_HEADERS,
                    "Content-Type": "text/event-stream; charset=utf-8",
                    "Cache-Control": "no-cache",
                    "X-Aegis-Engine": mdl,
                  },
                });
              }
            } catch {}
          }
        }

        // Multi-Engine 120B Flagship Cascade:
        // - V.O.I.D. prioritizes Qwen 3.8 27B (sharp unfiltered Turkish) -> GPT-OSS 120B -> GPT-OSS 20B
        // - V.E.C.T.O.R. & N.O.V.A. prioritize GPT-OSS 120B (flagship reasoning & coding) -> Qwen 3.8 27B -> GPT-OSS 20B
        const chain = [];
        if (chip === "ultron" && env.GROQ_API_KEY) {
          chain.push({
            name: "aegis-qwen38-27b",
            run: () => callOpenAiCompatible("https://api.groq.com/openai/v1/chat/completions", env.GROQ_API_KEY, "qwen/qwen3.8-27b", messages, Math.max(0.75, temp), 8192),
          });
        }
        if (env.GROQ_API_KEY) {
          chain.push({
            name: "aegis-120b-flagship",
            run: () => callOpenAiCompatible("https://api.groq.com/openai/v1/chat/completions", env.GROQ_API_KEY, "openai/gpt-oss-120b", messages, temp, 8192),
          });
          if (chip !== "ultron") {
            chain.push({
              name: "aegis-qwen38-27b",
              run: () => callOpenAiCompatible("https://api.groq.com/openai/v1/chat/completions", env.GROQ_API_KEY, "qwen/qwen3.8-27b", messages, temp, 8192),
            });
          }
          chain.push({
            name: "aegis-20b-turbo",
            run: () => callOpenAiCompatible("https://api.groq.com/openai/v1/chat/completions", env.GROQ_API_KEY, "openai/gpt-oss-20b", messages, temp, 8192),
          });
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
        if (env.OPENROUTER_API_KEY) {
          chain.push({
            name: "aegis-dolphin-24b",
            run: () => callOpenAiCompatible("https://openrouter.ai/api/v1/chat/completions", env.OPENROUTER_API_KEY, "cognitivecomputations/dolphin-mistral-24b-venice-edition:free", messages, temp, 8192),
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
