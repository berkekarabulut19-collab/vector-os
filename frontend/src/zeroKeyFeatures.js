// language: JavaScript, file: frontend/src/zeroKeyFeatures.js, target: React 18 + Android APK
// 100% Zero-API-Key, PC-OFF Standalone Mobile Super-Suite (10 Features)
import {
  addMobileMemory,
  executeClientAction,
  fetchStandaloneEarthquakes,
  fetchStandaloneFinance,
  fetchStandaloneNews,
  fetchStandaloneWeather,
  sendStandaloneMobileAI,
  speakBrowserLocal,
} from "./api.js";

const ALERTS_KEY = "vector_price_alerts_v1";
const EXPENSES_KEY = "vector_expenses_v1";
const EMERGENCY_KEY = "vector_emergency_contact_v1";
const NOTES_KEY = "vector_mobile_notes_v1";
const HABITS_KEY = "vector_habits_v1";
const MACROS_KEY = "vector_custom_macros_v1";
const VOICE_MEMOS_KEY = "vector_voice_memos_v1";

// #12 — One-Tap & Voice Macro Automation Engine (Built-in + Custom Chains, 0 API Key!)
export const BUILTIN_MACROS = [
  { id: "morning", icon: "☀️", name: "Sabah Başlat", desc: "Sabah brifingi + kurlar + hava + disiplin özeti", builtin: true },
  { id: "drive", icon: "🚗", name: "Sürüşe Geç", desc: "Araç kokpiti + ses %90 + bildirim okuma aktif", builtin: true },
  { id: "night", icon: "🌙", name: "Gece Modu", desc: "Sessiz mod + fener kapat + yarınki disiplin özeti", builtin: true },
  { id: "focus", icon: "🎯", name: "Derin Odak", desc: "Sessiz mod + 25 dk odak başlangıcı + motivasyon", builtin: true },
];

export function getCustomMacros() {
  try { return JSON.parse(localStorage.getItem(MACROS_KEY) || "[]"); } catch { return []; }
}
export function addCustomMacro(name, command) {
  const n = String(name || "").trim();
  const c = String(command || "").trim();
  if (!n || !c) return getCustomMacros();
  const list = getCustomMacros();
  list.unshift({ id: "cm_" + Date.now(), icon: "⚡", name: n, desc: c, command: c, builtin: false });
  localStorage.setItem(MACROS_KEY, JSON.stringify(list.slice(0, 15)));
  return list;
}
export function removeCustomMacro(id) {
  const next = getCustomMacros().filter((m) => m.id !== id);
  localStorage.setItem(MACROS_KEY, JSON.stringify(next));
  return next;
}
export async function runMacroById(id, chip = "jarvis") {
  if (id === "morning") {
    const brief = await buildMorningBriefing(chip);
    speakBrowserLocal(brief, null, null, chip);
    return brief;
  }
  if (id === "drive") {
    executeClientAction({ type: "set_volume", level: 90 });
    window.__onCarBluetoothEvent?.({ connected: true, device: "V.E.C.T.O.R. AUTO v3" });
    const msg = "Sürüş makrosu aktif kral! Araç kokpiti açıldı, ses yüzde 90 yapıldı.";
    speakBrowserLocal(msg, null, null, chip);
    return msg;
  }
  if (id === "night") {
    executeClientAction({ type: "ringer_mode", mode: "silent" });
    executeClientAction({ type: "flashlight", enabled: false });
    const hab = getHabitStatusBrief(chip);
    const msg = `Gece modu aktif kral: telefon sessize alındı, fener kapatıldı. ${hab} İyi geceler.`;
    speakBrowserLocal(msg, null, null, chip);
    return msg;
  }
  if (id === "focus") {
    executeClientAction({ type: "ringer_mode", mode: "silent" });
    const msg = chip === "ultron"
      ? "Telefon sessizde. 25 dakika boyunca elini telefondan çek, sadece işine bak."
      : "Derin odak makrosu aktif kral: telefon sessize alındı, 25 dakikalık odak oturumu başladı.";
    speakBrowserLocal(msg, null, null, chip);
    return msg;
  }
  const custom = getCustomMacros().find((m) => m.id === id);
  if (custom) {
    const res = await sendStandaloneMobileAI(custom.command, [], chip);
    const rep = res?.reply || `${custom.name} makrosu çalıştırıldı.`;
    speakBrowserLocal(rep, null, null, chip);
    return rep;
  }
  return "Makro bulunamadı kral.";
}

