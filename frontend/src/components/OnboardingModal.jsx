// language: JavaScript, file: frontend/src/components/OnboardingModal.jsx, target: React 18 + Public APK v10.0
// Effortless 1-Click AI Studio Key Wizard + Live Key Tester + Optional PC Pairing
import React, { useState } from "react";
import { Cpu, KeyRound, Rocket, Server, ExternalLink, ClipboardPaste, CheckCircle2, AlertCircle } from "lucide-react";
import { saveWakeConfig, setServerBase, setStoredToken } from "../api.js";

export default function OnboardingModal({ open, onComplete }) {
  const [name, setName] = useState("");
  const [chip, setChip] = useState("jarvis");
  const [gemKey, setGemKey] = useState("");
  const [keyStatus, setKeyStatus] = useState(""); // "" | "testing" | "ok" | "err"
  const [pcUrl, setPcUrl] = useState("");
  const [pcToken, setPcToken] = useState("");
  const [showPc, setShowPc] = useState(false);

  if (!open) return null;

  const verifyGeminiKey = async (rawKey) => {
    const k = String(rawKey || "").trim();
    if (!k) {
      setKeyStatus("");
      return;
    }
    setKeyStatus("testing");
    try {
      const r = await fetch(
        `https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent?key=${encodeURIComponent(k)}`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ contents: [{ role: "user", parts: [{ text: "ok" }] }], generationConfig: { maxOutputTokens: 4 } }),
        }
      );
      setKeyStatus(r.ok ? "ok" : "err");
    } catch {
      setKeyStatus("err");
    }
  };

  const handlePasteKey = async () => {
    try {
      const txt = await navigator.clipboard.readText();
      if (txt && txt.trim()) {
        const cleaned = txt.trim();
        setGemKey(cleaned);
        verifyGeminiKey(cleaned);
      }
    } catch {}
  };

  const handleFinish = (e) => {
    if (e && typeof e.preventDefault === "function") e.preventDefault();
    try {
      saveWakeConfig({
        operator_name: name.trim() || "Operatör",
        chip_mode: chip,
        ...(gemKey.trim() ? { gemini_api_key: gemKey.trim() } : {}),
      });
      if (gemKey.trim() && typeof window.AndroidJarvis?.saveGeminiKey === "function") {
        window.AndroidJarvis.saveGeminiKey(gemKey.trim());
      }
      if (pcUrl.trim()) setServerBase(pcUrl.trim());
      if (pcToken.trim()) setStoredToken(pcToken.trim());
      localStorage.setItem("vector_onboarding_done", "1");
    } catch {}
    onComplete?.({ chip, name: name.trim() || "Operatör" });
  };

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 110,
        background: "radial-gradient(circle at 50% 25%, rgba(0,32,48,0.96), #02050c 72%)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 14,
        overflowY: "auto",
      }}
    >
      <form
        onSubmit={handleFinish}
        className="hud-panel"
        style={{
          width: "min(430px, 96vw)",
          padding: 18,
          display: "flex",
          flexDirection: "column",
          gap: 11,
          border: "1.5px solid var(--cyan)",
        }}
      >
        <div style={{ textAlign: "center" }}>
          <div className="mono" style={{ fontSize: 18, fontWeight: 900, color: "var(--cyan)", letterSpacing: "0.24em" }}>
            V.E.C.T.O.R. OS <span style={{ fontSize: 10, color: "#00f5a0", letterSpacing: "0.08em" }}>v17.4.0</span>
          </div>
          <div style={{ fontSize: 11.5, color: "#94a3b8", marginTop: 3 }}>
            Ücretsiz, PC'den bağımsız kişisel yapay zekâ çekirdeğin
          </div>
        </div>

        <input
          className="hud-input"
          placeholder="Adın / Kod Adın (ör. Berke)"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />

        <div>
          <div className="mono" style={{ fontSize: 10, color: "#94a3b8", marginBottom: 5 }}>
            <Cpu size={11} /> İLK AI ÇEKİRDEĞİNİ SEÇ
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 6 }}>
            {[
              { id: "jarvis", lbl: "V.E.C.T.O.R." },
              { id: "friday", lbl: "N.O.V.A." },
              { id: "ultron", lbl: "V.O.I.D." },
            ].map((c) => (
              <button
                key={c.id}
                type="button"
                className={`hud-btn ${chip === c.id ? (c.id === "ultron" ? "ultron" : c.id === "friday" ? "friday" : "active") : ""}`}
                style={{ padding: "8px 4px", fontSize: 10.5 }}
                onClick={() => setChip(c.id)}
              >
                {c.lbl}
              </button>
            ))}
          </div>
        </div>

        {/* 1-Click Free AI Studio Key Wizard */}
        <div
          style={{
            padding: 10,
            borderRadius: 9,
            background: "rgba(0, 229, 255, 0.06)",
            border: "1px solid rgba(0, 229, 255, 0.25)",
            display: "flex",
            flexDirection: "column",
            gap: 7,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
            <span className="mono" style={{ fontSize: 10, color: "var(--cyan)", fontWeight: 700 }}>
              <KeyRound size={11} /> NÖRAL ÇEKİRDEK ANAHTARI (OPSİYONEL)
            </span>
            <button
              type="button"
              className="hud-btn emerald"
              style={{ padding: "4px 8px", fontSize: 10 }}
              onClick={() => {
                const url = "https://aistudio.google.com/apikey";
                if (typeof window.AndroidJarvis?.openExternalUrl === "function") {
                  window.AndroidJarvis.openExternalUrl(url);
                } else {
                  window.open(url, "_blank", "noopener,noreferrer");
                }
              }}
            >
              <ExternalLink size={11} /> Key Al
            </button>
          </div>
          <div style={{ fontSize: 10.5, color: "#94a3b8", lineHeight: 1.4 }}>
            1) <b>Key Al</b>'a bas & Google ile gir · 2) <b>Create API Key</b>'e tıkla · 3) Kopyalayıp aşağıya yapıştır.
          </div>
          <div style={{ display: "flex", gap: 6 }}>
            <input
              className="hud-input"
              type="password"
              style={{ flex: 1, fontSize: 12, padding: "7px 9px" }}
              placeholder="AIzaSy... (boş bırakırsan key'siz başlar)"
              value={gemKey}
              onChange={(e) => {
                setGemKey(e.target.value);
                setKeyStatus("");
              }}
            />
            <button type="button" className="hud-btn" style={{ padding: "6px 9px", fontSize: 10.5 }} onClick={handlePasteKey} title="Panodan Yapıştır & Test Et">
              <ClipboardPaste size={13} /> Yapıştır
            </button>
          </div>
          {keyStatus === "testing" && <div className="mono" style={{ fontSize: 10, color: "#fbbf24" }}>Anahtar test ediliyor...</div>}
          {keyStatus === "ok" && (
            <div className="mono" style={{ fontSize: 10.5, color: "#00f5a0", display: "flex", alignItems: "center", gap: 4 }}>
              <CheckCircle2 size={12} /> ANAHTAR DOĞRULANDI — CANLI SES & VİZYON AKTİF!
            </div>
          )}
          {keyStatus === "err" && (
            <div className="mono" style={{ fontSize: 10, color: "#ff4d6d", display: "flex", alignItems: "center", gap: 4 }}>
              <AlertCircle size={12} /> Anahtar geçersiz veya ağ yok (yine de ücretsiz modda başlayabilirsin).
            </div>
          )}
        </div>

        <button type="button" className="hud-btn" style={{ padding: "6px 10px", fontSize: 10.5 }} onClick={() => setShowPc((v) => !v)}>
          <Server size={12} /> {showPc ? "PC Bağlantısını Gizle" : "PC'ye Bağlamak İstiyorum (Opsiyonel)"}
        </button>

        {showPc && (
          <div style={{ display: "grid", gridTemplateColumns: "1.3fr 0.7fr", gap: 6 }}>
            <input className="hud-input" style={{ fontSize: 11.5 }} placeholder="http://192.168.1.x:8765" value={pcUrl} onChange={(e) => setPcUrl(e.target.value)} />
            <input className="hud-input" style={{ fontSize: 11.5 }} placeholder="PIN / Token" value={pcToken} onChange={(e) => setPcToken(e.target.value)} />
          </div>
        )}

        <button type="button" className="hud-btn active" style={{ padding: 12, fontSize: 13.5 }} onClick={handleFinish}>
          <Rocket size={15} /> SİSTEMİ BAŞLAT
        </button>
      </form>
    </div>
  );
}
