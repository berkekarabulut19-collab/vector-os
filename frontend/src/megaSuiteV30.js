// language: JavaScript, file: frontend/src/megaSuiteV30.js, target: React 18 + Android APK
// 40 Brand-New 100% Zero-API-Key, Offline-First & Cloud-Boosted Engines for V.E.C.T.O.R. OS v30.0
import { fetchStandaloneFinance, sendStandaloneMobileAI } from "./api.js";

const PORTFOLIO_KEY = "vector_portfolio_v30";
const SHOP_KEY = "vector_shopping_v30";
const MOOD_KEY = "vector_mood_journal_v30";
const COUNTDOWN_KEY = "vector_countdowns_v30";
const TALLY_KEY = "vector_tally_v30";
const CAFFEINE_KEY = "vector_caffeine_v30";

// ==================== GROUP 1: FİNANS & HESAPLAMA (1-8) ====================
// 1. Kredi & Taksit Hesaplayıcı
export function calcLoan(principal, monthlyRatePct, months) {
  const P = Number(principal) || 0;
  const r = (Number(monthlyRatePct) || 0) / 100;
  const n = Math.max(1, Math.round(Number(months) || 12));
  if (P <= 0) return { monthly: 0, total: 0, interest: 0 };
  const monthly = r === 0 ? P / n : (P * r * Math.pow(1 + r, n)) / (Math.pow(1 + r, n) - 1);
  const total = monthly * n;
  return { monthly, total, interest: total - P };
}

// 2. Bileşik Faiz & Yatırım Simülatörü
export function calcCompound(initial, monthlyAdd, annualPct, years) {
  let bal = Number(initial) || 0;
  const add = Number(monthlyAdd) || 0;
  const r = (Number(annualPct) || 0) / 100 / 12;
  const months = Math.max(1, Math.round((Number(years) || 1) * 12));
  let invested = bal;
  for (let i = 0; i < months; i++) {
    bal = (bal + add) * (1 + r);
    invested += add;
  }
  return { finalVal: bal, invested, profit: bal - invested };
}

// 3. KDV Hesaplayıcı
export function calcKdv(amount, ratePct = 20, included = false) {
  const a = Number(amount) || 0;
  const r = (Number(ratePct) || 0) / 100;
  if (included) {
    const net = a / (1 + r);
    return { net, kdv: a - net, gross: a };
  }
  const kdv = a * r;
  return { net: a, kdv, gross: a + kdv };
}

// 4. Hesap Bölüşme & Bahşiş
export function calcSplitBill(total, people = 2, tipPct = 10) {
  const t = Number(total) || 0;
  const p = Math.max(1, Math.round(Number(people) || 1));
  const tip = (t * (Number(tipPct) || 0)) / 100;
  return { tip, grandTotal: t + tip, perPerson: (t + tip) / p };
}

// 5. Yakıt Maliyeti Hesaplayıcı
export function calcFuelCost(km, lPer100, pricePerL, people = 1) {
  const liters = ((Number(km) || 0) * (Number(lPer100) || 0)) / 100;
  const total = liters * (Number(pricePerL) || 0);
  const p = Math.max(1, Math.round(Number(people) || 1));
  return { liters, total, perPerson: total / p };
}

// 6. Maaş & Saatlik Ücret Hesaplayıcı
export function calcSalaryBreakdown(monthlyNet, hoursPerWeek = 45) {
  const m = Number(monthlyNet) || 0;
  const h = Math.max(1, Number(hoursPerWeek) || 45);
  return { yearly: m * 12, daily: m / 22, hourly: m / (h * 4.33) };
}

// 7. İndirim & Kâr Marjı Hesaplayıcı
export function calcMarginDiscount(cost, sale) {
  const c = Number(cost) || 0;
  const s = Number(sale) || 0;
  const profit = s - c;
  const marginPct = s > 0 ? (profit / s) * 100 : 0;
  const markupPct = c > 0 ? (profit / c) * 100 : 0;
  return { profit, marginPct, markupPct };
}

