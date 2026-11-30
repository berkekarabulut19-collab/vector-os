// language: JavaScript, file: frontend/src/components/TelemetryPanel.jsx, target: React 18
import React from "react";
import { Activity, Cpu, HardDrive, Network, Monitor } from "lucide-react";

function RadialGauge({ label, value = 0, sub = "", color = "#00e5ff" }) {
  const pct = Math.max(0, Math.min(100, Number(value) || 0));
  const r = 28;
  const circ = 2 * Math.PI * r;
  const dash = circ - (pct / 100) * circ;

  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 4 }}>
      <div style={{ position: "relative", width: 72, height: 72 }}>
        <svg width="72" height="72" viewBox="0 0 72 72">
          <circle cx="36" cy="36" r={r} fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="5" />
          <circle
            cx="36"
            cy="36"
            r={r}
            fill="none"
            stroke={color}
            strokeWidth="5"
            strokeLinecap="round"
            strokeDasharray={circ}
            strokeDashoffset={dash}
            transform="rotate(-90 36 36)"
            style={{ transition: "stroke-dashoffset 0.5s ease" }}
          />
        </svg>
        <div
          className="mono"
          style={{
            position: "absolute",
            inset: 0,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontSize: 13,
            fontWeight: 700,
            color: "#f1f5f9",
          }}
        >
          {Math.round(pct)}%
        </div>
      </div>
      <div style={{ fontSize: 11, fontWeight: 700, color: "#94a3b8", letterSpacing: "0.08em" }}>{label}</div>
      {sub && <div className="mono" style={{ fontSize: 10, color: "#64748b" }}>{sub}</div>}
    </div>
  );
}

export default function TelemetryPanel({ telemetry }) {
  const t = telemetry || {};
  return (
    <div className="hud-panel" style={{ padding: 14, display: "flex", flexDirection: "column", gap: 12 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div className="hud-title">
          <Activity size={14} /> SİSTEM TELEMETRİSİ
        </div>
        <span className="mono" style={{ fontSize: 11, color: "#38bdf8" }}>
          {t.time || "--:--:--"}
        </span>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 6 }}>
        <RadialGauge
          label="CPU"
          value={t.cpu_percent}
          sub={t.cpu_cores ? `${t.cpu_cores} Çek.` : ""}
          color="#00e5ff"
        />
        <RadialGauge
          label="RAM"
          value={t.ram_percent}
          sub={t.ram_total_gb ? `${t.ram_used_gb}/${t.ram_total_gb}G` : ""}
          color="#38bdf8"
        />
        <RadialGauge
          label="DİSK"
          value={t.disk_percent}
          sub={t.disk_free_gb ? `${t.disk_free_gb}G Boş` : ""}
          color="#10b981"
        />
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "1fr 1fr",
          gap: 8,
          paddingTop: 8,
          borderTop: "1px solid rgba(0,229,255,0.12)",
          fontSize: 11,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 6, color: "#94a3b8" }}>
          <Network size={13} color="#00e5ff" />
          <span className="mono">
            ↓{t.net_rx_kbps ?? 0} ↑{t.net_tx_kbps ?? 0} KB/s
          </span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 6, color: "#94a3b8", justifyContent: "flex-end" }}>
          <Cpu size={13} color="#38bdf8" />
          <span className="mono">{t.uptime_minutes ?? 0} dk aktif</span>
        </div>
      </div>

      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 6,
          background: "rgba(0, 229, 255, 0.06)",
          border: "1px solid rgba(0, 229, 255, 0.14)",
          borderRadius: 8,
          padding: "6px 10px",
          fontSize: 11,
          color: "#cbd5e1",
          overflow: "hidden",
        }}
      >
        <Monitor size={13} color="#00e5ff" style={{ flexShrink: 0 }} />
        <span style={{ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
          {t.active_window || "Masaüstü"}
        </span>
      </div>
    </div>
  );
}
