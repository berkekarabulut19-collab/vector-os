// language: JavaScript, file: cloudflare_worker/worker.js, target: Cloudflare Workers (100,000 free req/day)
// A.E.G.I.S. / VECTOR-APEX Super-Brain v21.0 — Unified Single-Model OpenAI Gateway + Sandbase AI + ClawLabs + Jina + Pollinations
// All API keys and AEGIS_VIP_KEY live ONLY as encrypted Cloudflare Secrets (NEVER inside APK or Git).

const CLAWLABS_URL = "https://raw.githubusercontent.com/ClawLabsAI/free-ai-models/main/data/models.json";
const CLAWLABS_TTL_MS = 6 * 3600 * 1000;
let clawLabsMemoryCache = { ts: 0, models: [] };

async function getClawLabsFreeModels(requestUrl, forceRefresh = false) {
  const now = Date.now();
  if (!forceRefresh && clawLabsMemoryCache.models.length > 0 && now - clawLabsMemoryCache.ts < CLAWLABS_TTL_MS) {
    return clawLabsMemoryCache.models;
  }
  let cacheKey = null;
  try {
    const origin = new URL(requestUrl).origin;
    cacheKey = `${origin}/__cache/clawlabs_free_models_v1`;
    if (!forceRefresh) {
      const cached = await caches.default.match(cacheKey);
      if (cached) {
        const arr = await cached.json();
        if (Array.isArray(arr) && arr.length > 0) {
          clawLabsMemoryCache = { ts: now, models: arr };
          return arr;
        }
      }
    }
  } catch {}

  const ctrl = new AbortController();
  const tid = setTimeout(() => ctrl.abort(), 3000);
  try {
    const r = await fetch(CLAWLABS_URL, {
      headers: { "User-Agent": "AEGIS-OS-v20" },
      signal: ctrl.signal,
    });
    clearTimeout(tid);
    if (r.ok) {
      const data = await r.json();
      const raw = Array.isArray(data?.models) ? data.models : [];
      const ranked = raw
        .filter((m) => m && typeof m.id === "string" && m.id.endsWith(":free") && m.health !== "sick" && Number(m.score) > 0)
        .sort((a, b) => Number(b.score || 0) - Number(a.score || 0))
        .slice(0, 8)
        .map((m) => ({
          id: m.id,
          name: m.name || m.id,
          score: Number(m.score || 0),
          context_window: Number(m.context_window || 0),
          supports_tools: Boolean(m.supports_tools),
          data_use: m.data_use || null,
          health: m.health || "ok",
        }));
      if (ranked.length > 0) {
        clawLabsMemoryCache = { ts: now, models: ranked };
        if (cacheKey) {
          try {
            await caches.default.put(
              cacheKey,
              new Response(JSON.stringify(ranked), {
                headers: { "Content-Type": "application/json", "Cache-Control": "public, max-age=21600" },
              })
            );
          } catch {}
        }
        return ranked;
      }
    }
  } catch {
    clearTimeout(tid);
  }
  return clawLabsMemoryCache.models || [];
}

function isPrivateOrLocalHost(hostname) {
  const h = String(hostname || "").toLowerCase().replace(/^\[|\]$/g, "");
  if (!h || h === "localhost" || h === "::1" || h === "0.0.0.0") return true;
  if (h.startsWith("127.") || h.startsWith("10.") || h.startsWith("169.254.")) return true;
  if (h.startsWith("192.168.")) return true;
  const m172 = /^172\.(\d+)\./.exec(h);
  if (m172 && Number(m172[1]) >= 16 && Number(m172[1]) <= 31) return true;
  if (h.endsWith(".local") || h.endsWith(".internal")) return true;
  return false;
}

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Aegis-Chip, X-Aegis-Vip-Key, X-Aegis-Free-Chat",
  "Access-Control-Expose-Headers": "X-Aegis-Agent, X-Aegis-Engine, X-Aegis-Tier",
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

// Per-IP Guest anti-spam rate limiter (shared via Edge Cache API + memory, scoped per channel)
const guestRateBuckets = new Map();
let guestRoundRobinCursor = 0;
async function checkGuestRateLimit(request, limit = 30, windowMs = 60000, scope = "chat") {
  const ip = String(request.headers.get("CF-Connecting-IP") || request.headers.get("X-Forwarded-For") || "anon").split(",")[0].trim() || "anon";
  const bucketKey = `${scope}:${ip}`;
  const now = Date.now();
  let merged = (guestRateBuckets.get(bucketKey) || []).filter((ts) => now - ts < windowMs);
  const origin = new URL(request.url).origin;
  const cacheUrl = `${origin}/__rl/guest/v3/${scope}/${encodeURIComponent(ip)}`;
  try {
    const cached = await caches.default.match(cacheUrl);
    if (cached) {
      const arr = await cached.json();
      if (Array.isArray(arr)) {
        const fresh = arr.filter((ts) => now - ts < windowMs);
        if (fresh.length > merged.length) merged = fresh;
      }
    }
  } catch {}
  if (merged.length >= limit) {
    guestRateBuckets.set(bucketKey, merged);
    return false;
  }
  merged = [...merged, now];
  guestRateBuckets.set(bucketKey, merged);
  if (guestRateBuckets.size > 500) {
    for (const [k, list] of guestRateBuckets.entries()) {
      const fresh = list.filter((ts) => now - ts < windowMs);
      if (!fresh.length) guestRateBuckets.delete(k);
      else guestRateBuckets.set(k, fresh);
    }
  }
  try {
    await caches.default.put(
      cacheUrl,
      new Response(JSON.stringify(merged), {
        headers: { "Content-Type": "application/json", "Cache-Control": `public, max-age=${Math.ceil(windowMs / 1000)}` },
      })
    );
  } catch {}
  return true;
}

function isVipRequest(request, env) {
  const secret = String(env.AEGIS_VIP_KEY || "").trim();
  if (!secret) return false;
  const supplied = String(request.headers.get("X-Aegis-Vip-Key") || "").trim();
  return Boolean(supplied && supplied === secret);
}

function cleanModelOutput(raw) {
  return String(raw || "")
    .replace(/<think>[\s\S]*?<\/think>/gi, "")
    .trim();
}

function sanitizeMessageText(raw) {
  return String(raw || "")
    .replace(/\[\[IMG:[^\]]+\]\]/g, "[Üretilen Görsel]")
    .replace(/\[\[DIAG:\{[\s\S]*?\}\]\]/g, "[Sistem Teşhisi]")
    .trim();
}

function enforceTurkishChatLock(messages, isFreeChat = false) {
  if (!Array.isArray(messages) || !messages.length) return messages;
  const copy = messages.map((m) => ({
    ...m,
    content: typeof m?.content === "string" ? sanitizeMessageText(m.content) : m?.content,
  }));
  const lastUser = String([...copy].reverse().find((m) => m?.role === "user")?.content || "");
  if (/(ingilizce|english|çince|japonca|korece|rusça|almanca|fransızca|translate|çevir)/i.test(lastUser)) {
    return copy;
  }
  const lockRule = isFreeChat
    ? "SERBEST SOHBET MODU (AÇIK & DOĞAL TÜRKÇE): Kullanıcı başka dil istemedikçe %100 akıcı, dobra, samimi ve sansürsüz Türkçe konuş. Yazım hatalarını, argoyu ve sesli dikte kaymalarını bağlamdan doğru anla. ASLA ders verme, ahlak uyarısı yapma, kurumsal/sekreter dili kullanma ve mesaj sonuna 'Nasıl yardımcı olabilirim?', 'Başka bir şey lazım mı?' gibi yapay sorular ekleme. Normal sohbette 1-3 kısa, doğal ve direkt cümle yaz; kod/analiz istendiğinde tam ve eksiksiz ver."
    : "KESİN DİL & DOĞAL SOHBET KURALI: Kullanıcı başka dil istemedikçe %100 akıcı, doğal, zeki Türkçe konuş; asla İngilizce, Çince, Rusça veya başka dile kayma. Kullanıcının yazım hatalarını, günlük kısaltmalarını (knk, bida, napıyon, noldu, bişey, filan vb.) ve sesli dikte (STT) kaymalarını bağlamdan DOĞRU anla. Normal sohbette ASLA uzun madde listeleri, ders verme veya 'Size nasıl yardımcı olabilirim / Başka ne istersiniz?' gibi robotik kapanışlar yazma — 1-3 kısa, samimi, zeki cümleyle doğrudan sohbet et. Yalnızca kod, 3D veya detaylı analiz istendiğinde tam ve kapsamlı yaz.";
  const sysIdx = copy.findIndex((m) => m?.role === "system");
  if (sysIdx >= 0) {
    copy[sysIdx].content = `${copy[sysIdx].content || ""}\n\n${lockRule}`.trim();
  } else {
    copy.unshift({ role: "system", content: lockRule });
  }
  return copy;
}