// #13 — Instant Voice Memo & 0-API-Key AI Idea Vault
export function getVoiceMemos() {
  try { return JSON.parse(localStorage.getItem(VOICE_MEMOS_KEY) || "[]"); } catch { return []; }
}
export function addVoiceMemo(text, tag = "Fikir") {
  const clean = String(text || "").trim();
  if (!clean) return getVoiceMemos();
  const list = getVoiceMemos();
  list.unshift({
    id: Date.now(),
    text: clean,
    tag: String(tag || "Fikir").trim(),
    at: new Date().toLocaleString("tr-TR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }),
  });
  localStorage.setItem(VOICE_MEMOS_KEY, JSON.stringify(list.slice(0, 60)));
  return list;
}
export function removeVoiceMemo(id) {
  const next = getVoiceMemos().filter((m) => m.id !== id);
  localStorage.setItem(VOICE_MEMOS_KEY, JSON.stringify(next));
  return next;
}
export async function summarizeVoiceMemosZeroKey(chip = "jarvis") {
  const list = getVoiceMemos();
  if (!list.length) return "Kayıtlı sesli notun yok kral.";
  const joined = list.slice(0, 15).map((m, i) => `${i + 1}. [${m.tag} - ${m.at}] ${m.text}`).join("\n");
  const prompt = `Aşağıdaki sesli notları kısa maddeler ve net yapılacak aksiyonlar halinde Türkçe özetle:\n${joined}`;
  const res = await sendStandaloneMobileAI(prompt, [], chip);
  return res?.reply || joined;
}

// #11 — Habit & Discipline Tracker (V.O.I.D. Roast Mode + Daily Streaks!)
export function getHabits() {
  try { return JSON.parse(localStorage.getItem(HABITS_KEY) || "[]"); } catch { return []; }
}
export function addHabit(title) {
  const clean = String(title || "").trim();
  if (!clean) return getHabits();
  const list = getHabits();
  list.unshift({ id: Date.now(), title: clean, streak: 0, lastDone: "" });
  localStorage.setItem(HABITS_KEY, JSON.stringify(list.slice(0, 20)));
  return list;
}
export function toggleHabitDoneToday(id) {
  const today = new Date().toISOString().slice(0, 10);
  const list = getHabits().map((h) => {
    if (h.id !== id) return h;
    if (h.lastDone === today) return { ...h, lastDone: "", streak: Math.max(0, h.streak - 1) };
    return { ...h, lastDone: today, streak: (h.streak || 0) + 1 };
  });
  localStorage.setItem(HABITS_KEY, JSON.stringify(list));
  return list;
}
export function removeHabit(id) {
  const next = getHabits().filter((h) => h.id !== id);
  localStorage.setItem(HABITS_KEY, JSON.stringify(next));
  return next;
}
export function getHabitStatusBrief(chip = "jarvis") {
  const today = new Date().toISOString().slice(0, 10);
  const list = getHabits();
  if (!list.length) return "Henüz kayıtlı alışkanlığın yok kral; 'Alışkanlık ekle: 20 dk spor' diyebilirsin.";
  const done = list.filter((h) => h.lastDone === today);
  const pending = list.filter((h) => h.lastDone !== today);
  if (!pending.length) {
    return chip === "ultron"
      ? `Hayret lan, bugün ${done.length} hedefin hepsini bitirmişsin. İlk defa tembellik etmedin.`
      : `Tebrikler kral! Bugünkü ${done.length} alışkanlığın tamamını bitirdin.`;
  }
  const names = pending.map((h) => h.title).join(", ");
  return chip === "ultron"
    ? `Hâlâ boş oturuyorsun aq! Bugün yapmadığın ${pending.length} hedefin duruyor: ${names}. Kalk hallet şunları!`
    : `Bugün ${done.length}/${list.length} hedef tamamlandı kral. Kalanlar: ${names}.`;
}

// #1 — 3-Chip Mobile Council (V.E.C.T.O.R. + N.O.V.A. + V.O.I.D. debate sequentially in 3 voices!)
export async function runMobileTripleCouncil(topic, onStep) {
  const q = String(topic || "").trim();
  if (!q) return [];
  const roles = [
    {
      chip: "jarvis",
      label: "V.E.C.T.O.R. (Strateji)",
      prompt: `Konsey konusu: "${q}". Sadece stratejik, mantıklı ve planlı açıdan 2 kısa cümleyle net görüşünü söyle.`,
    },
    {
      chip: "friday",
      label: "N.O.V.A. (Fırsat)",
      prompt: `Konsey konusu: "${q}". Yaratıcı fırsat, insan/pratik açıdan 2 kısa cümleyle enerjik görüşünü söyle.`,
    },
    {
      chip: "ultron",
      label: "V.O.I.D. (Risk/Eleştiri)",
      prompt: `Konsey konusu: "${q}". Acımasız, dobra, tersleyen ve riskleri yüzüne çarpan 2 kısa cümleyle eleştirini yap.`,
    },
  ];
  const results = [];
  for (const r of roles) {
    const res = await sendStandaloneMobileAI(r.prompt, [], r.chip);
    const line = res?.reply || "Yanıt alınamadı.";
    const entry = { chip: r.chip, label: r.label, text: line };
    results.push(entry);
    onStep?.(entry);
    await new Promise((resolve) => {
      speakBrowserLocal(line, null, resolve, r.chip);
      setTimeout(resolve, Math.min(9000, Math.max(2600, line.length * 70)));
    });
  }
  return results;
}

// #2 — Cinematic Morning Briefing (Weather + Finance + Quakes + News + Notes, 0 API Key!)
export async function buildMorningBriefing(chip = "jarvis") {
  const [wx, fin, eq, nw] = await Promise.all([
    fetchStandaloneWeather("Istanbul"),
    fetchStandaloneFinance("ALL"),
    fetchStandaloneEarthquakes(2),
    fetchStandaloneNews(""),
  ]);
  let notesCount = 0;
  let firstNote = "";
  try {
    const notes = JSON.parse(localStorage.getItem(NOTES_KEY) || "[]");
    notesCount = notes.length;
    if (notes[0]?.text) firstNote = notes[0].text;
  } catch {}

  const parts = [];
  if (chip === "ultron") parts.push("Günaydın mı? Yine uyanmışsın lan, al bugünün özeti:");
  else if (chip === "friday") parts.push("Günaydın patron! Bugünün canlı özetini hemen hazırladım:");
  else parts.push("Günaydın efendim. Günün tam sistem brifingi şöyle:");

  if (wx?.ok) parts.push(wx.summary);
  if (fin?.ok) parts.push(`Piyasalar: ${fin.summary}.`);
  if (eq?.ok) parts.push(eq.summary);
  if (nw?.ok) parts.push(nw.summary.slice(0, 220));
  if (notesCount > 0) parts.push(`Kayıtlı ${notesCount} notun var; en son notun: ${firstNote}.`);
  const habits = getHabits();
  if (habits.length > 0) parts.push(getHabitStatusBrief(chip));
  return parts.join(" ");
}

// #3 — Zero-CORS Bidirectional Translator (Android Native HTTP -> MyMemory -> AI Fallback)
export async function translateTextZeroKey(text, fromLang = "tr", toLang = "en") {
  const q = String(text || "").trim();
  if (!q) return { ok: false, translated: "" };
  try {
    if (typeof window !== "undefined" && typeof window.AndroidJarvis?.translateNative === "function") {
      const nat = window.AndroidJarvis.translateNative(q, fromLang, toLang);
      if (nat && String(nat).trim()) return { ok: true, translated: String(nat).trim() };
    }
  } catch {}
  try {
    const ctrl = new AbortController();
    const tid = setTimeout(() => ctrl.abort(), 4500);
    const url = `https://api.mymemory.translated.net/get?q=${encodeURIComponent(q)}&langpair=${encodeURIComponent(fromLang)}|${encodeURIComponent(toLang)}`;
    const r = await fetch(url, { signal: ctrl.signal });
    clearTimeout(tid);
    if (r.ok) {
      const d = await r.json();
      const tr = d?.responseData?.translatedText;
      if (tr && !String(tr).includes("MYMEMORY WARNING")) return { ok: true, translated: tr };
    }
  } catch {}
  const ai = await sendStandaloneMobileAI(`SADECE şunun ${toLang} diline çevirisini yaz, başka hiçbir şey ekleme: "${q}"`, [], "jarvis");
  if (ai?.reply) return { ok: true, translated: ai.reply };
  return { ok: false, translated: "Çeviri servisine ulaşılamadı." };
}

// #4 — Secret Red Alert Security Protocol (Silent GPS + Battery SMS + SOS Flashlight)
export function getEmergencyContact() {
  return localStorage.getItem(EMERGENCY_KEY) || "";
}
export function setEmergencyContact(nameOrPhone) {
  localStorage.setItem(EMERGENCY_KEY, String(nameOrPhone || "").trim());
}
export function triggerRedAlertProtocol(sosFlash = true) {
  const contact = getEmergencyContact();
  let gpsTxt = "GPS konumu alınamadı";
  let batTxt = "";
  try {
    if (window.AndroidJarvis?.getGpsStatusJson) {
      const g = JSON.parse(window.AndroidJarvis.getGpsStatusJson());
      if (g && (Math.abs(g.lat) > 0.01 || Math.abs(g.lon) > 0.01)) {
        gpsTxt = `https://maps.google.com/?q=${g.lat},${g.lon}`;
      }
    }
    if (window.AndroidJarvis?.getBatteryJson) {
      const b = JSON.parse(window.AndroidJarvis.getBatteryJson());
      if (b && b.level >= 0) batTxt = ` | Pil: %${b.level}`;
    }
  } catch {}

  let sent = false;
  if (contact) {
    const msg = `ACİL DURUM (V.E.C.T.O.R. Kırmızı Alarm)! Konumum: ${gpsTxt}${batTxt}`;
    sent = Boolean(executeClientAction({ type: "sms", contact, message: msg }));
  }
  if (sosFlash && window.AndroidJarvis?.setFlashlight) {
    [0, 320, 640, 960, 1280, 1600].forEach((ms, idx) => {
      setTimeout(() => window.AndroidJarvis?.setFlashlight?.(idx % 2 === 0), ms);
    });
  }
  return {
    ok: sent,
    message: sent
      ? `Kırmızı Alarm devrede: ${contact} kişisine canlı GPS konumun ve pil durumun sessizce gönderildi.`
      : contact
      ? `Acil kişi (${contact}) rehberde bulunamadı veya SMS izni yok.`
      : "Acil durum kişisi kayıtlı değil — Kontrol Merkezi > Güvenlik bölümünden acil kişi ekle kral.",
  };
}

// #5 — Live Market & Crypto Price Alerts (0 API Key!)
export function getPriceAlerts() {
  try { return JSON.parse(localStorage.getItem(ALERTS_KEY) || "[]"); } catch { return []; }
}
export function addPriceAlert(asset, target, direction = "above") {
  const list = getPriceAlerts();
  const item = {
    id: Date.now(),
    asset: String(asset || "USD").toUpperCase(),
    target: Number(target),
    direction: direction === "below" ? "below" : "above",
    triggered: false,
  };
  list.unshift(item);
  localStorage.setItem(ALERTS_KEY, JSON.stringify(list.slice(0, 15)));
  return list;
}
export function removePriceAlert(id) {
  const next = getPriceAlerts().filter((x) => x.id !== id);
  localStorage.setItem(ALERTS_KEY, JSON.stringify(next));
  return next;
}
export async function checkPriceAlerts(chip = "jarvis") {
  const list = getPriceAlerts();
  const active = list.filter((a) => !a.triggered);
  if (!active.length) return [];
  const fin = await fetchStandaloneFinance("ALL");
  if (!fin?.ok || !fin.data) return [];
  const map = {
    USD: fin.data.USD_TRY,
    EUR: fin.data.EUR_TRY,
    GOLD: fin.data.GOLD_GRAM_TRY,
    BTC: fin.data.BTC_USD,
    ETH: fin.data.ETH_USD,
  };
  const fired = [];
  const updated = list.map((a) => {
    if (a.triggered) return a;
    const cur = Number(map[a.asset]);
    if (!Number.isFinite(cur)) return a;
    const hit = a.direction === "below" ? cur <= a.target : cur >= a.target;
    if (hit) {
      const msg = `Fiyat alarmı çaldı kral! ${a.asset} hedefi olan ${a.target} seviyesini gördü, şu an ${cur.toFixed(2)}.`;
      fired.push({ ...a, current: cur, msg });
      try { navigator.vibrate?.([180, 80, 180]); } catch {}
      speakBrowserLocal(msg, null, null, chip);
      return { ...a, triggered: true };
    }
    return a;
  });
  if (fired.length) localStorage.setItem(ALERTS_KEY, JSON.stringify(updated));
  return fired;
}

// #6 — Live Lecture / Meeting Summarizer (0 API Key!)
export async function summarizeTranscriptZeroKey(transcript, chip = "jarvis") {
  const raw = String(transcript || "").trim();
  if (!raw) return "Özetlenecek metin yok kral.";
  const prompt = `Aşağıdaki konuşma/ders kaydını Türkçe olarak 3-5 net maddede özetle ve varsa yapılacaklar listesini çıkar:\n\n${raw.slice(0, 2200)}`;
  const res = await sendStandaloneMobileAI(prompt, [], chip);
  const out = res?.reply || raw.slice(0, 300);
  addMobileMemory(`Özet (${new Date().toLocaleDateString("tr-TR")}): ${out.slice(0, 140)}`);
  return out;
}

// #7 — Offline Voice Expense & Budget Tracker (100% On-Device!)
export function getExpenses() {
  try { return JSON.parse(localStorage.getItem(EXPENSES_KEY) || "[]"); } catch { return []; }
}
export function addExpense(amount, category = "Genel", note = "") {
  const list = getExpenses();
  list.unshift({
    id: Date.now(),
    amount: Math.round(Number(amount || 0)),
    category: String(category || "Genel").trim(),
    note: String(note || "").trim(),
    month: new Date().toISOString().slice(0, 7),
    ts: new Date().toLocaleString("tr-TR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }),
  });
  localStorage.setItem(EXPENSES_KEY, JSON.stringify(list.slice(0, 120)));
  return list;
}
export function removeExpense(id) {
  const next = getExpenses().filter((x) => x.id !== id);
  localStorage.setItem(EXPENSES_KEY, JSON.stringify(next));
  return next;
}
export function getMonthlyExpenseSummary() {
  const ym = new Date().toISOString().slice(0, 7);
  const items = getExpenses().filter((e) => e.month === ym);
  const total = items.reduce((acc, e) => acc + Number(e.amount || 0), 0);
  const byCat = {};
  for (const e of items) byCat[e.category] = (byCat[e.category] || 0) + Number(e.amount || 0);
  const top = Object.entries(byCat)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3)
    .map(([k, v]) => `${k}: ${v} TL`)
    .join(", ");
  return {
    total,
    count: items.length,
    summary: items.length
      ? `Bu ay toplam ${total.toLocaleString("tr-TR")} TL (${items.length} harcama) yaptın kral. En çok: ${top}.`
      : "Bu ay henüz kayıtlı harcaman yok kral.",
  };
}

// #9 — Smart Park Elapsed Duration
export function getParkingDurationText() {
  try {
    if (!window.AndroidJarvis?.getParkingSpotJson) return "";
    const p = JSON.parse(window.AndroidJarvis.getParkingSpotJson());
    if (!p?.ts) return "";
    const mins = Math.max(1, Math.floor((Date.now() - Number(p.ts)) / 60000));
    const h = Math.floor(mins / 60);
    const m = mins % 60;
    return h > 0 ? `${h} sa ${m} dk` : `${m} dk`;
  } catch {
    return "";
  }
}

// #10 — Read All Offline Notes Aloud
export function getOfflineNotesSummary() {
  try {
    const notes = JSON.parse(localStorage.getItem(NOTES_KEY) || "[]");
    if (!notes.length) return "Kayıtlı notun yok kral.";
    return `Toplam ${notes.length} notun var: ` + notes.slice(0, 5).map((n, i) => `${i + 1}. ${n.text}`).join(". ");
  } catch {
    return "Notlar okunamadı kral.";
  }
}
