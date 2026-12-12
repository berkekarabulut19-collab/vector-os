// language: JavaScript, file: cloudflare_worker/worker.js, target: Cloudflare Workers (100,000 free req/day)
// A.E.G.I.S. OS Super-Brain v10 — 8-Vault Rescued Multi-Key Failover & Circuit-Breaker Orchestrator
// All API keys live ONLY as encrypted Cloudflare Secrets (NEVER inside APK or Git).

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Aegis-Chip",
};

// In-memory Circuit Breaker: skips 402/429 exhausted vaults in 0ms!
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

function splitKeys(raw) {
  return String(raw || "")
    .split(/[,\n\s]+/)
    .map((s) => s.trim())
    .filter(Boolean);
}

function buildAgentRoster(role, env) {
  const ctKeys = splitKeys(env.CANTRUST_API_KEY);
  const unoKeys = splitKeys(env.UNOROUTER_API_KEY);
  const nvKeys = splitKeys(env.NVIDIA_API_KEY);
  const gqKeys = splitKeys(env.GROQ_API_KEY);
  const gmKeys = splitKeys(env.GEMINI_API_KEY);
  const zaiKeys = splitKeys(env.ZAI_API_KEY);
  const sbKeys = splitKeys(env.SAMBANOVA_API_KEY);
  const orKeys = splitKeys(env.OPENROUTER_API_KEY);

  const CT_URL = "https://api.cantrustai.xyz/v1/chat/completions";
  const UNO_URL = "https://api.unorouter.com/v1/chat/completions";
  const NV_URL = "https://integrate.api.nvidia.com/v1/chat/completions";
  const GQ_URL = "https://api.groq.com/openai/v1/chat/completions";
  const GM_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions";
  const ZAI_URL = "https://api.z.ai/api/paas/v4/chat/completions";
  const SB_URL = "https://api.sambanova.ai/v1/chat/completions";
  const OR_URL = "https://openrouter.ai/api/v1/chat/completions";

  const roster = [];
  const pushPool = (prefix, keys, name, url, model, timeoutMs, extraBody = null) => {
    keys.forEach((k, idx) => {
      roster.push({
        vault: `${prefix}_${idx}`,
        name: keys.length > 1 ? `${name}#${idx + 1}` : name,
        url,
        key: k,
        model,
        timeoutMs,
        extraBody,
      });
    });
  };

  if (role === "CODE_ARCHITECT") {
    pushPool("ct_paid", ctKeys, "claude-sonnet-5.5", CT_URL, "anthropic/claude-sonnet-5.5", 9000);
    pushPool("ct_free", ctKeys, "ct-deepseek-v4-flash", CT_URL, "deepseek/deepseek-v4-flash", 8000);
    pushPool("ct_free", ctKeys, "ct-claude-haiku-5.5", CT_URL, "anthropic/claude-haiku-5.5", 8000);
    pushPool("nv", nvKeys, "mistral-large-4-1t", NV_URL, "mistralai/mistral-large-4-1t-a52b", 8500);
    pushPool("nv", nvKeys, "nemotron-550b", NV_URL, "nvidia/nemotron-3-ultra-550b-a55b", 10000);
    pushPool("uno", unoKeys, "uno-gemini-3.6-flash", UNO_URL, "gemini-3.6-flash:free", 10000);
    pushPool("gq", gqKeys, "groq-120b", GQ_URL, "openai/gpt-oss-120b", 8000);
    pushPool("gm", gmKeys, "gemini-3-flash", GM_URL, "gemini-3-flash-preview", 9000);
    pushPool("zai", zaiKeys, "zai-glm-4.7-flash", ZAI_URL, "glm-4.7-flash", 9000, { thinking: { type: "disabled" } });
    pushPool("sb", sbKeys, "samba-gemma-4-31b", SB_URL, "gemma-4-31B-it", 9000);
    pushPool("or", orKeys, "or-muse-ember-1.1", OR_URL, "meta/muse-ember-1.1:free", 9000);
  } else if (role === "DEEP_ANALYST") {
    pushPool("ct_paid", ctKeys, "claude-sonnet-5.5", CT_URL, "anthropic/claude-sonnet-5.5", 9000);
    pushPool("nv", nvKeys, "nemotron-550b", NV_URL, "nvidia/nemotron-3-ultra-550b-a55b", 10000);
    pushPool("ct_free", ctKeys, "ct-gemini-3.8-flash", CT_URL, "google/gemini-3.8-flash", 9000);
    pushPool("ct_free", ctKeys, "ct-deepseek-v4-flash", CT_URL, "deepseek/deepseek-v4-flash", 8000);
    pushPool("nv", nvKeys, "step-5-preview", NV_URL, "stepfun-ai/step-5-preview", 8500);
    pushPool("uno", unoKeys, "uno-gemini-3.6-flash", UNO_URL, "gemini-3.6-flash:free", 10000);
    pushPool("gm", gmKeys, "gemini-3-flash", GM_URL, "gemini-3-flash-preview", 9000);
    pushPool("zai", zaiKeys, "zai-glm-4.7-flash", ZAI_URL, "glm-4.7-flash", 9000, { thinking: { type: "disabled" } });
    pushPool("gq", gqKeys, "groq-120b", GQ_URL, "openai/gpt-oss-120b", 8000);
    pushPool("sb", sbKeys, "samba-gemma-4-31b", SB_URL, "gemma-4-31B-it", 9000);
  } else if (role === "VOID_STRIKER") {
    pushPool("gq", gqKeys, "groq-qwen38-27b", GQ_URL, "qwen/qwen3.8-27b", 7000);
    pushPool("gq", gqKeys, "groq-120b", GQ_URL, "openai/gpt-oss-120b", 7500);
    pushPool("ct_free", ctKeys, "ct-claude-haiku-5.5", CT_URL, "anthropic/claude-haiku-5.5", 7500);
    pushPool("ct_free", ctKeys, "ct-deepseek-v4-flash", CT_URL, "deepseek/deepseek-v4-flash", 7000);
    pushPool("gm", gmKeys, "gemini-flash-lite", GM_URL, "gemini-flash-lite-latest", 7000);
    pushPool("zai", zaiKeys, "zai-glm-4.7-flash", ZAI_URL, "glm-4.7-flash", 8500, { thinking: { type: "disabled" } });
    pushPool("nv", nvKeys, "nemotron-550b", NV_URL, "nvidia/nemotron-3-ultra-550b-a55b", 9000);
    pushPool("sb", sbKeys, "samba-gemma-4-31b", SB_URL, "gemma-4-31B-it", 9000);
    pushPool("or", orKeys, "or-muse-ember-1.1", OR_URL, "meta/muse-ember-1.1:free", 9000);
  } else {
    pushPool("ct_paid", ctKeys, "claude-sonnet-5.5", CT_URL, "anthropic/claude-sonnet-5.5", 8000);
    pushPool("ct_free", ctKeys, "ct-deepseek-v4-flash", CT_URL, "deepseek/deepseek-v4-flash", 7000);
    pushPool("ct_free", ctKeys, "ct-claude-haiku-5.5", CT_URL, "anthropic/claude-haiku-5.5", 8000);
    pushPool("gq", gqKeys, "groq-qwen38-27b", GQ_URL, "qwen/qwen3.8-27b", 7000);
    pushPool("gm", gmKeys, "gemini-flash-lite", GM_URL, "gemini-flash-lite-latest", 7500);
    pushPool("nv", nvKeys, "nemotron-550b", NV_URL, "nvidia/nemotron-3-ultra-550b-a55b", 9000);
    pushPool("zai", zaiKeys, "zai-glm-4.5-flash", ZAI_URL, "glm-4.5-flash", 8500, { thinking: { type: "disabled" } });
    pushPool("uno", unoKeys, "uno-gemini-3.6-flash", UNO_URL, "gemini-3.6-flash:free", 9000);
    pushPool("uno", unoKeys, "uno-gemini-3.5-lite", UNO_URL, "gemini-3.5-flash-lite:free", 9000);
    pushPool("sb", sbKeys, "samba-gemma-4-31b", SB_URL, "gemma-4-31B-it", 9000);
    pushPool("or", orKeys, "or-muse-ember-1.1", OR_URL, "meta/muse-ember-1.1:free", 9000);
  }
  return roster.filter((ag) => !isVaultCooling(ag.vault));
}

