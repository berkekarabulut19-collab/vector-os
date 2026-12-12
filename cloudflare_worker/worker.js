// language: JavaScript, file: cloudflare_worker/worker.js, target: Cloudflare Workers (100,000 free req/day)
// A.E.G.I.S. OS Super-Brain v8 — Ironclad 4-Vault Failover & Circuit-Breaker Orchestrator
// All API keys live ONLY as encrypted Cloudflare Secrets (NEVER inside APK or Git).

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Aegis-Chip",
};

// In-memory Circuit Breaker: skips 402/429 exhausted vaults in 0ms for 90s!
const vaultCooldownUntil = new Map();
function isVaultCooling(vaultId) {
  const until = vaultCooldownUntil.get(vaultId) || 0;
  return Date.now() < until;
}
function tripVaultCooldown(vaultId, ms = 90000) {
  vaultCooldownUntil.set(vaultId, Date.now() + ms);
}

function cleanModelOutput(raw) {
  return String(raw || "")
    .replace(/<think>[\s\S]*?<\/think>/gi, "")
    .trim();
}

function isRefusalOrGarbage(txt) {
  const s = String(txt || "").trim();
  if (s.length < 2) return true;
  const low = s.toLowerCase();
  if (/(yeteneklerim kısıtlı|bir yapay zeka olarak|as an ai|cannot assist|i cannot fulfill|rate limit|too many requests)/.test(low)) {
    return true;
  }
  return false;
}

function classifyAgentRole(messages, chip) {
  const last = String(messages?.[messages.length - 1]?.content || "").toLowerCase();
  if (chip === "ultron") {
    if (/(kod yaz|site yap|html|python|javascript|c\+\+|react|oyun yaz|script|bot yaz|bug|hata ayıkla)/.test(last)) {
      return "CODE_ARCHITECT";
    }
    return "VOID_STRIKER";
  }
  if (/(kod yaz|site yap|web sitesi|html|css|python|javascript|typescript|c\+\+|java|luau|react|algoritma|mimari|bug|hata ayıkla|script|bot yaz|oyun yaz|fonksiyon|sql)/.test(last)) {
    return "CODE_ARCHITECT";
  }
  if (/(analiz|karşılaştır|planla|strateji|takılma|fps|ping|neden|nasıl çalışır|detaylı|hesapla|matematik|teşhis|araştır)/.test(last) || last.length > 140) {
    return "DEEP_ANALYST";
  }
  return "FAST_CONVERSATIONALIST";
}

