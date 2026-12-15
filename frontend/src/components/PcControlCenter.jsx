// language: JavaScript, file: frontend/src/components/PcControlCenter.jsx, target: React 18
// 4-Tab Pro PC Deck: Process Killer + Window Snapper + Media/12 Hotkeys/Power + Clipboard History & App/URL Launcher
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Cpu,
  Layers,
  Clipboard,
  RefreshCw,
  XCircle,
  Focus,
  ShieldCheck,
  Camera,
  Send,
  Play,
  SkipBack,
  SkipForward,
  VolumeX,
  Lock,
  Moon,
  Power,
  RotateCcw,
  Globe,
  AppWindow,
  Monitor,
  Zap,
  Terminal,
  Upload,
  Download,
} from "lucide-react";
import { executeDirectTool, getApiUrl, getStoredToken } from "../api.js";
import { UNIVERSAL_FILE_ACCEPT, uploadFileToWorkspace } from "../utils/fileIntake.js";

const CLIP_HISTORY_KEY = "vector_apex_pc_clip_hist";

const PRO_HOTKEYS = [
  { label: "Alt+Tab", keys: ["alt", "tab"] },
  { label: "Masaüstü", keys: ["win", "d"] },
  { label: "Sola Yasla", keys: ["win", "left"] },
  { label: "Sağa Yasla", keys: ["win", "right"] },
  { label: "Ekran Kes", keys: ["win", "shift", "s"] },
  { label: "Görev Yön.", keys: ["ctrl", "shift", "esc"] },
  { label: "Dosya Gez.", keys: ["win", "e"] },
  { label: "Kopyala", keys: ["ctrl", "c"] },
  { label: "Yapıştır", keys: ["ctrl", "v"] },
  { label: "Geri Al", keys: ["ctrl", "z"] },
  { label: "Kilitle", keys: ["win", "l"] },
  { label: "Kapat F4", keys: ["alt", "f4"] },
];

