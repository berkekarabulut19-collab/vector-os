// language: JavaScript, file: frontend/src/components/PcControlCenter.jsx, target: React 18
// Live PC Task Manager, Window Switcher, Clipboard Sync & One-Click Hotkey Deck
import React, { useCallback, useEffect, useState } from "react";
import { Cpu, Layers, Clipboard, RefreshCw, XCircle, Focus, ShieldCheck, Camera, Send } from "lucide-react";
import { executeDirectTool } from "../api.js";

const HOTKEYS = [
  { label: "Alt+Tab", keys: ["alt", "tab"] },
  { label: "Masaüstü", keys: ["win", "d"] },
  { label: "Kopyala", keys: ["ctrl", "c"] },
  { label: "Yapıştır", keys: ["ctrl", "v"] },
  { label: "Geri Al", keys: ["ctrl", "z"] },
  { label: "Kapat (Alt+F4)", keys: ["alt", "f4"] },
];

export default function PcControlCenter({ onToast }) {
  const [procs, setProcs] = useState([]);
  const [windows, setWindows] = useState([]);
  const [clipText, setClipText] = useState("");
  const [newClip, setNewClip] = useState("");
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const [pRes, wRes, cRes] = await Promise.all([
        executeDirectTool("top_processes", {}),
        executeDirectTool("list_windows", {}),
        executeDirectTool("read_clipboard", {}),
      ]);
      setProcs(pRes?.result?.processes || []);
      setWindows(wRes?.result?.windows || []);
      setClipText(cRes?.result?.text || "");
    } catch {}
    setLoading(false);
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const killProc = async (name) => {
    const r = await executeDirectTool("close_app", { name: name.replace(/\.exe$/i, "") });
    onToast?.(r?.result?.ok ? `${name} sonlandırıldı` : r?.result?.error || "Kapatılamadı");
    refresh();
  };

  const focusWin = async (title) => {
    await executeDirectTool("focus_window", { title });
    onToast?.(`Öne getirildi: ${title.slice(0, 32)}`);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div className="hud-title">
          <Cpu size={13} /> CANLI PC KONTROL MERKEZİ
        </div>
        <button className="hud-btn" style={{ padding: "4px 8px", fontSize: 10.5 }} onClick={refresh} disabled={loading}>
          <RefreshCw size={11} /> Yenile
        </button>
      </div>

      {/* One-Click Hotkeys + Utility */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 5 }}>
        {HOTKEYS.map((hk) => (
          <button
            key={hk.label}
            className="hud-btn"
            style={{ padding: "6px 5px", fontSize: 10.5 }}
            onClick={async () => {
              await executeDirectTool("press_hotkey", { keys: hk.keys });
              onToast?.(`Gönderildi: ${hk.label}`);
            }}
          >
            {hk.label}
          </button>
        ))}
        <button
          className="hud-btn"
          style={{ padding: "6px 5px", fontSize: 10.5 }}
          onClick={async () => {
            await executeDirectTool("capture_screenshot", {});
            onToast?.("Ekran görüntüsü kaydedildi");
          }}
        >
          <Camera size={11} /> SS Al
        </button>
        <button
          className="hud-btn emerald"
          style={{ padding: "6px 5px", fontSize: 10.5, gridColumn: "span 2" }}
          onClick={async () => {
            const r = await executeDirectTool("cleanup_temp", {});
            onToast?.(`Temizlik: ${r?.result?.freed_mb ?? 0} MB yer açıldı`);
          }}
        >
          <ShieldCheck size={11} /> Gereksizleri Temizle
        </button>
      </div>

      {/* Live Task Killer */}
      <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
        <div className="hud-title" style={{ fontSize: 10 }}>
          EN ÇOK RAM KULLANAN SÜREÇLER
        </div>
        <div className="scroll-thin" style={{ maxHeight: 145, display: "flex", flexDirection: "column", gap: 4 }}>
          {procs.slice(0, 7).map((p, idx) => (
            <div
              key={`${p.name}-${idx}`}
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: 6,
                padding: "5px 8px",
                borderRadius: 4,
                background: "rgba(0,0,0,0.28)",
                border: "1px solid var(--border-hud)",
                fontSize: 11,
              }}
            >
              <span className="mono" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                {p.name}
              </span>
              <div style={{ display: "flex", alignItems: "center", gap: 6, flexShrink: 0 }}>
                <span className="mono" style={{ fontSize: 10, color: "var(--text-dim)" }}>
                  %{p.ram_pct}
                </span>
                <button
                  className="hud-btn danger"
                  style={{ padding: "2px 6px", fontSize: 10 }}
                  onClick={() => killProc(p.name)}
                  title="Süreci Sonlandır"
                >
                  <XCircle size={11} />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Open Windows Switcher */}
      <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
        <div className="hud-title" style={{ fontSize: 10 }}>
          <Layers size={11} /> AÇIK PENCERELER ({windows.length})
        </div>
        <div className="scroll-thin" style={{ maxHeight: 115, display: "flex", flexDirection: "column", gap: 4 }}>
          {windows.slice(0, 8).map((w, i) => (
            <button
              key={i}
              className="hud-btn"
              style={{ padding: "5px 8px", justifyContent: "space-between", fontSize: 11, width: "100%" }}
              onClick={() => focusWin(w)}
            >
              <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{w}</span>
              <Focus size={11} style={{ flexShrink: 0 }} />
            </button>
          ))}
        </div>
      </div>

      {/* Live Clipboard */}
      <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
        <div className="hud-title" style={{ fontSize: 10 }}>
          <Clipboard size={11} /> CANLI PANO
        </div>
        <div className="mono" style={{ fontSize: 10.5, color: "var(--text-dim)", padding: "5px 8px", background: "rgba(0,0,0,0.3)", borderRadius: 4, maxHeight: 42, overflow: "hidden", textOverflow: "ellipsis" }}>
          {clipText || "(Pano boş)"}
        </div>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!newClip.trim()) return;
            await executeDirectTool("write_clipboard", { text: newClip });
            setClipText(newClip);
            setNewClip("");
            onToast?.("PC panosuna kopyalandı");
          }}
          style={{ display: "flex", gap: 5 }}
        >
          <input
            className="hud-input"
            style={{ padding: "5px 8px", fontSize: 11 }}
            placeholder="PC panosuna metin yolla..."
            value={newClip}
            onChange={(e) => setNewClip(e.target.value)}
          />
          <button type="submit" className="hud-btn active" style={{ padding: "5px 8px" }}>
            <Send size={11} />
          </button>
        </form>
      </div>
    </div>
  );
}
