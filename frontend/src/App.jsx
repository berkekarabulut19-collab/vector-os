// language: JavaScript, file: frontend/src/App.jsx, target: React 18
import React, { Suspense, lazy, useCallback, useEffect, useRef, useState } from "react";
import { ShieldCheck } from "lucide-react";
import {
  addMobileMemory,
  apiFetch,
  bootstrapColabFromUrlQuery,
  bootstrapNativeDefaults,
  checkGitHubUpdate,
  clearMobileMemories,
  executeChatSlashCommand,
  executeClientAction,
  fireDirectMobileWake,
  getApiUrl,
  getColabApiConfig,
  getMobileMemories,
  getServerBase,
  getStoredToken,
  getWakeConfig,
  getWsBase,
  setColabApiConfig,
  handleVipSlashCommand,
  isEmbeddedLocalOrigin,
  isImageGenerationRequest,
  isNativeAndroid,
  isUniversalSuperFeature,
  isVipActive,
  loginWithPin,
  runStandaloneMobileClash,
  saveWakeConfig,
  sendJarvisCommand,
  sendStandaloneMobileAI,
  setServerBase,
  setStoredToken,
  speakBrowserLocal,
  syncCloudStatePull,
  syncCloudStatePush,
  tryGenerateFluxImage,
  tryLocalPhoneAction,
  voicePlayer,
} from "./api.js";
import { useJarvisVoice } from "./useJarvisVoice.js";
import { useGeminiLive } from "./useGeminiLive.js";
import {
  clearAllThreads,
  createNewThread,
  deleteThreadById,
  exportThreadAsJson,
  getLastResetTs,
  getStoredActiveThreadId,
  hydrateMessagesMedia,
  loadThreads,
  renameThreadById,
  setLastResetTs,
  setStoredActiveThreadId,
  togglePinThreadById,
  updateThreadMessages,
} from "./chatThreads.js";
import MobileCompanion from "./views/MobileCompanion.jsx";
import BootOverlay from "./components/BootOverlay.jsx";
import { isAmbientEnabled, playClashGlitch, playPanelFocus, playThinkPulse, setAmbientEnabled, startAmbient, stopAmbient } from "./soundFx.js";
import {
  addExpense,
  addHabit,
  addPriceAlert,
  addVoiceMemo,
  buildMorningBriefing,
  checkPriceAlerts,
  getHabitStatusBrief,
  getMonthlyExpenseSummary,
  getOfflineNotesSummary,
  runMacroById,
  runMobileTripleCouncil,
  summarizeVoiceMemosZeroKey,
  triggerRedAlertProtocol,
} from "./zeroKeyFeatures.js";
import {
  addTask,
  addWaterMl,
  generateStrongPassword,
  getTasksBrief,
  getWaterStatusBrief,
  pickRandomDecision,
  smartCalculateOrConvert,
} from "./superToolsV29.js";

// Lazy-loaded heavy modules -> ~55% faster mobile cold start!
const DesktopHUD = lazy(() => import("./views/DesktopHUD.jsx"));
const SettingsModal = lazy(() => import("./components/SettingsModal.jsx"));
const ChipDockModal = lazy(() => import("./components/ChipDockModal.jsx"));
const HoloRouteModal = lazy(() => import("./components/HoloRouteModal.jsx"));
const ClashArenaOverlay = lazy(() => import("./components/ClashArenaOverlay.jsx"));
const CarCockpitOverlay = lazy(() => import("./components/CarCockpitOverlay.jsx"));
const OnboardingModal = lazy(() => import("./components/OnboardingModal.jsx"));
const MatrixRainOverlay = lazy(() => import("./components/MatrixRainOverlay.jsx"));
const CameraVisorModal = lazy(() => import("./components/CameraVisorModal.jsx"));
const TitanToolsModal = lazy(() => import("./components/TitanToolsModal.jsx"));
const LiveInterpreterModal = lazy(() => import("./components/LiveInterpreterModal.jsx"));
const DocReaderModal = lazy(() => import("./components/DocReaderModal.jsx"));

function detectInitialMode() {
  const params = new URLSearchParams(window.location.search);
  const autoToken = params.get("auto");
  if (autoToken) {
    setStoredToken(autoToken);
    const clean = new URL(window.location.href);
    clean.searchParams.delete("auto");
    window.history.replaceState({}, "", clean.toString());
  }
  const forced = params.get("mode");
  if (forced === "mobile" || forced === "desktop") return forced;
  return window.innerWidth < 860 ? "mobile" : "desktop";
}