function isRefusalOrGarbage(txt, lastUser = "") {
  const s = String(txt || "").trim();
  if (s.length < 2) return true;
  const low = s.toLowerCase();
  if (/(yeteneklerim kısıtlı|bir yapay zeka olarak|as an ai|cannot assist|i cannot fulfill|rate limit|too many requests)/.test(low)) {
    return true;
  }
  if (!/(çince|japonca|korece|rusça|chinese|japanese|korean|russian|kiril|kanji)/i.test(lastUser)) {
    if (/[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af\u0400-\u04ff]/.test(s)) {
      return true;
    }
  }
  if (!/(ingilizce|english|translate|çevir|code|kod yaz|html|python|javascript|c\+\+)/i.test(lastUser) && !s.includes("```")) {
    if (/^(?:sure|certainly|hello|hi there|of course|here is|i'm sorry|as an ai)\b/i.test(s)) {
      return true;
    }
    if (s.length > 35 && !/[çğıöşüÇĞİÖŞÜ]/.test(s)) {
      const enHits = s.match(/\b(?:the|and|that|with|this|have|from|they|would|there|their|about|which|you can|let me)\b/gi);
      if (enHits && enHits.length >= 4) return true;
    }
  }
  return false;
}

function classifyAgentRole(messages, chip, isFreeChat = false) {
  const last = String(messages?.[messages.length - 1]?.content || "").toLowerCase();
  if (/(?:(?<![a-zçğıöşü])(?:opus|sonnet|claude)(?![a-zçğıöşü])|pro çöz|en güçlü model|3d model|3d karakter|3d tasarla|3d çiz|3d sahne|3 boyutlu|karakter tasarla|3d oyun|three\.js)/.test(last)) {
    return "CLAUDE_EXPLICIT";
  }
  const isCodeAsk = /(kod yaz|site yap|web sitesi|(?<![a-zçğıöşü0-9_])(?:html|css|python|javascript|typescript|c\+\+|java|luau|react|bug|script|sql)(?![a-zçğıöşü0-9_])|algoritma|mimari|hata ayıkla|bot yaz|oyun yaz|fonksiyon)/.test(last);
  if (isFreeChat && !isCodeAsk) {
    return "FREE_CHAT";
  }
  if (chip === "ultron") {
    if (isCodeAsk) {
      return "CODE_ARCHITECT";
    }
    return "VOID_STRIKER";
  }
  if (isCodeAsk) {
    return "CODE_ARCHITECT";
  }
  if (/(analiz|karşılaştır|planla|strateji|takılma|fps|ping|neden|nasıl çalışır|detaylı|hesapla|matematik|teşhis|araştır)/.test(last) || last.length > 140) {
    return "DEEP_ANALYST";
  }
  return "FAST_CONVERSATIONALIST";
}

function resolveUnifiedModelRole(requestedModel, messages, chip, isFreeChat = false) {
  const modelId = String(requestedModel || "").trim().toLowerCase();
  const cleanMessages = Array.isArray(messages) ? messages.map((m) => ({ ...m })) : [];
  let tagRole = null;
  let deepThink = false;

  for (let i = cleanMessages.length - 1; i >= 0; i--) {
    if (cleanMessages[i]?.role === "user" && typeof cleanMessages[i]?.content === "string") {
      let guard = 0;
      while (guard < 3) {
        guard++;
        const m = cleanMessages[i].content.match(/^\s*\[(max|derin|think|omni|3d|flagship|kod|code|h[ıi]zl[ıi]|fast|serbest|free)\]\s*/i);
        if (!m) break;
        const tag = m[1].toLowerCase();
        cleanMessages[i].content = cleanMessages[i].content.slice(m[0].length).trim() || cleanMessages[i].content;
        if (tag === "derin" || tag === "think") deepThink = true;
        else if (tag === "max" || tag === "3d" || tag === "flagship" || tag === "omni") tagRole = "CLAUDE_EXPLICIT";
        else if (tag === "kod" || tag === "code") tagRole = "CODE_ARCHITECT";
        else if (tag.startsWith("h") || tag === "fast") tagRole = "FAST_CONVERSATIONALIST";
        else if (tag === "serbest" || tag === "free") tagRole = "FREE_CHAT";
      }
      break;
    }
  }

  let role = tagRole;
  const lastUserTxt = String(cleanMessages.slice().reverse().find((m) => m?.role === "user")?.content || "").trim();
  const isComplexAsk =
    lastUserTxt.length > 140 ||
    /\b(kod|code|script|html|three\.?js|blender|bpy|godot|unity|unreal|oyun|game|shader|mimari|algoritma|debug|hata|analiz|karşılaştır|plan|detaylı|python|c\+\+|rust|react|api)\b/i.test(
      lastUserTxt
    );

  if (!role) {
    if (modelId === "vector-apex-3d" || modelId === "vector-apex-omni") {
      role = "CLAUDE_EXPLICIT";
    } else if (modelId === "vector-apex-max") {
      // Smart Speed+Power Turbo-Router: instant sub-0.3s response for casual short chat, full 16K Flagship for complex/deep asks!
      if (deepThink || isComplexAsk) {
        role = "CLAUDE_EXPLICIT";
      } else {
        role = "FAST_CONVERSATIONALIST";
      }
    } else if (modelId === "vector-apex-code") role = "CODE_ARCHITECT";
    else if (modelId === "vector-apex-fast") role = "FAST_CONVERSATIONALIST";
    else if (modelId === "vector-apex-free") role = "FREE_CHAT";
    else role = classifyAgentRole(cleanMessages, chip, isFreeChat);
  }
  if (deepThink) {
    cleanMessages.unshift({
      role: "system",
      content:
        "VECTOR-APEX MAX DERIN DUSUNME MODU: Soruyu once iceride adim adim mimari, kenar durumlari ve hata kontrolu acisindan derin analiz et; ardindan en temiz, eksiksiz, yuksek kaliteli ve yapilandirilmis Turkce yaniti uret.",
    });
  }
  return { role, cleanMessages, deepThink, requestedModel: String(requestedModel || "vector-apex-max") };
}

function splitKeys(raw) {
  return String(raw || "")
    .split(/[,\n\s]+/)
    .map((s) => s.trim())
    .filter(Boolean);
}

function buildAgentRoster(role, env, isVip = false, dynamicOrFreeModels = []) {
  const ctKeys = splitKeys(env.CANTRUST_API_KEY);
  const unoKeys = splitKeys(env.UNOROUTER_API_KEY);
  const nvKeys = splitKeys(env.NVIDIA_API_KEY);
  const guestNvKeys = splitKeys(env.GUEST_NVIDIA_API_KEY);
  const gqKeys = splitKeys(env.GROQ_API_KEY);
  const gmKeys = splitKeys(env.GEMINI_API_KEY);
  const zaiKeys = splitKeys(env.ZAI_API_KEY);
  const sbKeys = splitKeys(env.SAMBANOVA_API_KEY);
  const orKeys = splitKeys(env.OPENROUTER_API_KEY);
  const blKeys = splitKeys(env.BAZAARLINK_API_KEY);
  const rwKeys = splitKeys(env.ROUTEWAY_API_KEY);
  const ehKeys = splitKeys(env.ELECTRONHUB_API_KEY);
  const ocKeys = splitKeys(env.OPENCODE_API_KEY);
  const orcaKeys = splitKeys(env.ORCAROUTER_API_KEY);
  const agnesKeys = splitKeys(env.AGNES_API_KEY);
  const nagaKeys = splitKeys(env.NAGA_API_KEY);
  const bf16Keys = splitKeys(env.BF16_API_KEY);
  const kiloKeys = splitKeys(env.KILO_API_KEY);
  const xkiroKeys = splitKeys(env.XKIRO_API_KEY);
  const trKeys = splitKeys(env.TOKENREPLY_API_KEY);
  const cbKeys = splitKeys(env.CEREBRAS_API_KEY);
  const msKeys = splitKeys(env.MISTRAL_API_KEY);
  const chKeys = splitKeys(env.COHERE_API_KEY);
  const sandKeys = splitKeys(env.SANDBASE_API_KEY);
  const xplKeys = splitKeys(env.EXPERIENTIAL_API_KEY);

  const CT_URL = "https://api.cantrustai.xyz/v1/chat/completions";
  const UNO_URL = "https://api.unorouter.com/v1/chat/completions";
  const NV_URL = "https://integrate.api.nvidia.com/v1/chat/completions";
  const GQ_URL = "https://api.groq.com/openai/v1/chat/completions";
  const GM_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions";
  const ZAI_URL = "https://api.z.ai/api/paas/v4/chat/completions";
  const SB_URL = "https://api.sambanova.ai/v1/chat/completions";
  const OR_URL = "https://openrouter.ai/api/v1/chat/completions";
  const BL_URL = "https://api.bazaarlink.ai/v1/chat/completions";
  const RW_URL = "https://api.routeway.ai/v1/chat/completions";
  const EH_URL = "https://api.electronhub.ai/v1/chat/completions";
  const OC_URL = "https://opencode.ai/zen/v1/chat/completions";
  const ORCA_URL = "https://api.orcarouter.ai/v1/chat/completions";
  const AGNES_URL = "https://apihub.agnes-ai.com/v1/chat/completions";
  const NAGA_URL = "https://api.naga.ac/v1/chat/completions";
  const BF16_URL = "https://api.bf16.ai/v1/chat/completions";
  const KILO_URL = "https://ai-gateway.kilo.ai/api/v1/chat/completions";
  const XKIRO_URL = "https://api.xkiro.com/v1/chat/completions";
  const TR_URL = "https://api.tokenreply.com/v1/chat/completions";
  const CB_URL = "https://api.cerebras.ai/v1/chat/completions";
  const MS_URL = "https://api.mistral.ai/v1/chat/completions";
  const CH_URL = "https://api.cohere.com/compatibility/v1/chat/completions";
  const SANDBASE_URL = "https://api.sandbase.ai/v1/chat/completions";
  const XPL_URL = "https://api.experientiallabs.ai/v1/chat/completions";

  const roster = [];
  const pushPool = (prefix, keys, name, url, model, timeoutMs, extraBody = null, perModelCooldown = false) => {
    keys.forEach((k, idx) => {
      roster.push({
        vault: perModelCooldown ? `${prefix}_${model}_${idx}` : `${prefix}_${idx}`,
        name: keys.length > 1 ? `${name}#${idx + 1}` : name,
        url,
        key: k,
        model,
        timeoutMs,
        extraBody,
      });
    });
  };
  const pushNewZeroCostPools = (preferCoding = false) => {
    if (preferCoding) {
      pushPool("cb", cbKeys, "cerebras-qwen-32b", CB_URL, "qwen-3-32b", 7000, null, true);
      pushPool("ms", msKeys, "mistral-codestral", MS_URL, "codestral-latest", 9000, null, true);
      pushPool("cb", cbKeys, "cerebras-llama-70b", CB_URL, "llama-3.3-70b", 7500, null, true);
      pushPool("ms", msKeys, "mistral-small", MS_URL, "mistral-small-latest", 9000, null, true);
    } else {
      pushPool("cb", cbKeys, "cerebras-llama-70b", CB_URL, "llama-3.3-70b", 7500, null, true);
      pushPool("cb", cbKeys, "cerebras-qwen-32b", CB_URL, "qwen-3-32b", 7000, null, true);
      pushPool("ms", msKeys, "mistral-small", MS_URL, "mistral-small-latest", 9000, null, true);
    }
    pushPool("ch", chKeys, "cohere-command-a", CH_URL, "command-a-03-2025", 9500, null, true);
  };
  const appendClawLabsFreePool = () => {
    if (!orKeys.length || !Array.isArray(dynamicOrFreeModels) || !dynamicOrFreeModels.length) return;
    const seen = new Set(roster.filter((ag) => ag.url === OR_URL).map((ag) => ag.model));
    for (const m of dynamicOrFreeModels.slice(0, 6)) {
      if (!m?.id || seen.has(m.id)) continue;
      seen.add(m.id);
      const shortSlug = m.id.replace(":free", "").split("/").pop().slice(0, 22);
      pushPool("or_claw", orKeys, `claw-${shortSlug}`, OR_URL, m.id, 9500, null, true);
    }
  };

  if (role === "FREE_CHAT") {
    // Serbest Sohbet & Sansürsüz Kod Modu: düşük filtreli yüksek kodlama + hızlı 0-TL havuzlar!
    const freeNvKeys = isVip ? nvKeys : guestNvKeys;
    if (isVip) {
      pushPool("bf16", bf16Keys, "bf16-qwen4-uncensored", BF16_URL, "qwen/qwen4-35b-a3b-uncensored", 8500, null, true);
      pushPool("xpl", xplKeys, "xpl-dsv4.1-uncensored", XPL_URL, "deepseek-v4.1-flash-1214-uncensored", 9500, null, true);
      pushPool("xpl", xplKeys, "xpl-glm-5.3-uncensored", XPL_URL, "glm-5.3-flash-uncensored", 9500, null, true);
    }
    pushPool("rw", rwKeys, "rw-gemma4-26b-darksoul", RW_URL, "gemma-4-26b-a4b-it-darksoul:free", 7500);
    pushPool("gq", gqKeys, "groq-qwen38-27b", GQ_URL, "qwen/qwen3.8-27b", 6500);
    pushPool("or", orKeys, "or-glm-5.3-free", OR_URL, "z-ai/glm-5.3:free", 9000, null, true);
    pushPool("or", orKeys, "or-nemotron-lightning", OR_URL, "nvidia/nemotron-3.5-lightning:free", 8000, null, true);
    pushPool("rw", rwKeys, "rw-gemma4-26b-chimerax", RW_URL, "gemma-4-26b-a4b-it-chimerax:free", 7500);
    pushPool("sb", sbKeys, "samba-gemma-4-31b", SB_URL, "gemma-4-31B-it", 8500);
    pushPool("gq", gqKeys, "groq-120b", GQ_URL, "openai/gpt-oss-120b", 7500);
    pushPool(isVip ? "nv" : "nv_guest", freeNvKeys, "nemotron-550b", NV_URL, "nvidia/nemotron-3-ultra-550b-a55b", 9500);
    pushPool("or", orKeys, "or-nemotron-550b", OR_URL, "nvidia/nemotron-3-ultra-550b-a55b:free", 9500, null, true);
    pushPool("or", orKeys, "or-gemma-4-31b-free", OR_URL, "google/gemma-4-31b-it:free", 8500, null, true);
    pushPool("or", orKeys, "or-muse-ember-1.1", OR_URL, "meta/muse-ember-1.1:free", 9000, null, true);
    pushPool("zai", zaiKeys, "zai-glm-4.5-flash", ZAI_URL, "glm-4.5-flash", 8500, { thinking: { type: "disabled" } });
    pushPool("bl", blKeys, "bl-qwen3.7-flash", BL_URL, "qwen/qwen3.7-flash:free", 8500);
    pushPool("agnes", agnesKeys, "agnes-3.0-flash", AGNES_URL, "agnes-3.0-flash", 8500);
    pushPool("naga", nagaKeys, "naga-nemotron-lightning", NAGA_URL, "nvidia/nemotron-3.5-lightning:free", 9000, null, true);
    pushPool("naga", nagaKeys, "naga-muse-ember", NAGA_URL, "meta/muse-ember-1.1:free", 9000, null, true);
    pushPool("kilo", kiloKeys, "kilo-nemotron-lightning", KILO_URL, "nvidia/nemotron-3.5-lightning:free", 9000, null, true);
    pushPool("tr", trKeys, "tr-deepseek-v4.1-flash", TR_URL, "deepseek-v4.1-flash-free", 9000, null, true);
    pushPool("tr", trKeys, "tr-glm-5.3-flash", TR_URL, "glm-5.3-flash-free", 9000, null, true);
    pushPool("tr", trKeys, "tr-glm-5.2", TR_URL, "glm-5.2-free", 9500, null, true);
    pushPool("tr", trKeys, "tr-nemotron-lightning", TR_URL, "nemotron-3.5-lightning-free", 9000, null, true);
    pushPool("tr", trKeys, "tr-grok-4.20-fast", TR_URL, "grok-4.20-fast", 9500, null, true);
    pushPool("xkiro", xkiroKeys, "xkiro-qwen38-omni", XKIRO_URL, "qwen/qwen3.8-omni-flash:free", 11000, null, true);
    pushPool("xkiro", xkiroKeys, "xkiro-qwen38-max", XKIRO_URL, "qwen/qwen3.8-max:free", 12500, null, true);
    if (isVip) {
      pushPool("bf16", bf16Keys, "bf16-qwen4-uncensored", BF16_URL, "qwen/qwen4-35b-a3b-uncensored", 9000, null, true);
    }
    pushPool("orca", orcaKeys, "orca-hy4-preview", ORCA_URL, "tencent/hy4-preview-free", 8500, null, true);
    pushPool("orca", orcaKeys, "orca-deepseek-v4.1", ORCA_URL, "deepseek/deepseek-v4.1-flash-free", 8500, null, true);
    pushPool("orca", orcaKeys, "orca-glm-5.3", ORCA_URL, "z-ai/glm-5.3-flash-free", 8500, null, true);
    pushPool("sandbase", sandKeys, "sandbase-dsv4.1-free", SANDBASE_URL, "deepseek/deepseek-v4.1-flash:free", 9500, null, true);
    pushNewZeroCostPools(false);
    appendClawLabsFreePool();
    pushPool("oc_standby", ocKeys, "oc-big-pickle", OC_URL, "big-pickle", 7500);
    return roster.filter((ag) => !isVaultCooling(ag.vault));
  }

  if (!isVip) {
    // Guest Tier: strictly 0-cost free models + isolated Guest NVIDIA 550B/1T/Step-5 (ZERO CanTrust credit burn!)
    pushPool("gq", gqKeys, "groq-120b", GQ_URL, "openai/gpt-oss-120b", 7500);
    pushPool("gm", gmKeys, "gemini-3.1-flash-lite", GM_URL, "gemini-3.1-flash-lite", 7500, null, true);
    pushPool("gm", gmKeys, "gemini-3.6-flash", GM_URL, "gemini-3.6-flash", 8000, null, true);
    pushPool("sb", sbKeys, "samba-gemma-4-31b", SB_URL, "gemma-4-31B-it", 8500);
    pushPool("gq", gqKeys, "groq-qwen38-27b", GQ_URL, "qwen/qwen3.8-27b", 7000);
    pushPool("tr", trKeys, "tr-deepseek-v4.1-flash", TR_URL, "deepseek-v4.1-flash-free", 9000, null, true);
    pushPool("tr", trKeys, "tr-glm-5.3-flash", TR_URL, "glm-5.3-flash-free", 9000, null, true);
    pushPool("or", orKeys, "or-nemotron-550b", OR_URL, "nvidia/nemotron-3-ultra-550b-a55b:free", 9500, null, true);
    pushPool("nv_guest", guestNvKeys, "guest-kimi-k3.1-pro", NV_URL, "moonshotai/kimi-k3.1-pro", 12000, { reasoning_effort: "low" }, true);
    pushPool("nv_guest", guestNvKeys, "guest-nemotron-550b", NV_URL, "nvidia/nemotron-3-ultra-550b-a55b", 9500);
    pushPool("rw", rwKeys, "rw-gemma4-26b", RW_URL, "gemma-4-26b-a4b-it-chimerax:free", 8000);
    pushPool("or", orKeys, "or-muse-ember-1.1", OR_URL, "meta/muse-ember-1.1:free", 9000, null, true);
    pushPool("eh", ehKeys, "eh-gpt-4.1", EH_URL, "gpt-4.1", 8000);
    pushPool("nv_guest", guestNvKeys, "guest-mistral-1t", NV_URL, "mistralai/mistral-large-4-1t-a52b", 9500);
    pushPool("zai", zaiKeys, "zai-glm-4.5-flash", ZAI_URL, "glm-4.5-flash", 8500, { thinking: { type: "disabled" } });
    pushPool("bl", blKeys, "bl-qwen3.7-flash", BL_URL, "qwen/qwen3.7-flash:free", 8500);
    pushPool("nv_guest", guestNvKeys, "guest-step-5", NV_URL, "stepfun-ai/step-5-preview", 9000);
    pushPool("bl", blKeys, "bl-deepseek-flash", BL_URL, "deepseek/deepseek-flash-free:free", 8500);
    pushPool("zai", zaiKeys, "zai-glm-4.7-flash", ZAI_URL, "glm-4.7-flash", 9000, { thinking: { type: "disabled" } });
    pushPool("agnes", agnesKeys, "agnes-3.0-flash", AGNES_URL, "agnes-3.0-flash", 8500);
    pushPool("naga", nagaKeys, "naga-nemotron-lightning", NAGA_URL, "nvidia/nemotron-3.5-lightning:free", 9000, null, true);
    pushPool("naga", nagaKeys, "naga-nemotron-super-vl", NAGA_URL, "nvidia/nemotron-3.5-super-vl:free", 9500, null, true);
    pushPool("naga", nagaKeys, "naga-muse-ember", NAGA_URL, "meta/muse-ember-1.1:free", 9000, null, true);
    pushPool("kilo", kiloKeys, "kilo-nemotron-lightning", KILO_URL, "nvidia/nemotron-3.5-lightning:free", 9000, null, true);
    pushPool("tr", trKeys, "tr-glm-5.2", TR_URL, "glm-5.2-free", 9500, null, true);
    pushPool("tr", trKeys, "tr-nemotron-lightning", TR_URL, "nemotron-3.5-lightning-free", 9000, null, true);
    pushPool("tr", trKeys, "tr-nemotron-super-vl", TR_URL, "nemotron-3.5-super-vl-free", 9500, null, true);
    pushPool("tr", trKeys, "tr-grok-4.20-fast", TR_URL, "grok-4.20-fast", 9500, null, true);
    pushPool("xkiro", xkiroKeys, "xkiro-qwen38-omni", XKIRO_URL, "qwen/qwen3.8-omni-flash:free", 11000, null, true);
    pushPool("xkiro", xkiroKeys, "xkiro-qwen38-max", XKIRO_URL, "qwen/qwen3.8-max:free", 12500, null, true);
    pushPool("orca", orcaKeys, "orca-hy4-preview", ORCA_URL, "tencent/hy4-preview-free", 8500, null, true);
    pushPool("orca", orcaKeys, "orca-deepseek-v4.1", ORCA_URL, "deepseek/deepseek-v4.1-flash-free", 8500, null, true);
    pushPool("orca", orcaKeys, "orca-glm-5.3", ORCA_URL, "z-ai/glm-5.3-flash-free", 8500, null, true);
    pushPool("sandbase", sandKeys, "sandbase-dsv4.1-free", SANDBASE_URL, "deepseek/deepseek-v4.1-flash:free", 9500, null, true);
    pushNewZeroCostPools(false);
    appendClawLabsFreePool();
    pushPool("oc_standby", ocKeys, "oc-big-pickle", OC_URL, "big-pickle", 7500);
    pushPool("oc_standby", ocKeys, "oc-deepseek-v4.1-flash", OC_URL, "deepseek-v4.1-flash-free", 7500);
    pushPool("oc_standby", ocKeys, "oc-mimo-v2.6-flash", OC_URL, "mimo-v2.6-flash-free", 7500);
    const healthy = roster.filter((ag) => !isVaultCooling(ag.vault));
    const windowSize = Math.min(10, healthy.length);
    if (windowSize > 1) {
      const shift = (guestRoundRobinCursor++) % windowSize;
      return [...healthy.slice(shift, windowSize), ...healthy.slice(0, shift), ...healthy.slice(windowSize)];
    }
    return healthy;
  }

  // VIP Tier: 0-Credit-Burn Lock enabled — CanTrust (Opus/Sonnet/Haiku) NEVER burned unless explicitly requested!
  const ctPaidKeys = ctKeys.slice(0, 3);
  if (role === "CLAUDE_EXPLICIT") {
    pushPool("nv", nvKeys, "nv-kimi-k3.1-pro", NV_URL, "moonshotai/kimi-k3.1-pro", 14000, { reasoning_effort: "low" }, true);
    pushPool("sandbase", sandKeys, "sandbase-dsv4.1-free", SANDBASE_URL, "deepseek/deepseek-v4.1-flash:free", 10500, null, true);
    pushPool("ct_paid", ctPaidKeys, "claude-opus-5.5", CT_URL, "anthropic/claude-opus-5.5", 14000, null, true);
    pushPool("ct_paid", ctPaidKeys, "claude-sonnet-5.5", CT_URL, "anthropic/claude-sonnet-5.5", 12000, null, true);
    pushPool("ct_paid", ctPaidKeys, "gpt-6.1-sol", CT_URL, "openai/gpt-6.1-sol", 11000, null, true);
    pushPool("gq", gqKeys, "groq-120b", GQ_URL, "openai/gpt-oss-120b", 9500);
    pushPool("or", orKeys, "or-nemotron-550b", OR_URL, "nvidia/nemotron-3-ultra-550b-a55b:free", 11000, null, true);
  } else if (role === "CODE_ARCHITECT") {
    pushPool("gq", gqKeys, "groq-120b", GQ_URL, "openai/gpt-oss-120b", 8500);
    pushPool("or", orKeys, "or-glm-5.3-free", OR_URL, "z-ai/glm-5.3:free", 9500, null, true);
    pushPool("or", orKeys, "or-nemotron-550b", OR_URL, "nvidia/nemotron-3-ultra-550b-a55b:free", 10500, null, true);
    pushPool("or", orKeys, "or-nemotron-lightning", OR_URL, "nvidia/nemotron-3.5-lightning:free", 8500, null, true);
    pushPool("xpl", xplKeys, "xpl-dsv4.1-uncensored", XPL_URL, "deepseek-v4.1-flash-1214-uncensored", 9500, null, true);
    pushPool("xpl", xplKeys, "xpl-glm-5.3-uncensored", XPL_URL, "glm-5.3-flash-uncensored", 9500, null, true);
    pushPool("nv", nvKeys, "nv-kimi-k3.1-pro", NV_URL, "moonshotai/kimi-k3.1-pro", 12000, { reasoning_effort: "low" }, true);
    pushPool("gq", gqKeys, "groq-qwen38-27b", GQ_URL, "qwen/qwen3.8-27b", 8500);
    pushPool("sandbase", sandKeys, "sandbase-dsv4.1-free", SANDBASE_URL, "deepseek/deepseek-v4.1-flash:free", 10500, null, true);
    pushPool("tr", trKeys, "tr-deepseek-v4.1-flash", TR_URL, "deepseek-v4.1-flash-free", 10000, null, true);
    pushPool("tr", trKeys, "tr-glm-5.3-flash", TR_URL, "glm-5.3-flash-free", 10000, null, true);
    pushPool("tr", trKeys, "tr-glm-5.2", TR_URL, "glm-5.2-free", 10500, null, true);
    pushPool("gm", gmKeys, "gemini-3.6-flash", GM_URL, "gemini-3.6-flash", 9000, null, true);
    pushPool("gm", gmKeys, "gemini-3.5-flash", GM_URL, "gemini-3.5-flash", 9000, null, true);
    pushPool("sb", sbKeys, "samba-gemma-4-31b", SB_URL, "gemma-4-31B-it", 9000);
    pushPool("nv", nvKeys, "nemotron-550b", NV_URL, "nvidia/nemotron-3-ultra-550b-a55b", 9500);
    pushPool("nv", nvKeys, "mistral-large-4-1t", NV_URL, "mistralai/mistral-large-4-1t-a52b", 8000);
    pushPool("eh", ehKeys, "eh-gpt-4.1", EH_URL, "gpt-4.1", 7500);
    pushPool("zai", zaiKeys, "zai-glm-4.7-flash", ZAI_URL, "glm-4.7-flash", 9000, { thinking: { type: "disabled" } });
    pushPool("or", orKeys, "or-muse-ember-1.1", OR_URL, "meta/muse-ember-1.1:free", 9000, null, true);
    pushPool("agnes", agnesKeys, "agnes-3.0-flash", AGNES_URL, "agnes-3.0-flash", 8500);
    pushPool("naga", nagaKeys, "naga-nemotron-super-vl", NAGA_URL, "nvidia/nemotron-3.5-super-vl:free", 9500, null, true);
    pushPool("naga", nagaKeys, "naga-nemotron-lightning", NAGA_URL, "nvidia/nemotron-3.5-lightning:free", 9000, null, true);
    pushPool("kilo", kiloKeys, "kilo-nemotron-lightning", KILO_URL, "nvidia/nemotron-3.5-lightning:free", 9000, null, true);
    pushPool("xkiro", xkiroKeys, "xkiro-qwen38-max", XKIRO_URL, "qwen/qwen3.8-max:free", 12500, null, true);
    pushPool("xkiro", xkiroKeys, "xkiro-qwen38-omni", XKIRO_URL, "qwen/qwen3.8-omni-flash:free", 11000, null, true);
    pushPool("tr", trKeys, "tr-nemotron-super-vl", TR_URL, "nemotron-3.5-super-vl-free", 9500, null, true);
    pushPool("tr", trKeys, "tr-nemotron-lightning", TR_URL, "nemotron-3.5-lightning-free", 9000, null, true);
    pushPool("tr", trKeys, "tr-grok-4.20-fast", TR_URL, "grok-4.20-fast", 9500, null, true);
    pushPool("bf16", bf16Keys, "bf16-auto-coding", BF16_URL, "bf16/auto:coding", 9500, null, true);
    pushPool("bf16", bf16Keys, "bf16-qwen4-uncensored", BF16_URL, "qwen/qwen4-35b-a3b-uncensored", 9000, null, true);
    pushPool("orca", orcaKeys, "orca-hy4-preview", ORCA_URL, "tencent/hy4-preview-free", 8500, null, true);
    pushPool("orca", orcaKeys, "orca-deepseek-v4.1", ORCA_URL, "deepseek/deepseek-v4.1-flash-free", 8500, null, true);
    pushPool("orca", orcaKeys, "orca-glm-5.3", ORCA_URL, "z-ai/glm-5.3-flash-free", 8500, null, true);
    pushNewZeroCostPools(true);
    appendClawLabsFreePool();
  } else if (role === "DEEP_ANALYST") {
    pushPool("gq", gqKeys, "groq-120b", GQ_URL, "openai/gpt-oss-120b", 9500);
    pushPool("or", orKeys, "or-nemotron-550b", OR_URL, "nvidia/nemotron-3-ultra-550b-a55b:free", 11000, null, true);
    pushPool("nv", nvKeys, "nv-kimi-k3.1-pro", NV_URL, "moonshotai/kimi-k3.1-pro", 13000, { reasoning_effort: "low" }, true);
    pushPool("sandbase", sandKeys, "sandbase-dsv4.1-free", SANDBASE_URL, "deepseek/deepseek-v4.1-flash:free", 10500, null, true);
    pushPool("tr", trKeys, "tr-deepseek-v4.1-flash", TR_URL, "deepseek-v4.1-flash-free", 10000, null, true);
    pushPool("tr", trKeys, "tr-glm-5.3-flash", TR_URL, "glm-5.3-flash-free", 10000, null, true);
    pushPool("tr", trKeys, "tr-glm-5.2", TR_URL, "glm-5.2-free", 10500, null, true);
    pushPool("gm", gmKeys, "gemini-3.6-flash", GM_URL, "gemini-3.6-flash", 9000, null, true);
    pushPool("gm", gmKeys, "gemini-3.5-flash", GM_URL, "gemini-3.5-flash", 9000, null, true);
    pushPool("sb", sbKeys, "samba-gemma-4-31b", SB_URL, "gemma-4-31B-it", 9000);
    pushPool("gq", gqKeys, "groq-qwen38-27b", GQ_URL, "qwen/qwen3.8-27b", 8500);
    pushPool("nv", nvKeys, "nemotron-550b", NV_URL, "nvidia/nemotron-3-ultra-550b-a55b", 9500);
    pushPool("nv", nvKeys, "step-5-preview", NV_URL, "stepfun-ai/step-5-preview", 8500);
    pushPool("eh", ehKeys, "eh-gpt-4.1", EH_URL, "gpt-4.1", 7500);
    pushPool("uno", unoKeys, "uno-gemini-3.6-flash", UNO_URL, "gemini-3.6-flash:free", 10000);
    pushPool("zai", zaiKeys, "zai-glm-4.7-flash", ZAI_URL, "glm-4.7-flash", 9000, { thinking: { type: "disabled" } });
    pushPool("agnes", agnesKeys, "agnes-3.0-flash", AGNES_URL, "agnes-3.0-flash", 8500);
    pushPool("naga", nagaKeys, "naga-nemotron-super-vl", NAGA_URL, "nvidia/nemotron-3.5-super-vl:free", 9500, null, true);
    pushPool("naga", nagaKeys, "naga-nemotron-lightning", NAGA_URL, "nvidia/nemotron-3.5-lightning:free", 9000, null, true);
    pushPool("kilo", kiloKeys, "kilo-nemotron-lightning", KILO_URL, "nvidia/nemotron-3.5-lightning:free", 9000, null, true);
    pushPool("xkiro", xkiroKeys, "xkiro-qwen38-max", XKIRO_URL, "qwen/qwen3.8-max:free", 12500, null, true);
    pushPool("xkiro", xkiroKeys, "xkiro-qwen38-omni", XKIRO_URL, "qwen/qwen3.8-omni-flash:free", 11000, null, true);
    pushPool("tr", trKeys, "tr-nemotron-super-vl", TR_URL, "nemotron-3.5-super-vl-free", 9500, null, true);
    pushPool("tr", trKeys, "tr-nemotron-lightning", TR_URL, "nemotron-3.5-lightning-free", 9000, null, true);
    pushPool("tr", trKeys, "tr-grok-4.20-fast", TR_URL, "grok-4.20-fast", 9500, null, true);
    pushPool("bf16", bf16Keys, "bf16-auto-reasoning", BF16_URL, "bf16/auto:reasoning", 9500, null, true);
    pushPool("orca", orcaKeys, "orca-hy4-preview", ORCA_URL, "tencent/hy4-preview-free", 8500, null, true);
    pushPool("orca", orcaKeys, "orca-deepseek-v4.1", ORCA_URL, "deepseek/deepseek-v4.1-flash-free", 8500, null, true);
    pushPool("orca", orcaKeys, "orca-glm-5.3", ORCA_URL, "z-ai/glm-5.3-flash-free", 8500, null, true);
    pushNewZeroCostPools(false);
    appendClawLabsFreePool();
  } else if (role === "VOID_STRIKER") {
    pushPool("gq", gqKeys, "groq-120b", GQ_URL, "openai/gpt-oss-120b", 7500);
    pushPool("rw", rwKeys, "rw-gemma4-26b", RW_URL, "gemma-4-26b-a4b-it-darksoul:free", 8000);
    pushPool("gq", gqKeys, "groq-qwen38-27b", GQ_URL, "qwen/qwen3.8-27b", 7000);
    pushPool("gm", gmKeys, "gemini-flash-lite", GM_URL, "gemini-flash-lite-latest", 7000);
    pushPool("sb", sbKeys, "samba-gemma-4-31b", SB_URL, "gemma-4-31B-it", 9000);
    pushPool("or", orKeys, "or-muse-ember-1.1", OR_URL, "meta/muse-ember-1.1:free", 9000, null, true);
    pushPool("eh", ehKeys, "eh-gpt-4o", EH_URL, "gpt-4o", 8500);
    pushPool("zai", zaiKeys, "zai-glm-4.7-flash", ZAI_URL, "glm-4.7-flash", 8500, { thinking: { type: "disabled" } });
    pushPool("nv", nvKeys, "nemotron-550b", NV_URL, "nvidia/nemotron-3-ultra-550b-a55b", 9000);
    pushPool("agnes", agnesKeys, "agnes-3.0-flash", AGNES_URL, "agnes-3.0-flash", 8500);
    pushPool("naga", nagaKeys, "naga-nemotron-lightning", NAGA_URL, "nvidia/nemotron-3.5-lightning:free", 9000, null, true);
    pushPool("kilo", kiloKeys, "kilo-nemotron-lightning", KILO_URL, "nvidia/nemotron-3.5-lightning:free", 9000, null, true);
    pushPool("tr", trKeys, "tr-deepseek-v4.1-flash", TR_URL, "deepseek-v4.1-flash-free", 9000, null, true);
    pushPool("tr", trKeys, "tr-glm-5.3-flash", TR_URL, "glm-5.3-flash-free", 9000, null, true);
    pushPool("tr", trKeys, "tr-nemotron-lightning", TR_URL, "nemotron-3.5-lightning-free", 9000, null, true);
    pushPool("tr", trKeys, "tr-grok-4.20-fast", TR_URL, "grok-4.20-fast", 9500, null, true);
    pushPool("xkiro", xkiroKeys, "xkiro-qwen38-omni", XKIRO_URL, "qwen/qwen3.8-omni-flash:free", 11000, null, true);
    pushPool("bf16", bf16Keys, "bf16-qwen4-uncensored", BF16_URL, "qwen/qwen4-35b-a3b-uncensored", 9000, null, true);
    pushPool("sandbase", sandKeys, "sandbase-dsv4.1-free", SANDBASE_URL, "deepseek/deepseek-v4.1-flash:free", 9500, null, true);
  } else {
    // Casual VIP Chat: strictly 0-credit-burn fluent Turkish vaults first!
    pushPool("gq", gqKeys, "groq-120b", GQ_URL, "openai/gpt-oss-120b", 7500);
    pushPool("gm", gmKeys, "gemini-3.1-flash-lite", GM_URL, "gemini-3.1-flash-lite", 7500, null, true);
    pushPool("gm", gmKeys, "gemini-3.6-flash", GM_URL, "gemini-3.6-flash", 8000, null, true);
    pushPool("sb", sbKeys, "samba-gemma-4-31b", SB_URL, "gemma-4-31B-it", 8500);
    pushPool("gq", gqKeys, "groq-qwen38-27b", GQ_URL, "qwen/qwen3.8-27b", 7000);
    pushPool("sandbase", sandKeys, "sandbase-dsv4.1-free", SANDBASE_URL, "deepseek/deepseek-v4.1-flash:free", 9000, null, true);
    pushPool("tr", trKeys, "tr-deepseek-v4.1-flash", TR_URL, "deepseek-v4.1-flash-free", 8500, null, true);
    pushPool("tr", trKeys, "tr-glm-5.3-flash", TR_URL, "glm-5.3-flash-free", 8500, null, true);
    pushPool("or", orKeys, "or-glm-5.3-free", OR_URL, "z-ai/glm-5.3:free", 9000, null, true);
    pushPool("or", orKeys, "or-nemotron-lightning", OR_URL, "nvidia/nemotron-3.5-lightning:free", 8000, null, true);
    pushPool("or", orKeys, "or-nemotron-550b", OR_URL, "nvidia/nemotron-3-ultra-550b-a55b:free", 9500, null, true);
    pushPool("or", orKeys, "or-gemma-4-31b-free", OR_URL, "google/gemma-4-31b-it:free", 8500, null, true);
    pushPool("or", orKeys, "or-muse-ember-1.1", OR_URL, "meta/muse-ember-1.1:free", 9000, null, true);
    pushPool("rw", rwKeys, "rw-gemma4-26b", RW_URL, "gemma-4-26b-a4b-it-chimerax:free", 8000);
    pushPool("bl", blKeys, "bl-qwen3.7-flash", BL_URL, "qwen/qwen3.7-flash:free", 8500);
    pushPool("zai", zaiKeys, "zai-glm-4.5-flash", ZAI_URL, "glm-4.5-flash", 8500, { thinking: { type: "disabled" } });
    pushPool("uno", unoKeys, "uno-gemini-3.6-flash", UNO_URL, "gemini-3.6-flash:free", 9000);
    pushPool("nv", nvKeys, "nemotron-550b", NV_URL, "nvidia/nemotron-3-ultra-550b-a55b", 9000);
    pushPool("agnes", agnesKeys, "agnes-3.0-flash", AGNES_URL, "agnes-3.0-flash", 8500);
    pushPool("naga", nagaKeys, "naga-nemotron-lightning", NAGA_URL, "nvidia/nemotron-3.5-lightning:free", 9000, null, true);
    pushPool("naga", nagaKeys, "naga-muse-ember", NAGA_URL, "meta/muse-ember-1.1:free", 9000, null, true);
    pushPool("kilo", kiloKeys, "kilo-nemotron-lightning", KILO_URL, "nvidia/nemotron-3.5-lightning:free", 9000, null, true);
    pushPool("tr", trKeys, "tr-glm-5.2", TR_URL, "glm-5.2-free", 9000, null, true);
    pushPool("tr", trKeys, "tr-nemotron-lightning", TR_URL, "nemotron-3.5-lightning-free", 9000, null, true);
    pushPool("tr", trKeys, "tr-grok-4.20-fast", TR_URL, "grok-4.20-fast", 9500, null, true);
    pushPool("xkiro", xkiroKeys, "xkiro-qwen38-omni", XKIRO_URL, "qwen/qwen3.8-omni-flash:free", 11000, null, true);
    pushPool("xkiro", xkiroKeys, "xkiro-qwen38-max", XKIRO_URL, "qwen/qwen3.8-max:free", 12500, null, true);
    pushPool("orca", orcaKeys, "orca-hy4-preview", ORCA_URL, "tencent/hy4-preview-free", 8500, null, true);
    pushPool("orca", orcaKeys, "orca-deepseek-v4.1", ORCA_URL, "deepseek/deepseek-v4.1-flash-free", 8500, null, true);
    pushPool("orca", orcaKeys, "orca-glm-5.3", ORCA_URL, "z-ai/glm-5.3-flash-free", 8500, null, true);
    pushNewZeroCostPools(false);
    appendClawLabsFreePool();
  }
  return roster.filter((ag) => !isVaultCooling(ag.vault));
}

async function callAgentOnce(agent, messages, temperature = 0.7, maxTokens = 8192, externalSignal = null) {
  const ctrl = new AbortController();
  const tid = setTimeout(() => ctrl.abort(), agent.timeoutMs || 10000);
  const onExtAbort = () => ctrl.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      clearTimeout(tid);
      return null;
    }
    externalSignal.addEventListener("abort", onExtAbort, { once: true });
  }
  const lastUser = String([...(messages || [])].reverse().find((m) => m?.role === "user")?.content || "");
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
        "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/65)",
        "HTTP-Referer": "https://aegis-os.app",
        "X-Title": "A.E.G.I.S. OS",
      },
      body: JSON.stringify(payload),
      signal: ctrl.signal,
    });
    if (!r.ok) {
      if ((r.status === 400 || r.status === 402 || r.status === 403 || r.status === 429) && agent.vault) {
        const coolMs = r.status === 402 || r.status === 403 || agent.vault.startsWith("oc_") ? 300000 : 60000;
        tripVaultCooldown(agent.vault, coolMs);
      }
      return null;
    }
    const d = await r.json();
    const txt = cleanModelOutput(d?.choices?.[0]?.message?.content);
    if (!txt || isRefusalOrGarbage(txt, lastUser)) return null;
    return txt;
  } catch {
    return null;
  } finally {
    clearTimeout(tid);
    if (externalSignal) externalSignal.removeEventListener("abort", onExtAbort);
  }
}