// 8. Altın & Döviz Portföy Değerleyici
export function getPortfolio() {
  try { return JSON.parse(localStorage.getItem(PORTFOLIO_KEY) || '{"usd":0,"eur":0,"gold":0,"btc":0}'); }
  catch { return { usd: 0, eur: 0, gold: 0, btc: 0 }; }
}
export function savePortfolio(p) {
  localStorage.setItem(PORTFOLIO_KEY, JSON.stringify(p));
  return p;
}
export async function evaluatePortfolioLive(p) {
  const fin = await fetchStandaloneFinance("ALL");
  const d = fin.data || {};
  const usdRate = d.USD_TRY || 38;
  const eurRate = d.EUR_TRY || 41;
  const goldRate = d.GOLD_GRAM_TRY || 3500;
  const btcTry = (d.BTC_USD || 70000) * usdRate;
  const totalTry =
    (Number(p.usd) || 0) * usdRate +
    (Number(p.eur) || 0) * eurRate +
    (Number(p.gold) || 0) * goldRate +
    (Number(p.btc) || 0) * btcTry;
  return { totalTry, totalUsd: totalTry / usdRate, ok: fin.ok };
}

// ==================== GROUP 2: SAĞLIK, SPOR & YAŞAM (9-16) ====================
// 9. VKİ (BMI) & İdeal Kilo
export function calcBmi(weightKg, heightCm) {
  const w = Number(weightKg) || 0;
  const h = (Number(heightCm) || 0) / 100;
  if (w <= 0 || h <= 0) return { bmi: 0, label: "-", idealMin: 0, idealMax: 0 };
  const bmi = w / (h * h);
  const label = bmi < 18.5 ? "Zayıf" : bmi < 25 ? "Normal (İdeal)" : bmi < 30 ? "Fazla Kilolu" : "Obez";
  return { bmi, label, idealMin: Math.round(18.5 * h * h), idealMax: Math.round(24.9 * h * h) };
}

// 10. Günlük Kalori (TDEE) & Makro
export function calcCaloriesMacro(weightKg, heightCm, age, gender = "m", actFactor = 1.55) {
  const w = Number(weightKg) || 70;
  const h = Number(heightCm) || 175;
  const a = Number(age) || 25;
  const bmr = 10 * w + 6.25 * h - 5 * a + (gender === "f" ? -161 : 5);
  const tdee = Math.round(bmr * (Number(actFactor) || 1.55));
  return {
    bmr: Math.round(bmr),
    tdee,
    cut: tdee - 400,
    bulk: tdee + 350,
    proteinG: Math.round(w * 1.8),
    fatG: Math.round((tdee * 0.25) / 9),
    carbG: Math.round((tdee - w * 1.8 * 4 - tdee * 0.25) / 4),
  };
}

// 11. Uyku Döngüsü (90 dk REM)
export function calcSleepCycles(wakeHHMM = "07:30") {
  const [hh, mm] = String(wakeHHMM || "07:30").split(":").map(Number);
  const wakeMin = (hh || 7) * 60 + (mm || 30);
  return [6, 5, 4].map((cycles) => {
    let m = (wakeMin - cycles * 90 - 15) % 1440;
    if (m < 0) m += 1440;
    const hStr = String(Math.floor(m / 60)).padStart(2, "0");
    const mStr = String(m % 60).padStart(2, "0");
    return { cycles, hours: (cycles * 1.5).toFixed(1), time: `${hStr}:${mStr}` };
  });
}

