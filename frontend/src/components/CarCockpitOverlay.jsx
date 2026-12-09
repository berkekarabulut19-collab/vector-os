// language: JavaScript, file: frontend/src/components/CarCockpitOverlay.jsx, target: React 18 + Android APK v10.0
// V.E.C.T.O.R. AUTO v2 — Auto Day/Night OLED Car Cockpit, GPS Speedometer, Speed Limit Alert, One-Tap "Yoldayım ETA" Silent SMS, Auto-Park & Drive Log
import React, { useEffect, useRef, useState } from "react";
import {
  X,
  Mic,
  Navigation,
  Fuel,
  MapPin,
  SkipForward,
  Play,
  Swords,
  MessageSquare,
  Gauge,
  Moon,
  Send,
} from "lucide-react";
import { executeClientAction, fetchStandaloneHoloRoute, speakBrowserLocal } from "../api.js";

const DRIVE_LOG_KEY = "vector_drive_history_v1";

export default function CarCockpitOverlay({ open, deviceName = "Araç Bluetooth", chip = "jarvis", onTriggerClash, onClose }) {
  const [speed, setSpeed] = useState(0);
  const [maxSpeed, setMaxSpeed] = useState(0);
  const [gForce, setGForce] = useState(0);
  const [speedLimit, setSpeedLimit] = useState(120);
  const [elapsedMin, setElapsedMin] = useState(0);
  const [nightOled, setNightOled] = useState(() => {
    const h = new Date().getHours();
    return h >= 19 || h <= 6;
  });
  const [etaModal, setEtaModal] = useState(false);
  const [etaContact, setEtaContact] = useState("");
  const [etaDest, setEtaDest] = useState("");
  const [etaBusy, setEtaBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const startRef = useRef(Date.now());
  const lastWarnRef = useRef(0);

  const accent = nightOled ? "#ff6b35" : chip === "ultron" ? "#ff2a4a" : chip === "friday" ? "#ff9f1c" : "#00e5ff";

  useEffect(() => {
    if (!open) return;
    startRef.current = Date.now();
    window.AndroidJarvis?.setKeepScreenOn?.(true);
    const onMotion = (e) => {
      const a = e.acceleration || e.accelerationIncludingGravity;
      if (!a) return;
      const mag = Math.sqrt((a.x || 0) ** 2 + (a.y || 0) ** 2 + (a.z || 0) ** 2);
      const g = e.acceleration ? mag / 9.81 : Math.abs(mag - 9.81) / 9.81;
      setGForce(Math.min(3.5, Math.round(g * 100) / 100));
    };
    window.addEventListener("devicemotion", onMotion);
    const t = setInterval(() => {
      setElapsedMin(Math.floor((Date.now() - startRef.current) / 60000));
      try {
        if (window.AndroidJarvis?.getGpsStatusJson) {
          const g = JSON.parse(window.AndroidJarvis.getGpsStatusJson());
          const sp = Math.max(0, Number(g.speed_kmh || 0));
          setSpeed(sp);
          setMaxSpeed((prev) => Math.max(prev, sp));
          if (sp > speedLimit && Date.now() - lastWarnRef.current > 20000) {
            lastWarnRef.current = Date.now();
            speakBrowserLocal(
              chip === "ultron"
                ? `Hızın ${sp} oldu lan, biraz yavaşla yoksa hurdaya çıkacağız!`
                : `Dikkat efendim, hızınız saatte ${sp} kilometreye ulaştı.`,
              null,
              null,
              chip
            );
          }
        }
      } catch {}
    }, 1000);
    return () => {
      clearInterval(t);
      window.removeEventListener("devicemotion", onMotion);
      window.AndroidJarvis?.setKeepScreenOn?.(false);
      // Persist brief drive summary on exit
      try {
        const mins = Math.max(1, Math.floor((Date.now() - startRef.current) / 60000));
        const prev = JSON.parse(localStorage.getItem(DRIVE_LOG_KEY) || "[]");
        prev.unshift({ ts: new Date().toLocaleString("tr-TR"), device: deviceName, mins, maxSpeed });
        localStorage.setItem(DRIVE_LOG_KEY, JSON.stringify(prev.slice(0, 15)));
      } catch {}
    };
  }, [open, speedLimit, chip, deviceName]);

  if (!open) return null;

  const flash = (m) => {
    setStatusMsg(m);
    setTimeout(() => setStatusMsg(""), 3200);
  };

  const handleSendEtaSms = async (e) => {
    e.preventDefault();
    if (!etaContact.trim() || !etaDest.trim() || etaBusy) return;
    setEtaBusy(true);
    const r = await fetchStandaloneHoloRoute(etaDest.trim(), "Istanbul");
    const mins = r?.ok && r.traffic_minutes ? r.traffic_minutes : 15;
    const msg = `Yoldayım, trafikle yaklaşık ${mins} dakikaya ${etaDest.trim()} tarafında olacağım.`;
    const ok = executeClientAction({ type: "sms", contact: etaContact.trim(), message: msg });
    setEtaBusy(false);
    setEtaModal(false);
    flash(ok ? `${etaContact.trim()} -> '${mins} dk ETA' sessizce yollandı!` : "Rehberde bulunamadı veya SMS izni yok");
  };

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 99,
        background: nightOled
          ? "radial-gradient(circle at 50% 40%, rgba(0,0,0,0.45), rgba(0,0,0,0.92)), url('/art/bg-car.jpg') center/cover no-repeat, #000000"
          : "radial-gradient(circle at 50% 25%, rgba(0,26,42,0.72), rgba(2,5,10,0.92)), url('/art/bg-car.jpg') center/cover no-repeat, #02050a",
        padding: 16,
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        gap: 10,
      }}
    >
      {/* Top Car Status Bar */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
        <div>
          <div className="mono" style={{ fontSize: 13, fontWeight: 800, color: accent, letterSpacing: "0.2em" }}>
            V.E.C.T.O.R. AUTO v3
          </div>
          <div style={{ fontSize: 11, color: "#94a3b8" }}>
            {deviceName} · {elapsedMin} dk · Max {maxSpeed} · {gForce.toFixed(2)}G
          </div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
          <button
            className={`hud-btn ${nightOled ? "active" : ""}`}
            style={{ padding: "6px 8px", fontSize: 10 }}
            onClick={() => setNightOled((v) => !v)}
            title="Gece OLED Modu"
          >
            <Moon size={12} /> {nightOled ? "OLED" : "Gündüz"}
          </button>
          <button
            className="hud-btn"
            style={{ padding: "6px 8px", fontSize: 10 }}
            onClick={() => setSpeedLimit((l) => (l >= 140 ? 90 : l + 10))}
          >
            <Gauge size={12} /> {speedLimit}
          </button>
          <button className="hud-btn danger" style={{ padding: "6px 9px" }} onClick={onClose}>
            <X size={15} />
          </button>
        </div>
      </div>

      {/* Giant Neon GPS Speedometer */}
      <div style={{ textAlign: "center", padding: "2px 0" }}>
        <div
          className="mono"
          style={{
            fontSize: "clamp(56px, 16vw, 86px)",
            fontWeight: 900,
            lineHeight: 1,
            color: speed > speedLimit ? "#ff2a4a" : nightOled ? "#ffd1b3" : "#ffffff",
            textShadow: `0 0 28px ${speed > speedLimit ? "rgba(255,42,74,0.8)" : accent}`,
          }}
        >
          {speed}
        </div>
        <div className="mono" style={{ fontSize: 11, letterSpacing: "0.28em", color: accent, marginTop: 4 }}>
          KM/H · {new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" })}
        </div>
        {statusMsg && (
          <div className="hud-badge ok" style={{ marginTop: 8, display: "inline-flex" }}>
            {statusMsg}
          </div>
        )}
      </div>

      {/* Quick ETA Silent SMS Drawer */}
      {etaModal && (
        <form onSubmit={handleSendEtaSms} className="hud-panel" style={{ padding: 10, display: "flex", flexDirection: "column", gap: 6 }}>
          <div className="mono" style={{ fontSize: 10, color: accent }}>CANLI ETA İLE "YOLDAYIM" SESSİZ SMS</div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
            <input className="hud-input" style={{ fontSize: 12, padding: 7 }} placeholder="Kişi (ör. Annem)" value={etaContact} onChange={(e) => setEtaContact(e.target.value)} />
            <input className="hud-input" style={{ fontSize: 12, padding: 7 }} placeholder="Hedef (ör. Kadıköy)" value={etaDest} onChange={(e) => setEtaDest(e.target.value)} />
          </div>
          <div style={{ display: "flex", gap: 6 }}>
            <button type="submit" className="hud-btn emerald" style={{ flex: 1, padding: 8, fontSize: 11.5 }} disabled={etaBusy}>
              <Send size={13} /> {etaBusy ? "Hesaplanıyor..." : "Sessizce Gönder"}
            </button>
            <button type="button" className="hud-btn" style={{ padding: 8 }} onClick={() => setEtaModal(false)}>İptal</button>
          </div>
        </form>
      )}

      {/* Giant Hands-Free Cockpit Controls */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 9, flex: 1, maxHeight: 370 }}>
        <button className="hud-btn active" style={{ fontSize: 13, flexDirection: "column", gap: 5 }} onClick={() => window.AndroidJarvis?.startNativeVoice?.()}>
          <Mic size={22} /> SESLİ KOMUT
        </button>
        <button className="hud-btn emerald" style={{ fontSize: 13, flexDirection: "column", gap: 5 }} onClick={() => setEtaModal((v) => !v)}>
          <Send size={22} /> YOLDAYIM (ETA)
        </button>
        <button
          className="hud-btn"
          style={{ fontSize: 12.5, flexDirection: "column", gap: 5 }}
          onClick={() => {
            executeClientAction({ type: "navigation", destination: "en yakın benzin istasyonu" });
            flash("En yakın benzin istasyonuna rota açıldı");
          }}
        >
          <Fuel size={21} /> YAKIN BENZİNLİK
        </button>
        <button
          className="hud-btn"
          style={{ fontSize: 12.5, flexDirection: "column", gap: 5 }}
          onClick={() => {
            const ok = window.AndroidJarvis?.navigateToParkedCar?.();
            flash(ok ? "Park edilen arabaya rota başlatıldı!" : "Kayıtlı park yeri yok");
          }}
        >
          <Navigation size={21} /> ARABAMI BUL
        </button>
        <button
          className="hud-btn"
          style={{ fontSize: 12, gap: 7 }}
          onClick={() => {
            window.AndroidJarvis?.sendPhoneMediaKey?.("play_pause");
            flash("Müzik Oynat / Durdur");
          }}
        >
          <Play size={17} /> OYNAT / DUR
        </button>
        <button
          className="hud-btn"
          style={{ fontSize: 12, gap: 7 }}
          onClick={() => {
            window.AndroidJarvis?.sendPhoneMediaKey?.("next");
            flash("Sonraki şarkı");
          }}
        >
          <SkipForward size={17} /> SONRAKİ
        </button>
        <button
          className="hud-btn"
          style={{ fontSize: 12, gap: 7 }}
          onClick={() => {
            const ok = window.AndroidJarvis?.saveParkingSpotNow?.();
            flash(ok ? "Park yeri GPS pini kaydedildi!" : "GPS bekleniyor...");
          }}
        >
          <MapPin size={17} /> PARK KAYDET
        </button>
        <button className="hud-btn ultron" style={{ fontSize: 12, gap: 7 }} onClick={() => onTriggerClash?.()}>
          <Swords size={17} /> YOL KAPIŞMASI
        </button>
      </div>
    </div>
  );
}
