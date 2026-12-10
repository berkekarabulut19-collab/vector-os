// language: JavaScript, file: frontend/src/components/MegaSuitePanel.jsx, target: React 18
// Zero-Crowding Searchable 40-Tool 0-API-Key Workspace for V.E.C.T.O.R. OS v30.0
import React, { useEffect, useState } from "react";
import { ArrowLeft, Search, Volume2, Trash2 } from "lucide-react";
import { speakBrowserLocal } from "../api.js";
import {
  addCaffeineMg,
  addCarMaintLog,
  addCountdown,
  addFocusMins,
  addMoodLog,
  addShoppingItem,
  base64Tool,
  blinkMorseFlashlight,
  caesarCipher,
  calcAgeZodiac,
  calcBmi,
  calcCaloriesMacro,
  calcCompound,
  calcDateDiff,
  calcDownloadTime,
  calcElectricityCost,
  calcFeelsLike,
  calcFuelCost,
  calcKdv,
  calcLoan,
  calcMarginDiscount,
  calcNeededFinal,
  calcSalaryBreakdown,
  calcSavingsGoal,
  calcScreenDimensions,
  calcSleepCycles,
  calcSplitBill,
  cleanTrackingUrl,
  convertHexColor,
  convertKitchenUnit,
  convertNumberBase,
  evaluatePortfolioLive,
  formatJsonTool,
  generateUuidAndToken,
  getCaffeineToday,
  getCarMaintLogs,
  getCountdowns,
  getFocusTotalMins,
  getMoodLogs,
  getPortfolio,
  getShoppingList,
  getTallyCount,
  getWorldClocks,
  lookupPlateOrDial,
  removeCarMaintLog,
  removeCountdown,
  removeShoppingItem,
  runAiTemplateTool,
  savePortfolio,
  setTallyCount,
  sha256Hex,
  testRegexTool,
  textToMorse,
  toggleShoppingItem,
  toRoman,
  transformTextTool,
} from "../megaSuiteV30.js";

const TOOLS = [
  // Group 1: Finans (1-8)
  { id: "loan", cat: "fin", ico: "💳", name: "Kredi Taksit", desc: "Aylık taksit & faiz" },
  { id: "compound", cat: "fin", ico: "📈", name: "Bileşik Faiz", desc: "Yatırım simülatörü" },
  { id: "kdv", cat: "fin", ico: "🧾", name: "KDV Hesapla", desc: "%1 / %10 / %20" },
  { id: "split", cat: "fin", ico: "🍽️", name: "Hesap Bölüş", desc: "Kişi başı & bahşiş" },
  { id: "fuel", cat: "fin", ico: "⛽", name: "Yakıt Maliyeti", desc: "Yolculuk TL hesabı" },
  { id: "salary", cat: "fin", ico: "💼", name: "Saatlik Ücret", desc: "Net → gün/saat/yıl" },
  { id: "margin", cat: "fin", ico: "🏷️", name: "Kâr Marjı", desc: "Maliyet & % kâr" },
  { id: "portfolio", cat: "fin", ico: "🪙", name: "Canlı Portföy", desc: "USD/Altın/BTC → TL" },
  // Group 2: Sağlık & Yaşam (9-16)
  { id: "bmi", cat: "health", ico: "⚖️", name: "VKİ & İdeal Kilo", desc: "Boy/kilo analizi" },
  { id: "cal", cat: "health", ico: "🔥", name: "Kalori & Makro", desc: "TDEE, protein/karb" },
  { id: "sleep", cat: "health", ico: "😴", name: "Uyku Döngüsü", desc: "90 dk REM saatleri" },
  { id: "caffeine", cat: "health", ico: "☕", name: "Kafein Takip", desc: "Günlük mg & limit" },
  { id: "hiit", cat: "health", ico: "🏋️", name: "HIIT / Tabata", desc: "20sn/10sn spor" },
  { id: "age", cat: "health", ico: "🎂", name: "Yaş & Burç", desc: "Doğum günü sayacı" },
  { id: "feels", cat: "health", ico: "🌡️", name: "Hissedilen Isı", desc: "Nem + rüzgar indeksi" },
  { id: "shop", cat: "health", ico: "🛒", name: "Alışveriş Listesi", desc: "Offline market & TL" },
  // Group 3: 0-Key AI (17-24)
  { id: "ai_email", cat: "ai", ico: "📧", name: "E-posta Yazıcı", desc: "Resmi / samimi mail" },
  { id: "ai_social", cat: "ai", ico: "📱", name: "Sosyal Caption", desc: "Viral gönderi + tag" },
  { id: "ai_interview", cat: "ai", ico: "🧠", name: "Mülakat Koçu", desc: "Soru sor & puanla" },
  { id: "ai_book", cat: "ai", ico: "📖", name: "5 Madde Özet", desc: "Kitap / makale özeti" },
  { id: "ai_devil", cat: "ai", ico: "⚡", name: "Şeytanın Avukatı", desc: "V.O.I.D. risk avcısı" },
  { id: "ai_story", cat: "ai", ico: "🎬", name: "Senaryo Üretici", desc: "Sinematik kısa sahne" },
  { id: "ai_recipe", cat: "ai", ico: "🍳", name: "Malzeme → Tarif", desc: "Evdekiyle yemek yap" },
  { id: "tts_studio", cat: "ai", ico: "🗣️", name: "Stüdyo Okuyucu", desc: "Metni çip sesiyle oku" },
  // Group 4: Teknik & Geliştirici (25-32)
  { id: "json", cat: "dev", ico: "🧩", name: "JSON Biçimle", desc: "Doğrula & sıkıştır" },
  { id: "b64", cat: "dev", ico: "🔐", name: "Base64 UTF-8", desc: "Kodla / çöz" },
  { id: "url", cat: "dev", ico: "🔗", name: "Link Temizleyici", desc: "UTM & takip sil" },
  { id: "sha", cat: "dev", ico: "🔑", name: "SHA-256 Hash", desc: "Kripto özet üret" },
  { id: "color", cat: "dev", ico: "🎨", name: "Renk Çevirici", desc: "HEX ↔ RGB ↔ HSL" },
  { id: "regex", cat: "dev", ico: "🧪", name: "Regex Test", desc: "Canlı desen eşleştir" },
  { id: "base", cat: "dev", ico: "🔢", name: "Sayı Tabanı", desc: "Bin / Oct / Dec / Hex" },
  { id: "uuid", cat: "dev", ico: "🆔", name: "UUID & Token", desc: "Kriptografik ID üret" },
  // Group 5: Zaman, Oyun & Yardımcı (33-40)
  { id: "clocks", cat: "life", ico: "🌍", name: "Dünya Saatleri", desc: "6 şehir canlı saat" },
  { id: "datediff", cat: "life", ico: "📅", name: "Tarih Farkı", desc: "Gün & iş günü hesabı" },
  { id: "countdown", cat: "life", ico: "⏳", name: "Hedef Geri Sayım", desc: "Sınav / tatil sayacı" },
  { id: "dice", cat: "life", ico: "🎲", name: "Zar & Yazı-Tura", desc: "D6 / D20 / Şanslı" },
  { id: "morse", cat: "life", ico: "📡", name: "Mors & Fener", desc: "Mors kodu + ışık sinyali" },
  { id: "mood", cat: "life", ico: "📝", name: "Ruh Hali Günlüğü", desc: "Offline günlük kayıt" },
  { id: "textfmt", cat: "life", ico: "🔤", name: "Roma & Metin", desc: "Roma rakamı / Slug" },
  { id: "tally", cat: "life", ico: "📊", name: "Hızlı Sayaç", desc: "Rep / Zikir / Adet" },
  // Group 6: v32.0 10 New Power Tools (41-50)
  { id: "screen", cat: "dev", ico: "📏", name: "Ekran Boyutu", desc: "İnç → Genişlik/Yükseklik cm" },
  { id: "elec", cat: "fin", ico: "⚡", name: "Elektrik Faturası", desc: "Watt → Aylık/Yıllık TL" },
  { id: "carmaint", cat: "life", ico: "🚗", name: "Araç Bakım/Muayene", desc: "KM & muayene takip" },
  { id: "dltime", cat: "dev", ico: "📶", name: "İndirme Süresi", desc: "GB + Mbps → tam süre" },
  { id: "exam", cat: "life", ico: "🎓", name: "Final Not Hesabı", desc: "Geçmek için kaç lazım?" },
  { id: "kitchen", cat: "health", ico: "🥄", name: "Mutfak Ölçüleri", desc: "Bardak/Kaşık → ml & gr" },
  { id: "caesar", cat: "dev", ico: "🕵️", name: "Sezar / ROT13", desc: "Gizli metin şifrele" },
  { id: "focuslog", cat: "health", ico: "🏆", name: "Odak İstatistiği", desc: "Toplam odak dakikası" },
  { id: "savings", cat: "fin", ico: "💰", name: "Birikim Planlayıcı", desc: "Hedefe kaç ay kaldı?" },
  { id: "plates", cat: "life", ico: "🗺️", name: "81 İl Plaka & Kod", desc: "01–81 plaka & +90/+49" },
];

