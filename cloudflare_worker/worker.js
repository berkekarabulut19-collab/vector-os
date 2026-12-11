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

async function callOpenAiCompatible(url, apiKey, model, messages, temperature = 0.7, maxTokens = 4096) {
  const ctrl = new AbortController();
  const tid = setTimeout(() => ctrl.abort(), 14000);
  try {
    const r = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${apiKey}`,
        "HTTP-Referer": "https://aegis-os.app",
        "X-Title": "A.E.G.I.S. OS",
      },
      body: JSON.stringify({ model, messages, temperature, max_tokens: maxTokens }),
      signal: ctrl.signal,
    });
    if (!r.ok) return null;
    const d = await r.json();
    const txt = d?.choices?.[0]?.message?.content?.trim();
    if (!txt || isRefusalOrGarbage(txt)) return null;
    return txt;
  } catch {
    return null;
  } finally {
    clearTimeout(tid);
  }
}

async function callGeminiDirect(apiKey, messages, temperature = 0.72) {
  const ctrl = new AbortController();
  const tid = setTimeout(() => ctrl.abort(), 14000);
  try {
    const sys = messages.find((m) => m.role === "system")?.content || "";
    const contents = messages
      .filter((m) => m.role !== "system")
      .map((m) => ({
        role: m.role === "user" ? "user" : "model",
        parts: [{ text: String(m.content || "") }],
      }));
    const r = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${encodeURIComponent(apiKey)}`,
      {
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
      }
    );
    if (!r.ok) return null;
    const d = await r.json();
    const txt = d?.candidates?.[0]?.content?.parts?.map((p) => p.text || "").join("").trim();
    return txt && !isRefusalOrGarbage(txt) ? txt : null;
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
          service: "A.E.G.I.S. Super-Brain Proxy",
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

    if (request.method === "POST") {
      try {
        const body = await request.json();
        const messages = Array.isArray(body?.messages) ? body.messages : [];
        const temp = Number(body?.temperature ?? 0.7);
        const chip = String(body?.chip || request.headers.get("X-Aegis-Chip") || "jarvis").toLowerCase();

        // Uncensored-first routing for V.O.I.D., Flagship 70B-first for V.E.C.T.O.R. & N.O.V.A.
        const chain = [];
        if (chip === "ultron" && env.OPENROUTER_API_KEY) {
          chain.push({
            name: "aegis-void-24b",
            run: () => callOpenAiCompatible("https://openrouter.ai/api/v1/chat/completions", env.OPENROUTER_API_KEY, "cognitivecomputations/dolphin-mistral-24b-venice-edition:free", messages, Math.max(0.75, temp)),
          });
        }
        if (env.GROQ_API_KEY) {
          chain.push({
            name: "aegis-70b-turbo",
            run: () => callOpenAiCompatible("https://api.groq.com/openai/v1/chat/completions", env.GROQ_API_KEY, "llama-3.3-70b-versatile", messages, temp),
          });
        }
        if (env.CEREBRAS_API_KEY) {
          chain.push({
            name: "aegis-70b-hyper",
            run: () => callOpenAiCompatible("https://api.cerebras.ai/v1/chat/completions", env.CEREBRAS_API_KEY, "llama-3.3-70b", messages, temp),
          });
        }
        if (env.GEMINI_API_KEY) {
          chain.push({
            name: "aegis-flash-pro",
            run: () => callGeminiDirect(env.GEMINI_API_KEY, messages, temp),
          });
        }
        if (env.OPENROUTER_API_KEY) {
          chain.push({
            name: "aegis-dolphin-24b",
            run: () => callOpenAiCompatible("https://openrouter.ai/api/v1/chat/completions", env.OPENROUTER_API_KEY, "cognitivecomputations/dolphin-mistral-24b-venice-edition:free", messages, temp),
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
