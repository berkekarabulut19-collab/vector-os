// language: JavaScript, file: frontend/src/components/OnboardingModal.jsx, target: React 18 + Public APK v9.0
// Clean First-Run Setup Wizard for Public Users (zero hardcoded keys!)
import React, { useState } from "react";
import { Cpu, KeyRound, Rocket, Server } from "lucide-react";
import { saveWakeConfig, setServerBase, setStoredToken } from "../api.js";

export default function OnboardingModal({ open, onComplete }) {
  const [name, setName] = useState("");
  const [chip, setChip] = useState("jarvis");
  const [gemKey, setGemKey] = useState("");
  const [pcUrl, setPcUrl] = useState("");
  const [pcToken, setPcToken] = useState("");

  if (!open) return null;

  const handleFinish = (e) => {
    e.preventDefault();
    saveWakeConfig({
      operator_name: name.trim() || "Operatör",
      chip_mode: chip,
      ...(gemKey.trim() ? { gemini_api_key: gemKey.trim() } : {}),
    });
    if (pcUrl.trim()) setServerBase(pcUrl.trim());
    if (pcToken.trim()) setStoredToken(pcToken.trim());
    try {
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
        background: "radial-gradient(circle at 50% 25%, rgba(0,32,48,0.95), #02050c 72%)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 16,
      }}
    >
      <form
        onSubmit={handleFinish}
        className="hud-panel"
        style={{
          width: "min(420px, 96vw)",
          padding: 20,
          display: "flex",
          flexDirection: "column",
          gap: 12,
          border: "1.5px solid var(--cyan)",
        }}
      >
        <div style={{ textAlign: "center" }}>
          <div className="mono" style={{ fontSize: 18, fontWeight: 900, color: "var(--cyan)", letterSpacing: "0.24em" }}>
            V.E.C.T.O.R. OS
          </div>
          <div style={{ fontSize: 12, color: "#94a3b8", marginTop: 4 }}>
            Kişisel AI Çekirdeğini 10 saniyede kur ve başla
          </div>
        </div>

        <input
          className="hud-input"
          placeholder="Adın / Kod Adın (ör. Berke)"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />

        <div>
          <div className="mono" style={{ fontSize: 10, color: "#94a3b8", marginBottom: 6 }}>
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

        <div>
          <div className="mono" style={{ fontSize: 10, color: "#94a3b8", marginBottom: 4 }}>
            <KeyRound size={11} /> GEMİNİ API ANAHTARI (Ücretsiz: aistudio.google.com)
          </div>
          <input
            className="hud-input"
            type="password"
            placeholder="AIzaSy... (opsiyonel, sonra ayarlardan girilebilir)"
            value={gemKey}
            onChange={(e) => setGemKey(e.target.value)}
          />
        </div>

        <div>
          <div className="mono" style={{ fontSize: 10, color: "#94a3b8", marginBottom: 4 }}>
            <Server size={11} /> PC BAĞLANTISI (Opsiyonel — sadece telefonda da çalışır)
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1.3fr 0.7fr", gap: 6 }}>
            <input
              className="hud-input"
              placeholder="http://192.168.1.x:8765"
              value={pcUrl}
              onChange={(e) => setPcUrl(e.target.value)}
            />
            <input
              className="hud-input"
              placeholder="PIN / Token"
              value={pcToken}
              onChange={(e) => setPcToken(e.target.value)}
            />
          </div>
        </div>

        <button type="submit" className="hud-btn active" style={{ padding: 11, fontSize: 13 }}>
          <Rocket size={15} /> SİSTEMİ BAŞLAT
        </button>
      </form>
    </div>
  );
}
