// language: JavaScript, file: frontend/src/components/CameraVisorModal.jsx, target: React 18 + Android WebView
// Stark HUD Live Camera AI Visor — Solve Math/Homework, Translate Text, Inspect Code, Identify Objects with Voice Answer
import React, { useEffect, useRef, useState } from "react";
import { X, Camera, RefreshCw, Sparkles, Upload } from "lucide-react";
import { analyzeCameraFrameWithGemini, speakBrowserLocal } from "../api.js";

const PRESETS = [
  { id: "what", lbl: "🔍 Bu Ne?", prompt: "Bu görüntüde ne görüyorsun? Net, akıcı ve zekice Türkçe açıkla." },
  { id: "solve", lbl: "🧮 Soru Çöz", prompt: "Bu görüntüdeki soruyu/problemi adım adım, mantıklı ve kesin sonuca ulaşarak Türkçe çöz." },
  { id: "tr", lbl: "🌐 Çevir", prompt: "Bu görüntüdeki tüm yabancı metinleri doğal Türkçeye çevir." },
  { id: "code", lbl: "💻 Kod İncele", prompt: "Bu görüntüdeki kodu oku, varsa hatayı bul ve net çözümünü Türkçe anlat." },
];

export default function CameraVisorModal({ open, chip = "jarvis", onResult, onClose }) {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const [facing, setFacing] = useState("environment");
  const [customPrompt, setCustomPrompt] = useState("");
  const [busy, setBusy] = useState(false);
  const [camErr, setCamErr] = useState("");
  const [answer, setAnswer] = useState("");

  const accent = chip === "ultron" ? "#ff2a4a" : chip === "friday" ? "#ff9f1c" : "#00e5ff";

  useEffect(() => {
    if (!open) return;
    let alive = true;
    setCamErr("");
    setAnswer("");

    const startCam = async () => {
      try {
        if (!navigator.mediaDevices?.getUserMedia) {
          setCamErr("Canlı kamera akışı bu ortamda kapalı — alttan fotoğraf çekebilirsin.");
          return;
        }
        let s = null;
        try {
          s = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: { ideal: facing }, width: { ideal: 1280 }, height: { ideal: 720 } },
            audio: false,
          });
        } catch {
          s = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
        }
        if (!alive) {
          s.getTracks().forEach((t) => t.stop());
          return;
        }
        streamRef.current = s;
        if (videoRef.current) {
          videoRef.current.srcObject = s;
          await videoRef.current.play().catch(() => {});
        }
      } catch {
        if (alive) setCamErr("Canlı önizleme kapalı — alttaki 'Kamera ile Çek' tuşuyla doğrudan fotoğraf çekebilirsin.");
      }
    };
    window.__onNativeCameraPhoto = (b64) => {
      if (b64) {
        const p = customPrompt.trim() || PRESETS[0].prompt;
        runAnalysis(b64, p);
      }
    };
    startCam();
    return () => {
      alive = false;
      delete window.__onNativeCameraPhoto;
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
    };
  }, [open, facing]);

  if (!open) return null;

  const runAnalysis = async (b64, promptText) => {
    setBusy(true);
    setAnswer("Görüntü analiz ediliyor...");
    const res = await analyzeCameraFrameWithGemini(b64, promptText, chip);
    setBusy(false);
    setAnswer(res.reply);
    if (res.ok) {
      onResult?.(promptText, res.reply);
      speakBrowserLocal(res.reply, null, null, chip);
    }
  };

  const captureFromVideo = async (promptText) => {
    if (busy) return;
    if (!videoRef.current || !streamRef.current) {
      if (typeof window.AndroidJarvis?.captureNativeCameraPhoto === "function") {
        window.AndroidJarvis.captureNativeCameraPhoto();
        return;
      }
      return;
    }
    const v = videoRef.current;
    const w = v.videoWidth || 720;
    const h = v.videoHeight || 540;
    const c = document.createElement("canvas");
    const scale = Math.min(1, 960 / Math.max(w, h));
    c.width = Math.round(w * scale);
    c.height = Math.round(h * scale);
    const ctx = c.getContext("2d");
    ctx.drawImage(v, 0, 0, c.width, c.height);
    const b64 = c.toDataURL("image/jpeg", 0.78);
    await runAnalysis(b64, promptText);
  };

  const handleFileCapture = (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const reader = new FileReader();
    reader.onload = () => {
      const p = customPrompt.trim() || PRESETS[0].prompt;
      runAnalysis(String(reader.result || ""), p);
    };
    reader.readAsDataURL(f);
  };

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 96,
        background: "#02060c",
        display: "flex",
        flexDirection: "column",
      }}
    >
      {/* Top HUD Bar */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "10px 14px",
          background: "rgba(2, 10, 18, 0.92)",
          borderBottom: `1px solid ${accent}44`,
        }}
      >
        <div className="mono" style={{ fontSize: 12, fontWeight: 800, color: accent, letterSpacing: "0.16em" }}>
          V.E.C.T.O.R. // CANLI GÖZ VİZÖRÜ
        </div>
        <div style={{ display: "flex", gap: 6 }}>
          <button
            className="hud-btn"
            style={{ padding: "5px 8px" }}
            onClick={() => setFacing((f) => (f === "environment" ? "user" : "environment"))}
            title="Kamera Çevir"
          >
            <RefreshCw size={13} />
          </button>
          <button className="hud-btn danger" style={{ padding: "5px 8px" }} onClick={onClose}>
            <X size={14} />
          </button>
        </div>
      </div>

      {/* Live Viewfinder */}
      <div style={{ flex: 1, position: "relative", overflow: "hidden", background: "#000", display: "flex", alignItems: "center", justifyContent: "center" }}>
        {!camErr ? (
          <video ref={videoRef} playsInline muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        ) : (
          <div style={{ padding: 20, textAlign: "center", color: "#94a3b8", fontSize: 13 }}>{camErr}</div>
        )}

        {/* Stark Reticle Overlay */}
        <div
          style={{
            position: "absolute",
            width: 210,
            height: 210,
            border: `1.5px solid ${accent}88`,
            borderRadius: 18,
            boxShadow: `0 0 28px ${accent}33`,
            pointerEvents: "none",
          }}
        />

        {answer && (
          <div
            style={{
              position: "absolute",
              left: 12,
              right: 12,
              bottom: 12,
              maxHeight: "42%",
              overflowY: "auto",
              padding: "10px 14px",
              borderRadius: 14,
              background: "rgba(2, 10, 18, 0.9)",
              border: `1px solid ${accent}66`,
              color: "#f8fafc",
              fontSize: 13,
              lineHeight: 1.48,
            }}
          >
            {answer}
          </div>
        )}
      </div>

      {/* Bottom Controls */}
      <div style={{ padding: "10px 12px 14px", background: "rgba(2, 10, 18, 0.96)", display: "flex", flexDirection: "column", gap: 8 }}>
        <div style={{ display: "flex", gap: 6, overflowX: "auto" }}>
          {PRESETS.map((p) => (
            <button
              key={p.id}
              type="button"
              className="hud-btn"
              style={{ padding: "6px 10px", fontSize: 10.5, borderRadius: 999, whiteSpace: "nowrap", flexShrink: 0 }}
              disabled={busy}
              onClick={() => captureFromVideo(p.prompt)}
            >
              {p.lbl}
            </button>
          ))}
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <input
            className="hud-input"
            style={{ flex: 1, padding: "8px 10px", fontSize: 12 }}
            placeholder="İstersen özel soru yaz (ör. bunu özetle)..."
            value={customPrompt}
            onChange={(e) => setCustomPrompt(e.target.value)}
          />
          <button
            type="button"
            className="hud-btn active"
            style={{ padding: "8px 12px", borderRadius: 999 }}
            disabled={busy || Boolean(camErr)}
            onClick={() => captureFromVideo(customPrompt.trim() || PRESETS[0].prompt)}
          >
            {busy ? <Sparkles size={14} /> : <Camera size={14} />} {busy ? "..." : "Tara"}
          </button>
          <label className="hud-btn emerald" style={{ padding: "8px 10px", borderRadius: 999, cursor: "pointer" }} title="Fotoğraf Çek / Seç">
            <Upload size={14} />
            <input type="file" accept="image/*" capture="environment" style={{ display: "none" }} onChange={handleFileCapture} />
          </label>
        </div>
      </div>
    </div>
  );
}