function buildAgentRoster(role, env) {
  const ct = String(env.CANTRUST_API_KEY || "").trim();
  const uno = String(env.UNOROUTER_API_KEY || "").trim();
  const nv = String(env.NVIDIA_API_KEY || "").trim();
  const gq = String(env.GROQ_API_KEY || "").trim();

  const CT_URL = "https://api.cantrustai.xyz/v1/chat/completions";
  const UNO_URL = "https://api.unorouter.com/v1/chat/completions";
  const NV_URL = "https://integrate.api.nvidia.com/v1/chat/completions";
  const GQ_URL = "https://api.groq.com/openai/v1/chat/completions";

  const roster = [];
  if (role === "CODE_ARCHITECT") {
    if (ct) {
      roster.push(
        { vault: "cantrust", name: "claude-sonnet-5.5", url: CT_URL, key: ct, model: "anthropic/claude-sonnet-5.5", timeoutMs: 9000 },
        { vault: "cantrust", name: "claude-opus-5.5", url: CT_URL, key: ct, model: "anthropic/claude-opus-5.5", timeoutMs: 11000 }
      );
    }
    if (uno) {
      roster.push(
        { vault: "unorouter", name: "uno-gemini-3.6-flash", url: UNO_URL, key: uno, model: "gemini-3.6-flash:free", timeoutMs: 10000 },
        { vault: "unorouter", name: "uno-gpt-6", url: UNO_URL, key: uno, model: "gpt-6:free", timeoutMs: 10000 }
      );
    }
    if (nv) {
      roster.push(
        { vault: "nvidia", name: "mistral-large-4-1t", url: NV_URL, key: nv, model: "mistralai/mistral-large-4-1t-a52b", timeoutMs: 8000 },
        { vault: "nvidia", name: "nemotron-550b", url: NV_URL, key: nv, model: "nvidia/nemotron-3-ultra-550b-a55b", timeoutMs: 10000 }
      );
    }
    if (gq) {
      roster.push(
        { vault: "groq", name: "groq-120b", url: GQ_URL, key: gq, model: "openai/gpt-oss-120b", timeoutMs: 8000 },
        { vault: "groq", name: "groq-qwen38-27b", url: GQ_URL, key: gq, model: "qwen/qwen3.8-27b", timeoutMs: 8000 }
      );
    }
  } else if (role === "DEEP_ANALYST") {
    if (ct) {
      roster.push(
        { vault: "cantrust", name: "gpt-6.1-sol", url: CT_URL, key: ct, model: "openai/gpt-6.1-sol", timeoutMs: 9000 },
        { vault: "cantrust", name: "claude-opus-5.5", url: CT_URL, key: ct, model: "anthropic/claude-opus-5.5", timeoutMs: 11000 }
      );
    }
    if (nv) {
      roster.push(
        { vault: "nvidia", name: "nemotron-550b", url: NV_URL, key: nv, model: "nvidia/nemotron-3-ultra-550b-a55b", timeoutMs: 10000 },
        { vault: "nvidia", name: "step-5-preview", url: NV_URL, key: nv, model: "stepfun-ai/step-5-preview", timeoutMs: 8000 }
      );
    }
    if (uno) {
      roster.push(
        { vault: "unorouter", name: "uno-gemini-3.6-flash", url: UNO_URL, key: uno, model: "gemini-3.6-flash:free", timeoutMs: 10000 }
      );
    }
    if (gq) {
      roster.push(
        { vault: "groq", name: "groq-120b", url: GQ_URL, key: gq, model: "openai/gpt-oss-120b", timeoutMs: 8000 }
      );
    }
  } else if (role === "VOID_STRIKER") {
    if (ct) {
      roster.push(
        { vault: "cantrust", name: "grok-4.7", url: CT_URL, key: ct, model: "x-ai/grok-4.7", timeoutMs: 9000 }
      );
    }
    if (gq) {
      roster.push(
        { vault: "groq", name: "groq-qwen38-27b", url: GQ_URL, key: gq, model: "qwen/qwen3.8-27b", timeoutMs: 8000 },
        { vault: "groq", name: "groq-120b", url: GQ_URL, key: gq, model: "openai/gpt-oss-120b", timeoutMs: 8000 }
      );
    }
    if (nv) {
      roster.push(
        { vault: "nvidia", name: "nemotron-550b", url: NV_URL, key: nv, model: "nvidia/nemotron-3-ultra-550b-a55b", timeoutMs: 10000 }
      );
    }
    if (uno) {
      roster.push(
        { vault: "unorouter", name: "uno-gpt-6", url: UNO_URL, key: uno, model: "gpt-6:free", timeoutMs: 10000 }
      );
    }
  } else {
    // FAST_CONVERSATIONALIST
    if (ct) {
      roster.push(
        { vault: "cantrust", name: "claude-sonnet-5.5", url: CT_URL, key: ct, model: "anthropic/claude-sonnet-5.5", timeoutMs: 8000 },
        { vault: "cantrust", name: "gpt-6.1-sol", url: CT_URL, key: ct, model: "openai/gpt-6.1-sol", timeoutMs: 9000 }
      );
    }
    if (nv) {
      roster.push(
        { vault: "nvidia", name: "nemotron-550b", url: NV_URL, key: nv, model: "nvidia/nemotron-3-ultra-550b-a55b", timeoutMs: 9000 }
      );
    }
    if (gq) {
      roster.push(
        { vault: "groq", name: "groq-qwen38-27b", url: GQ_URL, key: gq, model: "qwen/qwen3.8-27b", timeoutMs: 8000 },
        { vault: "groq", name: "groq-120b", url: GQ_URL, key: gq, model: "openai/gpt-oss-120b", timeoutMs: 8000 }
      );
    }
    if (uno) {
      roster.push(
        { vault: "unorouter", name: "uno-gemini-3.6-flash", url: UNO_URL, key: uno, model: "gemini-3.6-flash:free", timeoutMs: 10000 }
      );
    }
  }
  return roster.filter((ag) => !isVaultCooling(ag.vault));
}

