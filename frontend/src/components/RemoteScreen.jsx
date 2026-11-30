// language: JavaScript, file: frontend/src/components/RemoteScreen.jsx, target: React 18
import React, { useEffect, useRef, useState } from "react";
import {
  MousePointerClick,
  Keyboard,
  ArrowUp,
  ArrowDown,
  Maximize2,
  RefreshCw,
  Send,
  Wifi,
  WifiOff,
} from "lucide-react";
import { getStoredToken, getWsBase } from "../api.js";

export default function RemoteScreen({ compact = false }) {
  const imgRef = useRef(null);
  const wsRef = useRef(null);
  const lastUrlRef = useRef(null);

  const [connected, setConnected] = useState(false);
  const [clickMode, setClickMode] = useState("click"); // click | dblclick | rclick
  const [fps, setFps] = useState(6);
  const [quality, setQuality] = useState(55);
  const [kbText, setKbText] = useState("");
  const [tapFx, setTapFx] = useState(null);
  const [reconnectTick, setReconnectTick] = useState(0);

  useEffect(() => {
    const token = encodeURIComponent(getStoredToken());
    const url = `${getWsBase()}/ws/screen?token=${token}&fps=${fps}&quality=${quality}&scale=${compact ? 0.6 : 0.72}`;
    const ws = new WebSocket(url);
    ws.binaryType = "blob";
    wsRef.current = ws;

    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);
    ws.onerror = () => setConnected(false);

    ws.onmessage = (evt) => {
      if (!(evt.data instanceof Blob)) return;
      const objUrl = URL.createObjectURL(evt.data);
      if (imgRef.current) {
        imgRef.current.src = objUrl;
      }
      if (lastUrlRef.current) {
        URL.revokeObjectURL(lastUrlRef.current);
      }
      lastUrlRef.current = objUrl;
    };

    return () => {
      ws.close();
      if (lastUrlRef.current) {
        URL.revokeObjectURL(lastUrlRef.current);
        lastUrlRef.current = null;
      }
    };
  }, [reconnectTick]);

  // Dynamically push FPS / Quality updates without dropping WebSocket
  useEffect(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "config", fps, quality }));
    }
  }, [fps, quality]);

  const sendInput = (payload) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "input", ...payload }));
    }
  };

  const handleScreenTap = (e) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const nx = (e.clientX - rect.left) / rect.width;
    const ny = (e.clientY - rect.top) / rect.height;
    sendInput({ kind: clickMode, nx, ny });
    setTapFx({ x: `${nx * 100}%`, y: `${ny * 100}%`, id: Date.now() });
    setTimeout(() => setTapFx(null), 420);
  };

  const handleSendText = (e) => {
    e.preventDefault();
    if (!kbText.trim()) return;
    sendInput({ kind: "text", text: kbText, press_enter: true });
    setKbText("");
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8, height: "100%" }}>
      {/* Stream toolbar */}
      <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <span
            className="mono"
            style={{
              fontSize: 11,
              display: "inline-flex",
              alignItems: "center",
              gap: 5,
              color: connected ? "#10b981" : "#f43f5e",
            }}
          >
            {connected ? <Wifi size={13} /> : <WifiOff size={13} />}
            {connected ? "CANLI PC EKRANI" : "BAĞLANTI YOK"}
          </span>
          <button className="hud-btn" style={{ padding: "4px 8px" }} onClick={() => setReconnectTick((n) => n + 1)}>
            <RefreshCw size={12} />
          </button>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
          {[
            { id: "click", label: "Sol Tık" },
            { id: "dblclick", label: "Çift Tık" },
            { id: "rclick", label: "Sağ Tık" },
          ].map((m) => (
            <button
              key={m.id}
              className={`hud-btn ${clickMode === m.id ? "active" : ""}`}
              style={{ padding: "4px 8px", fontSize: 11 }}
              onClick={() => setClickMode(m.id)}
            >
              <MousePointerClick size={11} /> {m.label}
            </button>
          ))}
        </div>
      </div>

      {/* Interactive Video Frame */}
      <div
        style={{
          position: "relative",
          flex: 1,
          minHeight: compact ? 200 : 280,
          background: "#020617",
          borderRadius: 12,
          border: "1px solid rgba(0,229,255,0.28)",
          overflow: "hidden",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <img
          ref={imgRef}
          alt="PC Live Stream"
          onClick={handleScreenTap}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "contain",
            cursor: "crosshair",
            touchAction: "manipulation",
            userSelect: "none",
          }}
        />
        {tapFx && (
          <div
            style={{
              position: "absolute",
              left: tapFx.x,
              top: tapFx.y,
              width: 24,
              height: 24,
              marginLeft: -12,
              marginTop: -12,
              borderRadius: "50%",
              border: "2px solid #00e5ff",
              boxShadow: "0 0 14px #00e5ff",
              pointerEvents: "none",
            }}
          />
        )}
      </div>

      {/* Remote keyboard + hotkeys + scroll */}
      <form onSubmit={handleSendText} style={{ display: "flex", gap: 6 }}>
        <input
          className="hud-input"
          placeholder="PC'ye klavyeden yaz + Enter..."
          value={kbText}
          onChange={(e) => setKbText(e.target.value)}
          style={{ padding: "8px 10px", fontSize: 12 }}
        />
        <button type="submit" className="hud-btn active" style={{ padding: "8px 12px" }}>
          <Send size={13} />
        </button>
      </form>

      <div style={{ display: "flex", flexWrap: "wrap", gap: 5, alignItems: "center", justifyContent: "space-between" }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
          <button className="hud-btn" style={{ padding: "5px 8px", fontSize: 11 }} onClick={() => sendInput({ kind: "scroll", delta: 3 })}>
            <ArrowUp size={12} /> Yukarı
          </button>
          <button className="hud-btn" style={{ padding: "5px 8px", fontSize: 11 }} onClick={() => sendInput({ kind: "scroll", delta: -3 })}>
            <ArrowDown size={12} /> Aşağı
          </button>
          <button className="hud-btn" style={{ padding: "5px 8px", fontSize: 11 }} onClick={() => sendInput({ kind: "hotkey", keys: ["win", "d"] })}>
            Masaüstü
          </button>
          <button className="hud-btn" style={{ padding: "5px 8px", fontSize: 11 }} onClick={() => sendInput({ kind: "hotkey", keys: ["alt", "tab"] })}>
            Alt+Tab
          </button>
          <button className="hud-btn" style={{ padding: "5px 8px", fontSize: 11 }} onClick={() => sendInput({ kind: "key", key: "esc" })}>
            Esc
          </button>
          <button className="hud-btn danger" style={{ padding: "5px 8px", fontSize: 11 }} onClick={() => sendInput({ kind: "hotkey", keys: ["alt", "f4"] })}>
            Alt+F4
          </button>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 11, color: "#94a3b8" }}>
          <span className="mono">FPS:{fps}</span>
          <input
            type="range"
            min={2}
            max={12}
            value={fps}
            onChange={(e) => setFps(Number(e.target.value))}
            style={{ width: 62 }}
          />
          <span className="mono">Q:{quality}</span>
          <input
            type="range"
            min={30}
            max={80}
            value={quality}
            onChange={(e) => setQuality(Number(e.target.value))}
            style={{ width: 62 }}
          />
        </div>
      </div>
    </div>
  );
}
