// language: JavaScript, file: frontend/src/components/MobileSuperHub.jsx, target: React 18 + Android APK v8.0
// 100% Standalone Mobile Singularity Hub (Vision Solver, Cockpit Mode, AirDrop, Expenses, Translator, OMEGA Controls)
import React, { useEffect, useRef, useState } from "react";
import {
  Navigation,
  Send,
  Phone,
  Timer,
  StickyNote,
  Trash2,
  Copy,
  CloudSun,
  TrendingUp,
  Smartphone,
  Camera,
  Car,
  Wallet,
  Languages,
  Share2,
  Moon,
  X,
  Cpu,
  ExternalLink,
} from "lucide-react";
import {
  COLAB_SERVER_NOTEBOOK_URL,
  apiFetch,
  clearColabApiConfig,
  executeClientAction,
  fetchLiveLimits,
  fetchStandaloneHoloRoute,
  getColabApiConfig,
  getWakeConfig,
  isNativeAndroid,
  isVipActive,
  probeColabServer,
  setColabApiConfig,
  setVipKey,
  speakBrowserLocal,
  syncCloudStatePush,
  verifyAndActivateVip,
} from "../api.js";

const NOTES_KEY = "vector_mobile_notes_v1";
const EXPENSES_KEY = "vector_mobile_expenses_v1";

function loadJson(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key) || JSON.stringify(fallback));
  } catch {
    return fallback;
  }
}