// 12. Kafein Takipçisi
export function getCaffeineToday() {
  const today = new Date().toISOString().slice(0, 10);
  try {
    const d = JSON.parse(localStorage.getItem(CAFFEINE_KEY) || "{}");
    if (d.date === today) return d;
  } catch {}
  return { date: today, mg: 0, cups: 0 };
}
export function addCaffeineMg(mg = 80) {
  const cur = getCaffeineToday();
  const next = { ...cur, mg: Math.max(0, cur.mg + mg), cups: cur.cups + (mg > 0 ? 1 : 0) };
  localStorage.setItem(CAFFEINE_KEY, JSON.stringify(next));
  return next;
}

// 14. Yaş, Doğum Günü Geri Sayım & Burç
export function calcAgeZodiac(birthDateStr) {
  const d = new Date(birthDateStr);
  if (Number.isNaN(d.getTime())) return null;
  const now = new Date();
  let age = now.getFullYear() - d.getFullYear();
  const mDiff = now.getMonth() - d.getMonth();
  if (mDiff < 0 || (mDiff === 0 && now.getDate() < d.getDate())) age--;
  const nextBd = new Date(now.getFullYear(), d.getMonth(), d.getDate());
  if (nextBd < now) nextBd.setFullYear(now.getFullYear() + 1);
  const daysLeft = Math.ceil((nextBd - now) / 86400000);
  const m = d.getMonth() + 1;
  const day = d.getDate();
  const signs = [
    [1, 20, "Oğlak"], [2, 19, "Kova"], [3, 20, "Balık"], [4, 20, "Koç"],
    [5, 21, "Boğa"], [6, 21, "İkizler"], [7, 22, "Yengeç"], [8, 22, "Aslan"],
    [9, 22, "Başak"], [10, 23, "Terazi"], [11, 22, "Akrep"], [12, 21, "Yay"], [12, 31, "Oğlak"],
  ];
  const zodiac = (signs.find(([sm, sd]) => m < sm || (m === sm && day <= sd)) || [0, 0, "Oğlak"])[2];
  return { age, daysLeft, zodiac };
}

// 15. Hissedilen Sıcaklık (Heat Index / Wind Chill)
export function calcFeelsLike(tempC, humidityPct, windKmh) {
  const T = Number(tempC);
  const RH = Number(humidityPct) || 50;
  const V = Number(windKmh) || 10;
  if (T <= 10 && V > 4.8) {
    return 13.12 + 0.6215 * T - 11.37 * Math.pow(V, 0.16) + 0.3965 * T * Math.pow(V, 0.16);
  }
  if (T >= 27) {
    return -8.784695 + 1.61139411 * T + 2.338549 * RH - 0.14611605 * T * RH;
  }
  return T - (V * 0.08) + ((RH - 50) * 0.03);
}

// 16. Akıllı Alışveriş Listesi
export function getShoppingList() {
  try { return JSON.parse(localStorage.getItem(SHOP_KEY) || "[]"); } catch { return []; }
}
export function addShoppingItem(name, price = 0) {
  const n = String(name || "").trim();
  if (!n) return getShoppingList();
  const list = getShoppingList();
  list.unshift({ id: Date.now(), name: n, price: Number(price) || 0, done: false });
  localStorage.setItem(SHOP_KEY, JSON.stringify(list.slice(0, 50)));
  return list;
}
export function toggleShoppingItem(id) {
  const next = getShoppingList().map((x) => (x.id === id ? { ...x, done: !x.done } : x));
  localStorage.setItem(SHOP_KEY, JSON.stringify(next));
  return next;
}
export function removeShoppingItem(id) {
  const next = getShoppingList().filter((x) => x.id !== id);
  localStorage.setItem(SHOP_KEY, JSON.stringify(next));
  return next;
}

