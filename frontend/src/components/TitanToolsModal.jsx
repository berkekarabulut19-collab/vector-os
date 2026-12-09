// language: JavaScript, file: frontend/src/components/TitanToolsModal.jsx, target: React 18
// 100% Zero-API-Key Standalone Mobile Super-Suite HUD (Council, Translator, Price Alerts, Scribe, Budget, Security & Focus)
import React, { useEffect, useState } from "react";
import { X, Volume2, Trash2, Play, Square, ShieldAlert, Navigation, MapPin, Mic } from "lucide-react";
import { executeClientAction, speakBrowserLocal } from "../api.js";
import {
  BUILTIN_MACROS,
  addCustomMacro,
  addExpense,
  addHabit,
  addPriceAlert,
  addVoiceMemo,
  getCustomMacros,
  getEmergencyContact,
  getExpenses,
  getHabitStatusBrief,
  getHabits,
  getMonthlyExpenseSummary,
  getParkingDurationText,
  getPriceAlerts,
  getVoiceMemos,
  removeCustomMacro,
  removeExpense,
  removeHabit,
  removePriceAlert,
  removeVoiceMemo,
  runMacroById,
  runMobileTripleCouncil,
  setEmergencyContact,
  summarizeTranscriptZeroKey,
  summarizeVoiceMemosZeroKey,
  toggleHabitDoneToday,
  translateTextZeroKey,
  triggerRedAlertProtocol,
} from "../zeroKeyFeatures.js";