export default function App() {
  const [mode, setMode] = useState(detectInitialMode);
  const [authed, setAuthed] = useState(Boolean(getStoredToken()));
  const [pcOnline, setPcOnline] = useState(true);
  const [pin, setPin] = useState("");
  const [authError, setAuthError] = useState("");

  const [aiState, setAiState] = useState("idle");
  const [chip, setChip] = useState("jarvis"); // jarvis (Teal) | friday (Amber-Orange) | ultron (Crimson)
  const [chipDockOpen, setChipDockOpen] = useState(false);
  const [autoInsertChip, setAutoInsertChip] = useState(null);
  const [customChipNames, setCustomChipNames] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem("jarvis_chip_names") || "{}");
    } catch {
      return {};
    }
  });
  const [focusCard, setFocusCard] = useState(null);
  const focusTimerRef = useRef(null);
  const [ambientOn, setAmbientOn] = useState(isAmbientEnabled);
  const [hasGeminiLive, setHasGeminiLive] = useState(false);
  const [nativeLive, setNativeLive] = useState({ running: false, muted: false, mic_level: 0, voice: "Charon" });
  const [liveSubtitle, setLiveSubtitle] = useState({ user: "", assistant: "" });
  const [hudWidgets, setHudWidgets] = useState(null);
  const [camEnabled, setCamEnabled] = useState(false);
  const [camFx, setCamFx] = useState({ enhance: false, mask: "off", air_draw: false });
  const [mapFocus, setMapFocus] = useState(null);
  const [booting, setBooting] = useState(() => window.innerWidth >= 860);

  const toggleAmbient = useCallback(() => {
    setAmbientOn((prev) => {
      const next = !prev;
      setAmbientEnabled(next);
      if (next) startAmbient(chip);
      else stopAmbient();
      return next;
    });
  }, [chip]);

  const showFocusCard = useCallback((tool, result) => {
    if (!tool || tool === "switch_chip") return;
    playPanelFocus();
    setFocusCard({ tool, result, ts: Date.now() });
    if (focusTimerRef.current) clearTimeout(focusTimerRef.current);
    focusTimerRef.current = setTimeout(() => setFocusCard(null), 7000);
  }, []);

  const handleRenameChip = useCallback((chipId, newName) => {
    setCustomChipNames((prev) => {
      const next = { ...prev, [chipId]: newName };
      try { localStorage.setItem("jarvis_chip_names", JSON.stringify(next)); } catch {}
      return next;
    });
  }, []);
  const [browserUrl, setBrowserUrl] = useState("");
  const [browserSeq, setBrowserSeq] = useState(0);
  const [telemetry, setTelemetry] = useState(null);

  const openInAppBrowser = useCallback((url) => {
    setBrowserUrl(url || "https://tr.wikipedia.org");
    setBrowserSeq((n) => n + 1);
  }, []);
  const [tunnelInfo, setTunnelInfo] = useState(null);
  const [includeScreen, setIncludeScreen] = useState(false);
  const [handsFree, setHandsFree] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [holoRoute, setHoloRoute] = useState(null);
  const [matrixShow, setMatrixShow] = useState(false);
  const [cameraVisorOpen, setCameraVisorOpen] = useState(false);
  const [titanTools, setTitanTools] = useState({ open: false, tab: "council" });
  const [interpreterOpen, setInterpreterOpen] = useState(false);
  const [docReaderOpen, setDocReaderOpen] = useState(false);

  // Global Autonomous OS Agent Bridge -> lets AI [[ACTION:...]] tags directly open modals or switch chips!
  useEffect(() => {
    window.__onVectorAgentEvent = (ev) => {
      if (!ev || !ev.type) return;
      if (ev.type === "open_modal") {
        const m = String(ev.modal || "").toLowerCase();
        if (m === "interpreter" || m === "translate") setInterpreterOpen(true);
        else if (m === "doc" || m === "pdf") setDocReaderOpen(true);
        else if (m === "camera") setCameraVisorOpen(true);
        else if (m === "car") window.__onCarBluetoothEvent?.({ connected: true, device: "V.E.C.T.O.R. AUTO v3" });
        else if (m === "tools") setTitanTools({ open: true, tab: "mega40" });
      } else if (ev.type === "switch_chip" && ev.chip) {
        const c = String(ev.chip).toLowerCase();
        if (["jarvis", "friday", "ultron"].includes(c)) setChip(c);
      }
    };
    return () => { delete window.__onVectorAgentEvent; };
  }, []);

  // Background 0-API-key Price Alert Watcher (pauses when screen is hidden)
  useEffect(() => {
    const t = setInterval(() => {
      if (!document.hidden) checkPriceAlerts(chip).catch(() => {});
    }, 60000);
    return () => clearInterval(t);
  }, [chip]);
  const [sleepLocked, setSleepLocked] = useState(false);
  const [activeGame, setActiveGame] = useState("");
  const [carCockpit, setCarCockpit] = useState({ open: false, device: "Araç Bluetooth" });
  const [onboardingOpen, setOnboardingOpen] = useState(false);
  const onboardingDismissedRef = useRef(false);
  const [updateInfo, setUpdateInfo] = useState(null);
  const [clashState, setClashState] = useState(null); // { active, attacker, defender, speaker, text, topic }

  useEffect(() => {
    checkGitHubUpdate().then((u) => u && setUpdateInfo(u)).catch(() => {});
  }, []);

  const handleClashEvent = useCallback((msg) => {
    if (!msg) return;
    if (msg.type === "chip_clash_start") {
      playClashGlitch();
      setAiState("speaking");
      setClashState({
        active: true,
        attacker: msg.attacker || "ultron",
        defender: msg.defender || "jarvis",
        speaker: msg.attacker || "ultron",
        text: "SİNYAL SIZMASI TESPİT EDİLDİ...",
        topic: msg.topic || "",
      });
    } else if (msg.type === "chip_clash_line") {
      playClashGlitch();
      setAiState("speaking");
      setClashState((prev) => ({
        ...(prev || {}),
        active: true,
        speaker: msg.speaker || "ultron",
        text: msg.text || "",
      }));
      const disp = msg.speaker === "ultron" ? "V.O.I.D." : "V.E.C.T.O.R.";
      setLiveSubtitle({ user: "", assistant: `[${disp}] ${msg.text || ""}` });
    } else if (msg.type === "chip_clash_end") {
      setClashState(null);
      setAiState("listening");
    }
  }, []);

  const visualChip = clashState?.active && clashState?.speaker ? clashState.speaker : chip;

  useEffect(() => {
    document.body.dataset.chip = visualChip;
    document.body.classList.remove("chip-emp");
    void document.body.offsetWidth;
    document.body.classList.add("chip-emp");
    const t = setTimeout(() => document.body.classList.remove("chip-emp"), 260);
    return () => clearTimeout(t);
  }, [visualChip]);

  const handleTriggerClash = useCallback(
    async (topic = "") => {
      if (!pcOnline) {
        runStandaloneMobileClash(handleClashEvent, chip);
        return;
      }
      try {
        await apiFetch("/api/clash/trigger", { method: "POST", body: JSON.stringify({ topic }) });
      } catch {
        runStandaloneMobileClash(handleClashEvent, chip);
      }
    },
    [pcOnline, handleClashEvent, chip]
  );

  const handleSwitchChip = useCallback(async (nextChip) => {
    const target = nextChip === "ultron" ? "ultron" : nextChip === "friday" ? "friday" : "jarvis";
    setChip(target);
    saveWakeConfig({ chip_mode: target });
    try {
      window.AndroidJarvis?.setLiveChip?.(target);
    } catch {}
    try {
      await apiFetch("/api/chip", { method: "POST", body: JSON.stringify({ chip: target }) });
    } catch {}
  }, []);
  const handsFreeRef = useRef(false);
  useEffect(() => {
    handsFreeRef.current = handsFree;
  }, [handsFree]);
  const [installPrompt, setInstallPrompt] = useState(null);
  const [threads, setThreads] = useState(() => loadThreads());
  const [activeThreadId, setActiveThreadId] = useState(() => {
    const initial = loadThreads();
    return getStoredActiveThreadId(initial);
  });
  const [messages, setMessages] = useState(() => {
    const initial = loadThreads();
    const aid = getStoredActiveThreadId(initial);
    const active = initial.find((t) => t.id === aid);
    if (active && Array.isArray(active.messages) && active.messages.length > 0) {
      return active.messages.slice(-100);
    }
    try {
      const saved = JSON.parse(localStorage.getItem("vector_chat_history_v1") || "[]");
      if (Array.isArray(saved) && saved.length > 0) return saved.slice(-80);
    } catch {}
    return [];
  });

  const wsRef = useRef(null);
  const activeAbortRef = useRef(null);
  const messagesRef = useRef(messages);
  const syncPullDoneRef = useRef(false);

  // Hydrate any IndexedDB-offloaded images in the active thread on boot or switch
  useEffect(() => {
    let alive = true;
    const hasIdb = messages.some((m) => String(m?.text || "").includes("[[IMG:idb:"));
    if (!hasIdb) return;
    hydrateMessagesMedia(messages).then((hydrated) => {
      if (alive && hydrated !== messages) {
        setMessages(hydrated);
      }
    });
    return () => {
      alive = false;
    };
  }, [activeThreadId, messages]);

  useEffect(() => {
    messagesRef.current = messages;
    if (activeThreadId) {
      setThreads((prev) => updateThreadMessages(prev, activeThreadId, messages));
    }
  }, [messages, activeThreadId]);

  const handleStopGeneration = useCallback(() => {
    try {
      activeAbortRef.current?.abort?.();
    } catch {}
    activeAbortRef.current = null;
    try {
      voicePlayer.stop();
    } catch {}
    setAiState("idle");
  }, []);

  const handleTruncateMessages = useCallback((upToIndex) => {
    setMessages((prev) => prev.slice(0, Math.max(0, upToIndex)));
  }, []);

  const handleResetAllChats = useCallback(
    async ({ keepPinned = false, clearMemory = false } = {}) => {
      handleStopGeneration();
      let resetTs = Date.now();
      let keptCount = 0;
      setThreads((prev) => {
        const res = clearAllThreads(prev, { keepPinned });
        resetTs = res.resetTs;
        keptCount = res.keptCount;
        setActiveThreadId(res.activeId);
        setMessages([]);
        return res.threads;
      });
      if (clearMemory) {
        clearMobileMemories();
      }
      if (isVipActive()) {
        let notes = [];
        try {
          notes = JSON.parse(localStorage.getItem("vector_mobile_notes_v1") || "[]");
        } catch {}
        syncCloudStatePush({
          messages: [],
          memories: clearMemory ? [] : getMobileMemories(),
          notes,
          updated_at: resetTs,
          clear_messages: true,
          reset_ts: resetTs,
        }).catch(() => {});
      }
      if (pcOnline) {
        apiFetch("/api/memory/clear", { method: "POST" }).catch(() => {});
      }
      return { ok: true, resetTs, keptCount, clearMemory };
    },
    [handleStopGeneration, pcOnline]
  );

  const handleNewThread = useCallback(() => {
    setThreads((prev) => {
      const { threads: next, activeId } = createNewThread(prev);
      setActiveThreadId(activeId);
      setMessages([]);
      return next;
    });
  }, []);

  const handleSelectThread = useCallback(
    (id) => {
      setActiveThreadId(id);
      setStoredActiveThreadId(id);
      const found = threads.find((t) => t.id === id);
      setMessages(Array.isArray(found?.messages) ? found.messages : []);
    },
    [threads]
  );

  const handleDeleteThread = useCallback(
    (id) => {
      setThreads((prev) => {
        const { threads: next, activeId } = deleteThreadById(prev, id);
        if (id === activeThreadId) {
          setActiveThreadId(activeId);
          const nextThread = next.find((t) => t.id === activeId);
          setMessages(Array.isArray(nextThread?.messages) ? nextThread.messages : []);
        }
        return next;
      });
    },
    [activeThreadId]
  );

  const handleTogglePinThread = useCallback((id) => {
    setThreads((prev) => togglePinThreadById(prev, id));
  }, []);

  const handleRenameThread = useCallback((id, title) => {
    setThreads((prev) => renameThreadById(prev, id, title));
  }, []);

  const handleExportThread = useCallback(
    (id) => {
      const target = threads.find((t) => t.id === (id || activeThreadId));
      if (target) exportThreadAsJson(target);
    },
    [threads, activeThreadId]
  );

  // VIP Cloud Sync: Pull latest Phone <-> PC state on boot + QR/?colab_url auto-connect
  useEffect(() => {
    const qColab = bootstrapColabFromUrlQuery();
    if (qColab?.connected) {
      showFocusCard("colab_api", { ok: true, message: "Colab GPU API otomatik bağlandı (0 TL · PC/Tel yüksüz)!" });
    }
    if (!isVipActive()) return;
    let cancelled = false;
    syncCloudStatePull()
      .then((res) => {
        syncPullDoneRef.current = true;
        if (cancelled || !res?.ok || !res?.data) return;
        const d = res.data;
        if (d.colab_api_url && (!getColabApiConfig().url || Number(d.updated_at || 0) > Number(localStorage.getItem("aegis_sync_ts") || 0))) {
          setColabApiConfig({ url: d.colab_api_url });
        }
        const localTs = Number(localStorage.getItem("aegis_sync_ts") || 0);
        const localResetTs = getLastResetTs();
        const remoteResetTs = Number(d.reset_ts || 0);
        if (remoteResetTs > localResetTs) {
          setLastResetTs(remoteResetTs);
          setThreads((prev) => {
            const cleared = clearAllThreads(prev, { keepPinned: true });
            setActiveThreadId(cleared.activeId);
            setMessages([]);
            return cleared.threads;
          });
          localStorage.setItem("aegis_sync_ts", String(Math.max(Number(d.updated_at || 0), remoteResetTs)));
          return;
        }
        if (Array.isArray(d.memories)) {
          for (const mem of d.memories) {
            if (mem) addMobileMemory(mem);
          }
        }
        if (Array.isArray(d.notes) && d.notes.length > 0) {
          try {
            const cur = JSON.parse(localStorage.getItem("vector_mobile_notes_v1") || "[]");
            const curTexts = new Set(cur.map((x) => x.text));
            const merged = [...cur];
            for (const n of d.notes) {
              if (n?.text && !curTexts.has(n.text)) merged.push(n);
            }
            localStorage.setItem("vector_mobile_notes_v1", JSON.stringify(merged.slice(0, 30)));
          } catch {}
        }
        const remoteUpdated = Number(d.updated_at || 0);
        if (Array.isArray(d.messages) && d.messages.length > 0 && remoteUpdated > Math.max(localTs, localResetTs)) {
          setMessages((prev) => (prev.length <= 1 || d.messages.length >= prev.length ? d.messages : prev));
          localStorage.setItem("aegis_sync_ts", String(remoteUpdated));
        }
      })
      .catch(() => {
        syncPullDoneRef.current = true;
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // VIP Cloud Sync: Debounced push when conversation is idle
  useEffect(() => {
    if (!isVipActive() || aiState !== "idle" || messages.length <= 1) return;
    const tid = setTimeout(() => {
      let notes = [];
      try {
        notes = JSON.parse(localStorage.getItem("vector_mobile_notes_v1") || "[]");
      } catch {}
      const ts = Date.now();
      syncCloudStatePush({
        messages: messages.slice(-30),
        memories: getMobileMemories(),
        notes,
        updated_at: ts,
      }).then((r) => {
        if (r?.ok && r?.updated_at) {
          try {
            localStorage.setItem("aegis_sync_ts", String(r.updated_at));
          } catch {}
        }
      });
    }, 2500);
    return () => clearTimeout(tid);
  }, [messages, aiState]);

  useEffect(() => {
    const handler = (e) => {
      e.preventDefault();
      setInstallPrompt(e);
    };
    window.addEventListener("beforeinstallprompt", handler);
    return () => window.removeEventListener("beforeinstallprompt", handler);
  }, []);

  const handleInstallApp = async () => {
    if (!installPrompt) return;
    installPrompt.prompt();
    await installPrompt.userChoice;
    setInstallPrompt(null);
  };

  const checkPcHealth = useCallback(async () => {
    const bootMeta = await bootstrapNativeDefaults();
    if (
      bootMeta?.public_release &&
      !onboardingDismissedRef.current &&
      localStorage.getItem("vector_onboarding_done") !== "1"
    ) {
      setOnboardingOpen(true);
    }
    if (isNativeAndroid() && !authed && getStoredToken()) {
      setAuthed(true);
    }
    // Public / Standalone APK with no PC URL configured: NEVER hit local asset server for /api/health (prevents reload loop!)
    if (isEmbeddedLocalOrigin() && !getServerBase()) {
      setPcOnline(false);
      return false;
    }
    try {
      const ctrl = new AbortController();
      const tid = setTimeout(() => ctrl.abort(), 3000);
      const r = await fetch(getApiUrl("/api/health"), { cache: "no-store", signal: ctrl.signal });
      clearTimeout(tid);
      const hJson = r.ok ? await r.json().catch(() => null) : null;
      if (r.ok && hJson && hJson.ok === true) {
        if (isNativeAndroid() && isEmbeddedLocalOrigin() && typeof window.AndroidJarvis.reconnectLivePc === "function") {
          window.AndroidJarvis.reconnectLivePc();
          return true;
        }
        setPcOnline(true);
        return true;
      }
    } catch {}
    // Off-network 4G/5G auto-failover: try cached public_url first, then resolve newest live URL via private Cloud Beacon!
    const wakeCfg = getWakeConfig();
    const candidates = [];
    if (wakeCfg.public_url && getServerBase() !== wakeCfg.public_url) {
      candidates.push(wakeCfg.public_url);
    }
    if (wakeCfg.cloud_beacon_topic) {
      try {
        const bCtrl = new AbortController();
        const bTid = setTimeout(() => bCtrl.abort(), 3500);
        const br = await fetch(`https://ntfy.sh/${encodeURIComponent(wakeCfg.cloud_beacon_topic)}/json?poll=1&since=all`, {
          cache: "no-store",
          signal: bCtrl.signal,
        });
        clearTimeout(bTid);
        if (br.ok) {
          const lines = (await br.text()).trim().split("\n").reverse();
          for (const ln of lines) {
            try {
              const ev = JSON.parse(ln);
              const inner = JSON.parse(ev.message || "{}");
              if (inner.url && typeof inner.url === "string" && inner.url.startsWith("https://")) {
                if (!candidates.includes(inner.url)) candidates.unshift(inner.url);
                break;
              }
            } catch {}
          }
        }
      } catch {}
    }
    for (const cand of candidates) {
      try {
        const ctrl2 = new AbortController();
        const tid2 = setTimeout(() => ctrl2.abort(), 3200);
        const r2 = await fetch(`${cand}/api/health`, { cache: "no-store", signal: ctrl2.signal });
        clearTimeout(tid2);
        if (r2.ok) {
          setServerBase(cand);
          saveWakeConfig({ public_url: cand });
          if (isNativeAndroid() && typeof window.AndroidJarvis?.savePublicUrl === "function") {
            window.AndroidJarvis.savePublicUrl(cand);
          }
          setPcOnline(true);
          return true;
        }
      } catch {}
    }
    setPcOnline(false);
    return false;
  }, [authed]);

  useEffect(() => {
    checkPcHealth();
    const timer = setInterval(() => {
      checkPcHealth();
    }, pcOnline ? 12000 : 3500);
    return () => clearInterval(timer);
  }, [checkPcHealth, pcOnline]);

  const refreshTunnel = useCallback(() => {
    apiFetch("/api/tunnel")
      .then((info) => {
        setTunnelInfo(info);
        if (info?.public_url && isNativeAndroid() && typeof window.AndroidJarvis.savePublicUrl === "function") {
          window.AndroidJarvis.savePublicUrl(info.public_url);
        }
      })
      .catch(() => {});
  }, []);

  // Sync wake + AI settings into phone localStorage so Standalone Mobile AI works when PC is OFF!
  useEffect(() => {
    if (!authed || !pcOnline) return;
    let alive = true;
    let retryTimer = null;

    apiFetch("/api/telemetry")
      .then((t) => alive && setTelemetry(t))
      .catch((err) => {
        if (err.message === "UNAUTHORIZED") {
          setStoredToken("");
          setAuthed(false);
        } else {
          setPcOnline(false);
        }
      });

    apiFetch("/api/config")
      .then((res) => {
        const c = res.config || {};
        setHasGeminiLive(Boolean(c.gemini_api_key || c.gemini_api_key_masked));
        if (c.chip_mode === "friday" || c.chip_mode === "jarvis" || c.chip_mode === "ultron") {
          setChip(c.chip_mode);
        }
        if (c.mic_device_id) {
          localStorage.setItem("jarvis_mic_device_id", c.mic_device_id);
        }
        saveWakeConfig({
          pc_mac_address: c.pc_mac_address || "F4-B5-20-49-F7-40",
          cloud_beacon_topic: c.cloud_beacon_topic || "",
          chip_mode: c.chip_mode || "jarvis",
          remote_wake_webhook_url: c.remote_wake_webhook_url || "",
          remote_wake_webhook_token: c.remote_wake_webhook_token || "",
          telegram_wake_bot_token: c.telegram_wake_bot_token || "",
          telegram_wake_chat_id: c.telegram_wake_chat_id || "",
          openrouter_api_key: c.openrouter_api_key || "",
          openrouter_model: c.openrouter_model || "",
          groq_api_key: c.groq_api_key || "",
          groq_model: c.groq_model || "",
          colab_api_url: c.colab_api_url || "",
          colab_api_key: c.colab_api_key || "",
        });
        if (c.colab_api_url && !getColabApiConfig().url) {
          setColabApiConfig({ url: c.colab_api_url, apiKey: c.colab_api_key || "" });
        }
      })
      .catch(() => {});

    refreshTunnel();
    const tunnelPoll = setTimeout(refreshTunnel, 5000);
    const loadWidgets = () => {
      apiFetch("/api/hud-widgets")
        .then((w) => {
          if (!alive) return;
          setHudWidgets(w);
          if (w?.native_live) setNativeLive(w.native_live);
        })
        .catch(() => {});
    };
    loadWidgets();
    const pollSafeGame = () => {
      apiFetch("/api/safe-game-status")
        .then((g) => alive && setActiveGame(g?.active_game || ""))
        .catch(() => {});
    };
    pollSafeGame();
    const widgetInterval = setInterval(() => {
      loadWidgets();
      pollSafeGame();
    }, 20000);

    const connectWs = () => {
      if (!alive) return;
      const token = encodeURIComponent(getStoredToken());
      const ws = new WebSocket(`${getWsBase()}/ws/hud?token=${token}`);
      wsRef.current = ws;

      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (msg.type === "telemetry") setTelemetry(msg.data);
          else if (msg.type === "state") setAiState(msg.state || "idle");
          else if (msg.type === "native_live_state") {
            setNativeLive((prev) => ({ ...prev, running: Boolean(msg.running), voice: msg.voice || prev.voice }));
            if (msg.state) setAiState(msg.state);
            if (msg.running) startAmbient(msg.chip || chip);
            else stopAmbient();
          } else if (msg.type === "live_mic_level") {
            setNativeLive((prev) => ({ ...prev, mic_level: Number(msg.level || 0) }));
          } else if (msg.type === "live_subtitle") {
            setLiveSubtitle((prev) =>
              msg.role === "user" ? { user: msg.text, assistant: "" } : { ...prev, assistant: msg.text }
            );
          } else if (msg.type === "live_transcript") {
            setMessages((prev) => [...prev, { role: msg.role, text: msg.text, mode: "gemini-3.8-live" }]);
          } else if (msg.type === "tool_event") {
            if (msg.status === "running") {
              setAiState("executing");
              playThinkPulse(chip);
            } else if (msg.status === "done") {
              setAiState("listening");
              showFocusCard(msg.tool, msg.result);
              if (msg.tool === "set_reminder" || msg.tool === "get_weather") loadWidgets();
            }
          } else if (msg.type === "toggle_webcam") {
            setCamEnabled(Boolean(msg.enable));
          } else if (msg.type === "camera_state" && msg.state) {
            setCamFx(msg.state);
          } else if (msg.type === "map_focus" && msg.latitude != null) {
            setMapFocus({ city: msg.city, latitude: msg.latitude, longitude: msg.longitude });
          } else if (msg.type === "holo_route" && msg.data) {
            playPanelFocus();
            setHoloRoute(msg.data);
          } else if (msg.type === "matrix_show") {
            setMatrixShow(Boolean(msg.enable));
          } else if (msg.type === "sleep_lock") {
            setSleepLocked(Boolean(msg.locked));
          } else if (msg.type === "native_live_error" && msg.message) {
            setMessages((prev) => [...prev, { role: "assistant", text: msg.message, mode: "live-info" }]);
          } else if (msg.type === "chip_changed" && msg.chip) {
            setChip(msg.chip);
            if (msg.animate_dock) {
              setAutoInsertChip(msg.chip);
              setChipDockOpen(true);
            }
          } else if (
            msg.type === "chip_clash_start" ||
            msg.type === "chip_clash_line" ||
            msg.type === "chip_clash_end"
          ) {
            handleClashEvent(msg);
          } else if (msg.type === "auto_game_boost" && msg.text) {
            showFocusCard("auto_game_boost", { ok: true, game: msg.game, actions: msg.actions, summary: msg.text });
            setMessages((prev) => {
              const last = prev[prev.length - 1];
              if (last?.text === msg.text) return prev;
              return [...prev, { role: "assistant", text: msg.text, mode: "auto-game-boost" }];
            });
          } else if (msg.type === "open_browser" && msg.url) openInAppBrowser(msg.url);
          else if (msg.type === "reminder_alert") {
            setMessages((prev) => [...prev, { role: "assistant", text: msg.text, mode: "alarm" }]);
            if (msg.audio_b64) {
              voicePlayer.playBase64(msg.audio_b64, msg.audio_mime || "audio/mpeg");
            } else {
              speakBrowserLocal(msg.text);
            }
          }
        } catch {}
      };

      ws.onclose = () => {
        if (alive) retryTimer = setTimeout(connectWs, 3000);
      };
    };

    connectWs();
    return () => {
      alive = false;
      clearTimeout(tunnelPoll);
      clearInterval(widgetInterval);
      if (retryTimer) clearTimeout(retryTimer);
      wsRef.current?.close();
    };
  }, [authed, pcOnline, refreshTunnel]);

  const handleWakeFromMobile = useCallback(async () => {
    const res = await fireDirectMobileWake();
    if (res.ok) {
      const msg = "PC uyandırma sinyali gönderildi kral! Bilgisayar açılınca otomatik bağlanacağım.";
      setMessages((prev) => [...prev, { role: "assistant", text: msg, mode: "wake" }]);
      speakBrowserLocal(msg, () => setAiState("speaking"), () => setAiState("idle"));
      return { ok: true, message: msg };
    }
    const mac = getWakeConfig().pc_mac_address || "F4-B5-20-49-F7-40";
    const msg =
      `Tarayıcı tek başına kapalı PC'ye UDP WoL atamaz kral. ` +
      `Aynı Wi-Fi'da ücretsiz bir WoL uygulamasına MAC (${mac}) girerek açabilirsin; ` +
      `4G/5G dış ağdan tek tıkla açmak için Ayarlar'a Telegram Bot veya ESP32/Akıllı Priz Webhook eklemen yeterli.`;
    setMessages((prev) => [...prev, { role: "assistant", text: msg, mode: "wake-info" }]);
    speakBrowserLocal("Aynı Wi-Fi'da WoL uygulaması, dış ağda ise Telegram veya akıllı priz köprüsü gerekiyor kral.");
    return { ok: false, message: msg };
  }, []);

  const handleSendCommand = useCallback(
    async (text, source = mode) => {
      if (!text.trim()) return;
      voicePlayer.stop(); // Instant Barge-In: interrupt ongoing speech cleanly!
      const low = text.toLowerCase();
      setMessages((prev) => [...prev, { role: "user", text }]);

      // Universal VIP Device Lock Command (/vip <kod>, /vip-off, /vip-durum) works both PC-online & offline
      const vipRes = await handleVipSlashCommand(text);
      if (vipRes?.handled) {
        setMessages((prev) => [...prev, { role: "assistant", text: vipRes.reply, mode: vipRes.mode }]);
        return;
      }

      // Universal Natural-Turkish FLUX.1 Image Generator (works both PC-online & offline + speaks in Voice mode!)
      if (isImageGenerationRequest(text)) {
        setAiState("thinking");
        try {
          const imgRes = await tryGenerateFluxImage(text, chip);
          if (imgRes?.reply) {
            setMessages((prev) => [...prev, { role: "assistant", text: imgRes.reply, mode: imgRes.mode }]);
            const spokenTxt = imgRes.reply.replace(/\[\[IMG:[\s\S]*?\]\]/g, "").trim();
            const onDone = () => {
              setAiState("idle");
              if (handsFreeRef.current) setTimeout(() => voice.startSingleListen(), 380);
            };
            if (spokenTxt) speakBrowserLocal(spokenTxt, () => setAiState("speaking"), onDone, chip);
            else onDone();
            return;
          }
        } catch {}
        setAiState("idle");
      }

      // Universal Super Features (3D Studio v2, Squad, Game Lag Doctor, Code/Site) even when PC is ONLINE!
      if (pcOnline && isUniversalSuperFeature(text)) {
        setAiState("thinking");
        let streamIdx = -1;
        let earlySpoke = false;
        const reqAbort = new AbortController();
        activeAbortRef.current = reqAbort;
        try {
          const res = await sendStandaloneMobileAI(
            text,
            messagesRef.current,
            chip,
            (partial) => {
              setMessages((prev) => {
                if (streamIdx === -1) {
                  streamIdx = prev.length;
                  return [...prev, { role: "assistant", text: partial, mode: `mobile-stream-${chip}`, ts: Date.now() }];
                }
                const next = prev.slice();
                if (next[streamIdx]) next[streamIdx] = { ...next[streamIdx], text: partial };
                return next;
              });
              if (!earlySpoke && partial.length >= 32 && !partial.includes("```")) {
                const mSent = partial.match(/^([^.!?]{24,220}[.!?])\s/);
                if (mSent) {
                  earlySpoke = true;
                  speakBrowserLocal(mSent[1], () => setAiState("speaking"), () => {}, chip);
                }
              }
            },
            reqAbort.signal
          );
          if (activeAbortRef.current === reqAbort) activeAbortRef.current = null;
          if (res?.aborted) {
            setAiState("idle");
            return;
          }
          setMessages((prev) => {
            if (streamIdx !== -1 && prev[streamIdx]) {
              const next = prev.slice();
              next[streamIdx] = { role: "assistant", text: res.reply, mode: res.mode, ts: Date.now() };
              return next;
            }
            return [...prev, { role: "assistant", text: res.reply, mode: res.mode, ts: Date.now() }];
          });
          const onDone = () => {
            setAiState("idle");
            if (handsFreeRef.current) setTimeout(() => voice.startSingleListen(), 360);
          };
          const speakable = res.reply.includes("```")
            ? "Kod ve sahneyi hazırladım kral, ekranda görebilirsin."
            : res.reply.replace(/\[\[(?:IMG|DIAG):[\s\S]*?\]\]/g, "").trim();
          if (!earlySpoke && speakable) speakBrowserLocal(speakable, () => setAiState("speaking"), onDone, chip);
          else setTimeout(onDone, 900);
          return;
        } catch {}
        setAiState("idle");
      }

      // Voice command to wake PC when PC is OFF!
      if (!pcOnline && anyMatch(low, ["pc aç", "pc'yi aç", "pc yi aç", "bilgisayarı aç", "bilgisayarı uyandır", "wake pc"])) {
        await handleWakeFromMobile();
        return;
      }

      // FULL STANDALONE MOBILE AI MODE when PC is OFF — including WhatsApp, SMS, Call & Phone Apps!
      if (!pcOnline) {
        const phoneReply = tryLocalPhoneAction(text);
        if (phoneReply) {
          setMessages((prev) => [...prev, { role: "assistant", text: phoneReply, mode: "phone-native" }]);
          speakBrowserLocal(phoneReply, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        if (anyMatch(low, ["kapışın", "kavga edin", "atışın", "voidle kapış", "vectorle kapış"])) {
          runStandaloneMobileClash(handleClashEvent, chip);
          return;
        }
        // 10 Zero-API-Key Standalone Mobile Voice Commands!
        if (anyMatch(low, ["günaydın", "sabah brifingi", "günün özeti"])) {
          setAiState("thinking");
          const brief = await buildMorningBriefing(chip);
          setMessages((prev) => [...prev, { role: "assistant", text: brief, mode: "morning-briefing" }]);
          speakBrowserLocal(brief, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        if (low.startsWith("konsey") || low.includes("konsey topla")) {
          const topic = text.replace(/^(?:konsey\s*topla|konsey)[:\s]*/i, "").trim() || text;
          setAiState("thinking");
          await runMobileTripleCouncil(topic, (entry) => {
            setMessages((prev) => [...prev, { role: "assistant", text: `[${entry.label}] ${entry.text}`, mode: "council" }]);
          });
          setAiState("idle");
          return;
        }
        if (anyMatch(low, ["kırmızı alarm", "acil durum", "beni koru"])) {
          const r = triggerRedAlertProtocol(true);
          setMessages((prev) => [...prev, { role: "assistant", text: r.message, mode: "red-alert" }]);
          speakBrowserLocal(r.message, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        const mExp = low.match(/([a-zçğıöşü]+)?(?:'?[ae]|'?y[ae])?\s*(\d+)\s*(?:tl|lira)\s*(?:harcadım|verdim|ödedim)/);
        if (mExp) {
          const cat = (mExp[1] || "Genel").trim();
          const amt = Number(mExp[2]);
          addExpense(amt, cat, text);
          const rep = `${amt} TL ${cat} harcaması kaydedildi kral. ${getMonthlyExpenseSummary().summary}`;
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "budget" }]);
          speakBrowserLocal(rep, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        if (anyMatch(low, ["kaç lira harcadım", "ne kadar harcadım", "bütçe özeti", "harcamalarım"])) {
          const rep = getMonthlyExpenseSummary().summary;
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "budget" }]);
          speakBrowserLocal(rep, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        const mAl = low.match(/(dolar|euro|altın|btc|bitcoin|eth)\s*(\d+(?:[.,]\d+)?)\s*(?:olunca|geçince|düşünce)\s*(?:uyar|haber ver)/);
        if (mAl) {
          const mapA = { dolar: "USD", euro: "EUR", altın: "GOLD", btc: "BTC", bitcoin: "BTC", eth: "ETH" };
          const asset = mapA[mAl[1]] || "USD";
          const target = Number(mAl[2].replace(",", "."));
          const dir = low.includes("düşünce") ? "below" : "above";
          addPriceAlert(asset, target, dir);
          const rep = `${asset} ${target} seviyesine ${dir === "below" ? "düşünce" : "ulaşınca"} seni sesli uyaracağım kral.`;
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "price-alert" }]);
          speakBrowserLocal(rep, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        if (anyMatch(low, ["notlarımı oku", "notlarım neler"])) {
          const rep = getOfflineNotesSummary();
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "notes" }]);
          speakBrowserLocal(rep, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        if (anyMatch(low, ["tercüman aç", "çeviri aç"])) {
          setTitanTools({ open: true, tab: "translate" });
          return;
        }
        if (anyMatch(low, ["odak başlat", "pomodoro başlat", "odak modu"])) {
          setTitanTools({ open: true, tab: "security" });
          return;
        }
        const mHabit = low.match(/^(?:alışkanlık|hedef)\s*(?:ekle|oluştur)[:\s]+(.+)$/);
        if (mHabit) {
          const title = text.slice(text.length - mHabit[1].length).trim();
          addHabit(title);
          const rep = `Günlük disiplin listene eklendi kral: ${title}.`;
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "habits" }]);
          speakBrowserLocal(rep, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        if (anyMatch(low, ["alışkanlıklarım", "hedeflerim", "disiplin durumu"])) {
          const rep = getHabitStatusBrief(chip);
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "habits" }]);
          speakBrowserLocal(rep, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        if (anyMatch(low, ["gece modu", "iyi geceler makrosu", "uyku modu"])) {
          const rep = await runMacroById("night", chip);
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "macro" }]);
          return;
        }
        if (anyMatch(low, ["derin odak", "odak makrosu", "pomodoro başlat"])) {
          const rep = await runMacroById("focus", chip);
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "macro" }]);
          return;
        }
        const mMemo = low.match(/^(?:sesli not|fikir)\s*(?:al|ekle|kaydet)[:\s]+(.+)$/);
        if (mMemo) {
          const body = text.slice(text.length - mMemo[1].length).trim();
          addVoiceMemo(body, "Sesli");
          const rep = `Sesli fikir kasana eklendi kral: ${body}`;
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "memo" }]);
          speakBrowserLocal(rep, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        if (anyMatch(low, ["sesli notlarımı özetle", "fikirlerimi özetle", "ses notlarım"])) {
          setAiState("thinking");
          const rep = await summarizeVoiceMemosZeroKey(chip);
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "memo" }]);
          speakBrowserLocal(rep, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        // v29.0 Voice Shortcuts for 10 New 0-Key Power Features
        if (anyMatch(low, ["su içtim", "bir bardak su"])) {
          addWaterMl(250);
          const rep = getWaterStatusBrief(chip);
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "water" }]);
          speakBrowserLocal(rep, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        if (anyMatch(low, ["kaç bardak su", "su durumum", "ne kadar su içtim"])) {
          const rep = getWaterStatusBrief(chip);
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "water" }]);
          speakBrowserLocal(rep, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        const mTask = low.match(/^görev\s*(?:ekle|oluştur)[:\s]+(.+)$/);
        if (mTask) {
          const title = text.slice(text.length - mTask[1].length).trim();
          addTask(title, low.includes("acil") ? "high" : "normal");
          const rep = `Görev listene eklendi kral: ${title}.`;
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "tasks" }]);
          speakBrowserLocal(rep, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        if (anyMatch(low, ["görevlerim", "yapılacaklar listesi"])) {
          const rep = getTasksBrief(chip);
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "tasks" }]);
          speakBrowserLocal(rep, () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        if (anyMatch(low, ["güçlü şifre üret", "şifre oluştur"])) {
          const pw = generateStrongPassword(16, true);
          try { navigator.clipboard?.writeText?.(pw); } catch {}
          const rep = `Yeni 16 karakterlik kırılmaz şifren hazır ve panoya kopyalandı: ${pw}`;
          setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "password" }]);
          speakBrowserLocal("Yeni güçlü şifren üretildi ve panoya kopyalandı kral.", () => setAiState("speaking"), () => setAiState("idle"), chip);
          return;
        }
        const mDec = low.match(/^karar ver[:\s]+(.+)$/);
        if (mDec) {
          const d = pickRandomDecision(mDec[1]);
          if (d.ok) {
            const rep = `Karar motoru seçti kral: ${d.choice}!`;
            setMessages((prev) => [...prev, { role: "assistant", text: rep, mode: "decision" }]);
            speakBrowserLocal(rep, () => setAiState("speaking"), () => setAiState("idle"), chip);
            return;
          }
        }
        if (anyMatch(low, ["çeviri modu", "canlı çeviri", "canlı tercüman", "tercüman aç", "çevirici aç"])) {
          setInterpreterOpen(true);
          return;
        }
        if (anyMatch(low, ["belge aç", "pdf oku", "pdf aç", "dosya özetle", "belge okuyucu"])) {
          setDocReaderOpen(true);
          return;
        }
        if (anyMatch(low, ["nefes egzersizi", "stres koçu", "nefes aç"])) {
          setTitanTools({ open: true, tab: "health" });
          return;
        }
        if (anyMatch(low, ["qr kod üret", "qr oluştur"])) {
          setTitanTools({ open: true, tab: "utils" });
          return;
        }
        if (/([\d.,]+\s*(?:dolar|usd|euro|eur|sterlin|gbp|tl|km|mil|kg|lb|cm|inç|gb|mb)\s*(?:kaç|kac))|([\d.,]+(?:'?[uüıi]n)?\s*(?:yüzde|%)\s*[\d.,]+)/.test(low)) {
          const calc = await smartCalculateOrConvert(text);
          if (calc.ok) {
            setMessages((prev) => [...prev, { role: "assistant", text: calc.result, mode: "calc" }]);
            speakBrowserLocal(calc.result, () => setAiState("speaking"), () => setAiState("idle"), chip);
            return;
          }
        }
        if (anyMatch(low, ["özetleyici aç", "ders dinleyici"])) {
          setTitanTools({ open: true, tab: "scribe" });
          return;
        }
        if (anyMatch(low, ["void'e geç", "voide geç", "ultron'a geç", "ultrona geç"])) {
          setChip("ultron");
          saveWakeConfig({ chip_mode: "ultron" });
          const r = "V.O.I.D. devrede. Ne istiyorsun lan?";
          setMessages((prev) => [...prev, { role: "assistant", text: r, mode: "chip" }]);
          speakBrowserLocal(r, () => setAiState("speaking"), () => setAiState("idle"), "ultron");
          return;
        }
        if (anyMatch(low, ["nova'ya geç", "novaya geç", "friday'e geç", "fridaye geç"])) {
          setChip("friday");
          saveWakeConfig({ chip_mode: "friday" });
          const r = "N.O.V.A. hazır patron, söyle ne yapıyoruz?";
          setMessages((prev) => [...prev, { role: "assistant", text: r, mode: "chip" }]);
          speakBrowserLocal(r, () => setAiState("speaking"), () => setAiState("idle"), "friday");
          return;
        }
        if (anyMatch(low, ["vector'e geç", "vectore geç", "jarvis'e geç", "jarvise geç"])) {
          setChip("jarvis");
          saveWakeConfig({ chip_mode: "jarvis" });
          const r = "V.E.C.T.O.R. emrinizde efendim.";
          setMessages((prev) => [...prev, { role: "assistant", text: r, mode: "chip" }]);
          speakBrowserLocal(r, () => setAiState("speaking"), () => setAiState("idle"), "jarvis");
          return;
        }
        setAiState("thinking");
        let streamIdx = -1;
        let earlySpoke = false;
        const reqAbort = new AbortController();
        activeAbortRef.current = reqAbort;
        try {
          const res = await sendStandaloneMobileAI(
            text,
            messagesRef.current,
            chip,
            (partial) => {
              setMessages((prev) => {
                if (streamIdx === -1) {
                  streamIdx = prev.length;
                  return [...prev, { role: "assistant", text: partial, mode: `mobile-stream-${chip}`, ts: Date.now() }];
                }
                const next = prev.slice();
                if (next[streamIdx]) next[streamIdx] = { ...next[streamIdx], text: partial };
                return next;
              });
              // Streaming-to-Speech: speak sentence #1 the millisecond it finishes!
              if (!earlySpoke && partial.length >= 32) {
                const mSent = partial.match(/^([^.!?]{24,220}[.!?])\s/);
                if (mSent) {
                  earlySpoke = true;
                  speakBrowserLocal(mSent[1], () => setAiState("speaking"), () => {}, chip);
                }
              }
            },
            reqAbort.signal
          );
          if (activeAbortRef.current === reqAbort) activeAbortRef.current = null;
          if (res?.aborted) {
            setAiState("idle");
            return;
          }
          if (res.holo_route) {
            playPanelFocus();
            setHoloRoute(res.holo_route);
          }
          setMessages((prev) => {
            if (streamIdx !== -1 && prev[streamIdx]) {
              const next = prev.slice();
              next[streamIdx] = { role: "assistant", text: res.reply, mode: res.mode };
              return next;
            }
            return [...prev, { role: "assistant", text: res.reply, mode: res.mode }];
          });
          const onStandaloneSpeechDone = () => {
            setAiState("idle");
            if (handsFreeRef.current) {
              setTimeout(() => {
                if (handsFreeRef.current) voice.startSingleListen();
              }, 320);
            }
          };
          if (!earlySpoke) {
            speakBrowserLocal(
              res.reply,
              () => setAiState("speaking"),
              onStandaloneSpeechDone,
              chip
            );
          } else {
            setTimeout(onStandaloneSpeechDone, 1600);
          }
        } catch (err) {
          setMessages((prev) => [...prev, { role: "assistant", text: `Mobil AI hatası: ${err.message}`, mode: "error" }]);
          setAiState("idle");
        }
        return;
      }

      setAiState("thinking");
      try {
        const res = await sendJarvisCommand(text, {
          includeScreen,
          speak: true,
          source,
        });
        if (Array.isArray(res.client_actions)) {
          res.client_actions.forEach((act) => {
            if (act?.type === "switch_chip" && act.chip) {
              setChip(act.chip);
            } else if (act?.type === "open_browser" && act.url) {
              openInAppBrowser(act.url);
            } else {
              executeClientAction(act);
            }
          });
        }
        setMessages((prev) => [
          ...prev,
          { role: "assistant", text: res.reply, tools: res.tools, mode: res.mode },
        ]);
        const onAudioFinished = () => {
          setAiState("idle");
          if (handsFreeRef.current) {
            setTimeout(() => voice.startSingleListen(), 350);
          }
        };
        if (res.speech_url) {
          voicePlayer.playStreamUrl(
            res.speech_url,
            () => setAiState("speaking"),
            onAudioFinished
          );
        } else if (res.audio_b64) {
          voicePlayer.playBase64(
            res.audio_b64,
            res.audio_mime || "audio/mpeg",
            () => setAiState("speaking"),
            onAudioFinished
          );
        } else {
          onAudioFinished();
        }
      } catch (err) {
        if (err.message === "UNAUTHORIZED") {
          setStoredToken("");
          setAuthed(false);
        } else {
          // If PC just went offline mid-chat, seamlessly fail over to Standalone Mobile AI!
          setPcOnline(false);
          const fallback = await sendStandaloneMobileAI(text, messagesRef.current, chip);
          setMessages((prev) => [...prev, { role: "assistant", text: fallback.reply, mode: fallback.mode }]);
          speakBrowserLocal(fallback.reply, () => setAiState("speaking"), () => setAiState("idle"));
          return;
        }
        setAiState("idle");
      }
    },
    [chip, handleWakeFromMobile, includeScreen, mode, pcOnline]
  );

  const voice = useJarvisVoice({
    onCommand: (spoken) => handleSendCommand(spoken, mode),
  });

  // Wire Android Native Notification Listener & Always-On Wake-Word callbacks!
  useEffect(() => {
    window.__onIncomingNotification = (n) => {
      if (!n?.sender || !n?.text) return;
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: `📩 [${n.app || "Bildirim"} · ${n.sender}] ${n.text}`,
          mode: "notification",
        },
      ]);
    };
    window.__onWakeWordCommand = (spoken) => {
      if (spoken && String(spoken).trim()) {
        handleSendCommand(String(spoken).trim(), "mobile");
      }
    };
    window.__onCarBluetoothEvent = (ev) => {
      if (!ev) return;
      if (ev.connected) {
        setCarCockpit({ open: true, device: ev.device || "Araç Bluetooth" });
      } else if (ev.parked) {
        setCarCockpit({ open: false, device: ev.device || "Araç Bluetooth" });
        setMessages((prev) => [
          ...prev,
          { role: "assistant", text: `🅿️ ${ev.device || "Araç"} bağlantısı kesildi; park yerin GPS piniyle otomatik kaydedildi.`, mode: "car-auto" },
        ]);
      }
    };
    return () => {
      delete window.__onIncomingNotification;
      delete window.__onWakeWordCommand;
      delete window.__onCarBluetoothEvent;
    };
  }, [handleSendCommand]);

  const geminiLive = useGeminiLive({
    onTranscript: (role, text) => {
      setMessages((prev) => [...prev, { role, text, mode: "gemini-live" }]);
    },
    onToolEvent: (evt) => {
      if (evt.status === "running") {
        setAiState("executing");
        playThinkPulse(chip);
      } else if (evt.status === "done") {
        setAiState("listening");
        showFocusCard(evt.tool, evt.result);
      }
    },
    onChipChanged: (ch) => {
      setChip(ch);
      saveWakeConfig({ chip_mode: ch });
      setAutoInsertChip(ch);
      setChipDockOpen(true);
      // Seamlessly hot-swap Gemini Live voice (Orus <-> Aoede <-> Algenib) when switched mid-conversation!
      setTimeout(() => geminiLive?.reconnectForChip?.(true, ch), 450);
    },
    onOpenBrowser: (u) => openInAppBrowser(u),
    onHoloRoute: (data) => {
      playPanelFocus();
      setHoloRoute(data);
    },
    onMatrixShow: (en) => setMatrixShow(Boolean(en)),
    onClashEvent: (ev) => handleClashEvent(ev),
    onStateChange: (st) => setAiState(st),
    onError: (msg) => {
      setMessages((prev) => [...prev, { role: "assistant", text: msg, mode: "live-info" }]);
      if (String(msg).includes("Gemini API")) {
        setSettingsOpen(true);
      }
    },
  });

  const runCommandWithSlash = useCallback(
    async (txt, src) => {
      const clean = String(txt || "").trim();
      if (!clean) return;
      if (/^\/temizle$/i.test(clean)) {
        setMessages([]);
        return;
      }
      if (/^\/s[ıi]f[ıi]rla$/i.test(clean)) {
        await handleResetAllChats({ keepPinned: false, clearMemory: false });
        return;
      }
      if (/^\/(blender|oyun|3d|oku)\s+/i.test(clean)) {
        setMessages((prev) => [...prev, { role: "user", text: clean, ts: Date.now() }]);
        setAiState("thinking");
        try {
          const slashRes = await executeChatSlashCommand(clean);
          if (slashRes?.handled) {
            setMessages((prev) => [...prev, { role: "assistant", text: slashRes.reply, mode: "slash-tool", ts: Date.now() }]);
            setAiState("idle");
            return;
          }
        } catch {}
        setAiState("idle");
      }
      if (src === "desktop" && mode === "desktop" && hasGeminiLive && pcOnline && !clean.startsWith("/")) {
        apiFetch("/api/native-live/text", { method: "POST", body: JSON.stringify({ text: clean }) }).catch(() => {});
        return;
      }
      if (geminiLive.connected && !clean.startsWith("/") && geminiLive.sendLiveText(clean)) return;
      handleSendCommand(clean, src || "mobile");
    },
    [mode, hasGeminiLive, pcOnline, geminiLive, handleSendCommand, handleResetAllChats]
  );

  // Desktop uses DIRECT Python PortAudio 24kHz Native Live Engine (zero WebView2 autoplay/mic issues!)
  const autoStartedLiveRef = useRef(false);
  useEffect(() => {
    if (authed && pcOnline && hasGeminiLive && mode === "desktop" && !autoStartedLiveRef.current) {
      autoStartedLiveRef.current = true;
      apiFetch("/api/native-live/start", { method: "POST", body: JSON.stringify({ announce: false }) })
        .then((st) => st && setNativeLive(st))
        .catch(() => {});
    }
  }, [authed, pcOnline, hasGeminiLive, mode]);

  const handleToggleNativeMic = useCallback(async () => {
    if (mode !== "desktop" || !hasGeminiLive) {
      if (geminiLive?.connected || geminiLive?.connecting) geminiLive.stopLive();
      else geminiLive.startLive();
      return;
    }
    try {
      if (!nativeLive.running) {
        const st = await apiFetch("/api/native-live/start", { method: "POST", body: JSON.stringify({ announce: false }) });
        setNativeLive(st);
      } else {
        const st = await apiFetch("/api/native-live/mute", { method: "POST", body: JSON.stringify({ muted: !nativeLive.muted }) });
        setNativeLive(st);
      }
    } catch {}
  }, [mode, hasGeminiLive, nativeLive, geminiLive]);

  const handleLogin = async (e) => {
    e.preventDefault();
    setAuthError("");
    try {
      await loginWithPin(pin);
      setAuthed(true);
      setPin("");
    } catch (err) {
      setAuthError(err.message || "Hatalı PIN");
    }
  };

  // PIN screen removed — instant zero-friction launch on both Mobile and Desktop!
  if (false && !authed && pcOnline) {
    return (
      <div
        className="hud-bg"
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: 18,
        }}
      >
        <form
          onSubmit={handleLogin}
          className="hud-panel"
          style={{
            width: "100%",
            maxWidth: 360,
            padding: 26,
            display: "flex",
            flexDirection: "column",
            gap: 14,
            textAlign: "center",
          }}
        >
          <div style={{ display: "flex", justifyContent: "center" }}>
            <ShieldCheck size={38} color="#00e5ff" />
          </div>
          <div className="mono" style={{ fontSize: 18, fontWeight: 800, color: "#00e5ff", letterSpacing: "0.2em" }}>
            A.E.G.I.S. OS
          </div>
          <div style={{ fontSize: 12, color: "#94a3b8" }}>
            Güvenli erişim için PIN kodunu girin (varsayılan: <span className="mono">2026</span>)
          </div>
          <input
            type="password"
            inputMode="numeric"
            className="hud-input mono"
            placeholder="PIN"
            value={pin}
            onChange={(e) => setPin(e.target.value)}
            style={{ textAlign: "center", fontSize: 18, letterSpacing: "0.35em" }}
            autoFocus
          />
          {authError && <div style={{ fontSize: 12, color: "#f43f5e" }}>{authError}</div>}
          <button type="submit" className="hud-btn active" style={{ padding: 12, fontSize: 13 }}>
            SİSTEME GİRİŞ YAP
          </button>
        </form>
      </div>
    );
  }

  return (
    <>
      {booting && (
        <BootOverlay
          chip={chip}
          customName={customChipNames[chip] || ""}
          onDone={() => setBooting(false)}
        />
      )}
      {mode === "mobile" || !pcOnline ? (
        <MobileCompanion
          pcOnline={pcOnline}
          aiState={aiState}
          chip={visualChip}
          customChipNames={customChipNames}
          hasGeminiLive={hasGeminiLive}
          browserUrl={browserUrl}
          browserSeq={browserSeq}
          onSwitchChip={handleSwitchChip}
          onOpenChipDock={() => { setAutoInsertChip(null); setChipDockOpen(true); }}
          onOpenCameraVisor={() => setCameraVisorOpen(true)}
          onOpenTitanTools={(tabName = "council") => setTitanTools({ open: true, tab: tabName })}
          onOpenInterpreter={() => setInterpreterOpen(true)}
          onOpenDocReader={() => setDocReaderOpen(true)}
          onTriggerClash={handleTriggerClash}
          onOpenHoloRoute={(r) => {
            playPanelFocus();
            setHoloRoute(r);
          }}
          geminiLive={geminiLive}
          telemetry={telemetry}
          messages={messages}
          threads={threads}
          activeThreadId={activeThreadId}
          onNewThread={handleNewThread}
          onSelectThread={handleSelectThread}
          onDeleteThread={handleDeleteThread}
          onTogglePinThread={handleTogglePinThread}
          onRenameThread={handleRenameThread}
          onExportThread={handleExportThread}
          onResetAllChats={handleResetAllChats}
          onStopGeneration={handleStopGeneration}
          onTruncateMessages={handleTruncateMessages}
          voice={voice}
          handsFree={handsFree}
          setHandsFree={setHandsFree}
          includeScreen={includeScreen}
          setIncludeScreen={setIncludeScreen}
          onSendCommand={(txt, src) => runCommandWithSlash(txt, src || "mobile")}
          onAppendMessages={(items) => setMessages((prev) => [...prev, ...items.map((x) => ({ ts: Date.now(), ...x }))])}
          onWakePc={handleWakeFromMobile}
          onCheckOnline={checkPcHealth}
          onOpenSettings={() => setSettingsOpen(true)}
          onSwitchDesktop={() => setMode("desktop")}
          installPrompt={installPrompt}
          onInstallApp={handleInstallApp}
        />
      ) : (
        <Suspense fallback={null}>
        <DesktopHUD
          aiState={aiState}
          chip={visualChip}
          clashState={clashState}
          sleepLocked={sleepLocked}
          activeGame={activeGame}
          onToggleSleepLock={async () => {
            try {
              const r = await apiFetch("/api/native-live/sleep", { method: "POST", body: JSON.stringify({ locked: !sleepLocked }) });
              if (r) setSleepLocked(Boolean(r.sleep_locked));
            } catch {}
          }}
          onTriggerClash={handleTriggerClash}
          customChipNames={customChipNames}
          focusCard={focusCard}
          onDismissFocusCard={() => setFocusCard(null)}
          ambientOn={ambientOn}
          onToggleAmbient={toggleAmbient}
          hasGeminiLive={hasGeminiLive}
          nativeLive={nativeLive}
          onToggleNativeMic={handleToggleNativeMic}
          liveSubtitle={liveSubtitle}
          hudWidgets={hudWidgets}
          camEnabled={camEnabled}
          camFx={camFx}
          mapFocus={mapFocus}
          onCameraEffect={async (action, value = "") => {
            try {
              const r = await apiFetch("/api/camera/effect", { method: "POST", body: JSON.stringify({ action, value }) });
              if (r) {
                setCamFx(r);
                if (r.running) setCamEnabled(true);
              }
            } catch {}
          }}
          onToggleCamera={async (forced) => {
            const next = typeof forced === "boolean" ? forced : !camEnabled;
            setCamEnabled(next);
            try {
              await apiFetch(next ? "/api/camera/start" : "/api/camera/stop", { method: "POST" });
            } catch {}
          }}
          browserUrl={browserUrl}
          browserSeq={browserSeq}
          onSwitchChip={handleSwitchChip}
          onOpenChipDock={() => { setAutoInsertChip(null); setChipDockOpen(true); }}
          geminiLive={geminiLive}
          telemetry={telemetry}
          messages={messages}
          threads={threads}
          activeThreadId={activeThreadId}
          onNewThread={handleNewThread}
          onSelectThread={handleSelectThread}
          onDeleteThread={handleDeleteThread}
          onTogglePinThread={handleTogglePinThread}
          onRenameThread={handleRenameThread}
          onExportThread={handleExportThread}
          onResetAllChats={handleResetAllChats}
          onStopGeneration={handleStopGeneration}
          onTruncateMessages={handleTruncateMessages}
          onAppendMessages={(items) => setMessages((prev) => [...prev, ...items.map((x) => ({ ts: Date.now(), ...x }))])}
          voice={voice}
          handsFree={handsFree}
          setHandsFree={setHandsFree}
          tunnelInfo={tunnelInfo}
          onSendCommand={(txt, src) => runCommandWithSlash(txt, src || "desktop")}
          onOpenSettings={() => setSettingsOpen(true)}
          onSwitchMobile={() => setMode("mobile")}
          onClearMemory={async () => {
            await apiFetch("/api/memory/clear", { method: "POST" });
            setMessages([{ role: "assistant", text: "Sohbet hafızası temizlendi kral.", mode: "core" }]);
          }}
        />
        </Suspense>
      )}

      <Suspense fallback={null}>
      <ChipDockModal
        open={chipDockOpen}
        activeChip={chip}
        customNames={customChipNames}
        autoInsertChip={autoInsertChip}
        onSelectChip={async (nextChip) => {
          await handleSwitchChip(nextChip);
          if (geminiLive?.connected) geminiLive.reconnectForChip();
        }}
        onRenameChip={handleRenameChip}
        onClose={() => {
          setChipDockOpen(false);
          setAutoInsertChip(null);
        }}
      />

      <MatrixRainOverlay active={matrixShow} chip={visualChip} onClose={() => setMatrixShow(false)} />

      {updateInfo && (
        <div
          style={{
            position: "fixed",
            bottom: 14,
            right: 14,
            zIndex: 96,
            padding: "8px 14px",
            borderRadius: 10,
            background: "rgba(3, 18, 28, 0.95)",
            border: "1px solid #00f5a0",
            boxShadow: "0 0 22px rgba(0,245,160,0.35)",
            display: "flex",
            alignItems: "center",
            gap: 10,
            fontSize: 11.5,
          }}
        >
          <span className="mono" style={{ color: "#00f5a0", fontWeight: 700 }}>
            YENİ SÜRÜM v{updateInfo.version}
          </span>
          {mode === "desktop" && pcOnline ? (
            <button
              className="hud-btn emerald"
              style={{ padding: "4px 9px", fontSize: 10.5 }}
              onClick={async () => {
                try {
                  const r = await apiFetch("/api/update/apply", { method: "POST" });
                  if (r?.ok) {
                    setUpdateInfo(null);
                    setMessages((prev) => [...prev, { role: "assistant", text: `PC sürümü güncellendi (${r.output || "OK"}). Sayfa yenileniyor...`, mode: "update" }]);
                    setTimeout(() => window.location.reload(), 1200);
                  } else {
                    setMessages((prev) => [...prev, { role: "assistant", text: `PC güncelleme hatası: ${r?.error || r?.output || "Bilinmeyen hata"}`, mode: "error" }]);
                  }
                } catch (e) {
                  setMessages((prev) => [...prev, { role: "assistant", text: `PC güncelleme başarısız: ${e?.message || e}`, mode: "error" }]);
                }
              }}
            >
              PC'yi Güncelle
            </button>
          ) : (
            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
              {isNativeAndroid() && typeof window.AndroidJarvis?.forceOtaSync === "function" && (
                <button
                  type="button"
                  className="hud-btn"
                  style={{ padding: "4px 8px", fontSize: 10.5 }}
                  onClick={() => window.AndroidJarvis.forceOtaSync()}
                >
                  ⚡ OTA
                </button>
              )}
              <button
                type="button"
                className="hud-btn emerald"
                style={{ padding: "4px 9px", fontSize: 10.5 }}
                onClick={() => {
                  if (isNativeAndroid() && typeof window.AndroidJarvis?.openExternalUrl === "function") {
                    window.AndroidJarvis.openExternalUrl(updateInfo.url);
                  } else {
                    window.open(updateInfo.url, "_blank", "noopener,noreferrer");
                  }
                }}
              >
                APK İndir / Güncelle
              </button>
            </div>
          )}
          <button className="hud-btn" style={{ padding: "3px 6px", fontSize: 10 }} onClick={() => setUpdateInfo(null)}>
            ✕
          </button>
        </div>
      )}

      <CarCockpitOverlay
        open={carCockpit.open}
        deviceName={carCockpit.device}
        chip={visualChip}
        onTriggerClash={handleTriggerClash}
        onClose={() => setCarCockpit((p) => ({ ...p, open: false }))}
      />

      <LiveInterpreterModal
        open={interpreterOpen}
        chip={visualChip}
        onClose={() => setInterpreterOpen(false)}
      />

      <DocReaderModal
        open={docReaderOpen}
        chip={visualChip}
        onClose={() => setDocReaderOpen(false)}
      />

      <OnboardingModal
        open={onboardingOpen}
        onComplete={({ chip: chosenChip }) => {
          onboardingDismissedRef.current = true;
          setChip(chosenChip);
          setOnboardingOpen(false);
          setPcOnline(false);
        }}
      />

      <ClashArenaOverlay clashState={clashState} />

      <HoloRouteModal
        routeData={holoRoute}
        chip={visualChip}
        onUpdateRoute={(next) => setHoloRoute(next)}
        onClose={() => setHoloRoute(null)}
      />

      <CameraVisorModal
        open={cameraVisorOpen}
        chip={visualChip}
        onResult={(promptTxt, replyTxt) => {
          setMessages((prev) => [
            ...prev,
            { role: "user", text: `📷 ${promptTxt}` },
            { role: "assistant", text: replyTxt, mode: "camera-vision" },
          ]);
        }}
        onClose={() => setCameraVisorOpen(false)}
      />

      <TitanToolsModal
        open={titanTools.open}
        initialTab={titanTools.tab}
        chip={visualChip}
        onClose={() => setTitanTools((p) => ({ ...p, open: false }))}
      />

      <SettingsModal
        open={settingsOpen}
        onClose={() => {
          setSettingsOpen(false);
          apiFetch("/api/config")
            .then((res) => {
              const c = res.config || {};
              setHasGeminiLive(Boolean(c.gemini_api_key || c.gemini_api_key_masked));
            })
            .catch(() => {});
        }}
        tunnelInfo={tunnelInfo}
        onTunnelRefresh={async () => {
          const info = await apiFetch("/api/tunnel/start", { method: "POST" });
          setTunnelInfo(info);
        }}
      />
      </Suspense>
    </>
  );
}

function anyMatch(text, list) {
  return list.some((k) => text.includes(k));
}
