// language: JavaScript, file: frontend/src/components/SettingsModal.jsx, target: React 18
import React, { useEffect, useRef, useState } from "react";
import { X, Save, Globe, Key, Volume2, Power, Copy, Check, Smartphone, Play, Shield, Mic, Waves, MapPin } from "lucide-react";
import { apiFetch, getColabApiConfig, getStoredToken, isVipActive, saveWakeConfig, setColabApiConfig, setVipKey, verifyAndActivateVip } from "../api.js";

export default function SettingsModal({ open, onClose, tunnelInfo, onTunnelRefresh }) {
  const [cfg, setCfg] = useState(null);
  const [voices, setVoices] = useState([]);
  const [mics, setMics] = useState([]);
  const [testingMic, setTestingMic] = useState(false);
  const [micVu, setMicVu] = useState(0);
  const micTestRef = useRef({ stream: null, ctx: null, raf: 0 });
  const [phoneState, setPhoneState] = useState(null);
  const [wakeDiag, setWakeDiag] = useState(null);
  const [adbAddr, setAdbAddr] = useState("");
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState("");
  const [copied, setCopied] = useState(false);
  const [tab, setTab] = useState("genel"); // genel | ses | klon | telefon | guc
  const [vipOn, setVipOn] = useState(() => isVipActive());
  const [vipInput, setVipInput] = useState("");
  const [vipBusy, setVipBusy] = useState(false);
  const [vipMsg, setVipMsg] = useState("");

  const stopMicTest = () => {
    if (micTestRef.current.raf) cancelAnimationFrame(micTestRef.current.raf);
    if (micTestRef.current.stream) micTestRef.current.stream.getTracks().forEach((t) => t.stop());
    if (micTestRef.current.ctx) try { micTestRef.current.ctx.close(); } catch {}
    micTestRef.current = { stream: null, ctx: null, raf: 0 };
    setTestingMic(false);
    setMicVu(0);
  };

  const toggleMicTest = async () => {
    if (testingMic) {
      stopMicTest();
      return;
    }
    try {
      const devId = cfg?.mic_device_id || "";
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: devId ? { deviceId: { exact: devId } } : true,
      });
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      const ctx = new AudioCtx();
      const src = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      src.connect(analyser);
      const buf = new Float32Array(analyser.fftSize);
      micTestRef.current = { stream, ctx, raf: 0 };
      setTestingMic(true);
      const loop = () => {
        if (!micTestRef.current.stream) return;
        analyser.getFloatTimeDomainData(buf);
        let sq = 0;
        for (let i = 0; i < buf.length; i++) sq += buf[i] * buf[i];
        setMicVu(Math.min(100, Math.round(Math.sqrt(sq / buf.length) * 420)));
        micTestRef.current.raf = requestAnimationFrame(loop);
      };
      loop();
    } catch {
      setSavedMsg("Mikrofon testi başlatılamadı (izin veya aygıt hatası).");
    }
  };

  useEffect(() => {
    if (!open) {
      stopMicTest();
      return;
    }
    navigator.mediaDevices?.enumerateDevices?.().then((devs) => {
      setMics(devs.filter((d) => d.kind === "audioinput"));
    }).catch(() => {});
    apiFetch("/api/config")
      .then((res) => {
        const localColab = getColabApiConfig();
        setCfg({
          ...(res.config || {}),
          colab_api_url: res.config?.colab_api_url || localColab.url || "",
          colab_api_key: res.config?.colab_api_key || localColab.apiKey || "",
        });
        setVoices(res.voices || []);
        setAdbAddr(res.config?.phone_adb_address || "");
      })
      .catch(() => {});
    apiFetch("/api/phone/status")
      .then((st) => setPhoneState(st))
      .catch(() => {});
    apiFetch("/api/wake/diagnostics")
      .then((d) => setWakeDiag(d))
      .catch(() => {});
  }, [open]);

  if (!open || !cfg) return null;

  const updateField = (k, v) => setCfg((prev) => ({ ...prev, [k]: v }));

  const handleSave = async () => {
    setSaving(true);
    setSavedMsg("");
    try {
      const updates = {
        operator_name: cfg.operator_name,
        chip_mode: cfg.chip_mode || "jarvis",
        user_location: cfg.user_location || "Istanbul",
        mic_device_id: cfg.mic_device_id || "",
        gemini_api_key: cfg.gemini_api_key || "",
        gemini_live_voice: cfg.gemini_live_voice || "Charon",
        personality_mode: cfg.personality_mode || "kral",
        pin: cfg.pin,
        ai_provider: cfg.ai_provider,
        pollinations_model: cfg.pollinations_model || "openai",
        openrouter_api_key: cfg.openrouter_api_key || "",
        openrouter_model: cfg.openrouter_model || "cognitivecomputations/dolphin-mistral-24b-venice-edition:free",
        groq_api_key: cfg.groq_api_key || "",
        groq_model: cfg.groq_model || "llama-3.3-70b-versatile",
        custom_api_url: cfg.custom_api_url || "",
        custom_api_key: cfg.custom_api_key || "",
        custom_model: cfg.custom_model || "",
        colab_api_url: cfg.colab_api_url || "",
        colab_api_key: cfg.colab_api_key || "",
        ollama_url: cfg.ollama_url || "http://127.0.0.1:11434",
        ollama_model: cfg.ollama_model || "dolphin-mistral",
        tts_voice: cfg.tts_voice,
        tts_provider: cfg.tts_provider || "auto",
        tts_rate: "+0%",
        tts_pitch: "+0Hz",
        clone_provider: cfg.clone_provider || "",
        clone_live_override: cfg.clone_live_override !== false,
        clone_jarvis_voice_id: cfg.clone_jarvis_voice_id || "",
        clone_friday_voice_id: cfg.clone_friday_voice_id || "",
        clone_ultron_voice_id: cfg.clone_ultron_voice_id || "",
        fish_api_key: cfg.fish_api_key || "",
        fish_voice_id: cfg.fish_voice_id || "",
        elevenlabs_api_key: cfg.elevenlabs_api_key || "",
        elevenlabs_voice_id: cfg.elevenlabs_voice_id || "pNInz6obpgDQGcFmaJgB",
        openai_api_key: cfg.openai_api_key || "",
        wake_word: cfg.wake_word,
        pc_mac_address: cfg.pc_mac_address,
        remote_wake_webhook_url: cfg.remote_wake_webhook_url,
        remote_wake_webhook_token: cfg.remote_wake_webhook_token,
        telegram_wake_bot_token: cfg.telegram_wake_bot_token,
        telegram_wake_chat_id: cfg.telegram_wake_chat_id,
        phone_adb_address: adbAddr,
      };
      await apiFetch("/api/config", { method: "POST", body: JSON.stringify({ updates }) });
      if (cfg.mic_device_id) localStorage.setItem("jarvis_mic_device_id", cfg.mic_device_id);
      else localStorage.removeItem("jarvis_mic_device_id");
      saveWakeConfig({
        remote_wake_webhook_url: cfg.remote_wake_webhook_url,
        remote_wake_webhook_token: cfg.remote_wake_webhook_token,
        telegram_wake_bot_token: cfg.telegram_wake_bot_token,
        telegram_wake_chat_id: cfg.telegram_wake_chat_id,
      });
      setColabApiConfig({ url: cfg.colab_api_url || "", apiKey: cfg.colab_api_key || "" });
      setSavedMsg("Kaydedildi! Google'sız AI & Çevrimdışı PC Uyandırma hazır.");
      setTimeout(() => setSavedMsg(""), 3000);
    } catch (err) {
      setSavedMsg(`Hata: ${err.message}`);
    } finally {
      setSaving(false);
    }
  };

  const connectPhoneAdb = async () => {
    if (!adbAddr.trim()) return;
    const res = await apiFetch("/api/phone/connect", {
      method: "POST",
      body: JSON.stringify({ address: adbAddr.trim() }),
    });
    const st = await apiFetch("/api/phone/status").catch(() => res);
    setPhoneState(st);
  };

  const copyMobileUrl = () => {
    if (!tunnelInfo?.mobile_url) return;
    navigator.clipboard?.writeText(tunnelInfo.mobile_url);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 90,
        background: "rgba(2, 6, 23, 0.86)",
        backdropFilter: "blur(10px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 12,
      }}
    >
      <div
        className="hud-panel scroll-thin"
        style={{
          width: "100%",
          maxWidth: 700,
          maxHeight: "92vh",
          padding: 18,
          display: "flex",
          flexDirection: "column",
          gap: 14,
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div className="mono" style={{ fontSize: 16, fontWeight: 800, letterSpacing: "0.28em", color: "#fff" }}>
            AYARLAR
          </div>
          <button className="hud-btn" onClick={onClose}>
            <X size={15} />
          </button>
        </div>

        {/* Clean Segmented Tabbed Navigation */}
        <div className="apex-seg no-scrollbar" style={{ overflowX: "auto" }}>
          {[
            { id: "genel", label: "GENEL & AI" },
            { id: "ses", label: "SES & MİKROFON" },
            { id: "klon", label: "FİLM KLON" },
            { id: "telefon", label: "TELEFON & QR" },
            { id: "guc", label: "GÜÇ & UYANDIRMA" },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              className={`apex-seg-btn ${tab === t.id ? "active" : ""}`}
              style={{ fontSize: 10.5, padding: "6px 11px", letterSpacing: "0.08em" }}
              onClick={() => setTab(t.id)}
            >
              {t.label}
            </button>
          ))}
        </div>

        {/* Mobile Direct APK Download + 4G/5G Tunnel QR */}
        {tab === "telefon" && tunnelInfo && (
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "126px minmax(0, 1fr)",
              gap: 14,
              padding: 12,
              borderRadius: 14,
              background: "var(--accent-glow)",
              border: "1px solid var(--border-hud)",
              alignItems: "center",
            }}
          >
            <div
              style={{
                background: "#ffffff",
                padding: 6,
                borderRadius: 10,
                width: 122,
                height: 122,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
              dangerouslySetInnerHTML={{ __html: tunnelInfo.apk_qr_svg || tunnelInfo.qr_svg || "" }}
            />
            <div style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 12, minWidth: 0 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 6, color: "var(--cyan)", fontWeight: 700 }}>
                <Globe size={14} /> QR OKUT → ANDROID UYGULAMA İNER & OTOMATİK PC'YE BAĞLANIR
              </div>
              <div style={{ color: "var(--text-dim)" }}>
                Telefon kamerasıyla bu QR'ı okuttuğunda JARVIS-OS.apk doğrudan iner. Kurup açınca PIN sormadan PC'ye otomatik bağlanır ve PC'deki aynı LIVE ses + PC ekran kontrolü açılır.
              </div>
              <div className="mono" style={{ fontSize: 10.5, color: "var(--text-main)", wordBreak: "break-all" }}>
                {tunnelInfo.apk_url || tunnelInfo.mobile_url}
              </div>
              <div style={{ display: "flex", gap: 8, marginTop: 2, flexWrap: "wrap" }}>
                <button className="hud-btn active" onClick={copyMobileUrl}>
                  {copied ? <Check size={13} /> : <Copy size={13} />} {copied ? "Kopyalandı" : "4G/5G Web Linki"}
                </button>
                <button className="hud-btn" onClick={onTunnelRefresh}>
                  Tüneli Yenile
                </button>
              </div>
            </div>
          </div>
        )}

        {/* 👑 VIP Cihaz Kilidi (GENEL & AI En Üst) */}
        {tab === "genel" && (
          <div
            style={{
              padding: 11,
              borderRadius: 6,
              background: vipOn ? "rgba(255,209,102,0.09)" : "rgba(15,23,42,0.55)",
              border: `1px solid ${vipOn ? "rgba(255,209,102,0.5)" : "rgba(255,209,102,0.22)"}`,
              display: "flex",
              flexDirection: "column",
              gap: 8,
            }}
          >
            <div className="hud-title" style={{ justifyContent: "space-between", alignItems: "center" }}>
              <span style={{ color: "#ffd166" }}>👑 VIP CİHAZ KİLİDİ</span>
              <span className="mono" style={{ fontSize: 10, color: vipOn ? "#ffd166" : "var(--text-dim)", fontWeight: 700 }}>
                {vipOn ? "VIP AKTİF (Sınırsız)" : "MİSAFİR (Ücretsiz)"}
              </span>
            </div>
            {!vipOn ? (
              <div style={{ display: "flex", gap: 8 }}>
                <input
                  type="password"
                  className="hud-input mono"
                  placeholder="VIP Şifresini Gir"
                  value={vipInput}
                  onChange={(e) => setVipInput(e.target.value)}
                  style={{ flex: 1, minWidth: 0 }}
                />
                <button
                  type="button"
                  className="hud-btn active"
                  style={{ color: "#ffd166", borderColor: "rgba(255,209,102,0.5)", padding: "6px 14px" }}
                  disabled={vipBusy}
                  onClick={async () => {
                    if (!vipInput.trim() || vipBusy) return;
                    setVipBusy(true);
                    const res = await verifyAndActivateVip(vipInput);
                    setVipBusy(false);
                    setVipMsg(res.message);
                    if (res.ok) {
                      setVipOn(true);
                      setVipInput("");
                    }
                  }}
                >
                  {vipBusy ? "..." : "Aktif Et"}
                </button>
              </div>
            ) : (
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10 }}>
                <span className="mono" style={{ fontSize: 11, color: "var(--text-main)" }}>
                  Opus 5.5 · Sonnet 5.5 · GPT-6.1 · Grok 4.7 · 1T · 550B · Tavily · Squad açık
                </span>
                <button
                  type="button"
                  className="hud-btn danger"
                  style={{ padding: "5px 10px", fontSize: 11, flexShrink: 0 }}
                  onClick={() => {
                    setVipKey("");
                    setVipOn(false);
                    setVipMsg("VIP kilidi kapatıldı.");
                  }}
                >
                  VIP Kapat
                </button>
              </div>
            )}
            {vipMsg && <div className="mono" style={{ fontSize: 10.5, color: vipOn ? "#ffd166" : "#fda4af" }}>{vipMsg}</div>}
          </div>
        )}

        {/* 0 TL Colab GPU API Server Bridge */}
        {tab === "genel" && (
          <div
            style={{
              padding: 11,
              borderRadius: 6,
              background: cfg.colab_api_url ? "rgba(74, 222, 128, 0.08)" : "rgba(15, 23, 42, 0.65)",
              border: `1px solid ${cfg.colab_api_url ? "rgba(74, 222, 128, 0.45)" : "var(--border-hud)"}`,
              display: "flex",
              flexDirection: "column",
              gap: 8,
            }}
          >
            <div className="hud-title" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 6 }}>
              <span style={{ color: "#4ade80" }}>COLAB GPU API (0 TL · PC/TEL SIFIR YÜK)</span>
              <span className="mono" style={{ fontSize: 9.5, color: cfg.colab_api_url ? "#4ade80" : "var(--text-dim)" }}>
                {cfg.colab_api_url ? "URL KAYITLI" : "OPSİYONEL"}
              </span>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1.5fr) minmax(0, 1fr)", gap: 8 }}>
              <input
                type="text"
                className="hud-input mono"
                placeholder="https://....trycloudflare.com"
                value={cfg.colab_api_url || ""}
                onChange={(e) => updateField("colab_api_url", e.target.value)}
              />
              <input
                type="password"
                className="hud-input mono"
                placeholder="Colab API Key (Opsiyonel)"
                value={cfg.colab_api_key || ""}
                onChange={(e) => updateField("colab_api_key", e.target.value)}
              />
            </div>
          </div>
        )}

        {/* Gemini Live 300ms Native Audio + Microphone Selector & Test + Location */}
        {(tab === "genel" || tab === "ses") && (
        <div
          style={{
            padding: 11,
            borderRadius: 6,
            background: "var(--accent-glow)",
            border: "1px solid var(--border-hud)",
            display: "flex",
            flexDirection: "column",
            gap: 9,
          }}
        >
          <div className="hud-title" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 6 }}>
            <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <Waves size={13} /> V.E.C.T.O.R. CANLI SES (300ms) &amp; EKRAN GÖRÜŞÜ
            </span>
            {cfg.gemini_api_key || cfg.gemini_api_key_masked ? (
              <span className="hud-badge ok">AKTİF • {cfg.gemini_live_voice || "Charon"} BAĞLI</span>
            ) : (
              <span className="mono" style={{ fontSize: 9.5, color: "var(--text-dim)" }}>
                aistudio.google.com/apikey
              </span>
            )}
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1.5fr) minmax(0, 1fr)", gap: 8 }}>
            <input
              type="password"
              className="hud-input mono"
              placeholder="Nöral Çekirdek Anahtarı (Opsiyonel — 300ms Canlı Ses)"
              value={cfg.gemini_api_key || ""}
              onChange={(e) => updateField("gemini_api_key", e.target.value)}
            />
            <select
              className="hud-input"
              value={cfg.gemini_live_voice || "Charon"}
              onChange={(e) => updateField("gemini_live_voice", e.target.value)}
            >
              <option value="Charon">V.E.C.T.O.R. Ana Ses (Saf Tok Erkek • Önerilen)</option>
              <option value="Fenrir">V.O.I.D. Derin Bariton</option>
              <option value="Orus">V.E.C.T.O.R. Strateji (Keskin Erkek)</option>
              <option value="Alnilam">Sıcak &amp; Doğal Erkek</option>
              <option value="Puck">Dinamik Genç Erkek</option>
              <option value="Aoede">N.O.V.A. Ana Ses (Kadın)</option>
              <option value="Kore">Akıcı Kadın</option>
            </select>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 8, alignItems: "end" }}>
            <div>
              <label style={{ fontSize: 11, color: "var(--text-dim)", display: "flex", alignItems: "center", gap: 5, marginBottom: 4 }}>
                <Mic size={11} /> Mikrofon Aygıtı & Canlı Test
              </label>
              <div style={{ display: "flex", gap: 6 }}>
                <select
                  className="hud-input"
                  value={cfg.mic_device_id || ""}
                  onChange={(e) => updateField("mic_device_id", e.target.value)}
                >
                  <option value="">Varsayılan Sistem Mikrofonu</option>
                  {mics.map((m, i) => (
                    <option key={m.deviceId || i} value={m.deviceId}>
                      {m.label || `Mikrofon ${i + 1}`}
                    </option>
                  ))}
                </select>
                <button type="button" className={`hud-btn ${testingMic ? "emerald" : "active"}`} style={{ flexShrink: 0 }} onClick={toggleMicTest}>
                  <Mic size={12} /> {testingMic ? "Durdur" : "Dene"}
                </button>
              </div>
              {testingMic && (
                <div style={{ marginTop: 6, height: 6, background: "rgba(255,255,255,0.08)", borderRadius: 3, overflow: "hidden" }}>
                  <div style={{ width: `${micVu}%`, height: "100%", background: "var(--cyan)", transition: "width 0.06s linear" }} />
                </div>
              )}
            </div>
            <div>
              <label style={{ fontSize: 11, color: "var(--text-dim)", display: "flex", alignItems: "center", gap: 5, marginBottom: 4 }}>
                <MapPin size={11} /> Kalıcı Konum (Hava/Özet)
              </label>
              <input
                className="hud-input"
                placeholder="Istanbul / Izmir / Kadikoy"
                value={cfg.user_location || "Istanbul"}
                onChange={(e) => updateField("user_location", e.target.value)}
              />
            </div>
          </div>
        </div>
        )}

        {/* Film Actor Voice Cloning (Per-Chip JARVIS / FRIDAY / ULTRON — works in BOTH Normal & LIVE Mode!) */}
        {tab === "klon" && (
        <div
          style={{
            padding: 11,
            borderRadius: 6,
            background: "rgba(255, 42, 68, 0.06)",
            border: "1px solid rgba(255, 42, 68, 0.28)",
            display: "flex",
            flexDirection: "column",
            gap: 8,
          }}
        >
          <div className="hud-title" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 6, color: "#ff7a8a" }}>
            <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <Volume2 size={13} /> FİLM SESİ KLONLAMA (BİREBİR PAUL BETTANY / ULTRON / FRIDAY)
            </span>
            <span className="mono" style={{ fontSize: 9.5, color: "var(--text-dim)" }}>
              {cfg.clone_provider ? `AKTİF: ${cfg.clone_provider.toUpperCase()} (LIVE + NORMAL)` : "KAPALI (Sinematik DSP Aktif)"}
            </span>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr) minmax(0, 1.3fr)", gap: 8 }}>
            <select
              className="hud-input"
              value={cfg.clone_provider || ""}
              onChange={(e) => updateField("clone_provider", e.target.value)}
            >
              <option value="">Kapalı — Ücretsiz Sinematik Film DSP</option>
              <option value="fish">Fish Audio (Hazır JARVIS / Ultron Klon Kütüphanesi)</option>
              <option value="elevenlabs">ElevenLabs Flash v2.5 (75ms Gerçek Aktör Klonu)</option>
            </select>
            {cfg.clone_provider === "fish" ? (
              <input
                type="password"
                className="hud-input mono"
                placeholder="Fish Audio API Key (fish.audio/app/api-keys)"
                value={cfg.fish_api_key || ""}
                onChange={(e) => updateField("fish_api_key", e.target.value)}
              />
            ) : cfg.clone_provider === "elevenlabs" ? (
              <input
                type="password"
                className="hud-input mono"
                placeholder="ElevenLabs API Key (sk_...)"
                value={cfg.elevenlabs_api_key || ""}
                onChange={(e) => updateField("elevenlabs_api_key", e.target.value)}
              />
            ) : (
              <div style={{ fontSize: 11, color: "var(--text-dim)", display: "flex", alignItems: "center" }}>
                Birebir film aktörü sesi için Fish Audio veya ElevenLabs seç ve Voice ID gir.
              </div>
            )}
          </div>
          {cfg.clone_provider && (
            <>
              <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr) minmax(0, 1fr) minmax(0, 1fr)", gap: 7 }}>
                <input
                  className="hud-input mono"
                  placeholder="J.A.R.V.I.S. Voice ID"
                  value={cfg.clone_jarvis_voice_id || ""}
                  onChange={(e) => updateField("clone_jarvis_voice_id", e.target.value)}
                />
                <input
                  className="hud-input mono"
                  placeholder="F.R.I.D.A.Y. Voice ID"
                  value={cfg.clone_friday_voice_id || ""}
                  onChange={(e) => updateField("clone_friday_voice_id", e.target.value)}
                />
                <input
                  className="hud-input mono"
                  placeholder="U.L.T.R.O.N. Voice ID"
                  value={cfg.clone_ultron_voice_id || ""}
                  onChange={(e) => updateField("clone_ultron_voice_id", e.target.value)}
                />
              </div>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 8, fontSize: 11 }}>
                <label style={{ display: "flex", alignItems: "center", gap: 6, color: "var(--text-main)", cursor: "pointer" }}>
                  <input
                    type="checkbox"
                    checked={cfg.clone_live_override !== false}
                    onChange={(e) => updateField("clone_live_override", e.target.checked)}
                  />
                  LIVE modda da bu klon aktör seslerini kullan (Hibrit 75ms)
                </label>
                <div style={{ display: "flex", gap: 10 }}>
                  <a href="https://fish.audio/discovery/?search=jarvis" target="_blank" rel="noreferrer" style={{ color: "var(--cyan)" }}>
                    Fish JARVIS Ara ↗
                  </a>
                  <a href="https://fish.audio/discovery/?search=ultron" target="_blank" rel="noreferrer" style={{ color: "#ff7a8a" }}>
                    Fish Ultron Ara ↗
                  </a>
                </div>
              </div>
            </>
          )}
        </div>
        )}

        {/* Google-Free Uncensored AI Provider + Personality */}
        {tab === "genel" && (
        <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1.6fr) minmax(0, 1fr) minmax(0, 0.7fr)", gap: 8 }}>
          <div>
            <label style={{ fontSize: 11, color: "#94a3b8", display: "block", marginBottom: 4 }}>
              <Key size={11} /> Yapay Zeka Beyni (Google'sız • PC'yi %0 Yorar)
            </label>
            <select
              className="hud-input"
              value={cfg.ai_provider}
              onChange={(e) => updateField("ai_provider", e.target.value)}
            >
              <option value="auto">OTOMATİK AKILLI SEÇİM (Limitsiz • Sıfır Ayar • Kod + Sohbet)</option>
              <option value="groq">Groq (Ücretsiz 0.2sn • Llama 3.3 70B)</option>
              <option value="openrouter">OpenRouter (Sansürsüz Dolphin / Hermes / DeepSeek)</option>
              <option value="custom">Özel Sansürsüz Endpoint (Venice.ai / LM Studio)</option>
              <option value="ollama">Lokal Ollama (İnternetsiz)</option>
            </select>
          </div>
          <div>
            <label style={{ fontSize: 11, color: "#94a3b8", display: "block", marginBottom: 4 }}>Kişilik Modu</label>
            <select
              className="hud-input"
              value={cfg.personality_mode || "kral"}
              onChange={(e) => updateField("personality_mode", e.target.value)}
            >
              <option value="kral">Kral / Samimi Sağ Kol</option>
              <option value="stark">Tony Stark J.A.R.V.I.S.</option>
              <option value="hacker">Hacker / Sistem Uzmanı</option>
              <option value="uncensored">Tam Sansürsüz / Dobra</option>
            </select>
          </div>
          <div>
            <label style={{ fontSize: 11, color: "#94a3b8", display: "block", marginBottom: 4 }}>Giriş PIN</label>
            <input
              className="hud-input"
              value={cfg.pin || ""}
              onChange={(e) => updateField("pin", e.target.value)}
            />
          </div>
        </div>
        )}

        {tab === "genel" && cfg.ai_provider === "openrouter" && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
            <div>
              <label style={{ fontSize: 11, color: "#94a3b8", display: "block", marginBottom: 4 }}>
                OpenRouter API Key (openrouter.ai)
              </label>
              <input
                type="password"
                className="hud-input"
                value={cfg.openrouter_api_key || ""}
                onChange={(e) => updateField("openrouter_api_key", e.target.value)}
                placeholder="sk-or-v1-..."
              />
            </div>
            <div>
              <label style={{ fontSize: 11, color: "#94a3b8", display: "block", marginBottom: 4 }}>Sansürsüz Model</label>
              <input
                className="hud-input mono"
                value={cfg.openrouter_model || "cognitivecomputations/dolphin-mistral-24b-venice-edition:free"}
                onChange={(e) => updateField("openrouter_model", e.target.value)}
              />
            </div>
          </div>
        )}

        {cfg.ai_provider === "groq" && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
            <div>
              <label style={{ fontSize: 11, color: "#94a3b8", display: "block", marginBottom: 4 }}>
                Groq API Key (console.groq.com — Ücretsiz)
              </label>
              <input
                type="password"
                className="hud-input"
                value={cfg.groq_api_key || ""}
                onChange={(e) => updateField("groq_api_key", e.target.value)}
                placeholder="gsk_..."
              />
            </div>
            <div>
              <label style={{ fontSize: 11, color: "#94a3b8", display: "block", marginBottom: 4 }}>Model</label>
              <input
                className="hud-input mono"
                value={cfg.groq_model || "llama-3.3-70b-versatile"}
                onChange={(e) => updateField("groq_model", e.target.value)}
              />
            </div>
          </div>
        )}

        {cfg.ai_provider === "custom" && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 8 }}>
            <input
              className="hud-input"
              placeholder="API URL (https://api.venice.ai/api/v1/chat/completions)"
              value={cfg.custom_api_url || ""}
              onChange={(e) => updateField("custom_api_url", e.target.value)}
            />
            <input
              type="password"
              className="hud-input"
              placeholder="API Key"
              value={cfg.custom_api_key || ""}
              onChange={(e) => updateField("custom_api_key", e.target.value)}
            />
            <input
              className="hud-input mono"
              placeholder="Model (venice-uncensored)"
              value={cfg.custom_model || ""}
              onChange={(e) => updateField("custom_model", e.target.value)}
            />
          </div>
        )}

        {cfg.ai_provider === "ollama" && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
            <input
              className="hud-input"
              value={cfg.ollama_url || "http://127.0.0.1:11434"}
              onChange={(e) => updateField("ollama_url", e.target.value)}
              placeholder="Ollama URL"
            />
            <input
              className="hud-input mono"
              value={cfg.ollama_model || "dolphin-mistral"}
              onChange={(e) => updateField("ollama_model", e.target.value)}
              placeholder="dolphin-mistral"
            />
          </div>
        )}

        {/* Voice */}
        {tab === "ses" && (
        <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1.8fr) minmax(0, 1fr)", gap: 8 }}>
          <div>
            <label style={{ fontSize: 11, color: "#94a3b8", display: "block", marginBottom: 4 }}>
              <Volume2 size={11} /> Jarvis Sesi (Google'sız • Doğal Neural / ElevenLabs)
            </label>
            <div style={{ display: "flex", gap: 6 }}>
              <select
                className="hud-input"
                value={cfg.tts_voice}
                onChange={(e) => updateField("tts_voice", e.target.value)}
              >
                {voices.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.label}
                  </option>
                ))}
              </select>
              <button
                type="button"
                className="hud-btn active"
                style={{ flexShrink: 0 }}
                onClick={async () => {
                  try {
                    const r = await fetch("/api/tts", {
                      method: "POST",
                      headers: {
                        "Content-Type": "application/json",
                        "X-Jarvis-Token": getStoredToken(),
                      },
                      body: JSON.stringify({
                        text: "Selam kral, ben Jarvis! Google'dan tamamen bağımsızım, PC'yi yormadan emrindeyim.",
                        voice: cfg.tts_voice,
                      }),
                    });
                    if (r.ok) {
                      const blob = await r.blob();
                      const url = URL.createObjectURL(blob);
                      const a = new Audio(url);
                      a.onended = () => URL.revokeObjectURL(url);
                      a.play();
                    }
                  } catch {}
                }}
              >
                <Play size={13} /> Test
              </button>
            </div>
          </div>
          <div>
            <label style={{ fontSize: 11, color: "#94a3b8", display: "block", marginBottom: 4 }}>Uyandırma Kelimesi</label>
            <input
              className="hud-input"
              value={cfg.wake_word || "jarvis"}
              onChange={(e) => updateField("wake_word", e.target.value)}
            />
          </div>
        </div>
        )}

        {tab === "ses" && cfg.tts_voice?.startsWith("fish:") && (
          <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 10 }}>
            <input
              type="password"
              className="hud-input"
              value={cfg.fish_api_key || ""}
              onChange={(e) => updateField("fish_api_key", e.target.value)}
              placeholder="Fish Audio API Key (fish.audio — OpenAudio S1)"
            />
            <input
              className="hud-input mono"
              value={cfg.fish_voice_id || ""}
              onChange={(e) => updateField("fish_voice_id", e.target.value)}
              placeholder="Reference Voice ID (opsiyonel)"
            />
          </div>
        )}

        {cfg.tts_voice?.startsWith("elevenlabs:") && (
          <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 10 }}>
            <input
              type="password"
              className="hud-input"
              value={cfg.elevenlabs_api_key || ""}
              onChange={(e) => updateField("elevenlabs_api_key", e.target.value)}
              placeholder="ElevenLabs API Key (sk_...)"
            />
            <input
              className="hud-input mono"
              value={cfg.elevenlabs_voice_id || "pNInz6obpgDQGcFmaJgB"}
              onChange={(e) => updateField("elevenlabs_voice_id", e.target.value)}
              placeholder="Voice ID"
            />
          </div>
        )}

        {/* Off-Network Voice Wake PC */}
        {tab === "guc" && (
        <div
          style={{
            padding: 10,
            borderRadius: 10,
            background: "rgba(16,185,129,0.06)",
            border: "1px solid rgba(16,185,129,0.22)",
            display: "flex",
            flexDirection: "column",
            gap: 8,
          }}
        >
          <div style={{ fontSize: 11, fontWeight: 700, color: "#6ee7b7", display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 6 }}>
            <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <Power size={13} /> PC KAPALIYKEN TELEFONDAN AÇMA (4G/5G • TELEGRAM / ESP32 / WoL)
            </span>
            {wakeDiag && (
              <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                <span className={`hud-badge ${wakeDiag.autostart_ok ? "ok" : "warn"}`}>
                  Otomatik Başlat: {wakeDiag.autostart_ok ? "AKTİF" : "KAPALI"}
                </span>
                <button
                  type="button"
                  className={`hud-badge ${wakeDiag.wol_enabled ? "ok" : "warn"}`}
                  style={{ cursor: "pointer" }}
                  onClick={async () => {
                    const r = await apiFetch("/api/wake/enable-wol", { method: "POST" });
                    setSavedMsg(r.message || "WoL kurulumu başlatıldı.");
                  }}
                >
                  WoL: {wakeDiag.wol_enabled ? "AKTİF" : "ŞİMDİ AÇ (1 TIK)"}
                </button>
              </div>
            )}
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
            <input
              className="hud-input"
              placeholder="Telegram Bot Token"
              value={cfg.telegram_wake_bot_token || ""}
              onChange={(e) => updateField("telegram_wake_bot_token", e.target.value)}
            />
            <input
              className="hud-input"
              placeholder="Telegram Chat ID"
              value={cfg.telegram_wake_chat_id || ""}
              onChange={(e) => updateField("telegram_wake_chat_id", e.target.value)}
            />
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 2fr", gap: 8 }}>
            <input
              className="hud-input mono"
              placeholder="MAC Adresi"
              value={cfg.pc_mac_address || ""}
              onChange={(e) => updateField("pc_mac_address", e.target.value)}
            />
            <input
              className="hud-input"
              placeholder="Veya ESP32 / Akıllı Priz Webhook URL"
              value={cfg.remote_wake_webhook_url || ""}
              onChange={(e) => updateField("remote_wake_webhook_url", e.target.value)}
            />
          </div>
        </div>
        )}

        {/* PC -> Android Phone Control Bridge (ADB) */}
        {tab === "telefon" && (
        <div
          style={{
            padding: 10,
            borderRadius: 10,
            background: "rgba(56,189,248,0.06)",
            border: "1px solid rgba(56,189,248,0.22)",
            display: "flex",
            flexDirection: "column",
            gap: 8,
          }}
        >
          <div style={{ fontSize: 11, fontWeight: 700, color: "#38bdf8", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <Smartphone size={13} /> PC'DEN TELEFONU KONTROL ET (ADB KÖPRÜSÜ)
            </span>
            <span className="mono" style={{ fontSize: 10, color: phoneState?.connected ? "#10b981" : "#94a3b8" }}>
              {phoneState?.connected ? `BAĞLI: ${phoneState.model} (%${phoneState.battery_percent ?? "?"})` : "BAĞLI DEĞİL"}
            </span>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <input
              className="hud-input mono"
              placeholder="Kablosuz ADB IP:Port (ör: 192.168.1.45:5555) veya USB tak"
              value={adbAddr}
              onChange={(e) => setAdbAddr(e.target.value)}
            />
            <button className="hud-btn active" onClick={connectPhoneAdb} style={{ flexShrink: 0 }}>
              Bağlan
            </button>
          </div>
        </div>
        )}

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingTop: 4 }}>
          <span style={{ fontSize: 12, color: "#10b981" }}>{savedMsg}</span>
          <button className="hud-btn active" onClick={handleSave} disabled={saving}>
            <Save size={14} /> {saving ? "Kaydediliyor..." : "Kaydet"}
          </button>
        </div>
      </div>
    </div>
  );
}