// ==================== GROUP 3: 0-KEY AI METİN GÜÇLERİ (17-24) ====================
export async function runAiTemplateTool(kind, input, extra = "", chip = "jarvis") {
  const prompts = {
    email: `Şu konuda (${extra || "Profesyonel"}) tonda, doğrudan gönderilmeye hazır akıcı Türkçe e-posta/dilekçe yaz: ${input}`,
    social: `Şu konu için dikkat çekici, yüksek etkileşimli 3 farklı sosyal medya (Instagram/X/TikTok) açıklaması ve hashtag yaz: ${input}`,
    interview: `Şu alan/konuda gerçek bir uzman gibi zor bir mülakat/sınav sorusu sor veya kullanıcının şu cevabını 10 üzerinden puanlayıp geliştir: ${input}`,
    book: `Şu kitap/makale/metni tam 5 net, uygulanabilir altın madde halinde Türkçe özetle: ${input}`,
    devil: `Aşağıdaki fikre karşı acımasız Şeytanın Avukatı ol; en büyük 3 riski/açığı yüzüne çarp ve nasıl kapatacağını söyle: ${input}`,
    story: `Şu fikir/karakterle sürükleyici, sinematik, diyaloglu kısa bir Türkçe sahne yaz (${extra || "Bilim Kurgu"}): ${input}`,
    recipe: `Elimde sadece şu malzemeler var: ${input}. Bunlarla yapılabilecek en pratik, lezzetli 2 yemek tarifi ve dakikasını yaz.`,
  };
  const r = await sendStandaloneMobileAI(prompts[kind] || input, [], kind === "devil" ? "ultron" : chip);
  return r?.reply || "Yanıt üretilemedi.";
}

// ==================== GROUP 4: GELİŞTİRİCİ & TEKNİK (25-32) ====================
// 25. JSON Formatter & Validator
export function formatJsonTool(raw, minify = false) {
  try {
    const obj = JSON.parse(raw);
    return { ok: true, out: minify ? JSON.stringify(obj) : JSON.stringify(obj, null, 2) };
  } catch (e) {
    return { ok: false, out: `JSON Hatası: ${e.message}` };
  }
}

// 26. Base64 UTF-8 Encode/Decode
export function base64Tool(text, decode = false) {
  try {
    if (decode) {
      const bytes = Uint8Array.from(atob(text.trim()), (c) => c.charCodeAt(0));
      return new TextDecoder().decode(bytes);
    }
    const bytes = new TextEncoder().encode(text);
    let bin = "";
    bytes.forEach((b) => { bin += String.fromCharCode(b); });
    return btoa(bin);
  } catch (e) {
    return `Hata: ${e.message}`;
  }
}

// 27. URL Clean (UTM Strip) / Encode / Decode
export function cleanTrackingUrl(raw) {
  try {
    const u = new URL(raw.trim());
    const bad = ["utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid", "igsh", "si", "ref"];
    bad.forEach((k) => u.searchParams.delete(k));
    return u.toString();
  } catch {
    return raw;
  }
}

// 28. SHA-256 Hash
export async function sha256Hex(text) {
  try {
    const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(String(text || "")));
    return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
  } catch {
    return "Tarayıcı WebCrypto SHA-256 desteklemiyor.";
  }
}

// 29. HEX -> RGB & HSL
export function convertHexColor(hex) {
  const clean = String(hex || "").replace("#", "").trim();
  if (!/^[0-9a-fA-F]{6}$/.test(clean)) return null;
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  const rn = r / 255, gn = g / 255, bn = b / 255;
  const max = Math.max(rn, gn, bn), min = Math.min(rn, gn, bn);
  let h = 0, s = 0, l = (max + min) / 2;
  if (max !== min) {
    const d = max - min;
    s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    if (max === rn) h = (gn - bn) / d + (gn < bn ? 6 : 0);
    else if (max === gn) h = (bn - rn) / d + 2;
    else h = (rn - gn) / d + 4;
    h *= 60;
  }
  return { hex: "#" + clean.toUpperCase(), rgb: `rgb(${r}, ${g}, ${b})`, hsl: `hsl(${Math.round(h)}, ${Math.round(s * 100)}%, ${Math.round(l * 100)}%)` };
}