export default function MegaSuitePanel({ chip = "jarvis", accent = "#00e5ff" }) {
  const [cat, setCat] = useState("all");
  const [query, setQuery] = useState("");
  const [activeId, setActiveId] = useState(null);

  // Shared lightweight inputs for active tool workspace
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  const [c, setC] = useState("");
  const [d, setD] = useState("");
  const [out, setOut] = useState("");
  const [busy, setBusy] = useState(false);

  // Stateful offline trackers
  const [port, setPort] = useState(() => getPortfolio());
  const [caff, setCaff] = useState(() => getCaffeineToday());
  const [shop, setShop] = useState(() => getShoppingList());
  const [moods, setMoods] = useState(() => getMoodLogs());
  const [cds, setCds] = useState(() => getCountdowns());
  const [tally, setTally] = useState(() => getTallyCount());
  const [carLogs, setCarLogs] = useState(() => getCarMaintLogs());
  const [focusMins, setFocusMins] = useState(() => getFocusTotalMins());
  const [hiitOn, setHiitOn] = useState(false);
  const [hiitWork, setHiitWork] = useState(true);
  const [hiitSec, setHiitSec] = useState(20);
  const [hiitRound, setHiitRound] = useState(1);

  useEffect(() => {
    if (!hiitOn) return;
    const t = setInterval(() => {
      setHiitSec((s) => {
        if (s > 1) return s - 1;
        try { navigator.vibrate?.(60); } catch {}
        if (hiitWork) {
          setHiitWork(false);
          return 10;
        }
        if (hiitRound >= 8) {
          setHiitOn(false);
          speakBrowserLocal("Tabata antrenmanı bitti kral, helal olsun!", null, null, chip);
          return 20;
        }
        setHiitRound((r) => r + 1);
        setHiitWork(true);
        return 20;
      });
    }, 1000);
    return () => clearInterval(t);
  }, [hiitOn, hiitWork, hiitRound, chip]);

  const openTool = (id) => {
    setActiveId(id);
    setA("");
    setB("");
    setC("");
    setD("");
    setOut("");
    setBusy(false);
  };

  if (activeId) {
    const meta = TOOLS.find((t) => t.id === activeId);
    const fmt = (n) => Number(n || 0).toLocaleString("tr-TR", { maximumFractionDigits: 2 });
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <button type="button" className="hud-btn" style={{ padding: "5px 10px", fontSize: 11 }} onClick={() => setActiveId(null)}>
            <ArrowLeft size={13} /> Geri
          </button>
          <span className="mono" style={{ fontSize: 12, fontWeight: 800, color: accent }}>
            {meta?.ico} {meta?.name}
          </span>
        </div>

        {/* GROUP 1: FINANS */}
        {activeId === "loan" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <input className="hud-input" type="number" placeholder="Kredi Tutarı (TL, ör. 250000)" value={a} onChange={(e) => setA(e.target.value)} />
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" step="0.1" placeholder="Aylık Faiz % (ör. 3.5)" value={b} onChange={(e) => setB(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Vade (Ay, ör. 24)" value={c} onChange={(e) => setC(e.target.value)} />
            </div>
            {Number(a) > 0 && (() => {
              const r = calcLoan(a, b || 3.5, c || 12);
              return (
                <div className="mono" style={{ fontSize: 12, color: "#00f5a0", lineHeight: 1.6 }}>
                  Aylık Taksit: {fmt(r.monthly)} TL<br />Toplam Ödeme: {fmt(r.total)} TL<br />Toplam Faiz: {fmt(r.interest)} TL
                </div>
              );
            })()}
          </div>
        )}

        {activeId === "compound" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Başlangıç TL" value={a} onChange={(e) => setA(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Aylık Ekleme TL" value={b} onChange={(e) => setB(e.target.value)} />
            </div>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Yıllık Getiri %" value={c} onChange={(e) => setC(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Yıl" value={d} onChange={(e) => setD(e.target.value)} />
            </div>
            {(Number(a) > 0 || Number(b) > 0) && (() => {
              const r = calcCompound(a, b, c || 25, d || 5);
              return <div className="mono" style={{ fontSize: 12, color: "#00f5a0", lineHeight: 1.6 }}>Gelecek Değer: {fmt(r.finalVal)} TL<br />Yatırılan: {fmt(r.invested)} TL<br />Net Kazanç: {fmt(r.profit)} TL</div>;
            })()}
          </div>
        )}

        {activeId === "kdv" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <input className="hud-input" type="number" placeholder="Tutar (TL)" value={a} onChange={(e) => setA(e.target.value)} />
            <div style={{ display: "flex", gap: 6 }}>
              {[1, 10, 20].map((rt) => (
                <button key={rt} type="button" className={`hud-btn ${(b || "20") === String(rt) ? "active" : ""}`} style={{ flex: 1, justifyContent: "center" }} onClick={() => setB(String(rt))}>%{rt}</button>
              ))}
              <button type="button" className={`hud-btn ${c === "inc" ? "emerald" : ""}`} onClick={() => setC(c === "inc" ? "" : "inc")}>{c === "inc" ? "Dahil" : "Hariç"}</button>
            </div>
            {Number(a) > 0 && (() => {
              const r = calcKdv(a, Number(b || 20), c === "inc");
              return <div className="mono" style={{ fontSize: 12, color: "#00f5a0", lineHeight: 1.6 }}>Net: {fmt(r.net)} TL · KDV: {fmt(r.kdv)} TL · Genel Toplam: {fmt(r.gross)} TL</div>;
            })()}
          </div>
        )}

        {activeId === "split" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <input className="hud-input" type="number" placeholder="Toplam Hesap (TL)" value={a} onChange={(e) => setA(e.target.value)} />
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Kişi Sayısı (ör. 4)" value={b} onChange={(e) => setB(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Bahşiş % (ör. 10)" value={c} onChange={(e) => setC(e.target.value)} />
            </div>
            {Number(a) > 0 && (() => {
              const r = calcSplitBill(a, b || 2, c || 0);
              return <div className="mono" style={{ fontSize: 12, color: "#00f5a0" }}>Kişi Başı: {fmt(r.perPerson)} TL (Toplam: {fmt(r.grandTotal)} TL)</div>;
            })()}
          </div>
        )}

        {activeId === "fuel" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Mesafe (km)" value={a} onChange={(e) => setA(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" step="0.1" placeholder="L/100km (ör. 7.2)" value={b} onChange={(e) => setB(e.target.value)} />
            </div>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" step="0.1" placeholder="Litre TL (ör. 46)" value={c} onChange={(e) => setC(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Kişi (ör. 1)" value={d} onChange={(e) => setD(e.target.value)} />
            </div>
            {Number(a) > 0 && (() => {
              const r = calcFuelCost(a, b || 7, c || 46, d || 1);
              return <div className="mono" style={{ fontSize: 12, color: "#00f5a0" }}>Yakıt: {fmt(r.liters)} L · Toplam: {fmt(r.total)} TL · Kişi Başı: {fmt(r.perPerson)} TL</div>;
            })()}
          </div>
        )}

        {activeId === "salary" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <input className="hud-input" type="number" placeholder="Aylık Net Maaş (TL)" value={a} onChange={(e) => setA(e.target.value)} />
            <input className="hud-input" type="number" placeholder="Haftalık Saat (varsayılan 45)" value={b} onChange={(e) => setB(e.target.value)} />
            {Number(a) > 0 && (() => {
              const r = calcSalaryBreakdown(a, b || 45);
              return <div className="mono" style={{ fontSize: 12, color: "#00f5a0", lineHeight: 1.6 }}>Saatlik: {fmt(r.hourly)} TL<br />Günlük: {fmt(r.daily)} TL<br />Yıllık: {fmt(r.yearly)} TL</div>;
            })()}
          </div>
        )}

        {activeId === "margin" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Maliyet (TL)" value={a} onChange={(e) => setA(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Satış Fiyatı (TL)" value={b} onChange={(e) => setB(e.target.value)} />
            </div>
            {Number(b) > 0 && (() => {
              const r = calcMarginDiscount(a, b);
              return <div className="mono" style={{ fontSize: 12, color: "#00f5a0" }}>Net Kâr: {fmt(r.profit)} TL · Marj: %{fmt(r.marginPct)} · Zam/Markup: %{fmt(r.markupPct)}</div>;
            })()}
          </div>
        )}

        {activeId === "portfolio" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
              {[["usd", "Dolar ($)"], ["eur", "Euro (€)"], ["gold", "Gram Altın"], ["btc", "Bitcoin (BTC)"]].map(([k, lbl]) => (
                <input key={k} className="hud-input" type="number" step="any" placeholder={lbl} value={port[k] || ""} onChange={(e) => setPort(savePortfolio({ ...port, [k]: Number(e.target.value) || 0 }))} />
              ))}
            </div>
            <button type="button" className="hud-btn active" disabled={busy} onClick={async () => {
              setBusy(true);
              const r = await evaluatePortfolioLive(port);
              setOut(`Toplam Portföy: ${fmt(r.totalTry)} TL (~${fmt(r.totalUsd)} $)`);
              setBusy(false);
            }}>{busy ? "Canlı Kur Çekiliyor..." : "Canlı Kurla Hesapla"}</button>
            {out && <div className="mono" style={{ fontSize: 13, color: "#00f5a0", fontWeight: 800 }}>{out}</div>}
          </div>
        )}

        {/* GROUP 2: SAĞLIK & YAŞAM */}
        {activeId === "bmi" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Kilo (kg)" value={a} onChange={(e) => setA(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Boy (cm)" value={b} onChange={(e) => setB(e.target.value)} />
            </div>
            {Number(a) > 0 && Number(b) > 0 && (() => {
              const r = calcBmi(a, b);
              return <div className="mono" style={{ fontSize: 12, color: "#00f5a0" }}>VKİ: {r.bmi.toFixed(1)} ({r.label}) · İdeal Aralık: {r.idealMin}–{r.idealMax} kg</div>;
            })()}
          </div>
        )}

        {activeId === "cal" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Kilo kg" value={a} onChange={(e) => setA(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Boy cm" value={b} onChange={(e) => setB(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Yaş" value={c} onChange={(e) => setC(e.target.value)} />
            </div>
            {Number(a) > 0 && (() => {
              const r = calcCaloriesMacro(a, b || 175, c || 25, "m", 1.55);
              return <div className="mono" style={{ fontSize: 11.5, color: "#00f5a0", lineHeight: 1.6 }}>Günlük Koruma: {r.tdee} kcal · Yağ Yakımı: {r.cut} kcal · Hacim: {r.bulk} kcal<br />Protein: {r.proteinG}g · Karb: {r.carbG}g · Yağ: {r.fatG}g</div>;
            })()}
          </div>
        )}

        {activeId === "sleep" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <input className="hud-input" type="time" value={a || "07:30"} onChange={(e) => setA(e.target.value)} />
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {calcSleepCycles(a || "07:30").map((s) => (
                <div key={s.cycles} className="hud-badge ok" style={{ padding: "6px 10px", fontSize: 11 }}>
                  {s.time} ({s.hours} sa · {s.cycles} döngü)
                </div>
              ))}
            </div>
          </div>
        )}

        {activeId === "caffeine" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div className="mono" style={{ fontSize: 13, color: caff.mg > 350 ? "#ff2a4a" : "#00f5a0", fontWeight: 800 }}>
              Bugün: {caff.mg} mg / 400 mg ({caff.cups} fincan)
            </div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              <button type="button" className="hud-btn active" onClick={() => setCaff(addCaffeineMg(65))}>+ Türk Kahvesi (65mg)</button>
              <button type="button" className="hud-btn active" onClick={() => setCaff(addCaffeineMg(95))}>+ Filtre/Espresso (95mg)</button>
              <button type="button" className="hud-btn" onClick={() => setCaff(addCaffeineMg(80))}>+ Enerji (80mg)</button>
            </div>
          </div>
        )}

        {activeId === "hiit" && (
          <div className="hud-panel" style={{ padding: 14, display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
            <div className="mono" style={{ fontSize: 12, color: hiitWork ? "#ff2a4a" : "#00f5a0", fontWeight: 800 }}>
              TUR {hiitRound}/8 · {hiitWork ? "TAM GÜÇ ÇALIŞ!" : "DİNLEN"}
            </div>
            <div className="mono" style={{ fontSize: 38, fontWeight: 900, color: "#f8fafc" }}>{hiitSec}s</div>
            <div style={{ display: "flex", gap: 8 }}>
              <button type="button" className={`hud-btn ${hiitOn ? "danger" : "emerald"}`} onClick={() => setHiitOn((v) => !v)}>{hiitOn ? "Duraklat" : "Başlat"}</button>
              <button type="button" className="hud-btn" onClick={() => { setHiitOn(false); setHiitWork(true); setHiitSec(20); setHiitRound(1); }}>Sıfırla</button>
            </div>
          </div>
        )}

        {activeId === "age" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <input className="hud-input" type="date" value={a} onChange={(e) => setA(e.target.value)} />
            {a && (() => {
              const r = calcAgeZodiac(a);
              return r ? <div className="mono" style={{ fontSize: 12, color: "#00f5a0" }}>Yaş: {r.age} · Burç: {r.zodiac} · Doğum gününe {r.daysLeft} gün kaldı!</div> : null;
            })()}
          </div>
        )}

        {activeId === "feels" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Sıcaklık °C" value={a} onChange={(e) => setA(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Nem %" value={b} onChange={(e) => setB(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Rüzgar km/h" value={c} onChange={(e) => setC(e.target.value)} />
            </div>
            {a !== "" && <div className="mono" style={{ fontSize: 13, color: accent }}>Hissedilen Sıcaklık: {calcFeelsLike(a, b || 50, c || 10).toFixed(1)} °C</div>}
          </div>
        )}

        {activeId === "shop" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 7 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} placeholder="Ürün (ör. Süt)" value={a} onChange={(e) => setA(e.target.value)} />
              <input className="hud-input" style={{ width: 82 }} type="number" placeholder="TL" value={b} onChange={(e) => setB(e.target.value)} />
              <button type="button" className="hud-btn emerald" onClick={() => { setShop(addShoppingItem(a, b)); setA(""); setB(""); }}>+</button>
            </div>
            <div className="mono" style={{ fontSize: 11, color: "#00f5a0" }}>Tahmini Sepet: {fmt(shop.reduce((s, x) => s + (x.price || 0), 0))} TL</div>
            {shop.map((it) => (
              <div key={it.id} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
                <button type="button" className={`hud-btn ${it.done ? "emerald" : ""}`} style={{ padding: "3px 7px", fontSize: 10 }} onClick={() => setShop(toggleShoppingItem(it.id))}>{it.done ? "✓" : "○"}</button>
                <span style={{ flex: 1, fontSize: 12, textDecoration: it.done ? "line-through" : "none", color: it.done ? "#64748b" : "#f1f5f9" }}>{it.name} {it.price ? `(${it.price}₺)` : ""}</span>
                <button type="button" className="hud-btn danger" style={{ padding: "3px 6px" }} onClick={() => setShop(removeShoppingItem(it.id))}><Trash2 size={11} /></button>
              </div>
            ))}
          </div>
        )}

        {/* GROUP 3: 0-KEY AI TEMPLATES */}
        {activeId.startsWith("ai_") && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <textarea className="hud-input" rows={3} placeholder="Konuyu, malzemeleri veya fikrini yaz..." value={a} onChange={(e) => setA(e.target.value)} />
            <button type="button" className="hud-btn active" disabled={busy} onClick={async () => {
              if (!a.trim()) return;
              setBusy(true);
              const res = await runAiTemplateTool(activeId.replace("ai_", ""), a, b, chip);
              setOut(res);
              setBusy(false);
            }}>{busy ? "0-Key AI Üretiyor..." : "⚡ Hemen Üret (0 API Key)"}</button>
            {out && (
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                <div style={{ fontSize: 12.5, color: "#f1f5f9", whiteSpace: "pre-wrap", lineHeight: 1.5 }}>{out}</div>
                <div style={{ display: "flex", gap: 6 }}>
                  <button type="button" className="hud-btn emerald" onClick={() => navigator.clipboard?.writeText?.(out)}>Kopyala</button>
                  <button type="button" className="hud-btn" onClick={() => speakBrowserLocal(out, null, null, chip)}><Volume2 size={12} /> Sesli Oku</button>
                </div>
              </div>
            )}
          </div>
        )}

        {activeId === "tts_studio" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <textarea className="hud-input" rows={4} placeholder="Sesli okutmak istediğin uzun metni yapıştır..." value={a} onChange={(e) => setA(e.target.value)} />
            <button type="button" className="hud-btn active" onClick={() => a.trim() && speakBrowserLocal(a.trim(), null, null, chip)}>
              <Volume2 size={13} /> Çip Sesiyle Seslendir
            </button>
          </div>
        )}

        {/* GROUP 4: DEV & TECH */}
        {activeId === "json" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 7 }}>
            <textarea className="hud-input mono" rows={4} placeholder='{"hello":"vector"}' value={a} onChange={(e) => setA(e.target.value)} />
            <div style={{ display: "flex", gap: 6 }}>
              <button type="button" className="hud-btn active" onClick={() => setOut(formatJsonTool(a, false).out)}>Biçimle</button>
              <button type="button" className="hud-btn" onClick={() => setOut(formatJsonTool(a, true).out)}>Sıkıştır</button>
            </div>
            {out && <pre className="mono" style={{ fontSize: 11, color: "#00f5a0", overflowX: "auto", margin: 0 }}>{out}</pre>}
          </div>
        )}

        {activeId === "b64" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 7 }}>
            <textarea className="hud-input" rows={3} placeholder="Metin veya Base64..." value={a} onChange={(e) => setA(e.target.value)} />
            <div style={{ display: "flex", gap: 6 }}>
              <button type="button" className="hud-btn active" onClick={() => setOut(base64Tool(a, false))}>Encode</button>
              <button type="button" className="hud-btn emerald" onClick={() => setOut(base64Tool(a, true))}>Decode</button>
            </div>
            {out && <div className="mono" style={{ fontSize: 11.5, color: "#00f5a0", wordBreak: "break-all" }}>{out}</div>}
          </div>
        )}

        {activeId === "url" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 7 }}>
            <input className="hud-input" placeholder="https://site.com/?utm_source=..." value={a} onChange={(e) => setA(e.target.value)} />
            <div style={{ display: "flex", gap: 6 }}>
              <button type="button" className="hud-btn active" onClick={() => setOut(cleanTrackingUrl(a))}>UTM Temizle</button>
              <button type="button" className="hud-btn" onClick={() => setOut(encodeURIComponent(a))}>Encode</button>
              <button type="button" className="hud-btn" onClick={() => { try { setOut(decodeURIComponent(a)); } catch { setOut(a); } }}>Decode</button>
            </div>
            {out && <div className="mono" style={{ fontSize: 11.5, color: "#00f5a0", wordBreak: "break-all" }}>{out}</div>}
          </div>
        )}

        {activeId === "sha" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 7 }}>
            <input className="hud-input" placeholder="Hash alınacak metin..." value={a} onChange={(e) => setA(e.target.value)} />
            <button type="button" className="hud-btn active" onClick={async () => setOut(await sha256Hex(a))}>SHA-256 Üret</button>
            {out && <div className="mono" style={{ fontSize: 11, color: "#00f5a0", wordBreak: "break-all" }}>{out}</div>}
          </div>
        )}

        {activeId === "color" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <input type="color" value={a || "#00e5ff"} onChange={(e) => setA(e.target.value)} style={{ width: 44, height: 36, border: "none", background: "transparent" }} />
              <input className="hud-input" style={{ flex: 1 }} placeholder="#00E5FF" value={a || "#00e5ff"} onChange={(e) => setA(e.target.value)} />
            </div>
            {(() => {
              const r = convertHexColor(a || "#00e5ff");
              return r ? <div className="mono" style={{ fontSize: 12, color: "#f8fafc", lineHeight: 1.6 }}>{r.hex}<br />{r.rgb}<br />{r.hsl}</div> : null;
            })()}
          </div>
        )}

        {activeId === "regex" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 7 }}>
            <input className="hud-input mono" placeholder="Desen (ör. \d+)" value={a} onChange={(e) => setA(e.target.value)} />
            <textarea className="hud-input" rows={2} placeholder="Test metni..." value={b} onChange={(e) => setB(e.target.value)} />
            {a && (() => {
              const r = testRegexTool(a, "gi", b);
              return <div className="mono" style={{ fontSize: 11.5, color: r.ok ? "#00f5a0" : "#ff2a4a" }}>{r.ok ? `${r.count} eşleşme: ${r.matches.join(", ")}` : r.error}</div>;
            })()}
          </div>
        )}

        {activeId === "base" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 7 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} placeholder="Sayı (ör. 255)" value={a} onChange={(e) => setA(e.target.value)} />
              <select className="hud-input" style={{ width: 88 }} value={b || "10"} onChange={(e) => setB(e.target.value)}>
                <option value="10">DEC</option><option value="16">HEX</option><option value="2">BIN</option><option value="8">OCT</option>
              </select>
            </div>
            {a && (() => {
              const r = convertNumberBase(a, b || 10);
              return r ? <div className="mono" style={{ fontSize: 11.5, color: "#00f5a0", lineHeight: 1.6 }}>DEC: {r.dec}<br />HEX: 0x{r.hex}<br />BIN: {r.bin}<br />OCT: {r.oct}</div> : null;
            })()}
          </div>
        )}

        {activeId === "uuid" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <button type="button" className="hud-btn active" onClick={() => { const g = generateUuidAndToken(); setOut(`UUID: ${g.uuid}\nTOKEN: ${g.hexToken}`); }}>Yeni UUID &amp; Token Üret</button>
            {out && <pre className="mono" style={{ fontSize: 11, color: "#00f5a0", whiteSpace: "pre-wrap", margin: 0 }}>{out}</pre>}
          </div>
        )}

        {/* GROUP 5: LIFE & FUN */}
        {activeId === "clocks" && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
            {getWorldClocks().map((w) => (
              <div key={w.city} className="hud-panel" style={{ padding: 10, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontSize: 12, color: "#cbd5e1" }}>{w.city}</span>
                <span className="mono" style={{ fontSize: 14, fontWeight: 800, color: accent }}>{w.time}</span>
              </div>
            ))}
          </div>
        )}

        {activeId === "datediff" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 7 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="date" value={a} onChange={(e) => setA(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="date" value={b} onChange={(e) => setB(e.target.value)} />
            </div>
            {a && b && (() => {
              const r = calcDateDiff(a, b);
              return r ? <div className="mono" style={{ fontSize: 12, color: "#00f5a0" }}>{r.days} gün · {r.weeks} hafta · {r.workdays} iş günü</div> : null;
            })()}
          </div>
        )}

        {activeId === "countdown" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 7 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} placeholder="Hedef (ör. Tatil)" value={a} onChange={(e) => setA(e.target.value)} />
              <input className="hud-input" style={{ width: 130 }} type="date" value={b} onChange={(e) => setB(e.target.value)} />
              <button type="button" className="hud-btn emerald" onClick={() => { setCds(addCountdown(a, b)); setA(""); }}>+</button>
            </div>
            {cds.map((x) => {
              const left = Math.ceil((new Date(x.date) - new Date()) / 86400000);
              return (
                <div key={x.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span style={{ fontSize: 12 }}>{x.title} ({x.date})</span>
                  <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                    <span className="mono" style={{ fontSize: 12, color: "#00f5a0", fontWeight: 800 }}>{left >= 0 ? `${left} gün` : "Geçti"}</span>
                    <button type="button" className="hud-btn danger" style={{ padding: "2px 5px" }} onClick={() => setCds(removeCountdown(x.id))}><Trash2 size={10} /></button>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {activeId === "dice" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              <button type="button" className="hud-btn active" onClick={() => setOut(`🎲 D6 Zar: ${Math.floor(Math.random() * 6) + 1}`)}>Zar (D6)</button>
              <button type="button" className="hud-btn active" onClick={() => setOut(`🎲 D20 Zar: ${Math.floor(Math.random() * 20) + 1}`)}>Zar (D20)</button>
              <button type="button" className="hud-btn emerald" onClick={() => setOut(`🪙 ${Math.random() < 0.5 ? "YAZI" : "TURA"}`)}>Yazı-Tura</button>
              <button type="button" className="hud-btn" onClick={() => setOut(`🍀 Şanslı Sayı: ${Math.floor(Math.random() * 100) + 1}`)}>1–100</button>
            </div>
            {out && <div className="mono" style={{ fontSize: 18, color: "#00f5a0", fontWeight: 800, textAlign: "center" }}>{out}</div>}
          </div>
        )}

        {activeId === "morse" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 7 }}>
            <input className="hud-input" placeholder="Mesaj yaz (ör. SOS)" value={a} onChange={(e) => setA(e.target.value)} />
            {a && <div className="mono" style={{ fontSize: 14, color: accent, letterSpacing: "0.14em" }}>{textToMorse(a)}</div>}
            <button type="button" className="hud-btn active" onClick={() => blinkMorseFlashlight(textToMorse(a || "SOS"))}>🔦 Fenerle Mors Çak</button>
          </div>
        )}

        {activeId === "mood" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 7 }}>
            <div style={{ display: "flex", gap: 6 }}>
              {["🔥", "😎", "😌", "😤", "😴"].map((em) => (
                <button key={em} type="button" className={`hud-btn ${(b || "🔥") === em ? "active" : ""}`} onClick={() => setB(em)}>{em}</button>
              ))}
            </div>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} placeholder="Bugün nasıl hissediyorsun?" value={a} onChange={(e) => setA(e.target.value)} />
              <button type="button" className="hud-btn emerald" onClick={() => { setMoods(addMoodLog(b || "🔥", a)); setA(""); }}>Kaydet</button>
            </div>
            {moods.slice(0, 6).map((m) => (
              <div key={m.id} style={{ fontSize: 12, color: "#e2e8f0" }}>{m.emoji} <span className="mono" style={{ fontSize: 10, color: "#94a3b8" }}>{m.at}</span> — {m.note}</div>
            ))}
          </div>
        )}

        {activeId === "textfmt" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 7 }}>
            <input className="hud-input" placeholder="Sayı (Roma için) veya metin..." value={a} onChange={(e) => setA(e.target.value)} />
            <div style={{ display: "flex", gap: 5, flexWrap: "wrap" }}>
              <button type="button" className="hud-btn active" onClick={() => setOut(toRoman(a))}>Roma</button>
              <button type="button" className="hud-btn" onClick={() => setOut(transformTextTool(a, "upper"))}>BÜYÜK</button>
              <button type="button" className="hud-btn" onClick={() => setOut(transformTextTool(a, "lower"))}>küçük</button>
              <button type="button" className="hud-btn" onClick={() => setOut(transformTextTool(a, "reverse"))}>Ters</button>
              <button type="button" className="hud-btn" onClick={() => setOut(transformTextTool(a, "slug"))}>Slug</button>
            </div>
            {out && <div className="mono" style={{ fontSize: 13, color: "#00f5a0" }}>{out}</div>}
          </div>
        )}

        {activeId === "tally" && (
          <div className="hud-panel" style={{ padding: 16, display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
            <div className="mono" style={{ fontSize: 44, fontWeight: 900, color: accent }}>{tally}</div>
            <div style={{ display: "flex", gap: 10 }}>
              <button type="button" className="hud-btn" style={{ padding: "10px 18px", fontSize: 16 }} onClick={() => setTally(setTallyCount(tally - 1))}>-1</button>
              <button type="button" className="hud-btn active" style={{ padding: "10px 26px", fontSize: 18 }} onClick={() => { try { navigator.vibrate?.(15); } catch {} setTally(setTallyCount(tally + 1)); }}>+1</button>
              <button type="button" className="hud-btn danger" style={{ padding: "10px 14px", fontSize: 12 }} onClick={() => setTally(setTallyCount(0))}>Sıfırla</button>
            </div>
          </div>
        )}

        {/* GROUP 6: v32.0 10 NEW POWER TOOLS (41-50) */}
        {activeId === "screen" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Ekran İnç (ör. 55)" value={a} onChange={(e) => setA(e.target.value)} />
              <select className="hud-input" style={{ width: 92 }} value={b || "16:9"} onChange={(e) => setB(e.target.value)}>
                <option value="16:9">16:9</option><option value="21:9">21:9</option><option value="4:3">4:3</option>
              </select>
            </div>
            {Number(a) > 0 && (() => {
              const r = calcScreenDimensions(a, b || "16:9");
              return r ? <div className="mono" style={{ fontSize: 12, color: "#00f5a0" }}>Çapraz: {r.diagCm.toFixed(1)} cm · Genişlik: {r.widthCm.toFixed(1)} cm · Yükseklik: {r.heightCm.toFixed(1)} cm</div> : null;
            })()}
          </div>
        )}

        {activeId === "elec" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Güç (Watt, ör. 750)" value={a} onChange={(e) => setA(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Günlük Saat (ör. 6)" value={b} onChange={(e) => setB(e.target.value)} />
              <input className="hud-input" style={{ width: 80 }} type="number" step="0.1" placeholder="TL/kWh" value={c} onChange={(e) => setC(e.target.value)} />
            </div>
            {Number(a) > 0 && (() => {
              const r = calcElectricityCost(a, b || 4, c || 3.2);
              return <div className="mono" style={{ fontSize: 12, color: "#00f5a0", lineHeight: 1.6 }}>Aylık: {r.kwhMonth.toFixed(1)} kWh · {fmt(r.monthly)} TL<br />Günlük: {fmt(r.daily)} TL · Yıllık: {fmt(r.yearly)} TL</div>;
            })()}
          </div>
        )}

        {activeId === "carmaint" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 7 }}>
            <input className="hud-input" placeholder="İşlem (ör. Yağ Değişimi / Muayene)" value={a} onChange={(e) => setA(e.target.value)} />
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} placeholder="KM (ör. 125000)" value={b} onChange={(e) => setB(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="date" value={c} onChange={(e) => setC(e.target.value)} />
              <button type="button" className="hud-btn emerald" onClick={() => { setCarLogs(addCarMaintLog(a, b, c)); setA(""); setB(""); }}>+</button>
            </div>
            {carLogs.map((x) => (
              <div key={x.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: 12 }}>
                <span>🚗 {x.title} {x.km ? `(${x.km} km)` : ""} {x.nextDate ? `· ${x.nextDate}` : ""}</span>
                <button type="button" className="hud-btn danger" style={{ padding: "2px 6px" }} onClick={() => setCarLogs(removeCarMaintLog(x.id))}><Trash2 size={10} /></button>
              </div>
            ))}
          </div>
        )}

        {activeId === "dltime" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" step="0.1" placeholder="Boyut (GB, ör. 50)" value={a} onChange={(e) => setA(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Hız (Mbps, ör. 100)" value={b} onChange={(e) => setB(e.target.value)} />
            </div>
            {Number(a) > 0 && Number(b) > 0 && <div className="mono" style={{ fontSize: 13, color: "#00f5a0", fontWeight: 800 }}>Tahmini Süre: {calcDownloadTime(a, b).text}</div>}
          </div>
        )}

        {activeId === "exam" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Vize Notun (ör. 45)" value={a} onChange={(e) => setA(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Vize % (40)" value={b} onChange={(e) => setB(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Geçme (60)" value={c} onChange={(e) => setC(e.target.value)} />
            </div>
            {a !== "" && (() => {
              const r = calcNeededFinal(a, b || 40, c || 60);
              return <div className="mono" style={{ fontSize: 13, color: r.impossible ? "#ff2a4a" : "#00f5a0", fontWeight: 800 }}>{r.impossible ? `Finalden ${r.needed.toFixed(1)} lazım (100 üstü!)` : `Finalden en az ${r.needed.toFixed(1)} almalısın.`}</div>;
            })()}
          </div>
        )}

        {activeId === "kitchen" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ width: 90 }} type="number" step="0.5" placeholder="Adet" value={a || "1"} onChange={(e) => setA(e.target.value)} />
              <select className="hud-input" style={{ flex: 1 }} value={b || "Su Bardağı"} onChange={(e) => setB(e.target.value)}>
                {["Su Bardağı", "Çay Bardağı", "Yemek Kaşığı", "Tatlı Kaşığı", "Çay Kaşığı", "Cup (ABD)"].map((u) => <option key={u} value={u}>{u}</option>)}
              </select>
            </div>
            {(() => {
              const r = convertKitchenUnit(a || 1, b || "Su Bardağı");
              return <div className="mono" style={{ fontSize: 12, color: "#00f5a0" }}>Sıvı: {r.ml} ml · Un: ~{r.flourG} g · Şeker: ~{r.sugarG} g · Yağ: ~{r.oilG} g</div>;
            })()}
          </div>
        )}

        {activeId === "caesar" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <input className="hud-input" placeholder="Şifrelenecek metin..." value={a} onChange={(e) => setA(e.target.value)} />
            <input className="hud-input" type="number" placeholder="Kaydırma (ROT13 için 13)" value={b} onChange={(e) => setB(e.target.value)} />
            {a && <div className="mono" style={{ fontSize: 13, color: "#00f5a0", wordBreak: "break-all" }}>{caesarCipher(a, b || 13)}</div>}
          </div>
        )}

        {activeId === "focuslog" && (
          <div className="hud-panel" style={{ padding: 14, display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
            <div className="mono" style={{ fontSize: 32, fontWeight: 900, color: accent }}>{focusMins} dk ({(focusMins / 60).toFixed(1)} sa)</div>
            <div style={{ display: "flex", gap: 8 }}>
              <button type="button" className="hud-btn active" onClick={() => setFocusMins(addFocusMins(25))}>+25 dk</button>
              <button type="button" className="hud-btn emerald" onClick={() => setFocusMins(addFocusMins(50))}>+50 dk</button>
            </div>
          </div>
        )}

        {activeId === "savings" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <input className="hud-input" type="number" placeholder="Hedef Tutar (TL)" value={a} onChange={(e) => setA(e.target.value)} />
            <div style={{ display: "flex", gap: 6 }}>
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Mevcut Birikim TL" value={b} onChange={(e) => setB(e.target.value)} />
              <input className="hud-input" style={{ flex: 1 }} type="number" placeholder="Aylık Kenara Atılan TL" value={c} onChange={(e) => setC(e.target.value)} />
            </div>
            {Number(a) > 0 && Number(c) > 0 && (() => {
              const r = calcSavingsGoal(a, b || 0, c);
              return <div className="mono" style={{ fontSize: 12.5, color: "#00f5a0", fontWeight: 800 }}>Hedefe {r.months} ay kaldı → Tahmini Tarih: {r.targetDate}</div>;
            })()}
          </div>
        )}

        {activeId === "plates" && (
          <div className="hud-panel" style={{ padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            <input className="hud-input" placeholder="Plaka (34), il (İzmir) veya alan kodu (+49)..." value={a} onChange={(e) => setA(e.target.value)} />
            {a && <div className="mono" style={{ fontSize: 14, color: "#00f5a0", fontWeight: 800 }}>{lookupPlateOrDial(a)}</div>}
          </div>
        )}
      </div>
    );
  }

  const filtered = TOOLS.filter((t) => {
    if (cat !== "all" && t.cat !== cat) return false;
    if (query.trim()) {
      const q = query.toLowerCase();
      return t.name.toLowerCase().includes(q) || t.desc.toLowerCase().includes(q);
    }
    return true;
  });

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      <div style={{ position: "relative" }}>
        <Search size={13} style={{ position: "absolute", left: 10, top: 11, color: "#64748b" }} />
        <input
          className="hud-input"
          style={{ width: "100%", paddingLeft: 30, boxSizing: "border-box" }}
          placeholder="50 süper araç içinde ara (kredi, plaka, elektrik, json, mors...)"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </div>
      <div style={{ display: "flex", gap: 6, overflowX: "auto", paddingBottom: 2 }}>
        {[
          { id: "all", lbl: "Tümü (50)" },
          { id: "fin", lbl: "💰 Finans" },
          { id: "health", lbl: "🏃 Sağlık" },
          { id: "ai", lbl: "🧠 0-Key AI" },
          { id: "dev", lbl: "🛠️ Teknik" },
          { id: "life", lbl: "⏳ Yaşam" },
        ].map((cItem) => (
          <button
            key={cItem.id}
            type="button"
            className={`hud-btn ${cat === cItem.id ? "active" : ""}`}
            style={{ padding: "5px 10px", fontSize: 10.5, borderRadius: 999, whiteSpace: "nowrap", flexShrink: 0 }}
            onClick={() => setCat(cItem.id)}
          >
            {cItem.lbl}
          </button>
        ))}
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 8 }}>
        {filtered.map((t) => (
          <button
            key={t.id}
            type="button"
            className="hud-panel"
            onClick={() => openTool(t.id)}
            style={{
              padding: "10px 10px",
              textAlign: "left",
              display: "flex",
              flexDirection: "column",
              gap: 3,
              cursor: "pointer",
              border: "1px solid var(--border-hud)",
            }}
          >
            <div style={{ fontSize: 12, fontWeight: 700, color: "#f8fafc" }}>{t.ico} {t.name}</div>
            <div style={{ fontSize: 10.5, color: "#94a3b8", lineHeight: 1.3 }}>{t.desc}</div>
          </button>
        ))}
      </div>
    </div>
  );
}