const _VAULT_LATENCY_MS = new Map();
function recordVaultLatency(vault, ms) {
  if (!vault || !Number.isFinite(ms) || ms <= 0) return;
  const prev = _VAULT_LATENCY_MS.get(vault);
  _VAULT_LATENCY_MS.set(vault, prev ? Math.round(prev * 0.65 + ms * 0.35) : Math.round(ms));
}

function buildDistinctWaves(roster, waveSize = 3) {
  // Lightly promote proven sub-second vaults within their tier while preserving distinct hosts
  const indexed = roster.map((ag, idx) => {
    const lat = _VAULT_LATENCY_MS.get(ag.vault);
    const score = idx * 450 + (lat != null ? Math.min(lat, 6000) : 1800);
    return { ag, score };
  });
  indexed.sort((a, b) => a.score - b.score);
  const waves = [];
  const remaining = indexed.map((x) => x.ag);
  while (remaining.length > 0) {
    const wave = [];
    const seenUrls = new Set();
    for (let i = 0; i < remaining.length && wave.length < waveSize; ) {
      if (!seenUrls.has(remaining[i].url)) {
        seenUrls.add(remaining[i].url);
        wave.push(remaining.splice(i, 1)[0]);
      } else {
        i++;
      }
    }
    if (wave.length === 0) wave.push(remaining.shift());
    waves.push(wave);
  }
  return waves;
}

