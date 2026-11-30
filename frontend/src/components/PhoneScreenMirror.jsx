// language: JavaScript, file: frontend/src/components/PhoneScreenMirror.jsx, target: React 18
import React, { useEffect, useRef, useState } from "react";
import {
  Smartphone,
  Wifi,
  WifiOff,
  Home,
  ArrowLeft,
  Power,
  ArrowUp,
  ArrowDown,
  Send,
  Volume2,
  RefreshCw,
} from "lucide-react";
import { apiFetch, getStoredToken, getWsBase } from "../api.js";

const PHONE_APPS = ["whatsapp", "instagram", "youtube", "spotify", "tiktok", "discord"];

export default function PhoneScreenMirror() {
  const imgRef = useRef(null);
  const wsRef = useRef(null);
  const lastUrlRef = useRef(null);

  const [phoneLive, setPhoneLive] = useState(false);
  const [adbAddr, setAdbAddr] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [kbText, setKbText] = useState("");
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const token = encodeURIComponent(getStoredToken());
    const ws = new WebSocket(`${getWsBase()}/ws/phone-screen?token=${token}`);
    ws.binaryType = "blob";
    wsRef.current = ws;

    ws.onmessage = (evt) => {
      if (evt.data instanceof Blob) {
        setPhoneLive(true);
        const objUrl = URL.createObjectURL(evt.data);
        if (imgRef.current) imgRef.current.src = objUrl;
        if (lastUrlRef.current) URL.revokeObjectURL(lastUrlRef.current);
        lastUrlRef.current = objUrl;
      } else {
        setPhoneLive(false);
      }
    };
    ws.onclose = () => setPhoneLive(false);

    return () => {
      ws.close();
      if (lastUrlRef.current) {
        URL.revokeObjectURL(lastUrlRef.current);
        lastUrlRef.current = null;
      }
    };
  }, [tick]);

  const sendPhone = (payload) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(payload));
    }
  };

  const dragStartRef = useRef(null);

  const handlePointerDown = (e) => {
    const rect = e.currentTarget.getBoundingClientRect();
    dragStartRef.current = {
      nx: Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width)),
      ny: Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height)),
      t: Date.now(),
    };
  };

  const handlePointerUp = (e) => {
    const start = dragStartRef.current;
    dragStartRef.current = null;
    if (!start) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const nx = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    const ny = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));
    const dist = Math.hypot(nx - start.nx, ny - start.ny);
    if (dist > 0.045) {
      sendPhone({ kind: "swipe", x1: start.nx, y1: start.ny, x2: nx, y2: ny });
    } else {
      sendPhone({ kind: "tap", nx, ny });
    }
  };

  const connectWireless = async (e) => {
    e.preventDefault();
    if (!adbAddr.trim()) return;
    setStatusMsg("Bağlanıyor...");
    try {
      const r = await apiFetch("/api/phone/connect", {
        method: "POST",
        body: JSON.stringify({ address: adbAddr.trim() }),
      });
      setStatusMsg(r.stdout || r.stderr || (r.ok ? "Bağlandı!" : "Bağlanamadı"));
      setTick((t) => t + 1);
    } catch (err) {
      setStatusMsg(err.message);
    }
  };

  const sendText = (e) => {
    e.preventDefault();
    if (!kbText.trim()) return;
    sendPhone({ kind: "text", text: kbText });
    setKbText("");
  };

  return (
    <div style={{ display: "grid", gridTemplateColumns: "minmax(250px, 310px) minmax(0, 1fr)", gap: 14, height: "100%", minHeight: 0, overflow: "hidden" }}>
      {/* Phone Live Frame */}
      <div
        style={{
          background: "#020617",
          borderRadius: 24,
          border: "2px solid rgba(0, 229, 255, 0.35)",
          boxShadow: "0 0 28px rgba(0, 229, 255, 0.12)",
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
          minHeight: 0,
        }}
      >
        <div
          style={{
            padding: "8px 12px",
            borderBottom: "1px solid rgba(0,229,255,0.18)",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            fontSize: 11,
          }}
        >
          <span className="mono" style={{ display: "flex", alignItems: "center", gap: 6, color: phoneLive ? "#10b981" : "#f59e0b" }}>
            {phoneLive ? <Wifi size={13} /> : <WifiOff size={13} />}
            {phoneLive ? "TELEFON CANLI" : "ADB BEKLENİYOR"}
          </span>
          <button className="hud-btn" style={{ padding: "3px 7px" }} onClick={() => setTick((t) => t + 1)}>
            <RefreshCw size={11} />
          </button>
        </div>

        <div
          style={{
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            overflow: "hidden",
            position: "relative",
          }}
        >
          {phoneLive ? (
            <img
              ref={imgRef}
              alt="Android Live Screen"
              draggable={false}
              onPointerDown={handlePointerDown}
              onPointerUp={handlePointerUp}
              style={{ width: "100%", height: "100%", objectFit: "contain", cursor: "pointer", userSelect: "none", touchAction: "none" }}
            />
          ) : (
            <div style={{ padding: 20, textAlign: "center", color: "#94a3b8", fontSize: 12, lineHeight: 1.55 }}>
              <Smartphone size={36} color="#00e5ff" style={{ marginBottom: 10 }} />
              <div style={{ color: "#e2f1ff", fontWeight: 700, marginBottom: 6 }}>PC'den Telefon Ekranını Yönet</div>
              Telefonu USB ile tak (USB Hata Ayıklama açık) veya sağdan Kablosuz ADB IP:Port gir → telefon ekranı burada canlı açılır ve fareyle yönetirsin.
            </div>
          )}
        </div>

        {/* Native Android Nav Bar */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(4, 1fr)",
            gap: 4,
            padding: 8,
            borderTop: "1px solid rgba(0,229,255,0.18)",
          }}
        >
          <button className="hud-btn" style={{ padding: 7 }} onClick={() => sendPhone({ kind: "key", key: "back" })}>
            <ArrowLeft size={14} />
          </button>
          <button className="hud-btn active" style={{ padding: 7 }} onClick={() => sendPhone({ kind: "key", key: "home" })}>
            <Home size={14} />
          </button>
          <button className="hud-btn" style={{ padding: 7 }} onClick={() => sendPhone({ kind: "key", key: "wake" })}>
            <Power size={14} />
          </button>
          <button className="hud-btn" style={{ padding: 7 }} onClick={() => sendPhone({ kind: "key", key: "vol_up" })}>
            <Volume2 size={14} />
          </button>
        </div>
      </div>

      {/* Right Control Deck for Phone */}
      <div style={{ display: "flex", flexDirection: "column", gap: 12, justifyContent: "space-between" }}>
        <div className="hud-panel" style={{ padding: 14, display: "flex", flexDirection: "column", gap: 10 }}>
          <div className="hud-title">KABLOSUZ TELEFON BAĞLANTISI (ADB)</div>
          <form onSubmit={connectWireless} style={{ display: "flex", gap: 8 }}>
            <input
              className="hud-input mono"
              placeholder="Ör: 192.168.1.45:5555 (Geliştirici Seçenekleri → Kablosuz Hata Ayıklama)"
              value={adbAddr}
              onChange={(e) => setAdbAddr(e.target.value)}
            />
            <button type="submit" className="hud-btn active" style={{ flexShrink: 0 }}>
              Bağlan
            </button>
          </form>
          {statusMsg && <div className="mono" style={{ fontSize: 11, color: "#7dd3fc" }}>{statusMsg}</div>}
        </div>

        <div className="hud-panel" style={{ padding: 14, display: "flex", flexDirection: "column", gap: 10 }}>
          <div className="hud-title">TELEFONDA UYGULAMA AÇ & KAYDIR</div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 7 }}>
            {PHONE_APPS.map((app) => (
              <button
                key={app}
                className="hud-btn"
                style={{ textTransform: "capitalize" }}
                onClick={() => sendPhone({ kind: "app", app_name: app })}
              >
                {app}
              </button>
            ))}
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
            <button className="hud-btn" onClick={() => sendPhone({ kind: "swipe", x1: 0.5, y1: 0.72, x2: 0.5, y2: 0.25 })}>
              <ArrowDown size={13} /> Aşağı Kaydır
            </button>
            <button className="hud-btn" onClick={() => sendPhone({ kind: "swipe", x1: 0.5, y1: 0.28, x2: 0.5, y2: 0.75 })}>
              <ArrowUp size={13} /> Yukarı Kaydır
            </button>
          </div>
        </div>

        <form onSubmit={sendText} className="hud-panel" style={{ padding: 12, display: "flex", gap: 8 }}>
          <input
            className="hud-input"
            placeholder="PC klavyesinden telefona yaz..."
            value={kbText}
            onChange={(e) => setKbText(e.target.value)}
          />
          <button type="submit" className="hud-btn active">
            <Send size={14} />
          </button>
        </form>
      </div>
    </div>
  );
}