// 30. Regex Tester
export function testRegexTool(pattern, flags, text) {
  try {
    const re = new RegExp(pattern, flags || "g");
    const matches = [...String(text || "").matchAll(re.global ? re : new RegExp(pattern, (flags || "") + "g"))].map((m) => m[0]);
    return { ok: true, count: matches.length, matches: matches.slice(0, 30) };
  } catch (e) {
    return { ok: false, count: 0, error: e.message, matches: [] };
  }
}

// 31. Base Converter (Bin/Oct/Dec/Hex)
export function convertNumberBase(val, fromBase = 10) {
  const n = parseInt(String(val || "").trim(), Number(fromBase) || 10);
  if (Number.isNaN(n)) return null;
  return { bin: n.toString(2), oct: n.toString(8), dec: n.toString(10), hex: n.toString(16).toUpperCase() };
}

// 32. UUID v4 & Secure Token
export function generateUuidAndToken() {
  const uuid = typeof crypto !== "undefined" && crypto.randomUUID
    ? crypto.randomUUID()
    : "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
        const r = (Math.random() * 16) | 0;
        return (c === "x" ? r : (r & 0x3) | 0x8).toString(16);
      });
  const bytes = new Uint8Array(24);
  if (typeof crypto !== "undefined" && crypto.getRandomValues) crypto.getRandomValues(bytes);
  const hexToken = [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");
  return { uuid, hexToken };
}

// ==================== GROUP 5: ZAMAN, OYUN & YARDIMCILAR (33-40) ====================
// 33. World Clocks
export function getWorldClocks() {
  const zones = [
    { city: "İstanbul", tz: "Europe/Istanbul" },
    { city: "Londra", tz: "Europe/London" },
    { city: "Berlin", tz: "Europe/Berlin" },
    { city: "New York", tz: "America/New_York" },
    { city: "Dubai", tz: "Asia/Dubai" },
    { city: "Tokyo", tz: "Asia/Tokyo" },
  ];
  const now = new Date();
  return zones.map((z) => {
    try {
      return { city: z.city, time: now.toLocaleTimeString("tr-TR", { timeZone: z.tz, hour: "2-digit", minute: "2-digit" }) };
    } catch {
      return { city: z.city, time: "--:--" };
    }
  });
}

// 34. Date Diff Calculator
export function calcDateDiff(d1Str, d2Str) {
  const a = new Date(d1Str), b = new Date(d2Str);
  if (Number.isNaN(a.getTime()) || Number.isNaN(b.getTime())) return null;
  const days = Math.abs(Math.round((b - a) / 86400000));
  let workdays = 0;
  const start = a < b ? new Date(a) : new Date(b);
  const end = a < b ? new Date(b) : new Date(a);
  for (let cur = new Date(start); cur <= end && workdays < 50000; cur.setDate(cur.getDate() + 1)) {
    const dow = cur.getDay();
    if (dow !== 0 && dow !== 6) workdays++;
  }
  return { days, weeks: (days / 7).toFixed(1), workdays };
}

// 35. Target Countdowns
export function getCountdowns() {
  try { return JSON.parse(localStorage.getItem(COUNTDOWN_KEY) || "[]"); } catch { return []; }
}
export function addCountdown(title, dateStr) {
  if (!title.trim() || !dateStr) return getCountdowns();
  const list = getCountdowns();
  list.unshift({ id: Date.now(), title: title.trim(), date: dateStr });
  localStorage.setItem(COUNTDOWN_KEY, JSON.stringify(list.slice(0, 15)));
  return list;
}
export function removeCountdown(id) {
  const next = getCountdowns().filter((x) => x.id !== id);
  localStorage.setItem(COUNTDOWN_KEY, JSON.stringify(next));
  return next;
}