export default function MobileSuperHub({ onNotify, onOpenHoloRoute, pcOnline = false, onOpenStudio, onWakePc, pcSection = null }) {
  const [hubTab, setHubTab] = useState("vaults"); // vaults | phone | tools | pc
  const [limitsData, setLimitsData] = useState(null);
  const [limitsBusy, setLimitsBusy] = useState(false);
  const [liveStrip, setLiveStrip] = useState({ temp: null, usd: null, btc: null });
  const [routeDest, setRouteDest] = useState("");
  const [routeBusy, setRouteBusy] = useState(false);

  const [contact, setContact] = useState("");
  const [msgText, setMsgText] = useState("");

  const [notes, setNotes] = useState(() => loadJson(NOTES_KEY, []));
  const [noteInput, setNoteInput] = useState("");

  const [expenses, setExpenses] = useState(() => loadJson(EXPENSES_KEY, []));
  const [expAmt, setExpAmt] = useState("");
  const [expNote, setExpNote] = useState("");

  const [airdropText, setAirdropText] = useState("");
  const [trInput, setTrInput] = useState("");
  const [trOut, setTrOut] = useState("");
  const [visionResult, setVisionResult] = useState("");
  const [visionBusy, setVisionBusy] = useState(false);
  const camInputRef = useRef(null);

  const [cockpitOpen, setCockpitOpen] = useState(false);
  const [orbOn, setOrbOn] = useState(() => Boolean(window.AndroidJarvis?.isFloatingOrbRunning?.()));
  const [wakeOn, setWakeOn] = useState(false);
  const [readNotifOn, setReadNotifOn] = useState(false);
  const [vipOn, setVipOn] = useState(() => isVipActive());
  const [vipInput, setVipInput] = useState("");
  const [vipBusy, setVipBusy] = useState(false);
  const [colabUrlInput, setColabUrlInput] = useState(() => getColabApiConfig().url || "");
  const [colabHealth, setColabHealth] = useState(() => getColabApiConfig().cachedHealth || null);
  const [colabBusy, setColabBusy] = useState(false);

  const loadLimits = async () => {
    setLimitsBusy(true);
    const d = await fetchLiveLimits();
    if (d?.ok) setLimitsData(d);
    setLimitsBusy(false);
  };

  useEffect(() => {
    let alive = true;
    const onColabEvt = (ev) => {
      if (!alive) return;
      const cfg = getColabApiConfig();
      if (cfg.url && !colabUrlInput) setColabUrlInput(cfg.url);
      setColabHealth(ev?.detail?.health || cfg.cachedHealth || null);
    };
    window.addEventListener("vector-colab-status", onColabEvt);
    if (getColabApiConfig().url) {
      probeColabServer({ timeoutMs: 2800 }).then((h) => {
        if (alive && h?.ok) setColabHealth(h);
      });
    }
    fetchLiveLimits().then((d) => {
      if (alive && d?.ok) setLimitsData(d);
    });
    (async () => {
      try {
        const [wRes, fxRes, btcRes] = await Promise.allSettled([
          fetch("https://api.open-meteo.com/v1/forecast?latitude=41.0082&longitude=28.9784&current=temperature_2m").then((r) => r.json()),
          fetch("https://open.er-api.com/v6/latest/USD").then((r) => r.json()),
          fetch("https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT").then((r) => r.json()),
        ]);
        if (!alive) return;
        setLiveStrip({
          temp: wRes.status === "fulfilled" ? Math.round(Number(wRes.value?.current?.temperature_2m)) : null,
          usd: fxRes.status === "fulfilled" && fxRes.value?.rates?.TRY ? Number(fxRes.value.rates.TRY).toFixed(2) : null,
          btc: btcRes.status === "fulfilled" && btcRes.value?.price ? Math.round(Number(btcRes.value.price)) : null,
        });
      } catch {}
    })();
    return () => {
      alive = false;
    };
  }, []);

  const getGemKey = () => {
    const w = getWakeConfig();
    return (
      w.gemini_api_key ||
      (isNativeAndroid() && typeof window.AndroidJarvis?.getGeminiKey === "function"
        ? window.AndroidJarvis.getGeminiKey()
        : "")
    );
  };

  const saveNotes = (next) => {
    setNotes(next);
    try { localStorage.setItem(NOTES_KEY, JSON.stringify(next)); } catch {}
  };

  const saveExpenses = (next) => {
    setExpenses(next);
    try { localStorage.setItem(EXPENSES_KEY, JSON.stringify(next)); } catch {}
  };

  // #3 Mobile Standalone Camera Vision Solver (Works even when PC is OFF!)
  const handleCameraSolve = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const key = getGemKey();
    if (!key) return onNotify?.("Nöral Çekirdek anahtarı gerekli");
    setVisionBusy(true);
    setVisionResult("Fotoğraf analiz ediliyor...");
    try {
      const b64 = await new Promise((resolve, reject) => {
        const fr = new FileReader();
        fr.onload = () => resolve(String(fr.result || "").split(",")[1] || "");
        fr.onerror = reject;
        fr.readAsDataURL(file);
      });
      for (const m of ["gemini-3.1-flash-lite", "gemini-3-flash-preview", "gemini-flash-latest"]) {
        try {
          const r = await fetch(
            `https://generativelanguage.googleapis.com/v1beta/models/${m}:generateContent?key=${encodeURIComponent(key)}`,
            {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                contents: [
                  {
                    role: "user",
                    parts: [
                      { text: "Bu fotoğraftaki nesneyi, soruyu, kodu veya metni net, zeki ve akıcı Türkçe ile analiz et / çöz (kısa ve doğrudan)." },
                      { inlineData: { mimeType: file.type || "image/jpeg", data: b64 } },
                    ],
                  },
                ],
                generationConfig: { maxOutputTokens: 360 },
              }),
            }
          );
          if (r.ok) {
            const d = await r.json();
            const txt = d.candidates?.[0]?.content?.parts?.map((p) => p.text || "").join("").trim();
            if (txt) {
              setVisionResult(txt);
              speakBrowserLocal(txt);
              break;
            }
          }
        } catch {}
      }
    } catch {
      setVisionResult("Görüntü işlenemedi.");
    }
    setVisionBusy(false);
    e.target.value = "";
  };

  // #21 Standalone Instant Translator
  const handleTranslate = async (e) => {
    e.preventDefault();
    if (!trInput.trim()) return;
    const key = getGemKey();
    if (!key) return onNotify?.("Nöral Çekirdek anahtarı yok");
    setTrOut("Çevriliyor...");
    const prompt = `Aşağıdaki metin Türkçeyse doğal İngilizceye, başka dildeyse doğal Türkçeye çevir. Sadece çeviriyi ver:\n${trInput.trim()}`;
    for (const m of ["gemini-3.1-flash-lite", "gemini-3-flash-preview", "gemini-flash-latest"]) {
      try {
        const r = await fetch(
          `https://generativelanguage.googleapis.com/v1beta/models/${m}:generateContent?key=${encodeURIComponent(key)}`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ contents: [{ role: "user", parts: [{ text: prompt }] }], generationConfig: { maxOutputTokens: 220 } }),
          }
        );
        if (r.ok) {
          const d = await r.json();
          const txt = d.candidates?.[0]?.content?.parts?.[0]?.text?.trim();
          if (txt) {
            setTrOut(txt);
            executeClientAction({ type: "clipboard", text: txt });
            onNotify?.("Çevrildi & panoya kopyalandı");
            return;
          }
        }
      } catch {}
    }
    setTrOut("Çeviri alınamadı.");
  };

  const handleHoloRoute = async (e) => {
    e.preventDefault();
    if (!routeDest.trim() || routeBusy) return;
    setRouteBusy(true);
    const res = await fetchStandaloneHoloRoute(routeDest.trim(), "Istanbul");
    setRouteBusy(false);
    if (res?.ok) {
      onOpenHoloRoute?.(res);
      setRouteDest("");
    } else {
      onNotify?.("Konum bulunamadı");
    }
  };

  const handleDispatchMsg = (mode) => {
    if (!contact.trim()) return onNotify?.("Kişi adı veya numara yaz");
    if (mode === "call") {
      executeClientAction({ type: "call", contact: contact.trim() });
      return onNotify?.(`${contact.trim()} aranıyor...`);
    }
    if (!msgText.trim()) return onNotify?.("Mesaj metni yaz");
    const ok = executeClientAction({ type: mode, contact: contact.trim(), message: msgText.trim() });
    if (mode === "sms") {
      onNotify?.(ok ? `${contact.trim()} -> Sessiz SMS gönderildi!` : "Rehberde bulunamadı veya SMS izni yok");
    } else {
      onNotify?.(`${contact.trim()} -> Oto-WhatsApp tetiklendi!`);
    }
    setMsgText("");
  };

  const handleAddExpense = (e) => {
    e.preventDefault();
    const val = Number(expAmt);
    if (!val || val <= 0) return;
    const item = { id: Date.now(), amount: val, note: expNote.trim() || "Genel", date: new Date().toLocaleDateString("tr-TR") };
    saveExpenses([item, ...expenses].slice(0, 100));
    apiFetch("/api/expenses", { method: "POST", body: JSON.stringify({ action: "add", amount: val, note: item.note }) }).catch(() => {});
    setExpAmt("");
    setExpNote("");
    onNotify?.(`${val} TL harcama kaydedildi`);
  };

  const totalExpenses = expenses.reduce((acc, x) => acc + Number(x.amount || 0), 0);

  const handleAddNote = (e) => {
    e.preventDefault();
    if (!noteInput.trim()) return;
    const next = [{ id: Date.now(), text: noteInput.trim(), ts: new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" }) }, ...notes].slice(0, 30);
    saveNotes(next);
    setNoteInput("");
    onNotify?.("Not kaydedildi");
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 9 }}>
      {/* #16 Fullscreen Hands-Free Driving Cockpit Overlay */}
      {cockpitOpen && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 98,
            background: "#02060e",
            padding: 16,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            gap: 12,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span className="mono" style={{ fontSize: 14, fontWeight: 800, color: "var(--cyan)", letterSpacing: "0.2em" }}>
              V.E.C.T.O.R. // SÜRÜŞ KOKPİTİ
            </span>
            <button className="hud-btn danger" style={{ padding: "8px 12px" }} onClick={() => setCockpitOpen(false)}>
              <X size={16} /> Çık
            </button>
          </div>
          <div className="mono" style={{ textAlign: "center", fontSize: 44, fontWeight: 800, color: "#fff" }}>
            {new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" })}
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, flex: 1 }}>
            <button
              className="hud-btn active"
              style={{ fontSize: 15, flexDirection: "column", gap: 8 }}
              onClick={() => window.AndroidJarvis?.startNativeVoice?.()}
            >
              <Send size={28} /> SESLİ KOMUT
            </button>
            <button
              className="hud-btn emerald"
              style={{ fontSize: 15, flexDirection: "column", gap: 8 }}
              onClick={() => executeClientAction({ type: "navigation", destination: "Ev" })}
            >
              <Navigation size={28} /> EVE NAVİGASYON
            </button>
            <button
              className="hud-btn"
              style={{ fontSize: 15, flexDirection: "column", gap: 8 }}
              onClick={() => {
                window.AndroidJarvis?.setAutoReadNotifications?.(true);
                onNotify?.("Gelen mesajlar sesli okunuyor");
              }}
            >
              <Smartphone size={28} /> MESAJ OKU
            </button>
            <button
              className="hud-btn"
              style={{ fontSize: 15, flexDirection: "column", gap: 8 }}
              onClick={() => executeClientAction({ type: "open_phone_app", app_name: "spotify" })}
            >
              <Car size={28} /> SPOTIFY AÇ
            </button>
          </div>
        </div>
      )}

      {/* Segmented Control Sub-Tabs (Zero Clutter Navigation) */}
      <div
        className="apex-seg"
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
        }}
      >
        {[
          { id: "vaults", lbl: "⚡ Kasa & VIP" },
          { id: "phone", lbl: "📱 Telefon" },
          { id: "tools", lbl: "🗺️ Harita & Not" },
          { id: "pc", lbl: pcOnline ? "🖥️ PC Açık" : "🖥️ PC" },
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            className={`apex-seg-btn ${hubTab === t.id ? "active" : ""}`}
            style={{ padding: "7px 4px", fontSize: 10 }}
            onClick={() => setHubTab(t.id)}
          >
            {t.lbl}
          </button>
        ))}
      </div>

      {/* SUB-TAB 1: VAULTS, VIP & LIVE LIMITS */}
      {hubTab === "vaults" && (
        <>
          {/* 🟢 0 TL COLAB GPU API (Zero PC/Phone Load) */}
          <div
            className="hud-panel"
            style={{
              padding: 10,
              display: "flex",
              flexDirection: "column",
              gap: 7,
              borderColor: colabHealth?.ok ? "rgba(74,222,128,0.55)" : "rgba(74,222,128,0.22)",
              background: colabHealth?.ok ? "rgba(74,222,128,0.08)" : undefined,
            }}
          >
            <div className="hud-title" style={{ justifyContent: "space-between", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
              <span style={{ color: "#4ade80", display: "inline-flex", alignItems: "center", gap: 5 }}>
                <Cpu size={12} /> COLAB GPU API (0 TL)
              </span>
              <span
                className="mono"
                style={{
                  fontSize: 9.5,
                  padding: "2px 7px",
                  borderRadius: 999,
                  fontWeight: 700,
                  color: colabHealth?.ok ? "#4ade80" : "#94a3b8",
                  border: `1px solid ${colabHealth?.ok ? "rgba(74,222,128,0.5)" : "rgba(148,163,184,0.3)"}`,
                }}
              >
                {colabHealth?.ok ? `AKTİF · ${colabHealth.gpu || "GPU"}` : "BAĞLI DEĞİL"}
              </span>
            </div>
            {colabHealth?.ok && (
              <div className="mono" style={{ fontSize: 10, color: "#cbd5e1", wordBreak: "break-word" }}>
                Model: {colabHealth.model || "VECTOR-APEX"} · {colabHealth.vram_gb || "?"} GB VRAM
                {colabHealth.blender ? " · Blender 4.x Hazır" : ""}
              </div>
            )}
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!colabUrlInput.trim() || colabBusy) return;
                setColabBusy(true);
                const saved = setColabApiConfig({ url: colabUrlInput.trim() });
                const h = await probeColabServer({ url: saved.url, timeoutMs: 4500, force: true });
                setColabBusy(false);
                if (h?.ok) {
                  setColabHealth(h);
                  syncCloudStatePush({ colab_api_url: saved.url }).catch(() => {});
                  onNotify?.(`Colab GPU bağlandı (${h.gpu || "GPU"})`);
                } else {
                  setColabHealth(null);
                  onNotify?.(h?.error || "Colab sunucusu yanıt vermedi");
                }
              }}
              style={{ display: "flex", gap: 5, flexWrap: "nowrap" }}
            >
              <input
                type="url"
                className="hud-input mono"
                placeholder="https://....trycloudflare.com"
                value={colabUrlInput}
                onChange={(e) => setColabUrlInput(e.target.value)}
                style={{ flex: 1, minWidth: 0, fontSize: 11 }}
              />
              <button
                type="submit"
                className="hud-btn active"
                style={{ padding: "6px 10px", fontSize: 11, color: "#4ade80", borderColor: "rgba(74,222,128,0.5)", flexShrink: 0 }}
                disabled={colabBusy}
              >
                {colabBusy ? "..." : "Bağlan"}
              </button>
              {colabUrlInput && (
                <button
                  type="button"
                  className="hud-btn danger"
                  style={{ padding: "6px 8px", fontSize: 11, flexShrink: 0 }}
                  onClick={() => {
                    clearColabApiConfig();
                    setColabUrlInput("");
                    setColabHealth(null);
                    syncCloudStatePush({ colab_api_url: "" }).catch(() => {});
                    onNotify?.("Colab URL temizlendi");
                  }}
                >
                  <Trash2 size={12} />
                </button>
              )}
            </form>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
              <span className="mono" style={{ fontSize: 9.5, color: "#94a3b8" }}>
                PC ve telefon CPU/RAM yükü %0 · QR ile otomatik bağlanır
              </span>
              <a
                href={COLAB_SERVER_NOTEBOOK_URL}
                target="_blank"
                rel="noreferrer"
                className="hud-btn"
                style={{ padding: "4px 8px", fontSize: 10, textDecoration: "none", display: "inline-flex", alignItems: "center", gap: 4 }}
              >
                <ExternalLink size={10} /> Colab Sunucu Aç
              </a>
            </div>
          </div>

          {/* 👑 VIP Cihaz Kilidi (Sadece Yetkili Tel & PC) */}
          <div
            className="hud-panel"
            style={{
              padding: 10,
              display: "flex",
              flexDirection: "column",
              gap: 7,
              borderColor: vipOn ? "rgba(255,209,102,0.55)" : "rgba(255,209,102,0.22)",
              background: vipOn ? "rgba(255,209,102,0.08)" : undefined,
            }}
          >
            <div className="hud-title" style={{ justifyContent: "space-between", alignItems: "center" }}>
              <span style={{ color: "#ffd166" }}>👑 VIP CİHAZ KİLİDİ</span>
              <span
                className="mono"
                style={{
                  fontSize: 9.5,
                  padding: "2px 7px",
                  borderRadius: 999,
                  fontWeight: 700,
                  color: vipOn ? "#ffd166" : "#94a3b8",
                  border: `1px solid ${vipOn ? "rgba(255,209,102,0.5)" : "rgba(148,163,184,0.3)"}`,
                }}
              >
                {vipOn ? "VIP AKTİF (Sınırsız)" : "MİSAFİR (Ücretsiz)"}
              </span>
            </div>
            {!vipOn ? (
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!vipInput.trim() || vipBusy) return;
                  setVipBusy(true);
                  const res = await verifyAndActivateVip(vipInput);
                  setVipBusy(false);
                  if (res.ok) {
                    setVipOn(true);
                    setVipInput("");
                    loadLimits();
                  }
                  onNotify?.(res.message);
                }}
                style={{ display: "flex", gap: 6 }}
              >
                <input
                  type="password"
                  className="hud-input mono"
                  placeholder="VIP Şifresini Gir"
                  value={vipInput}
                  onChange={(e) => setVipInput(e.target.value)}
                  style={{ flex: 1, minWidth: 0, fontSize: 11.5 }}
                />
                <button type="submit" className="hud-btn active" style={{ padding: "6px 12px", fontSize: 11, color: "#ffd166", borderColor: "rgba(255,209,102,0.5)" }} disabled={vipBusy}>
                  {vipBusy ? "..." : "Aktif Et"}
                </button>
              </form>
            ) : (
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
                <span className="mono" style={{ fontSize: 10.5, color: "#e2e8f0" }}>
                  Opus 5.5 · Sonnet 5.5 · 1T · 550B · Tavily · Squad açık
                </span>
                <button
                  type="button"
                  className="hud-btn danger"
                  style={{ padding: "4px 9px", fontSize: 10.5, flexShrink: 0 }}
                  onClick={() => {
                    setVipKey("");
                    setVipOn(false);
                    loadLimits();
                    onNotify?.("VIP kilidi kapatıldı");
                  }}
                >
                  VIP Kapat
                </button>
              </div>
            )}
          </div>

          {/* 📊 Canlı Limit & Kasa Durumu */}
          <div className="hud-panel" style={{ padding: 10, display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span className="hud-title">📊 CANLI LİMİT &amp; KASA DURUMU</span>
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                {limitsData?.total_key_slots != null && (
                  <span className="hud-badge ok" style={{ fontSize: 9.5, padding: "2px 7px" }}>
                    {limitsData.total_key_slots} Slot
                  </span>
                )}
                <button type="button" className="hud-btn" style={{ padding: "3px 8px", fontSize: 10 }} onClick={loadLimits} disabled={limitsBusy}>
                  {limitsBusy ? "..." : "Yenile"}
                </button>
              </div>
            </div>
            {limitsData ? (
              <>
                <div style={{ fontSize: 10.5, color: "#cbd5e1", lineHeight: 1.45 }}>
                  <div><strong style={{ color: "var(--cyan)" }}>Hız:</strong> {vipOn ? limitsData.vip_rate_limit : limitsData.guest_rate_limit}</div>
                  <div style={{ marginTop: 2 }}><strong style={{ color: "#10ffb0" }}>Kod Sırası:</strong> <span className="mono" style={{ fontSize: 9.5 }}>{limitsData.coding_stack}</span></div>
                  {Array.isArray(limitsData.cooling_vaults) && limitsData.cooling_vaults.length > 0 && (
                    <div style={{ marginTop: 2, color: "#fbbf24" }}>Beklemedeki kasalar: {limitsData.cooling_vaults.join(", ")}</div>
                  )}
                </div>
                <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                  {(limitsData.vaults || []).map((v) => (
                    <div
                      key={v.id}
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        padding: "6px 9px",
                        borderRadius: 10,
                        background: "rgba(8, 15, 29, 0.78)",
                        border: "1px solid rgba(148, 163, 184, 0.12)",
                        fontSize: 10.5,
                        gap: 6,
                      }}
                    >
                      <span style={{ color: "#e2e8f0", fontWeight: 600, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                        {v.name} <span className="mono" style={{ color: "var(--cyan)", fontSize: 9.5 }}>({v.keys}x)</span>
                      </span>
                      <span
                        className="mono"
                        style={{
                          fontSize: 9.5,
                          flexShrink: 0,
                          color: v.tier === "vip" ? "#ffd166" : v.tier === "standby" ? "#f59e0b" : "#34d399",
                        }}
                      >
                        {v.limit}
                      </span>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <div style={{ fontSize: 11, color: "#64748b" }}>Limit verisi çekiliyor...</div>
            )}
            <button
              type="button"
              className="hud-btn emerald"
              style={{ padding: "8px 10px", fontSize: 11.5, borderRadius: 10 }}
              onClick={() => onOpenStudio?.()}
            >
              ⚡ Site &amp; Kod Stüdyosunu Aç
            </button>
          </div>

          {/* Live Standalone Telemetry Strip */}
          <div className="hud-panel" style={{ padding: "8px 10px", display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6, flexWrap: "wrap" }}>
            <span className="mono" style={{ fontSize: 11, color: "var(--cyan)", display: "flex", alignItems: "center", gap: 4 }}>
              <CloudSun size={13} /> İST {liveStrip.temp != null ? `${liveStrip.temp}°C` : "--"}
            </span>
            <span className="mono" style={{ fontSize: 11, color: "#00f5a0", display: "flex", alignItems: "center", gap: 4 }}>
              <TrendingUp size={13} /> USD {liveStrip.usd ? `${liveStrip.usd}₺` : "--"}
            </span>
            <span className="mono" style={{ fontSize: 11, color: "#ffb020" }}>
              BTC {liveStrip.btc ? `$${liveStrip.btc.toLocaleString("tr-TR")}` : "--"}
            </span>
          </div>
        </>
      )}

      {/* SUB-TAB 2: PHONE POWERS & DISPATCH */}
      {hubTab === "phone" && (
        <>

      {/* OMEGA + SINGULARITY Sovereign Android Controls */}
      <div className="hud-panel" style={{ padding: 10, display: "flex", flexDirection: "column", gap: 7 }}>
        <div className="hud-title">SINGULARITY SÜPER YETKİLER</div>
        <input ref={camInputRef} type="file" accept="image/*" capture="environment" style={{ display: "none" }} onChange={handleCameraSolve} />
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
          <button type="button" className="hud-btn active" style={{ padding: "7px 6px", fontSize: 10.5 }} onClick={() => camInputRef.current?.click()} disabled={visionBusy}>
            <Camera size={12} /> {visionBusy ? "Çözüyor..." : "Kamera AI Çöz"}
          </button>
          <button type="button" className="hud-btn emerald" style={{ padding: "7px 6px", fontSize: 10.5 }} onClick={() => setCockpitOpen(true)}>
            <Car size={12} /> Sürüş Kokpiti
          </button>
          {isNativeAndroid() && (
            <>
              <button
                type="button"
                className={`hud-btn ${orbOn ? "active" : ""}`}
                style={{ padding: "7px 6px", fontSize: 10.5 }}
                onClick={() => {
                  const next = !orbOn;
                  const ok = window.AndroidJarvis?.toggleFloatingOrb?.(next);
                  if (ok) {
                    setOrbOn(next);
                    onNotify?.(next ? "Yüzen Hologram Küre aktif!" : "Yüzen Küre kapatıldı");
                  } else {
                    onNotify?.("Üstte gösterme iznini aç!");
                  }
                }}
              >
                {orbOn ? "Küre: AÇIK" : "Yüzen Küre"}
              </button>
              <button
                type="button"
                className={`hud-btn ${wakeOn ? "emerald" : ""}`}
                style={{ padding: "7px 6px", fontSize: 10.5 }}
                onClick={() => {
                  const next = !wakeOn;
                  setWakeOn(next);
                  window.AndroidJarvis?.setWakeWordEnabled?.(next);
                  onNotify?.(next ? "'Hey Vector / Void' dinleniyor!" : "Wake-Word kapalı");
                }}
              >
                {wakeOn ? "Hey Vector: AÇIK" : "Hey Vector"}
              </button>
              <button
                type="button"
                className={`hud-btn ${readNotifOn ? "active" : ""}`}
                style={{ padding: "7px 6px", fontSize: 10.5 }}
                onClick={() => {
                  if (!window.AndroidJarvis?.isNotificationAccessEnabled?.()) {
                    window.AndroidJarvis?.openNotificationSettings?.();
                    onNotify?.("Bildirim Erişimi'nden V.E.C.T.O.R.'ü aç!");
                    return;
                  }
                  const next = !readNotifOn;
                  setReadNotifOn(next);
                  window.AndroidJarvis?.setAutoReadNotifications?.(next);
                  onNotify?.(next ? "Gelen mesajlar sesli okunacak!" : "Sesli bildirim kapalı");
                }}
              >
                {readNotifOn ? "Bildirim Oku: AÇIK" : "Bildirim & 0-Yanıt"}
              </button>
            </>
          )}
          <button
            type="button"
            className="hud-btn"
            style={{ padding: "7px 6px", fontSize: 10.5 }}
            onClick={() => {
              executeClientAction({ type: "ringer_mode", mode: "silent" });
              executeClientAction({ type: "phone_alarm", hour: 8, minute: 0, label: "V.E.C.T.O.R. Sabah" });
              onNotify?.("İyi geceler: Telefon sessiz + 08:00 alarm kuruldu!");
            }}
          >
            <Moon size={12} /> İyi Geceler
          </button>
        </div>
        {visionResult && (
          <div style={{ fontSize: 11.5, color: "#e2e8f0", background: "rgba(0,229,255,0.08)", border: "1px solid var(--border-hud)", borderRadius: 7, padding: 8 }}>
            {visionResult}
          </div>
        )}
      </div>

      </>
      )}

      {/* SUB-TAB 3: MAP, TRANSLATE, EXPENSES & NOTES */}
      {hubTab === "tools" && (
      <>
      {/* Standalone Hologram Route Launcher */}
      <form onSubmit={handleHoloRoute} className="hud-panel" style={{ padding: 10, display: "flex", flexDirection: "column", gap: 7 }}>
        <div className="hud-title">
          <Navigation size={13} /> HOLOGRAM ROTA & TRAFİK (PC BAĞIMSIZ)
        </div>
        <div style={{ display: "flex", gap: 6 }}>
          <input className="hud-input" style={{ flex: 1, fontSize: 12, padding: "7px 10px" }} placeholder="Hedef yaz (ör. Kadıköy)..." value={routeDest} onChange={(e) => setRouteDest(e.target.value)} />
          <button type="submit" className="hud-btn active" style={{ padding: "7px 11px", fontSize: 11 }} disabled={routeBusy}>
            {routeBusy ? "..." : "Hologram"}
          </button>
        </div>
      </form>

      {/* #7 AirDrop Clipboard Beam + #21 Instant Translator */}
      <div className="hud-panel" style={{ padding: 10, display: "flex", flexDirection: "column", gap: 7 }}>
        <div className="hud-title">
          <Share2 size={13} /> PC ↔ TELEFON AIRDROP & ÇEVİRMEN
        </div>
        <div style={{ display: "flex", gap: 6 }}>
          <input className="hud-input" style={{ flex: 1, fontSize: 12, padding: "6px 9px" }} placeholder="PC'ye ışınlanacak metin/link..." value={airdropText} onChange={(e) => setAirdropText(e.target.value)} />
          <button
            type="button"
            className="hud-btn active"
            style={{ padding: "6px 9px", fontSize: 10.5 }}
            onClick={async () => {
              if (!airdropText.trim()) return;
              try {
                await apiFetch("/api/airdrop/push", { method: "POST", body: JSON.stringify({ text: airdropText.trim() }) });
                setAirdropText("");
                onNotify?.("PC panosuna ışınlandı!");
              } catch {
                onNotify?.("PC çevrimdışı");
              }
            }}
          >
            Işınla
          </button>
        </div>
        <form onSubmit={handleTranslate} style={{ display: "flex", gap: 6 }}>
          <input className="hud-input" style={{ flex: 1, fontSize: 12, padding: "6px 9px" }} placeholder="TR ↔ EN anlık çeviri..." value={trInput} onChange={(e) => setTrInput(e.target.value)} />
          <button type="submit" className="hud-btn" style={{ padding: "6px 9px", fontSize: 10.5 }}>
            <Languages size={12} /> Çevir
          </button>
        </form>
        {trOut && <div style={{ fontSize: 11.5, color: "#7dd3fc" }}>{trOut}</div>}
      </div>

      {/* Silent SMS / Auto-WhatsApp / Call Dispatch */}
      <div className="hud-panel" style={{ padding: 10, display: "flex", flexDirection: "column", gap: 7 }}>
        <div className="hud-title">
          <Send size={13} /> SESSİZ MESAJ & OTO-WHATSAPP
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1.35fr", gap: 6 }}>
          <input className="hud-input" style={{ fontSize: 12, padding: "7px 9px" }} placeholder="Kişi / No" value={contact} onChange={(e) => setContact(e.target.value)} />
          <input className="hud-input" style={{ fontSize: 12, padding: "7px 9px" }} placeholder="Mesajın..." value={msgText} onChange={(e) => setMsgText(e.target.value)} />
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 0.7fr", gap: 6 }}>
          <button type="button" className="hud-btn active" style={{ padding: "7px 6px", fontSize: 10.5 }} onClick={() => handleDispatchMsg("sms")}>Sessiz SMS</button>
          <button type="button" className="hud-btn emerald" style={{ padding: "7px 6px", fontSize: 10.5 }} onClick={() => handleDispatchMsg("whatsapp")}>Oto-WA</button>
          <button type="button" className="hud-btn" style={{ padding: "7px 6px", fontSize: 10.5 }} onClick={() => handleDispatchMsg("call")}><Phone size={12} /> Ara</button>
        </div>
      </div>

      {/* #22 Personal Expense Tracker */}
      <div className="hud-panel" style={{ padding: 10, display: "flex", flexDirection: "column", gap: 7 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div className="hud-title"><Wallet size={13} /> HARCAMA TAKİP</div>
          <span className="mono" style={{ fontSize: 11.5, color: "#00f5a0", fontWeight: 700 }}>{totalExpenses.toLocaleString("tr-TR")} ₺</span>
        </div>
        <form onSubmit={handleAddExpense} style={{ display: "grid", gridTemplateColumns: "0.75fr 1.2fr auto", gap: 6 }}>
          <input className="hud-input" type="number" style={{ fontSize: 12, padding: "6px 8px" }} placeholder="Tutar ₺" value={expAmt} onChange={(e) => setExpAmt(e.target.value)} />
          <input className="hud-input" style={{ fontSize: 12, padding: "6px 8px" }} placeholder="Açıklama (Kahve...)" value={expNote} onChange={(e) => setExpNote(e.target.value)} />
          <button type="submit" className="hud-btn active" style={{ padding: "6px 9px", fontSize: 11 }}>+</button>
        </form>
      </div>

      {/* Silent Timers & Notes */}
      {isNativeAndroid() && (
        <div className="hud-panel" style={{ padding: 10, display: "flex", flexDirection: "column", gap: 7 }}>
          <div className="hud-title"><Timer size={13} /> HIZLI SAYAÇ & UYGULAMALAR</div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 5 }}>
            {[{ lbl: "5 dk", sec: 300 }, { lbl: "15 dk", sec: 900 }, { lbl: "30 dk", sec: 1800 }, { lbl: "Şifre", pwd: true }].map((t) => (
              <button
                key={t.lbl}
                type="button"
                className="hud-btn"
                style={{ padding: "6px 4px", fontSize: 10 }}
                onClick={() => {
                  if (t.pwd) {
                    const chars = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@#$%&*_-";
                    const arr = new Uint32Array(18);
                    window.crypto?.getRandomValues?.(arr);
                    const pwd = Array.from(arr, (v) => chars[v % chars.length]).join("");
                    executeClientAction({ type: "clipboard", text: pwd });
                    onNotify?.(`Şifre kopyalandı: ${pwd.slice(0, 8)}...`);
                  } else {
                    executeClientAction({ type: "phone_timer", seconds: t.sec, label: "V.E.C.T.O.R." });
                    onNotify?.(`${t.lbl} sayaç kuruldu`);
                  }
                }}
              >
                {t.lbl}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="hud-panel" style={{ padding: 10, display: "flex", flexDirection: "column", gap: 7 }}>
        <div className="hud-title"><StickyNote size={13} /> HIZLI NOTLAR ({notes.length})</div>
        <form onSubmit={handleAddNote} style={{ display: "flex", gap: 6 }}>
          <input className="hud-input" style={{ flex: 1, fontSize: 12, padding: "6px 9px" }} placeholder="Not ekle..." value={noteInput} onChange={(e) => setNoteInput(e.target.value)} />
          <button type="submit" className="hud-btn active" style={{ padding: "6px 10px", fontSize: 11 }}>Ekle</button>
        </form>
        {notes.length > 0 && (
          <div className="scroll-thin" style={{ display: "flex", flexDirection: "column", gap: 5, maxHeight: 130, overflowY: "auto" }}>
            {notes.map((n) => (
              <div key={n.id} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6, padding: "6px 9px", borderRadius: 10, background: "rgba(255,255,255,0.035)", border: "1px solid rgba(148,163,184,0.1)", fontSize: 11.5 }}>
                <span style={{ flex: 1, overflow: "hidden", textOverflow: "ellipsis" }}>
                  <span className="mono" style={{ fontSize: 9.5, color: "var(--cyan)", marginRight: 6 }}>{n.ts}</span>
                  {n.text}
                </span>
                <button type="button" className="hud-btn" style={{ padding: 4 }} onClick={() => { executeClientAction({ type: "clipboard", text: n.text }); onNotify?.("Kopyalandı"); }}><Copy size={11} /></button>
                <button type="button" className="hud-btn danger" style={{ padding: 4 }} onClick={() => saveNotes(notes.filter((x) => x.id !== n.id))}><Trash2 size={11} /></button>
              </div>
            ))}
          </div>
        )}
      </div>
      </>
      )}

      {/* SUB-TAB 4: PC CONTROLS OR WAKE PC */}
      {hubTab === "pc" && (
        pcOnline && pcSection ? (
          pcSection
        ) : (
          <div className="hud-panel" style={{ padding: 18, display: "flex", flexDirection: "column", alignItems: "center", gap: 10, textAlign: "center" }}>
            <div className="mono" style={{ fontSize: 12.5, color: "var(--amber)", fontWeight: 700 }}>PC ŞU AN ÇEVRİMDIŞI</div>
            <div style={{ fontSize: 11, color: "#94a3b8" }}>Aynı Wi-Fi üzerinden tek tıkla Wake-on-LAN gönderebilir veya Stüdyo sekmesinde telefondan devam edebilirsin.</div>
            {onWakePc && (
              <button type="button" className="hud-btn emerald" style={{ padding: "9px 16px" }} onClick={onWakePc}>
                ⚡ PC&apos;yi Uyandır
              </button>
            )}
          </div>
        )
      )}
    </div>
  );
}