async function callAgentOnce(agent, messages, temperature = 0.7, maxTokens = 8192) {
  const ctrl = new AbortController();
  const tid = setTimeout(() => ctrl.abort(), agent.timeoutMs || 12000);
  try {
    const payload = {
      model: agent.model,
      messages,
      temperature,
      max_tokens: maxTokens,
      ...(agent.extraBody || {}),
    };
    const r = await fetch(agent.url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${agent.key}`,
        "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/54)",
        "HTTP-Referer": "https://aegis-os.app",
        "X-Title": "A.E.G.I.S. OS",
      },
      body: JSON.stringify(payload),
      signal: ctrl.signal,
    });
    if (!r.ok) {
      if ((r.status === 402 || r.status === 429) && agent.vault) {
        tripVaultCooldown(agent.vault, r.status === 402 ? 300000 : 60000);
      }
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
          service: "A.E.G.I.S. Super-Brain v10 (8-Vault Rescued Pool: CanTrust + Groq x2 + NVIDIA 1T/550B + Google Gemini + Z.ai GLM-4.7 + UnoRouter + SambaNova Gemma-4 + OpenRouter + Tavily)",
          agents: {
            CODE_ARCHITECT: "claude-sonnet-5.5 -> ct-deepseek-v4-flash -> mistral-large-4-1t -> nemotron-550b -> uno-gemini-3.6 -> groq-120b -> gemini-3-flash -> zai-glm-4.7 -> samba-gemma-4",
            DEEP_ANALYST: "claude-sonnet-5.5 -> nemotron-550b -> ct-gemini-3.8-flash -> step-5-preview -> uno-gemini-3.6 -> gemini-3-flash -> zai-glm-4.7",
            VOID_STRIKER: "ct-deepseek-v4-flash -> groq-qwen38-27b -> groq-120b -> nemotron-550b -> zai-glm-4.7 -> samba-gemma-4",
            FAST_CONVERSATIONALIST: "claude-sonnet-5.5 -> ct-deepseek-v4-flash -> ct-claude-haiku-5.5 -> groq-qwen38-27b -> gemini-flash-lite -> zai-glm-4.5 -> uno-gemini-3.6",
            VISION_COPILOT: "nvidia/nemotron-3.5-super-vl-120b-a12b",
            LIVE_RESEARCHER: "tavily-ai-search",
            AUDIO_SCRIBE: "groq/whisper-large-v3-turbo",
          },
          providers: {
            cantrust_keys: splitKeys(env.CANTRUST_API_KEY).length,
            groq_keys: splitKeys(env.GROQ_API_KEY).length,
            nvidia_keys: splitKeys(env.NVIDIA_API_KEY).length,
            unorouter_keys: splitKeys(env.UNOROUTER_API_KEY).length,
            gemini_keys: splitKeys(env.GEMINI_API_KEY).length,
            zai_keys: splitKeys(env.ZAI_API_KEY).length,
            sambanova_keys: splitKeys(env.SAMBANOVA_API_KEY).length,
            openrouter_keys: splitKeys(env.OPENROUTER_API_KEY).length,
            tavily_search: Boolean(env.TAVILY_API_KEY),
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
        const nvKey = splitKeys(env.NVIDIA_API_KEY)[0] || "";
        if (!nvKey) return new Response(JSON.stringify({ ok: false, error: "No vision key" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
        const b = await request.json();
        const dataUrl = String(b?.image_url || "").trim();
        const prompt = String(b?.prompt || "Bu görüntüde ne var? Detaylı Türkçe anlat.").trim();
        const sys = String(b?.system || "Sen A.E.G.I.S. 120B Görüş Uzmanısın. Net, doğru ve doğal Türkçe cevap ver.").trim();
        const r = await fetch("https://integrate.api.nvidia.com/v1/chat/completions", {
          method: "POST",
          headers: { "Content-Type": "application/json", Authorization: `Bearer ${nvKey}`, "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/54)" },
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

    // AGENT 7: AUDIO_SCRIBE (Groq Whisper Large v3 Turbo with multi-key failover)
    if (request.method === "POST" && url.pathname === "/v1/audio/transcribe") {
      try {
        const groqKeys = splitKeys(env.GROQ_API_KEY);
        if (!groqKeys.length) return new Response(JSON.stringify({ ok: false, error: "No audio key" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
        const form = await request.formData();
        form.set("model", "whisper-large-v3-turbo");
        if (!form.get("language")) form.set("language", "tr");
        for (const groqKey of groqKeys) {
          const r = await fetch("https://api.groq.com/openai/v1/audio/transcriptions", {
            method: "POST",
            headers: { Authorization: `Bearer ${groqKey}`, "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/54)" },
            body: form,
          });
          if (r.ok || r.status < 500 && r.status !== 429) {
            const txt = await r.text();
            return new Response(txt, { status: r.status, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
          }
        }
        return new Response(JSON.stringify({ ok: false, error: "All audio keys busy" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });
      }
    }

    // MULTI-AGENT COUNCIL (/v1/squad: Full Failover Architect + Auditor)
    if (request.method === "POST" && url.pathname === "/v1/squad") {
      try {
        const b = await request.json();
        const task = String(b?.task || "").trim();
        if (!task) return new Response(JSON.stringify({ ok: false, error: "Empty task" }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });

        const archRoster = buildAgentRoster("CODE_ARCHITECT", env).slice(0, 6);
        const auditRoster = buildAgentRoster("VOID_STRIKER", env).slice(0, 6);

        let draft = null;
        let archEngine = "";
        for (const ag of archRoster) {
          draft = await callAgentOnce({ ...ag, timeoutMs: 8500 }, [
            { role: "system", content: "Sen A.E.G.I.S. Baş Mimarsın. Görevi eksiksiz, çalışır ve net Türkçe çöz; kod gerekiyorsa tam kod yaz." },
            { role: "user", content: task },
          ], 0.55, 4096);
          if (draft) {
            archEngine = ag.name;
            break;
          }
        }
        if (!draft) return new Response(JSON.stringify({ ok: false, error: "Architect unavailable" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } });

        let finalAns = draft;
        let auditEngine = "none";
        for (const ag of auditRoster) {
          if (ag.name === archEngine) continue;
          const reviewed = await callAgentOnce({ ...ag, timeoutMs: 8500 }, [
            { role: "system", content: "Sen A.E.G.I.S. Kıdemli Denetçisin. Mimarın taslağındaki tüm bug, eksik veya zayıf noktaları düzeltip KUSURSUZ NİHAİ sürümü tek parça net Türkçe ver." },
            { role: "user", content: `GÖREV:\n${task}\n\nMİMAR TASLAĞI:\n${draft}` },
          ], 0.35, 6144);
          if (reviewed) {
            finalAns = reviewed;
            auditEngine = ag.name;
            break;
          }
        }

        return new Response(
          JSON.stringify({ ok: true, agent: "SQUAD_COUNCIL", engine: `${archEngine} + ${auditEngine}`, reply: finalAns }),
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
              const payload = {
                model: ag.model,
                messages,
                temperature: temp,
                max_tokens: 8192,
                stream: true,
                ...(ag.extraBody || {}),
              };
              const r = await fetch(ag.url, {
                method: "POST",
                headers: {
                  "Content-Type": "application/json",
                  Authorization: `Bearer ${ag.key}`,
                  "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/54)",
                  "HTTP-Referer": "https://aegis-os.app",
                  "X-Title": "A.E.G.I.S. OS",
                },
                body: JSON.stringify(payload),
                signal: ctrl.signal,
              });
              clearTimeout(tid);
              if (!r.ok) {
                if ((r.status === 402 || r.status === 429) && ag.vault) {
                  tripVaultCooldown(ag.vault, r.status === 402 ? 300000 : 60000);
                }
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
