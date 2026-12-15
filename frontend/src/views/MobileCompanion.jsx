// language: JavaScript, file: frontend/src/views/MobileCompanion.jsx, target: React 18 + Android APK v3.1
// Unified Mobile HUD: Same Gemini Live 300ms Charon/Aoede Voice + Zero Layout Drift (100dvh) + Full PC Screen Control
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
  Monitor,
  Cpu,
  Send,
  Settings,
  Power,
  Lock,
  Moon,
  RotateCcw,
  Volume2,
  Eye,
  Play,
  SkipForward,
  SkipBack,
  Zap,
  Search,
  AppWindow,
  MessageSquare,
  Globe,
  Flashlight,
  Swords,
  BatteryCharging,
  Car,
  SlidersHorizontal,
  X,
  Camera,
  Paperclip,
  Flame,
  Code2,
  Box,
  Plus,
  History,
  Brain,
  Pin,
  Trash2,
  Download,
  Sparkles,
  ArrowUp,
  Square,
  Pencil,
  Check,
  Eraser,
  WifiOff,
} from "lucide-react";
import JarvisCoreCanvas from "../components/JarvisCoreCanvas.jsx";
import LiveVoiceWave from "../components/LiveVoiceWave.jsx";
import CommandFeed from "../components/CommandFeed.jsx";
import RemoteScreen from "../components/RemoteScreen.jsx";
import InAppBrowser from "../components/InAppBrowser.jsx";
import PcControlCenter from "../components/PcControlCenter.jsx";
import MobileSuperHub from "../components/MobileSuperHub.jsx";
import MobileCodeStudio from "../components/MobileCodeStudio.jsx";
import VectorApexStudio from "../components/VectorApexStudio.jsx";
import {
  APP_CLIENT_VERSION,
  CHAT_SLASH_COMMANDS,
  MODEL_CHOICES,
  addMobileMemory,
  analyzeCameraFrameWithGemini,
  apiFetch,
  applySelectedModelTag,
  executeDirectTool,
  fireDirectMobileWake,
  getColabApiConfig,
  getMobileMemories,
  getSelectedUnifiedModel,
  getWakeConfig,
  isDeepThinkEnabled,
  isFreeChatMode,
  isNativeAndroid,
  isVipActive,
  probeColabServer,
  removeMobileMemory,
  setDeepThinkEnabled,
  setFreeChatMode,
  setSelectedUnifiedModel,
  voicePlayer,
} from "../api.js";
import {
  detectOptimalHereticProfile,
  getLocalAiStatus,
  initLocalQwenEngine,
  isPreferLocalEnabled,
  setPreferLocalEnabled,
  subscribeLocalAiStatus,
} from "../localAiEngine.js";
import { downloadLocalNeuralVoice, getLocalVoiceStatus, subscribeLocalVoiceStatus } from "../localVoiceEngine.js";
import { playChipSwapCinema, playMicDisengage, playMicEngage } from "../soundFx.js";

