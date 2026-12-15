// language: JavaScript, file: frontend/src/components/WorkspaceAgentPanel.jsx, target: React 18
import React, { useEffect, useRef, useState } from "react";
import {
  UNIVERSAL_FILE_ACCEPT,
  auditWorkspaceFileApi,
  uploadFileToWorkspace,
} from "../utils/fileIntake.js";
import {
  CheckCircle2,
  Cpu,
  FileCode2,
  FolderOpen,
  Globe,
  Layers,
  Package,
  Play,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Square,
  Terminal,
  Zap,
} from "lucide-react";
import { apiFetch, getApiUrl, getStoredToken, getWsBase } from "../api.js";

export default function WorkspaceAgentPanel({ isMobileLayout = false }) {
  const [subMode, setSubMode] = useState("workspace"); // workspace | studio_team | vault
  const [dirInput, setDirInput] = useState("");
  const [wsStatus, setWsStatus] = useState(null);
  const [wsFiles, setWsFiles] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [fileAudit, setFileAudit] = useState(null);
  const [semQuery, setSemQuery] = useState("");
  const [semHits, setSemHits] = useState(null);
  const [reactRes, setReactRes] = useState(null);
  const [reactBusy, setReactBusy] = useState(false);
  const [codexGoal, setCodexGoal] = useState("Yeni modül dosyası oluştur, mevcut kodla bağla ve test/syntax kontrolünü çalıştır");
  const [codexTurns, setCodexTurns] = useState(6);
  const [codexJob, setCodexJob] = useState(null);
  const [repoMapText, setRepoMapText] = useState("");
  const [swarmJob, setSwarmJob] = useState(null);
  const [devopsOut, setDevopsOut] = useState("");
  const [skillsList, setSkillsList] = useState([]);
  const [skillName, setSkillName] = useState("");
  const [skillUrl, setSkillUrl] = useState("");
  const [webKind, setWebKind] = useState("web");
  const [webQuery, setWebQuery] = useState("");
  const [webRes, setWebRes] = useState(null);
  const [mcpServers, setMcpServers] = useState({});
  const [mcpName, setMcpName] = useState("");
  const [mcpTransport, setMcpTransport] = useState("http");
  const [mcpTarget, setMcpTarget] = useState("");
  const [voxaStatus, setVoxaStatus] = useState(null);
  const [voxaOut, setVoxaOut] = useState("");
  const [watchRunning, setWatchRunning] = useState(false);
  const [voiceListening, setVoiceListening] = useState(false);
  const [tunnelInfo, setTunnelInfo] = useState(null);
  const [projTemplates, setProjTemplates] = useState([]);
  const [cc0Query, setCc0Query] = useState("car");
  const [cc0Hits, setCc0Hits] = useState([]);
  const [apiHealth, setApiHealth] = useState([]);
  const [tgToken, setTgToken] = useState("");
  const wsUploadRef = useRef(null);
  const [taskGoal, setTaskGoal] = useState("Oyuna şeffaf camlı kokpit + ıslak asfalt GLSL yansıma shader'ı ekle ve build/WebGL QA doğrula");
  const [taskMaxRounds, setTaskMaxRounds] = useState(3);
  const [autoRollback, setAutoRollback] = useState(false);
  const [activeTask, setActiveTask] = useState(null);
  const [verifyRes, setVerifyRes] = useState(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  // 0 TL Studio Team state
  const [stPrompt, setStPrompt] = useState("Antik taş tapınakta kılıçlı gölge şövalyesi veya yağmurlu siberpunk açık dünya oyunu");
  const [stNeural3D, setStNeural3D] = useState(true);
  const [stJob, setStJob] = useState(null);
  const [stProjects, setStProjects] = useState([]);
  const [stPlayUrl, setStPlayUrl] = useState("");
  const [stSyncMsg, setStSyncMsg] = useState("");

  // Vault & 0 TL Distill state
  const [vaultMods, setVaultMods] = useState([]);
  const [distillRes, setDistillRes] = useState("");

  const loadWorkspaceStatus = async () => {
    try {
      const d = await apiFetch("/api/workspace/status");
      setWsStatus(d);
      setWsFiles(d?.files || []);
      if (d?.workspace_root && !dirInput) setDirInput(d.workspace_root);
    } catch {}
  };

  const loadStudioProjectsAndVault = async () => {
    try {
      const [sp, vm, sk, mc, vx, pf, pt] = await Promise.all([
        apiFetch("/api/mega-crew/projects").catch(() => ({ projects: [] })),
        apiFetch("/api/vault/modules").catch(() => ({ modules: [] })),
        apiFetch("/api/skills/list").catch(() => ({ skills: [] })),
        apiFetch("/api/mcp/servers").catch(() => ({ servers: {} })),
        apiFetch("/api/voxagame/status").catch(() => null),
        apiFetch("/api/platform/status").catch(() => null),
        apiFetch("/api/platform/templates").catch(() => ({ templates: [] })),
      ]);
      setStProjects(sp?.projects || []);
      setVaultMods(vm?.modules || []);
      setSkillsList(sk?.skills || []);
      setMcpServers(mc?.servers || {});
      if (vx) setVoxaStatus(vx);
      if (pf) setTunnelInfo(pf);
      setProjTemplates(pt?.templates || []);
    } catch {}
  };

  useEffect(() => {
    loadWorkspaceStatus();
    loadStudioProjectsAndVault();
    let ws = null;
    try {
      const tok = encodeURIComponent(getStoredToken() || "");
      ws = new WebSocket(`${getWsBase()}/ws/workspace?token=${tok}`);
      ws.onmessage = (ev) => {
        try {
          const data = JSON.parse(ev.data);
          if (data?.type === "workspace_task" && data.task) {
            setActiveTask(data.task);
            if (data.task.status !== "running") loadWorkspaceStatus();
          }
        } catch {}
      };
    } catch {}
    return () => {
      try { ws?.close(); } catch {}
    };
  }, []);

  useEffect(() => {
    if (!activeTask || activeTask.status !== "running") return;
    const id = setInterval(async () => {
      try {
        const t = await apiFetch(`/api/workspace/task/status/${activeTask.task_id}`);
        if (t?.task_id) {
          setActiveTask(t);
          if (t.status !== "running") loadWorkspaceStatus();
        }
      } catch {}
    }, 2000);
    return () => clearInterval(id);
  }, [activeTask?.task_id, activeTask?.status]);

  useEffect(() => {
    if (!codexJob || codexJob.status !== "running") return;
    const id = setInterval(async () => {
      try {
        const j = await apiFetch(`/api/codex/status/${codexJob.job_id}`);
        if (j?.job_id) {
          setCodexJob(j);
          if (j.status !== "running") loadWorkspaceStatus();
        }
      } catch {}
    }, 1500);
    return () => clearInterval(id);
  }, [codexJob?.job_id, codexJob?.status]);

  useEffect(() => {
    if (!stJob || stJob.status !== "running") return;
    const id = setInterval(async () => {
      try {
        const j = await apiFetch(`/api/mega-crew/status/${stJob.job_id}`);
        if (j?.job_id) {
          setStJob(j);
          if (j.status !== "running") {
            loadStudioProjectsAndVault();
            if (j.play_url) {
              const tok = encodeURIComponent(getStoredToken() || "");
              setStPlayUrl(`${getApiUrl(j.play_url)}?token=${tok}`);
            }
          }
        }
      } catch {}
    }, 1500);
    return () => clearInterval(id);
  }, [stJob?.job_id, stJob?.status]);

  const handleAttach = async (e) => {
    e.preventDefault();
    if (!dirInput.trim() || busy) return;
    setBusy(true);
    setMsg("");
    try {
      const res = await apiFetch("/api/workspace/attach", {
        method: "POST",
        body: JSON.stringify({ directory: dirInput.trim() }),
      });
      setWsStatus({ attached: true, ...res });
      setWsFiles(res?.files || []);
      setMsg(`Bağlandı (${res?.engine || "project"}, ${res?.file_count || 0} dosya)`);
    } catch (err) {
      setMsg(`Bağlanamadı: ${err?.message || err}`);
    } finally {
      setBusy(false);
    }
  };

  const handleInspectFile = async (relPath) => {
    try {
      const res = await apiFetch("/api/workspace/read", {
        method: "POST",
        body: JSON.stringify({ path: relPath, start_line: 1, end_line: 140 }),
      });
      if (res?.ok) setSelectedFile(res);
    } catch (err) {
      setMsg(String(err?.message || err));
    }
  };

  const handleStartTask = async () => {
    if (activeTask?.status === "running") {
      await apiFetch(`/api/workspace/task/cancel/${activeTask.task_id}`, { method: "POST" }).catch(() => {});
      return;
    }
    if (!taskGoal.trim()) return;
    setMsg("");
    try {
      const res = await apiFetch("/api/workspace/task/start", {
        method: "POST",
        body: JSON.stringify({ goal: taskGoal.trim(), max_rounds: taskMaxRounds, auto_rollback_on_fail: autoRollback }),
      });
      setActiveTask(res);
    } catch (err) {
      setMsg(`Görev hatası: ${err?.message || err}`);
    }
  };

  const handleVerifyNow = async () => {
    setBusy(true);
    setMsg("");
    try {
      const res = await apiFetch("/api/workspace/verify?run_webgl_qa=true", { method: "POST" });
      setVerifyRes(res);
      setMsg(res?.ok ? "Doğrulama PASS!" : "Doğrulamada hata bulundu.");
    } catch (err) {
      setMsg(String(err?.message || err));
    } finally {
      setBusy(false);
    }
  };

  const handleRollback = async (snapId = "") => {
    setBusy(true);
    setMsg("");
    try {
      const res = await apiFetch("/api/workspace/rollback", {
        method: "POST",
        body: JSON.stringify({ snapshot_id: snapId }),
      });
      if (res?.ok) {
        setMsg(`Geri alındı (${res.snapshot_id}): ${(res.restored || []).length} dosya kurtarıldı.`);
        loadWorkspaceStatus();
      } else {
        setMsg(res?.error || "Rollback başarısız.");
      }
    } catch (err) {
      setMsg(String(err?.message || err));
    } finally {
      setBusy(false);
    }
  };

  const handleStartStudioTeam = async () => {
    if (!stPrompt.trim()) return;
    setMsg("");
    setStSyncMsg("");
    try {
      const res = await apiFetch("/api/mega-crew/start", {
        method: "POST",
        body: JSON.stringify({ prompt: stPrompt.trim(), max_rounds: 2, generate_neural_3d: stNeural3D, allow_ai_code_refine: false }),
      });
      setStJob(res);
    } catch (err) {
      setMsg(String(err?.message || err));
    }
  };

  const handleSyncMegaToWorkspace = async (slug) => {
    if (!slug) return;
    setStSyncMsg("");
    try {
      const res = await apiFetch(`/api/mega-crew/sync-workspace/${encodeURIComponent(slug)}`, { method: "POST" });
      if (res?.ok) {
        setStSyncMsg(`${res.copied_files} dosya PC Workspace'e (${res.target_dir}) kopyalandı!`);
        loadWorkspaceStatus();
      } else {
        setStSyncMsg(res?.error || "Aktarım başarısız.");
      }
    } catch (err) {
      setStSyncMsg(String(err?.message || err));
    }
  };

  const handleDistillAction = async (kind) => {
    setBusy(true);
    setDistillRes("");
    try {
      const res =
        kind === "gold"
          ? await apiFetch("/api/distill/build-gold", { method: "POST" })
          : await apiFetch("/api/distill/harvest", { method: "POST", body: JSON.stringify({ limit: 4, model_id: "vector-apex-code" }) });
      setDistillRes(
        kind === "gold"
          ? `Gold Paket OK: ${res.sft_count || 0} SFT + ${res.dpo_count || 0} DPO Colab'a yazıldı.`
          : `0 TL Öğretmen Hasadı: ${res.accepted || 0}/${res.tried || 0} doğrulandı.`
      );
    } catch (err) {
      setDistillRes(String(err?.message || err));
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    if (!swarmJob || swarmJob.status !== "running") return;
    const id = setInterval(async () => {
      try {
        const s = await apiFetch(`/api/swarm/status/${swarmJob.job_id}`);
        if (s?.job_id) setSwarmJob(s);
      } catch {}
    }, 2000);
    return () => clearInterval(id);
  }, [swarmJob?.job_id, swarmJob?.status]);

  return (
    <div style={{ flex: 1, minHeight: 0, minWidth: 0, width: "100%", maxWidth: "100%", display: "flex", flexDirection: "column", gap: 9, overflow: "hidden" }}>
      <div className="apex-status-strip mono">
        <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
          <span style={{ width: 7, height: 7, borderRadius: "50%", background: wsStatus?.attached ? "#4ade80" : "#64748b" }} />
          {wsStatus?.attached ? `Proje: ${wsStatus.engine}` : "Proje: Bağlı değil"}
        </span>
        <span style={{ display: "inline-flex", alignItems: "center", gap: 10 }}>
          <span style={{ color: voxaStatus?.built ? "#4ade80" : "#94a3b8" }}>VoxaGame: {voxaStatus?.built ? "Hazır" : "Bekliyor"}</span>
          <span>Skill: {skillsList.length}</span>
          {watchRunning && <span style={{ color: "#38bdf8" }}>● Watch Aktif</span>}
        </span>
      </div>
      <div className="apex-pill-bar" style={{ display: "grid", gridTemplateColumns: isMobileLayout ? "repeat(3, minmax(0, 1fr))" : "repeat(6, auto)", justifyContent: isMobileLayout ? "stretch" : "start", gap: 4, flexShrink: 0, width: "100%" }}>
        {[
          { id: "workspace", label: isMobileLayout ? "PC Proje" : "PC Proje", Icon: FolderOpen },
          { id: "codex", label: "Codex", Icon: Terminal },
          { id: "voxagame", label: "VoxaGame", Icon: Play },
          { id: "skills_web", label: "Skill+Web", Icon: Globe },
          { id: "studio_team", label: "8-Ajan", Icon: Sparkles },
          { id: "vault", label: "Vault", Icon: Layers },
        ].map(({ id, label, Icon }) => (
          <button
            key={id}
            type="button"
            className={`hud-btn ${subMode === id ? "active" : ""}`}
            style={{ padding: "5px 6px", fontSize: 10, minWidth: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
            onClick={() => setSubMode(id)}
          >
            <Icon size={11} style={{ flexShrink: 0 }} /> <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{label}</span>
          </button>
        ))}
      </div>

      {subMode === "workspace" && (
        <div className="scroll-thin" style={{ flex: 1, minHeight: 0, minWidth: 0, width: "100%", overflowY: "auto", overflowX: "hidden", display: "grid", gridTemplateColumns: isMobileLayout ? "minmax(0, 1fr)" : "minmax(0, 1fr) minmax(0, 1fr)", gap: 12 }}>
          <div style={{ minWidth: 0, maxWidth: "100%", display: "flex", flexDirection: "column", gap: 8, padding: 11, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.72)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
              <span className="hud-title"><FolderOpen size={13} /> CANLI PC WORKSPACE AJANI</span>
              <span className="mono" style={{ fontSize: 10, color: wsStatus?.attached ? "#4ade80" : "#94a3b8" }}>
                {wsStatus?.attached ? `BAĞLI · ${wsStatus.engine}` : "BAĞLI DEĞİL"}
              </span>
            </div>
            <form onSubmit={handleAttach} style={{ display: "flex", gap: 6 }}>
              <input
                type="text"
                className="hud-input mono"
                placeholder="C:\Users\...\oyun_projem"
                value={dirInput}
                onChange={(e) => setDirInput(e.target.value)}
                style={{ flex: 1, minWidth: 0, fontSize: 11 }}
              />
              <button type="submit" className="hud-btn active" style={{ padding: "6px 10px", fontSize: 11, flexShrink: 0 }} disabled={busy}>
                Bağlan
              </button>
            </form>

            <textarea
              className="hud-input"
              rows={3}
              value={taskGoal}
              onChange={(e) => setTaskGoal(e.target.value)}
              placeholder="PC'deki oyuna ne eklensin / düzeltilsin?"
              style={{ width: "100%", resize: "vertical", padding: 8, fontSize: 11.5 }}
            />
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
              <select className="hud-input" style={{ width: "auto", padding: "5px 8px", fontSize: 11 }} value={taskMaxRounds} onChange={(e) => setTaskMaxRounds(Number(e.target.value))}>
                <option value={2}>2 Tur</option>
                <option value={3}>3 Tur (Önerilen)</option>
                <option value={5}>5 Tur (Derin QA)</option>
              </select>
              <label style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: 10.5, color: "#cbd5e1" }}>
                <input type="checkbox" checked={autoRollback} onChange={(e) => setAutoRollback(e.target.checked)} />
                Hata olursa otomatik Rollback
              </label>
            </div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              <button
                type="button"
                className={`hud-btn ${activeTask?.status === "running" ? "danger" : "active"}`}
                style={{ flex: 1, padding: "7px 10px", fontSize: 11 }}
                onClick={handleStartTask}
              >
                {activeTask?.status === "running" ? <><Square size={12} /> Durdur</> : <><Zap size={12} /> Dosyaya Bağlan &amp; Geliştir</>}
              </button>
              <button type="button" className="hud-btn" style={{ padding: "7px 10px", fontSize: 11 }} onClick={handleVerifyNow} disabled={busy}>
                <ShieldCheck size={12} /> Build + WebGL Test
              </button>
              <button type="button" className="hud-btn danger" style={{ padding: "7px 10px", fontSize: 11 }} onClick={() => handleRollback(activeTask?.last_snapshot_id || "")} disabled={busy}>
                <RotateCcw size={12} /> Geri Al
              </button>
            </div>
            {msg && <div className="mono" style={{ fontSize: 10.5, color: "#38bdf8" }}>{msg}</div>}

            <details className="apex-drawer">
              <summary>Hızlı Şablon Galerisi &amp; 4G/5G Tünel ({projTemplates.length} şablon) ▾</summary>
              <div style={{ display: "flex", gap: 5, flexWrap: "wrap", marginBottom: 7 }}>
                <button
                  type="button"
                  className={`hud-btn ${tunnelInfo?.running ? "danger" : "emerald"}`}
                  style={{ padding: "4px 8px", fontSize: 10 }}
                  onClick={async () => {
                    const r = await apiFetch(tunnelInfo?.running ? "/api/platform/tunnel/stop" : "/api/platform/tunnel/start", { method: "POST" });
                    setTunnelInfo(r);
                    setMsg(r.url ? `4G/5G Tünel Aktif: ${r.url}` : (r.error || (r.running ? "Tünel açıldı" : "Tünel kapatıldı")));
                  }}
                >
                  {tunnelInfo?.running ? "4G/5G Tüneli Kapat" : "4G/5G Cloudflare Tünel Aç"}
                </button>
                <button
                  type="button"
                  className="hud-btn"
                  style={{ padding: "4px 8px", fontSize: 10 }}
                  onClick={async () => {
                    const next = !tunnelInfo?.autostart;
                    const r = await apiFetch("/api/platform/autostart", { method: "POST", body: JSON.stringify({ enable: next }) });
                    setTunnelInfo((prev) => ({ ...(prev || {}), autostart: r.enabled }));
                    setMsg(r.enabled ? "Windows Otomatik Başlatma AÇILDI" : "Windows Otomatik Başlatma KAPATILDI");
                  }}
                >
                  Oto-Başlat: {tunnelInfo?.autostart ? "AÇIK" : "KAPALI"}
                </button>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 5 }}>
                {projTemplates.map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    className="hud-btn"
                    style={{ flexDirection: "column", alignItems: "flex-start", padding: "6px 8px", textAlign: "left" }}
                    onClick={async () => {
                      const r = await apiFetch("/api/platform/templates/create", { method: "POST", body: JSON.stringify({ template_id: t.id }) });
                      setMsg(r.ok ? `Şablon hazır & bağlandı: ${r.project_dir}` : r.error);
                      loadWorkspaceStatus();
                    }}
                  >
                    <span className="mono" style={{ fontSize: 10, color: "#38bdf8" }}>{t.name}</span>
                    <span style={{ fontSize: 9.5, color: "#94a3b8" }}>{t.kind}</span>
                  </button>
                ))}
              </div>
            </details>

            {activeTask && (
              <div style={{ padding: 8, borderRadius: 6, background: "rgba(0,0,0,0.45)", border: "1px solid var(--border-hud)", display: "flex", flexDirection: "column", gap: 5 }}>
                <div className="mono" style={{ display: "flex", justifyContent: "space-between", fontSize: 10.5, color: "var(--cyan)" }}>
                  <span>{activeTask.status} ({activeTask.phase})</span>
                  <span>{activeTask.last_snapshot_id ? `snap:${activeTask.last_snapshot_id.slice(-6)}` : ""}</span>
                </div>
                <div className="mono scroll-thin" style={{ maxHeight: 130, overflowY: "auto", fontSize: 10, color: "#cbd5e1", lineHeight: 1.45 }}>
                  {(activeTask.logs || []).map((l, i) => <div key={i}>{l}</div>)}
                </div>
              </div>
            )}

            {verifyRes && (
              <div style={{ padding: 8, borderRadius: 6, border: `1px solid ${verifyRes.ok ? "rgba(74,222,128,0.5)" : "rgba(251,113,133,0.5)"}`, background: "rgba(2, 8, 18, 0.8)" }}>
                <div className="mono" style={{ fontSize: 10.5, color: verifyRes.ok ? "#4ade80" : "#fb7185" }}>
                  Doğrulama ({verifyRes.engine}): {verifyRes.ok ? "TÜM KONTROLLER PASS" : "HATA / UYARI"}
                </div>
                {(verifyRes.checks || []).map((c, idx) => (
                  <div key={idx} className="mono" style={{ fontSize: 10, color: c.ok ? "#94a3b8" : "#fda4af", marginTop: 3 }}>
                    • {c.tool}: {c.ok ? "OK" : "FAIL"} {c.note || ""}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div style={{ minWidth: 0, maxWidth: "100%", display: "flex", flexDirection: "column", gap: 8, padding: 11, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.72)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
              <span className="hud-title"><FileCode2 size={13} /> PROJE DOSYA HARİTASI &amp; KONTROL</span>
              <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                <input
                  ref={wsUploadRef}
                  type="file"
                  multiple
                  accept={UNIVERSAL_FILE_ACCEPT}
                  style={{ display: "none" }}
                  onChange={async (e) => {
                    const list = Array.from(e.target.files || []);
                    e.target.value = "";
                    if (!list.length) return;
                    setBusy(true);
                    try {
                      let total = 0;
                      for (const f of list) {
                        const r = await uploadFileToWorkspace(f, { extractZip: true });
                        total += r.saved_count || 1;
                      }
                      setMsg(`${total} dosya PC Workspace'e yüklendi!`);
                      loadWorkspaceStatus();
                    } catch (err) {
                      setMsg(`Yükleme hatası: ${err?.message || err}`);
                    } finally {
                      setBusy(false);
                    }
                  }}
                />
                <button type="button" className="hud-btn active" style={{ padding: "3px 7px", fontSize: 10 }} onClick={() => wsUploadRef.current?.click()}>
                  + Dosya/ZIP Yükle
                </button>
                <button
                  type="button"
                  className="hud-btn emerald"
                  style={{ padding: "3px 7px", fontSize: 10 }}
                  onClick={async () => {
                    try {
                      const r = await apiFetch("/api/memory/index-workspace", { method: "POST" });
                      setMsg(`FTS5 İndekslendi: ${r.indexed_files || 0} kod dosyası`);
                    } catch (err) {
                      setMsg(String(err?.message || err));
                    }
                  }}
                >
                  FTS5 İndeksle
                </button>
                <a className="hud-btn emerald" style={{ padding: "3px 7px", fontSize: 10, textDecoration: "none" }} href={`${getApiUrl("/api/workspace/download")}?token=${encodeURIComponent(getStoredToken() || "")}`}>
                  ZIP İndir
                </a>
                <button type="button" className="hud-btn" style={{ padding: "3px 7px", fontSize: 10 }} onClick={loadWorkspaceStatus}>
                  <RefreshCw size={10} />
                </button>
              </div>
            </div>
            <div className="scroll-thin" style={{ maxHeight: 165, overflowY: "auto", display: "flex", flexDirection: "column", gap: 4 }}>
              {wsFiles.length === 0 ? (
                <div style={{ fontSize: 11, color: "#64748b" }}>Bağlı klasör yok — yukarıdan &quot;+ Dosya/ZIP Yükle&quot; ile doğrudan oluşturabilirsin.</div>
              ) : (
                wsFiles.slice(0, 60).map((f) => (
                  <div key={f.path} style={{ display: "flex", gap: 4, alignItems: "center" }}>
                    <button
                      type="button"
                      onClick={() => f.kind === "code" && handleInspectFile(f.path)}
                      className="hud-btn"
                      style={{ flex: 1, minWidth: 0, justifyContent: "space-between", padding: "4px 8px", fontSize: 10.5, textAlign: "left" }}
                    >
                      <span className="mono" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{f.path}</span>
                      <span className="mono" style={{ color: "#94a3b8", flexShrink: 0 }}>{f.lines ? `${f.lines}L` : f.ext}</span>
                    </button>
                    <button
                      type="button"
                      className="hud-btn"
                      style={{ padding: "4px 6px", fontSize: 9.5, flexShrink: 0 }}
                      title="Syntax + Gizli Anahtar Kontrolü"
                      onClick={async () => {
                        try {
                          const a = await auditWorkspaceFileApi(f.path);
                          setFileAudit(a);
                        } catch (err) {
                          setFileAudit({ ok: false, path: f.path, syntax_msg: String(err?.message || err), secrets_found: [] });
                        }
                      }}
                    >
                      <ShieldCheck size={11} />
                    </button>
                  </div>
                ))
              )}
            </div>
            {fileAudit && (
              <div style={{ padding: 7, borderRadius: 6, border: `1px solid ${fileAudit.ok ? "rgba(74,222,128,0.45)" : "rgba(251,113,133,0.5)"}`, background: "rgba(2,8,18,0.85)", fontSize: 10 }}>
                <div className="mono" style={{ color: fileAudit.ok ? "#4ade80" : "#fb7185", fontWeight: 700 }}>
                  Dosya Kontrol ({fileAudit.path}): {fileAudit.ok ? "TEMİZ PASS" : "UYARI / HATA"}
                </div>
                <div className="mono" style={{ color: "#cbd5e1", marginTop: 2 }}>{fileAudit.syntax_msg}</div>
                {fileAudit.secrets_found?.length > 0 && (
                  <div className="mono" style={{ color: "#fb7185", marginTop: 2 }}>Gizli Anahtar Bulundu: {fileAudit.secrets_found.join(", ")}</div>
                )}
              </div>
            )}
            {(activeTask?.diffs || []).length > 0 && (
              <pre className="mono scroll-thin" style={{ maxHeight: 160, overflow: "auto", margin: 0, padding: 8, borderRadius: 6, background: "#020617", border: "1px solid rgba(56,189,248,0.3)", fontSize: 10, color: "#86efac", whiteSpace: "pre-wrap" }}>
                {activeTask.diffs.map((d) => d.diff).join("\n")}
              </pre>
            )}
            {selectedFile && (
              <pre className="mono scroll-thin" style={{ maxHeight: 190, overflow: "auto", margin: 0, padding: 8, borderRadius: 6, background: "#020617", border: "1px solid var(--border-hud)", fontSize: 10, color: "#cbd5e1", whiteSpace: "pre-wrap" }}>
                {selectedFile.content}
              </pre>
            )}
            <div style={{ display: "flex", gap: 5, marginTop: 4 }}>
              <input
                className="hud-input"
                style={{ flex: 1, minWidth: 0, padding: "5px 8px", fontSize: 10.5 }}
                placeholder="Semantik FTS5 kod/hafıza ara veya ReAct hedefi yaz..."
                value={semQuery}
                onChange={(e) => setSemQuery(e.target.value)}
              />
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "5px 7px", fontSize: 10, flexShrink: 0 }}
                onClick={async () => {
                  if (!semQuery.trim()) return;
                  try {
                    const r = await apiFetch(`/api/memory/semantic-search?q=${encodeURIComponent(semQuery.trim())}&limit=5`);
                    setSemHits(r);
                  } catch (err) {
                    setMsg(String(err?.message || err));
                  }
                }}
              >
                Ara
              </button>
              <button
                type="button"
                className="hud-btn active"
                style={{ padding: "5px 7px", fontSize: 10, flexShrink: 0 }}
                disabled={reactBusy}
                onClick={async () => {
                  const g = (semQuery || taskGoal).trim();
                  if (!g) return;
                  setReactBusy(true);
                  setReactRes(null);
                  try {
                    const r = await apiFetch("/api/agent/run", {
                      method: "POST",
                      body: JSON.stringify({ goal: g, max_steps: 4, dual_critique: true }),
                    });
                    setReactRes(r);
                  } catch (err) {
                    setReactRes({ ok: false, reply: String(err?.message || err) });
                  } finally {
                    setReactBusy(false);
                  }
                }}
              >
                {reactBusy ? "..." : "ReAct"}
              </button>
            </div>
            {semHits && (
              <div className="mono scroll-thin" style={{ maxHeight: 110, overflowY: "auto", padding: 6, borderRadius: 6, background: "rgba(2,8,18,0.85)", border: "1px solid var(--border-hud)", fontSize: 9.5, color: "#cbd5e1" }}>
                {(semHits.code || []).map((c, i) => <div key={`c${i}`} style={{ color: "#7dd3fc" }}>• {c.path}: {c.snip}</div>)}
                {(semHits.memories || []).map((m, i) => <div key={`m${i}`} style={{ color: "#86efac" }}>• [{m.kind}] {m.snip}</div>)}
                {!(semHits.code?.length || semHits.memories?.length) && <div>Eşleşme bulunamadı (önce FTS5 İndeksle).</div>}
              </div>
            )}
            {reactRes && (
              <pre className="mono scroll-thin" style={{ maxHeight: 150, overflow: "auto", margin: 0, padding: 7, borderRadius: 6, background: "#020617", border: "1px solid rgba(56,189,248,0.35)", fontSize: 10, color: "#e2e8f0", whiteSpace: "pre-wrap" }}>
                {`[ReAct • ${reactRes.steps?.length || 0} adım • Critic: ${reactRes.critique?.critiqued ? "ON" : "OFF"}]\n${reactRes.reply || ""}`}
              </pre>
            )}
          </div>
        </div>
      )}

      {subMode === "codex" && (
        <div className="scroll-thin" style={{ flex: 1, minHeight: 0, minWidth: 0, width: "100%", overflowY: "auto", overflowX: "hidden", display: "grid", gridTemplateColumns: isMobileLayout ? "minmax(0, 1fr)" : "minmax(0, 1fr) minmax(0, 1fr)", gap: 12 }}>
          <div style={{ minWidth: 0, maxWidth: "100%", display: "flex", flexDirection: "column", gap: 8, padding: 11, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.72)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
              <span className="hud-title"><Terminal size={13} /> VECTOR-APEX CODEX OPERATÖRÜ</span>
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "3px 7px", fontSize: 10 }}
                onClick={async () => {
                  try {
                    const rm = await apiFetch("/api/codex/repo-map");
                    setRepoMapText(rm.map_text || "Boş proje");
                  } catch (err) {
                    setRepoMapText(String(err?.message || err));
                  }
                }}
              >
                AST Repo Map
              </button>
            </div>
            <div style={{ fontSize: 11, color: "#94a3b8", lineHeight: 1.45 }}>
              Antigravity / Codex sınıfı otonom döngü: AST Repo Map → Dosya Oluştur/Düzenle (`write_file`/`edit_file`) → Komut &amp; Test Koş → Hata Varsa Düzelt + Auto-DPO.
            </div>
            <textarea className="hud-input" rows={4} value={codexGoal} onChange={(e) => setCodexGoal(e.target.value)} style={{ width: "100%", padding: 8, fontSize: 11.5 }} />
            <div style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
              <select className="hud-input" value={codexTurns} onChange={(e) => setCodexTurns(Number(e.target.value))} style={{ width: "auto", padding: "5px 8px", fontSize: 10.5 }}>
                <option value={4}>4 Tur</option>
                <option value={6}>6 Tur (Önerilen)</option>
                <option value={10}>10 Tur (Derin)</option>
              </select>
              <button
                type="button"
                className={`hud-btn ${codexJob?.status === "running" ? "danger" : "active"}`}
                style={{ flex: 1, padding: "7px 10px", fontSize: 11.5 }}
                onClick={async () => {
                  if (codexJob?.status === "running") {
                    await apiFetch(`/api/codex/cancel/${codexJob.job_id}`, { method: "POST" }).catch(() => {});
                    return;
                  }
                  if (!codexGoal.trim()) return;
                  try {
                    const r = await apiFetch("/api/codex/start", {
                      method: "POST",
                      body: JSON.stringify({ goal: codexGoal.trim(), max_turns: codexTurns, allow_commands: true, dual_critique: true }),
                    });
                    setCodexJob(r);
                  } catch (err) {
                    setMsg(String(err?.message || err));
                  }
                }}
              >
                {codexJob?.status === "running" ? <><Square size={11} /> Durdur</> : <><Zap size={12} /> Codex Başlat</>}
              </button>
              <button
                type="button"
                className="hud-btn emerald"
                style={{ padding: "7px 9px", fontSize: 10.5 }}
                onClick={async () => {
                  if (!codexGoal.trim()) return;
                  try {
                    const r = await apiFetch("/api/swarm/start", {
                      method: "POST",
                      body: JSON.stringify({ goal: codexGoal.trim() }),
                    });
                    setSwarmJob(r);
                  } catch (err) {
                    setDevopsOut(String(err?.message || err));
                  }
                }}
              >
                Swarm 3x
              </button>
            </div>
            <details className="apex-drawer">
              <summary>Gelişmiş Mühendislik Araçları (LSP · Git · Call-Graph · Watch · Damıtma) ▾</summary>
              <div style={{ display: "flex", gap: 5, flexWrap: "wrap" }}>
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "4px 7px", fontSize: 10 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch("/api/devops/lsp");
                    setDevopsOut(`LSP (${(r.tools_run || []).join(", ")}): ${r.ok ? "PASS" : `${r.error_count} HATA`}\n` + (r.diagnostics || []).map((d) => `• [${d.tool}] ${d.file}: ${d.message}`).join("\n"));
                  } catch (err) {
                    setDevopsOut(String(err?.message || err));
                  }
                }}
              >
                LSP Kontrol
              </button>
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "4px 7px", fontSize: 10 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch("/api/devops/git-status");
                    setDevopsOut(r.is_git ? `Git Branch: ${r.branch} | Dirty: ${r.dirty}\n${(r.changes || []).join("\n") || "Temiz"}` : r.error);
                  } catch (err) {
                    setDevopsOut(String(err?.message || err));
                  }
                }}
              >
                Git Durum
              </button>
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "4px 7px", fontSize: 10 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch("/api/dpo/export-colab", { method: "POST", body: JSON.stringify({}) });
                    setDevopsOut(`Auto-DPO Colab Paketi Hazır: ${r.exported_pairs || 0} çift\nDataset: ${r.dataset_path}\nScript: ${r.trainer_script}`);
                  } catch (err) {
                    setDevopsOut(String(err?.message || err));
                  }
                }}
              >
                Auto-DPO → Colab
              </button>
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "4px 7px", fontSize: 10 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch("/api/callgraph/analyze");
                    setDevopsOut(`Call-Graph: ${r.file_count} dosya, ${r.edge_count} çağrı bağı\nHublar: ${(r.god_nodes || []).slice(0, 5).map((g) => `${g.file}(${g.inbound_calls})`).join(", ")}`);
                  } catch (err) {
                    setDevopsOut(String(err?.message || err));
                  }
                }}
              >
                Call-Graph
              </button>
              <button
                type="button"
                className={`hud-btn ${watchRunning ? "danger" : "emerald"}`}
                style={{ padding: "4px 7px", fontSize: 10 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch(watchRunning ? "/api/watch/stop" : "/api/watch/start", { method: "POST" });
                    setWatchRunning(Boolean(r.running));
                    setDevopsOut(`Auto-Heal Watch: ${r.running ? `AKTİF (${r.workspace})` : "DURDURULDU"}`);
                  } catch (err) {
                    setDevopsOut(String(err?.message || err));
                  }
                }}
              >
                {watchRunning ? "Watch Durdur" : "Watch Kalkanı"}
              </button>
              <button
                type="button"
                className="hud-btn active"
                style={{ padding: "4px 7px", fontSize: 10 }}
                onClick={async () => {
                  if (!codexGoal.trim()) return;
                  setDevopsOut("3-Öğretmen Damıtma çalışıyor...");
                  try {
                    const r = await apiFetch("/api/distill/multi-teacher", { method: "POST", body: JSON.stringify({ prompt: codexGoal.trim() }) });
                    setDevopsOut(`3-Öğretmen Kazanan: ${r.winner?.engine || "?"} (skor ${r.winner?.score}, DPO:${r.dpo_saved ? "EVET" : "HAYIR"})\n` + (r.candidates || []).map((c) => `• ${c.model_id}: ${c.verified ? "PASS" : "FAIL"} (${c.score})`).join("\n"));
                  } catch (err) {
                    setDevopsOut(String(err?.message || err));
                  }
                }}
              >
                3x Damıt
              </button>
              </div>
            </details>
            {devopsOut && (
              <pre className="mono scroll-thin" style={{ maxHeight: 110, overflow: "auto", margin: 0, padding: 6, borderRadius: 6, background: "#020617", border: "1px solid var(--border-hud)", fontSize: 9.5, color: "#7dd3fc", whiteSpace: "pre-wrap" }}>
                {devopsOut}
              </pre>
            )}
            {swarmJob && (
              <div style={{ padding: 7, borderRadius: 6, background: "rgba(2,8,18,0.85)", border: "1px solid rgba(52,211,153,0.4)" }}>
                <div className="mono" style={{ fontSize: 10, color: "#4ade80" }}>
                  SWARM 3x: {swarmJob.status} ({swarmJob.phase}) • {(swarmJob.workers || []).length}/3 uzman
                </div>
                {swarmJob.synthesis && (
                  <pre className="mono scroll-thin" style={{ maxHeight: 140, overflow: "auto", margin: "5px 0 0", fontSize: 9.5, color: "#e2e8f0", whiteSpace: "pre-wrap" }}>
                    {swarmJob.synthesis}
                  </pre>
                )}
              </div>
            )}
            {codexJob && (
              <div style={{ padding: 8, borderRadius: 6, background: "rgba(0,0,0,0.45)", border: "1px solid var(--border-hud)", display: "flex", flexDirection: "column", gap: 5 }}>
                <div className="mono" style={{ display: "flex", justifyContent: "space-between", fontSize: 10.5, color: "var(--cyan)" }}>
                  <span>{codexJob.status} ({codexJob.phase})</span>
                  <span>Tur {codexJob.turn}/{codexJob.max_turns}</span>
                </div>
                <div className="mono scroll-thin" style={{ maxHeight: 140, overflowY: "auto", fontSize: 10, color: "#cbd5e1", lineHeight: 1.45 }}>
                  {(codexJob.logs || []).map((l, i) => <div key={i}>{l}</div>)}
                </div>
                {codexJob.reply && (
                  <pre className="mono scroll-thin" style={{ maxHeight: 160, overflow: "auto", margin: 0, padding: 7, borderRadius: 6, background: "#020617", border: "1px solid rgba(74,222,128,0.35)", fontSize: 10, color: "#e2e8f0", whiteSpace: "pre-wrap" }}>
                    {codexJob.reply}
                  </pre>
                )}
              </div>
            )}
          </div>
          <div style={{ minWidth: 0, maxWidth: "100%", display: "flex", flexDirection: "column", gap: 8, padding: 11, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.72)" }}>
            <div className="hud-title"><FileCode2 size={13} /> CANLI DİFF &amp; AST REPO HARİTASI</div>
            {(codexJob?.diffs || []).length > 0 ? (
              <pre className="mono scroll-thin" style={{ maxHeight: 280, overflow: "auto", margin: 0, padding: 8, borderRadius: 6, background: "#020617", border: "1px solid rgba(56,189,248,0.3)", fontSize: 10, color: "#86efac", whiteSpace: "pre-wrap" }}>
                {codexJob.diffs.map((d) => d.diff).join("\n")}
              </pre>
            ) : repoMapText ? (
              <pre className="mono scroll-thin" style={{ maxHeight: 280, overflow: "auto", margin: 0, padding: 8, borderRadius: 6, background: "#020617", border: "1px solid var(--border-hud)", fontSize: 10, color: "#bae6fd", whiteSpace: "pre-wrap" }}>
                {repoMapText}
              </pre>
            ) : (
              <div style={{ fontSize: 11, color: "#64748b", padding: 8 }}>
                Codex çalıştığında oluşturulan/düzenlenen tüm dosyaların canlı satır diff&apos;i burada görünür. Terminalde kullanmak için proje klasöründe <code className="mono">apex &quot;görev&quot;</code> çalıştırabilirsin.
              </div>
            )}
          </div>
        </div>
      )}

      {subMode === "skills_web" && (
        <div className="scroll-thin" style={{ flex: 1, minHeight: 0, minWidth: 0, width: "100%", overflowY: "auto", overflowX: "hidden", display: "grid", gridTemplateColumns: isMobileLayout ? "minmax(0, 1fr)" : "minmax(0, 1fr) minmax(0, 1fr)", gap: 12 }}>
          <div style={{ minWidth: 0, maxWidth: "100%", display: "flex", flexDirection: "column", gap: 8, padding: 11, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.72)" }}>
            <div className="hud-title"><Globe size={13} /> CANLI İNTERNET ARAŞTIRMA MOTORU</div>
            <div style={{ display: "flex", gap: 5, flexWrap: "wrap" }}>
              <select className="hud-input" value={webKind} onChange={(e) => setWebKind(e.target.value)} style={{ width: "auto", padding: "5px 7px", fontSize: 10.5 }}>
                <option value="web">Web Ara</option>
                <option value="github">GitHub</option>
                <option value="huggingface">HuggingFace</option>
                <option value="pypi">PyPI Paket</option>
                <option value="npm">npm Paket</option>
                <option value="stackoverflow">StackOverflow</option>
              </select>
              <input
                type="text"
                className="hud-input"
                placeholder="Sorgu veya paket adı..."
                value={webQuery}
                onChange={(e) => setWebQuery(e.target.value)}
                style={{ flex: 1, minWidth: 0, padding: "5px 8px", fontSize: 11 }}
              />
              <button
                type="button"
                className="hud-btn active"
                style={{ padding: "5px 10px", fontSize: 10.5, flexShrink: 0 }}
                onClick={async () => {
                  const q = webQuery.trim();
                  if (!q) return;
                  setBusy(true);
                  try {
                    const url =
                      webKind === "github"
                        ? `/api/web/github?q=${encodeURIComponent(q)}`
                        : webKind === "huggingface"
                        ? `/api/web/huggingface?q=${encodeURIComponent(q)}`
                        : webKind === "pypi" || webKind === "npm"
                        ? `/api/web/package?ecosystem=${webKind}&name=${encodeURIComponent(q)}`
                        : webKind === "stackoverflow"
                        ? `/api/web/stackoverflow?q=${encodeURIComponent(q)}`
                        : `/api/web/search?q=${encodeURIComponent(q)}`;
                    setWebRes(await apiFetch(url));
                  } catch (err) {
                    setWebRes({ ok: false, error: String(err?.message || err) });
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                Ara
              </button>
            </div>
            {webRes && (
              <pre className="mono scroll-thin" style={{ maxHeight: 210, overflow: "auto", margin: 0, padding: 7, borderRadius: 6, background: "#020617", border: "1px solid var(--border-hud)", fontSize: 9.5, color: "#bae6fd", whiteSpace: "pre-wrap" }}>
                {JSON.stringify(webRes, null, 2)}
              </pre>
            )}
            <div className="hud-title" style={{ marginTop: 4 }}><Cpu size={13} /> MCP SUNUCU KÖPRÜSÜ</div>
            <div style={{ display: "flex", gap: 5, flexWrap: "wrap" }}>
              <input className="hud-input" placeholder="Ad (ör: blender)" value={mcpName} onChange={(e) => setMcpName(e.target.value)} style={{ width: 95, padding: "4px 6px", fontSize: 10.5 }} />
              <select className="hud-input" value={mcpTransport} onChange={(e) => setMcpTransport(e.target.value)} style={{ width: "auto", padding: "4px 6px", fontSize: 10.5 }}>
                <option value="http">HTTP</option>
                <option value="stdio">STDIO</option>
              </select>
              <input className="hud-input" placeholder="URL veya komut" value={mcpTarget} onChange={(e) => setMcpTarget(e.target.value)} style={{ flex: 1, minWidth: 0, padding: "4px 6px", fontSize: 10.5 }} />
              <button
                type="button"
                className="hud-btn emerald"
                style={{ padding: "4px 8px", fontSize: 10 }}
                onClick={async () => {
                  if (!mcpName.trim() || !mcpTarget.trim()) return;
                  await apiFetch("/api/mcp/register", {
                    method: "POST",
                    body: JSON.stringify({ name: mcpName.trim(), transport: mcpTransport, target: mcpTarget.trim() }),
                  });
                  setMcpName("");
                  setMcpTarget("");
                  loadStudioProjectsAndVault();
                }}
              >
                Bağla
              </button>
            </div>
            <div className="mono" style={{ fontSize: 10, color: "#94a3b8" }}>
              Kayıtlı MCP: {Object.keys(mcpServers || {}).length ? Object.keys(mcpServers).join(", ") : "Henüz yok"}
            </div>
          </div>

          <div style={{ minWidth: 0, maxWidth: "100%", display: "flex", flexDirection: "column", gap: 8, padding: 11, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.72)" }}>
            <div className="hud-title"><Sparkles size={13} /> AKTİF SKİLLER ({skillsList.length}) &amp; İNTERNETTEN SKİLL YÜKLE</div>
            <div style={{ display: "flex", gap: 5, flexWrap: "wrap" }}>
              <input className="hud-input" placeholder="Skill adı" value={skillName} onChange={(e) => setSkillName(e.target.value)} style={{ width: 105, padding: "4px 6px", fontSize: 10.5 }} />
              <input className="hud-input" placeholder="https://raw.githubusercontent.com/.../SKILL.md" value={skillUrl} onChange={(e) => setSkillUrl(e.target.value)} style={{ flex: 1, minWidth: 0, padding: "4px 6px", fontSize: 10.5 }} />
              <button
                type="button"
                className="hud-btn active"
                style={{ padding: "4px 9px", fontSize: 10 }}
                onClick={async () => {
                  if (!skillName.trim() || !skillUrl.trim()) return;
                  const r = await apiFetch("/api/skills/install-url", {
                    method: "POST",
                    body: JSON.stringify({ name: skillName.trim(), url: skillUrl.trim() }),
                  });
                  setMsg(r.ok ? `Skill kuruldu: ${r.id}` : r.error);
                  setSkillName("");
                  setSkillUrl("");
                  loadStudioProjectsAndVault();
                }}
              >
                Kur
              </button>
            </div>
            <div className="scroll-thin" style={{ maxHeight: 280, overflowY: "auto", display: "flex", flexDirection: "column", gap: 5 }}>
              {skillsList.map((sk) => (
                <div key={sk.id} style={{ padding: 7, borderRadius: 6, background: "rgba(2,8,18,0.82)", border: "1px solid var(--border-hud)" }}>
                  <div className="mono" style={{ display: "flex", justifyContent: "space-between", fontSize: 10.5, color: "#38bdf8" }}>
                    <span>{sk.name}</span>
                    <span style={{ color: "#64748b" }}>{sk.source}</span>
                  </div>
                  <div style={{ fontSize: 10, color: "#cbd5e1", marginTop: 2 }}>{sk.summary}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {subMode === "voxagame" && (
        <div className="scroll-thin" style={{ flex: 1, minHeight: 0, minWidth: 0, width: "100%", overflowY: "auto", overflowX: "hidden", display: "grid", gridTemplateColumns: isMobileLayout ? "minmax(0, 1fr)" : "minmax(0, 1fr) minmax(0, 1fr)", gap: 12 }}>
          <div style={{ minWidth: 0, maxWidth: "100%", display: "flex", flexDirection: "column", gap: 8, padding: 11, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.72)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
              <span className="hud-title"><Play size={13} /> VOXAGAME ↔ VECTOR-APEX STÜDYO KÖPRÜSÜ</span>
              <span className="mono" style={{ fontSize: 10, color: voxaStatus?.built ? "#4ade80" : "#fbbf24" }}>
                {voxaStatus?.built ? "HAZIR · DERLENDİ" : voxaStatus?.installed ? "KURULU" : "BEKLİYOR"}
              </span>
            </div>
            <div style={{ fontSize: 11, color: "#94a3b8", lineHeight: 1.45 }}>
              Three.js 3D · Phaser 2D · Godot 4 canlı 60fps stüdyo + bizim 0 TL sansürsüz AI (`/v1/chat/completions`) ve 16 araçlı MCP kontrolü.
            </div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              <button
                type="button"
                className={`hud-btn ${voxaStatus?.running ? "danger" : "active"}`}
                style={{ flex: 1, padding: "7px 10px", fontSize: 11 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch(voxaStatus?.running ? "/api/voxagame/stop" : "/api/voxagame/launch", { method: "POST" });
                    setVoxaOut(JSON.stringify(r, null, 2));
                    loadStudioProjectsAndVault();
                  } catch (err) {
                    setVoxaOut(String(err?.message || err));
                  }
                }}
              >
                {voxaStatus?.running ? "VoxaGame Durdur" : "VoxaGame Stüdyoyu Aç"}
              </button>
              <button
                type="button"
                className="hud-btn emerald"
                style={{ padding: "7px 10px", fontSize: 11 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch("/api/voxagame/register-mcp", { method: "POST", body: JSON.stringify({}) });
                    setVoxaOut(`MCP Bağlandı (${r.mcp_tools_count || 0} araç): ${(r.mcp_tools || []).join(", ")}`);
                    loadStudioProjectsAndVault();
                  } catch (err) {
                    setVoxaOut(String(err?.message || err));
                  }
                }}
              >
                16-Tool MCP Bağla
              </button>
              <button
                type="button"
                className={`hud-btn ${voiceListening ? "danger" : "active"}`}
                style={{ padding: "7px 10px", fontSize: 11 }}
                onClick={() => {
                  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
                  if (!SR) {
                    setVoxaOut("Tarayıcı SpeechRecognition desteklemiyor (Chrome/Edge kullan).");
                    return;
                  }
                  const rec = new SR();
                  rec.lang = "tr-TR";
                  rec.interimResults = false;
                  setVoiceListening(true);
                  rec.onresult = async (ev) => {
                    const txt = ev.results?.[0]?.[0]?.transcript || "";
                    setVoiceListening(false);
                    try {
                      const r = await apiFetch("/api/voice-cmd/execute", { method: "POST", body: JSON.stringify({ transcript: txt, run_codex: true }) });
                      setVoxaOut(`Sesli Komut: "${txt}"\nYamalar: ${JSON.stringify(r.matched_patches)}\nCodex Job: ${r.codex_job_id || "-"}`);
                    } catch (err) {
                      setVoxaOut(String(err?.message || err));
                    }
                  };
                  rec.onerror = () => setVoiceListening(false);
                  rec.onend = () => setVoiceListening(false);
                  rec.start();
                }}
              >
                {voiceListening ? "Dinliyor..." : "Sesli Komut"}
              </button>
            </div>
            <details className="apex-drawer">
              <summary>Stüdyo Araçları (GLB · Shader · SFX · HUD · Splat · Multiplayer · Export) ▾</summary>
              <div style={{ display: "flex", gap: 5, flexWrap: "wrap" }}>
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "5px 8px", fontSize: 10 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch("/api/voxagame/sync-glb", { method: "POST", body: JSON.stringify({}) });
                    setVoxaOut(`0 TL GLB/PBR Aktarıldı: ${r.synced_count} dosya → ${r.dest_dir}`);
                  } catch (err) {
                    setVoxaOut(String(err?.message || err));
                  }
                }}
              >
                0 TL GLB &amp; PBR Aktar
              </button>
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "5px 8px", fontSize: 10 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch("/api/voxagame/inject-feel", { method: "POST", body: JSON.stringify({}) });
                    setVoxaOut(`Photoreal Feel & Shader Enjekte Edildi: ${r.path}`);
                  } catch (err) {
                    setVoxaOut(String(err?.message || err));
                  }
                }}
              >
                Photoreal Feel Enjekte Et
              </button>
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "5px 8px", fontSize: 10 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch("/api/voxagame/harvest-dpo", { method: "POST", body: JSON.stringify({}) });
                    setVoxaOut(`Playtest → Auto-DPO Hasadı: ${r.harvested_pairs} çift yakalandı`);
                  } catch (err) {
                    setVoxaOut(String(err?.message || err));
                  }
                }}
              >
                Playtest → DPO Hasat
              </button>
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "5px 8px", fontSize: 10 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch("/api/media/sfx", { method: "POST", body: JSON.stringify({ kind: "synth_bgm", duration_sec: 2.5 }) });
                    setVoxaOut(`0 TL Synth BGM/SFX Üretildi: ${r.path} (${r.bytes}B)`);
                  } catch (err) {
                    setVoxaOut(String(err?.message || err));
                  }
                }}
              >
                0 TL SFX/BGM
              </button>
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "5px 8px", fontSize: 10 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch("/api/media/hud-skin", { method: "POST", body: JSON.stringify({ theme: "cyber" }) });
                    setVoxaOut(`9-Slice HUD Üretildi: ${r.path}`);
                  } catch (err) {
                    setVoxaOut(String(err?.message || err));
                  }
                }}
              >
                9-Slice HUD
              </button>
              <button
                type="button"
                className="hud-btn emerald"
                style={{ padding: "5px 8px", fontSize: 10 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch("/api/export/bundle", { method: "POST", body: JSON.stringify({ mode: "itch_zip" }) });
                    setVoxaOut(`itch.io / HTML5 ZIP Hazır: ${r.zip_path} (${r.files} dosya)`);
                  } catch (err) {
                    setVoxaOut(String(err?.message || err));
                  }
                }}
              >
                itch.io ZIP
              </button>
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "5px 8px", fontSize: 10 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch("/api/ecosystem/inject-splat-tps", { method: "POST", body: JSON.stringify({}) });
                    setVoxaOut(`3D World Splat + TPS Enjekte Edildi: ${r.path}`);
                  } catch (err) {
                    setVoxaOut(String(err?.message || err));
                  }
                }}
              >
                3D Splat + TPS
              </button>
              <button
                type="button"
                className="hud-btn"
                style={{ padding: "5px 8px", fontSize: 10 }}
                onClick={async () => {
                  try {
                    const r = await apiFetch("/api/ecosystem/inject-multiplayer", { method: "POST", body: JSON.stringify({}) });
                    setVoxaOut(`Multiplayer Kit Eklendi:\nClient: ${r.client_path}\nServer: ${r.server_path}\nKomut: ${r.run_cmd}`);
                  } catch (err) {
                    setVoxaOut(String(err?.message || err));
                  }
                }}
              >
                Multiplayer Kit
              </button>
              </div>
            </details>
            <details className="apex-drawer">
              <summary>CC0 3D Model İndirici · API Sağlık · Telegram · Video Kayıt ▾</summary>
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                <div style={{ display: "flex", gap: 4 }}>
                  <input className="hud-input" placeholder="CC0 3D ara (ör: car, tree, chair)" value={cc0Query} onChange={(e) => setCc0Query(e.target.value)} style={{ flex: 1, minWidth: 0, padding: "4px 7px", fontSize: 10.5 }} />
                  <button
                    type="button"
                    className="hud-btn active"
                    style={{ padding: "4px 8px", fontSize: 10 }}
                    onClick={async () => {
                      const r = await apiFetch(`/api/pro/cc0-search?q=${encodeURIComponent(cc0Query.trim())}&limit=6`);
                      setCc0Hits(r.models || []);
                      setVoxaOut(`PolyHaven CC0 3D: ${r.count || 0} model bulundu`);
                    }}
                  >
                    3D Ara
                  </button>
                  <button
                    type="button"
                    className="hud-btn"
                    style={{ padding: "4px 8px", fontSize: 10 }}
                    onClick={async () => {
                      const r = await apiFetch("/api/pro/api-health");
                      setApiHealth(r.checks || []);
                      setVoxaOut((r.checks || []).map((c) => `• ${c.name}: ${c.ok ? "OK" : "OFF"} (${c.ms}ms)`).join("\n"));
                    }}
                  >
                    API Sağlık
                  </button>
                </div>
                {cc0Hits.length > 0 && (
                  <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                    {cc0Hits.map((m) => (
                      <button
                        key={m.id}
                        type="button"
                        className="hud-btn emerald"
                        style={{ padding: "3px 7px", fontSize: 9.5 }}
                        onClick={async () => {
                          setVoxaOut(`İndiriliyor: ${m.name}...`);
                          const r = await apiFetch("/api/pro/cc0-download", { method: "POST", body: JSON.stringify({ asset_id: m.id }) });
                          setVoxaOut(r.ok ? `CC0 3D İndirildi: ${r.entry_gltf} (${r.files?.length || 0} dosya)` : r.error);
                        }}
                      >
                        ⬇ {m.name}
                      </button>
                    ))}
                  </div>
                )}
                <div style={{ display: "flex", gap: 4 }}>
                  <input className="hud-input" type="password" placeholder="Telegram Bot Token (BotFather)" value={tgToken} onChange={(e) => setTgToken(e.target.value)} style={{ flex: 1, minWidth: 0, padding: "4px 7px", fontSize: 10 }} />
                  <button
                    type="button"
                    className="hud-btn"
                    style={{ padding: "4px 8px", fontSize: 10 }}
                    onClick={async () => {
                      const r = await apiFetch("/api/pro/telegram/start", { method: "POST", body: JSON.stringify({ bot_token: tgToken.trim() }) });
                      setVoxaOut(r.ok ? `Telegram Bot Aktif: @${r.bot_username}` : r.error);
                    }}
                  >
                    Telegram Bağla
                  </button>
                </div>
              </div>
            </details>
            {voxaOut && (
              <pre className="mono scroll-thin" style={{ maxHeight: 130, overflow: "auto", margin: 0, padding: 7, borderRadius: 6, background: "#020617", border: "1px solid var(--border-hud)", fontSize: 9.5, color: "#86efac", whiteSpace: "pre-wrap" }}>
                {voxaOut}
              </pre>
            )}
          </div>

          <div style={{ minWidth: 0, maxWidth: "100%", display: "flex", flexDirection: "column", gap: 8, padding: 11, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.72)" }}>
            <div className="hud-title"><Cpu size={13} /> 0 TL BYOK OPENAI GATEWAY &amp; ŞABLONLAR</div>
            <div className="mono" style={{ padding: 8, borderRadius: 6, background: "#020617", border: "1px solid rgba(56,189,248,0.35)", fontSize: 10, color: "#bae6fd", lineHeight: 1.55 }}>
              <div>Base URL: {voxaStatus?.byok?.base_url || "http://127.0.0.1:8765/v1"}</div>
              <div>Model ID: {voxaStatus?.byok?.default_model || "vector-apex-code"} (veya vector-apex-colab)</div>
              <div>API Key: {voxaStatus?.byok?.api_key || "vector-apex-local-0tl"}</div>
              <div>Telefon LAN: {voxaStatus?.phone_hub_url || "http://127.0.0.1:8765"}</div>
              <div>MCP Durum: {voxaStatus?.mcp_registered ? "BAĞLI (voxagame)" : "Kayıtlı değil"}</div>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 5 }}>
              {(voxaStatus?.templates || []).map((t) => (
                <div key={t.id} style={{ padding: 6, borderRadius: 6, background: "rgba(2,8,18,0.82)", border: "1px solid var(--border-hud)" }}>
                  <div className="mono" style={{ fontSize: 10, color: "#38bdf8", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{t.name}</div>
                  <div style={{ fontSize: 9.5, color: "#94a3b8" }}>{t.engine} · {t.genre}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {subMode === "studio_team" && (
        <div className="scroll-thin" style={{ flex: 1, minHeight: 0, minWidth: 0, width: "100%", overflowY: "auto", overflowX: "hidden", display: "grid", gridTemplateColumns: isMobileLayout ? "minmax(0, 1fr)" : "minmax(0, 1fr) minmax(0, 1fr)", gap: 12 }}>
          <div style={{ minWidth: 0, maxWidth: "100%", display: "flex", flexDirection: "column", gap: 8, padding: 11, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.72)" }}>
            <div className="hud-title"><Sparkles size={13} /> 0 TL 8-AJANLI MEGA OYUN FABRİKASI</div>
            <div style={{ fontSize: 11, color: "#94a3b8", lineHeight: 1.45 }}>
              WorldDirector → 9 Tür 5-Kanallı PBR → Neural 3D (.glb) → getTerrainHeight + Rüzgar → Foot-IK Karakter → Süspansiyon/Prop → PostFX → Chrome WebGL QA.
            </div>
            <textarea className="hud-input" rows={3} value={stPrompt} onChange={(e) => setStPrompt(e.target.value)} style={{ width: "100%", padding: 8, fontSize: 11.5 }} />
            <label style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: 10.5, color: "#cbd5e1" }}>
              <input type="checkbox" checked={stNeural3D} onChange={(e) => setStNeural3D(e.target.checked)} />
              Prompttan Sıfırdan Paralel Neural 3D (.glb) Üret
            </label>
            <button type="button" className="hud-btn active" style={{ padding: "8px 12px", fontSize: 11.5 }} onClick={handleStartStudioTeam} disabled={stJob?.status === "running"}>
              <Play size={12} /> {stJob?.status === "running" ? "8 Ajan Üretiyor..." : "8-Ajanlı Mega Üretimi Başlat"}
            </button>
            {stJob && (
              <div style={{ padding: 8, borderRadius: 6, background: "rgba(0,0,0,0.45)", border: "1px solid var(--border-hud)", display: "flex", flexDirection: "column", gap: 6 }}>
                <div className="mono" style={{ display: "flex", justifyContent: "space-between", fontSize: 10.5, color: "var(--cyan)", flexWrap: "wrap", gap: 4 }}>
                  <span>Durum: {stJob.status}</span>
                  <span>{stJob.phase}</span>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: isMobileLayout ? "repeat(2, minmax(0, 1fr))" : "repeat(4, minmax(0, 1fr))", gap: 5 }}>
                  {(stJob.agents || []).map((ag) => {
                    const col = ag.status === "done" ? "#4ade80" : (ag.status === "running" ? "#38bdf8" : (ag.status === "error" ? "#fb7185" : "#64748b"));
                    return (
                      <div key={ag.key} style={{ padding: "5px 6px", borderRadius: 5, border: `1px solid ${col}44`, background: "rgba(2,8,18,0.8)", minWidth: 0 }}>
                        <div className="mono" style={{ fontSize: 9.5, fontWeight: 700, color: col, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                          {ag.id}. {ag.name}
                        </div>
                        <div style={{ fontSize: 9, color: "#cbd5e1", marginTop: 2, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }} title={ag.detail}>
                          {ag.detail}
                        </div>
                      </div>
                    );
                  })}
                </div>
                {stJob.plan?.materials?.length > 0 && (
                  <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                    <span className="mono" style={{ fontSize: 9.5, padding: "2px 6px", borderRadius: 4, background: "rgba(56,189,248,0.14)", color: "#7dd3fc" }}>
                      {stJob.plan.genre}
                    </span>
                    {stJob.plan.materials.map((m) => (
                      <span key={m} className="mono" style={{ fontSize: 9.5, padding: "2px 6px", borderRadius: 4, background: "rgba(74,222,128,0.12)", color: "#86efac" }}>
                        {m}
                      </span>
                    ))}
                  </div>
                )}
                <div className="mono scroll-thin" style={{ maxHeight: 100, overflowY: "auto", fontSize: 9.5, color: "#94a3b8", lineHeight: 1.4 }}>
                  {(stJob.logs || []).slice(-14).map((l, idx) => <div key={idx}>{l}</div>)}
                </div>
                {stJob.zip_url && (
                  <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr) minmax(0, 1fr)", gap: 6 }}>
                    <a className="hud-btn emerald" style={{ textDecoration: "none", justifyContent: "center", padding: "5px 6px", fontSize: 10.5 }} href={`${getApiUrl(stJob.zip_url)}?token=${encodeURIComponent(getStoredToken() || "")}`}>
                      <Package size={12} /> ZIP İndir
                    </a>
                    <button type="button" className="hud-btn active" style={{ justifyContent: "center", padding: "5px 6px", fontSize: 10.5 }} onClick={() => handleSyncMegaToWorkspace(stJob.slug)}>
                      <FolderOpen size={12} /> PC&apos;ye Aktar
                    </button>
                  </div>
                )}
                {stSyncMsg && <div className="mono" style={{ fontSize: 10, color: "#4ade80" }}>{stSyncMsg}</div>}
              </div>
            )}
            {stProjects.slice(0, 5).map((p) => {
              const tok = encodeURIComponent(getStoredToken() || "");
              return (
                <div key={p.slug} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, padding: "5px 8px", borderRadius: 5, background: "rgba(255,255,255,0.03)", border: "1px solid var(--border-hud)" }}>
                  <div style={{ minWidth: 0, overflow: "hidden" }}>
                    <div className="mono" style={{ fontSize: 10, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{p.slug}</div>
                    <div className="mono" style={{ fontSize: 9, color: "#64748b", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{p.genre} • {(p.materials || []).slice(0, 3).join(", ")}</div>
                  </div>
                  <div style={{ display: "flex", gap: 4, flexShrink: 0 }}>
                    <button type="button" className="hud-btn active" style={{ padding: "2px 8px", fontSize: 10 }} onClick={() => setStPlayUrl(`${getApiUrl(p.play_url)}?token=${tok}`)}>
                      Oyna
                    </button>
                    <button type="button" className="hud-btn" style={{ padding: "2px 6px", fontSize: 10 }} onClick={() => handleSyncMegaToWorkspace(p.slug)} title="Bağlı PC klasörüne kopyala">
                      PC
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
          <div style={{ minWidth: 0, maxWidth: "100%", display: "flex", flexDirection: "column", minHeight: 280, borderRadius: 8, border: "1px solid var(--border-hud)", overflow: "hidden", background: "#020617" }}>
            <div className="mono" style={{ padding: "6px 10px", fontSize: 10.5, color: "var(--cyan)", background: "rgba(6,15,25,0.9)", borderBottom: "1px solid var(--border-hud)" }}>
              8-AJANLI MEGA OYUN CANLI WEBGL ÇIKTISI
            </div>
            {stPlayUrl ? (
              <iframe title="Mega Crew Live Game" src={stPlayUrl} style={{ flex: 1, width: "100%", border: "none" }} />
            ) : (
              <div style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center", color: "#64748b", fontSize: 11.5, padding: 16, textAlign: "center" }}>
                Soldan 8-Ajanlı Mega Üretimi başlattığında 9 tür PBR materyal, karakter Foot-IK ve çevre/araç ile canlı oyun burada açılır.
              </div>
            )}
          </div>
        </div>
      )}

      {subMode === "vault" && (
        <div className="scroll-thin" style={{ flex: 1, minHeight: 0, minWidth: 0, width: "100%", overflowY: "auto", overflowX: "hidden", display: "flex", flexDirection: "column", gap: 10 }}>
          <div style={{ padding: 11, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.72)", display: "flex", flexDirection: "column", gap: 8 }}>
            <div className="hud-title"><Terminal size={13} /> 0 TL ÖĞRETMEN DAMITMA &amp; DPO FABRİKASI</div>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <button type="button" className="hud-btn active" style={{ padding: "6px 10px", fontSize: 10.5, maxWidth: "100%", whiteSpace: "normal", textAlign: "center" }} disabled={busy} onClick={() => handleDistillAction("gold")}>
                <CheckCircle2 size={12} /> Gold Vault SFT+DPO Paketle (0 TL)
              </button>
              <button type="button" className="hud-btn" style={{ padding: "6px 10px", fontSize: 10.5, maxWidth: "100%", whiteSpace: "normal", textAlign: "center" }} disabled={busy} onClick={() => handleDistillAction("harvest")}>
                <Cpu size={12} /> Ücretsiz Öğretmen Hasadı (Kimi / DeepSeek)
              </button>
            </div>
            {distillRes && <div className="mono" style={{ fontSize: 10.5, color: "#4ade80" }}>{distillRes}</div>}
          </div>
          <div style={{ display: "grid", gridTemplateColumns: isMobileLayout ? "minmax(0, 1fr)" : "repeat(auto-fit, minmax(220px, 1fr))", gap: 8 }}>
            {vaultMods.map((m) => (
              <div key={m.file} style={{ padding: 10, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(4, 10, 18, 0.85)" }}>
                <div className="mono" style={{ fontSize: 11, fontWeight: 700, color: "var(--cyan)" }}>{m.file}</div>
                <div style={{ fontSize: 10.5, color: "#cbd5e1", marginTop: 4 }}>{m.summary}</div>
                <div className="mono" style={{ fontSize: 9.5, color: "#64748b", marginTop: 4 }}>{m.chars} karakter</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
