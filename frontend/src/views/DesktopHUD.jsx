// language: JavaScript, file: frontend/src/views/DesktopHUD.jsx, target: React 18
// Symmetric Stark Lab HUD: Left (Clock + Live Camera + Circular CPU/RAM) | Center (Arc Core + Subtitles + Input) | Right (Weather + Reminders + Tinted Live Map)
import React, { useEffect, useRef, useState } from "react";
import {
  UNIVERSAL_FILE_ACCEPT,
  buildPromptWithAttachments,
  formatBytes,
  readFilesForIntake,
  uploadFileToWorkspace,
} from "../utils/fileIntake.js";
import {
  Mic,
  MicOff,
  Send,
  Settings,
  Smartphone,
  Volume2,
  VolumeX,
  Camera,
  Lock,
  Terminal,
  Chrome,
  Music,
  Code2,
  MessageSquare,
  Monitor,
  Trash2,
  Gamepad2,
  Moon,
  Briefcase,
  ShieldCheck,
  Cpu,
  Eye,
  SlidersHorizontal,
  X,
  Globe,
  CloudSun,
  MapPin,
  Bell,
  Swords,
  Zap,
  Navigation,
  Users,
  Video,
  Box,
  Maximize2,
  Minimize2,
  Plus,
  History,
  Brain,
  Paperclip,
  Pin,
  Download,
  Square,
  Eraser,
} from "lucide-react";
import JarvisCoreCanvas from "../components/JarvisCoreCanvas.jsx";
import TelemetryPanel from "../components/TelemetryPanel.jsx";
import CommandFeed from "../components/CommandFeed.jsx";
import RemoteScreen from "../components/RemoteScreen.jsx";
import PhoneScreenMirror from "../components/PhoneScreenMirror.jsx";
import InAppBrowser from "../components/InAppBrowser.jsx";
import PcControlCenter from "../components/PcControlCenter.jsx";
import HudFocusCard from "../components/HudFocusCard.jsx";
import VectorApexStudio from "../components/VectorApexStudio.jsx";
import {
  CHAT_SLASH_COMMANDS,
  MODEL_CHOICES,
  analyzeCameraFrameWithGemini,
  apiFetch,
  applySelectedModelTag,
  executeDirectTool,
  getApiUrl,
  getSelectedUnifiedModel,
  getStoredToken,
  isDeepThinkEnabled,
  readWebUrlMarkdown,
  setDeepThinkEnabled,
  setSelectedUnifiedModel,
  voicePlayer,
} from "../api.js";

function latLonToTile(lat, lon, zoom) {
  const latRad = (lat * Math.PI) / 180;
  const n = 2 ** zoom;
  const x = Math.floor(((lon + 180) / 360) * n);
  const y = Math.floor(((1 - Math.log(Math.tan(latRad) + 1 / Math.cos(latRad)) / Math.PI) / 2) * n);
  return { x, y };
}

const QUICK_APPS = [
  { label: "Chrome", app: "chrome", icon: Chrome },
  { label: "YouTube", app: "youtube", icon: Monitor },
  { label: "Discord", app: "discord", icon: MessageSquare },
  { label: "Spotify", app: "spotify", icon: Music },
  { label: "VS Code", app: "vscode", icon: Code2 },
  { label: "Terminal", app: "terminal", icon: Terminal },
];

const TR_DAYS = ["PAZAR", "PAZARTESİ", "SALI", "ÇARŞAMBA", "PERŞEMBE", "CUMA", "CUMARTESİ"];
const TR_MONTHS = ["OCAK", "ŞUBAT", "MART", "NİSAN", "MAYIS", "HAZİRAN", "TEMMUZ", "AĞUSTOS", "EYLÜL", "EKİM", "KASIM", "ARALIK"];