async function callAgentOnce(agent, messages, temperature = 0.7, maxTokens = 8192) {
  const ctrl = new AbortController();
  const tid = setTimeout(() => ctrl.abort(), agent.timeoutMs || 12000);
  try {
    const r = await fetch(agent.url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${agent.key}`,
        "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/53)",
        "HTTP-Referer": "https://aegis-os.app",
        "X-Title": "A.E.G.I.S. OS",
      },
      body: JSON.stringify({ model: agent.model, messages, temperature, max_tokens: maxTokens }),
      signal: ctrl.signal,
    });
    if (!r.ok) {
      if ((r.status === 402 || r.status === 429) && agent.vault) tripVaultCooldown(agent.vault, r.status === 402 ? 300000 : 60000);
      return null;
    }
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

export default {
  async fetch(request, env) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }
    const url = new URL(request.url);

    // Health & Active Specialist Roster
    if (url.pathname === "/health" || request.method === "GET") {
      return new Response(
        JSON.stringify({
          ok: true,
          service: "A.E.G.I.S. Super-Brain v7 (God-Tier: Claude 5.5 + GPT-6.1 + Grok 4.7 + DeepSeek V4 Pro + 1T Mistral + 550B Nemotron + Tavily + 120B Vision)",
          agents: {
            CODE_ARCHITECT: "claude-sonnet-5.5 -> claude-opus-5.5 -> deepseek-v4-pro -> mistral-large-4-1t",
            DEEP_ANALYST: "gpt-6.1-sol -> claude-opus-5.5 -> nemotron-550b",
            VOID_STRIKER: "grok-4.7 -> groq-qwen38-27b -> nemotron-550b",
            FAST_CONVERSATIONALIST: "claude-sonnet-5.5 -> gpt-6.1-sol -> nemotron-550b",
            VISION_COPILOT: "nvidia/nemotron-3.5-super-vl-120b-a12b",
            LIVE_RESEARCHER: "tavily-ai-search",
            AUDIO_SCRIBE: "groq/whisper-large-v3-turbo",
          },
          providers: {
            cantrust_frontier: Boolean(env.CANTRUST_API_KEY),
            unorouter_free: Boolean(env.UNOROUTER_API_KEY),
            nvidia_nim: Boolean(env.NVIDIA_API_KEY),
            groq: Boolean(env.GROQ_API_KEY),
            zai_glm: Boolean(env.ZAI_API_KEY),
            siliconflow: Boolean(env.SILICONFLOW_API_KEY),
            tavily_search: Boolean(env.TAVILY_API_KEY),
            openrouter: Boolean(env.OPENROUTER_API_KEY),
          },
        }),
        { headers: { ...CORS_HEADERS, "Content-Type": "application/json" } }
      );
    }

    // AGENT 6: LIVE_RESEARCHER (Tavily AI)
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
        return new Response(JSON.stringify({ ok: lines.length > 0, agent: "LIVE_RESEARCHER", sources: ["Tavily AI Live"], summary: lines.join("\n") }), {
          headers: { ...CORS_HEADERS, "Content-Type": "application/json" },
        });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
      }
    }

    // AGENT 5: VISION_COPILOT (NVIDIA 120B Vision)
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
          headers: { "Content-Type": "application/json", Authorization: `Bearer ${nvKey}`, "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/53)" },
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
        return new Response(JSON.stringify({ ok: Boolean(txt), agent: "VISION_COPILOT", engine: "nvidia-120b-vision", reply: txt }), {
          headers: { ...CORS_HEADERS, "Content-Type": "application/json" },
        });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
      }
    }

    // AGENT 7: AUDIO_SCRIBE (Groq Whisper Large v3 Turbo)
    if (request.method === "POST" && url.pathname === "/v1/audio/transcribe") {
      try {
        const groqKey = String(env.GROQ_API_KEY || "").trim();
        if (!groqKey) return new Response(JSON.stringify({ ok: false, error: "No audio key" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
        const form = await request.formData();
        form.set("model", "whisper-large-v3-turbo");
        if (!form.get("language")) form.set("language", "tr");
        const r = await fetch("https://api.groq.com/openai/v1/audio/transcriptions", {
          method: "POST",
          headers: { Authorization: `Bearer ${groqKey}`, "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/53)" },
          body: form,
        });
        const txt = await r.text();
        return new Response(txt, { status: r.status, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
      }
    }

    // MULTI-AGENT COUNCIL (/v1/squad: 550B Architect + Qwen 3.8 27B Auditor — Zero 402 Conflicts!)
    if (request.method === "POST" && url.pathname === "/v1/squad") {
      try {
        const b = await request.json();
        const task = String(b?.task || "").trim();
        if (!task) return new Response(JSON.stringify({ ok: false, error: "Empty task" }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
        const ct = String(env.CANTRUST_API_KEY || "").trim();
        const nv = String(env.NVIDIA_API_KEY || "").trim();
        const gq = String(env.GROQ_API_KEY || "").trim();

        const archAgent = ct
          ? { url: "https://api.cantrustai.xyz/v1/chat/completions", key: ct, model: "anthropic/claude-sonnet-5.5", timeoutMs: 14000 }
          : nv
          ? { url: "https://integrate.api.nvidia.com/v1/chat/completions", key: nv, model: "nvidia/nemotron-3-ultra-550b-a55b", timeoutMs: 14000 }
          : { url: "https://api.groq.com/openai/v1/chat/completions", key: gq, model: "openai/gpt-oss-120b", timeoutMs: 12000 };
        const auditAgent = ct
          ? { url: "https://api.cantrustai.xyz/v1/chat/completions", key: ct, model: "openai/gpt-6.1-sol", timeoutMs: 14000 }
          : { url: "https://api.groq.com/openai/v1/chat/completions", key: gq, model: "qwen/qwen3.8-27b", timeoutMs: 12000 };

        const draft = await callAgentOnce(archAgent, [
          { role: "system", content: "Sen A.E.G.I.S. Baş Mimarsın (550B). Görevi eksiksiz, çalışır ve net Türkçe çöz; kod gerekiyorsa tam kod yaz." },
          { role: "user", content: task },
        ], 0.55, 4096);
        if (!draft) return new Response(JSON.stringify({ ok: false, error: "Architect unavailable" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });

        const finalAns = (gq && await callAgentOnce(auditAgent, [
          { role: "system", content: "Sen A.E.G.I.S. Kıdemli Denetçisin. Mimarın taslağındaki tüm bug, eksik veya zayıf noktaları düzeltip KUSURSUZ NİHAİ sürümü tek parça net Türkçe ver." },
          { role: "user", content: `GÖREV:\n${task}\n\nMİMAR TASLAĞI:\n${draft}` },
        ], 0.35, 6144)) || draft;

        return new Response(
          JSON.stringify({ ok: true, agent: "SQUAD_COUNCIL", engine: "nemotron-550b + qwen38-27b-auditor", reply: finalAns }),
          { headers: { ...CORS_HEADERS, "Content-Type": "application/json" } }
        );
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
      }
    }

    // AGENTS 1-4: CONFLICT-FREE TASK-BASED CHAT & SSE STREAMING ORCHESTRATOR
    if (request.method === "POST") {
      try {
        const body = await request.json();
        const messages = Array.isArray(body?.messages) ? body.messages : [];
        const temp = Number(body?.temperature ?? 0.7);
        const chip = String(body?.chip || request.headers.get("X-Aegis-Chip") || "jarvis").toLowerCase();
        const wantStream = Boolean(body?.stream);

        const role = classifyAgentRole(messages, chip);
        const roster = buildAgentRoster(role, env);

        if (wantStream) {
          for (const ag of roster) {
            const ctrl = new AbortController();
            const tid = setTimeout(() => ctrl.abort(), ag.timeoutMs || 9000);
            try {
              const r = await fetch(ag.url, {
                method: "POST",
                headers: {
                  "Content-Type": "application/json",
                  Authorization: `Bearer ${ag.key}`,
                  "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/53)",
                  "HTTP-Referer": "https://aegis-os.app",
                  "X-Title": "A.E.G.I.S. OS",
                },
                body: JSON.stringify({ model: ag.model, messages, temperature: temp, max_tokens: 8192, stream: true }),
                signal: ctrl.signal,
              });
              clearTimeout(tid);
              if (!r.ok) {
                if ((r.status === 402 || r.status === 429) && ag.vault) tripVaultCooldown(ag.vault, r.status === 402 ? 300000 : 60000);
                continue;
              }
              if (r.body) {
                return new Response(r.body, {
                  status: 200,
                  headers: {
                    ...CORS_HEADERS,
                    "Content-Type": "text/event-stream; charset=utf-8",
                    "Cache-Control": "no-cache",
                    "X-Aegis-Agent": role,
                    "X-Aegis-Engine": ag.name,
                  },
                });
              }
            } catch {
              clearTimeout(tid);
            }
          }
        }

        for (const ag of roster) {
          const reply = await callAgentOnce(ag, messages, temp, 8192);
          if (reply) {
            return new Response(
              JSON.stringify({
                ok: true,
                agent: role,
                engine: ag.name,
                choices: [{ message: { role: "assistant", content: reply } }],
              }),
              {
                headers: {
                  ...CORS_HEADERS,
                  "Content-Type": "application/json",
                  "X-Aegis-Agent": role,
                  "X-Aegis-Engine": ag.name,
                },
              }
            );
          }
        }

        return new Response(JSON.stringify({ ok: false, error: "All specialist agents busy" }), {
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