export default function PcControlCenter({ onToast, onOpenScreen }) {
  const [subTab, setSubTab] = useState("procs"); // procs | windows | deck | quick
  const [procs, setProcs] = useState([]);
  const [windows, setWindows] = useState([]);
  const [clipText, setClipText] = useState("");
  const [clipHistory, setClipHistory] = useState(() => {
    try {
      const d = JSON.parse(localStorage.getItem(CLIP_HISTORY_KEY) || "[]");
      return Array.isArray(d) ? d : [];
    } catch {
      return [];
    }
  });
  const [newClip, setNewClip] = useState("");
  const [procFilter, setProcFilter] = useState("");
  const [winFilter, setWinFilter] = useState("");
  const [launchApp, setLaunchApp] = useState("");
  const [launchUrl, setLaunchUrl] = useState("");
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [confirmPower, setConfirmPower] = useState("");
  const [loading, setLoading] = useState(false);
  const [shellCmd, setShellCmd] = useState("");
  const [shellOut, setShellOut] = useState("");
  const [shellBusy, setShellBusy] = useState(false);
  const pcUploadRef = useRef(null);

  const pushClipHistory = useCallback((text) => {
    const clean = String(text || "").trim();
    if (!clean) return;
    setClipHistory((prev) => {
      const next = [clean, ...prev.filter((x) => x !== clean)].slice(0, 8);
      try {
        localStorage.setItem(CLIP_HISTORY_KEY, JSON.stringify(next));
      } catch {}
      return next;
    });
  }, []);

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
      const c = cRes?.result?.text || "";
      setClipText(c);
      if (c) pushClipHistory(c);
    } catch {}
    setLoading(false);
  }, [pushClipHistory]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  useEffect(() => {
    if (!autoRefresh) return;
    const id = setInterval(refresh, 5000);
    return () => clearInterval(id);
  }, [autoRefresh, refresh]);

  const killProc = async (name) => {
    const r = await executeDirectTool("close_app", { name: name.replace(/\.exe$/i, "") });
    onToast?.(r?.result?.ok ? `${name} sonlandırıldı` : r?.result?.error || "Kapatılamadı");
    refresh();
  };

  const focusWin = async (title) => {
    await executeDirectTool("focus_window", { title });
    onToast?.(`Öne getirildi: ${title.slice(0, 32)}`);
  };

  const snapWindow = async (title, sideKeys) => {
    await executeDirectTool("focus_window", { title });
    setTimeout(async () => {
      await executeDirectTool("press_hotkey", { keys: sideKeys });
      onToast?.(`Pencere yaslandı: ${title.slice(0, 24)}`);
    }, 150);
  };

  const filteredProcs = useMemo(() => {
    const q = procFilter.trim().toLowerCase();
    return q ? procs.filter((p) => String(p.name || "").toLowerCase().includes(q)) : procs;
  }, [procs, procFilter]);

  const filteredWins = useMemo(() => {
    const q = winFilter.trim().toLowerCase();
    return q ? windows.filter((w) => String(w || "").toLowerCase().includes(q)) : windows;
  }, [windows, winFilter]);

  const sendClipToPc = async (txt) => {
    const clean = String(txt || "").trim();
    if (!clean) return;
    await executeDirectTool("write_clipboard", { text: clean });
    setClipText(clean);
    pushClipHistory(clean);
    onToast?.("PC panosuna kopyalandı");
  };

  const handlePower = async (action, label, needsConfirm = false) => {
    if (needsConfirm && confirmPower !== action) {
      setConfirmPower(action);
      onToast?.(`Onay için '${label}' butonuna tekrar bas`);
      setTimeout(() => setConfirmPower(""), 4000);
      return;
    }
    setConfirmPower("");
    await executeDirectTool("power_control", { action });
    onToast?.(`Güç komutu: ${label}`);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 9 }}>
      {/* Header + Auto Refresh */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
        <div className="hud-title">
          <Cpu size={13} /> PC KOMUTA MERKEZİ
        </div>
        <div style={{ display: "flex", gap: 5 }}>
          <button
            className={`hud-btn ${autoRefresh ? "active" : ""}`}
            style={{ padding: "3px 7px", fontSize: 10 }}
            onClick={() => setAutoRefresh((v) => !v)}
            title="5 saniyede bir canlı yenile"
          >
            {autoRefresh ? "Oto: AÇIK" : "Oto"}
          </button>
          <button className="hud-btn" style={{ padding: "3px 8px", fontSize: 10 }} onClick={refresh} disabled={loading}>
            <RefreshCw size={11} /> Yenile
          </button>
        </div>
      </div>

      {/* 5 Sub-Tab Switcher (Zero-overflow mobile wrap) */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(5, minmax(0, 1fr))", gap: 4 }}>
        {[
          { id: "procs", label: "Süreç" },
          { id: "windows", label: `Pencere` },
          { id: "deck", label: "Kısayol" },
          { id: "quick", label: "Pano/Aç" },
          { id: "shell", label: "Yetki" },
        ].map((t) => (
          <button
            key={t.id}
            className={`hud-btn ${subTab === t.id ? "active" : ""}`}
            style={{ padding: "5px 3px", fontSize: 9.5, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
            onClick={() => setSubTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* TAB 1: Live Process Killer */}
      {subTab === "procs" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <input
            className="hud-input"
            style={{ padding: "5px 8px", fontSize: 11 }}
            placeholder="Süreç ara (chrome, python, discord)..."
            value={procFilter}
            onChange={(e) => setProcFilter(e.target.value)}
          />
          <div className="scroll-thin" style={{ maxHeight: 200, overflowY: "auto", display: "flex", flexDirection: "column", gap: 4 }}>
            {filteredProcs.slice(0, 12).map((p, idx) => {
              const ramPct = Number(p.ram_pct || 0);
              return (
                <div
                  key={`${p.name}-${idx}`}
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: 3,
                    padding: "5px 8px",
                    borderRadius: 5,
                    background: "rgba(0,0,0,0.3)",
                    border: "1px solid var(--border-hud)",
                    fontSize: 11,
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
                    <span className="mono" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {p.name}
                    </span>
                    <div style={{ display: "flex", alignItems: "center", gap: 6, flexShrink: 0 }}>
                      <span className="mono" style={{ fontSize: 10, color: ramPct > 12 ? "#fb7185" : "var(--cyan)" }}>
                        %{ramPct}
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
                  <div style={{ height: 3, borderRadius: 2, background: "rgba(255,255,255,0.06)", overflow: "hidden" }}>
                    <div style={{ width: `${Math.min(100, ramPct * 4)}%`, height: "100%", background: ramPct > 12 ? "#fb7185" : "var(--cyan)" }} />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* TAB 2: Window Switcher & Snap */}
      {subTab === "windows" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <div style={{ display: "flex", gap: 5 }}>
            <input
              className="hud-input"
              style={{ flex: 1, padding: "5px 8px", fontSize: 11 }}
              placeholder="Pencere ara..."
              value={winFilter}
              onChange={(e) => setWinFilter(e.target.value)}
            />
            {onOpenScreen && (
              <button className="hud-btn active" style={{ padding: "5px 8px", fontSize: 10.5 }} onClick={onOpenScreen}>
                <Monitor size={11} /> Ekran
              </button>
            )}
          </div>
          <div className="scroll-thin" style={{ maxHeight: 200, overflowY: "auto", display: "flex", flexDirection: "column", gap: 4 }}>
            {filteredWins.slice(0, 12).map((w, i) => (
              <div
                key={i}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 4,
                  padding: "4px 6px",
                  borderRadius: 5,
                  background: "rgba(0,0,0,0.28)",
                  border: "1px solid var(--border-hud)",
                }}
              >
                <button
                  className="hud-btn"
                  style={{ flex: 1, minWidth: 0, padding: "3px 6px", justifyContent: "flex-start", fontSize: 10.5, border: "none", background: "transparent" }}
                  onClick={() => focusWin(w)}
                  title="Öne Getir"
                >
                  <Focus size={10} style={{ flexShrink: 0 }} />
                  <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{w}</span>
                </button>
                <button className="hud-btn" style={{ padding: "2px 6px", fontSize: 9.5 }} onClick={() => snapWindow(w, ["win", "left"])} title="Sola Yasla">
                  ◧
                </button>
                <button className="hud-btn" style={{ padding: "2px 6px", fontSize: 9.5 }} onClick={() => snapWindow(w, ["win", "right"])} title="Sağa Yasla">
                  ◨
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 3: Media + 12 Pro Hotkeys + Maintenance & Power */}
      {subTab === "deck" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 5 }}>
            <button className="hud-btn" style={{ padding: "6px 4px", fontSize: 10 }} onClick={() => executeDirectTool("press_hotkey", { keys: ["prevtrack"] })}>
              <SkipBack size={11} /> Geri
            </button>
            <button className="hud-btn active" style={{ padding: "6px 4px", fontSize: 10 }} onClick={() => executeDirectTool("press_hotkey", { keys: ["playpause"] })}>
              <Play size={11} /> Oynat
            </button>
            <button className="hud-btn" style={{ padding: "6px 4px", fontSize: 10 }} onClick={() => executeDirectTool("press_hotkey", { keys: ["nexttrack"] })}>
              <SkipForward size={11} /> İleri
            </button>
            <button className="hud-btn" style={{ padding: "6px 4px", fontSize: 10 }} onClick={() => executeDirectTool("press_hotkey", { keys: ["volumemute"] })}>
              <VolumeX size={11} /> Sustur
            </button>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 5 }}>
            {PRO_HOTKEYS.map((hk) => (
              <button
                key={hk.label}
                className="hud-btn"
                style={{ padding: "5px 4px", fontSize: 10 }}
                onClick={async () => {
                  await executeDirectTool("press_hotkey", { keys: hk.keys });
                  onToast?.(`Gönderildi: ${hk.label}`);
                }}
              >
                {hk.label}
              </button>
            ))}
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 5 }}>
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
              style={{ padding: "6px 5px", fontSize: 10.5 }}
              onClick={async () => {
                const r = await executeDirectTool("cleanup_temp", {});
                onToast?.(`Temizlik: ${r?.result?.freed_mb ?? 0} MB açıldı`);
              }}
            >
              <ShieldCheck size={11} /> Temp Temizle
            </button>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 5 }}>
            <button className="hud-btn" style={{ padding: "5px 4px", fontSize: 10 }} onClick={() => handlePower("lock", "Kilitle")}>
              <Lock size={11} /> Kilit
            </button>
            <button className="hud-btn" style={{ padding: "5px 4px", fontSize: 10 }} onClick={() => handlePower("sleep", "Uyku")}>
              <Moon size={11} /> Uyut
            </button>
            <button className="hud-btn danger" style={{ padding: "5px 4px", fontSize: 10 }} onClick={() => handlePower("restart", "Yeniden Başlat", true)}>
              <RotateCcw size={11} /> {confirmPower === "restart" ? "Emin?" : "Reset"}
            </button>
            <button className="hud-btn danger" style={{ padding: "5px 4px", fontSize: 10 }} onClick={() => handlePower("shutdown", "Kapat", true)}>
              <Power size={11} /> {confirmPower === "shutdown" ? "Emin?" : "Kapat"}
            </button>
          </div>
        </div>
      )}

      {/* TAB 4: Live Clipboard History + Instant App/URL Launcher */}
      {subTab === "quick" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
            <div className="hud-title" style={{ fontSize: 10 }}>
              <Clipboard size={11} /> CANLI PANO & SON 8 GEÇMİŞ
            </div>
            <div className="mono" style={{ fontSize: 10.5, color: "var(--text-dim)", padding: "5px 8px", background: "rgba(0,0,0,0.3)", borderRadius: 4, maxHeight: 38, overflow: "hidden", textOverflow: "ellipsis" }}>
              {clipText || "(Pano boş)"}
            </div>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!newClip.trim()) return;
                await sendClipToPc(newClip);
                setNewClip("");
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
            {clipHistory.length > 0 && (
              <div className="scroll-thin" style={{ maxHeight: 74, overflowY: "auto", display: "flex", flexWrap: "wrap", gap: 4 }}>
                {clipHistory.map((item, idx) => (
                  <button
                    key={idx}
                    type="button"
                    className="hud-btn"
                    style={{ padding: "2px 7px", fontSize: 9.5, maxWidth: "100%", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
                    onClick={() => sendClipToPc(item)}
                    title={item}
                  >
                    {item.slice(0, 28)}
                  </button>
                ))}
              </div>
            )}
          </div>

          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!launchApp.trim()) return;
              await executeDirectTool("open_app", { name: launchApp.trim() });
              onToast?.(`Başlatılıyor: ${launchApp.trim()}`);
              setLaunchApp("");
            }}
            style={{ display: "flex", gap: 5 }}
          >
            <input
              className="hud-input"
              style={{ padding: "5px 8px", fontSize: 11 }}
              placeholder="Uygulama aç (blender, steam, cmd)..."
              value={launchApp}
              onChange={(e) => setLaunchApp(e.target.value)}
            />
            <button type="submit" className="hud-btn active" style={{ padding: "5px 8px", fontSize: 10 }}>
              <AppWindow size={11} /> Aç
            </button>
          </form>

          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!launchUrl.trim()) return;
              const u = /^https?:\/\//i.test(launchUrl.trim()) ? launchUrl.trim() : `https://${launchUrl.trim()}`;
              await executeDirectTool("open_url", { url: u });
              onToast?.(`PC'de açıldı: ${u}`);
              setLaunchUrl("");
            }}
            style={{ display: "flex", gap: 5 }}
          >
            <input
              className="hud-input"
              style={{ padding: "5px 8px", fontSize: 11 }}
              placeholder="PC tarayıcısında URL aç..."
              value={launchUrl}
              onChange={(e) => setLaunchUrl(e.target.value)}
            />
            <button type="submit" className="hud-btn active" style={{ padding: "5px 8px", fontSize: 10 }}>
              <Globe size={11} /> Git
            </button>
          </form>
        </div>
      )}

      {/* SUB-TAB 5: SUPER AUTHORITY CONSOLE (PowerShell + Upload/Download + Screen + Boost) */}
      {subTab === "shell" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 5 }}>
            {onOpenScreen && (
              <button type="button" className="hud-btn active" style={{ padding: "7px 6px", fontSize: 10.5 }} onClick={onOpenScreen}>
                <Monitor size={12} /> Canlı PC Ekranı
              </button>
            )}
            <button
              type="button"
              className="hud-btn emerald"
              style={{ padding: "7px 6px", fontSize: 10.5 }}
              onClick={async () => {
                const r = await executeDirectTool("boost_pc_game_performance", {});
                onToast?.(r?.result?.ok ? "PC FPS & Güç Boost uygulandı!" : "Boost hatası");
                setShellOut(JSON.stringify(r?.result?.actions || r?.result || {}, null, 2));
              }}
            >
              <Zap size={12} /> PC FPS Boost
            </button>
            <button
              type="button"
              className="hud-btn"
              style={{ padding: "7px 6px", fontSize: 10.5 }}
              onClick={() => pcUploadRef.current?.click()}
            >
              <Upload size={12} /> PC&apos;ye Dosya/ZIP At
            </button>
            <a
              className="hud-btn"
              style={{ padding: "7px 6px", fontSize: 10.5, textDecoration: "none", justifyContent: "center" }}
              href={`${getApiUrl("/api/workspace/download")}?token=${encodeURIComponent(getStoredToken() || "")}`}
            >
              <Download size={12} /> PC Proje ZIP Çek
            </a>
          </div>

          <input
            ref={pcUploadRef}
            type="file"
            multiple
            accept={UNIVERSAL_FILE_ACCEPT}
            style={{ display: "none" }}
            onChange={async (e) => {
              const files = Array.from(e.target.files || []);
              e.target.value = "";
              if (!files.length) return;
              try {
                let saved = [];
                for (const f of files) {
                  const res = await uploadFileToWorkspace(f, { extractZip: true });
                  saved = saved.concat(res.saved || [f.name]);
                }
                onToast?.(`${saved.length} dosya PC'ye aktarıldı`);
                setShellOut(`Yüklenen dosyalar:\n${saved.join("\n")}`);
              } catch (err) {
                onToast?.(`Yükleme hatası: ${err?.message || err}`);
              }
            }}
          />

          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 4 }}>
            {[
              { label: "Ses -10", fn: () => executeDirectTool("adjust_volume_relative", { delta: -10 }) },
              { label: "Ses +10", fn: () => executeDirectTool("adjust_volume_relative", { delta: 10 }) },
              { label: "Temp Temizle", fn: () => executeDirectTool("cleanup_temp_files", {}) },
              { label: "Ağ & IP", fn: () => executeDirectTool("get_network_info", {}) },
              { label: "GPU (smi)", fn: () => executeDirectTool("run_powershell", { command: "nvidia-smi --query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total --format=csv,noheader" }) },
              { label: "Git Durum", fn: () => executeDirectTool("run_powershell", { command: "git status -s" }) },
            ].map((btn) => (
              <button
                key={btn.label}
                type="button"
                className="hud-btn"
                style={{ padding: "5px 4px", fontSize: 9.5 }}
                onClick={async () => {
                  setShellBusy(true);
                  try {
                    const r = await btn.fn();
                    const res = r?.result;
                    setShellOut(typeof res === "string" ? res : (res?.output || res?.stdout || JSON.stringify(res || r, null, 2)));
                    onToast?.(`${btn.label} çalıştı`);
                  } catch (err) {
                    setShellOut(String(err?.message || err));
                  } finally {
                    setShellBusy(false);
                  }
                }}
              >
                {btn.label}
              </button>
            ))}
          </div>

          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!shellCmd.trim() || shellBusy) return;
              setShellBusy(true);
              try {
                const r = await executeDirectTool("run_powershell", { command: shellCmd.trim() });
                const out = r?.result?.output || r?.result?.stdout || r?.result?.error || JSON.stringify(r?.result || r, null, 2);
                setShellOut(String(out));
              } catch (err) {
                setShellOut(String(err?.message || err));
              } finally {
                setShellBusy(false);
              }
            }}
            style={{ display: "flex", gap: 5 }}
          >
            <input
              className="hud-input mono"
              style={{ flex: 1, padding: "6px 8px", fontSize: 11 }}
              placeholder="PC PowerShell komutu çalıştır..."
              value={shellCmd}
              onChange={(e) => setShellCmd(e.target.value)}
            />
            <button type="submit" className="hud-btn active" style={{ padding: "6px 9px", fontSize: 10 }} disabled={shellBusy}>
              <Terminal size={11} /> {shellBusy ? "..." : "Çalıştır"}
            </button>
          </form>

          {shellOut && (
            <pre
              className="mono scroll-thin"
              style={{
                margin: 0,
                padding: 8,
                borderRadius: 8,
                background: "rgba(2, 6, 16, 0.92)",
                border: "1px solid var(--border-hud)",
                color: "#a7f3d0",
                fontSize: 10,
                maxHeight: 150,
                overflow: "auto",
                whiteSpace: "pre-wrap",
                wordBreak: "break-word",
              }}
            >
              {shellOut}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}