export default function MobileCompanion({
  pcOnline = true,
  aiState,
  chip = "jarvis",
  customChipNames = {},
  hasGeminiLive = false,
  browserUrl = "",
  browserSeq = 0,
  onSwitchChip,
  onOpenChipDock,
  onOpenCameraVisor,
  onOpenTitanTools,
  onOpenInterpreter,
  onOpenDocReader,
  onTriggerClash,
  onOpenHoloRoute,
  geminiLive,
  telemetry,
  messages,
  threads = [],
  activeThreadId = "",
  onNewThread,
  onSelectThread,
  onDeleteThread,
  onTogglePinThread,
  onRenameThread,
  onExportThread,
  onResetAllChats,
  onStopGeneration,
  onTruncateMessages,
  voice,
  handsFree = false,
  setHandsFree,
  onSendCommand,
  onAppendMessages,
  onWakePc,
  onCheckOnline,
  onOpenSettings,
}) {
  // Mobile opens DIRECTLY into Effective ChatGPT/Claude-grade Chat Mode!
  const [tab, setTab] = useState("chat"); // chat | voice | studio | screen | apps
  const [fullscreenScreen, setFullscreenScreen] = useState(false);
  const [input, setInput] = useState("");
  const [selectedModel, setSelectedModel] = useState(getSelectedUnifiedModel);
  const [deepThink, setDeepThink] = useState(isDeepThinkEnabled);
  const [threadsOpen, setThreadsOpen] = useState(false);
  const [threadQuery, setThreadQuery] = useState("");
  const [editingThreadId, setEditingThreadId] = useState("");
  const [editingTitle, setEditingTitle] = useState("");
  const [resetPanelOpen, setResetPanelOpen] = useState(false);
  const [resetClearMem, setResetClearMem] = useState(false);
  const [pendingImage, setPendingImage] = useState(null); // { name, dataUrl }
  const [pendingFiles, setPendingFiles] = useState([]);
  const [isNetOnline, setIsNetOnline] = useState(() => (typeof navigator === "undefined" ? true : navigator.onLine !== false));
  const [viewportHeight, setViewportHeight] = useState(() =>
    typeof window !== "undefined" && window.visualViewport ? Math.round(window.visualViewport.height) : null
  );
  const [volume, setVolume] = useState(50);
  const [toast, setToast] = useState("");
  const chatFileRef = useRef(null);
  const mobileInputRef = useRef(null);
  const [freeChat, setFreeChat] = useState(() => isFreeChatMode());
  const [analyzingFile, setAnalyzingFile] = useState(false);
  const [studioMode, setStudioMode] = useState("code");
  const [showStudio3D, setShowStudio3D] = useState(false);
  const lastSeenMsgCountRef = useRef(messages.length);
  const [installedApps, setInstalledApps] = useState([]);
  const [appSearch, setAppSearch] = useState("");
  const [torchOn, setTorchOn] = useState(false);
  const [orbOn, setOrbOn] = useState(false);
  const [wakeOn, setWakeOn] = useState(false);
  const [ringerIdx, setRingerIdx] = useState(0); // 0=normal, 1=vibrate, 2=silent
  const [battery, setBattery] = useState(null);
  const [localAi, setLocalAi] = useState(() => getLocalAiStatus());
  const [preferLocal, setPreferLocal] = useState(() => isPreferLocalEnabled());
  const [localVoice, setLocalVoice] = useState(() => getLocalVoiceStatus());
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [memories, setMemories] = useState(() => getMobileMemories());
  const [memInput, setMemInput] = useState("");
  const [homeAddr, setHomeAddr] = useState(() => localStorage.getItem("vector_home_addr") || "");
  const [clockText, setClockText] = useState(() => new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" }));
  const [colabOnline, setColabOnline] = useState(() => Boolean(getColabApiConfig().cachedHealth?.ok));

  useEffect(() => {
    const onOn = () => {
      setIsNetOnline(true);
      notify("Bağlantı geri geldi · Bulut motoru aktif");
    };
    const onOff = () => {
      setIsNetOnline(false);
      notify("Çevrimdışı · Yerel AI yedek devrede");
    };
    window.addEventListener("online", onOn);
    window.addEventListener("offline", onOff);
    return () => {
      window.removeEventListener("online", onOn);
      window.removeEventListener("offline", onOff);
    };
  }, []);

  useEffect(() => {
    const vv = typeof window !== "undefined" ? window.visualViewport : null;
    if (!vv) return;
    const syncVv = () => setViewportHeight(Math.round(vv.height));
    vv.addEventListener("resize", syncVv);
    return () => vv.removeEventListener("resize", syncVv);
  }, []);

  useEffect(() => {
    const id = setInterval(() => {
      if (!document.hidden) setClockText(new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" }));
    }, 20000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (messages.length > lastSeenMsgCountRef.current) {
      const last = messages[messages.length - 1];
      if (last?.role === "assistant" && tab === "voice") {
        const txt = String(last.text || "");
        if (txt.includes("```") || txt.includes("[[IMG:") || txt.includes("[[DIAG:") || txt.length > 180) {
          setTab("chat");
        }
      }
    }
    lastSeenMsgCountRef.current = messages.length;
  }, [messages, tab]);

  useEffect(() => subscribeLocalAiStatus(setLocalAi), []);
  useEffect(() => subscribeLocalVoiceStatus(setLocalVoice), []);
  useEffect(() => {
    const onColab = (ev) => setColabOnline(Boolean(ev?.detail?.health?.ok || getColabApiConfig().cachedHealth?.ok));
    window.addEventListener("vector-colab-status", onColab);
    if (getColabApiConfig().url) {
      probeColabServer({ timeoutMs: 2500 }).then((h) => setColabOnline(Boolean(h?.ok)));
    }
    return () => window.removeEventListener("vector-colab-status", onColab);
  }, []);
  useEffect(() => {
    window.__onOtaStatus = (msg) => { if (msg) notify(String(msg)); };
    return () => { delete window.__onOtaStatus; };
  }, []);

  useEffect(() => {
    const readBat = () => {
      if (document.hidden) return;
      try {
        if (window.AndroidJarvis?.getBatteryJson) {
          const b = JSON.parse(window.AndroidJarvis.getBatteryJson());
          if (b && b.level >= 0) setBattery(b);
        }
      } catch {}
    };
    readBat();
    const t = setInterval(readBat, 25000);
    return () => clearInterval(t);
  }, []);

  const buzz = () => {
    try {
      if (navigator.vibrate) navigator.vibrate(14);
    } catch {}
  };

  useEffect(() => {
    if (browserSeq > 0 && browserUrl) {
      setTab("browser");
    }
  }, [browserSeq, browserUrl]);

  useEffect(() => {
    if (tab !== "apps" || !pcOnline) return;
    apiFetch(`/api/apps?q=${encodeURIComponent(appSearch)}`)
      .then((r) => setInstalledApps(r.apps || []))
      .catch(() => {});
  }, [tab, appSearch, pcOnline]);

  const notify = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 2400);
  };

  const autoGrowMobileInput = (el) => {
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 116)}px`;
  };

  const sendMobileChatPrompt = async (raw) => {
    const clean = String(raw || "").trim();
    if (pendingImage) {
      const snap = pendingImage;
      setPendingImage(null);
      setAnalyzingFile(true);
      const userQuestion = clean || "Bu görseli veya ekran görüntüsünü detaylı incele. İçinde hata, kod, soru veya metin varsa net Türkçe çözümünü ver.";
      notify("120B Vision görseli inceliyor...");
      try {
        const res = await analyzeCameraFrameWithGemini(snap.dataUrl, userQuestion, chip);
        const items = [
          { role: "user", text: `${clean ? `${clean}\n` : ""}📎 ${snap.name}\n[[IMG:${snap.dataUrl}]]`, ts: Date.now() },
          { role: "assistant", text: res?.reply || "Görsel incelenemedi.", mode: "chat-vision", ts: Date.now() },
        ];
        if (typeof onAppendMessages === "function") {
          onAppendMessages(items);
        } else {
          onSendCommand(`Görseli inceledin: ${res?.reply || ""}`, "mobile");
        }
      } catch {
        notify("Görsel okunamadı.");
      } finally {
        setAnalyzingFile(false);
      }
      if (mobileInputRef.current) mobileInputRef.current.style.height = "auto";
      return;
    }
    const filesSnap = pendingFiles;
    if (filesSnap.length > 0) {
      setPendingFiles([]);
      const merged = buildPromptWithAttachments(clean, filesSnap);
      const tagged = applySelectedModelTag(merged, selectedModel, deepThink);
      onSendCommand(tagged, "mobile");
      if (mobileInputRef.current) mobileInputRef.current.style.height = "auto";
      return;
    }
    if (!clean) return;
    const tagged = clean.startsWith("/") ? clean : applySelectedModelTag(clean, selectedModel, deepThink);
    onSendCommand(tagged, "mobile");
    if (mobileInputRef.current) mobileInputRef.current.style.height = "auto";
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (aiState === "thinking") {
      buzz();
      onStopGeneration?.();
      notify("Yanıt durduruldu");
      return;
    }
    if (!input.trim() && !pendingImage) return;
    sendMobileChatPrompt(input.trim());
    setInput("");
  };

  // Unified Voice Click on Mobile:
  // 1) PC Online -> PC Gemini 3.8 Live bridge
  // 2) PC Offline + Gemini API Key -> DIRECT-TO-GOOGLE Gemini 3.8 Live 24kHz voice (ZERO Google Assistant popup!)
  const handleMobileVoiceClick = () => {
    buzz();
    if (geminiLive?.connected || geminiLive?.connecting) {
      playMicDisengage();
      geminiLive.stopLive();
      return;
    }
    playMicEngage(chip);
    if (pcOnline && hasGeminiLive) {
      geminiLive.startLive();
      return;
    }
    const w = getWakeConfig();
    const directKey =
      w.gemini_api_key ||
      (isNativeAndroid() && typeof window.AndroidJarvis?.getGeminiKey === "function"
        ? window.AndroidJarvis.getGeminiKey()
        : "");
    if (directKey) {
      geminiLive.startLive({ directKey, chip });
      return;
    }
    // 0-API-Key Hands-Free Continuous Live Duplex Loop (with instant barge-in!)
    if (handsFree) {
      if (aiState === "speaking") {
        voicePlayer.stop();
        voice.startSingleListen();
        return;
      }
      playMicDisengage();
      setHandsFree?.(false);
      voicePlayer.stop();
      voice.stopAll();
      return;
    }
    setHandsFree?.(true);
    voicePlayer.stop();
    voice.startSingleListen();
  };

  const triggerWake = async () => {
    buzz();
    if (onWakePc) {
      const r = await onWakePc();
      notify(r.ok ? "PC uyandırma sinyali gönderildi!" : "Wi-Fi WoL veya Telegram ayarla.");
      return;
    }
    const r = await fireDirectMobileWake();
    notify(r.ok ? "PC uyandırma sinyali gönderildi!" : r.error);
  };

  const triggerPower = async (action, label) => {
    if ((action === "shutdown" || action === "restart") && !window.confirm(`PC ${label} yapılsın mı?`)) return;
    await executeDirectTool("power_control", { action });
    notify(`Komut gönderildi: ${label}`);
  };

  const isZeroKeyLive = Boolean(handsFree && !geminiLive?.connected);
  const isListeningNow = Boolean(geminiLive?.connected || isZeroKeyLive || voice.listening);
  const effectiveState =
    geminiLive?.connected || isZeroKeyLive
      ? aiState === "idle"
        ? "listening"
        : aiState
      : voice.listening && aiState === "idle"
      ? "listening"
      : aiState;

  const lastMsg = messages[messages.length - 1];
  const subtitleText =
    geminiLive?.liveStatus
      ? geminiLive.liveStatus
      : voice.interimText
      ? `"${voice.interimText}"`
      : isZeroKeyLive && aiState === "speaking"
      ? "Konuşuyor · Sözünü kesmek için Çekirdeğe dokun"
      : isZeroKeyLive && voice.listening
      ? "Canlı Sohbet aktif — seni dinliyorum..."
      : lastMsg?.text && !String(lastMsg.text).includes("```")
      ? String(lastMsg.text).slice(0, 140)
      : "Canlı Sohbet için Çekirdeğe dokun (0-API)";

  return (
    <div
      className="hud-bg"
      style={{
        width: "100%",
        height: viewportHeight ? `${viewportHeight}px` : "100dvh",
        maxWidth: "100vw",
        overflow: "hidden",
        display: "grid",
        gridTemplateRows: "56px minmax(0, 1fr) 74px",
        position: "relative",
      }}
    >
      {/* ZERO-CHROME CINEMA OS — Floating Top Dynamic Status Pill */}
      <header
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: "8px 10px 0",
          minWidth: 0,
        }}
      >
        <div
          style={{
            width: "100%",
            maxWidth: 480,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "5px 10px",
            borderRadius: 999,
            background: "rgba(6, 13, 26, 0.9)",
            border: "1px solid rgba(148, 163, 184, 0.22)",
            boxShadow: "0 8px 28px rgba(0,0,0,0.48), inset 0 1px 0 rgba(255,255,255,0.06)",
            gap: 6,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 6, minWidth: 0, overflow: "hidden" }}>
            <span
              className="pulse-dot"
              style={{
                flexShrink: 0,
                background: geminiLive?.connected || isZeroKeyLive ? "#00ff88" : pcOnline ? "var(--cyan)" : "#ff9900",
                boxShadow: `0 0 8px ${geminiLive?.connected || isZeroKeyLive ? "#00ff88" : "var(--cyan)"}`,
              }}
            />
            <span
              className="mono"
              style={{
                fontSize: 12,
                fontWeight: 800,
                color: "var(--cyan)",
                letterSpacing: "0.14em",
                whiteSpace: "nowrap",
              }}
            >
              {customChipNames[chip] || (chip === "ultron" ? "V.O.I.D." : chip === "friday" ? "N.O.V.A." : "V.E.C.T.O.R.")}
            </span>
            <span className="hud-badge" style={{ fontSize: 8.5, padding: "2px 6px", flexShrink: 0, borderRadius: 999 }}>
              {geminiLive?.connected ? "LIVE" : isZeroKeyLive ? "CANLI" : pcOnline ? "PC" : `v${APP_CLIENT_VERSION.split(".").slice(0, 2).join(".")}`}
            </span>
            {!isNetOnline && (
              <span
                className="hud-badge"
                style={{
                  fontSize: 8.5,
                  padding: "2px 6px",
                  flexShrink: 0,
                  borderRadius: 999,
                  color: "#fb7185",
                  borderColor: "rgba(251,113,133,0.5)",
                  background: "rgba(244,63,94,0.14)",
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 3,
                }}
              >
                <WifiOff size={9} /> ÇEVRİMDIŞI
              </span>
            )}
            {colabOnline && (
              <span
                className="hud-badge"
                style={{
                  fontSize: 8.5,
                  padding: "2px 6px",
                  flexShrink: 0,
                  borderRadius: 999,
                  color: "#4ade80",
                  borderColor: "rgba(74,222,128,0.55)",
                  background: "rgba(74,222,128,0.14)",
                  fontWeight: 800,
                }}
              >
                COLAB
              </span>
            )}
            {isVipActive() && (
              <span
                className="hud-badge"
                style={{
                  fontSize: 8.5,
                  padding: "2px 6px",
                  flexShrink: 0,
                  borderRadius: 999,
                  color: "#ffd166",
                  borderColor: "rgba(255,209,102,0.55)",
                  background: "rgba(255,209,102,0.14)",
                  fontWeight: 800,
                }}
              >
                VIP
              </span>
            )}
            {battery && (
              <span className="mono" style={{ fontSize: 9.5, color: "#94a3b8", flexShrink: 0 }}>
                %{battery.level}{battery.charging ? "⚡" : ""}
              </span>
            )}
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 6, flexShrink: 0 }}>
            <button
              className={`hud-btn ${showStudio3D ? "active" : ""}`}
              style={{ padding: "6px 8px", borderRadius: 999 }}
              onClick={() => { buzz(); setShowStudio3D(true); }}
              title="VECTOR-APEX 3D Stüdyo"
            >
              <Box size={13} />
            </button>
            <button
              className="hud-btn emerald"
              style={{ padding: "6px 8px", borderRadius: 999 }}
              onClick={() => {
                buzz();
                if (window.AndroidJarvis?.forceOtaSync) {
                  notify("OTA güncellemesi kontrol ediliyor...");
                  window.AndroidJarvis.forceOtaSync();
                } else {
                  window.location.reload();
                }
              }}
              title="OTA Güncelle / Yenile"
            >
              <RotateCcw size={13} />
            </button>
            <button
              className="hud-btn"
              style={{ padding: "6px 8px", borderRadius: 999 }}
              onClick={() => {
                buzz();
                if (pcOnline) onOpenSettings?.();
                else {
                  notify("PC çevrimdışı · Bağlantı taranıyor (Ayarlar için PC açık olmalı)");
                  onCheckOnline?.();
                }
              }}
              title="Ayarlar / Bağlantı Kontrol"
            >
              <Settings size={13} />
            </button>
          </div>
        </div>
      </header>

      {/* Main Stage (Zero Horizontal Overflow & Breathable Vertical Rhythm) */}
      <main style={{ minHeight: 0, minWidth: 0, padding: "8px 14px 10px", display: "flex", flexDirection: "column", gap: 10, overflow: "hidden" }}>
        {toast && (
          <div className="hud-badge ok" style={{ justifyContent: "center", padding: "6px 12px", fontSize: 11, flexShrink: 0, borderRadius: 999 }}>
            {toast}
          </div>
        )}

        {/* TAB 1: ZERO-NOISE LUXURY CORE STAGE — v53.0 Breathable Spatial Glass */}
        {tab === "voice" && (
          <div style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "space-between", gap: 10, position: "relative" }}>
            <div style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 14, position: "relative", width: "100%" }}>
              {/* Breathing Neon Plasma Aura behind Core */}
              <div
                aria-hidden="true"
                style={{
                  position: "absolute",
                  width: 268,
                  height: 268,
                  borderRadius: "50%",
                  pointerEvents: "none",
                  background:
                    chip === "ultron"
                      ? "radial-gradient(circle, rgba(255,26,60,0.24) 0%, rgba(192,38,211,0.06) 54%, transparent 74%)"
                      : chip === "friday"
                      ? "radial-gradient(circle, rgba(255,170,34,0.24) 0%, rgba(255,94,58,0.06) 54%, transparent 74%)"
                      : "radial-gradient(circle, rgba(0,240,255,0.24) 0%, rgba(59,130,246,0.06) 54%, transparent 74%)",
                  transform: effectiveState === "speaking" || effectiveState === "listening" ? "scale(1.1)" : "scale(0.96)",
                  transition: "transform 0.4s cubic-bezier(0.22, 1, 0.36, 1)",
                }}
              />
              <JarvisCoreCanvas
                state={effectiveState}
                chip={chip}
                liveActive={Boolean(geminiLive?.connected || isZeroKeyLive)}
                size={typeof window !== "undefined" ? Math.min(246, Math.max(188, Math.round(window.innerHeight * 0.30))) : 228}
                micLevel={geminiLive?.connected ? geminiLive.liveMicLevel : voice.micLevel}
                onClick={handleMobileVoiceClick}
              />
              <LiveVoiceWave
                state={effectiveState}
                chip={chip}
                micLevel={geminiLive?.connected ? geminiLive.liveMicLevel : voice.micLevel}
                width={186}
                height={18}
              />
              <div
                style={{
                  width: "100%",
                  maxWidth: 336,
                  maxHeight: 78,
                  overflowY: "auto",
                  textAlign: "center",
                  fontSize: 13.5,
                  fontWeight: 500,
                  lineHeight: 1.48,
                  color: "var(--text-main)",
                  padding: "6px 14px",
                  letterSpacing: "0.01em",
                }}
              >
                {subtitleText}
              </div>

              {/* Minimal Floating Pill Chip Switcher */}
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 5,
                  padding: "4px 5px",
                  borderRadius: 999,
                  background: "rgba(3, 9, 20, 0.72)",
                  border: "1px solid var(--border-hud)",
                }}
              >
                {[
                  { id: "jarvis", lbl: "V.E.C.T.O.R.", cls: "active" },
                  { id: "friday", lbl: "N.O.V.A.", cls: "friday" },
                  { id: "ultron", lbl: "V.O.I.D.", cls: "ultron" },
                ].map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    className={`hud-btn ${chip === c.id ? c.cls : ""}`}
                    style={{ padding: "5px 12px", fontSize: 10, borderRadius: 999, border: chip === c.id ? undefined : "1px solid transparent", background: chip === c.id ? undefined : "transparent" }}
                    onClick={() => {
                      buzz();
                      playChipSwapCinema(c.id);
                      onSwitchChip?.(c.id);
                      if (geminiLive?.connected) {
                        geminiLive.stopLive();
                        const w = getWakeConfig();
                        const dk = w.gemini_api_key || window.AndroidJarvis?.getGeminiKey?.() || "";
                        setTimeout(() => (pcOnline ? geminiLive.startLive() : dk && geminiLive.startLive({ directKey: dk, chip: c.id, announce: true })), 320);
                      }
                    }}
                  >
                    {c.lbl}
                  </button>
                ))}
              </div>
            </div>

            {/* Clean 4-Pill Luxury Quick Actions Strip */}
            <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 6, width: "100%", flexShrink: 0 }}>
              <button type="button" className="hud-btn" style={{ padding: "8px 4px", fontSize: 10, borderRadius: 16 }} onClick={() => { buzz(); setStudioMode("image"); setTab("studio"); }}>
                🎨 Görsel
              </button>
              <button type="button" className="hud-btn" style={{ padding: "8px 4px", fontSize: 10, borderRadius: 16 }} onClick={() => { buzz(); setStudioMode("code"); setTab("studio"); }}>
                💻 Stüdyo
              </button>
              <button type="button" className="hud-btn" style={{ padding: "8px 4px", fontSize: 10, borderRadius: 16 }} onClick={() => { buzz(); onOpenCameraVisor?.(); }}>
                📷 120B
              </button>
              <button type="button" className="hud-btn" style={{ padding: "8px 4px", fontSize: 10, borderRadius: 16 }} onClick={() => { buzz(); setTab("chat"); onSendCommand?.("oyunda takılma var çöz", "mobile"); }}>
                ⚡ Oyun
              </button>
            </div>

            {/* Bottom Floating Glass Capsule + 1-Tap Control Center Button */}
            <form
              onSubmit={handleSubmit}
              style={{
                width: "100%",
                padding: "6px 7px",
                borderRadius: 999,
                background: "rgba(2, 11, 18, 0.88)",
                border: "1px solid var(--border-hud)",
                boxShadow: "0 10px 30px rgba(0,0,0,0.55)",
                display: "flex",
                alignItems: "center",
                gap: 6,
                flexShrink: 0,
              }}
            >
              <button
                type="button"
                className={`hud-btn ${isListeningNow ? "emerald" : "active"}`}
                style={{ padding: "9px 12px", flexShrink: 0, borderRadius: 999 }}
                onClick={handleMobileVoiceClick}
              >
                {isListeningNow ? <MicOff size={15} /> : <Mic size={15} />}
                <span className="mono" style={{ fontSize: 10 }}>
                  {geminiLive?.connected ? "LIVE" : pcOnline && hasGeminiLive ? "LIVE" : "KONUŞ"}
                </span>
              </button>
              <input
                className="hud-input"
                style={{ border: "none", background: "transparent", padding: "7px 4px", minWidth: 0 }}
                placeholder="Komut yaz veya konuş..."
                value={input}
                onChange={(e) => setInput(e.target.value)}
              />
              <button type="submit" className="hud-btn active" style={{ padding: "9px 11px", flexShrink: 0, borderRadius: 999 }}>
                <Send size={14} />
              </button>
              <button
                type="button"
                className={`hud-btn ${drawerOpen ? "emerald" : ""}`}
                style={{ padding: "9px 10px", flexShrink: 0, borderRadius: 999 }}
                onClick={() => {
                  buzz();
                  setDrawerOpen((v) => !v);
                }}
                title="Kontrol Merkezi"
              >
                <SlidersHorizontal size={14} />
              </button>
            </form>

            {/* Slide-Up Control Center Bottom Sheet */}
            {drawerOpen && (
              <div
                onClick={(e) => { if (e.target === e.currentTarget) setDrawerOpen(false); }}
                style={{
                  position: "fixed",
                  inset: 0,
                  zIndex: 85,
                  background: "rgba(1, 5, 10, 0.68)",
                  display: "flex",
                  alignItems: "flex-end",
                  justifyContent: "center",
                }}
              >
                <div className="apex-sheet">
                  <div className="apex-sheet-handle" />
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                    <span className="mono" style={{ fontSize: 11.5, fontWeight: 800, color: "var(--cyan)", letterSpacing: "0.16em" }}>
                      {customChipNames[chip] || (chip === "ultron" ? "V.O.I.D." : chip === "friday" ? "N.O.V.A." : "V.E.C.T.O.R.")} · v{APP_CLIENT_VERSION}
                    </span>
                    <button className="hud-btn" style={{ padding: "5px 8px", borderRadius: 999 }} onClick={() => setDrawerOpen(false)}>
                      <X size={13} />
                    </button>
                  </div>

                  {/* SECTION 1: HIZLI DONANIM DOCK (4'lü ferah satır) */}
                  <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                    <span className="mono" style={{ fontSize: 9.5, color: "#64748b", letterSpacing: "0.14em" }}>HIZLI KONTROL</span>
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 7 }}>
                      <button
                        type="button"
                        className={`hud-btn ${torchOn ? "active" : ""}`}
                        style={{ padding: "10px 4px", fontSize: 10, flexDirection: "column", gap: 4, borderRadius: 14 }}
                        onClick={() => {
                          buzz();
                          const next = !torchOn;
                          setTorchOn(next);
                          window.AndroidJarvis?.setFlashlight?.(next);
                        }}
                      >
                        <span style={{ fontSize: 16 }}>🔦</span><span>{torchOn ? "Açık" : "Fener"}</span>
                      </button>
                      <button
                        type="button"
                        className="hud-btn"
                        style={{ padding: "10px 4px", fontSize: 10, flexDirection: "column", gap: 4, borderRadius: 14 }}
                        onClick={() => {
                          buzz();
                          const modes = ["normal", "vibrate", "silent"];
                          const nextIdx = (ringerIdx + 1) % 3;
                          setRingerIdx(nextIdx);
                          window.AndroidJarvis?.setRingerMode?.(modes[nextIdx]);
                        }}
                      >
                        <span style={{ fontSize: 16 }}>🔊</span><span>{["Sesli", "Titreş", "Sessiz"][ringerIdx]}</span>
                      </button>
                      <button
                        type="button"
                        className={`hud-btn ${orbOn ? "emerald" : ""}`}
                        style={{ padding: "10px 4px", fontSize: 10, flexDirection: "column", gap: 4, borderRadius: 14 }}
                        onClick={() => {
                          buzz();
                          const next = !orbOn;
                          setOrbOn(next);
                          if (window.AndroidJarvis?.toggleFloatingOrb) {
                            window.AndroidJarvis.toggleFloatingOrb(next);
                            notify(next ? "🛸 Yüzen Küre aktif!" : "Yüzen Küre kapatıldı.");
                          } else notify("Sadece Android APK'da çalışır.");
                        }}
                      >
                        <span style={{ fontSize: 16 }}>🛸</span><span>{orbOn ? "Küre ON" : "Küre"}</span>
                      </button>
                      <button
                        type="button"
                        className={`hud-btn ${wakeOn ? "emerald" : ""}`}
                        style={{ padding: "10px 4px", fontSize: 10, flexDirection: "column", gap: 4, borderRadius: 14 }}
                        onClick={() => {
                          buzz();
                          const next = !wakeOn;
                          setWakeOn(next);
                          if (window.AndroidJarvis?.setWakeWordEnabled) {
                            window.AndroidJarvis.setWakeWordEnabled(next);
                            notify(next ? "👂 'Hey Aegis' uyandırma AÇIK!" : "Uyandırma kapatıldı.");
                          } else notify("Sadece Android APK'da çalışır.");
                        }}
                      >
                        <span style={{ fontSize: 16 }}>👂</span><span>{wakeOn ? "Dinliyor" : "Hey Aegis"}</span>
                      </button>
                    </div>
                  </div>

                  {/* SECTION 2: SÜPER MODÜLLER (2'li büyük ferah kartlar) */}
                  <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                    <span className="mono" style={{ fontSize: 9.5, color: "#64748b", letterSpacing: "0.14em" }}>MODÜLLER</span>
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 8 }}>
                      <button
                        type="button"
                        className="hud-btn emerald"
                        style={{ padding: "11px 12px", borderRadius: 14, justifyContent: "flex-start", gap: 9, textAlign: "left" }}
                        onClick={() => { buzz(); setDrawerOpen(false); onOpenInterpreter?.(); }}
                      >
                        <span style={{ fontSize: 18 }}>🌐</span>
                        <div style={{ display: "flex", flexDirection: "column" }}>
                          <span style={{ fontSize: 11.5, fontWeight: 700 }}>Canlı Çeviri</span>
                          <span style={{ fontSize: 9.5, opacity: 0.72 }}>32 dil sesli tercüman</span>
                        </div>
                      </button>
                      <button
                        type="button"
                        className="hud-btn active"
                        style={{ padding: "11px 12px", borderRadius: 14, justifyContent: "flex-start", gap: 9, textAlign: "left" }}
                        onClick={() => { buzz(); setDrawerOpen(false); onOpenDocReader?.(); }}
                      >
                        <span style={{ fontSize: 18 }}>📄</span>
                        <div style={{ display: "flex", flexDirection: "column" }}>
                          <span style={{ fontSize: 11.5, fontWeight: 700 }}>Belge &amp; PDF</span>
                          <span style={{ fontSize: 9.5, opacity: 0.72 }}>Özet &amp; sınav sorusu</span>
                        </div>
                      </button>
                      <button
                        type="button"
                        className="hud-btn"
                        style={{ padding: "11px 12px", borderRadius: 14, justifyContent: "flex-start", gap: 9, textAlign: "left" }}
                        onClick={() => { buzz(); setDrawerOpen(false); onOpenTitanTools?.("mega40"); }}
                      >
                        <span style={{ fontSize: 18 }}>⚡</span>
                        <div style={{ display: "flex", flexDirection: "column" }}>
                          <span style={{ fontSize: 11.5, fontWeight: 700 }}>Araç Merkezi</span>
                          <span style={{ fontSize: 9.5, opacity: 0.72 }}>Makro, Görev, Hesap, QR</span>
                        </div>
                      </button>
                      <button
                        type="button"
                        className="hud-btn ultron"
                        style={{ padding: "11px 12px", borderRadius: 14, justifyContent: "flex-start", gap: 9, textAlign: "left" }}
                        onClick={() => { buzz(); setDrawerOpen(false); onTriggerClash?.(); }}
                      >
                        <span style={{ fontSize: 18 }}>⚔️</span>
                        <div style={{ display: "flex", flexDirection: "column" }}>
                          <span style={{ fontSize: 11.5, fontWeight: 700 }}>Çip Kapışması</span>
                          <span style={{ fontSize: 9.5, opacity: 0.72 }}>V.E.C.T.O.R. vs V.O.I.D.</span>
                        </div>
                      </button>
                    </div>
                  </div>

                  {/* SECTION 3: ÇEKİRDEK & SİSTEM (3'lü temiz satır) */}
                  <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                    <span className="mono" style={{ fontSize: 9.5, color: "#64748b", letterSpacing: "0.14em" }}>ÇEKİRDEK &amp; SİSTEM</span>
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 7 }}>
                      <button
                        type="button"
                        className={`hud-btn ${localAi.ready ? "emerald" : localAi.loading ? "active" : ""}`}
                        style={{ padding: "10px 6px", fontSize: 10, flexDirection: "column", gap: 4, borderRadius: 14 }}
                        disabled={localAi.loading}
                        onClick={async () => {
                          buzz();
                          if (localAi.ready) {
                            const nextPref = !preferLocal;
                            setPreferLocal(nextPref);
                            setPreferLocalEnabled(nextPref);
                            notify(nextPref ? "Heretic 4B Yerel Öncelik AÇIK!" : "Hibrit Mod: Online bulut, offline Heretic 4B.");
                            return;
                          }
                          const prof = detectOptimalHereticProfile();
                          notify(`Heretic ${prof.label} indiriliyor (RAM: ${prof.ram.toFixed(1)} GB)...`);
                          const ok = await initLocalQwenEngine(true);
                          if (ok) {
                            setPreferLocal(true);
                            setPreferLocalEnabled(true);
                            notify("Heretic 4B Sansürsüz Yerel Çekirdek HAZIR!");
                          } else if (getLocalAiStatus().error) notify(getLocalAiStatus().error);
                        }}
                      >
                        <span>🔥</span>
                        <span>{localAi.ready ? (preferLocal ? "Heretic ON" : "Heretic OK") : localAi.loading ? `%${localAi.progress}` : "Heretic 4B"}</span>
                      </button>
                      <button
                        type="button"
                        className={`hud-btn ${localVoice.ready ? "emerald" : localVoice.loading ? "active" : ""}`}
                        style={{ padding: "10px 6px", fontSize: 10, flexDirection: "column", gap: 4, borderRadius: 14 }}
                        disabled={localVoice.loading}
                        onClick={async () => {
                          buzz();
                          if (localVoice.ready) { notify("Offline Nöral Türkçe Ses aktif!"); return; }
                          notify("Offline Nöral Türkçe Ses (~60 MB) indiriliyor...");
                          const ok = await downloadLocalNeuralVoice();
                          if (ok) notify("Offline Nöral Ses hazır!");
                          else if (getLocalVoiceStatus().error) notify(getLocalVoiceStatus().error);
                        }}
                      >
                        <span>🗣️</span>
                        <span>{localVoice.ready ? "Nöral Ses" : localVoice.loading ? `%${localVoice.progress}` : "Offline Ses"}</span>
                      </button>
                      <button
                        type="button"
                        className="hud-btn active"
                        style={{ padding: "10px 6px", fontSize: 10, flexDirection: "column", gap: 4, borderRadius: 14 }}
                        onClick={() => {
                          buzz();
                          setDrawerOpen(false);
                          setStudioMode("image");
                          setTab("studio");
                        }}
                      >
                        <span>🎨</span><span>Görsel Stüdyo</span>
                      </button>
                      <button
                        type="button"
                        className="hud-btn"
                        style={{ padding: "10px 6px", fontSize: 10, flexDirection: "column", gap: 4, borderRadius: 14 }}
                        onClick={() => {
                          buzz();
                          setDrawerOpen(false);
                          setTab("apps");
                        }}
                      >
                        <span>📊</span><span>Limit &amp; Kasa</span>
                      </button>
                      <button
                        type="button"
                        className="hud-btn"
                        style={{ padding: "10px 6px", fontSize: 10, flexDirection: "column", gap: 4, borderRadius: 14 }}
                        onClick={() => {
                          buzz();
                          setDrawerOpen(false);
                          window.__onCarBluetoothEvent?.({ connected: true, device: "A.E.G.I.S. AUTO" });
                        }}
                      >
                        <span>🚗</span><span>Araç Modu</span>
                      </button>
                      <button
                        type="button"
                        className="hud-btn"
                        style={{ padding: "10px 6px", fontSize: 10, flexDirection: "column", gap: 4, borderRadius: 14 }}
                        onClick={() => {
                          buzz();
                          const online = navigator.onLine !== false ? "Ağ OK" : "Offline";
                          const bridge = window.AndroidJarvis ? "Android OK" : "Web";
                          const ai = localAi.ready ? "Heretic OK" : "Bulut OK";
                          notify(`🩺 ${online} · ${bridge} · ${ai} · Stüdyo Ses`);
                        }}
                      >
                        <span>🩺</span><span>Sistem Testi</span>
                      </button>
                      {!pcOnline ? (
                        <button
                          type="button"
                          className="hud-btn emerald"
                          style={{ padding: "10px 6px", fontSize: 10, flexDirection: "column", gap: 4, borderRadius: 14 }}
                          onClick={() => { setDrawerOpen(false); triggerWake(); }}
                        >
                          <span>⚡</span><span>PC Aç</span>
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="hud-btn"
                          style={{ padding: "10px 6px", fontSize: 10, flexDirection: "column", gap: 4, borderRadius: 14 }}
                          onClick={() => {
                            setDrawerOpen(false);
                            if (geminiLive?.connected) geminiLive.toggleLiveScreenVision();
                            else onSendCommand("Ekranıma bak, ekranda ne var?", "mobile");
                          }}
                        >
                          <span>👁️</span><span>PC Ekran</span>
                        </button>
                      )}
                    </div>
                  </div>

                  {/* SECTION 4: TEK DOKUNUŞ KOMUTLAR (Temiz yatay kaydırmalı şerit) */}
                  <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                    <span className="mono" style={{ fontSize: 9.5, color: "#64748b", letterSpacing: "0.14em" }}>HIZLI KOMUTLAR</span>
                    <div className="no-scrollbar" style={{ display: "flex", gap: 7, overflowX: "auto", paddingBottom: 2 }}>
                      {[
                        { ico: "🌅", lbl: "Günaydın", cmd: "Günaydın" },
                        { ico: "🏠", lbl: "Eve Dönüş", cmd: "Eve gidiyorum" },
                        { ico: "💵", lbl: "Dolar/Altın", cmd: "Dolar, euro, gram altın ve bitcoin kaç oldu?" },
                        { ico: "🗺️", lbl: "3D Harita", cmd: "Kadıköy yol tarifi" },
                        { ico: "🌤️", lbl: "Hava", cmd: "İstanbul hava durumu nasıl?" },
                        { ico: "🌋", lbl: "Deprem", cmd: "Son depremler neler?" },
                      ].map((it) => (
                        <button
                          key={it.lbl}
                          type="button"
                          className="hud-btn"
                          style={{ padding: "7px 11px", fontSize: 10.5, borderRadius: 999, whiteSpace: "nowrap", flexShrink: 0 }}
                          onClick={() => {
                            buzz();
                            setDrawerOpen(false);
                            onSendCommand(it.cmd, "mobile");
                          }}
                        >
                          {it.ico} {it.lbl}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Memory Center & Home Address Profile */}
                  <div
                    style={{
                      borderTop: "1px solid var(--border-hud)",
                      paddingTop: 9,
                      display: "flex",
                      flexDirection: "column",
                      gap: 6,
                    }}
                  >
                    <div className="mono" style={{ fontSize: 9.5, color: "var(--cyan)", letterSpacing: "0.14em" }}>
                      KALICI HAFIZA & EV ADRESİ
                    </div>
                    <div style={{ display: "flex", gap: 5 }}>
                      <input
                        className="hud-input"
                        style={{ flex: 1, padding: "5px 8px", fontSize: 11 }}
                        placeholder="Ev adresi (ör. Kadıköy Moda)..."
                        value={homeAddr}
                        onChange={(e) => {
                          setHomeAddr(e.target.value);
                          localStorage.setItem("vector_home_addr", e.target.value);
                        }}
                      />
                      <button
                        type="button"
                        className="hud-btn active"
                        style={{ padding: "5px 8px", fontSize: 10 }}
                        onClick={() => {
                          buzz();
                          setDrawerOpen(false);
                          onOpenCameraVisor?.();
                        }}
                      >
                        📷 Göz
                      </button>
                    </div>
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        if (!memInput.trim()) return;
                        addMobileMemory(memInput.trim());
                        setMemories(getMobileMemories());
                        setMemInput("");
                      }}
                      style={{ display: "flex", gap: 5 }}
                    >
                      <input
                        className="hud-input"
                        style={{ flex: 1, padding: "5px 8px", fontSize: 11 }}
                        placeholder="Kalıcı bilgi ekle (ör. Arabam siyah BMW)..."
                        value={memInput}
                        onChange={(e) => setMemInput(e.target.value)}
                      />
                      <button type="submit" className="hud-btn emerald" style={{ padding: "5px 9px", fontSize: 10 }}>
                        Kaydet
                      </button>
                    </form>
                    {memories.length > 0 && (
                      <div style={{ display: "flex", flexWrap: "wrap", gap: 4, maxHeight: 68, overflowY: "auto" }}>
                        {memories.slice(0, 8).map((m, idx) => (
                          <button
                            key={idx}
                            type="button"
                            className="hud-badge"
                            style={{ fontSize: 9.5, padding: "3px 7px", cursor: "pointer" }}
                            onClick={() => setMemories(removeMobileMemory(idx))}
                            title="Silmek için dokun"
                          >
                            {m} ✕
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 2: DIRECT EFFECTIVE MOBILE CHATGPT / GEMINI / CLAUDE CHAT MODE */}
        {tab === "chat" && (
          <div style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column", gap: 7, position: "relative" }}>
            {/* Clean ChatGPT/Claude Top Control Bar: Threads + VECTOR-APEX MOTOR Selector + New Chat + 3D */}
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6, flexShrink: 0 }}>
              <button
                type="button"
                className={`hud-btn ${threadsOpen ? "active" : ""}`}
                style={{ padding: "5px 9px", fontSize: 10.5, borderRadius: 10, display: "inline-flex", alignItems: "center", gap: 5 }}
                onClick={() => { buzz(); setThreadsOpen((v) => !v); }}
                title="Sohbet Geçmişi"
              >
                <History size={13} />
                <span>{threads.length}</span>
              </button>

              <select
                className="hud-input mono"
                value={selectedModel}
                onChange={(e) => {
                  const id = setSelectedUnifiedModel(e.target.value);
                  setSelectedModel(id);
                  const chosen = MODEL_CHOICES.find((m) => m.id === id);
                  notify(`Motor: ${chosen?.short || "VECTOR-APEX"}`);
                }}
                style={{
                  flex: 1,
                  minWidth: 0,
                  padding: "6px 10px",
                  fontSize: 11,
                  fontWeight: 700,
                  borderRadius: 999,
                  color: "#f8fafc",
                  background: "rgba(10, 20, 36, 0.9)",
                  border: "1px solid rgba(56, 189, 248, 0.42)",
                  textAlign: "center",
                }}
              >
                {MODEL_CHOICES.map((mc) => (
                  <option key={mc.id} value={mc.id}>
                    {mc.label}
                  </option>
                ))}
              </select>

              <button
                type="button"
                className="hud-btn active"
                style={{ padding: "5px 9px", fontSize: 10.5, borderRadius: 10, display: "inline-flex", alignItems: "center", gap: 4 }}
                onClick={() => { buzz(); onNewThread?.(); notify("Yeni sohbet açıldı"); }}
                title="Yeni Sohbet"
              >
                <Plus size={13} />
              </button>
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "5px 9px", fontSize: 10.5, borderRadius: 10, display: "inline-flex", alignItems: "center", gap: 4 }}
                onClick={() => { buzz(); setShowStudio3D(true); }}
                title="3D & Blender Astra Stüdyo"
              >
                <Box size={13} />
              </button>
            </div>

            {analyzingFile && (
              <div style={{ display: "flex", justifyContent: "center", flexShrink: 0 }}>
                <span className="hud-badge ok" style={{ fontSize: 10, padding: "3px 10px", borderRadius: 999 }}>
                  Vision görseli inceliyor...
                </span>
              </div>
            )}

            {/* Slide-Over Chat Threads Sidebar (ChatGPT Mobile Drawer) */}
            {threadsOpen && (
              <div
                style={{
                  position: "absolute",
                  inset: 0,
                  zIndex: 35,
                  background: "rgba(3, 8, 18, 0.96)",
                  borderRadius: 14,
                  border: "1px solid var(--border-bright)",
                  padding: 12,
                  display: "flex",
                  flexDirection: "column",
                  gap: 8,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                  <span className="hud-title">SOHBET GEÇMİŞİ ({threads.length})</span>
                  <div style={{ display: "flex", gap: 5 }}>
                    <button
                      type="button"
                      className={`hud-btn ${resetPanelOpen ? "danger" : ""}`}
                      style={{ padding: "4px 8px", fontSize: 10.5 }}
                      onClick={() => { buzz(); setResetPanelOpen((v) => !v); }}
                      title="Eski Sohbetleri Sıfırla (Yerel + Bulut + PC)"
                    >
                      <Eraser size={12} /> Sıfırla
                    </button>
                    <button
                      type="button"
                      className="hud-btn active"
                      style={{ padding: "4px 9px", fontSize: 10.5 }}
                      onClick={() => { onNewThread?.(); setThreadsOpen(false); }}
                    >
                      <Plus size={12} /> Yeni
                    </button>
                    <button type="button" className="hud-btn" style={{ padding: "4px 8px" }} onClick={() => { setThreadsOpen(false); setResetPanelOpen(false); }}>
                      <X size={13} />
                    </button>
                  </div>
                </div>

                {resetPanelOpen && (
                  <div
                    style={{
                      padding: 10,
                      borderRadius: 12,
                      background: "rgba(244, 63, 94, 0.08)",
                      border: "1px solid rgba(244, 63, 94, 0.35)",
                      display: "flex",
                      flexDirection: "column",
                      gap: 8,
                    }}
                  >
                    <div style={{ fontSize: 11.5, fontWeight: 700, color: "#fda4af" }}>
                      Eski Sohbetleri Sıfırla (Yerel + Bulut Sync + PC)
                    </div>
                    <label style={{ display: "flex", alignItems: "center", gap: 7, fontSize: 11, color: "#cbd5e1", cursor: "pointer" }}>
                      <input
                        type="checkbox"
                        checked={resetClearMem}
                        onChange={(e) => setResetClearMem(e.target.checked)}
                      />
                      <span>Kalıcı hafıza kayıtlarını da sıfırla</span>
                    </label>
                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
                      <button
                        type="button"
                        className="hud-btn"
                        style={{ padding: "7px 8px", fontSize: 10.5, borderRadius: 10 }}
                        onClick={async () => {
                          buzz();
                          const r = await onResetAllChats?.({ keepPinned: true, clearMemory: resetClearMem });
                          if (resetClearMem) setMemories([]);
                          setResetPanelOpen(false);
                          setThreadsOpen(false);
                          notify(`Sabitli ${r?.keptCount || 0} sohbet korundu, eskiler sıfırlandı`);
                        }}
                      >
                        ★ Sabitlileri Koru
                      </button>
                      <button
                        type="button"
                        className="hud-btn danger"
                        style={{ padding: "7px 8px", fontSize: 10.5, borderRadius: 10 }}
                        onClick={async () => {
                          buzz();
                          await onResetAllChats?.({ keepPinned: false, clearMemory: resetClearMem });
                          if (resetClearMem) setMemories([]);
                          setResetPanelOpen(false);
                          setThreadsOpen(false);
                          notify("Tüm eski sohbetler yerel + bulutta sıfırlandı!");
                        }}
                      >
                        <Trash2 size={11} /> Tümünü Sıfırla
                      </button>
                    </div>
                  </div>
                )}

                <input
                  className="hud-input"
                  style={{ padding: "6px 10px", fontSize: 11.5 }}
                  placeholder="Sohbetlerde ara..."
                  value={threadQuery}
                  onChange={(e) => setThreadQuery(e.target.value)}
                />
                <div className="scroll-thin" style={{ flex: 1, minHeight: 0, overflowY: "auto", display: "flex", flexDirection: "column", gap: 6 }}>
                  {threads
                    .filter((t) => !threadQuery.trim() || String(t.title || "").toLowerCase().includes(threadQuery.trim().toLowerCase()))
                    .map((t) => {
                      const isCur = t.id === activeThreadId;
                      const isEditing = editingThreadId === t.id;
                      return (
                        <div
                          key={t.id}
                          style={{
                            display: "flex",
                            alignItems: "center",
                            gap: 6,
                            padding: "8px 10px",
                            borderRadius: 10,
                            border: isCur ? "1px solid var(--cyan)" : "1px solid var(--border-hud)",
                            background: isCur ? "rgba(14, 116, 144, 0.24)" : "rgba(255,255,255,0.03)",
                          }}
                        >
                          {isEditing ? (
                            <form
                              style={{ flex: 1, display: "flex", alignItems: "center", gap: 5, minWidth: 0 }}
                              onSubmit={(ev) => {
                                ev.preventDefault();
                                onRenameThread?.(t.id, editingTitle);
                                setEditingThreadId("");
                              }}
                            >
                              <input
                                className="hud-input"
                                style={{ flex: 1, minWidth: 0, padding: "4px 7px", fontSize: 11.5 }}
                                value={editingTitle}
                                onChange={(ev) => setEditingTitle(ev.target.value)}
                                autoFocus
                              />
                              <button type="submit" className="hud-btn active" style={{ padding: "4px 6px" }} title="Kaydet">
                                <Check size={11} />
                              </button>
                            </form>
                          ) : (
                            <button
                              type="button"
                              onClick={() => { onSelectThread?.(t.id); setThreadsOpen(false); }}
                              style={{ flex: 1, textAlign: "left", background: "transparent", border: "none", color: "#f8fafc", cursor: "pointer", minWidth: 0 }}
                            >
                              <div style={{ fontSize: 12, fontWeight: 700, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                                {t.pinned ? "★ " : ""}{t.title || "Yeni Sohbet"}
                              </div>
                              <div className="mono" style={{ fontSize: 9.5, color: "#94a3b8" }}>
                                {(t.messages || []).length} mesaj
                              </div>
                            </button>
                          )}
                          {!isEditing && (
                            <button
                              type="button"
                              className="hud-btn"
                              style={{ padding: "4px 6px" }}
                              onClick={() => {
                                setEditingThreadId(t.id);
                                setEditingTitle(t.title || "Yeni Sohbet");
                              }}
                              title="Yeniden Adlandır"
                            >
                              <Pencil size={11} />
                            </button>
                          )}
                          <button type="button" className="hud-btn" style={{ padding: "4px 6px" }} onClick={() => onTogglePinThread?.(t.id)} title="Sabitle">
                            <Pin size={11} color={t.pinned ? "#fbbf24" : "#94a3b8"} />
                          </button>
                          <button type="button" className="hud-btn" style={{ padding: "4px 6px" }} onClick={() => onExportThread?.(t.id)} title="JSON indir">
                            <Download size={11} />
                          </button>
                          <button type="button" className="hud-btn danger" style={{ padding: "4px 6px" }} onClick={() => onDeleteThread?.(t.id)} title="Sil">
                            <Trash2 size={11} />
                          </button>
                        </div>
                      );
                    })}
                </div>
              </div>
            )}

            <div className="hud-panel" style={{ flex: 1, minHeight: 0, padding: "10px 10px 6px", display: "flex", flexDirection: "column", background: "rgba(4, 10, 20, 0.72)" }}>
              <CommandFeed
                messages={messages}
                chip={chip}
                pcOnline={pcOnline}
                isThinking={aiState === "thinking"}
                modelLabel={MODEL_CHOICES.find((m) => m.id === selectedModel)?.short || "VECTOR-APEX MOTOR"}
                onRegenerate={(prev) => sendMobileChatPrompt(prev)}
                onEditPrompt={(txt) => setInput(txt)}
                onEditAndResend={(idx, nextTxt) => {
                  onTruncateMessages?.(idx);
                  sendMobileChatPrompt(nextTxt);
                }}
                onQuickPrompt={(p) => sendMobileChatPrompt(p)}
                onTruncateMessages={onTruncateMessages}
              />
            </div>

            {/* Live Slash Command Autocomplete Bar (no scrollbar) */}
            {input.startsWith("/") && (
              <div className="no-scrollbar" style={{ display: "flex", gap: 5, overflowX: "auto", padding: "2px 0", flexShrink: 0 }}>
                {CHAT_SLASH_COMMANDS.filter((c) => c.label.startsWith(input.split(" ")[0].toLowerCase())).map((c) => (
                  <button
                    key={c.label}
                    type="button"
                    className="hud-btn active"
                    style={{ padding: "4px 10px", fontSize: 10.5, borderRadius: 999, whiteSpace: "nowrap", flexShrink: 0 }}
                    onClick={() => {
                      setInput(c.cmd);
                      mobileInputRef.current?.focus();
                    }}
                  >
                    {c.label} · {c.desc.slice(0, 24)}
                  </button>
                ))}
              </div>
            )}

            <form
              onSubmit={handleSubmit}
              className="apex-composer"
              style={{
                display: "flex",
                flexDirection: "column",
                gap: 6,
                flexShrink: 0,
                padding: "9px 11px 8px",
                borderRadius: 22,
                background: "rgba(9, 17, 31, 0.95)",
                border: "1px solid rgba(148, 163, 184, 0.24)",
              }}
            >
              <input
                ref={chatFileRef}
                type="file"
                multiple
                accept={UNIVERSAL_FILE_ACCEPT}
                style={{ display: "none" }}
                onChange={async (e) => {
                  const files = Array.from(e.target.files || []);
                  e.target.value = "";
                  if (!files.length) return;
                  if (files.length === 1) {
                    const file = files[0];
                    const fname = String(file.name || "");
                    const isImage = file.type.startsWith("image/") || /\.(png|jpe?g|webp|gif|bmp)$/i.test(fname);
                    const isPdf = file.type === "application/pdf" || /\.pdf$/i.test(fname);
                    if (isImage) {
                      try {
                        const rawUrl = await new Promise((resolve, reject) => {
                          const r = new FileReader();
                          r.onload = () => resolve(String(r.result || ""));
                          r.onerror = () => reject(new Error("read error"));
                          r.readAsDataURL(file);
                        });
                        const jpegUrl = await new Promise((resolve) => {
                          const img = new Image();
                          img.onload = () => {
                            const maxDim = 1024;
                            let w = img.width || 800;
                            let h = img.height || 600;
                            if (w > maxDim || h > maxDim) {
                              const ratio = Math.min(maxDim / w, maxDim / h);
                              w = Math.round(w * ratio);
                              h = Math.round(h * ratio);
                            }
                            const cvs = document.createElement("canvas");
                            cvs.width = w;
                            cvs.height = h;
                            cvs.getContext("2d").drawImage(img, 0, 0, w, h);
                            resolve(cvs.toDataURL("image/jpeg", 0.82));
                          };
                          img.onerror = () => resolve(rawUrl);
                          img.src = rawUrl;
                        });
                        setPendingImage({ name: fname || "gorsel.jpg", dataUrl: jpegUrl });
                        mobileInputRef.current?.focus();
                        notify("Görsel eklendi · Sorunu yazıp gönder");
                      } catch {
                        notify("Görsel hazırlanamadı.");
                      }
                      return;
                    }
                    if (isPdf) {
                      try {
                        const buf = await file.arrayBuffer();
                        const latin = new TextDecoder("latin1").decode(new Uint8Array(buf));
                        const chunks = [];
                        const rx = /\(([^()]{2,500})\)/g;
                        let m;
                        while ((m = rx.exec(latin)) !== null && chunks.join(" ").length < 16000) {
                          const clean = m[1]
                            .replace(/\\n/g, " ")
                            .replace(/\\r/g, " ")
                            .replace(/\\t/g, " ")
                            .replace(/\\([()\\])/g, "$1")
                            .replace(/[^\x20-\x7EçğıöşüÇĞİÖŞÜ]/g, " ")
                            .replace(/\s+/g, " ")
                            .trim();
                          if (clean.length >= 3 && /[a-zA-ZçğıöşüÇĞİÖŞÜ]/.test(clean)) chunks.push(clean);
                        }
                        const extracted = chunks.join(" ").slice(0, 16000).trim();
                        if (extracted.length >= 40) {
                          onSendCommand(`Şu PDF belgesini incele ve özetle (${fname}):\n\n${extracted}`, "mobile");
                          return;
                        }
                      } catch {}
                    }
                  }
                  const items = await readFilesForIntake(files, 32000);
                  setPendingFiles((prev) => [...prev, ...items].slice(0, 12));
                  mobileInputRef.current?.focus();
                  notify(`${items.length} dosya eklendi · Gönderebilir veya PC'ye yükleyebilirsin`);
                }}
              />
              {pendingFiles.length > 0 && (
                <div className="no-scrollbar" style={{ display: "flex", gap: 6, overflowX: "auto", paddingBottom: 4 }}>
                  {pendingFiles.map((f) => (
                    <div key={f.id} style={{ display: "inline-flex", alignItems: "center", gap: 5, padding: "4px 7px", borderRadius: 10, background: "rgba(56,189,248,0.12)", border: "1px solid rgba(56,189,248,0.32)", fontSize: 10, flexShrink: 0 }}>
                      <span className="mono" style={{ color: "#e0f2fe", maxWidth: 115, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{f.name}</span>
                      <span className="mono" style={{ color: "#94a3b8", fontSize: 9 }}>{formatBytes(f.size)}</span>
                      <button
                        type="button"
                        className="hud-btn emerald"
                        style={{ padding: "1px 5px", fontSize: 9 }}
                        onClick={async () => {
                          try {
                            const up = await uploadFileToWorkspace(f.fileObj);
                            notify(`PC'ye yüklendi (${up.saved_count} dosya)`);
                          } catch (err) {
                            notify(`PC yükleme hatası: ${err?.message || err}`);
                          }
                        }}
                      >
                        PC
                      </button>
                      <button type="button" className="hud-btn" style={{ padding: "1px 4px", fontSize: 9 }} onClick={() => setPendingFiles((prev) => prev.filter((x) => x.id !== f.id))}>
                        ×
                      </button>
                    </div>
                  ))}
                </div>
              )}
              {pendingImage && (
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 8,
                    padding: "5px 8px",
                    borderRadius: 12,
                    background: "rgba(56, 189, 248, 0.1)",
                    border: "1px solid rgba(56, 189, 248, 0.3)",
                  }}
                >
                  <img
                    src={pendingImage.dataUrl}
                    alt={pendingImage.name}
                    style={{ width: 38, height: 38, objectFit: "cover", borderRadius: 8, flexShrink: 0 }}
                  />
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: 11, fontWeight: 700, color: "#e2e8f0", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                      {pendingImage.name}
                    </div>
                    <div style={{ fontSize: 9.5, color: "#94a3b8" }}>120B Vision · Sorunu yaz veya doğrudan gönder</div>
                  </div>
                  <button
                    type="button"
                    className="hud-btn"
                    style={{ width: 24, height: 24, padding: 0, borderRadius: "50%", justifyContent: "center" }}
                    onClick={() => setPendingImage(null)}
                    title="Görseli kaldır"
                  >
                    <X size={12} />
                  </button>
                </div>
              )}
              <textarea
                ref={mobileInputRef}
                rows={1}
                className="no-scrollbar"
                style={{
                  width: "100%",
                  resize: "none",
                  border: "none",
                  outline: "none",
                  background: "transparent",
                  color: "#f8fafc",
                  padding: "2px 4px",
                  fontSize: 14,
                  lineHeight: 1.45,
                  minHeight: 24,
                  maxHeight: 116,
                  overflowY: "auto",
                  fontFamily: "inherit",
                }}
                placeholder={pendingImage ? "Bu görselle ilgili sorunu yaz (veya doğrudan gönder)..." : "VECTOR-APEX MOTOR'a sor..."}
                value={input}
                onChange={(e) => {
                  setInput(e.target.value);
                  autoGrowMobileInput(e.target);
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    if (aiState === "thinking") return;
                    if (input.trim() || pendingImage || pendingFiles.length > 0) {
                      sendMobileChatPrompt(input.trim());
                      setInput("");
                    }
                  }
                }}
              />
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
                <div className="no-scrollbar" style={{ display: "flex", alignItems: "center", gap: 5, overflowX: "auto" }}>
                  <button
                    type="button"
                    className="hud-btn"
                    style={{ width: 30, height: 30, padding: 0, borderRadius: "50%", justifyContent: "center", flexShrink: 0 }}
                    title="Görsel, PDF veya Kod Ekle"
                    onClick={() => chatFileRef.current?.click()}
                  >
                    <Paperclip size={13} />
                  </button>
                  <button
                    type="button"
                    className={`hud-btn ${deepThink ? "active" : ""}`}
                    style={{ height: 28, padding: "0 9px", fontSize: 10.5, borderRadius: 999, flexShrink: 0 }}
                    onClick={() => {
                      buzz();
                      const next = !deepThink;
                      setDeepThink(next);
                      setDeepThinkEnabled(next);
                    }}
                  >
                    <Brain size={11} /> Derin
                  </button>
                  <button
                    type="button"
                    className={`hud-btn ${freeChat ? "ultron" : ""}`}
                    style={{ height: 28, padding: "0 9px", fontSize: 10.5, borderRadius: 999, flexShrink: 0 }}
                    onClick={() => {
                      buzz();
                      const next = !freeChat;
                      setFreeChat(next);
                      setFreeChatMode(next);
                    }}
                  >
                    <Flame size={11} /> Serbest
                  </button>
                  <button
                    type="button"
                    className={`hud-btn ${input.startsWith("/") ? "active" : ""}`}
                    style={{ height: 28, padding: "0 9px", fontSize: 10.5, borderRadius: 999, flexShrink: 0 }}
                    onClick={() => {
                      buzz();
                      setInput(input.startsWith("/") ? "" : "/");
                      mobileInputRef.current?.focus();
                    }}
                    title="Hızlı Komutlar (/blender, /oyun, /3d, /oku)"
                  >
                    / Komut
                  </button>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 6, flexShrink: 0 }}>
                  <button
                    type="button"
                    className={`hud-btn ${isListeningNow ? "active" : ""}`}
                    style={{ width: 32, height: 32, padding: 0, borderRadius: "50%", justifyContent: "center" }}
                    onClick={handleMobileVoiceClick}
                    title="Sesle Konuş"
                  >
                    {isListeningNow ? <Mic size={14} /> : <MicOff size={14} />}
                  </button>
                  <button
                    type="submit"
                    disabled={aiState !== "thinking" && !input.trim() && !pendingImage}
                    style={{
                      width: 34,
                      height: 34,
                      borderRadius: "50%",
                      border: "none",
                      background:
                        aiState === "thinking"
                          ? "linear-gradient(135deg, #f43f5e, #e11d48)"
                          : input.trim() || pendingImage
                          ? "linear-gradient(135deg, #06b6d4, #2563eb)"
                          : "rgba(148, 163, 184, 0.16)",
                      color: aiState === "thinking" || input.trim() || pendingImage ? "#fff" : "#64748b",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      cursor: aiState === "thinking" || input.trim() || pendingImage ? "pointer" : "default",
                      transition: "all 0.16s ease",
                    }}
                    title={aiState === "thinking" ? "Yanıtı Durdur" : "Gönder"}
                  >
                    {aiState === "thinking" ? <Square size={13} fill="#fff" /> : <ArrowUp size={16} strokeWidth={2.5} />}
                  </button>
                </div>
              </div>
            </form>
          </div>
        )}

        {/* TAB 2.5: MOBILE SITE & CODE STUDIO */}
        {tab === "studio" && (
          <MobileCodeStudio
            messages={messages}
            pcOnline={pcOnline}
            initialMode={studioMode}
            onNotify={notify}
            onOpenChat={() => setTab("chat")}
            onAppendMessages={onAppendMessages}
            onSendPrompt={async (studioPrompt) => {
              await onSendCommand?.(studioPrompt, "mobile");
            }}
          />
        )}

        {/* TAB 3: LIVE PC SCREEN VIEW & TOUCH CONTROL */}
        {tab === "screen" && (
          !pcOnline ? (
            <div className="hud-panel" style={{ flex: 1, padding: 20, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 12, textAlign: "center" }}>
              <Monitor size={34} color="var(--amber)" />
              <div className="mono" style={{ fontSize: 13, color: "var(--amber)" }}>PC ŞU AN KAPALI</div>
              <button className="hud-btn emerald" style={{ padding: "10px 16px" }} onClick={triggerWake}>
                <Zap size={15} /> PC'Yİ UYANDIR
              </button>
            </div>
          ) : (
            <div
              className="hud-panel"
              style={
                fullscreenScreen
                  ? { position: "fixed", inset: 0, zIndex: 80, padding: 6, borderRadius: 0, display: "flex", flexDirection: "column", background: "#010a0a" }
                  : { flex: 1, minHeight: 0, padding: 8, display: "flex", flexDirection: "column" }
              }
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
                <span className="hud-title">CANLI PC EKRANI (DOKUN & KULLAN)</span>
                <button
                  className={`hud-btn ${fullscreenScreen ? "active" : ""}`}
                  style={{ padding: "4px 9px", fontSize: 10.5 }}
                  onClick={() => {
                    buzz();
                    setFullscreenScreen((v) => !v);
                  }}
                >
                  {fullscreenScreen ? "Küçült" : "Tam Ekran"}
                </button>
              </div>
              <RemoteScreen compact={!fullscreenScreen} />
            </div>
          )
        )}

        {/* TAB 3.5: BUILT-IN IN-APP BROWSER */}
        {tab === "browser" && (
          <div style={{ flex: 1, minHeight: 0 }}>
            <InAppBrowser initialUrl={browserUrl || "https://tr.wikipedia.org"} />
          </div>
        )}

        {/* TAB 4: STANDALONE MOBILE SUPER HUB + PC APPS + SMART MODES + MEDIA + POWER */}
        {tab === "apps" && (
          <div className="scroll-thin" style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column", gap: 10 }}>
            <MobileSuperHub
              onNotify={notify}
              onOpenHoloRoute={onOpenHoloRoute}
              pcOnline={pcOnline}
              onOpenStudio={() => setTab("studio")}
              onWakePc={triggerWake}
              pcSection={
                pcOnline ? (
                  <>
                    <div className="hud-panel" style={{ padding: 11 }}>
                      <PcControlCenter onToast={notify} />
                    </div>
                    <div className="hud-panel" style={{ padding: 11, display: "flex", flexDirection: "column", gap: 8 }}>
                      <div className="hud-title">AKILLI PC MODLARI</div>
                      <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr) minmax(0, 1fr)", gap: 6 }}>
                        {[
                          { id: "gaming", label: "Oyun Modu" },
                          { id: "work", label: "Çalışma" },
                          { id: "night", label: "Gece / Chill" },
                          { id: "focus", label: "Odak / Sessiz" },
                        ].map((m) => (
                          <button
                            key={m.id}
                            className="hud-btn active"
                            style={{ padding: "9px 6px" }}
                            onClick={async () => {
                              buzz();
                              const r = await apiFetch("/api/macro", { method: "POST", body: JSON.stringify({ mode: m.id }) });
                              notify(`${m.label}: ${(r.actions || []).join(", ")}`);
                            }}
                          >
                            <Zap size={12} /> {m.label}
                          </button>
                        ))}
                      </div>
                    </div>

                    <div className="hud-panel" style={{ padding: 11, display: "flex", flexDirection: "column", gap: 8 }}>
                      <div className="hud-title">
                        <AppWindow size={13} /> PC UYGULAMALARI ({installedApps.length})
                      </div>
                      <div style={{ position: "relative" }}>
                        <Search size={13} color="var(--text-dim)" style={{ position: "absolute", left: 10, top: 10 }} />
                        <input
                          className="hud-input"
                          style={{ paddingLeft: 30, paddingTop: 7, paddingBottom: 7, fontSize: 12 }}
                          placeholder="Uygulama veya oyun ara..."
                          value={appSearch}
                          onChange={(e) => setAppSearch(e.target.value)}
                        />
                      </div>
                      <div className="scroll-thin" style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr) minmax(0, 1fr)", gap: 6, maxHeight: 200 }}>
                        {installedApps.slice(0, 30).map((app) => (
                          <button
                            key={app.name}
                            className="hud-btn"
                            style={{ padding: "8px 8px", justifyContent: "flex-start", overflow: "hidden", whiteSpace: "nowrap" }}
                            onClick={async () => {
                              await executeDirectTool("open_app", { name: app.name });
                              notify(`${app.name} başlatıldı`);
                            }}
                          >
                            <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{app.name}</span>
                          </button>
                        ))}
                      </div>
                    </div>

                    <div className="hud-panel" style={{ padding: 11, display: "flex", flexDirection: "column", gap: 8 }}>
                      <div className="hud-title">SES &amp; MEDYA</div>
                      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <Volume2 size={15} color="var(--cyan)" />
                        <input
                          type="range"
                          min={0}
                          max={100}
                          value={volume}
                          onChange={(e) => setVolume(Number(e.target.value))}
                          onTouchEnd={() => executeDirectTool("set_volume", { percent: volume })}
                          onMouseUp={() => executeDirectTool("set_volume", { percent: volume })}
                          style={{ flex: 1, accentColor: "var(--cyan)" }}
                        />
                        <span className="mono" style={{ fontSize: 11.5, width: 34 }}>{volume}%</span>
                      </div>
                      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 6 }}>
                        <button className="hud-btn" onClick={() => executeDirectTool("media_control", { action: "prev" })}>
                          <SkipBack size={14} />
                        </button>
                        <button className="hud-btn active" onClick={() => executeDirectTool("media_control", { action: "play_pause" })}>
                          <Play size={14} />
                        </button>
                        <button className="hud-btn" onClick={() => executeDirectTool("media_control", { action: "next" })}>
                          <SkipForward size={14} />
                        </button>
                      </div>
                    </div>

                    <div className="hud-panel" style={{ padding: 11, display: "flex", flexDirection: "column", gap: 8 }}>
                      <div className="hud-title">GÜÇ KONTROLÜ</div>
                      <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr) minmax(0, 1fr)", gap: 6 }}>
                        <button className="hud-btn" onClick={() => triggerPower("lock", "Kilitle")}>
                          <Lock size={13} /> Kilitle
                        </button>
                        <button className="hud-btn" onClick={() => triggerPower("sleep", "Uyku")}>
                          <Moon size={13} /> Uyut
                        </button>
                        <button className="hud-btn danger" onClick={() => triggerPower("restart", "Yeniden Başlat")}>
                          <RotateCcw size={13} /> Yeniden Başlat
                        </button>
                        <button className="hud-btn danger" onClick={() => triggerPower("shutdown", "Kapat")}>
                          <Power size={13} /> Kapat
                        </button>
                      </div>
                    </div>
                  </>
                ) : null
              }
            />
          </div>
        )}
      </main>

      {/* v54.0 Floating Glass Island Dock */}
      <nav
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: "4px 14px calc(10px + env(safe-area-inset-bottom, 0px))",
        }}
      >
        <div
          style={{
            width: "100%",
            maxWidth: 440,
            display: "grid",
            gridTemplateColumns: "repeat(5, minmax(0, 1fr))",
            gap: 3,
            padding: 5,
            borderRadius: 999,
            background: "rgba(6, 12, 24, 0.94)",
            border: "1px solid rgba(148, 163, 184, 0.22)",
            boxShadow: "0 12px 34px rgba(0,0,0,0.74), 0 0 24px var(--accent-glow), inset 0 1px 0 rgba(255,255,255,0.08)",
          }}
        >
          {[
            { id: "chat", label: "Sohbet", icon: MessageSquare },
            { id: "voice", label: "Ses", icon: Mic },
            { id: "studio", label: "Stüdyo", icon: Code2 },
            { id: "screen", label: "PC", icon: Monitor },
            { id: "apps", label: "Merkez", icon: SlidersHorizontal },
          ].map(({ id, label, icon: Icon }) => {
            const active = tab === id;
            return (
              <button
                key={id}
                onClick={() => {
                  buzz();
                  setTab(id);
                }}
                style={{
                  background: active ? "var(--accent-glow)" : "transparent",
                  border: active ? "1px solid var(--border-bright)" : "1px solid transparent",
                  borderRadius: 999,
                  color: active ? "#f8fafc" : "#94a3b8",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: 4,
                  padding: "9px 4px",
                  fontSize: 10.5,
                  fontWeight: active ? 700 : 600,
                  cursor: "pointer",
                  transition: "all 0.2s cubic-bezier(0.22, 1, 0.36, 1)",
                  minWidth: 0,
                }}
              >
                <Icon size={14} style={{ flexShrink: 0, color: active ? "var(--cyan)" : "currentColor" }} />
                <span style={{ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{label}</span>
              </button>
            );
          })}
        </div>
      </nav>
      {showStudio3D && <VectorApexStudio onClose={() => setShowStudio3D(false)} />}
    </div>
  );
}
