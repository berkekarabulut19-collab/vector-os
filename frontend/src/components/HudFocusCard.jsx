// language: JavaScript, file: frontend/src/components/HudFocusCard.jsx, target: React 18
// Ultra-Quality Stark Hologram Projection Card (Directions, Live Traffic, Code Execution, Messaging, Vision, Telemetry, Weather)
import React from "react";
import {
  Cpu,
  CloudSun,
  DollarSign,
  Eye,
  Brain,
  Terminal,
  Bell,
  X,
  CheckCircle2,
  AlertTriangle,
  Navigation,
  Car,
  MessageSquare,
  Code2,
  ExternalLink,
} from "lucide-react";

export default function HudFocusCard({ card, onDismiss }) {
  if (!card) return null;
  const { tool, result } = card;
  const ok = result?.ok !== false;

  let icon = <Terminal size={15} color="var(--cyan)" />;
  let title = (tool || "SİSTEM").toUpperCase();
  let body = null;

  if (tool === "get_directions" && result && ok) {
    icon = <Navigation size={15} color="var(--cyan)" />;
    title = `ROTA HOLOGRAMI · ${(result.destination || "").toUpperCase()}`;
    const lvlColor = result.traffic_level === "YOĞUN" ? "#ff3b52" : result.traffic_level === "ORTA" ? "#ffaa00" : "#00ff88";
    body = (
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: 8 }}>
          <div>
            <span className="mono" style={{ fontSize: 26, fontWeight: 800, color: "#fff" }}>
              {result.traffic_minutes || result.base_minutes || "--"} dk
            </span>
            <span className="mono" style={{ fontSize: 12, color: "var(--text-dim)", marginLeft: 8 }}>
              {result.distance_km ? `${result.distance_km} km` : ""}
            </span>
          </div>
          <span
            className="mono"
            style={{
              fontSize: 9.5,
              fontWeight: 800,
              padding: "3px 7px",
              borderRadius: 4,
              color: lvlColor,
              border: `1px solid ${lvlColor}`,
              background: "rgba(0,0,0,0.45)",
            }}
          >
            TRAFİK: {result.traffic_level || "NORMAL"}
          </span>
        </div>
        <div style={{ fontSize: 11.5, color: "var(--text-main)", lineHeight: 1.4 }}>
          {result.address || result.summary}
        </div>
        {result.maps_url && (
          <a
            href={result.maps_url}
            target="_blank"
            rel="noreferrer"
            className="hud-btn active"
            style={{ padding: "5px 10px", fontSize: 10.5, justifyContent: "center", textDecoration: "none" }}
          >
            <ExternalLink size={12} /> Canlı Yol Tarifi & Trafiği Aç
          </a>
        )}
      </div>
    );
  } else if (tool === "get_traffic" && result && ok) {
    icon = <Car size={15} color="var(--cyan)" />;
    title = `TRAFİK RADARI · ${(result.location || "").toUpperCase()}`;
    const pct = Number(result.congestion_percent || 30);
    const lvlColor = result.traffic_level === "YOĞUN" ? "#ff3b52" : result.traffic_level === "ORTA" ? "#ffaa00" : "#00ff88";
    body = (
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <span className="mono" style={{ fontSize: 22, fontWeight: 800, color: lvlColor }}>
            {result.traffic_level} (%{pct})
          </span>
        </div>
        <div style={{ height: 6, background: "rgba(255,255,255,0.08)", borderRadius: 3, overflow: "hidden" }}>
          <div style={{ width: `${pct}%`, height: "100%", background: lvlColor, boxShadow: `0 0 12px ${lvlColor}` }} />
        </div>
        <div style={{ fontSize: 11.5, color: "var(--text-main)" }}>{result.summary}</div>
        {result.maps_url && (
          <a
            href={result.maps_url}
            target="_blank"
            rel="noreferrer"
            className="hud-btn active"
            style={{ padding: "5px 10px", fontSize: 10.5, justifyContent: "center", textDecoration: "none" }}
          >
            <ExternalLink size={12} /> Canlı Trafik Katmanını Aç
          </a>
        )}
      </div>
    );
  } else if ((tool === "send_whatsapp" || tool === "discord_send_message") && result) {
    icon = <MessageSquare size={15} color="#00ff88" />;
    title = tool === "send_whatsapp" ? "WHATSAPP MESAJ HOLOGRAMI" : "DISCORD MESAJ HOLOGRAMI";
    body = (
      <div style={{ display: "flex", flexDirection: "column", gap: 5, fontSize: 12 }}>
        <div className="mono" style={{ color: "var(--cyan)", fontSize: 11 }}>
          ALICI: {result.contact || result.target || "Bilinmiyor"}
        </div>
        <div style={{ color: "#fff", background: "rgba(255,255,255,0.05)", padding: "6px 8px", borderRadius: 4 }}>
          "{result.message || ""}"
        </div>
        <div className="mono" style={{ fontSize: 10, color: result.needs_phone ? "#ffaa00" : "#00ff88" }}>
          {result.needs_phone ? "NUMARA GEREKLİ — REHBERDE BULUNAMADI" : "MESAJ İLETİMİ TETİKLENDİ"}
        </div>
      </div>
    );
  } else if ((tool === "create_code" || tool === "run_python" || tool === "run_powershell") && result) {
    icon = <Code2 size={15} color="var(--cyan)" />;
    title = tool === "create_code" ? "KOD ÜRETİLDİ & KAYDEDİLDİ" : "KOMUT ÇIKTISI";
    const out = result.stdout || result.run?.stdout || result.path || result.error || "Tamamlandı.";
    body = (
      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
        {result.path && (
          <div className="mono" style={{ fontSize: 10, color: "var(--cyan)", wordBreak: "break-all" }}>
            {result.path}
          </div>
        )}
        <pre
          className="mono"
          style={{
            margin: 0,
            padding: "6px 8px",
            borderRadius: 4,
            background: "rgba(0,0,0,0.45)",
            color: "#e2e8f0",
            fontSize: 11,
            maxHeight: 90,
            overflow: "auto",
            whiteSpace: "pre-wrap",
          }}
        >
          {String(out).slice(0, 260)}
        </pre>
      </div>
    );
  } else if (tool === "system_stats" && result) {
    icon = <Cpu size={15} color="var(--cyan)" />;
    title = "SİSTEM TELEMETRİSİ";
    body = (
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginTop: 4 }}>
        <MetricBar label="CPU" value={Math.round(result.cpu_percent || 0)} unit="%" />
        <MetricBar label="RAM" value={Math.round(result.ram_percent || 0)} unit="%" />
        <MetricBar label="DİSK" value={Math.round(result.disk_percent || 0)} unit="%" />
        <div style={{ fontSize: 11, color: "var(--text-dim)" }}>
          SAAT <div className="mono" style={{ fontSize: 14, color: "#fff", fontWeight: 700 }}>{result.time || "--:--"}</div>
        </div>
      </div>
    );
  } else if ((tool === "get_weather" || tool === "daily_briefing") && result) {
    icon = <CloudSun size={15} color="var(--cyan)" />;
    const w = result.weather || result;
    title = `HAVA DURUMU · ${(w.city || "KONUM").toUpperCase()}`;
    body = (
      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
        <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
          <span className="mono" style={{ fontSize: 28, fontWeight: 800, color: "#fff" }}>
            {w.temp_c ?? "--"}°C
          </span>
          <span style={{ fontSize: 12, color: "var(--text-dim)" }}>
            Nem %{w.humidity ?? "--"} · Rüzgar {w.wind_kmh ?? "--"} km/s
          </span>
        </div>
        {result.summary && <div style={{ fontSize: 11.5, color: "var(--text-main)", lineHeight: 1.4 }}>{result.summary}</div>}
      </div>
    );
  } else if (tool === "get_currency" && result) {
    icon = <DollarSign size={15} color="var(--cyan)" />;
    title = `CANLI DÖVİZ · ${result.base || "USD"}`;
    body = (
      <div className="mono" style={{ fontSize: 24, fontWeight: 800, color: "#fff" }}>
        1 {result.base || "USD"} = {result.TRY || "--"} ₺
      </div>
    );
  } else if (tool === "analyze_screen" && result) {
    icon = <Eye size={15} color="var(--cyan)" />;
    title = "EKRAN GÖRÜŞÜ ANALİZİ";
    body = (
      <div style={{ fontSize: 12, color: "var(--text-main)", lineHeight: 1.45 }}>
        {result.reply || result.error || "Ekran analiz edildi."}
      </div>
    );
  } else if ((tool === "remember_fact" || tool === "forget_fact" || tool === "add_note") && result) {
    icon = <Brain size={15} color="var(--cyan)" />;
    title = tool === "add_note" ? "NOT KAYDEDİLDİ" : "KALICI HAFIZA";
    body = <div style={{ fontSize: 12, color: "var(--text-main)" }}>{result.message || (ok ? "Kayıt tamamlandı." : result.error)}</div>;
  } else if (tool === "set_reminder" && result) {
    icon = <Bell size={15} color="var(--cyan)" />;
    title = "HATIRLATICI KURULDU";
    body = <div style={{ fontSize: 12, color: "var(--text-main)" }}>{result.message || "Zamanlayıcı aktif."}</div>;
  } else {
    icon = ok ? <CheckCircle2 size={15} color="#00ff88" /> : <AlertTriangle size={15} color="#ff5566" />;
    const detail =
      result?.launched ||
      result?.opened_in_app ||
      result?.stdout ||
      result?.url ||
      result?.error ||
      (ok ? "Görev başarıyla tamamlandı." : "İşlem tamamlanamadı.");
    body = (
      <div className="mono" style={{ fontSize: 11.5, color: "var(--text-main)", wordBreak: "break-word", maxHeight: 74, overflow: "hidden" }}>
        {String(detail).slice(0, 180)}
      </div>
    );
  }

  return (
    <div
      style={{
        position: "absolute",
        top: 12,
        left: "50%",
        transform: "translateX(-50%)",
        width: 380,
        maxWidth: "calc(100% - 24px)",
        padding: "14px 16px",
        zIndex: 28,
        borderRadius: 8,
        background: "linear-gradient(155deg, rgba(4, 16, 22, 0.90), rgba(2, 8, 12, 0.94))",
        backdropFilter: "blur(18px)",
        border: `1.5px solid ${ok ? "var(--cyan)" : "rgba(255, 68, 85, 0.65)"}`,
        boxShadow: "0 0 36px var(--accent-glow), inset 0 0 22px var(--accent-glow), 0 14px 36px rgba(0,0,0,0.65)",
        animation: "hudCardIn 0.28s cubic-bezier(0.22, 1, 0.36, 1)",
        overflow: "hidden",
      }}
    >
      {/* Stark Hologram 4-Corner Brackets */}
      <span style={{ position: "absolute", top: 4, left: 4, width: 10, height: 10, borderTop: "2px solid var(--cyan)", borderLeft: "2px solid var(--cyan)" }} />
      <span style={{ position: "absolute", top: 4, right: 4, width: 10, height: 10, borderTop: "2px solid var(--cyan)", borderRight: "2px solid var(--cyan)" }} />
      <span style={{ position: "absolute", bottom: 4, left: 4, width: 10, height: 10, borderBottom: "2px solid var(--cyan)", borderLeft: "2px solid var(--cyan)" }} />
      <span style={{ position: "absolute", bottom: 4, right: 4, width: 10, height: 10, borderBottom: "2px solid var(--cyan)", borderRight: "2px solid var(--cyan)" }} />

      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 9 }}>
        <div className="hud-title" style={{ gap: 7, letterSpacing: "0.18em" }}>
          {icon} {title}
        </div>
        <button
          type="button"
          onClick={onDismiss}
          style={{ background: "transparent", border: "none", color: "var(--text-dim)", cursor: "pointer", padding: 2 }}
        >
          <X size={14} />
        </button>
      </div>
      {body}
    </div>
  );
}

function MetricBar({ label, value, unit }) {
  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 10.5, color: "var(--text-dim)", marginBottom: 3 }}>
        <span>{label}</span>
        <span className="mono" style={{ color: "#fff", fontWeight: 700 }}>{value}{unit}</span>
      </div>
      <div style={{ height: 5, background: "rgba(255,255,255,0.08)", borderRadius: 3, overflow: "hidden" }}>
        <div style={{ width: `${Math.min(100, Math.max(0, value))}%`, height: "100%", background: "var(--cyan)", transition: "width 0.3s ease" }} />
      </div>
    </div>
  );
}