export default function DesktopHUD({
  aiState,
  chip = "jarvis",
  clashState = null,
  sleepLocked = false,
  activeGame = "",
  onToggleSleepLock,
  onTriggerClash,
  customChipNames = {},
  focusCard = null,
  onDismissFocusCard,
  ambientOn = true,
  onToggleAmbient,
  hasGeminiLive = false,
  nativeLive = null,
  onToggleNativeMic,
  liveSubtitle = { user: "", assistant: "" },
  hudWidgets = null,
  camEnabled = false,
  camFx = { enhance: false, mask: "off", air_draw: false },
  mapFocus = null,
  onCameraEffect,
  onToggleCamera,
  browserUrl = "",
  browserSeq = 0,
  onOpenChipDock,
  geminiLive,
  telemetry,
  messages,
  threads = [],
  activeThreadId = "",
  onNewThread,
  onSelectThread,
  onDeleteThread,
  onTogglePinThread,
  onExportThread,
  onResetAllChats,
  onStopGeneration,
  onTruncateMessages,
  onAppendMessages,
  voice,
  tunnelInfo,
  onSendCommand,
  onOpenSettings,
  onClearMemory,
}) {
  const [input, setInput] = useState("");
  const [drawerChatInput, setDrawerChatInput] = useState("");
  const [selectedModel, setSelectedModel] = useState(() => getSelectedUnifiedModel());
  const [deepThink, setDeepThink] = useState(() => isDeepThinkEnabled());
  const [chatWide, setChatWide] = useState(true);
  const [showThreadList, setShowThreadList] = useState(false);
  const [analyzingImg, setAnalyzingImg] = useState(false);
  const [pendingFiles, setPendingFiles] = useState([]);
  const [dragActive, setDragActive] = useState(false);
  const desktopFileRef = useRef(null);
  const [urlReading, setUrlReading] = useState(false);
  const [volume, setVolume] = useState(50);
  const [drawer, setDrawer] = useState("none"); // none | tools | chat | pcscreen | phone | browser | studio3d
  const [qrTab, setQrTab] = useState("apk");
  const [toast, setToast] = useState("");
  const [now, setNow] = useState(() => new Date());
  const [orbSize, setOrbSize] = useState(() =>
    Math.max(210, Math.min(340, Math.floor((window.innerHeight - 250) * 0.78)))
  );

  const [camNonce, setCamNonce] = useState(0);

  useEffect(() => {
    if (camEnabled) setCamNonce((n) => n + 1);
  }, [camEnabled]);

  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(t);
  }, []);

  useEffect(() => {
    const onResize = () => {
      setOrbSize(Math.max(210, Math.min(340, Math.floor((window.innerHeight - 250) * 0.78))));
    };
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  // Keyboard shortcuts: F4 mic, F6 camera, Ctrl+K chat, Ctrl+3 3D Studio, Ctrl+Shift+P PC Deck, Escape close
  useEffect(() => {
    const onKey = (e) => {
      if (e.key === "F4") {
        e.preventDefault();
        onToggleNativeMic?.();
      } else if (e.key === "F6") {
        e.preventDefault();
        onToggleCamera?.();
      } else if (e.ctrlKey && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setDrawer((d) => (d === "chat" ? "none" : "chat"));
      } else if (e.ctrlKey && e.key === "3") {
        e.preventDefault();
        setDrawer((d) => (d === "studio3d" ? "none" : "studio3d"));
      } else if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === "p") {
        e.preventDefault();
        setDrawer((d) => (d === "tools" ? "none" : "tools"));
      } else if (e.key === "Escape" && drawer !== "none") {
        setDrawer("none");
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [drawer, onToggleNativeMic, onToggleCamera]);

  // Hardware camera is handled directly by Python OpenCV (/api/camera/stream + native_audio_live.py) — zero WebView2 permission blocking!

  const flash = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 2600);
  };

  useEffect(() => {
    if (browserSeq > 0 && browserUrl) setDrawer("browser");
  }, [browserSeq, browserUrl]);

  const lastMsg = messages[messages.length - 1];
  useEffect(() => {
    if (lastMsg?.role === "assistant" && String(lastMsg.text || "").includes("```")) {
      setDrawer("chat");
    }
  }, [messages.length]);

  const sendWithSelectedModel = async (rawText) => {
    const clean = String(rawText || "").trim();
    if (!clean) return;
    const okuMatch = clean.match(/^\/oku\s+(https?:\/\/\S+)/i);
    if (okuMatch) {
      setUrlReading(true);
      flash("Web sayfası okunuyor (Jina 0 TL)...");
      const res = await readWebUrlMarkdown(okuMatch[1], 10000);
      setUrlReading(false);
      if (res?.ok && res?.content) {
        onSendCommand(
          applySelectedModelTag(
            `Şu web sayfasının içeriğini Türkçe özetle ve önemli teknik noktaları çıkar (${okuMatch[1]}):\n\n${res.content}`,
            selectedModel,
            deepThink
          )
        );
      } else {
        flash(res?.error || "URL okunamadı");
      }
      return;
    }
    onSendCommand(clean.startsWith("/") ? clean : applySelectedModelTag(clean, selectedModel, deepThink));
  };

  const handleModelChange = (nextId) => {
    const saved = setSelectedUnifiedModel(nextId);
    setSelectedModel(saved);
    const info = MODEL_CHOICES.find((m) => m.id === saved);
    if (info) flash(`Aktif Model: ${info.label}`);
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim()) return;
    sendWithSelectedModel(input.trim());
    setInput("");
  };

  const triggerMacro = async (mode, label) => {
    try {
      const r = await apiFetch("/api/macro", { method: "POST", body: JSON.stringify({ mode }) });
      flash(`${label}: ${(r.actions || []).join(" • ")}`);
    } catch {}
  };

  const isLiveRunning = Boolean(nativeLive?.running || geminiLive?.connected);
  const isMicActive = Boolean((nativeLive?.running && !nativeLive?.muted) || geminiLive?.connected || voice.listening);
  const effectiveState = isLiveRunning ? (aiState === "idle" ? "listening" : aiState) : aiState;

  const statusLabel =
    effectiveState === "speaking"
      ? "KONUŞUYOR"
      : effectiveState === "executing" || effectiveState === "thinking"
      ? "DÜŞÜNÜYOR"
      : isMicActive
      ? "DİNLİYOR"
      : "BEKLEMEDE";

  const chipLabel =
    customChipNames[chip] || (chip === "ultron" ? "V.O.I.D." : chip === "friday" ? "N.O.V.A." : "V.E.C.T.O.R.");

  const hh = String(now.getHours()).padStart(2, "0");
  const mm = String(now.getMinutes()).padStart(2, "0");
  const secFrac = now.getSeconds() / 60;
  const dateLine = `${TR_DAYS[now.getDay()]} · ${now.getDate()} ${TR_MONTHS[now.getMonth()]}`;

  const cpuPct = Math.round(telemetry?.cpu_percent || 0);
  const ramPct = Math.round(telemetry?.ram_percent || 0);
  const diskPct = Math.round(telemetry?.disk_percent || 0);

  const weather = hudWidgets?.weather?.ok ? hudWidgets.weather : null;
  const reminders = Array.isArray(hudWidgets?.reminders) ? hudWidgets.reminders : [];
  const cityLabel = (mapFocus?.city || weather?.city || hudWidgets?.city || "ISTANBUL").toUpperCase();
  const mapLat = Number(mapFocus?.latitude ?? weather?.latitude ?? 41.0082);
  const mapLon = Number(mapFocus?.longitude ?? weather?.longitude ?? 28.9784);
  const mapZoom = 11;
  const centerTile = latLonToTile(mapLat, mapLon, mapZoom);

  // Clean Stark color tint for CartoDB Dark Matter street tiles
  const mapFilter =
    chip === "ultron"
      ? "sepia(1) hue-rotate(312deg) saturate(4.2) brightness(0.78) contrast(1.25)"
      : chip === "friday"
      ? "sepia(1) hue-rotate(355deg) saturate(3.2) brightness(0.82) contrast(1.2)"
      : "sepia(1) hue-rotate(142deg) saturate(3.0) brightness(0.85) contrast(1.2)";

  const activeQrSvg =
    qrTab === "apk" ? tunnelInfo?.apk_qr_svg : qrTab === "public" ? tunnelInfo?.qr_svg : tunnelInfo?.local_qr_svg;

  return (
    <div
      className="hud-bg"
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        position: "relative",
        overflow: "hidden",
      }}
    >
      {/* CLEAN SINGLE-ROW STARK LAB TOP BAR */}
      <header
        style={{
          height: 50,
          padding: "0 18px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          borderBottom: "1px solid var(--border-hud)",
          background: "rgba(2, 6, 10, 0.82)",
          backdropFilter: "blur(10px)",
          zIndex: 20,
          flexShrink: 0,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0 }}>
          <span className="mono" style={{ fontSize: 15, fontWeight: 800, letterSpacing: "0.26em", color: "#fff" }}>
            {chipLabel}
          </span>
          <span className="mono" style={{ fontSize: 10.5, fontWeight: 700, letterSpacing: "0.16em", color: sleepLocked ? "#f59e0b" : "var(--cyan)" }}>
            {sleepLocked ? "UYKUDA" : statusLabel}
          </span>
          {sleepLocked && (
            <button
              className="hud-btn"
              style={{ fontSize: 10, padding: "3px 8px", borderColor: "#f59e0b", color: "#fbbf24" }}
              onClick={() => onToggleSleepLock?.()}
              title="Uyku kilidini aç"
            >
              <Moon size={11} /> Uyandır
            </button>
          )}
          {activeGame && (
            <span
              className="mono"
              style={{
                fontSize: 9.5,
                fontWeight: 800,
                padding: "3px 8px",
                borderRadius: 99,
                border: "1px solid #00f5a0",
                color: "#00f5a0",
                background: "rgba(0,245,160,0.1)",
              }}
              title="Anti-Cheat Güvenli Mod: Oyun içine hiçbir klavye/fare veya bellek müdahalesi yapılmaz"
            >
              🛡️ {activeGame} GÜVENLİ
            </span>
          )}
          {toast && <span className="hud-badge ok">{toast}</span>}
        </div>

        {/* ULTRA-CLEAN TOP ACTION BAR (No Clipping, Zero Overflow) */}
        <div className="no-scrollbar" style={{ display: "flex", alignItems: "center", gap: 6, minWidth: 0, overflowX: "auto" }}>
          <button
            className={`hud-btn ${isMicActive && !sleepLocked ? "active" : ""}`}
            style={{ whiteSpace: "nowrap", fontSize: 10.5, padding: "5px 10px" }}
            onClick={() => (sleepLocked ? onToggleSleepLock?.() : onToggleNativeMic?.())}
            title="Mikrofonu Aç/Kapat (F4)"
          >
            <span
              style={{
                width: 6,
                height: 6,
                borderRadius: "50%",
                background: sleepLocked ? "#f59e0b" : isMicActive ? "var(--cyan)" : "#64748b",
                boxShadow: isMicActive && !sleepLocked ? "0 0 8px var(--cyan)" : "none",
              }}
            />
            {sleepLocked ? "UYKUDA" : isMicActive ? "MİKROFON" : "KAPALI"}
          </button>

          <button
            className={`hud-btn ${camEnabled ? "active" : ""}`}
            style={{ whiteSpace: "nowrap", fontSize: 10.5, padding: "5px 9px" }}
            onClick={() => onToggleCamera?.()}
            title="Canlı Kamera (F6)"
          >
            <Camera size={13} /> {camEnabled ? "AÇIK" : "Kamera"}
          </button>

          <button
            className={`hud-btn ${chip === "ultron" ? "ultron" : chip === "friday" ? "friday" : ""}`}
            style={{ whiteSpace: "nowrap", fontSize: 10.5, padding: "5px 9px" }}
            onClick={() => onOpenChipDock?.()}
            title="V.E.C.T.O.R. / N.O.V.A. / V.O.I.D. Çip Değiştir"
          >
            <Cpu size={13} /> Çipler
          </button>

          <button
            className={`hud-btn ${clashState?.active ? "ultron" : ""}`}
            style={{
              whiteSpace: "nowrap",
              fontSize: 10.5,
              padding: "5px 9px",
              borderColor: clashState?.active ? "#ff2a4a" : "rgba(255,42,74,0.45)",
              color: clashState?.active ? "#fff" : "#ff6b81",
            }}
            onClick={() => onTriggerClash?.()}
            title="V.E.C.T.O.R. vs V.O.I.D. Kapışma"
          >
            <Swords size={13} /> Kapışma
          </button>

          <button
            className="hud-btn"
            style={{ whiteSpace: "nowrap", fontSize: 10.5, padding: "5px 9px" }}
            onClick={async () => {
              flash("Üçlü Konsey toplanıyor...");
              try {
                await apiFetch("/api/singularity/council", { method: "POST", body: JSON.stringify({}) });
              } catch {}
            }}
            title="Üçlü AI Konseyi"
          >
            <Users size={13} /> Konsey
          </button>

          <select
            className="hud-input mono"
            value={selectedModel}
            onChange={(e) => handleModelChange(e.target.value)}
            title="Aktif VECTOR-APEX Model Modu Seç"
            style={{
              width: "auto",
              maxWidth: 165,
              padding: "4px 7px",
              fontSize: 10.5,
              fontWeight: 700,
              color: "var(--cyan)",
              borderColor: "var(--border-hud)",
              background: "rgba(4, 12, 20, 0.9)",
            }}
          >
            {MODEL_CHOICES.map((mc) => (
              <option key={mc.id} value={mc.id}>
                {mc.short} · {mc.badge}
              </option>
            ))}
          </select>

          <button
            className={`hud-btn ${drawer === "chat" ? "active" : ""}`}
            style={{ whiteSpace: "nowrap", fontSize: 10.5, padding: "5px 9px" }}
            onClick={() => setDrawer(drawer === "chat" ? "none" : "chat")}
            title="Pro Sohbet & Kod Akışı (Ctrl+K)"
          >
            <MessageSquare size={13} /> Sohbet
          </button>

          <button
            className={`hud-btn ${drawer === "studio3d" ? "active" : ""}`}
            style={{ whiteSpace: "nowrap", fontSize: 10.5, padding: "5px 9px" }}
            onClick={() => setDrawer(drawer === "studio3d" ? "none" : "studio3d")}
            title="VECTOR-APEX 3D Stüdyo (.glb Önizleyici, Persistent Forge, 0 TL Modeller) (Ctrl+3)"
          >
            <Box size={13} /> 3D
          </button>

          <button
            className={`hud-btn ${drawer === "tools" ? "active" : ""}`}
            style={{ whiteSpace: "nowrap", fontSize: 10.5, padding: "5px 9px" }}
            onClick={() => setDrawer(drawer === "tools" ? "none" : "tools")}
            title="PC Komuta Merkezi (Süreçler, Pencereler, Kısayollar) (Ctrl+Shift+P)"
          >
            <SlidersHorizontal size={13} /> PC
          </button>

          <button
            className={`hud-btn ${ambientOn ? "active" : ""}`}
            style={{ padding: "5px 7px" }}
            onClick={onToggleAmbient}
            title={ambientOn ? "Ambiyans: AÇIK" : "Ambiyans: KAPALI"}
          >
            {ambientOn ? <Volume2 size={13} /> : <VolumeX size={13} />}
          </button>

          <button className="hud-btn" style={{ padding: "5px 7px" }} onClick={onOpenSettings} title="Ayarlar">
            <Settings size={13} />
          </button>

          <span className="mono" style={{ fontSize: 11.5, color: "var(--text-dim)", marginLeft: 2 }}>
            {hh}:{mm}
          </span>
        </div>
      </header>

      {/* MAIN SYMMETRIC 3-COLUMN STARK LAB STAGE */}
      <main
        style={{
          flex: 1,
          minHeight: 0,
          position: "relative",
          padding: "14px 18px 14px",
          display: "flex",
          flexDirection: "column",
        }}
      >
        {drawer === "browser" ? (
          <div style={{ width: "100%", height: "100%", minHeight: 0 }}>
            <InAppBrowser initialUrl={browserUrl || "https://tr.wikipedia.org"} onClose={() => setDrawer("none")} />
          </div>
        ) : drawer === "pcscreen" ? (
          <div style={{ width: "100%", height: "100%", position: "relative" }}>
            <button className="hud-btn" onClick={() => setDrawer("none")} style={{ position: "absolute", top: 10, right: 10, zIndex: 10 }}>
              <X size={14} /> Kapat
            </button>
            <RemoteScreen />
          </div>
        ) : drawer === "phone" ? (
          <div style={{ width: "100%", height: "100%", position: "relative" }}>
            <button className="hud-btn" onClick={() => setDrawer("none")} style={{ position: "absolute", top: 10, right: 10, zIndex: 10 }}>
              <X size={14} /> Kapat
            </button>
            <PhoneScreenMirror />
          </div>
        ) : (
          <div
            style={{
              flex: 1,
              minHeight: 0,
              display: "grid",
              gridTemplateColumns: "228px minmax(0, 1fr) 252px",
              gap: 16,
              alignItems: "stretch",
            }}
          >
            {/* LEFT COLUMN: CIRCULAR CLOCK + LIVE CAMERA + CIRCULAR SYSTEM TELEMETRY */}
            <aside style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 14, minHeight: 0 }}>
              {/* Circular Clock Widget */}
              <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-start", gap: 8 }}>
                <div style={{ position: "relative", width: 106, height: 106, display: "flex", alignItems: "center", justifyContent: "center" }}>
                  <svg viewBox="0 0 100 100" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", transform: "rotate(-90deg)" }}>
                    <circle cx="50" cy="50" r="42" fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="3" />
                    <circle
                      cx="50"
                      cy="50"
                      r="42"
                      fill="none"
                      stroke="var(--cyan)"
                      strokeWidth="3"
                      strokeDasharray={264}
                      strokeDashoffset={264 * (1 - secFrac)}
                      strokeLinecap="round"
                    />
                  </svg>
                  <span className="mono" style={{ fontSize: 21, fontWeight: 800, color: "#fff", letterSpacing: "0.06em" }}>
                    {hh}:{mm}
                  </span>
                </div>
                <div>
                  <div className="mono" style={{ fontSize: 10.5, letterSpacing: "0.22em", color: "var(--cyan)", fontWeight: 700 }}>
                    ZAMAN
                  </div>
                  <div className="mono" style={{ fontSize: 10.5, color: "var(--text-dim)", marginTop: 2 }}>
                    {dateLine}
                  </div>
                </div>
              </div>

              {/* Live Camera Feed Box */}
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                <div
                  onClick={() => onToggleCamera?.()}
                  style={{
                    width: "100%",
                    height: 142,
                    borderRadius: 12,
                    border: "1px solid var(--border-hud)",
                    background: "rgba(4, 10, 14, 0.85)",
                    position: "relative",
                    overflow: "hidden",
                    cursor: "pointer",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  {camEnabled ? (
                    <>
                      <img
                        src={`${getApiUrl("/api/camera/stream")}?token=${encodeURIComponent(getStoredToken())}&n=${camNonce}`}
                        alt="Canlı Kamera"
                        style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }}
                      />
                      <span
                        className="mono"
                        style={{
                          position: "absolute",
                          top: 6,
                          left: 8,
                          fontSize: 9.5,
                          fontWeight: 700,
                          color: "#fff",
                          background: "rgba(0,0,0,0.55)",
                          padding: "2px 6px",
                          borderRadius: 3,
                          display: "flex",
                          alignItems: "center",
                          gap: 5,
                        }}
                      >
                        <span style={{ width: 6, height: 6, borderRadius: "50%", background: "var(--cyan)" }} /> CANLI
                      </span>
                    </>
                  ) : (
                    <div style={{ textAlign: "center", color: "var(--text-dim)", fontSize: 11 }}>
                      <Camera size={22} style={{ margin: "0 auto 6px", opacity: 0.55 }} />
                      Kamerayı açmak için tıkla (F6)
                    </div>
                  )}
                </div>
                <div className="mono" style={{ fontSize: 10.5, letterSpacing: "0.22em", color: "var(--cyan)", fontWeight: 700 }}>
                  KAMERA {camFx?.mask && camFx.mask !== "off" ? `· ${camFx.mask.toUpperCase()}` : ""} {camFx?.air_draw ? "· ÇİZİM" : ""}
                </div>
                {camEnabled ? (
                  <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 4 }}>
                    <button
                      type="button"
                      className={`hud-btn ${camFx?.enhance ? "active" : ""}`}
                      style={{ padding: "3px 4px", fontSize: 9.5, justifyContent: "center" }}
                      onClick={() => onCameraEffect?.(camFx?.enhance ? "enhance_off" : "hd")}
                    >
                      HD Net
                    </button>
                    <button
                      type="button"
                      className={`hud-btn ${camFx?.mask === "ironman" ? "active" : ""}`}
                      style={{ padding: "3px 4px", fontSize: 9.5, justifyContent: "center" }}
                      onClick={() => onCameraEffect?.(camFx?.mask === "ironman" ? "mask_off" : "mask_ironman")}
                    >
                      IronMan
                    </button>
                    <button
                      type="button"
                      className={`hud-btn ${camFx?.mask === "ultron" ? "ultron" : ""}`}
                      style={{ padding: "3px 4px", fontSize: 9.5, justifyContent: "center" }}
                      onClick={() => onCameraEffect?.(camFx?.mask === "ultron" ? "mask_off" : "mask_ultron")}
                    >
                      Ultron
                    </button>
                    <button
                      type="button"
                      className={`hud-btn ${camFx?.air_draw ? "active" : ""}`}
                      style={{ padding: "3px 4px", fontSize: 9.5, justifyContent: "center" }}
                      onClick={() => onCameraEffect?.(camFx?.air_draw ? "air_draw_off" : "air_draw_on")}
                    >
                      El Çizim
                    </button>
                    <button
                      type="button"
                      className="hud-btn"
                      style={{ padding: "3px 4px", fontSize: 9.5, justifyContent: "center" }}
                      onClick={() => onCameraEffect?.("air_draw_clear")}
                    >
                      Temizle
                    </button>
                    <button
                      type="button"
                      className="hud-btn"
                      style={{ padding: "3px 4px", fontSize: 9.5, justifyContent: "center" }}
                      onClick={() => { onCameraEffect?.("air_draw_save"); flash("Masaüstü/JarvisDrawings'e kaydedildi"); }}
                    >
                      Kaydet
                    </button>
                  </div>
                ) : (
                  <div style={{ fontSize: 11, color: "var(--text-dim)" }}>Kamera beklemede.</div>
                )}
              </div>

              {/* Circular CPU + RAM/DISK */}
              <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
                <div style={{ position: "relative", width: 76, height: 76, flexShrink: 0, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
                  <svg viewBox="0 0 100 100" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", transform: "rotate(-90deg)" }}>
                    <circle cx="50" cy="50" r="40" fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="5" />
                    <circle
                      cx="50"
                      cy="50"
                      r="40"
                      fill="none"
                      stroke="var(--cyan)"
                      strokeWidth="5"
                      strokeDasharray={251}
                      strokeDashoffset={251 * (1 - cpuPct / 100)}
                    />
                  </svg>
                  <span className="mono" style={{ fontSize: 17, fontWeight: 800, color: "#fff" }}>{cpuPct}</span>
                  <span className="mono" style={{ fontSize: 8.5, color: "var(--text-dim)" }}>CPU %</span>
                </div>
                <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                  <div className="mono" style={{ fontSize: 10.5, letterSpacing: "0.2em", color: "var(--cyan)", fontWeight: 700 }}>
                    SİSTEM
                  </div>
                  <div className="mono" style={{ fontSize: 11.5, color: "var(--text-main)" }}>
                    RAM <span style={{ color: "#fff", fontWeight: 700 }}>%{ramPct}</span>
                  </div>
                  <div className="mono" style={{ fontSize: 11.5, color: "var(--text-main)" }}>
                    DİSK <span style={{ color: "#fff", fontWeight: 700 }}>%{diskPct}</span>
                  </div>
                </div>
              </div>
            </aside>

            {/* CENTER STAGE: GIANT STARK CORE + LIVE SUBTITLES + SLEEK INPUT BAR */}
            <section style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "space-between", position: "relative", minHeight: 0 }}>
              <HudFocusCard card={focusCard} onDismiss={onDismissFocusCard} />

              <div style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 14 }}>
                <JarvisCoreCanvas
                  state={effectiveState}
                  chip={chip}
                  liveActive={isLiveRunning}
                  size={orbSize}
                  micLevel={nativeLive?.running ? nativeLive.mic_level || 0 : geminiLive?.connected ? geminiLive.liveMicLevel : voice.micLevel}
                  onClick={() => onToggleNativeMic?.()}
                />

                {/* Cinematic Transparent Live Subtitles */}
                <div style={{ maxWidth: 560, minHeight: 54, textAlign: "center", display: "flex", flexDirection: "column", gap: 6, padding: "0 12px" }}>
                  {liveSubtitle?.user && (
                    <div style={{ fontSize: 12.5, color: "var(--cyan)", opacity: 0.85 }}>
                      › {liveSubtitle.user}
                    </div>
                  )}
                  <div style={{ fontSize: 14, lineHeight: 1.45, color: "#f8fafc", textShadow: "0 0 14px var(--accent-glow)" }}>
                    {liveSubtitle?.assistant ||
                      (lastMsg?.text && !String(lastMsg.text).includes("```") ? String(lastMsg.text).slice(0, 170) : "") ||
                      (isLiveRunning ? "Dinliyorum — doğrudan konuş veya aşağıdan yaz..." : "Başlatmak için küreye dokun")}
                  </div>
                </div>
              </div>

              {/* Sleek Bottom Command Bar */}
              <form
                onSubmit={handleSubmit}
                style={{
                  width: "100%",
                  maxWidth: 620,
                  padding: "6px 10px",
                  borderRadius: 8,
                  border: "1px solid var(--border-hud)",
                  background: "rgba(3, 8, 12, 0.72)",
                  display: "flex",
                  alignItems: "center",
                  gap: 8,
                }}
              >
                <button
                  type="button"
                  className={`hud-btn ${isMicActive ? "active" : ""}`}
                  style={{ padding: "7px 10px", flexShrink: 0 }}
                  onClick={() => onToggleNativeMic?.()}
                  title="Mikrofon Aç/Kapat (F4)"
                >
                  {isMicActive ? <Mic size={15} /> : <MicOff size={15} />}
                </button>
                <input
                  className="hud-input"
                  style={{ border: "none", background: "transparent", padding: "6px 4px", fontSize: 12.5 }}
                  placeholder={`KONUŞ, YAZ YA DA /oku <url> (${MODEL_CHOICES.find((m) => m.id === selectedModel)?.short || "Oto"})...`}
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                />
                <span className="mono" style={{ fontSize: 9.5, padding: "2px 6px", borderRadius: 4, border: "1px solid var(--border-hud)", color: "var(--cyan)", flexShrink: 0 }}>
                  {MODEL_CHOICES.find((m) => m.id === selectedModel)?.badge || "AUTO"}
                </span>
                <button
                  type="button"
                  className="hud-btn"
                  style={{ padding: "7px 9px", flexShrink: 0 }}
                  onClick={() => onSendCommand("Ekranıma bak, şu an ekranda ne görüyorsun?")}
                  title="Ekranı Analiz Et (Vision)"
                >
                  <Eye size={14} />
                </button>
                <button
                  type="button"
                  className={`hud-btn ${drawer === "chat" ? "active" : ""}`}
                  style={{ padding: "7px 9px", flexShrink: 0 }}
                  onClick={() => setDrawer(drawer === "chat" ? "none" : "chat")}
                  title="Sohbet Geçmişi"
                >
                  <MessageSquare size={14} />
                </button>
                <button type="submit" className="hud-btn active" style={{ padding: "7px 11px", flexShrink: 0 }}>
                  <Send size={14} />
                </button>
              </form>
            </section>

            {/* RIGHT COLUMN: LIVE WEATHER + REMINDERS + CHIP-TINTED LIVE MAP */}
            <aside style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 14, minHeight: 0 }}>
              {/* Live Weather Card */}
              <div
                style={{
                  padding: "12px 14px",
                  borderRadius: 12,
                  border: "1px solid var(--border-hud)",
                  background: "rgba(4, 10, 14, 0.72)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 8,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
                  <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
                    <span className="mono" style={{ fontSize: 28, fontWeight: 800, color: "#fff" }}>
                      {weather?.temp_c != null ? `${Math.round(weather.temp_c)}°` : "--°"}
                    </span>
                    <div>
                      <div className="mono" style={{ fontSize: 11, fontWeight: 700, color: "#e2e8f0", letterSpacing: "0.1em" }}>
                        {cityLabel}
                      </div>
                      <div style={{ fontSize: 10.5, color: "var(--text-dim)" }}>
                        Hissedilen {weather?.apparent_c != null ? `${Math.round(weather.apparent_c)}°` : "--"} · Nem %{weather?.humidity ?? "--"} · Rüzgar {weather?.wind_kmh ?? "--"} km/s
                      </div>
                    </div>
                  </div>
                  <CloudSun size={18} color="var(--cyan)" />
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span className="mono" style={{ fontSize: 10, color: "var(--text-dim)" }}>
                    {weather?.temp_min != null ? `${Math.round(weather.temp_min)}°` : ""}
                  </span>
                  <div style={{ flex: 1, height: 3, borderRadius: 2, background: "rgba(255,255,255,0.1)", overflow: "hidden" }}>
                    <div style={{ width: "62%", height: "100%", background: "var(--cyan)" }} />
                  </div>
                  <span className="mono" style={{ fontSize: 10, color: "var(--text-dim)" }}>
                    {weather?.temp_max != null ? `${Math.round(weather.temp_max)}°` : ""}
                  </span>
                </div>
                <div className="mono" style={{ fontSize: 10, letterSpacing: "0.18em", color: "var(--cyan)" }}>
                  HAVA · CANLI TELEMETRİ
                </div>
              </div>

              {/* Reminders Panel */}
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                <div className="mono" style={{ fontSize: 10.5, letterSpacing: "0.22em", color: "var(--cyan)", fontWeight: 700, display: "flex", alignItems: "center", gap: 6 }}>
                  <Bell size={12} /> ANIMSATICILAR
                </div>
                <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
                  <span className="mono" style={{ fontSize: 24, fontWeight: 800, color: "#fff" }}>{reminders.length}</span>
                  <span className="mono" style={{ fontSize: 10.5, color: "var(--text-dim)", letterSpacing: "0.14em" }}>AÇIK</span>
                </div>
                {reminders.length === 0 ? (
                  <div style={{ fontSize: 11.5, color: "var(--text-dim)" }}>Bekleyen anımsatıcı yok.</div>
                ) : (
                  <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    {reminders.slice(0, 3).map((r, i) => (
                      <div key={i} style={{ fontSize: 11.5, color: "var(--text-main)", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                        • {r.message}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Chip-Tinted Live Map Widget */}
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                <div
                  style={{
                    width: "100%",
                    height: 146,
                    borderRadius: 12,
                    border: "1px solid var(--border-hud)",
                    overflow: "hidden",
                    position: "relative",
                    background: "#040a0e",
                  }}
                >
                  {/* Guaranteed 3x2 Proxied Dark Street Map Tiles (Zero CORS / Zero Blank Map!) */}
                  <div
                    style={{
                      position: "absolute",
                      inset: -40,
                      display: "grid",
                      gridTemplateColumns: "repeat(3, 1fr)",
                      gridTemplateRows: "repeat(2, 1fr)",
                      filter: mapFilter,
                    }}
                  >
                    {[-1, 0].map((dy) =>
                      [-1, 0, 1].map((dx) => (
                        <img
                          key={`${dx}_${dy}`}
                          src={getApiUrl(`/api/map/tile/${mapZoom}/${centerTile.x + dx}/${centerTile.y + dy}.png`)}
                          alt=""
                          style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }}
                        />
                      ))
                    )}
                  </div>
                  {/* Glowing Stark Radar Target Pin */}
                  <div
                    style={{
                      position: "absolute",
                      top: "50%",
                      left: "50%",
                      width: 14,
                      height: 14,
                      marginTop: -7,
                      marginLeft: -7,
                      borderRadius: "50%",
                      border: "2px solid var(--cyan)",
                      boxShadow: "0 0 14px var(--cyan)",
                      background: "rgba(255,255,255,0.85)",
                    }}
                  />
                  <div
                    className="mono"
                    style={{
                      position: "absolute",
                      bottom: 5,
                      right: 7,
                      fontSize: 9.5,
                      color: "#fff",
                      background: "rgba(0,0,0,0.65)",
                      padding: "2px 5px",
                      borderRadius: 3,
                    }}
                  >
                    {mapLat.toFixed(3)}° {mapLon.toFixed(3)}°
                  </div>
                </div>
                <div className="mono" style={{ fontSize: 10.5, letterSpacing: "0.22em", color: "var(--cyan)", fontWeight: 700, display: "flex", alignItems: "center", gap: 5 }}>
                  <MapPin size={11} /> HARİTA
                </div>
                <div className="mono" style={{ fontSize: 10, color: "var(--text-dim)" }}>
                  {cityLabel} · TURKEY
                </div>
              </div>
            </aside>
          </div>
        )}

        {/* SLIDE-OVER CHATGPT / CLAUDE PRO SPLIT-PANE CHAT WORKSPACE */}
        {drawer === "chat" && (
          <aside
            className="hud-panel"
            style={{
              position: "absolute",
              top: 12,
              right: 12,
              bottom: 12,
              width: chatWide ? 860 : 480,
              maxWidth: "96vw",
              padding: 14,
              display: "flex",
              flexDirection: "column",
              gap: 9,
              zIndex: 30,
              transition: "width 0.2s ease",
              background: "rgba(5, 10, 20, 0.96)",
            }}
          >
            {/* Top Bar: Threads Toggle + VECTOR-APEX MOTOR Selector + Deep Think + New Chat + Expand */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <button
                  className={`hud-btn ${showThreadList ? "active" : ""}`}
                  style={{ padding: "4px 8px", fontSize: 10 }}
                  onClick={() => setShowThreadList((v) => !v)}
                  title="Sohbet Geçmişi"
                >
                  <History size={12} /> {threads.length}
                </button>
                <select
                  className="hud-input mono"
                  value={selectedModel}
                  onChange={(e) => handleModelChange(e.target.value)}
                  style={{ width: "auto", padding: "4px 8px", fontSize: 10.5, fontWeight: 700, color: "#f8fafc", borderRadius: 999 }}
                >
                  {MODEL_CHOICES.map((mc) => (
                    <option key={mc.id} value={mc.id}>
                      {mc.label}
                    </option>
                  ))}
                </select>
                <button
                  className={`hud-btn ${deepThink ? "active" : ""}`}
                  style={{ padding: "4px 8px", fontSize: 10, borderRadius: 999 }}
                  onClick={() => {
                    const next = !deepThink;
                    setDeepThink(next);
                    setDeepThinkEnabled(next);
                    flash(next ? "VECTOR-APEX Derin Düşünme AÇIK" : "Derin Düşünme kapalı");
                  }}
                >
                  <Brain size={11} /> {deepThink ? "Derin ON" : "Derin"}
                </button>
              </div>
              <div style={{ display: "flex", gap: 5 }}>
                <button
                  className="hud-btn active"
                  style={{ padding: "4px 8px", fontSize: 10 }}
                  onClick={() => { onNewThread?.(); flash("Yeni sohbet oluşturuldu"); }}
                  title="Yeni Sohbet"
                >
                  <Plus size={12} /> Yeni
                </button>
                <button
                  className="hud-btn"
                  style={{ padding: "4px 7px", fontSize: 10 }}
                  onClick={() => setChatWide((v) => !v)}
                  title={chatWide ? "Daralt" : "Genişlet"}
                >
                  {chatWide ? <Minimize2 size={12} /> : <Maximize2 size={12} />}
                </button>
                <button
                  className="hud-btn danger"
                  style={{ padding: "4px 8px", fontSize: 10 }}
                  onClick={async () => {
                    if (!window.confirm("Tüm eski sohbetler (yerel + bulut + PC) sıfırlansın mı?")) return;
                    if (onResetAllChats) {
                      await onResetAllChats({ keepPinned: false, clearMemory: false });
                      flash("Tüm eski sohbetler sıfırlandı");
                    } else {
                      onClearMemory?.();
                    }
                  }}
                  title="Tüm eski sohbetleri sıfırla (Yerel + Bulut + PC)"
                >
                  <Eraser size={12} /> Sıfırla
                </button>
                <button className="hud-btn" style={{ padding: "4px 8px" }} onClick={() => setDrawer("none")}>
                  <X size={13} />
                </button>
              </div>
            </div>

            {/* Split-Pane Body: Optional Left Threads Sidebar + Main Rich Markdown Feed */}
            <div style={{ flex: 1, minHeight: 0, display: "flex", gap: 10 }}>
              {(showThreadList || chatWide) && (
                <div
                  className="scroll-thin"
                  style={{
                    width: 205,
                    flexShrink: 0,
                    borderRight: "1px solid var(--border-hud)",
                    paddingRight: 8,
                    display: "flex",
                    flexDirection: "column",
                    gap: 5,
                    overflowY: "auto",
                  }}
                >
                  <div className="mono" style={{ fontSize: 9.5, color: "#64748b", letterSpacing: "0.12em", marginBottom: 2 }}>
                    SOHBETLER ({threads.length})
                  </div>
                  {threads.map((t) => {
                    const isCur = t.id === activeThreadId;
                    return (
                      <div
                        key={t.id}
                        style={{
                          display: "flex",
                          alignItems: "center",
                          gap: 4,
                          padding: "6px 7px",
                          borderRadius: 8,
                          border: isCur ? "1px solid var(--cyan)" : "1px solid transparent",
                          background: isCur ? "rgba(14, 116, 144, 0.22)" : "rgba(255,255,255,0.025)",
                        }}
                      >
                        <button
                          type="button"
                          onClick={() => onSelectThread?.(t.id)}
                          style={{ flex: 1, textAlign: "left", background: "transparent", border: "none", color: "#e2e8f0", cursor: "pointer", minWidth: 0 }}
                        >
                          <div style={{ fontSize: 11, fontWeight: isCur ? 700 : 500, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                            {t.pinned ? "★ " : ""}{t.title || "Yeni Sohbet"}
                          </div>
                        </button>
                        <button type="button" onClick={() => onTogglePinThread?.(t.id)} style={{ background: "transparent", border: "none", color: t.pinned ? "#fbbf24" : "#64748b", cursor: "pointer", padding: 1 }}>
                          <Pin size={10} />
                        </button>
                        <button type="button" onClick={() => onExportThread?.(t.id)} style={{ background: "transparent", border: "none", color: "#64748b", cursor: "pointer", padding: 1 }}>
                          <Download size={10} />
                        </button>
                        <button type="button" onClick={() => onDeleteThread?.(t.id)} style={{ background: "transparent", border: "none", color: "#64748b", cursor: "pointer", padding: 1 }}>
                          <Trash2 size={10} />
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}

              <div style={{ flex: 1, minWidth: 0, minHeight: 0, display: "flex", flexDirection: "column", gap: 6 }}>
                {/* Quick Slash Action Chips */}
                <div style={{ display: "flex", gap: 4, flexWrap: "wrap", flexShrink: 0 }}>
                  {[
                    { label: "🧊 /blender", fill: "/blender " },
                    { label: "🎮 /oyun", fill: "/oyun " },
                    { label: "🧬 /3d", fill: "/3d " },
                    { label: "🌐 /oku", fill: "/oku https://" },
                    { label: "🎨 Görsel Çiz", fill: "Görsel çiz: " },
                    { label: "⚡ FPS Boost", fill: "Sistem durumumu ve FPS performansımı analiz et" },
                  ].map((chipItem) => (
                    <button
                      key={chipItem.label}
                      type="button"
                      className="hud-btn"
                      style={{ padding: "2px 8px", fontSize: 9.5, borderRadius: 999 }}
                      onClick={() => setDrawerChatInput(chipItem.fill)}
                    >
                      {chipItem.label}
                    </button>
                  ))}
                  {analyzingImg && <span className="mono" style={{ fontSize: 10, color: "#10ffb0" }}>📷 Görsel analiz ediliyor...</span>}
                </div>

                <CommandFeed
                  messages={messages}
                  chip={chip}
                  pcOnline={true}
                  isThinking={aiState === "thinking"}
                  modelLabel={MODEL_CHOICES.find((m) => m.id === selectedModel)?.short || "VECTOR-APEX MOTOR"}
                  onRegenerate={(prevPrompt) => sendWithSelectedModel(prevPrompt)}
                  onEditPrompt={(txt) => setDrawerChatInput(txt)}
                  onEditAndResend={(idx, nextTxt) => {
                    onTruncateMessages?.(idx);
                    sendWithSelectedModel(nextTxt);
                  }}
                  onQuickPrompt={(p) => sendWithSelectedModel(p)}
                  onTruncateMessages={onTruncateMessages}
                />

                {drawerChatInput.startsWith("/") && (
                  <div style={{ display: "flex", gap: 5, flexWrap: "wrap", flexShrink: 0 }}>
                    {CHAT_SLASH_COMMANDS.filter((c) => c.label.startsWith(drawerChatInput.split(" ")[0].toLowerCase())).map((c) => (
                      <button
                        key={c.label}
                        type="button"
                        className="hud-btn active"
                        style={{ padding: "3px 8px", fontSize: 9.5, borderRadius: 999 }}
                        onClick={() => setDrawerChatInput(c.cmd)}
                      >
                        {c.label} · {c.desc}
                      </button>
                    ))}
                  </div>
                )}

                {pendingFiles.length > 0 && (
                  <div className="no-scrollbar" style={{ display: "flex", gap: 6, overflowX: "auto", padding: "4px 2px", flexShrink: 0 }}>
                    {pendingFiles.map((f) => (
                      <div key={f.id} style={{ display: "inline-flex", alignItems: "center", gap: 5, padding: "4px 8px", borderRadius: 10, background: "rgba(56,189,248,0.12)", border: "1px solid rgba(56,189,248,0.35)", fontSize: 10.5, flexShrink: 0 }}>
                        <span className="mono" style={{ color: "#e0f2fe", maxWidth: 160, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{f.name}</span>
                        <span className="mono" style={{ color: "#94a3b8", fontSize: 9.5 }}>{formatBytes(f.size)}</span>
                        <button
                          type="button"
                          className="hud-btn emerald"
                          style={{ padding: "1px 5px", fontSize: 9 }}
                          title="Bağlı PC Workspace'e aktar"
                          onClick={async () => {
                            try {
                              const up = await uploadFileToWorkspace(f.fileObj);
                              flash(`PC'ye yüklendi: ${(up.saved || [f.name]).join(", ")}`);
                            } catch (err) {
                              flash(`Yükleme hatası: ${err?.message || err}`);
                            }
                          }}
                        >
                          PC
                        </button>
                        <button
                          type="button"
                          className="hud-btn"
                          style={{ padding: "1px 4px", fontSize: 9 }}
                          onClick={() => setPendingFiles((prev) => prev.filter((x) => x.id !== f.id))}
                        >
                          ×
                        </button>
                      </div>
                    ))}
                  </div>
                )}

                <form
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragActive(true);
                  }}
                  onDragLeave={() => setDragActive(false)}
                  onDrop={async (e) => {
                    e.preventDefault();
                    setDragActive(false);
                    if (e.dataTransfer?.files?.length) {
                      const items = await readFilesForIntake(e.dataTransfer.files);
                      setPendingFiles((prev) => [...prev, ...items].slice(0, 12));
                      flash(`${items.length} dosya eklendi`);
                    }
                  }}
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (aiState === "thinking") {
                      onStopGeneration?.();
                      flash("Yanıt durduruldu");
                      return;
                    }
                    if ((!drawerChatInput.trim() && pendingFiles.length === 0) || urlReading) return;
                    const filesSnap = pendingFiles;
                    const txtSnap = drawerChatInput.trim();
                    setPendingFiles([]);
                    setDrawerChatInput("");
                    const firstImg = filesSnap.find((x) => x.kind === "image" && x.dataUrl);
                    if (firstImg && filesSnap.length === 1) {
                      setAnalyzingImg(true);
                      try {
                        const out = await analyzeCameraFrameWithGemini(firstImg.dataUrl, txtSnap || "Bu görseli detaylı Türkçe analiz et.", chip);
                        onAppendMessages?.([
                          { role: "user", text: `${txtSnap ? `${txtSnap}\n` : ""}📎 ${firstImg.name}\n[[IMG:${firstImg.dataUrl}]]` },
                          { role: "assistant", text: out?.reply || "Görsel incelenemedi.", mode: "vision" },
                        ]);
                      } catch {
                        flash("Görsel okunamadı");
                      } finally {
                        setAnalyzingImg(false);
                      }
                      return;
                    }
                    sendWithSelectedModel(buildPromptWithAttachments(txtSnap, filesSnap));
                  }}
                  style={{
                    display: "flex",
                    gap: 6,
                    padding: "6px 8px",
                    borderRadius: 16,
                    border: dragActive ? "1px solid #38bdf8" : "1px solid rgba(56, 189, 248, 0.35)",
                    background: dragActive ? "rgba(14, 42, 74, 0.95)" : "rgba(8, 16, 30, 0.9)",
                    alignItems: "flex-end",
                    flexShrink: 0,
                  }}
                >
                  <input
                    ref={desktopFileRef}
                    type="file"
                    multiple
                    accept={UNIVERSAL_FILE_ACCEPT}
                    style={{ display: "none" }}
                    onChange={async (e) => {
                      const list = e.target.files;
                      e.target.value = "";
                      if (!list?.length) return;
                      const items = await readFilesForIntake(list);
                      setPendingFiles((prev) => [...prev, ...items].slice(0, 12));
                      flash(`${items.length} dosya eklendi (Kod / Görsel / ZIP / 3D)`);
                    }}
                  />
                  <button
                    type="button"
                    className="hud-btn"
                    style={{ padding: "7px 9px", borderRadius: 999 }}
                    onClick={() => desktopFileRef.current?.click()}
                    title="Çoklu Dosya Ekle (Kod, Görsel, ZIP, GLB, PDF)"
                  >
                    <Paperclip size={13} />
                  </button>
                  <textarea
                    rows={1}
                    className="no-scrollbar"
                    style={{ flex: 1, border: "none", outline: "none", background: "transparent", color: "#f8fafc", resize: "none", padding: "6px 6px", fontSize: 13, lineHeight: 1.45, maxHeight: 120, overflowY: "auto", fontFamily: "inherit" }}
                    placeholder={urlReading ? "Sayfa okunuyor..." : (pendingFiles.length ? `${pendingFiles.length} dosya hazır — komutunu yaz veya gönder...` : "VECTOR-APEX MOTOR'a sor veya dosya sürükle...")}
                    value={drawerChatInput}
                    onPaste={async (e) => {
                      const fl = e.clipboardData?.files;
                      if (fl?.length) {
                        const items = await readFilesForIntake(fl);
                        setPendingFiles((prev) => [...prev, ...items].slice(0, 12));
                        flash(`${items.length} dosya yapıştırıldı`);
                      }
                    }}
                    onChange={(e) => {
                      setDrawerChatInput(e.target.value);
                      e.target.style.height = "auto";
                      e.target.style.height = `${Math.min(e.target.scrollHeight, 120)}px`;
                    }}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !e.shiftKey) {
                        e.preventDefault();
                        if ((drawerChatInput.trim() || pendingFiles.length > 0) && !urlReading) {
                          e.currentTarget.form?.requestSubmit();
                          e.currentTarget.style.height = "auto";
                        }
                      }
                    }}
                    disabled={urlReading}
                  />
                  <button
                    type="submit"
                    className={`hud-btn ${aiState === "thinking" ? "danger" : "active"}`}
                    style={{ padding: "7px 12px", borderRadius: 999 }}
                    disabled={urlReading}
                    title={aiState === "thinking" ? "Yanıtı Durdur" : "Gönder"}
                  >
                    {aiState === "thinking" ? <Square size={12} fill="currentColor" /> : <Send size={13} />}
                  </button>
                </form>
              </div>
            </div>
          </aside>
        )}

        {/* SLIDE-OVER TOOLS / PC CONTROL / QR DRAWER */}
        {drawer === "tools" && (
          <aside
            className="hud-panel scroll-thin"
            style={{
              position: "absolute",
              top: 12,
              left: 12,
              bottom: 12,
              width: 390,
              maxWidth: "92vw",
              padding: 14,
              display: "flex",
              flexDirection: "column",
              gap: 12,
              zIndex: 30,
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <div className="hud-title">PC KOMUTA & SİSTEM ARAÇLARI</div>
              <button className="hud-btn" style={{ padding: "4px 8px" }} onClick={() => setDrawer("none")}>
                <X size={13} />
              </button>
            </div>

            <TelemetryPanel telemetry={telemetry} />
            <PcControlCenter onToast={flash} onOpenScreen={() => setDrawer("pcscreen")} />

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 7 }}>
              <button className="hud-btn" onClick={() => setDrawer("phone")}>
                <Smartphone size={13} /> Telefon Ekranı
              </button>
              <button className="hud-btn" onClick={() => setDrawer("pcscreen")}>
                <Monitor size={13} /> PC Ekranı
              </button>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              <div className="hud-title">AKILLI MODLAR</div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
                <button className="hud-btn" onClick={() => triggerMacro("gaming", "Oyun Modu")}><Gamepad2 size={13} /> Oyun</button>
                <button className="hud-btn" onClick={() => triggerMacro("work", "Çalışma Modu")}><Briefcase size={13} /> Çalışma</button>
                <button className="hud-btn" onClick={() => triggerMacro("night", "Gece Modu")}><Moon size={13} /> Gece</button>
                <button className="hud-btn" onClick={() => onSendCommand("Gereksiz dosyaları temizle")}><ShieldCheck size={13} /> PC Temizle</button>
              </div>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              <div className="hud-title">HIZLI UYGULAMALAR</div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 6 }}>
                {QUICK_APPS.map(({ label, app, icon: Icon }) => (
                  <button key={app} className="hud-btn" style={{ padding: "6px 5px", fontSize: 10.5 }} onClick={() => executeDirectTool("open_app", { name: app })}>
                    <Icon size={12} /> {label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "var(--text-dim)", marginBottom: 4 }}>
                <span style={{ display: "flex", alignItems: "center", gap: 5 }}><Volume2 size={12} /> Sistem Sesi</span>
                <span className="mono">{volume}%</span>
              </div>
              <input
                type="range"
                min={0}
                max={100}
                value={volume}
                onChange={(e) => setVolume(Number(e.target.value))}
                onMouseUp={() => executeDirectTool("set_volume", { percent: volume })}
                style={{ width: "100%", accentColor: "var(--cyan)" }}
              />
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6, marginTop: 8 }}>
                <button className="hud-btn" onClick={() => onSendCommand("Ekran görüntüsü al")}><Camera size={12} /> SS Al</button>
                <button className="hud-btn danger" onClick={() => executeDirectTool("power_control", { action: "lock" })}><Lock size={12} /> Kilitle</button>
              </div>
            </div>

            {activeQrSvg && (
              <div style={{ display: "flex", flexDirection: "column", gap: 8, paddingTop: 6, borderTop: "1px solid var(--border-hud)" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <div className="hud-title">TELEFON QR</div>
                  <div style={{ display: "flex", gap: 4 }}>
                    <button className={`hud-btn ${qrTab === "apk" ? "emerald" : ""}`} style={{ padding: "2px 6px", fontSize: 10 }} onClick={() => setQrTab("apk")}>APK</button>
                    <button className={`hud-btn ${qrTab === "public" ? "active" : ""}`} style={{ padding: "2px 6px", fontSize: 10 }} onClick={() => setQrTab("public")}>4G/5G</button>
                    <button className={`hud-btn ${qrTab === "local" ? "active" : ""}`} style={{ padding: "2px 6px", fontSize: 10 }} onClick={() => setQrTab("local")}>Wi-Fi</button>
                  </div>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <div style={{ background: "#fff", padding: 5, borderRadius: 10, width: 84, height: 84, flexShrink: 0 }} dangerouslySetInnerHTML={{ __html: activeQrSvg }} />
                  <div style={{ fontSize: 11, color: "var(--text-dim)", lineHeight: 1.4 }}>
                    {qrTab === "apk" ? "APK v4.0 — Kamerayla okut kur, otomatik bağlanır." : qrTab === "public" ? "Ev dışından 4G/5G ile PC kontrolü." : "Ev içi hızlı Wi-Fi erişimi."}
                  </div>
                </div>
              </div>
            )}
          </aside>
        )}

        {drawer === "studio3d" && <VectorApexStudio onClose={() => setDrawer("none")} />}
      </main>
    </div>
  );
}
