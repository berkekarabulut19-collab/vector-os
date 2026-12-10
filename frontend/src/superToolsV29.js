// language: JavaScript, file: frontend/src/superToolsV29.js, target: React 18 + Android APK
// 10 Brand-New 100% Zero-API-Key, Offline-First Power Engines for V.E.C.T.O.R. OS v29.0
import { fetchStandaloneFinance, sendStandaloneMobileAI } from "./api.js";

const WATER_KEY = "vector_water_v29";
const TASKS_KEY = "vector_tasks_v29";
const VAULT_KEY = "vector_quick_vault_v29";
const VOCAB_KEY = "vector_vocab_known_v29";

// #1 — Smart Math, Percentage & Live Unit/Currency Converter (0 API Key)
export async function smartCalculateOrConvert(rawInput) {
  const q = String(rawInput || "").trim();
  const low = q.replace(/İ/g, "i").replace(/I/g, "ı").toLowerCase();
  if (!q) return { ok: false, result: "" };

  // Live currency conversion: "500 dolar kaç tl", "200 euro tl", "10000 tl kaç dolar"
  const mCur = low.match(/([\d.,]+)\s*(dolar|usd|euro|eur|sterlin|gbp|tl|try)\s*(?:kaç|kac|to|=)?\s*(tl|try|dolar|usd|euro|eur|sterlin|gbp)/);
  if (mCur) {
    const amt = parseFloat(mCur[1].replace(/\./g, "").replace(",", "."));
    if (!Number.isNaN(amt)) {
      const fin = await fetchStandaloneFinance("ALL");
      if (fin.ok && fin.data) {
        const rates = {
          tl: 1, try: 1,
          dolar: fin.data.USD_TRY || 38, usd: fin.data.USD_TRY || 38,
          euro: fin.data.EUR_TRY || 41, eur: fin.data.EUR_TRY || 41,
          sterlin: fin.data.GBP_TRY || 48, gbp: fin.data.GBP_TRY || 48,
        };
        const fromR = rates[mCur[2]];
        const toR = rates[mCur[3]];
        if (fromR && toR) {
          const val = (amt * fromR) / toR;
          return {
            ok: true,
            result: `${amt.toLocaleString("tr-TR")} ${mCur[2].toUpperCase()} ≈ ${val.toLocaleString("tr-TR", { maximumFractionDigits: 2 })} ${mCur[3].toUpperCase()}`,
          };
        }
      }
    }
  }

  // Percentage: "2500'ün yüzde 18'i" or "2500 % 18"
  const mPct = low.match(/([\d.,]+)(?:'?[uüıi]n)?\s*(?:yüzde|%)\s*([\d.,]+)/);
  if (mPct) {
    const base = parseFloat(mPct[1].replace(",", "."));
    const pct = parseFloat(mPct[2].replace(",", "."));
    if (!Number.isNaN(base) && !Number.isNaN(pct)) {
      const out = (base * pct) / 100;
      return { ok: true, result: `${base} sayısının %${pct}'i = ${out.toLocaleString("tr-TR", { maximumFractionDigits: 2 })}` };
    }
  }

  // Unit conversions (km/mil, kg/lb, c/f, m/ft, gb/mb)
  const mUnit = low.match(/([\d.,]+)\s*(km|mil|kg|lb|pound|cm|inç|inch|m|ft|feet|c|celsius|f|fahrenheit|gb|mb)\s*(?:kaç|kac|to|=)?\s*(km|mil|kg|lb|pound|cm|inç|inch|m|ft|feet|c|celsius|f|fahrenheit|gb|mb)/);
  if (mUnit) {
    const v = parseFloat(mUnit[1].replace(",", "."));
    const u1 = mUnit[2];
    const u2 = mUnit[3];
    let res = null;
    if (u1 === "km" && u2 === "mil") res = v * 0.621371;
    else if (u1 === "mil" && u2 === "km") res = v * 1.60934;
    else if (u1 === "kg" && (u2 === "lb" || u2 === "pound")) res = v * 2.20462;
    else if ((u1 === "lb" || u1 === "pound") && u2 === "kg") res = v * 0.453592;
    else if (u1 === "cm" && (u2 === "inç" || u2 === "inch")) res = v / 2.54;
    else if ((u1 === "inç" || u1 === "inch") && u2 === "cm") res = v * 2.54;
    else if (u1 === "m" && (u2 === "ft" || u2 === "feet")) res = v * 3.28084;
    else if ((u1 === "ft" || u1 === "feet") && u2 === "m") res = v / 3.28084;
    else if ((u1 === "c" || u1 === "celsius") && (u2 === "f" || u2 === "fahrenheit")) res = (v * 9) / 5 + 32;
    else if ((u1 === "f" || u1 === "fahrenheit") && (u2 === "c" || u2 === "celsius")) res = ((v - 32) * 5) / 9;
    else if (u1 === "gb" && u2 === "mb") res = v * 1024;
    else if (u1 === "mb" && u2 === "gb") res = v / 1024;
    if (res !== null) {
      return { ok: true, result: `${v} ${u1} = ${res.toLocaleString("tr-TR", { maximumFractionDigits: 3 })} ${u2}` };
    }
  }

  // Safe arithmetic evaluator (digits + operators only)
  const mathExpr = q.replace(/,/g, ".").replace(/x/gi, "*").replace(/÷/g, "/").replace(/\s+/g, "");
  if (/^[0-9+\-*/().%]+$/.test(mathExpr) && /[+\-*/]/.test(mathExpr)) {
    try {
      const val = Function(`"use strict"; return (${mathExpr});`)();
      if (typeof val === "number" && Number.isFinite(val)) {
        return { ok: true, result: `${q} = ${val.toLocaleString("tr-TR", { maximumFractionDigits: 4 })}` };
      }
    } catch {}
  }
  return { ok: false, result: "Hesaplama veya birim eşleşmedi (ör: 500 dolar kaç tl, 100 km mil, (450*12)/3)." };
}

// #2 — Cryptographic Password Generator & Entropy Analyzer (100% Offline)
export function generateStrongPassword(length = 16, useSymbols = true) {
  const lower = "abcdefghijkmnopqrstuvwxyz";
  const upper = "ABCDEFGHJKLMNPQRSTUVWXYZ";
  const nums = "23456789";
  const syms = "!@#$%^&*-_+=?";
  const pool = lower + upper + nums + (useSymbols ? syms : "");
  const len = Math.max(8, Math.min(40, Number(length) || 16));
  const arr = new Uint32Array(len);
  if (typeof crypto !== "undefined" && crypto.getRandomValues) crypto.getRandomValues(arr);
  else for (let i = 0; i < len; i++) arr[i] = Math.floor(Math.random() * 1e9);
  let out = "";
  for (let i = 0; i < len; i++) out += pool[arr[i] % pool.length];
  return out;
}

export function analyzePasswordStrength(pw) {
  const s = String(pw || "");
  if (!s) return { score: 0, label: "Boş", color: "#64748b", bits: 0 };
  let pool = 0;
  if (/[a-z]/.test(s)) pool += 26;
  if (/[A-Z]/.test(s)) pool += 26;
  if (/[0-9]/.test(s)) pool += 10;
  if (/[^a-zA-Z0-9]/.test(s)) pool += 24;
  const bits = Math.round(s.length * Math.log2(Math.max(2, pool)));
  if (bits >= 80) return { score: 100, label: "Çelik Zırh (Kırılamaz)", color: "#00f5a0", bits };
  if (bits >= 60) return { score: 78, label: "Güçlü", color: "#00e5ff", bits };
  if (bits >= 40) return { score: 52, label: "Orta", color: "#ff9f1c", bits };
  return { score: 25, label: "Zayıf", color: "#ff2a4a", bits };
}

// #3 — Instant QR Code Builder (URL / Wi-Fi / WhatsApp / Text)
export function buildQrPayload({ mode = "text", text = "", ssid = "", pass = "", phone = "" }) {
  if (mode === "wifi") {
    return `WIFI:T:WPA;S:${String(ssid || "").trim()};P:${String(pass || "").trim()};;`;
  }
  if (mode === "wa") {
    const digits = String(phone || "").replace(/[^0-9]/g, "");
    const clean = digits.startsWith("0") && digits.length === 11 ? "90" + digits.slice(1) : digits;
    return `https://wa.me/${clean}${text ? `?text=${encodeURIComponent(text)}` : ""}`;
  }
  return String(text || "").trim();
}
export function buildQrImageUrl(payload) {
  if (!payload) return "";
  return `https://api.qrserver.com/v1/create-qr-code/?size=220x220&margin=8&data=${encodeURIComponent(payload)}`;
}

// #4 — Daily Water & Hydration Tracker (with V.O.I.D. Roast!)
export function getWaterToday() {
  const today = new Date().toISOString().slice(0, 10);
  try {
    const d = JSON.parse(localStorage.getItem(WATER_KEY) || "{}");
    if (d.date === today) return { ml: Number(d.ml || 0), goal: Number(d.goal || 2500), date: today };
  } catch {}
  return { ml: 0, goal: 2500, date: today };
}
export function addWaterMl(deltaMl = 250) {
  const cur = getWaterToday();
  const next = { ...cur, ml: Math.max(0, cur.ml + Number(deltaMl || 0)) };
  localStorage.setItem(WATER_KEY, JSON.stringify(next));
  return next;
}
export function getWaterStatusBrief(chip = "jarvis") {
  const w = getWaterToday();
  const pct = Math.round((w.ml / Math.max(1, w.goal)) * 100);
  const glasses = Math.round(w.ml / 250);
  if (chip === "ultron") {
    return pct < 50
      ? `Bugün sadece ${w.ml} ml (${glasses} bardak) su içmişsin aq! Beynin kuruyup kaktüse dönmüş, git bir bardak su iç!`
      : `Bugün ${w.ml} ml (%${pct}) su içmişsin. Hayatta kalmak için minimum çabayı göstermişsin.`;
  }
  return `Bugün toplam ${w.ml} ml (${glasses} bardak) su içtin kral — günlük hedefin %${pct} tamamlandı.`;
}

// #5 — Guided Breath & Stress Coach Presets (100% Offline)
export const BREATH_MODES = [
  { id: "calm", name: "4-7-8 Sakinleşme", phases: [{ lbl: "Nefes Al", sec: 4 }, { lbl: "Tut", sec: 7 }, { lbl: "Yavaşça Ver", sec: 8 }] },
  { id: "box", name: "4-4-4-4 Kutu (Odak)", phases: [{ lbl: "Nefes Al", sec: 4 }, { lbl: "Tut", sec: 4 }, { lbl: "Ver", sec: 4 }, { lbl: "Bekle", sec: 4 }] },
  { id: "energy", name: "5-5 Denge", phases: [{ lbl: "Derin Al", sec: 5 }, { lbl: "Derin Ver", sec: 5 }] },
];

// #6 — Fast Decision Spinner & 0-Key AI Pros/Cons Engine
export function pickRandomDecision(optionsText) {
  const items = String(optionsText || "")
    .split(/[,;\n]|(?:\s+(?:mı|mi|mu|mü|veya|ya da)\s+)/i)
    .map((x) => x.replace(/[?!.]+$/g, "").trim())
    .filter((x) => x.length >= 1);
  if (items.length < 2) return { ok: false, choice: "", items };
  const idx = Math.floor(Math.random() * items.length);
  return { ok: true, choice: items[idx], items };
}
export async function analyzeDecisionZeroKey(optionsText, chip = "jarvis") {
  const prompt = `Şu seçenekler arasında karar vermem gerekiyor: "${optionsText}". Her seçeneğin en net 1 artısını, 1 eksisini yaz ve sonunda tek bir kesin öneri seç.`;
  const r = await sendStandaloneMobileAI(prompt, [], chip);
  return r?.reply || "Karar analizi üretilemedi.";
}

// #8 — Daily Priority Tasks (To-Do) Engine (100% Offline + Voice)
export function getTasks() {
  try { return JSON.parse(localStorage.getItem(TASKS_KEY) || "[]"); } catch { return []; }
}
export function addTask(title, priority = "normal") {
  const clean = String(title || "").trim();
  if (!clean) return getTasks();
  const list = getTasks();
  list.unshift({ id: Date.now(), title: clean, priority: priority === "high" ? "high" : "normal", done: false });
  localStorage.setItem(TASKS_KEY, JSON.stringify(list.slice(0, 40)));
  return list;
}
export function toggleTask(id) {
  const list = getTasks().map((t) => (t.id === id ? { ...t, done: !t.done } : t));
  localStorage.setItem(TASKS_KEY, JSON.stringify(list));
  return list;
}
export function removeTask(id) {
  const list = getTasks().filter((t) => t.id !== id);
  localStorage.setItem(TASKS_KEY, JSON.stringify(list));
  return list;
}
export function getTasksBrief(chip = "jarvis") {
  const list = getTasks();
  const open = list.filter((t) => !t.done);
  if (!open.length) return "Açık görevin kalmadı kral, liste tertemiz!";
  const top = open.slice(0, 4).map((t) => t.title).join(", ");
  return chip === "ultron"
    ? `Bekleyen ${open.length} görevin var lan, hâlâ oyalanıyorsun: ${top}.`
    : `Bekleyen ${open.length} görevin var kral: ${top}.`;
}

// #9 — Daily English Vocabulary Coach (Flashcards + Pronunciation)
export const DAILY_VOCAB_DECK = [
  { en: "Resilient", tr: "Dayanıklı, çabuk toparlanan", ex: "Stay resilient under pressure." },
  { en: "Leverage", tr: "Kaldıraç olarak kullanmak, avantaj sağlamak", ex: "Leverage AI to ship faster." },
  { en: "Inevitable", tr: "Kaçınılmaz", ex: "Success is inevitable with daily discipline." },
  { en: "Execute", tr: "İcra etmek, hayata geçirmek", ex: "Ideas are cheap; execute relentlessly." },
  { en: "Relentless", tr: "Durdurulamaz, amansız, azimli", ex: "Be relentless about quality." },
  { en: "Precision", tr: "Hassasiyet, kesinlik", ex: "Built with surgical precision." },
  { en: "Autonomous", tr: "Otonom, bağımsız çalışan", ex: "An autonomous neural operating system." },
  { en: "Breakthrough", tr: "Çığır açan buluş / atılım", ex: "This update is a real breakthrough." },
  { en: "Scalable", tr: "Ölçeklenebilir", ex: "Design a clean, scalable architecture." },
  { en: "Momentum", tr: "İvme, hız kazanma", ex: "Never lose your daily momentum." },
  { en: "Negotiate", tr: "Pazarlık etmek, müzakere etmek", ex: "Know your value before you negotiate." },
  { en: "Threshold", tr: "Eşik, sınır noktası", ex: "Push past your comfort threshold." },
];
export function getKnownVocab() {
  try { return JSON.parse(localStorage.getItem(VOCAB_KEY) || "[]"); } catch { return []; }
}
export function toggleKnownVocab(word) {
  const set = new Set(getKnownVocab());
  if (set.has(word)) set.delete(word);
  else set.add(word);
  const arr = [...set];
  localStorage.setItem(VOCAB_KEY, JSON.stringify(arr));
  return arr;
}

// #10 — Offline Quick Copy Vault (IBAN / Address / Snippets) + Text Analyzer
export function getQuickVault() {
  try { return JSON.parse(localStorage.getItem(VAULT_KEY) || "[]"); } catch { return []; }
}
export function addVaultItem(label, value) {
  const l = String(label || "").trim();
  const v = String(value || "").trim();
  if (!l || !v) return getQuickVault();
  const list = getQuickVault();
  list.unshift({ id: Date.now(), label: l, value: v });
  localStorage.setItem(VAULT_KEY, JSON.stringify(list.slice(0, 30)));
  return list;
}
export function removeVaultItem(id) {
  const list = getQuickVault().filter((x) => x.id !== id);
  localStorage.setItem(VAULT_KEY, JSON.stringify(list));
  return list;
}
export function analyzeTextStats(text) {
  const s = String(text || "");
  const chars = s.length;
  const words = s.trim() ? s.trim().split(/\s+/).length : 0;
  const sentences = s.trim() ? s.split(/[.!?]+/).filter((x) => x.trim()).length : 0;
  const readSec = Math.max(1, Math.round((words / 200) * 60));
  return { chars, words, sentences, readSec };
}