// 37. Morse Code Translator + Android Flashlight Beacon
const MORSE_MAP = {
  A: ".-", B: "-...", C: "-.-.", D: "-..", E: ".", F: "..-.", G: "--.", H: "....", I: "..", J: ".---",
  K: "-.-", L: ".-..", M: "--", N: "-.", O: "---", P: ".--.", Q: "--.-", R: ".-.", S: "...", T: "-",
  U: "..-", V: "...-", W: ".--", X: "-..-", Y: "-.--", Z: "--..",
  0: "-----", 1: ".----", 2: "..---", 3: "...--", 4: "....-", 5: ".....", 6: "-....", 7: "--...", 8: "---..", 9: "----.",
};
export function textToMorse(text) {
  return String(text || "")
    .toUpperCase()
    .replace(/Ç/g, "C").replace(/Ğ/g, "G").replace(/İ/g, "I").replace(/Ö/g, "O").replace(/Ş/g, "S").replace(/Ü/g, "U")
    .split("")
    .map((ch) => (ch === " " ? "/" : MORSE_MAP[ch] || ""))
    .filter(Boolean)
    .join(" ");
}
export async function blinkMorseFlashlight(morseStr) {
  if (!window.AndroidJarvis?.setFlashlight) return false;
  for (const sym of String(morseStr || "").slice(0, 40)) {
    if (sym === "." || sym === "-") {
      window.AndroidJarvis.setFlashlight(true);
      await new Promise((r) => setTimeout(r, sym === "-" ? 320 : 120));
      window.AndroidJarvis.setFlashlight(false);
      await new Promise((r) => setTimeout(r, 120));
    } else {
      await new Promise((r) => setTimeout(r, 260));
    }
  }
  return true;
}