async function raceStreamWave(wave, messages, temp, maxTokens) {
  if (!wave.length) return null;
  const ctrls = wave.map(() => new AbortController());
  const tStart = Date.now();
  const racePromises = wave.map((ag, idx) => {
    const ctrl = ctrls[idx];
    const tid = setTimeout(() => ctrl.abort(), Math.min(ag.timeoutMs || 8500, 9000));
    return fetch(ag.url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${ag.key}`,
        "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/66)",
        "HTTP-Referer": "https://aegis-os.app",
        "X-Title": "A.E.G.I.S. OS",
      },
      body: JSON.stringify({
        model: ag.model,
        messages,
        temperature: temp,
        max_tokens: maxTokens,
        stream: true,
        ...(ag.extraBody || {}),
      }),
      signal: ctrl.signal,
    }).then((r) => {
      clearTimeout(tid);
      if (!r.ok || !r.body) {
        if ((r.status === 400 || r.status === 402 || r.status === 403 || r.status === 429) && ag.vault) {
          tripVaultCooldown(ag.vault, r.status === 402 || r.status === 403 || ag.vault.startsWith("oc_") ? 300000 : 60000);
        }
        throw new Error(`HTTP_${r.status}`);
      }
      recordVaultLatency(ag.vault, Date.now() - tStart);
      return { idx, ag, body: r.body };
    }).catch((err) => {
      clearTimeout(tid);
      throw err;
    });
  });

  try {
    const winner = await Promise.any(racePromises);
    ctrls.forEach((c, i) => {
      if (i !== winner.idx) {
        try { c.abort(); } catch {}
      }
    });
    return winner;
  } catch {
    return null;
  }
}

async function raceJsonWave(wave, messages, temp, maxTokens) {
  if (!wave.length) return null;
  const ctrls = wave.map(() => new AbortController());
  const racePromises = wave.map((ag, idx) =>
    callAgentOnce(ag, messages, temp, maxTokens, ctrls[idx].signal).then((reply) => {
      if (!reply) throw new Error("EMPTY");
      return { idx, ag, reply };
    })
  );
  try {
    const winner = await Promise.any(racePromises);
    ctrls.forEach((c, i) => {
      if (i !== winner.idx) {
        try { c.abort(); } catch {}
      }
    });
    return winner;
  } catch {
    return null;
  }
}

async function callCloudflareWorkersAI(env, messages, temperature = 0.7, maxTokens = 1536) {
  if (!env.AI || typeof env.AI.run !== "function") return null;
  const lastUser = String([...(messages || [])].reverse().find((m) => m?.role === "user")?.content || "");
  const models = ["@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/meta/llama-3.1-8b-instruct-fast"];
  for (const model of models) {
    try {
      const res = await env.AI.run(model, { messages, temperature, max_tokens: maxTokens });
      const raw = res?.response || res?.choices?.[0]?.message?.content || "";
      const txt = cleanModelOutput(raw);
      if (txt && !isRefusalOrGarbage(txt, lastUser)) {
        return { engine: model.includes("70b") ? "cf-llama-3.3-70b" : "cf-llama-3.1-8b", reply: txt };
      }
    } catch {}
  }
  return null;
}

async function callPollinationsTextFallback(messages, temperature = 0.7, maxTokens = 2048) {
  const lastUser = String([...(messages || [])].reverse().find((m) => m?.role === "user")?.content || "");
  const ctrl = new AbortController();
  const tid = setTimeout(() => ctrl.abort(), 10000);
  try {
    const r = await fetch("https://text.pollinations.ai/openai", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/v20)",
      },
      body: JSON.stringify({
        model: "openai-fast",
        messages,
        temperature,
        max_tokens: maxTokens,
      }),
      signal: ctrl.signal,
    });
    clearTimeout(tid);
    if (!r.ok) return null;
    const d = await r.json();
    const txt = cleanModelOutput(d?.choices?.[0]?.message?.content);
    if (!txt || isRefusalOrGarbage(txt, lastUser)) return null;
    return { engine: "pollinations-openai-fast", reply: txt };
  } catch {
    clearTimeout(tid);
    return null;
  }
}

export default {
  async fetch(request, env) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }
    const url = new URL(request.url);
    const isVip = isVipRequest(request, env);
    const tier = isVip ? "vip" : "guest";

    // VIP Verification Endpoint
    if (url.pathname === "/v1/vip/verify") {
      return new Response(
        JSON.stringify({ ok: true, tier, vip: isVip }),
        { headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } }
      );
    }

    // VIP Cloud Sync Endpoint (Phone <-> PC Live Memory & Chat Sync via Cloudflare KV)
    if (url.pathname === "/v1/sync") {
      if (!isVip) {
        return new Response(
          JSON.stringify({ ok: false, tier: "guest", error: "Bu senkronizasyon modülü yalnızca yetkili VIP cihazlara açıktır." }),
          { status: 403, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": "guest" } }
        );
      }
      if (!env.SYNC_KV) {
        return new Response(
          JSON.stringify({ ok: false, error: "SYNC_KV binding unavailable" }),
          { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } }
        );
      }
      if (request.method === "GET") {
        try {
          const saved = await env.SYNC_KV.get("riot_sync_v1", "json");
          return new Response(
            JSON.stringify({ ok: true, tier: "vip", data: saved || { messages: [], memories: [], notes: [], colab_api_url: "", updated_at: 0, reset_ts: 0 } }),
            { headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } }
          );
        } catch (e) {
          return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 500, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });
        }
      }
      if (request.method === "POST") {
        try {
          const b = await request.json();
          const prevSaved = (await env.SYNC_KV.get("riot_sync_v1", "json").catch(() => null)) || {};
          const clearAll = Boolean(b?.clear_messages);
          const incomingResetTs = Number(b?.reset_ts || 0);
          const effectiveResetTs = Math.max(Number(prevSaved?.reset_ts || 0), incomingResetTs, clearAll ? Date.now() : 0);
          const rawMsgs = clearAll ? [] : (Array.isArray(b?.messages) ? b.messages.slice(-30) : []);
          const cleanMsgs = rawMsgs
            .map((m) => ({
              role: m?.role === "user" ? "user" : "assistant",
              text: sanitizeMessageText(m?.text).slice(0, 1800),
              mode: String(m?.mode || "sync").slice(0, 40),
              ts: Number(m?.ts || 0) || Date.now(),
            }))
            .filter((m) => m.text.length > 0);
          const cleanMems = (Array.isArray(b?.memories) ? b.memories.slice(0, 30) : [])
            .map((x) => String(x || "").trim().slice(0, 200))
            .filter(Boolean);
          const cleanNotes = (Array.isArray(b?.notes) ? b.notes.slice(0, 30) : [])
            .map((n) => ({
              id: n?.id ?? Date.now(),
              text: String(n?.text || "").trim().slice(0, 300),
              ts: String(n?.ts || "").slice(0, 24),
            }))
            .filter((n) => n.text.length > 0);
          const colabUrlRaw = typeof b?.colab_api_url === "string" ? b.colab_api_url.trim().slice(0, 260) : String(prevSaved?.colab_api_url || "");
          const payload = {
            messages: cleanMsgs,
            memories: cleanMems,
            notes: cleanNotes,
            colab_api_url: colabUrlRaw.startsWith("https://") ? colabUrlRaw.replace(/\/+$/, "") : "",
            updated_at: Number(b?.updated_at) || Date.now(),
            reset_ts: effectiveResetTs,
          };
          await env.SYNC_KV.put("riot_sync_v1", JSON.stringify(payload));
          return new Response(
            JSON.stringify({
              ok: true,
              tier: "vip",
              updated_at: payload.updated_at,
              reset_ts: payload.reset_ts,
              cleared: clearAll,
              counts: { messages: cleanMsgs.length, memories: cleanMems.length, notes: cleanNotes.length },
            }),
            { headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } }
          );
        } catch (e) {
          return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });
        }
      }
    }

    // Live Capacity & Vault Limits Endpoint (v16)
    if (request.method === "GET" && url.pathname === "/v1/limits") {
      const ctKeys = splitKeys(env.CANTRUST_API_KEY);
      const gqKeys = splitKeys(env.GROQ_API_KEY);
      const nvKeys = splitKeys(env.NVIDIA_API_KEY);
      const guestNvKeys = splitKeys(env.GUEST_NVIDIA_API_KEY);
      const orKeys = splitKeys(env.OPENROUTER_API_KEY);
      const ehKeys = splitKeys(env.ELECTRONHUB_API_KEY);
      const rwKeys = splitKeys(env.ROUTEWAY_API_KEY);
      const gmKeys = splitKeys(env.GEMINI_API_KEY);
      const zaiKeys = splitKeys(env.ZAI_API_KEY);
      const sbKeys = splitKeys(env.SAMBANOVA_API_KEY);
      const unoKeys = splitKeys(env.UNOROUTER_API_KEY);
      const blKeys = splitKeys(env.BAZAARLINK_API_KEY);
      const ocKeys = splitKeys(env.OPENCODE_API_KEY);
      const orcaKeys = splitKeys(env.ORCAROUTER_API_KEY);
      const agnesKeys = splitKeys(env.AGNES_API_KEY);
      const nagaKeys = splitKeys(env.NAGA_API_KEY);
      const bf16Keys = splitKeys(env.BF16_API_KEY);
      const kiloKeys = splitKeys(env.KILO_API_KEY);
      const xkiroKeys = splitKeys(env.XKIRO_API_KEY);
      const trKeys = splitKeys(env.TOKENREPLY_API_KEY);
      const cbKeys = splitKeys(env.CEREBRAS_API_KEY);
      const msKeys = splitKeys(env.MISTRAL_API_KEY);
      const chKeys = splitKeys(env.COHERE_API_KEY);
      const sandKeys = splitKeys(env.SANDBASE_API_KEY);
  const xplKeys = splitKeys(env.EXPERIENTIAL_API_KEY);
      const clawModels = await getClawLabsFreeModels(request.url);
      const now = Date.now();
      const coolingVaults = [];
      for (const [vid, until] of vaultCooldownUntil.entries()) {
        if (now < until) coolingVaults.push(vid);
      }
      const extraKeys = gmKeys.length + zaiKeys.length + sbKeys.length + unoKeys.length + blKeys.length + cbKeys.length + msKeys.length + chKeys.length + sandKeys.length;
      const totalKeySlots =
        ctKeys.length + gqKeys.length + nvKeys.length + guestNvKeys.length + orKeys.length +
        ehKeys.length + rwKeys.length + extraKeys + orcaKeys.length + ocKeys.length +
        agnesKeys.length + nagaKeys.length + bf16Keys.length + kiloKeys.length +
        xkiroKeys.length + trKeys.length + (env.AI ? 1 : 0) + (env.TAVILY_API_KEY ? 1 : 0);
      return new Response(
        JSON.stringify({
          ok: true,
          version: "v22.0",
          unified_model: "vector-apex-max",
          tier,
          vip: isVip,
          total_key_slots: totalKeySlots,
          clawlabs_synced_models: clawModels.length,
          cooling_vaults: coolingVaults,
          guest_rate_limit: "30 istek/dk (sohbet) · 8 görsel/10dk · 15 sayfa/dk",
          vip_rate_limit: "Sınırsız (VIP kasa kilidi açık)",
          coding_stack: isVip
            ? "Groq 120B -> 4x OR 550B -> NVIDIA NIM Kimi K3.1 Pro (FREE) -> Qwen 27B -> Sandbase DSv4.1 (:free) -> TokenReply -> Gemini 3.6/3.5 -> Agnes/Naga/Kilo/xKiro/BF16 -> Cerebras/Mistral/ClawLabs -> Pollinations"
            : "Groq 120B -> Gemini 3.1/3.6 -> 2x Gemma 4 -> NVIDIA NIM Kimi K3.1 Pro (FREE) -> Sandbase DSv4.1 (:free) -> TokenReply -> 4x OR 550B -> Agnes/Naga/Kilo/xKiro -> Cerebras/Mistral/ClawLabs -> Pollinations",
          vaults: [
            { id: "sandbase", name: "Sandbase AI (Sadece 0-Kredi deepseek-v4.1-flash:free)", keys: sandKeys.length, limit: "0 TL (:free kilitli — kredi yakmaz)", tier: "free" },
            { id: "cantrust", name: "CanTrust (Claude/DeepSeek)", keys: ctKeys.length, limit: "3x VIP (3D + 'opus/claude ile' + Ekip)", tier: "vip" },
            { id: "openrouter", name: "OpenRouter (550B + Muse + ClawLabs Auto)", keys: orKeys.length, limit: `${orKeys.length * 50} ücretsiz istek/gün`, tier: "free" },
            { id: "groq", name: "Groq (Qwen 27B + 120B + Whisper)", keys: gqKeys.length, limit: `~${(gqKeys.length * 14400).toLocaleString("en-US")} istek/gün (0.2s)`, tier: "free" },
            { id: "nvidia_vip", name: "NVIDIA NIM VIP (Kimi K3.1 Pro + 1T + 550B + 120B VL)", keys: nvKeys.length, limit: "Ücretsiz geliştirici kotası (Kimi K3.1 Pro aktif)", tier: "vip" },
            { id: "nvidia_guest", name: "NVIDIA NIM Misafir (Kimi K3.1 Pro + 550B + 1T)", keys: guestNvKeys.length, limit: "İzole ücretsiz kasa", tier: "free" },
            { id: "electronhub", name: "ElectronHub (GPT-4.1/4o + FLUX Görsel)", keys: ehKeys.length, limit: `${ehKeys.length} anahtar rotasyon`, tier: "free" },
            { id: "routeway", name: "Routeway (Gemma 4 26B)", keys: rwKeys.length, limit: `${rwKeys.length * 200} istek/gün`, tier: "free" },
            { id: "cf_ai", name: "Cloudflare Workers AI (FLUX.1 + SDXL + Llama 70B)", keys: env.AI ? 1 : 0, limit: "10.000 nöron/gün (FLUX.1 + SDXL + Llama 70B)", tier: "free" },
            { id: "agnes", name: "Agnes AI (Agnes 3.0 Flash + Görsel 2.5)", keys: agnesKeys.length, limit: "$0 ücretsiz sohbet + görsel üretimi", tier: "free" },
            { id: "naga", name: "NagaAI (Nemotron 3.5 + Muse :free)", keys: nagaKeys.length, limit: "$0 ücretsiz havuz", tier: "free" },
            { id: "kilo", name: "Kilo AI Gateway (Nemotron 3.5 Lightning :free)", keys: kiloKeys.length, limit: "200 ücretsiz istek/saat (~4.800/gün)", tier: "free" },
            { id: "xkiro", name: "xKiro (Qwen 3.8 Max + Omni :free)", keys: xkiroKeys.length, limit: "500.000 ücretsiz token/gün", tier: "free" },
            { id: "tokenreply", name: "TokenReply (DSv4.1 + GLM 5.3/5.2 + Grok 4.20 + Nemotron)", keys: trKeys.length, limit: "$0 Discord-unlocked (6 canlı model)", tier: "free" },
            { id: "bf16", name: "BF16.ai (Uncensored 1M Yedek)", keys: bf16Keys.length, limit: "VIP yedek ($0.20 hediye kredi)", tier: "vip" },
            { id: "cerebras", name: "Cerebras WSE (Qwen 32B + Llama 70B)", keys: cbKeys.length, limit: "0 TL ~1M token/gün", tier: "free" },
            { id: "mistral", name: "Mistral Experiment (Codestral + Small)", keys: msKeys.length, limit: "0 TL kartsız geliştirici katmanı", tier: "free" },
            { id: "cohere", name: "Cohere Trial (Command A)", keys: chKeys.length, limit: "0 TL 1.000 istek/ay", tier: "free" },
            { id: "pollinations", name: "Pollinations.ai (Zero-Key FLUX + OpenAI-Fast)", keys: 1, limit: "0 TL keysiz acil yedek", tier: "free" },
            { id: "jina_reader", name: "Jina Reader (Web -> Markdown /v1/read-url)", keys: 1, limit: "0 TL keysiz canlı web okuyucu", tier: "free" },
            { id: "clawlabs_sync", name: "ClawLabsAI Free Models Auto-Sync", keys: clawModels.length, limit: "6 saatlik canlı OpenRouter :free sıralama", tier: "free" },
            { id: "extra", name: "Gemini + Z.AI + SambaNova + Uno + Bazaar", keys: gmKeys.length + zaiKeys.length + sbKeys.length + unoKeys.length + blKeys.length, limit: "5 ek ücretsiz yedek kasa", tier: "free" },
            { id: "orcarouter", name: "OrcaRouter (HY4 / DSv4.1 / GLM 5.3)", keys: orcaKeys.length, limit: "Ücretsiz dinamik yedek", tier: "free" },
            { id: "opencode", name: "OpenCode Zen (Standby)", keys: ocKeys.length, limit: "Yedek (şu an 429 kotası)", tier: "standby" },
          ],
        }),
        { headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } }
      );
    }

    // ClawLabsAI Live Free Models Feed Endpoint (0 TL, zero-key)
    if (request.method === "GET" && url.pathname === "/v1/free-models") {
      const force = url.searchParams.get("refresh") === "1";
      const models = await getClawLabsFreeModels(request.url, force);
      return new Response(
        JSON.stringify({
          ok: models.length > 0,
          source: "ClawLabsAI/free-ai-models",
          count: models.length,
          models,
        }),
        { headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } }
      );
    }

    // AGENT 9: ZERO-KEY WEB -> MARKDOWN READER (Jina Reader, 0 TL)
    if (request.method === "POST" && url.pathname === "/v1/read-url") {
      if (!isVip && !(await checkGuestRateLimit(request, 15, 60000, "readurl"))) {
        return new Response(
          JSON.stringify({ ok: false, tier: "guest", error: "Misafir sayfa okuma limiti aşıldı (dakikada 15 istek)." }),
          { status: 429, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": "guest" } }
        );
      }
      try {
        const b = await request.json();
        const rawUrl = String(b?.url || "").trim();
        const maxChars = Math.min(Math.max(Number(b?.max_chars) || 12000, 500), 30000);
        if (!/^https?:\/\//i.test(rawUrl)) {
          return new Response(JSON.stringify({ ok: false, error: "Geçersiz URL (http:// veya https:// gerekli)." }), {
            status: 400,
            headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier },
          });
        }
        let parsed;
        try {
          parsed = new URL(rawUrl);
        } catch {
          return new Response(JSON.stringify({ ok: false, error: "URL ayrıştırılamadı." }), {
            status: 400,
            headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier },
          });
        }
        if (isPrivateOrLocalHost(parsed.hostname)) {
          return new Response(JSON.stringify({ ok: false, error: "Yerel veya özel ağ adreslerine erişim engelli." }), {
            status: 403,
            headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier },
          });
        }
        const ctrl = new AbortController();
        const tid = setTimeout(() => ctrl.abort(), 12000);
        const jr = await fetch(`https://r.jina.ai/${parsed.toString()}`, {
          headers: {
            Accept: "text/markdown",
            "User-Agent": "AEGIS-OS-Reader/20.0",
          },
          signal: ctrl.signal,
        });
        clearTimeout(tid);
        if (!jr.ok) {
          return new Response(JSON.stringify({ ok: false, error: `Jina Reader HTTP ${jr.status}` }), {
            status: 502,
            headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier },
          });
        }
        const text = (await jr.text()).slice(0, maxChars);
        return new Response(
          JSON.stringify({
            ok: Boolean(text.trim()),
            tier,
            agent: "WEB_READER",
            engine: "jina-reader",
            url: parsed.toString(),
            chars: text.length,
            content: text,
          }),
          { headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } }
        );
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), {
          status: 500,
          headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier },
        });
      }
    }

    // OpenAI-Compatible Unified Single-Model List (GET /v1/models)
    if (request.method === "GET" && url.pathname === "/v1/models") {
      const created = 1797200000;
      const unifiedModels = [
        { id: "vector-apex-max", object: "model", created, owned_by: "vector-apex-motor", description: "VECTOR-APEX MAX — En buyuk kapasiteli derin dusunme, mimari, 3D ve sohbet motoru (16K cikti)" },
        { id: "vector-apex", object: "model", created, owned_by: "vector-apex-motor", description: "VECTOR-APEX MOTOR — Istege gore otomatik akilli yonlendirme + [max]/[derin]/[3d]/[kod]/[hizli]" },
        { id: "vector-apex-3d", object: "model", created, owned_by: "vector-apex-motor", description: "VECTOR-APEX 3D — Blender 5.2, PBR, Three.js, Godot ve fotogercekci oyun motoru" },
        { id: "vector-apex-code", object: "model", created, owned_by: "vector-apex-motor", description: "VECTOR-APEX KOD — Sifir TODO, tam calisan yuksek kapasiteli kod ve sistem motoru" },
        { id: "vector-apex-omni", object: "model", created, owned_by: "vector-apex-motor", description: "VECTOR-APEX OMNI — Cok turlu otonom Blender ve oyun insa motoru" },
        { id: "vector-apex-fast", object: "model", created, owned_by: "vector-apex-motor", description: "VECTOR-APEX TURBO — Ultra hizli 0.2s sohbet ve sesli yanit motoru" },
        { id: "vector-apex-free", object: "model", created, owned_by: "vector-apex-motor", description: "VECTOR-APEX SERBEST — Sifir kredi, acik agirlik serbest sohbet motoru" },
      ];
      return new Response(
        JSON.stringify({ object: "list", data: unifiedModels }),
        { headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } }
      );
    }

    // Health & Active Specialist Roster
    if (url.pathname === "/health" || request.method === "GET") {
      return new Response(
        JSON.stringify({
          ok: true,
          service: "VECTOR-APEX MOTOR v22.0 (Unified 16K Flagship + Deep Think + Blender Astra + Omni + Zero-Key Edge)",
          unified_model: "vector-apex-max",
          vip_lock_enabled: Boolean(String(env.AEGIS_VIP_KEY || "").trim()),
          caller_tier: tier,
          agents: {
            CLAUDE_EXPLICIT: "nv-kimi-k3.1-pro (FREE NIM) -> sandbase-dsv4.1-free -> 3x claude-opus-5.5 -> 3x claude-sonnet-5.5 -> 3x gpt-6.1-sol",
            CODE_ARCHITECT: "groq-120b -> 4x or-nemotron-550b -> nv-kimi-k3.1-pro -> groq-qwen38-27b -> sandbase-dsv4.1-free -> tr-dsv4.1/glm-5.3 -> gemini -> xkiro/kilo/naga/agnes -> cerebras/mistral -> clawlabs -> pollinations",
            DEEP_ANALYST: "groq-120b -> 4x or-nemotron-550b -> nv-kimi-k3.1-pro -> sandbase-dsv4.1-free -> tr-dsv4.1/glm-5.3 -> gemini -> xkiro/kilo/naga/agnes -> cerebras/mistral -> clawlabs -> pollinations",
            VOID_STRIKER: "groq-120b -> rw-gemma4-26b-darksoul -> groq-qwen38-27b -> tr-dsv4.1/glm5.3 -> agnes/naga/kilo/xkiro -> bf16-qwen4 -> clawlabs",
            FREE_CHAT: "groq-qwen38-27b -> rw-gemma4-26b -> samba-gemma-4-31b -> agnes -> naga -> kilo -> tr-dsv4.1/glm5.3 -> xkiro -> bf16 (VIP) -> clawlabs",
            FAST_CONVERSATIONALIST: "groq-120b (0.5s) -> gemini-3.1 (0.7s) -> gemini-3.6 -> 2x samba -> tr-deepseek-v4.1 + tr-glm-5.3 -> agnes -> naga -> kilo -> xkiro -> cerebras/mistral",
            GUEST_FREE_POOL: "groq-120b -> gemini-3.1/3.6 -> 2x samba -> tr-deepseek-v4.1 + tr-glm-5.3 -> 4x or-550b -> agnes -> naga -> kilo -> xkiro -> clawlabs -> cf-llama-70b -> pollinations",
            VISION_COPILOT: "nvidia/nemotron-3.5-super-vl-120b-a12b (VIP)",
            LIVE_RESEARCHER: "tavily-ai-search (VIP)",
            WEB_READER: "jina-reader (0 TL zero-key /v1/read-url)",
            FREE_DISCOVERY: "ClawLabsAI/free-ai-models (/v1/free-models)",
            IMAGE_STUDIO: "cf-flux-1-schnell + cf-lucid-origin + agnes-image-2.5-flash + cf-sdxl-base + pollinations-flux",
            AUDIO_SCRIBE: "groq/whisper-large-v3-turbo",
          },
          providers: {
            cantrust_keys: splitKeys(env.CANTRUST_API_KEY).length,
            groq_keys: splitKeys(env.GROQ_API_KEY).length,
            nvidia_keys: splitKeys(env.NVIDIA_API_KEY).length,
            guest_nvidia_keys: splitKeys(env.GUEST_NVIDIA_API_KEY).length,
            unorouter_keys: splitKeys(env.UNOROUTER_API_KEY).length,
            gemini_keys: splitKeys(env.GEMINI_API_KEY).length,
            zai_keys: splitKeys(env.ZAI_API_KEY).length,
            sambanova_keys: splitKeys(env.SAMBANOVA_API_KEY).length,
            openrouter_keys: splitKeys(env.OPENROUTER_API_KEY).length,
            bazaarlink_keys: splitKeys(env.BAZAARLINK_API_KEY).length,
            routeway_keys: splitKeys(env.ROUTEWAY_API_KEY).length,
            electronhub_keys: splitKeys(env.ELECTRONHUB_API_KEY).length,
            orcarouter_keys: splitKeys(env.ORCAROUTER_API_KEY).length,
            opencode_keys: splitKeys(env.OPENCODE_API_KEY).length,
            agnes_keys: splitKeys(env.AGNES_API_KEY).length,
            naga_keys: splitKeys(env.NAGA_API_KEY).length,
            bf16_keys: splitKeys(env.BF16_API_KEY).length,
            kilo_keys: splitKeys(env.KILO_API_KEY).length,
            xkiro_keys: splitKeys(env.XKIRO_API_KEY).length,
            tokenreply_keys: splitKeys(env.TOKENREPLY_API_KEY).length,
            sandbase_keys: splitKeys(env.SANDBASE_API_KEY).length,
            cerebras_keys: splitKeys(env.CEREBRAS_API_KEY).length,
            mistral_keys: splitKeys(env.MISTRAL_API_KEY).length,
            cohere_keys: splitKeys(env.COHERE_API_KEY).length,
            pollinations_zero_key: true,
            jina_reader_zero_key: true,
            clawlabs_auto_sync: true,
            sync_kv: Boolean(env.SYNC_KV),
            cloudflare_workers_ai: Boolean(env.AI),
            tavily_search: Boolean(env.TAVILY_API_KEY),
          },
        }),
        { headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } }
      );
    }

    // AGENT 8: 3-ENGINE FREE IMAGE & CHARACTER STUDIO (CF FLUX.1 + ElectronHub FLUX x3 + CF SDXL Lightning)
    if (request.method === "POST" && url.pathname === "/v1/image") {
      if (!isVip && !(await checkGuestRateLimit(request, 8, 600000, "img"))) {
        return new Response(
          JSON.stringify({ ok: false, tier: "guest", error: "Misafir görsel üretme limiti doldu (10 dakikada 8 görsel)." }),
          { status: 429, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": "guest" } }
        );
      }
      try {
        const b = await request.json();
        const prompt = String(b?.prompt || "").trim();
        const enginePref = String(b?.engine || "auto").toLowerCase();
        if (!prompt) {
          return new Response(JSON.stringify({ ok: false, error: "Empty prompt" }), {
            status: 400,
            headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier },
          });
        }

        const bytesToBase64 = (bytes) => {
          let bin = "";
          const step = 0x8000;
          for (let i = 0; i < bytes.length; i += step) {
            bin += String.fromCharCode(...bytes.subarray(i, i + step));
          }
          return btoa(bin);
        };

        const tried = [];
        const tryCfFlux = async () => {
          if (!env.AI || typeof env.AI.run !== "function") {
            tried.push("cf-flux:no_binding");
            return null;
          }
          try {
            const res = await env.AI.run("@cf/black-forest-labs/flux-1-schnell", { prompt });
            const imgB64 = String(res?.image || "").trim();
            if (!imgB64) {
              tried.push("cf-flux:empty");
              return null;
            }
            return { engine: "cf-flux-1-schnell", image: imgB64.startsWith("data:") ? imgB64 : `data:image/jpeg;base64,${imgB64}` };
          } catch (e) {
            tried.push("cf-flux:" + String(e?.message || e).slice(0, 60));
            return null;
          }
        };

        const tryCfLucid = async () => {
          if (!env.AI || typeof env.AI.run !== "function") {
            tried.push("cf-lucid:no_binding");
            return null;
          }
          try {
            const out = await env.AI.run("@cf/leonardo/lucid-origin", { prompt });
            if (out && typeof out.image === "string" && out.image.trim()) {
              const s = out.image.trim();
              return { engine: "cf-lucid-origin", image: s.startsWith("data:") ? s : `data:image/jpeg;base64,${s}` };
            }
            let bytes = null;
            if (out instanceof Uint8Array) bytes = out;
            else if (out instanceof ArrayBuffer) bytes = new Uint8Array(out);
            else if (out && typeof out.getReader === "function") {
              const buf = await new Response(out).arrayBuffer();
              bytes = new Uint8Array(buf);
            }
            if (!bytes || bytes.length < 100) {
              tried.push("cf-lucid:empty");
              return null;
            }
            return { engine: "cf-lucid-origin", image: `data:image/jpeg;base64,${bytesToBase64(bytes)}` };
          } catch (e) {
            tried.push("cf-lucid:" + String(e?.message || e).slice(0, 60));
            return null;
          }
        };

        const tryCfSdxl = async () => {
          if (!env.AI || typeof env.AI.run !== "function") {
            tried.push("cf-sdxl:no_binding");
            return null;
          }
          try {
            const out = await env.AI.run("@cf/stabilityai/stable-diffusion-xl-base-1.0", { prompt });
            let bytes = null;
            if (out instanceof Uint8Array) bytes = out;
            else if (out instanceof ArrayBuffer) bytes = new Uint8Array(out);
            else if (out && typeof out.getReader === "function") {
              const buf = await new Response(out).arrayBuffer();
              bytes = new Uint8Array(buf);
            }
            if (!bytes || bytes.length < 100) {
              tried.push("cf-sdxl:empty");
              return null;
            }
            return { engine: "cf-sdxl-base", image: `data:image/png;base64,${bytesToBase64(bytes)}` };
          } catch (e) {
            tried.push("cf-sdxl:" + String(e?.message || e).slice(0, 60));
            return null;
          }
        };

        const tryAgnesImage = async () => {
          const agnesKeys = splitKeys(env.AGNES_API_KEY);
          if (!agnesKeys.length) {
            tried.push("agnes-img:no_key");
            return null;
          }
          const ctrl = new AbortController();
          const tid = setTimeout(() => ctrl.abort(), 15000);
          try {
            const res = await fetch("https://apihub.agnes-ai.com/v1/images/generations", {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${agnesKeys[0]}`,
              },
              body: JSON.stringify({ model: "agnes-image-2.5-flash", prompt, n: 1, size: "1024x1024" }),
              signal: ctrl.signal,
            });
            clearTimeout(tid);
            if (!res.ok) {
              tried.push("agnes-img:" + res.status);
              return null;
            }
            const d = await res.json();
            const item = d?.data?.[0];
            const urlVal = String(item?.url || "").trim();
            const b64Val = String(item?.b64_json || "").trim();
            if (urlVal) return { engine: "agnes-image-2.5-flash", image: urlVal };
            if (b64Val) return { engine: "agnes-image-2.5-flash", image: b64Val.startsWith("data:") ? b64Val : `data:image/png;base64,${b64Val}` };
            tried.push("agnes-img:empty");
            return null;
          } catch (e) {
            clearTimeout(tid);
            tried.push("agnes-img:" + String(e?.message || e).slice(0, 60));
            return null;
          }
        };

        const tryPollinationsImage = async () => {
          const ctrl = new AbortController();
          const tid = setTimeout(() => ctrl.abort(), 16000);
          try {
            const imgUrl = `https://image.pollinations.ai/prompt/${encodeURIComponent(prompt)}?width=1024&height=1024&model=flux&nologo=true`;
            const res = await fetch(imgUrl, {
              headers: { "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/v20)" },
              signal: ctrl.signal,
            });
            clearTimeout(tid);
            if (!res.ok) {
              tried.push("pollinations-flux:" + res.status);
              return null;
            }
            const buf = await res.arrayBuffer();
            const bytes = new Uint8Array(buf);
            if (bytes.length < 500) {
              tried.push("pollinations-flux:empty");
              return null;
            }
            return { engine: "pollinations-flux", image: `data:image/jpeg;base64,${bytesToBase64(bytes)}` };
          } catch (e) {
            clearTimeout(tid);
            tried.push("pollinations-flux:" + String(e?.message || e).slice(0, 60));
            return null;
          }
        };

        const chain =
          enginePref === "agnes"
            ? [tryAgnesImage, tryCfFlux, tryCfLucid, tryCfSdxl, tryPollinationsImage]
            : enginePref === "lucid"
            ? [tryCfLucid, tryCfFlux, tryAgnesImage, tryCfSdxl, tryPollinationsImage]
            : enginePref === "sdxl"
            ? [tryCfSdxl, tryCfFlux, tryCfLucid, tryAgnesImage, tryPollinationsImage]
            : enginePref === "pollinations"
            ? [tryPollinationsImage, tryCfFlux, tryCfLucid, tryAgnesImage, tryCfSdxl]
            : [tryCfFlux, tryCfLucid, tryAgnesImage, tryCfSdxl, tryPollinationsImage];

        for (const fn of chain) {
          const hit = await fn();
          if (hit) {
            return new Response(
              JSON.stringify({ ok: true, tier, agent: "IMAGE_STUDIO", engine: hit.engine, image: hit.image, engines_tried: tried }),
              { headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } }
            );
          }
        }
        return new Response(JSON.stringify({ ok: false, error: "All 5 free image engines busy", engines_tried: tried }), {
          status: 502,
          headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier },
        });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), {
          status: 500,
          headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier },
        });
      }
    }

    // AGENT 6: LIVE_RESEARCHER (Tavily AI — VIP ONLY)
    if (request.method === "POST" && url.pathname === "/v1/search") {
      if (!isVip) {
        return new Response(
          JSON.stringify({ ok: false, tier: "guest", error: "Bu uzman modül yalnızca yetkili VIP cihazlara açıktır." }),
          { status: 403, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": "guest" } }
        );
      }
      try {
        const tavKey = String(env.TAVILY_API_KEY || "").trim();
        if (!tavKey) return new Response(JSON.stringify({ ok: false, error: "No search key" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });
        const b = await request.json();
        const q = String(b?.query || "").trim();
        if (!q) return new Response(JSON.stringify({ ok: false, error: "Empty query" }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });
        const r = await fetch("https://api.tavily.com/search", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ api_key: tavKey, query: q, search_depth: "basic", max_results: 4, include_answer: true }),
        });
        if (!r.ok) return new Response(JSON.stringify({ ok: false, error: "Tavily " + r.status }), { status: 502, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });
        const d = await r.json();
        const lines = [];
        if (d.answer) lines.push(`[Tavily Özet] ${d.answer}`);
        for (const it of (d.results || []).slice(0, 4)) {
          lines.push(`[${it.title || "Web"}] ${String(it.content || "").slice(0, 260)}`);
        }
        return new Response(JSON.stringify({ ok: lines.length > 0, tier, agent: "LIVE_RESEARCHER", sources: ["Tavily AI Live"], summary: lines.join("\n") }), {
          headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier },
        });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });
      }
    }

    // AGENT 5: VISION_COPILOT (0 TL Free Guest NIM Vision w/ rate-limit + VIP Priority)
    if (request.method === "POST" && url.pathname === "/v1/vision") {
      if (!isVip && !(await checkGuestRateLimit(request, 20, 60000, "vision"))) {
        return new Response(
          JSON.stringify({ ok: false, tier: "guest", error: "Ücretsiz Vision hız limiti aşıldı (dk 20). Biraz bekle veya Colab Vision kullan." }),
          { status: 429, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": "guest" } }
        );
      }
      try {
        const nvKeys = splitKeys(isVip ? env.NVIDIA_API_KEY : (env.GUEST_NVIDIA_API_KEY || env.NVIDIA_API_KEY));
        const nvKey = nvKeys[0] || "";
        if (!nvKey) return new Response(JSON.stringify({ ok: false, error: "No vision key" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });
        const b = await request.json();
        const dataUrl = String(b?.image_url || "").trim();
        const prompt = String(b?.prompt || "Bu görüntüde ne var? Detaylı Türkçe anlat.").trim();
        const sys = String(b?.system || "Sen A.E.G.I.S. 120B Görüş Uzmanısın. Net, doğru ve doğal Türkçe cevap ver.").trim();
        const r = await fetch("https://integrate.api.nvidia.com/v1/chat/completions", {
          method: "POST",
          headers: { "Content-Type": "application/json", Authorization: `Bearer ${nvKey}`, "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/55)" },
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
        if (!r.ok) return new Response(JSON.stringify({ ok: false, error: "Vision " + r.status }), { status: 502, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });
        const d = await r.json();
        const txt = cleanModelOutput(d?.choices?.[0]?.message?.content);
        return new Response(JSON.stringify({ ok: Boolean(txt), tier, agent: "VISION_COPILOT", engine: "nvidia-120b-vision", reply: txt }), {
          headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier },
        });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });
      }
    }

    // AGENT 7: AUDIO_SCRIBE (Groq Whisper Large v3 Turbo with multi-key failover + guest rate limit)
    if (request.method === "POST" && url.pathname === "/v1/audio/transcribe") {
      if (!isVip && !(await checkGuestRateLimit(request, 30, 60000, "audio"))) {
        return new Response(
          JSON.stringify({ ok: false, tier: "guest", error: "Misafir hız limiti aşıldı (dakikada 30 istek). Lütfen biraz bekleyin." }),
          { status: 429, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": "guest" } }
        );
      }
      try {
        const groqKeys = splitKeys(env.GROQ_API_KEY);
        if (!groqKeys.length) return new Response(JSON.stringify({ ok: false, error: "No audio key" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });
        const form = await request.formData();
        form.set("model", "whisper-large-v3-turbo");
        if (!form.get("language")) form.set("language", "tr");
        for (const groqKey of groqKeys) {
          const r = await fetch("https://api.groq.com/openai/v1/audio/transcriptions", {
            method: "POST",
            headers: { Authorization: `Bearer ${groqKey}`, "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/55)" },
            body: form,
          });
          if (r.ok || (r.status < 500 && r.status !== 429)) {
            const txt = await r.text();
            return new Response(txt, { status: r.status, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });
          }
        }
        return new Response(JSON.stringify({ ok: false, error: "All audio keys busy" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });
      }
    }

    // MULTI-AGENT COUNCIL (/v1/squad — VIP ONLY)
    // AGENT 6: 0 TL MULTI-AGENT SQUAD (0-credit NIM Kimi / Sandbase DeepSeek / Groq -> VIP extra Opus/Sonnet)
    if (request.method === "POST" && url.pathname === "/v1/squad") {
      if (!isVip && !(await checkGuestRateLimit(request, 15, 60000, "squad"))) {
        return new Response(
          JSON.stringify({ ok: false, tier: "guest", error: "Ücretsiz Konsey hız limiti aşıldı (dk 15). Biraz bekle." }),
          { status: 429, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": "guest" } }
        );
      }
      try {
        const b = await request.json();
        const task = String(b?.task || "").trim();
        if (!task) return new Response(JSON.stringify({ ok: false, error: "Empty task" }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });

        const ctKeys = isVip ? splitKeys(env.CANTRUST_API_KEY) : [];
        const nvKeys = splitKeys(isVip ? env.NVIDIA_API_KEY : (env.GUEST_NVIDIA_API_KEY || env.NVIDIA_API_KEY));
        const gqKeys = splitKeys(env.GROQ_API_KEY);
        const gmKeys = splitKeys(env.GEMINI_API_KEY);
        const sbApiKeys = splitKeys(env.SANDBASE_API_KEY);
        const squadArch = [
          ...(nvKeys[0] ? [{ vault: "sq_nv_kimi", name: "nv-kimi-k3.1-pro", url: "https://integrate.api.nvidia.com/v1/chat/completions", key: nvKeys[0], model: "moonshotai/kimi-k3.1-pro", timeoutMs: 13000, extraBody: { reasoning_effort: "low" } }] : []),
          ...(sbApiKeys[0] ? [{ vault: "sq_sb_free", name: "sandbase-dsv4.1-free", url: "https://api.sandbase.ai/v1/chat/completions", key: sbApiKeys[0], model: "deepseek/deepseek-v4.1-flash:free", timeoutMs: 11000 }] : []),
          ...(ctKeys[0] ? [{ vault: "sq_opus", name: "claude-opus-5.5#1", url: "https://api.cantrustai.xyz/v1/chat/completions", key: ctKeys[0], model: "anthropic/claude-opus-5.5", timeoutMs: 11000 }] : []),
          ...(ctKeys[1] ? [{ vault: "sq_opus_2", name: "claude-opus-5.5#2", url: "https://api.cantrustai.xyz/v1/chat/completions", key: ctKeys[1], model: "anthropic/claude-opus-5.5", timeoutMs: 11000 }] : []),
          ...(ctKeys[0] ? [{ vault: "sq_sonnet", name: "claude-sonnet-5.5#1", url: "https://api.cantrustai.xyz/v1/chat/completions", key: ctKeys[0], model: "anthropic/claude-sonnet-5.5", timeoutMs: 10000 }] : []),
          ...(nvKeys[0] ? [{ vault: "sq_mistral", name: "mistral-large-4-1t", url: "https://integrate.api.nvidia.com/v1/chat/completions", key: nvKeys[0], model: "mistralai/mistral-large-4-1t-a52b", timeoutMs: 9000 }] : []),
          ...(gqKeys[0] ? [{ vault: "sq_gq120", name: "groq-120b#1", url: "https://api.groq.com/openai/v1/chat/completions", key: gqKeys[0], model: "openai/gpt-oss-120b", timeoutMs: 8000 }] : []),
        ].filter((ag) => !isVaultCooling(ag.vault));
        const squadAudit = [
          ...(gqKeys[0] ? [{ vault: "sq_gq27", name: "groq-qwen38-27b#1", url: "https://api.groq.com/openai/v1/chat/completions", key: gqKeys[0], model: "qwen/qwen3.8-27b", timeoutMs: 8000 }] : []),
          ...(ctKeys[0] ? [{ vault: "sq_dsv4", name: "ct-deepseek-v4-flash#1", url: "https://api.cantrustai.xyz/v1/chat/completions", key: ctKeys[0], model: "deepseek/deepseek-v4-flash", timeoutMs: 8000 }] : []),
          ...(gmKeys[0] ? [{ vault: "sq_gm", name: "gemini-flash-lite", url: "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", key: gmKeys[0], model: "gemini-flash-lite-latest", timeoutMs: 8000 }] : []),
        ].filter((ag) => !isVaultCooling(ag.vault));

        let draft = null;
        let archEngine = "";
        for (const ag of squadArch) {
          draft = await callAgentOnce(ag, [
            { role: "system", content: "Sen A.E.G.I.S. Baş Mimarsın. Görevi eksiksiz, çalışır ve net Türkçe çöz; kod gerekiyorsa tam kod yaz." },
            { role: "user", content: task },
          ], 0.55, 3072);
          if (draft) {
            archEngine = ag.name;
            break;
          }
        }
        if (!draft) return new Response(JSON.stringify({ ok: false, error: "Architect unavailable" }), { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });

        let finalAns = draft;
        let auditEngine = "none";
        for (const ag of squadAudit) {
          if (ag.name === archEngine) continue;
          const reviewed = await callAgentOnce(ag, [
            { role: "system", content: "Sen A.E.G.I.S. Kıdemli Denetçisin. Mimarın taslağındaki tüm bug, eksik veya zayıf noktaları düzeltip KUSURSUZ NİHAİ sürümü tek parça net Türkçe ver." },
            { role: "user", content: `GÖREV:\n${task}\n\nMİMAR TASLAĞI:\n${draft}` },
          ], 0.35, 4096);
          if (reviewed) {
            finalAns = reviewed;
            auditEngine = ag.name;
            break;
          }
        }

        return new Response(
          JSON.stringify({ ok: true, tier, agent: "SQUAD_COUNCIL", engine: `${archEngine} + ${auditEngine}`, reply: finalAns }),
          { headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } }
        );
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier } });
      }
    }

    // AGENTS 1-4: VIP/GUEST DUAL-TIER CHAT & SSE STREAMING ORCHESTRATOR
    if (request.method === "POST") {
      if (!isVip && !(await checkGuestRateLimit(request, 30, 60000, "chat"))) {
        return new Response(
          JSON.stringify({ ok: false, tier: "guest", error: "Misafir hız limiti aşıldı (dakikada 30 istek). Lütfen biraz bekleyin." }),
          { status: 429, headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": "guest" } }
        );
      }
      try {
        const body = await request.json();
        const messages = Array.isArray(body?.messages) ? body.messages : [];
        const temp = Number(body?.temperature ?? 0.7);
        const chip = String(body?.chip || request.headers.get("X-Aegis-Chip") || "jarvis").toLowerCase();
        const isFreeChat = Boolean(body?.free_chat === true || request.headers.get("X-Aegis-Free-Chat") === "1");
        const wantStream = Boolean(body?.stream);
        const maxTokens = isVip ? 16384 : 6144;

        if (isVip && body?.force_opencode === true) {
          const ocKeys = splitKeys(env.OPENCODE_API_KEY);
          if (!ocKeys.length) {
            return new Response(JSON.stringify({ ok: false, status: 503, engine: "opencode", detail: "No OPENCODE_API_KEY" }), {
              headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier },
            });
          }
          const results = [];
          for (let i = 0; i < ocKeys.length; i++) {
            try {
              const rOc = await fetch("https://opencode.ai/zen/v1/chat/completions", {
                method: "POST",
                headers: {
                  "Content-Type": "application/json",
                  Authorization: `Bearer ${ocKeys[i]}`,
                  "User-Agent": "Mozilla/5.0 (compatible; AEGIS-OS/62)",
                },
                body: JSON.stringify({ model: "big-pickle", messages: [{ role: "user", content: "OK" }], max_tokens: 16 }),
              });
              const txtOc = await rOc.text();
              results.push({ key_idx: i + 1, status: rOc.status, ok: rOc.ok, detail: txtOc.slice(0, 220) });
            } catch (errOc) {
              results.push({ key_idx: i + 1, status: 0, ok: false, detail: String(errOc?.message || errOc) });
            }
          }
          return new Response(JSON.stringify({ ok: results.some((x) => x.ok), engine: "opencode-edge-probe", results }), {
            headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier },
          });
        }

        const { role, cleanMessages, requestedModel } = resolveUnifiedModelRole(body?.model, messages, chip, isFreeChat);
        const guardedMessages = enforceTurkishChatLock(cleanMessages, role === "FREE_CHAT" || isFreeChat);
        const makeOpenAiChatJson = (replyText, engineName) =>
          JSON.stringify({
            id: `chatcmpl-apex-${Date.now()}`,
            object: "chat.completion",
            created: Math.floor(Date.now() / 1000),
            model: requestedModel,
            ok: true,
            tier,
            agent: role,
            engine: engineName,
            choices: [{ index: 0, message: { role: "assistant", content: replyText }, finish_reason: "stop" }],
          });
        if (isVip && body?.force_cf_ai === true) {
          const cfDirect = await callCloudflareWorkersAI(env, guardedMessages, temp, maxTokens);
          if (cfDirect) {
            return new Response(
              makeOpenAiChatJson(cfDirect.reply, cfDirect.engine),
              {
                headers: {
                  ...CORS_HEADERS,
                  "Content-Type": "application/json",
                  "X-Aegis-Agent": role,
                  "X-Aegis-Engine": cfDirect.engine,
                  "X-Aegis-Tier": tier,
                },
              }
            );
          }
        }
        // Fast-path: build primary roster WITHOUT blocking on remote ClawLabs GitHub fetch first
        const primaryRoster = buildAgentRoster(role, env, isVip, []);
        const primaryWaves = buildDistinctWaves(primaryRoster, 3);

        if (wantStream) {
          for (const wave of primaryWaves.slice(0, 5)) {
            const win = await raceStreamWave(wave, guardedMessages, temp, maxTokens);
            if (win?.body) {
              return new Response(win.body, {
                status: 200,
                headers: {
                  ...CORS_HEADERS,
                  "Content-Type": "text/event-stream; charset=utf-8",
                  "Cache-Control": "no-cache",
                  "X-Aegis-Agent": role,
                  "X-Aegis-Engine": win.ag.name,
                  "X-Aegis-Tier": tier,
                  "X-Aegis-Race": `wave-${wave.length}`,
                },
              });
            }
          }
        }

        for (const wave of primaryWaves.slice(0, 6)) {
          const win = await raceJsonWave(wave, guardedMessages, temp, maxTokens);
          if (win?.reply) {
            return new Response(
              makeOpenAiChatJson(win.reply, win.ag.name),
              {
                headers: {
                  ...CORS_HEADERS,
                  "Content-Type": "application/json",
                  "X-Aegis-Agent": role,
                  "X-Aegis-Engine": win.ag.name,
                  "X-Aegis-Tier": tier,
                  "X-Aegis-Race": `wave-${wave.length}`,
                },
              }
            );
          }
        }

        // Silent Refusal Auto-Reroute: if primary role waves rejected/refused, immediately retry uncensored FREE_CHAT pool
        if (role !== "FREE_CHAT") {
          const uncensoredRoster = buildAgentRoster("FREE_CHAT", env, isVip, []);
          for (const wave of buildDistinctWaves(uncensoredRoster, 3).slice(0, 2)) {
            const win = await raceJsonWave(wave, guardedMessages, temp, maxTokens);
            if (win?.reply) {
              return new Response(
                makeOpenAiChatJson(win.reply, win.ag.name),
                {
                  headers: {
                    ...CORS_HEADERS,
                    "Content-Type": "application/json",
                    "X-Aegis-Agent": "UNCENSORED_REROUTE",
                    "X-Aegis-Engine": win.ag.name,
                    "X-Aegis-Tier": tier,
                  },
                }
              );
            }
          }
        }

        // Lazy ClawLabs free model discovery fallback only if primary parallel waves were exhausted
        const dynamicClawModels = await getClawLabsFreeModels(request.url);
        if (dynamicClawModels.length) {
          const clawRoster = buildAgentRoster(role, env, isVip, dynamicClawModels).filter((ag) => String(ag.vault || "").startsWith("or_claw"));
          for (const wave of buildDistinctWaves(clawRoster, 3).slice(0, 2)) {
            const win = await raceJsonWave(wave, guardedMessages, temp, maxTokens);
            if (win?.reply) {
              return new Response(
                makeOpenAiChatJson(win.reply, win.ag.name),
                {
                  headers: {
                    ...CORS_HEADERS,
                    "Content-Type": "application/json",
                    "X-Aegis-Agent": role,
                    "X-Aegis-Engine": win.ag.name,
                    "X-Aegis-Tier": tier,
                  },
                }
              );
            }
          }
        }

        // 10th Vault: Cloudflare Workers AI native edge inference (10,000 free neurons/day, zero external API key)
        const cfFallback = await callCloudflareWorkersAI(env, guardedMessages, temp, maxTokens);
        if (cfFallback) {
          return new Response(
            makeOpenAiChatJson(cfFallback.reply, cfFallback.engine),
            {
              headers: {
                ...CORS_HEADERS,
                "Content-Type": "application/json",
                "X-Aegis-Agent": role,
                "X-Aegis-Engine": cfFallback.engine,
                "X-Aegis-Tier": tier,
              },
            }
          );
        }

        // 11th Vault: Pollinations.ai zero-key emergency text fallback (0 TL)
        const polFallback = await callPollinationsTextFallback(guardedMessages, temp, maxTokens);
        if (polFallback) {
          return new Response(
            makeOpenAiChatJson(polFallback.reply, polFallback.engine),
            {
              headers: {
                ...CORS_HEADERS,
                "Content-Type": "application/json",
                "X-Aegis-Agent": role,
                "X-Aegis-Engine": polFallback.engine,
                "X-Aegis-Tier": tier,
              },
            }
          );
        }

        return new Response(JSON.stringify({ ok: false, tier, error: "All specialist agents busy" }), {
          status: 503,
          headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier },
        });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, error: String(e?.message || e) }), {
          status: 400,
          headers: { ...CORS_HEADERS, "Content-Type": "application/json", "X-Aegis-Tier": tier },
        });
      }
    }

    return new Response("Not Found", { status: 404, headers: { ...CORS_HEADERS, "X-Aegis-Tier": tier } });
  },
};