export default function TitanToolsModal({ open, initialTab = "council", chip = "jarvis", onClose }) {
  const [tab, setTab] = useState(initialTab);
  const accent = chip === "ultron" ? "#ff2a4a" : chip === "friday" ? "#ff9f1c" : "#00e5ff";

  // Council
  const [councilTopic, setCouncilTopic] = useState("");
  const [councilLines, setCouncilLines] = useState([]);
  const [councilBusy, setCouncilBusy] = useState(false);

  // Translator
  const [trInput, setTrInput] = useState("");
  const [trFrom, setTrFrom] = useState("tr");
  const [trTo, setTrTo] = useState("en");
  const [trOut, setTrOut] = useState("");

  // Price Alerts
  const [alerts, setAlerts] = useState(() => getPriceAlerts());
  const [alAsset, setAlAsset] = useState("USD");
  const [alTarget, setAlTarget] = useState("");
  const [alDir, setAlDir] = useState("above");

  // Scribe
  const [scribeText, setScribeText] = useState("");
  const [scribeSummary, setScribeSummary] = useState("");
  const [scribeBusy, setScribeBusy] = useState(false);

  // Budget
  const [expenses, setExpenses] = useState(() => getExpenses());
  const [expAmt, setExpAmt] = useState("");
  const [expCat, setExpCat] = useState("Market");

  // Security & Focus & Park & Habits
  const [emergContact, setEmergContactState] = useState(() => getEmergencyContact());
  const [secMsg, setSecMsg] = useState("");
  const [focusSec, setFocusSec] = useState(0);
  const [focusRunning, setFocusRunning] = useState(false);
  const [parkElapsed, setParkElapsed] = useState(() => getParkingDurationText());
  const [habits, setHabits] = useState(() => getHabits());
  const [habitInput, setHabitInput] = useState("");
  const [customMacros, setCustomMacros] = useState(() => getCustomMacros());
  const [macroName, setMacroName] = useState("");
  const [macroCmd, setMacroCmd] = useState("");
  const [macroStatus, setMacroStatus] = useState("");
  const [voiceMemos, setVoiceMemos] = useState(() => getVoiceMemos());
  const [memoInput, setMemoInput] = useState("");
  const [memoSummary, setMemoSummary] = useState("");
  const [memoBusy, setMemoBusy] = useState(false);

  useEffect(() => {
    if (open && initialTab) setTab(initialTab);
    if (open) setParkElapsed(getParkingDurationText());
  }, [open, initialTab]);

  useEffect(() => {
    if (!focusRunning || focusSec <= 0) return;
    const t = setInterval(() => {
      setFocusSec((s) => {
        if (s <= 1) {
          setFocusRunning(false);
          executeClientAction({ type: "ringer_mode", mode: "normal" });
          speakBrowserLocal("Odak süren tamamlandı kral, tebrikler! Telefon tekrar sesli moda alındı.", null, null, chip);
          return 0;
        }
        return s - 1;
      });
    }, 1000);
    return () => clearInterval(t);
  }, [focusRunning, focusSec, chip]);

  if (!open) return null;

  const startFocus = (mins) => {
    executeClientAction({ type: "ringer_mode", mode: "silent" });
    setFocusSec(mins * 60);
    setFocusRunning(true);
    setSecMsg(`${mins} dk odak başladı — telefon sessize alındı.`);
  };

  const startVoiceCapture = (langCode, onSpoken) => {
    if (window.AndroidJarvis?.startNativeVoice) {
      window.__onNativeVoiceResult = (txt) => {
        if (txt) onSpoken(txt);
      };
      window.AndroidJarvis.startNativeVoice();
      return;
    }
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return;
    const rec = new SR();
    rec.lang = langCode === "en" ? "en-US" : langCode === "de" ? "de-DE" : langCode === "ru" ? "ru-RU" : langCode === "ar" ? "ar-SA" : "tr-TR";
    rec.interimResults = false;
    rec.onresult = (ev) => {
      const t = ev.results?.[0]?.[0]?.transcript || "";
      if (t) onSpoken(t);
    };
    try { rec.start(); } catch {}
  };

  const budgetSum = getMonthlyExpenseSummary();

  return (
    <div
      onClick={(e) => { if (e.target === e.currentTarget) onClose?.(); }}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 94,
        background: "rgba(2, 6, 12, 0.84)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 10,
      }}
    >
      <div
        style={{
          width: "min(680px, 97vw)",
          maxHeight: "90vh",
          display: "flex",
          flexDirection: "column",
          borderRadius: 16,
          overflow: "hidden",
          background: "linear-gradient(160deg, rgba(4, 15, 24, 0.98), rgba(2, 7, 13, 0.99))",
          border: `1.5px solid ${accent}`,
        }}
      >
        {/* Header */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "10px 14px", borderBottom: `1px solid ${accent}44` }}>
          <span className="mono" style={{ fontSize: 12, fontWeight: 800, color: accent, letterSpacing: "0.14em" }}>
            V.E.C.T.O.R. // 0-KEY SÜPER ARAÇLAR
          </span>
          <button className="hud-btn" style={{ padding: "5px 8px" }} onClick={onClose}><X size={14} /></button>
        </div>

        {/* Tabs */}
        <div style={{ display: "flex", gap: 5, padding: "8px 10px", overflowX: "auto", borderBottom: "1px solid var(--border-hud)", flexShrink: 0 }}>
          {[
            { id: "council", lbl: "⚡ Konsey" },
            { id: "macros", lbl: "🚀 Makro" },
            { id: "memos", lbl: "🎙️ Ses Not" },
            { id: "translate", lbl: "🎧 Tercüman" },
            { id: "alerts", lbl: "📈 Alarm" },
            { id: "scribe", lbl: "📝 Özet" },
            { id: "budget", lbl: "🧾 Bütçe" },
            { id: "habits", lbl: "🔥 Disiplin" },
            { id: "security", lbl: "🛡️ Güvenlik/Odak" },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              className={`hud-btn ${tab === t.id ? "active" : ""}`}
              style={{ padding: "5px 10px", fontSize: 10.5, borderRadius: 999, whiteSpace: "nowrap", flexShrink: 0 }}
              onClick={() => setTab(t.id)}
            >
              {t.lbl}
            </button>
          ))}
        </div>

        {/* Body */}
        <div style={{ flex: 1, overflowY: "auto", padding: 12, display: "flex", flexDirection: "column", gap: 10 }}>
          {tab === "council" && (
            <>
              <div style={{ fontSize: 12, color: "#94a3b8" }}>
                V.E.C.T.O.R. + N.O.V.A. + V.O.I.D. konuyu 3 farklı bakış ve 3 farklı sesle tartışır (0 API Key).
              </div>
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!councilTopic.trim() || councilBusy) return;
                  setCouncilBusy(true);
                  setCouncilLines([]);
                  await runMobileTripleCouncil(councilTopic.trim(), (line) => setCouncilLines((p) => [...p, line]));
                  setCouncilBusy(false);
                }}
                style={{ display: "flex", gap: 6 }}
              >
                <input className="hud-input" style={{ flex: 1 }} placeholder="Konu yaz (ör. Kendi işimi kurmalı mıyım?)" value={councilTopic} onChange={(e) => setCouncilTopic(e.target.value)} />
                <button type="submit" className="hud-btn active" disabled={councilBusy}>{councilBusy ? "..." : "Topla"}</button>
              </form>
              {councilLines.map((l, i) => (
                <div key={i} className="hud-panel" style={{ padding: 10 }}>
                  <div className="mono" style={{ fontSize: 10.5, fontWeight: 800, color: l.chip === "ultron" ? "#ff3b5c" : l.chip === "friday" ? "#ff9f1c" : "#00e5ff" }}>
                    {l.label}
                  </div>
                  <div style={{ fontSize: 12.5, marginTop: 4, lineHeight: 1.45 }}>{l.text}</div>
                </div>
              ))}
            </>
          )}

          {tab === "translate" && (
            <>
              <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                <select className="hud-input" value={trFrom} onChange={(e) => setTrFrom(e.target.value)}>
                  <option value="tr">Türkçe</option><option value="en">İngilizce</option><option value="de">Almanca</option><option value="ru">Rusça</option><option value="ar">Arapça</option>
                </select>
                <button type="button" className="hud-btn" onClick={() => { const a = trFrom; setTrFrom(trTo); setTrTo(a); }}>⇄</button>
                <select className="hud-input" value={trTo} onChange={(e) => setTrTo(e.target.value)}>
                  <option value="en">İngilizce</option><option value="tr">Türkçe</option><option value="de">Almanca</option><option value="ru">Rusça</option><option value="ar">Arapça</option>
                </select>
              </div>
              <textarea className="hud-input" rows={3} placeholder="Çevrilecek cümleyi yaz veya konuş..." value={trInput} onChange={(e) => setTrInput(e.target.value)} />
              <div style={{ display: "flex", gap: 6 }}>
                <button
                  type="button"
                  className="hud-btn emerald"
                  onClick={() => startVoiceCapture(trFrom, async (spoken) => {
                    setTrInput(spoken);
                    const r = await translateTextZeroKey(spoken, trFrom, trTo);
                    setTrOut(r.translated);
                    if (r.ok) speakBrowserLocal(r.translated, null, null, chip);
                  })}
                >
                  <Mic size={14} /> Konuş & Çevir
                </button>
                <button
                  type="button"
                  className="hud-btn active"
                  style={{ flex: 1 }}
                  onClick={async () => {
                    const r = await translateTextZeroKey(trInput, trFrom, trTo);
                    setTrOut(r.translated);
                    if (r.ok) speakBrowserLocal(r.translated, null, null, chip);
                  }}
                >
                  <Volume2 size={14} /> Çevir ve Seslendir
                </button>
              </div>
              {trOut && <div className="hud-panel" style={{ padding: 12, fontSize: 14, color: "#fff" }}>{trOut}</div>}
            </>
          )}

          {tab === "alerts" && (
            <>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!alTarget) return;
                  setAlerts(addPriceAlert(alAsset, Number(alTarget), alDir));
                  setAlTarget("");
                }}
                style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr auto", gap: 6 }}
              >
                <select className="hud-input" value={alAsset} onChange={(e) => setAlAsset(e.target.value)}>
                  <option value="USD">Dolar (TL)</option><option value="EUR">Euro (TL)</option><option value="GOLD">Gram Altın</option><option value="BTC">BTC ($)</option><option value="ETH">ETH ($)</option>
                </select>
                <select className="hud-input" value={alDir} onChange={(e) => setAlDir(e.target.value)}>
                  <option value="above">Üstüne çıkınca</option><option value="below">Altına inince</option>
                </select>
                <input className="hud-input" type="number" step="any" placeholder="Hedef" value={alTarget} onChange={(e) => setAlTarget(e.target.value)} />
                <button type="submit" className="hud-btn emerald">Ekle</button>
              </form>
              {alerts.map((a) => (
                <div key={a.id} className="hud-panel" style={{ padding: "8px 10px", display: "flex", alignItems: "center", justifyContent: "space-between", fontSize: 12 }}>
                  <span>{a.asset} {a.direction === "below" ? "≤" : "≥"} <strong>{a.target}</strong> {a.triggered ? "✅ Çaldı" : "⏳ İzleniyor"}</span>
                  <button className="hud-btn danger" style={{ padding: "4px 6px" }} onClick={() => setAlerts(removePriceAlert(a.id))}><Trash2 size={12} /></button>
                </div>
              ))}
            </>
          )}

          {tab === "scribe" && (
            <>
              <div style={{ fontSize: 12, color: "#94a3b8" }}>Ders, toplantı veya uzun not metnini yapıştır — 0 API Key ile madde madde özetlesin ve hafızaya kaydetsin.</div>
              <textarea className="hud-input" rows={4} placeholder="Toplantı / ders notlarını buraya yapıştır veya mikrofonla dikte et..." value={scribeText} onChange={(e) => setScribeText(e.target.value)} />
              <div style={{ display: "flex", gap: 6 }}>
                <button
                  type="button"
                  className="hud-btn emerald"
                  onClick={() => startVoiceCapture("tr", (spoken) => setScribeText((p) => (p ? `${p} ${spoken}` : spoken)))}
                >
                  <Mic size={14} /> Dinle
                </button>
                <button
                  type="button"
                  className="hud-btn active"
                  style={{ flex: 1 }}
                  disabled={scribeBusy}
                  onClick={async () => {
                    setScribeBusy(true);
                    const sum = await summarizeTranscriptZeroKey(scribeText, chip);
                    setScribeSummary(sum);
                    setScribeBusy(false);
                  }}
                >
                  {scribeBusy ? "Özetleniyor..." : "Özetle & Hafızaya Kaydet"}
                </button>
              </div>
              {scribeSummary && <div className="hud-panel" style={{ padding: 10, fontSize: 12.5, lineHeight: 1.5 }}>{scribeSummary}</div>}
            </>
          )}

          {tab === "budget" && (
            <>
              <div className="hud-panel" style={{ padding: 10, fontSize: 13, color: "#00f5a0" }}>{budgetSum.summary}</div>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!expAmt) return;
                  setExpenses(addExpense(Number(expAmt), expCat));
                  setExpAmt("");
                }}
                style={{ display: "grid", gridTemplateColumns: "1fr 1fr auto", gap: 6 }}
              >
                <input className="hud-input" type="number" placeholder="Tutar (TL)" value={expAmt} onChange={(e) => setExpAmt(e.target.value)} />
                <input className="hud-input" placeholder="Kategori (Market, Yakıt...)" value={expCat} onChange={(e) => setExpCat(e.target.value)} />
                <button type="submit" className="hud-btn emerald">Ekle</button>
              </form>
              {expenses.slice(0, 10).map((ex) => (
                <div key={ex.id} className="hud-panel" style={{ padding: "7px 10px", display: "flex", justifyContent: "space-between", fontSize: 12 }}>
                  <span><strong>{ex.amount} TL</strong> · {ex.category} <span style={{ color: "#94a3b8" }}>({ex.ts})</span></span>
                  <button className="hud-btn danger" style={{ padding: "3px 6px" }} onClick={() => setExpenses(removeExpense(ex.id))}><Trash2 size={12} /></button>
                </div>
              ))}
            </>
          )}

          {tab === "habits" && (
            <>
              <div className="hud-panel" style={{ padding: 10, fontSize: 12.5, color: chip === "ultron" ? "#ff6b7a" : "#00f5a0" }}>
                {getHabitStatusBrief(chip)}
              </div>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!habitInput.trim()) return;
                  setHabits(addHabit(habitInput.trim()));
                  setHabitInput("");
                }}
                style={{ display: "flex", gap: 6 }}
              >
                <input className="hud-input" style={{ flex: 1 }} placeholder="Günlük hedef (ör. 20 dk spor, 2L su)..." value={habitInput} onChange={(e) => setHabitInput(e.target.value)} />
                <button type="submit" className="hud-btn emerald">Ekle</button>
              </form>
              {habits.map((h) => {
                const doneToday = h.lastDone === new Date().toISOString().slice(0, 10);
                return (
                  <div key={h.id} className="hud-panel" style={{ padding: "8px 10px", display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
                    <button
                      type="button"
                      className={`hud-btn ${doneToday ? "emerald" : ""}`}
                      style={{ flex: 1, justifyContent: "space-between", padding: "6px 10px", fontSize: 12 }}
                      onClick={() => setHabits(toggleHabitDoneToday(h.id))}
                    >
                      <span>{doneToday ? "✅" : "⬜"} {h.title}</span>
                      <span className="mono" style={{ fontSize: 10 }}>🔥 {h.streak} gün</span>
                    </button>
                    <button className="hud-btn danger" style={{ padding: "5px 7px" }} onClick={() => setHabits(removeHabit(h.id))}><Trash2 size={12} /></button>
                  </div>
                );
              })}
            </>
          )}

          {tab === "macros" && (
            <>
              <div style={{ fontSize: 12, color: "#94a3b8" }}>
                Tek dokunuşla çoklu sistem senaryosu çalıştır veya kendi özel sesli makronu ekle (0 API Key).
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 7 }}>
                {[...BUILTIN_MACROS, ...customMacros].map((m) => (
                  <div key={m.id} className="hud-panel" style={{ padding: 9, display: "flex", flexDirection: "column", gap: 6, justifyContent: "space-between" }}>
                    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 4 }}>
                      <span style={{ fontSize: 12, fontWeight: 700, color: "#f8fafc" }}>{m.icon} {m.name}</span>
                      {!m.builtin && (
                        <button type="button" className="hud-btn danger" style={{ padding: "2px 5px" }} onClick={() => setCustomMacros(removeCustomMacro(m.id))}>
                          <Trash2 size={10} />
                        </button>
                      )}
                    </div>
                    <div style={{ fontSize: 10.5, color: "#94a3b8", lineHeight: 1.35 }}>{m.desc}</div>
                    <button
                      type="button"
                      className="hud-btn active"
                      style={{ padding: "5px 8px", fontSize: 10.5, justifyContent: "center" }}
                      onClick={async () => {
                        setMacroStatus(`${m.name} çalışıyor...`);
                        const out = await runMacroById(m.id, chip);
                        setMacroStatus(out);
                      }}
                    >
                      <Play size={11} /> Çalıştır
                    </button>
                  </div>
                ))}
              </div>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!macroName.trim() || !macroCmd.trim()) return;
                  setCustomMacros(addCustomMacro(macroName, macroCmd));
                  setMacroName("");
                  setMacroCmd("");
                }}
                style={{ display: "flex", flexDirection: "column", gap: 6, marginTop: 4 }}
              >
                <input className="hud-input" placeholder="Yeni makro adı (ör. Spor Modu)" value={macroName} onChange={(e) => setMacroName(e.target.value)} />
                <div style={{ display: "flex", gap: 6 }}>
                  <input className="hud-input" style={{ flex: 1 }} placeholder="Komut (ör. Bugünün motivasyonunu ver ve doları söyle)" value={macroCmd} onChange={(e) => setMacroCmd(e.target.value)} />
                  <button type="submit" className="hud-btn emerald">+ Ekle</button>
                </div>
              </form>
              {macroStatus && <div className="hud-panel" style={{ padding: 9, fontSize: 11.5, color: "#e2e8f0", lineHeight: 1.45 }}>{macroStatus}</div>}
            </>
          )}

          {tab === "memos" && (
            <>
              <div style={{ fontSize: 12, color: "#94a3b8" }}>
                Anlık sesli fikirlerini kaydet, offline sakla, tek tıkla 0-API-Key AI ile aksiyon listesine dönüştür.
              </div>
              <div style={{ display: "flex", gap: 6 }}>
                <input
                  className="hud-input"
                  style={{ flex: 1 }}
                  placeholder="Fikir / not yaz veya mikrofonla söyle..."
                  value={memoInput}
                  onChange={(e) => setMemoInput(e.target.value)}
                />
                <button
                  type="button"
                  className="hud-btn active"
                  onClick={() => startVoiceCapture("tr", (spoken) => {
                    setVoiceMemos(addVoiceMemo(spoken, "Sesli"));
                  })}
                  title="Mikrofonla Sesli Not Al"
                >
                  <Mic size={13} />
                </button>
                <button
                  type="button"
                  className="hud-btn emerald"
                  onClick={() => {
                    if (!memoInput.trim()) return;
                    setVoiceMemos(addVoiceMemo(memoInput, "Fikir"));
                    setMemoInput("");
                  }}
                >
                  Kaydet
                </button>
              </div>
              {voiceMemos.length > 0 && (
                <button
                  type="button"
                  className="hud-btn active"
                  disabled={memoBusy}
                  onClick={async () => {
                    setMemoBusy(true);
                    const sum = await summarizeVoiceMemosZeroKey(chip);
                    setMemoSummary(sum);
                    setMemoBusy(false);
                    speakBrowserLocal(sum, null, null, chip);
                  }}
                >
                  {memoBusy ? "AI Özetliyor..." : `✨ Tüm Notları AI Özetle (${voiceMemos.length})`}
                </button>
              )}
              {memoSummary && (
                <div className="hud-panel" style={{ padding: 10, fontSize: 12, color: "#f1f5f9", whiteSpace: "pre-wrap", lineHeight: 1.5 }}>
                  {memoSummary}
                </div>
              )}
              {voiceMemos.map((m) => (
                <div key={m.id} className="hud-panel" style={{ padding: 9, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div className="mono" style={{ fontSize: 9.5, color: accent }}>{m.tag} · {m.at}</div>
                    <div style={{ fontSize: 12, color: "#f1f5f9", lineHeight: 1.4 }}>{m.text}</div>
                  </div>
                  <div style={{ display: "flex", gap: 4 }}>
                    <button type="button" className="hud-btn" style={{ padding: "4px 6px" }} onClick={() => speakBrowserLocal(m.text, null, null, chip)}>
                      <Volume2 size={12} />
                    </button>
                    <button type="button" className="hud-btn danger" style={{ padding: "4px 6px" }} onClick={() => setVoiceMemos(removeVoiceMemo(m.id))}>
                      <Trash2 size={12} />
                    </button>
                  </div>
                </div>
              ))}
            </>
          )}

          {tab === "security" && (
            <>
              {/* Red Alert */}
              <div className="hud-panel" style={{ padding: 10, display: "flex", flexDirection: "column", gap: 7 }}>
                <div className="mono" style={{ fontSize: 10.5, color: "#ff3b5c", fontWeight: 800 }}>🛡️ KIRMIZI ALARM (ACİL GPS SMS + FENER SOS)</div>
                <div style={{ display: "flex", gap: 6 }}>
                  <input
                    className="hud-input"
                    style={{ flex: 1 }}
                    placeholder="Acil kişi adı veya tel (ör. Annem)"
                    value={emergContact}
                    onChange={(e) => { setEmergContactState(e.target.value); setEmergencyContact(e.target.value); }}
                  />
                  <button
                    type="button"
                    className="hud-btn ultron"
                    onClick={() => {
                      const r = triggerRedAlertProtocol(true);
                      setSecMsg(r.message);
                    }}
                  >
                    <ShieldAlert size={13} /> Kırmızı Alarm
                  </button>
                </div>
              </div>

              {/* Focus / Pomodoro */}
              <div className="hud-panel" style={{ padding: 10, display: "flex", flexDirection: "column", gap: 7 }}>
                <div className="mono" style={{ fontSize: 10.5, color: accent, fontWeight: 800 }}>
                  ⏱️ ODAK / POMODORO {focusSec > 0 ? `— ${Math.floor(focusSec / 60)}:${String(focusSec % 60).padStart(2, "0")}` : ""}
                </div>
                <div style={{ display: "flex", gap: 6 }}>
                  <button type="button" className="hud-btn active" onClick={() => startFocus(25)}><Play size={12} /> 25 dk</button>
                  <button type="button" className="hud-btn" onClick={() => startFocus(45)}><Play size={12} /> 45 dk</button>
                  {focusRunning && (
                    <button type="button" className="hud-btn danger" onClick={() => { setFocusRunning(false); setFocusSec(0); executeClientAction({ type: "ringer_mode", mode: "normal" }); }}>
                      <Square size={12} /> Durdur
                    </button>
                  )}
                </div>
              </div>

              {/* Smart Park */}
              <div className="hud-panel" style={{ padding: 10, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
                <div>
                  <div className="mono" style={{ fontSize: 10.5, color: "#00f5a0", fontWeight: 800 }}>🅿️ AKILLI PARK SAYACI</div>
                  <div style={{ fontSize: 11.5, color: "#cbd5e1" }}>{parkElapsed ? `Park süresi: ${parkElapsed}` : "Henüz park kaydı yok"}</div>
                </div>
                <div style={{ display: "flex", gap: 5 }}>
                  <button type="button" className="hud-btn" onClick={() => { window.AndroidJarvis?.saveParkingSpotNow?.(); setParkElapsed("1 dk"); setSecMsg("Park yeri GPS piniyle kaydedildi."); }}>
                    <MapPin size={12} /> Park Et
                  </button>
                  <button type="button" className="hud-btn emerald" onClick={() => window.AndroidJarvis?.navigateToParkedCar?.()}>
                    <Navigation size={12} /> Arabaya Git
                  </button>
                </div>
              </div>

              {secMsg && <div className="hud-badge ok" style={{ justifyContent: "center" }}>{secMsg}</div>}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