// 38. Mood Journal
export function getMoodLogs() {
  try { return JSON.parse(localStorage.getItem(MOOD_KEY) || "[]"); } catch { return []; }
}
export function addMoodLog(emoji, note) {
  const list = getMoodLogs();
  list.unshift({
    id: Date.now(),
    emoji: emoji || "⚡",
    note: String(note || "").trim() || "Ruh hali kaydedildi",
    at: new Date().toLocaleString("tr-TR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }),
  });
  localStorage.setItem(MOOD_KEY, JSON.stringify(list.slice(0, 40)));
  return list;
}

// 39. Roman Numeral & Text Case/Slug Transformer
export function toRoman(num) {
  let n = Math.max(1, Math.min(3999, Math.round(Number(num) || 0)));
  if (!n) return "-";
  const vals = [[1000, "M"], [900, "CM"], [500, "D"], [400, "CD"], [100, "C"], [90, "XC"], [50, "L"], [40, "XL"], [10, "X"], [9, "IX"], [5, "V"], [4, "IV"], [1, "I"]];
  let out = "";
  for (const [v, s] of vals) while (n >= v) { out += s; n -= v; }
  return out;
}
export function transformTextTool(text, mode) {
  const s = String(text || "");
  if (mode === "upper") return s.toLocaleUpperCase("tr-TR");
  if (mode === "lower") return s.toLocaleLowerCase("tr-TR");
  if (mode === "reverse") return [...s].reverse().join("");
  if (mode === "slug") return s.toLowerCase().replace(/ğ/g, "g").replace(/ü/g, "u").replace(/ş/g, "s").replace(/ı/g, "i").replace(/ö/g, "o").replace(/ç/g, "c").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  return s;
}

// 40. Tally / Rep Counter
export function getTallyCount() {
  try { return Number(localStorage.getItem(TALLY_KEY) || "0"); } catch { return 0; }
}
export function setTallyCount(val) {
  const n = Math.max(0, Math.round(Number(val) || 0));
  localStorage.setItem(TALLY_KEY, String(n));
  return n;
}

// ==================== GROUP 6: v32.0 10 NEW POWER FEATURES (41-50) ====================
const CAR_MAINT_KEY = "vector_car_maint_v32";
const FOCUS_STATS_KEY = "vector_focus_mins_v32";

// 41. Screen Size (Inch -> Width/Height CM)
export function calcScreenDimensions(inches, aspect = "16:9") {
  const diagCm = (Number(inches) || 0) * 2.54;
  if (diagCm <= 0) return null;
  const [rw, rh] = aspect === "21:9" ? [21, 9] : aspect === "4:3" ? [4, 3] : [16, 9];
  const k = diagCm / Math.sqrt(rw * rw + rh * rh);
  return { diagCm, widthCm: rw * k, heightCm: rh * k };
}

// 42. Electricity Cost Estimator
export function calcElectricityCost(watts, hoursPerDay, tlPerKwh = 3.2) {
  const kwhDay = ((Number(watts) || 0) / 1000) * (Number(hoursPerDay) || 0);
  const daily = kwhDay * (Number(tlPerKwh) || 3.2);
  return { kwhMonth: kwhDay * 30, daily, monthly: daily * 30, yearly: daily * 365 };
}

// 43. Car Maintenance & Inspection Tracker
export function getCarMaintLogs() {
  try { return JSON.parse(localStorage.getItem(CAR_MAINT_KEY) || "[]"); } catch { return []; }
}
export function addCarMaintLog(title, km, nextDate) {
  if (!String(title || "").trim()) return getCarMaintLogs();
  const list = getCarMaintLogs();
  list.unshift({ id: Date.now(), title: title.trim(), km: String(km || "").trim(), nextDate: String(nextDate || "").trim() });
  localStorage.setItem(CAR_MAINT_KEY, JSON.stringify(list.slice(0, 20)));
  return list;
}
export function removeCarMaintLog(id) {
  const next = getCarMaintLogs().filter((x) => x.id !== id);
  localStorage.setItem(CAR_MAINT_KEY, JSON.stringify(next));
  return next;
}

// 44. Download Time Calculator (GB + Mbps)
export function calcDownloadTime(sizeGb, speedMbps) {
  const gb = Number(sizeGb) || 0;
  const mbps = Math.max(0.1, Number(speedMbps) || 1);
  const totalSec = Math.round((gb * 8192) / mbps);
  const h = Math.floor(totalSec / 3600);
  const m = Math.floor((totalSec % 3600) / 60);
  const s = totalSec % 60;
  return { totalSec, text: `${h > 0 ? `${h} sa ` : ""}${m} dk ${s} sn` };
}

// 45. Exam Final Grade Calculator (Midterm + Weight -> Needed Final)
export function calcNeededFinal(midtermScore, midtermWeightPct = 40, passGrade = 60) {
  const m = Number(midtermScore) || 0;
  const w = Math.max(1, Math.min(99, Number(midtermWeightPct) || 40)) / 100;
  const p = Number(passGrade) || 60;
  const needed = (p - m * w) / (1 - w);
  return { needed: Math.max(0, needed), impossible: needed > 100 };
}

// 46. Kitchen Measure Converter
export function convertKitchenUnit(amount, unit) {
  const a = Number(amount) || 0;
  const mlMap = { "Su Bardağı": 200, "Çay Bardağı": 100, "Yemek Kaşığı": 15, "Tatlı Kaşığı": 10, "Çay Kaşığı": 5, "Cup (ABD)": 240 };
  const ml = a * (mlMap[unit] || 200);
  return { ml, flourG: Math.round(ml * 0.55), sugarG: Math.round(ml * 0.85), oilG: Math.round(ml * 0.92) };
}

// 47. Caesar / ROT13 Cipher
export function caesarCipher(text, shift = 13) {
  const s = ((Number(shift) || 0) % 26 + 26) % 26;
  return String(text || "").replace(/[a-zA-Z]/g, (ch) => {
    const base = ch <= "Z" ? 65 : 97;
    return String.fromCharCode(((ch.charCodeAt(0) - base + s) % 26) + base);
  });
}

// 48. Total Focus Minutes Tracker
export function getFocusTotalMins() {
  try { return Number(localStorage.getItem(FOCUS_STATS_KEY) || "0"); } catch { return 0; }
}
export function addFocusMins(mins = 25) {
  const next = Math.max(0, getFocusTotalMins() + (Number(mins) || 0));
  localStorage.setItem(FOCUS_STATS_KEY, String(next));
  return next;
}

// 49. Savings Goal Planner
export function calcSavingsGoal(targetTry, currentTry, monthlyTry) {
  const rem = Math.max(0, (Number(targetTry) || 0) - (Number(currentTry) || 0));
  const m = Number(monthlyTry) || 0;
  if (rem === 0) return { months: 0, targetDate: "Hedefe ulaştın!" };
  if (m <= 0) return { months: Infinity, targetDate: "Aylık birikim gir" };
  const months = Math.ceil(rem / m);
  const dt = new Date();
  dt.setMonth(dt.getMonth() + months);
  return { months, targetDate: dt.toLocaleDateString("tr-TR", { month: "long", year: "numeric" }) };
}

// 50. 81 Turkish License Plates + World Dial Codes Lookup
const TR_PLATES = [
  "", "Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Amasya", "Ankara", "Antalya", "Artvin", "Aydın", "Balıkesir",
  "Bilecik", "Bingöl", "Bitlis", "Bolu", "Burdur", "Bursa", "Çanakkale", "Çankırı", "Çorum", "Denizli",
  "Diyarbakır", "Edirne", "Elazığ", "Erzincan", "Erzurum", "Eskişehir", "Gaziantep", "Giresun", "Gümüşhane", "Hakkâri",
  "Hatay", "Isparta", "Mersin", "İstanbul", "İzmir", "Kars", "Kastamonu", "Kayseri", "Kırklareli", "Kırşehir",
  "Kocaeli", "Konya", "Kütahya", "Malatya", "Manisa", "Kahramanmaraş", "Mardin", "Muğla", "Muş", "Nevşehir",
  "Niğde", "Ordu", "Rize", "Sakarya", "Samsun", "Siirt", "Sinop", "Sivas", "Tekirdağ", "Tokat",
  "Trabzon", "Tunceli", "Şanlıurfa", "Uşak", "Van", "Yozgat", "Zonguldak", "Aksaray", "Bayburt", "Karaman",
  "Kırıkkale", "Batman", "Şırnak", "Bartın", "Ardahan", "Iğdır", "Yalova", "Karabük", "Kilis", "Osmaniye", "Düzce",
];
const DIAL_CODES = {
  "+90": "Türkiye", "+1": "ABD / Kanada", "+44": "İngiltere", "+49": "Almanya", "+33": "Fransa",
  "+39": "İtalya", "+34": "İspanya", "+7": "Rusya / Kazakistan", "+81": "Japonya", "+82": "Güney Kore",
  "+86": "Çin", "+971": "BAE (Dubai)", "+966": "Suudi Arabistan", "+994": "Azerbaycan", "+31": "Hollanda", "+30": "Yunanistan",
};
export function lookupPlateOrDial(query) {
  const q = String(query || "").trim();
  if (!q) return "";
  if (q.startsWith("+")) return DIAL_CODES[q] ? `${q} → ${DIAL_CODES[q]}` : "Bilinmeyen alan kodu (ör. +90, +49, +1)";
  const num = parseInt(q, 10);
  if (!Number.isNaN(num) && num >= 1 && num <= 81) return `${String(num).padStart(2, "0")} → ${TR_PLATES[num]}`;
  const low = q.toLowerCase();
  const idx = TR_PLATES.findIndex((c) => c.toLowerCase().includes(low));
  if (idx > 0) return `${TR_PLATES[idx]} → Plaka ${String(idx).padStart(2, "0")}`;
  return "Plaka (01–81), il adı veya ülke kodu (+49) yaz.";
}
