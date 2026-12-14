// language: JavaScript, file: frontend/src/components/VectorApexStudio.jsx, target: React 18
import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Box,
  Cpu,
  Download,
  ExternalLink,
  Flame,
  Globe,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Sparkles,
  Square,
  Upload,
  X,
  Copy,
  Layers,
  Zap,
  Package,
  FolderOpen,
} from "lucide-react";
import WorkspaceAgentPanel from "./WorkspaceAgentPanel.jsx";
import {
  COLAB_SERVER_NOTEBOOK_URL,
  apiFetch,
  fetchLiveFreeModels,
  getApiUrl,
  getColabApiConfig,
  getStoredToken,
  getUnifiedGatewayConfig,
  listLocalOllamaModels,
  readWebUrlMarkdown,
  runColabBlenderRender,
  runPersistentForgeLoop,
} from "../api.js";

const GLB_VIEWER_SRCDOC = `<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body { margin: 0; width: 100%; height: 100%; overflow: hidden; background: radial-gradient(circle at 50% 35%, #0f172a 0%, #020617 100%); font-family: system-ui, sans-serif; color: #cbd5e1; }
  canvas { display: block; width: 100%; height: 100%; }
  #empty { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; pointer-events: none; gap: 8px; font-size: 13px; letter-spacing: 0.08em; color: #64748b; }
</style>
<script type="importmap">
{
  "imports": {
    "three": "https://cdn.jsdelivr.net/npm/three@0.168.0/build/three.module.js",
    "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.168.0/examples/jsm/"
  }
}
</script>
</head>
<body>
<div id="empty">DRAG &amp; DROP .GLB / .GLTF OR CHOOSE FILE</div>
<script type="module">
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(48, window.innerWidth / window.innerHeight, 0.05, 500);
camera.position.set(3.2, 2.2, 3.6);

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.15;
renderer.shadowMap.enabled = true;
document.body.appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.autoRotate = true;
controls.autoRotateSpeed = 1.2;

scene.add(new THREE.HemisphereLight(0xdbeafe, 0x0f172a, 1.1));
const keyLight = new THREE.DirectionalLight(0xffffff, 2.4);
keyLight.position.set(5, 8, 6);
keyLight.castShadow = true;
scene.add(keyLight);
const rimLight = new THREE.DirectionalLight(0x38bdf8, 1.4);
rimLight.position.set(-6, 4, -5);
scene.add(rimLight);

const grid = new THREE.GridHelper(16, 32, 0x0ea5e9, 0x1e293b);
grid.material.opacity = 0.35;
grid.material.transparent = true;
scene.add(grid);

let currentRoot = null;
let mixer = null;
let animPlaying = true;
let wireframeMode = false;
const clock = new THREE.Clock();
const loader = new GLTFLoader();

function setWireframe(root, flag) {
  if (!root) return;
  root.traverse((obj) => {
    if (obj.isMesh && obj.material) {
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      mats.forEach((m) => { m.wireframe = flag; });
    }
  });
}

function fitCameraToObject(root) {
  const box = new THREE.Box3().setFromObject(root);
  if (box.isEmpty()) return;
  const size = box.getSize(new THREE.Vector3());
  const center = box.getCenter(new THREE.Vector3());
  root.position.x -= center.x;
  root.position.z -= center.z;
  root.position.y -= box.min.y;
  const maxDim = Math.max(size.x, size.y, size.z, 0.5);
  camera.position.set(maxDim * 1.45, Math.max(maxDim * 0.9, size.y * 0.75), maxDim * 1.65);
  controls.target.set(0, size.y * 0.45, 0);
  controls.update();
}

window.addEventListener("message", (ev) => {
  const msg = ev.data || {};
  if (msg.type === "LOAD_GLB" && msg.buffer) {
    document.getElementById("empty").style.display = "none";
    if (currentRoot) { scene.remove(currentRoot); currentRoot = null; }
    if (mixer) { mixer.stopAllAction(); mixer = null; }
    loader.parse(msg.buffer, "", (gltf) => {
      currentRoot = gltf.scene || gltf.scenes[0];
      scene.add(currentRoot);
      fitCameraToObject(currentRoot);
      setWireframe(currentRoot, wireframeMode);
      let meshes = 0, tris = 0;
      currentRoot.traverse((o) => {
        if (o.isMesh && o.geometry) {
          meshes += 1;
          const idx = o.geometry.index;
          const pos = o.geometry.attributes?.position;
          tris += idx ? Math.floor(idx.count / 3) : pos ? Math.floor(pos.count / 3) : 0;
        }
      });
      const clips = gltf.animations || [];
      if (clips.length > 0) {
        mixer = new THREE.AnimationMixer(currentRoot);
        clips.forEach((clip) => mixer.clipAction(clip).play());
      }
      window.parent.postMessage({ type: "GLB_STATS", name: msg.name || "model.glb", meshes, tris, anims: clips.length }, "*");
    }, (err) => {
      window.parent.postMessage({ type: "GLB_ERROR", error: String(err?.message || err) }, "*");
    });
  } else if (msg.type === "WIREFRAME") {
    wireframeMode = Boolean(msg.value);
    setWireframe(currentRoot, wireframeMode);
  } else if (msg.type === "AUTOROTATE") {
    controls.autoRotate = Boolean(msg.value);
  } else if (msg.type === "ANIM_PLAY") {
    animPlaying = Boolean(msg.value);
  } else if (msg.type === "RESET_CAM" && currentRoot) {
    fitCameraToObject(currentRoot);
  }
});

window.addEventListener("resize", () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

(function animate() {
  requestAnimationFrame(animate);
  const dt = clock.getDelta();
  if (mixer && animPlaying) mixer.update(dt);
  controls.update();
  renderer.render(scene, camera);
})();
</script>
</body>
</html>`;

export default function VectorApexStudio({ onClose }) {
  const [isMobileLayout, setIsMobileLayout] = useState(() => (typeof window !== "undefined" ? window.innerWidth < 760 : false));
  const [tab, setTab] = useState("glb"); // glb | workspace | blender_astra | omni | multimodel | forge | cloud

  useEffect(() => {
    const onResize = () => setIsMobileLayout(window.innerWidth < 760);
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);
  const [glbStats, setGlbStats] = useState(null);
  const [glbError, setGlbError] = useState("");
  const [wireframe, setWireframe] = useState(false);
  const [autoRotate, setAutoRotate] = useState(true);
  const [animPlaying, setAnimPlaying] = useState(true);
  const glbFrameRef = useRef(null);
  const fileInputRef = useRef(null);

  const [forgePrompt, setForgePrompt] = useState(
    "Gece sahil yolunda clearcoat boyalı, şeffaf cam ardında canlı RPM göstergeli kokpit, dönen direksiyon ve aktif arka kanatlı 3D hypercar yarış oyunu"
  );
  const [forgeMode, setForgeMode] = useState("html"); // html | py | gd
  const [forgeRounds, setForgeRounds] = useState(3);
  const [forgeTierMode, setForgeTierMode] = useState("multimodel"); // multimodel | free | flagship
  const [forgeRunning, setForgeRunning] = useState(false);
  const [forgeLog, setForgeLog] = useState([]);
  const [forgeCode, setForgeCode] = useState("");
  const [forgeEngine, setForgeEngine] = useState("");
  const [forgePreviewOpen, setForgePreviewOpen] = useState(true);
  const [colabRenderBusy, setColabRenderBusy] = useState(false);
  const [colabRenderRes, setColabRenderRes] = useState(null);
  const [colabViewQuad, setColabViewQuad] = useState(false);
  const forgeAbortRef = useRef(null);

  const [freeModels, setFreeModels] = useState([]);
  const [freeSource, setFreeSource] = useState("");
  const [ollamaModels, setOllamaModels] = useState([]);
  const [ollamaOnline, setOllamaOnline] = useState(false);
  const [urlInput, setUrlInput] = useState("https://github.com/ClawLabsAI/free-ai-models");
  const [urlResult, setUrlResult] = useState("");
  const [urlBusy, setUrlBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  const [mmMode, setMmMode] = useState("car_interior"); // car_interior | human_anim | realistic_object
  const [mmPrompt, setMmPrompt] = useState("Metallic volcano orange futuristic hypercar, aggressive aero splitter, carbon trim");
  const [mmMotionPrompt, setMmMotionPrompt] = useState("heroic combat idle breathing and ready stance");
  const [mmBusy, setMmBusy] = useState(false);
  const [mmError, setMmError] = useState("");
  const [mmAssets, setMmAssets] = useState([]);
  const [mmOptMsg, setMmOptMsg] = useState("");
  const pendingGlbRef = useRef(null);

  const [omniPrompt, setOmniPrompt] = useState("24 km Alp geçidinde ıslak asfaltlı, eldivenli kokpitli, canlı navigasyonlu, kırık cam/alev hasarlı ve V10 sesli hiper-araba yarışı");
  const [omniGenre, setOmniGenre] = useState("alpine_racing");
  const [omniRounds, setOmniRounds] = useState(4);
  const [omniTier, setOmniTier] = useState("multimodel");
  const [omniGen3D, setOmniGen3D] = useState(false);
  const [omniJob, setOmniJob] = useState(null);
  const [omniProjects, setOmniProjects] = useState([]);
  const [omniPreviewUrl, setOmniPreviewUrl] = useState("");

  const [baPrompt, setBaPrompt] = useState("Siberpunk zırhlı taktik erkek ajan, yürüyüş animasyonlu, karanlık sinema stüdyosu");
  const [baRounds, setBaRounds] = useState(3);
  const [baNeural, setBaNeural] = useState(true);
  const [baMocap, setBaMocap] = useState(true);
  const [baTier, setBaTier] = useState("free");
  const [baAutoOpen, setBaAutoOpen] = useState(false);
  const [baJob, setBaJob] = useState(null);
  const [baProjects, setBaProjects] = useState([]);
  const [baMsg, setBaMsg] = useState("");

  useEffect(() => {
    const onMsg = (ev) => {
      if (ev.data?.type === "GLB_STATS") {
        setGlbError("");
        setGlbStats(ev.data);
      } else if (ev.data?.type === "GLB_ERROR") {
        setGlbError(ev.data.error || "GLB yükleme hatası");
      }
    };
    window.addEventListener("message", onMsg);
    return () => window.removeEventListener("message", onMsg);
  }, []);

  const refreshCloudAndLocal = async () => {
    const [fm, ol] = await Promise.all([fetchLiveFreeModels(), listLocalOllamaModels()]);
    setFreeModels(fm.models || []);
    setFreeSource(fm.source || "");
    setOllamaOnline(Boolean(ol.ok));
    setOllamaModels(ol.models || []);
  };

  const loadMultiModelAssets = async () => {
    try {
      const res = await apiFetch("/api/apex3d/assets");
      if (res?.ok && Array.isArray(res.assets)) setMmAssets(res.assets);
    } catch {}
  };

  const loadOmniProjects = async () => {
    try {
      const res = await apiFetch("/api/omni/projects");
      if (res?.ok && Array.isArray(res.projects)) setOmniProjects(res.projects);
    } catch {}
  };

  const loadBlenderAstraProjects = async () => {
    try {
      const res = await apiFetch("/api/blender-astra/projects");
      if (res?.ok && Array.isArray(res.projects)) setBaProjects(res.projects);
    } catch {}
  };

  useEffect(() => {
    if (tab === "cloud") {
      refreshCloudAndLocal();
    } else if (tab === "multimodel") {
      loadMultiModelAssets();
    } else if (tab === "omni") {
      loadOmniProjects();
    } else if (tab === "blender_astra") {
      loadBlenderAstraProjects();
    }
  }, [tab]);

  useEffect(() => {
    if (!baJob || baJob.status !== "running") return;
    const id = setInterval(async () => {
      try {
        const st = await apiFetch(`/api/blender-astra/status/${baJob.job_id}`);
        if (st?.job_id) {
          setBaJob(st);
          if (st.status !== "running") loadBlenderAstraProjects();
        }
      } catch {}
    }, 2200);
    return () => clearInterval(id);
  }, [baJob?.job_id, baJob?.status]);

  const handleStartBlenderAstra = async () => {
    if (baJob?.status === "running") {
      await apiFetch(`/api/blender-astra/cancel/${baJob.job_id}`, { method: "POST" }).catch(() => {});
      return;
    }
    setBaMsg("");
    try {
      const res = await apiFetch("/api/blender-astra/start", {
        method: "POST",
        body: JSON.stringify({
          prompt: baPrompt.trim(),
          max_rounds: baRounds,
          use_neural_3d: baNeural,
          use_mocap: baMocap,
          tier_mode: baTier,
          open_when_done: baAutoOpen,
        }),
      });
      if (res?.ok) setBaJob(res);
      else setBaMsg(res?.error || "Başlatılamadı");
    } catch (e) {
      setBaMsg(String(e?.message || e));
    }
  };

  const handleOpenInBlender = async (slug) => {
    setBaMsg("Blender 5.2 açılıyor...");
    try {
      const res = await apiFetch(`/api/blender-astra/open/${slug}`, { method: "POST" });
      setBaMsg(res?.ok ? `Blender 5.2 açıldı: ${res.opened}` : (res?.error || "Blender açılamadı"));
    } catch (e) {
      setBaMsg(String(e?.message || e));
    }
  };

  useEffect(() => {
    if (!omniJob || omniJob.status !== "running") return;
    const id = setInterval(async () => {
      try {
        const st = await apiFetch(`/api/omni/status/${omniJob.job_id}`);
        if (st?.job_id) {
          setOmniJob(st);
          if (st.status !== "running") {
            loadOmniProjects();
            if (st.play_url) {
              const tok = encodeURIComponent(getStoredToken() || "");
              setOmniPreviewUrl(`${getApiUrl(st.play_url)}${tok ? `?token=${tok}` : ""}`);
            }
          }
        }
      } catch {}
    }, 2200);
    return () => clearInterval(id);
  }, [omniJob?.job_id, omniJob?.status]);

  const handleStartOmni = async () => {
    if (omniJob?.status === "running") {
      await apiFetch(`/api/omni/cancel/${omniJob.job_id}`, { method: "POST" }).catch(() => {});
      return;
    }
    try {
      const res = await apiFetch("/api/omni/start", {
        method: "POST",
        body: JSON.stringify({
          prompt: omniPrompt.trim(),
          genre: omniGenre,
          max_rounds: omniRounds,
          tier_mode: omniTier,
          generate_3d_assets: omniGen3D,
        }),
      });
      if (res?.ok) setOmniJob(res);
    } catch (e) {
      setOmniJob({ status: "failed", logs: [String(e?.message || e)] });
    }
  };

  const handleOptimizeDraco = async (slug, glbFile) => {
    setMmOptMsg(`Draco + 3-LOD çalışıyor: ${glbFile}...`);
    try {
      const r = await apiFetch("/api/apex3d/optimize", {
        method: "POST",
        body: JSON.stringify({ slug, glb_file: glbFile, target_tris: 30000 }),
      });
      if (r?.ok) {
        setMmOptMsg(`Draco TAMAM: ${(r.orig_bytes / 1024).toFixed(0)} KB → ${(r.lod0_bytes / 1024).toFixed(0)} KB (%${r.compression_saving_pct} tasarruf, 3 LOD)`);
      } else {
        setMmOptMsg(`Draco hata: ${r?.error || "başarısız"}`);
      }
    } catch (e) {
      setMmOptMsg(`Draco hata: ${e?.message || e}`);
    }
  };

  const flushPendingGlb = () => {
    const pending = pendingGlbRef.current;
    if (pending && glbFrameRef.current?.contentWindow) {
      pendingGlbRef.current = null;
      glbFrameRef.current.contentWindow.postMessage(
        { type: "LOAD_GLB", buffer: pending.buffer, name: pending.name },
        "*",
        [pending.buffer]
      );
    }
  };

  const handleGenerateMultiModel = async () => {
    if (!mmPrompt.trim() || mmBusy) return;
    setMmBusy(true);
    setMmError("");
    try {
      const res = await apiFetch("/api/apex3d/generate", {
        method: "POST",
        body: JSON.stringify({
          prompt: mmPrompt.trim(),
          mode: mmMode,
          motion_prompt: mmMotionPrompt.trim(),
        }),
      });
      if (!res?.ok) {
        setMmError(res?.error || "3D üretim başarısız.");
      } else {
        await loadMultiModelAssets();
      }
    } catch (e) {
      setMmError(String(e?.message || e));
    } finally {
      setMmBusy(false);
    }
  };

  const openRemoteGlbInViewer = async (glbUrl, name) => {
    try {
      const tok = encodeURIComponent(getStoredToken() || "");
      const sep = glbUrl.includes("?") ? "&" : "?";
      const r = await fetch(`${getApiUrl(glbUrl)}${tok ? `${sep}token=${tok}` : ""}`);
      if (!r.ok) {
        setMmError(`GLB indirilemedi (HTTP ${r.status})`);
        return;
      }
      const buffer = await r.arrayBuffer();
      pendingGlbRef.current = { buffer, name: name || "apex_asset.glb" };
      setTab("glb");
      setTimeout(flushPendingGlb, 350);
    } catch (e) {
      setMmError(String(e?.message || e));
    }
  };

  const loadGlbFile = async (file) => {
    if (!file || !glbFrameRef.current?.contentWindow) return;
    setGlbError("");
    const buffer = await file.arrayBuffer();
    glbFrameRef.current.contentWindow.postMessage({ type: "LOAD_GLB", buffer, name: file.name }, "*", [buffer]);
  };

  const postViewerCmd = (type, value) => {
    glbFrameRef.current?.contentWindow?.postMessage({ type, value }, "*");
  };

  const handleStartForge = async () => {
    if (forgeRunning) {
      forgeAbortRef.current?.abort();
      setForgeRunning(false);
      return;
    }
    const ctrl = new AbortController();
    forgeAbortRef.current = ctrl;
    setForgeRunning(true);
    setForgeLog([]);
    try {
      const res = await runPersistentForgeLoop({
        prompt: forgePrompt,
        mode: forgeMode,
        rounds: forgeRounds,
        tierMode: forgeTierMode,
        signal: ctrl.signal,
        onProgress: ({ round, totalRounds, phase, engine, chars, code }) => {
          setForgeEngine(engine || "");
          if (code) setForgeCode(code);
          const label =
            phase === "multimodel_colab"
              ? `Tur ${round}/${totalRounds}: Colab GPU Multi-Model (Çevre + Kokpit + Birleştirici)...`
              : phase === "multimodel_env"
              ? `Tur ${round}/${totalRounds} [Uzman 1/3]: Çevre, HDRI & Canvas PBR shader...`
              : phase === "multimodel_hero"
              ? `Tur ${round}/${totalRounds} [Uzman 2/3]: Araç Kokpit Spline & Karakter rig...`
              : phase === "generate"
              ? `Tur ${round}/${totalRounds}: İlk tam mimari üretiliyor...`
              : phase === "polish"
              ? `Tur ${round}/${totalRounds}: Kod eleştiriliyor & PBR/kontrol cilalanıyor...`
              : `Tur ${round}/${totalRounds} tamam (${engine}, ${chars.toLocaleString()} karakter)`;
          setForgeLog((prev) => [...prev.slice(-14), label]);
        },
      });
      if (!res.ok) {
        setForgeLog((prev) => [...prev, `Hata: ${res.error || "Üretim başarısız"}`]);
      } else {
        setForgeCode(res.code);
        setForgeEngine(res.engine);
      }
    } catch (e) {
      if (e?.name !== "AbortError") {
        setForgeLog((prev) => [...prev, `Durduruldu: ${e?.message || e}`]);
      } else {
        setForgeLog((prev) => [...prev, "Kullanıcı tarafından durduruldu."]);
      }
    } finally {
      setForgeRunning(false);
    }
  };

  const handleColabBlenderRender = async () => {
    if (!forgeCode || colabRenderBusy) return;
    setColabRenderBusy(true);
    setColabRenderRes(null);
    const res = await runColabBlenderRender(forgeCode, { name: "apex_forge_scene" });
    setColabRenderRes(res);
    setColabRenderBusy(false);
  };

  const openColabRenderedGlb = () => {
    if (!colabRenderRes?.glbBuffer) return;
    pendingGlbRef.current = { buffer: colabRenderRes.glbBuffer, name: "colab_blender_render.glb" };
    setTab("glb");
    setTimeout(flushPendingGlb, 350);
  };

  const handleDownloadForge = () => {
    if (!forgeCode) return;
    const ext = forgeMode === "py" ? "py" : forgeMode === "gd" ? "gd" : "html";
    const blob = new Blob([forgeCode], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `vector_apex_build.${ext}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleReadUrl = async () => {
    setUrlBusy(true);
    const res = await readWebUrlMarkdown(urlInput, 12000);
    setUrlBusy(false);
    if (res.ok) setUrlResult(res.content);
    else setUrlResult(`Hata: ${res.error || "Sayfa okunamadı"}`);
  };

  const forgeDownloadLabel = useMemo(
    () => (forgeMode === "py" ? ".py İndir" : forgeMode === "gd" ? ".gd İndir" : ".html İndir"),
    [forgeMode]
  );

  return (
    <div
      className="hud-panel"
      style={{
        position: "fixed",
        inset: "max(8px, env(safe-area-inset-top, 8px)) 8px max(8px, env(safe-area-inset-bottom, 8px))",
        width: "calc(100vw - 16px)",
        maxWidth: "calc(100vw - 16px)",
        boxSizing: "border-box",
        zIndex: 92,
        borderRadius: 18,
        border: "1px solid var(--border-bright)",
        background: "rgba(5, 11, 22, 0.98)",
        boxShadow: "0 18px 50px rgba(0, 0, 0, 0.78), 0 0 36px var(--accent-glow)",
        display: "flex",
        flexDirection: "column",
        overflow: "hidden",
      }}
    >
      {/* Responsive Dual-Row Spatial Header (Zero Mobile Overflow!) */}
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: 8,
          padding: "10px 14px",
          borderBottom: "1px solid var(--border-hud)",
          background: "rgba(6, 14, 28, 0.94)",
          flexShrink: 0,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, minWidth: 0 }}>
            <Box size={17} color="var(--cyan)" style={{ flexShrink: 0 }} />
            <span className="mono" style={{ fontWeight: 800, letterSpacing: "0.1em", fontSize: 12.5, color: "#fff", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
              VECTOR-APEX 3D STÜDYO
            </span>
            <span className="hud-badge" style={{ fontSize: 9, padding: "2px 7px", flexShrink: 0 }}>
              OMNI 3D
            </span>
          </div>
          <button className="hud-btn" style={{ padding: "5px 9px", borderRadius: 999, flexShrink: 0 }} onClick={onClose} title="Kapat">
            <X size={14} />
          </button>
        </div>

        <div
          className="apex-seg"
          style={{
            display: "grid",
            gridTemplateColumns: isMobileLayout ? "repeat(3, minmax(0, 1fr))" : "repeat(7, minmax(0, 1fr))",
            width: "100%",
            maxWidth: "100%",
            gap: 4,
          }}
        >
          {[
            { id: "glb", label: "GLB", Icon: Box },
            { id: "workspace", label: "PC & Ekip", Icon: FolderOpen },
            { id: "blender_astra", label: "Blender Astra", Icon: Sparkles },
            { id: "omni", label: "Omni Agent", Icon: Zap },
            { id: "multimodel", label: "Gerçekçi 3D", Icon: Layers },
            { id: "forge", label: "Forge", Icon: Flame },
            { id: "cloud", label: "0 TL", Icon: Globe },
          ].map(({ id, label, Icon }) => (
            <button
              key={id}
              type="button"
              className={`apex-seg-btn ${tab === id ? "active" : ""}`}
              style={{ padding: "6px 5px", fontSize: 10, minWidth: 0, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}
              onClick={() => setTab(id)}
            >
              <Icon size={12} style={{ flexShrink: 0 }} /> <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{label}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Body */}
      <div className="scroll-thin" style={{ flex: 1, minHeight: 0, minWidth: 0, width: "100%", overflowX: "hidden", display: "flex", flexDirection: "column", padding: 12, gap: 10 }}>
        {tab === "workspace" && <WorkspaceAgentPanel isMobileLayout={isMobileLayout} />}

        {tab === "glb" && (
          <>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center", justifyContent: "space-between" }}>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6, alignItems: "center" }}>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".glb,.gltf"
                  style={{ display: "none" }}
                  onChange={(e) => loadGlbFile(e.target.files?.[0])}
                />
                <button className="hud-btn active" style={{ padding: "6px 10px", fontSize: 10.5, whiteSpace: "nowrap" }} onClick={() => fileInputRef.current?.click()}>
                  <Upload size={12} /> .GLB Aç
                </button>
                <button
                  className={`hud-btn ${wireframe ? "active" : ""}`}
                  style={{ padding: "6px 9px", fontSize: 10.5, whiteSpace: "nowrap" }}
                  onClick={() => { const v = !wireframe; setWireframe(v); postViewerCmd("WIREFRAME", v); }}
                >
                  Wireframe
                </button>
                <button
                  className={`hud-btn ${autoRotate ? "active" : ""}`}
                  style={{ padding: "6px 9px", fontSize: 10.5, whiteSpace: "nowrap" }}
                  onClick={() => { const v = !autoRotate; setAutoRotate(v); postViewerCmd("AUTOROTATE", v); }}
                >
                  Oto-Dönüş
                </button>
                <button
                  className={`hud-btn ${animPlaying ? "active" : ""}`}
                  style={{ padding: "6px 9px", fontSize: 10.5, whiteSpace: "nowrap" }}
                  onClick={() => { const v = !animPlaying; setAnimPlaying(v); postViewerCmd("ANIM_PLAY", v); }}
                >
                  {animPlaying ? <Pause size={12} /> : <Play size={12} />} Animasyon
                </button>
                <button className="hud-btn" style={{ padding: "6px 9px", fontSize: 10.5, whiteSpace: "nowrap" }} onClick={() => postViewerCmd("RESET_CAM", true)}>
                  <RotateCcw size={12} /> Sıfırla
                </button>
              </div>
              <div className="mono" style={{ fontSize: 11, color: glbError ? "#f87171" : "var(--cyan)" }}>
                {glbError
                  ? glbError
                  : glbStats
                  ? `${glbStats.name} · ${glbStats.meshes} mesh · ${glbStats.tris.toLocaleString()} üçgen · ${glbStats.anims} animasyon`
                  : "Henüz .glb yüklenmedi (sürükle-bırak destekli)"}
              </div>
            </div>
            <div
              style={{ flex: 1, minHeight: 0, borderRadius: 8, border: "1px solid var(--border-hud)", overflow: "hidden" }}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => { e.preventDefault(); loadGlbFile(e.dataTransfer?.files?.[0]); }}
            >
              <iframe
                ref={glbFrameRef}
                title="GLB Viewer"
                srcDoc={GLB_VIEWER_SRCDOC}
                onLoad={() => setTimeout(flushPendingGlb, 150)}
                style={{ width: "100%", height: "100%", border: "none" }}
              />
            </div>
          </>
        )}

        {tab === "forge" && (
          <div style={{ flex: 1, minHeight: 0, minWidth: 0, display: "grid", gridTemplateColumns: isMobileLayout ? "minmax(0, 1fr)" : (forgeMode === "html" && forgePreviewOpen ? "380px minmax(0, 1fr)" : "minmax(0, 1fr)"), gap: 12 }}>
            <div style={{ display: "flex", flexDirection: "column", gap: 8, minHeight: 0 }}>
              <textarea
                className="hud-input"
                rows={4}
                style={{ width: "100%", resize: "vertical", padding: 10, fontSize: 12, lineHeight: 1.45 }}
                value={forgePrompt}
                onChange={(e) => setForgePrompt(e.target.value)}
                placeholder="Ne üretmek istediğini yaz (yarış oyunu, FPS, blender aracı, godot mekaniği)..."
              />
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
                <select className="hud-input" style={{ width: "auto", padding: "6px 8px", fontSize: 11 }} value={forgeMode} onChange={(e) => setForgeMode(e.target.value)}>
                  <option value="html">Three.js Oyun (.html)</option>
                  <option value="py">Blender 4.x Rig (.py)</option>
                  <option value="gd">Godot 4 Script (.gd)</option>
                </select>
                <select className="hud-input" style={{ width: "auto", padding: "6px 8px", fontSize: 11 }} value={forgeRounds} onChange={(e) => setForgeRounds(Number(e.target.value))}>
                  <option value={2}>2 Tur (Hızlı Cila)</option>
                  <option value={3}>3 Tur (Dengeli)</option>
                  <option value={5}>5 Tur (Maksimum Kalite)</option>
                </select>
                <select className="hud-input" style={{ width: "auto", padding: "6px 8px", fontSize: 11 }} value={forgeTierMode} onChange={(e) => setForgeTierMode(e.target.value)}>
                  <option value="multimodel">🔥 Multi-Model 3D (Çevre + Kokpit + Shader)</option>
                  <option value="free">0 TL Kod Motoru (vector-apex-code)</option>
                  <option value="flagship">VIP Flagship (vector-apex-3d · Astra/Fable)</option>
                </select>
                <button className={`hud-btn ${forgeRunning ? "danger" : "active"}`} style={{ padding: "6px 12px", fontSize: 11 }} onClick={handleStartForge}>
                  {forgeRunning ? <><Square size={12} /> Durdur</> : <><Flame size={12} /> Persistent İnşa Başlat (0 TL)</>}
                </button>
                {forgeCode && (
                  <>
                    <button className="hud-btn" style={{ padding: "6px 10px", fontSize: 11 }} onClick={handleDownloadForge}>
                      <Download size={12} /> {forgeDownloadLabel}
                    </button>
                    <button
                      className="hud-btn"
                      style={{ padding: "6px 10px", fontSize: 11 }}
                      onClick={() => { navigator.clipboard?.writeText(forgeCode); setCopied(true); setTimeout(() => setCopied(false), 1500); }}
                    >
                      <Copy size={12} /> {copied ? "Kopyalandı" : "Kopyala"}
                    </button>
                    {forgeMode === "html" && (
                      <button className="hud-btn" style={{ padding: "6px 10px", fontSize: 11 }} onClick={() => setForgePreviewOpen((v) => !v)}>
                        {forgePreviewOpen ? "Önizlemeyi Gizle" : "Canlı Oynat"}
                      </button>
                    )}
                    {forgeMode === "py" && (
                      <button
                        className="hud-btn active"
                        style={{ padding: "6px 10px", fontSize: 11, color: "#4ade80", borderColor: "rgba(74,222,128,0.45)" }}
                        disabled={colabRenderBusy}
                        onClick={handleColabBlenderRender}
                      >
                        <Cpu size={12} /> {colabRenderBusy ? "Colab Renderlıyor..." : "Colab GPU'da Renderla (0 Yük)"}
                      </button>
                    )}
                  </>
                )}
              </div>
              {colabRenderRes && (
                <div style={{ padding: 8, borderRadius: 6, border: `1px solid ${colabRenderRes.ok ? "rgba(74,222,128,0.45)" : "rgba(251,113,133,0.45)"}`, background: "rgba(2, 8, 18, 0.88)", display: "flex", flexDirection: "column", gap: 6 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                    <span className="mono" style={{ fontSize: 10.5, color: colabRenderRes.ok ? "#4ade80" : "#fb7185" }}>
                      {colabRenderRes.ok
                        ? `Colab ${colabRenderRes.stats?.gpu_cycles ? "GPU Cycles" : colabRenderRes.stats?.engine || "Render"} OK (${colabRenderRes.renderSec || "?"}s${colabRenderRes.stats?.faces ? ` · ${colabRenderRes.stats.faces} yüz` : ""})`
                        : colabRenderRes.error}
                    </span>
                    <div style={{ display: "flex", gap: 5, flexWrap: "wrap" }}>
                      {colabRenderRes.quadPngDataUrl && (
                        <button className="hud-btn" style={{ padding: "3px 8px", fontSize: 10 }} onClick={() => setColabViewQuad((v) => !v)}>
                          {colabViewQuad ? "Hero Görsel" : "4-Açı + Kokpit Grid"}
                        </button>
                      )}
                      {colabRenderRes.glbBuffer && (
                        <button className="hud-btn active" style={{ padding: "3px 8px", fontSize: 10 }} onClick={openColabRenderedGlb}>
                          <Box size={11} /> 3D Sahnede Aç
                        </button>
                      )}
                    </div>
                  </div>
                  {(colabViewQuad && colabRenderRes.quadPngDataUrl ? colabRenderRes.quadPngDataUrl : colabRenderRes.pngDataUrl) && (
                    <img
                      src={colabViewQuad && colabRenderRes.quadPngDataUrl ? colabRenderRes.quadPngDataUrl : colabRenderRes.pngDataUrl}
                      alt="Colab Render Preview"
                      style={{ width: "100%", maxHeight: 240, objectFit: "contain", borderRadius: 4, background: "#000" }}
                    />
                  )}
                </div>
              )}
              <div className="mono scroll-thin" style={{ maxHeight: 110, overflowY: "auto", padding: 8, borderRadius: 6, background: "rgba(0,0,0,0.45)", border: "1px solid var(--border-hud)", fontSize: 10.5, color: "#94a3b8" }}>
                {forgeLog.length ? forgeLog.map((l, idx) => <div key={idx}>› {l}</div>) : "Hazır: 0 TL CODE_ARCHITECT çok turlu üret -> eleştir -> cilala döngüsü."}
                {forgeEngine && <div style={{ color: "var(--cyan)", marginTop: 4 }}>Aktif Motor: {forgeEngine}</div>}
              </div>
              <pre className="mono scroll-thin" style={{ flex: 1, minHeight: 0, overflow: "auto", margin: 0, padding: 10, borderRadius: 6, background: "#020617", border: "1px solid var(--border-hud)", fontSize: 10.5, color: "#cbd5e1", whiteSpace: "pre-wrap" }}>
                {forgeCode || "// Üretilen tam kod burada görünecek..."}
              </pre>
            </div>

            {forgeMode === "html" && forgePreviewOpen && (
              <div style={{ display: "flex", flexDirection: "column", minHeight: 0, borderRadius: 8, border: "1px solid var(--border-hud)", overflow: "hidden", background: "#000" }}>
                <div className="mono" style={{ padding: "6px 10px", fontSize: 10.5, color: "var(--cyan)", background: "rgba(6,15,25,0.9)", borderBottom: "1px solid var(--border-hud)" }}>
                  CANLI TARAYICI ÖNİZLEMESİ
                </div>
                <iframe
                  title="Persistent Forge Game Preview"
                  srcDoc={forgeCode || "<html><body style='background:#020617;color:#64748b;display:flex;align-items:center;justify-content:center;height:100vh;font-family:monospace'>Persistent İnşa Başlat'a basıldığında oyun burada canlı açılır...</body></html>"}
                  style={{ flex: 1, width: "100%", border: "none" }}
                />
              </div>
            )}
          </div>
        )}

        {tab === "cloud" && (
          <div className="scroll-thin" style={{ flex: 1, minHeight: 0, minWidth: 0, overflowY: "auto", overflowX: "hidden", display: "grid", gridTemplateColumns: isMobileLayout ? "minmax(0, 1fr)" : "minmax(0, 1fr) minmax(0, 1fr)", gap: 12 }}>
            {/* Left: Unified vector-apex Gateway + Colab 0 TL Factories + Local Ollama */}
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              <div style={{ padding: 12, borderRadius: 8, border: "1px solid var(--cyan)", background: "rgba(6, 182, 212, 0.08)", display: "flex", flexDirection: "column", gap: 6 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <div className="hud-title">TEK MODEL KONTROLÜ: vector-apex</div>
                  <button
                    className="hud-btn active"
                    style={{ padding: "3px 8px", fontSize: 10 }}
                    onClick={() => {
                      navigator.clipboard?.writeText(getUnifiedGatewayConfig().baseUrl);
                      setCopied(true);
                      setTimeout(() => setCopied(false), 1500);
                    }}
                  >
                    <Copy size={11} /> {copied ? "Kopyalandı" : "Base URL Kopyala"}
                  </button>
                </div>
                <div className="mono" style={{ fontSize: 10.5, color: "#e2e8f0" }}>
                  Base URL: {getUnifiedGatewayConfig().baseUrl}
                </div>
                <div className="mono" style={{ fontSize: 10, color: "#94a3b8", lineHeight: 1.45 }}>
                  Modeller: {getUnifiedGatewayConfig().aliases.join(" · ")}
                  <br />
                  Kontrol Etiketleri: [3d] (Astra/Fable/Kimi) · [kod] (0 TL) · [hızlı] · [serbest]
                </div>
              </div>

              <div style={{ padding: 12, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.65)", display: "flex", flexDirection: "column", gap: 8 }}>
                <div className="hud-title">COLAB PRO 0 TL FABRİKALARI</div>
                {[
                  { label: "🟢 VECTOR-APEX 0 TL Colab GPU API Sunucusu (T4/L4/A100)", url: COLAB_SERVER_NOTEBOOK_URL },
                  { label: "VECTOR-APEX-35B (Qwen4-35B A100/L4 Eğitim)", url: "https://colab.research.google.com/github/berkekarabulut19-collab/vector-os/blob/main/colab_train/AEGIS_Qwen4_35B_Omni3D.ipynb?authuser=1" },
                  { label: "Evrensel Gerçekçi 3D & Karakter Fabrikası (T4 OK)", url: "https://colab.research.google.com/github/berkekarabulut19-collab/vector-os/blob/main/colab_train/AEGIS_Realistic_3D_Factory.ipynb?authuser=1" },
                  { label: "Oyun Ses, NPC TTS & Müzik Fabrikası (0 TL)", url: "https://colab.research.google.com/github/berkekarabulut19-collab/vector-os/blob/main/colab_train/AEGIS_Audio_Factory.ipynb?authuser=1" },
                  { label: "Titan3D 14B Hafif Eğitim Defteri (T4 OK)", url: "https://colab.research.google.com/github/berkekarabulut19-collab/vector-os/blob/main/colab_train/AEGIS_Qwen3_14B_Titan3D.ipynb?authuser=1" },
                ].map((item) => (
                  <a
                    key={item.url}
                    href={item.url}
                    target="_blank"
                    rel="noreferrer"
                    className="hud-btn"
                    style={{ justifyContent: "space-between", textDecoration: "none", padding: "7px 10px", fontSize: 11 }}
                  >
                    <span>{item.label}</span>
                    <ExternalLink size={12} />
                  </a>
                ))}
              </div>

              <div style={{ padding: 12, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.65)", display: "flex", flexDirection: "column", gap: 8 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <div className="hud-title"><Cpu size={12} /> LOKAL OLLAMA (127.0.0.1:11434)</div>
                  <button className="hud-btn" style={{ padding: "3px 8px", fontSize: 10 }} onClick={refreshCloudAndLocal}>
                    <RefreshCw size={11} /> Tara
                  </button>
                </div>
                {!ollamaOnline ? (
                  <div style={{ fontSize: 11.5, color: "#94a3b8" }}>Yerel Ollama algılanmadı. PC'de `ollama serve` açtığında Drive'daki Titan3D / VECTOR-APEX-35B modelleri otomatik görünür.</div>
                ) : ollamaModels.length === 0 ? (
                  <div style={{ fontSize: 11.5, color: "#94a3b8" }}>Ollama çevrimiçi fakat model yüklü değil.</div>
                ) : (
                  ollamaModels.map((m) => (
                    <div key={m.name} className="mono" style={{ display: "flex", justifyContent: "space-between", fontSize: 11, padding: "4px 6px", borderRadius: 4, background: m.isApex3D ? "rgba(6, 182, 212, 0.14)" : "rgba(255,255,255,0.03)" }}>
                      <span style={{ color: m.isApex3D ? "var(--cyan)" : "#e2e8f0" }}>{m.name}</span>
                      <span style={{ color: "#94a3b8" }}>{m.sizeGb} GB</span>
                    </div>
                  ))
                )}
              </div>

              {/* Jina Reader Box */}
              <div style={{ padding: 12, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.65)", display: "flex", flexDirection: "column", gap: 8 }}>
                <div className="hud-title"><Globe size={12} /> CANLI WEB OKUYUCU (JINA 0 TL)</div>
                <div style={{ display: "flex", gap: 6 }}>
                  <input className="hud-input" style={{ flex: 1, fontSize: 11, padding: "6px 8px" }} value={urlInput} onChange={(e) => setUrlInput(e.target.value)} />
                  <button className="hud-btn active" style={{ padding: "6px 10px", fontSize: 11 }} onClick={handleReadUrl} disabled={urlBusy}>
                    {urlBusy ? "Okunuyor..." : "Oku"}
                  </button>
                </div>
                {urlResult && (
                  <pre className="mono scroll-thin" style={{ maxHeight: 150, overflow: "auto", margin: 0, padding: 8, background: "#020617", borderRadius: 6, fontSize: 10, color: "#cbd5e1", whiteSpace: "pre-wrap" }}>
                    {urlResult}
                  </pre>
                )}
              </div>
            </div>

            {/* Right: ClawLabs Live Free Models Ranking */}
            <div style={{ padding: 12, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.65)", display: "flex", flexDirection: "column", gap: 8 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <div className="hud-title">CLAWLABS CANLI 0 TL MODEL SIRALAMASI</div>
                <button className="hud-btn" style={{ padding: "3px 8px", fontSize: 10 }} onClick={refreshCloudAndLocal}>
                  <RefreshCw size={11} /> Yenile
                </button>
              </div>
              <div className="mono" style={{ fontSize: 10, color: "#94a3b8" }}>Kaynak: {freeSource || "yükleniyor..."}</div>
              {freeModels.length === 0 ? (
                <div style={{ fontSize: 11.5, color: "#94a3b8" }}>Liste alınıyor...</div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                  {freeModels.map((m, idx) => (
                    <div key={m.id} style={{ padding: "7px 9px", borderRadius: 6, background: "rgba(255,255,255,0.03)", border: "1px solid rgba(255,255,255,0.06)", display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                      <div>
                        <div className="mono" style={{ fontSize: 11, fontWeight: 700, color: "#f8fafc" }}>
                          #{idx + 1} {m.name}
                        </div>
                        <div className="mono" style={{ fontSize: 10, color: "#94a3b8" }}>
                          {m.id} · ctx {m.context_window ? `${Math.round(m.context_window / 1000)}K` : "?"} {m.supports_tools ? "· tools" : ""}
                        </div>
                      </div>
                      <span className="mono" style={{ fontSize: 11, fontWeight: 800, color: "var(--cyan)" }}>
                        {m.score}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {tab === "multimodel" && (
          <div className="scroll-thin" style={{ flex: 1, minHeight: 0, minWidth: 0, overflowY: isMobileLayout ? "auto" : "hidden", display: "grid", gridTemplateColumns: isMobileLayout ? "minmax(0, 1fr)" : "360px minmax(0, 1fr)", gap: 12 }}>
            <div style={{ display: "flex", flexDirection: "column", gap: 8, padding: 12, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.65)" }}>
              <div className="hud-title"><Layers size={13} /> 0 TL MULTİ-MODEL 3D MOTORU</div>
              <div style={{ fontSize: 11, color: "#94a3b8", lineHeight: 1.45 }}>
                FLUX Konsept → Neural PBR 3D (TRELLIS / Hunyuan3D) → Blender 5.2 Kokpit/UniRig + MoMask Animasyon.
              </div>
              <select className="hud-input" style={{ padding: "7px 8px", fontSize: 11.5 }} value={mmMode} onChange={(e) => setMmMode(e.target.value)}>
                <option value="car_interior">İç Detaylı Gerçekçi Araba (Kokpit + Direksiyon + Rig)</option>
                <option value="human_anim">Gerçekçi İnsan + UniRig + Hareket Animasyonu</option>
                <option value="realistic_object">Gerçekçi Obje / Silah / Yaratık / Bina</option>
              </select>
              <textarea
                className="hud-input"
                rows={4}
                style={{ width: "100%", resize: "vertical", padding: 9, fontSize: 11.5 }}
                value={mmPrompt}
                onChange={(e) => setMmPrompt(e.target.value)}
                placeholder="Üretilecek gerçekçi 3D varlığı tarif et..."
              />
              {mmMode === "human_anim" && (
                <input
                  className="hud-input"
                  style={{ padding: "7px 9px", fontSize: 11.5 }}
                  value={mmMotionPrompt}
                  onChange={(e) => setMmMotionPrompt(e.target.value)}
                  placeholder="Hareket animasyonu (ör. walking forward, sword slash, idle)"
                />
              )}
              <button className="hud-btn active" style={{ padding: "8px 12px", fontSize: 11.5 }} onClick={handleGenerateMultiModel} disabled={mmBusy}>
                {mmBusy ? "Üretiliyor (FLUX -> Neural 3D -> Blender)..." : "0 TL Multi-Model 3D Üret"}
              </button>
              {mmError && (
                <div className="mono" style={{ fontSize: 10.5, color: "#f87171", padding: 8, borderRadius: 6, background: "rgba(239,68,68,0.12)" }}>
                  {mmError}
                </div>
              )}
              {mmOptMsg && (
                <div className="mono" style={{ fontSize: 10.5, color: "#10ffb0", padding: 8, borderRadius: 6, background: "rgba(16,255,176,0.1)" }}>
                  {mmOptMsg}
                </div>
              )}
            </div>

            <div className="scroll-thin" style={{ minHeight: 0, overflowY: "auto", display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(230px, 1fr))", gap: 10, alignContent: "start" }}>
              {mmAssets.length === 0 ? (
                <div style={{ gridColumn: "1 / -1", textAlign: "center", color: "#64748b", padding: 32, fontSize: 12 }}>
                  Henüz Multi-Model .glb varlık üretilmedi. Soldan mod seçip başlat.
                </div>
              ) : (
                mmAssets.map((a) => {
                  const tok = encodeURIComponent(getStoredToken() || "");
                  const prevSrc = `${getApiUrl(a.preview_url)}${tok ? `?token=${tok}` : ""}`;
                  const glbHref = `${getApiUrl(a.glb_url)}${tok ? `?token=${tok}` : ""}`;
                  return (
                    <div key={a.slug} style={{ borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(4, 10, 18, 0.85)", overflow: "hidden", display: "flex", flexDirection: "column" }}>
                      <img src={prevSrc} alt={a.slug} style={{ width: "100%", height: 155, objectFit: "cover", background: "#020617" }} />
                      <div style={{ padding: 9, display: "flex", flexDirection: "column", gap: 5 }}>
                        <div className="mono" style={{ fontSize: 10.5, fontWeight: 700, color: "#fff", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                          {a.prompt}
                        </div>
                        <div className="mono" style={{ fontSize: 9.5, color: "var(--cyan)" }}>
                          {a.mode} · {a.verts ? `${a.verts.toLocaleString()} verts` : `${Math.round((a.glb_bytes || 0) / 1024)} KB`} · {a.bones || 0} kemik
                        </div>
                        <div style={{ display: "flex", gap: 5, marginTop: 3 }}>
                          <button className="hud-btn active" style={{ flex: 1, padding: "4px 6px", fontSize: 10 }} onClick={() => openRemoteGlbInViewer(a.glb_url, a.glb_file)}>
                            <Box size={11} /> 3D Aç
                          </button>
                          <button className="hud-btn" style={{ padding: "4px 6px", fontSize: 10 }} onClick={() => handleOptimizeDraco(a.slug, a.glb_file)} title="Blender Draco + 3 LOD sıkıştır">
                            <Zap size={11} /> Draco
                          </button>
                          <a className="hud-btn" style={{ padding: "4px 8px", fontSize: 10, textDecoration: "none" }} href={glbHref} download={a.glb_file}>
                            <Download size={11} /> GLB
                          </a>
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        )}

        {tab === "blender_astra" && (
          <div className="scroll-thin" style={{ flex: 1, minHeight: 0, minWidth: 0, overflowY: isMobileLayout ? "auto" : "hidden", display: "grid", gridTemplateColumns: isMobileLayout ? "minmax(0, 1fr)" : "390px minmax(0, 1fr)", gap: 12 }}>
            <div className="scroll-thin" style={{ display: "flex", flexDirection: "column", gap: 8, overflowY: "auto", padding: 12, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.72)" }}>
              <div className="hud-title"><Sparkles size={13} /> BLENDER ASTRA (100% KODSUZ)</div>
              <div style={{ fontSize: 11, color: "#94a3b8", lineHeight: 1.45 }}>
                Sadece ne istediğini yaz: Neural 3D (2K PBR) + Bandai Mocap + HDRI + Blender 5.2 otonom inşa + 4 açılı Cycles görsel öz-eleştiri + tek tık `.blend` açma.
              </div>
              <textarea
                className="hud-input"
                rows={4}
                style={{ width: "100%", resize: "vertical", padding: 9, fontSize: 11.5 }}
                value={baPrompt}
                onChange={(e) => setBaPrompt(e.target.value)}
                placeholder="Örn: Karanlık yağmurlu sokakta duran spor araba / yürüyen zırhlı savaşçı..."
              />
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
                <select className="hud-input" style={{ width: "auto", padding: "5px 8px", fontSize: 11 }} value={baRounds} onChange={(e) => setBaRounds(Number(e.target.value))}>
                  <option value={1}>1 Tur (Hızlı)</option>
                  <option value={3}>3 Tur (Astra Cila)</option>
                  <option value={5}>5 Tur (Derin)</option>
                  <option value={8}>8 Tur (Max)</option>
                </select>
                <select className="hud-input" style={{ width: "auto", padding: "5px 8px", fontSize: 11 }} value={baTier} onChange={(e) => setBaTier(e.target.value)}>
                  <option value="free">0 TL Motor</option>
                  <option value="flagship">VIP Flagship (Astra)</option>
                </select>
              </div>
              <div style={{ display: "flex", gap: 10, flexWrap: "wrap", fontSize: 10.5, color: "#cbd5e1" }}>
                <label style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                  <input type="checkbox" checked={baNeural} onChange={(e) => setBaNeural(e.target.checked)} />
                  Neural 2K PBR
                </label>
                <label style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                  <input type="checkbox" checked={baMocap} onChange={(e) => setBaMocap(e.target.checked)} />
                  Bandai Mocap
                </label>
                <label style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                  <input type="checkbox" checked={baAutoOpen} onChange={(e) => setBaAutoOpen(e.target.checked)} />
                  Bitince Blender&apos;da Aç
                </label>
              </div>
              <button className={`hud-btn ${baJob?.status === "running" ? "danger" : "active"}`} style={{ padding: "8px 12px", fontSize: 11.5 }} onClick={handleStartBlenderAstra}>
                {baJob?.status === "running" ? <><Square size={12} /> Otonom Blender İnşasını Durdur</> : <><Sparkles size={12} /> Kodsuz Blender&apos;da İnşa Et</>}
              </button>
              {baMsg && (
                <div className="mono" style={{ fontSize: 10.5, color: "#10ffb0", padding: 7, borderRadius: 6, background: "rgba(16,255,176,0.1)" }}>
                  {baMsg}
                </div>
              )}
              {baJob && (
                <div style={{ padding: 8, borderRadius: 6, background: "rgba(0,0,0,0.45)", border: "1px solid var(--border-hud)", display: "flex", flexDirection: "column", gap: 5 }}>
                  <div className="mono" style={{ display: "flex", justifyContent: "space-between", fontSize: 10.5, color: "var(--cyan)" }}>
                    <span>{baJob.status} ({baJob.phase})</span>
                    <span>Skor: {baJob.best_score || 0}/10</span>
                  </div>
                  <div className="mono scroll-thin" style={{ maxHeight: 145, overflowY: "auto", fontSize: 10, color: "#94a3b8", lineHeight: 1.45 }}>
                    {(baJob.logs || []).map((l, idx) => <div key={idx}>{l}</div>)}
                  </div>
                </div>
              )}
            </div>

            <div className="scroll-thin" style={{ minHeight: 0, overflowY: "auto", display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(260px, 1fr))", gap: 10, alignContent: "start" }}>
              {baProjects.length === 0 ? (
                <div style={{ gridColumn: "1 / -1", textAlign: "center", color: "#64748b", padding: 40, fontSize: 12 }}>
                  Henüz Blender Astra projesi yok. Soldan istediğini yaz, tek tıkla Blender 5.2 senin yerine sıfırdan kursun.
                </div>
              ) : (
                baProjects.map((p) => {
                  const tok = encodeURIComponent(getStoredToken() || "");
                  const imgSrc = p.quad_url ? `${getApiUrl(p.quad_url)}${tok ? `?token=${tok}` : ""}` : `${getApiUrl(p.preview_url)}${tok ? `?token=${tok}` : ""}`;
                  const zipHref = p.zip_url ? `${getApiUrl(p.zip_url)}${tok ? `?token=${tok}` : ""}` : "";
                  return (
                    <div key={p.slug} style={{ borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(4, 10, 18, 0.88)", overflow: "hidden", display: "flex", flexDirection: "column" }}>
                      {imgSrc && <img src={imgSrc} alt={p.slug} style={{ width: "100%", height: 190, objectFit: "cover", background: "#020617" }} />}
                      <div style={{ padding: 9, display: "flex", flexDirection: "column", gap: 5 }}>
                        <div className="mono" style={{ fontSize: 10.5, fontWeight: 700, color: "#fff", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                          {p.prompt}
                        </div>
                        <div className="mono" style={{ fontSize: 9.5, color: "var(--cyan)" }}>
                          Skor {p.best_score}/10 · Tur {p.best_round} · {Math.round((p.blend_bytes || 0) / 1024)} KB .blend
                        </div>
                        <div style={{ display: "flex", gap: 5, marginTop: 3, flexWrap: "wrap" }}>
                          <button className="hud-btn emerald" style={{ flex: 1, padding: "5px 7px", fontSize: 10 }} onClick={() => handleOpenInBlender(p.slug)}>
                            Blender&apos;da Aç
                          </button>
                          {p.glb_url && (
                            <button className="hud-btn active" style={{ padding: "5px 7px", fontSize: 10 }} onClick={() => openRemoteGlbInViewer(p.glb_url, p.glb_file)}>
                              3D İncele
                            </button>
                          )}
                          {zipHref && (
                            <a className="hud-btn" style={{ padding: "5px 7px", fontSize: 10, textDecoration: "none" }} href={zipHref} download>
                              ZIP
                            </a>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        )}

        {tab === "omni" && (
          <div className="scroll-thin" style={{ flex: 1, minHeight: 0, minWidth: 0, overflowY: isMobileLayout ? "auto" : "hidden", display: "grid", gridTemplateColumns: isMobileLayout ? "minmax(0, 1fr)" : "390px minmax(0, 1fr)", gap: 12 }}>
            <div className="scroll-thin" style={{ display: "flex", flexDirection: "column", gap: 8, overflowY: "auto", padding: 12, borderRadius: 8, border: "1px solid var(--border-hud)", background: "rgba(6, 15, 25, 0.72)" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                <div className="hud-title"><Zap size={13} /> VECTOR-APEX OMNI AGENT</div>
                <div style={{ display: "flex", gap: 5 }}>
                  <button
                    className="hud-btn emerald"
                    style={{ padding: "4px 8px", fontSize: 10 }}
                    onClick={() => {
                      const tok = encodeURIComponent(getStoredToken() || "");
                      setOmniPreviewUrl(`${getApiUrl("/api/omni/showcase/strada")}${tok ? `?token=${tok}` : ""}`);
                    }}
                  >
                    ▶ Strada GT
                  </button>
                  <button
                    className="hud-btn active"
                    style={{ padding: "4px 8px", fontSize: 10 }}
                    onClick={() => {
                      const tok = encodeURIComponent(getStoredToken() || "");
                      setOmniPreviewUrl(`${getApiUrl("/api/omni/showcase/human")}${tok ? `?token=${tok}` : ""}`);
                    }}
                  >
                    ▶ İnsan Stüdyosu
                  </button>
                </div>
              </div>
              <div style={{ fontSize: 11, color: "#94a3b8", lineHeight: 1.45 }}>
                Otonom Astra Döngüsü: 4-Kanal PBR Doku → Opsiyonel Neural 3D + Draco LOD → Çok Turlu Kod &amp; Doğrulama → Auto-Checkpoint/Rollback → .ZIP Paket.
              </div>
              <select className="hud-input" style={{ padding: "6px 8px", fontSize: 11 }} value={omniGenre} onChange={(e) => setOmniGenre(e.target.value)}>
                <option value="alpine_racing">Alpine-to-Coast Yarış (Strada-Grade)</option>
                <option value="cyberpunk_city">Cyberpunk Açık Dünya Şehir</option>
                <option value="tactical_fps">Taktik 3D FPS Arena</option>
                <option value="action_rpg">Action RPG Dövüş</option>
                <option value="custom">Serbest Özel 3D Proje</option>
              </select>
              <textarea
                className="hud-input"
                rows={4}
                style={{ width: "100%", resize: "vertical", padding: 9, fontSize: 11.5 }}
                value={omniPrompt}
                onChange={(e) => setOmniPrompt(e.target.value)}
              />
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
                <select className="hud-input" style={{ width: "auto", padding: "5px 8px", fontSize: 11 }} value={omniRounds} onChange={(e) => setOmniRounds(Number(e.target.value))}>
                  <option value={2}>2 Tur (Hızlı)</option>
                  <option value={4}>4 Tur (Dengeli)</option>
                  <option value={8}>8 Tur (Derin Cila)</option>
                  <option value={10}>10 Tur (Persistent)</option>
                </select>
                <select className="hud-input" style={{ width: "auto", padding: "5px 8px", fontSize: 11 }} value={omniTier} onChange={(e) => setOmniTier(e.target.value)}>
                  <option value="multimodel">🔥 Multi-Model 3D (Çevre + Kokpit + Shader)</option>
                  <option value="free">0 TL (vector-apex-code)</option>
                  <option value="flagship">VIP Flagship (Astra/Fable)</option>
                </select>
                <label style={{ display: "inline-flex", alignItems: "center", gap: 5, fontSize: 10.5, color: "#cbd5e1" }}>
                  <input type="checkbox" checked={omniGen3D} onChange={(e) => setOmniGen3D(e.target.checked)} />
                  Neural 3D + Draco
                </label>
              </div>
              <button className={`hud-btn ${omniJob?.status === "running" ? "danger" : "active"}`} style={{ padding: "8px 12px", fontSize: 11.5 }} onClick={handleStartOmni}>
                {omniJob?.status === "running" ? <><Square size={12} /> Otonom İnşayı Durdur</> : <><Zap size={12} /> Otonom Omni İnşayı Başlat</>}
              </button>

              {omniJob && (
                <div style={{ padding: 8, borderRadius: 6, background: "rgba(0,0,0,0.45)", border: "1px solid var(--border-hud)", display: "flex", flexDirection: "column", gap: 5 }}>
                  <div className="mono" style={{ display: "flex", justifyContent: "space-between", fontSize: 10.5, color: "var(--cyan)" }}>
                    <span>Durum: {omniJob.status} ({omniJob.phase})</span>
                    <span>Skor: {omniJob.best_score || 0}/10</span>
                  </div>
                  <div className="mono scroll-thin" style={{ maxHeight: 135, overflowY: "auto", fontSize: 10, color: "#94a3b8", lineHeight: 1.45 }}>
                    {(omniJob.logs || []).map((l, idx) => <div key={idx}>{l}</div>)}
                  </div>
                  {omniJob.zip_url && (
                    <a
                      className="hud-btn emerald"
                      style={{ textDecoration: "none", justifyContent: "center", padding: "5px 8px", fontSize: 11 }}
                      href={`${getApiUrl(omniJob.zip_url)}?token=${encodeURIComponent(getStoredToken() || "")}`}
                    >
                      <Package size={12} /> Tam Proje Paketi (.ZIP) İndir
                    </a>
                  )}
                </div>
              )}

              {omniProjects.length > 0 && (
                <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                  <div className="hud-title" style={{ fontSize: 10 }}>KAYITLI OMNI PROJELERİ ({omniProjects.length})</div>
                  {omniProjects.slice(0, 6).map((p) => {
                    const tok = encodeURIComponent(getStoredToken() || "");
                    return (
                      <div key={p.slug} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6, padding: "5px 7px", borderRadius: 5, background: "rgba(255,255,255,0.03)", border: "1px solid var(--border-hud)" }}>
                        <div className="mono" style={{ fontSize: 10, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                          {p.slug} · <span style={{ color: "var(--cyan)" }}>{p.best_score}/10</span>
                        </div>
                        <div style={{ display: "flex", gap: 4, flexShrink: 0 }}>
                          <button className="hud-btn active" style={{ padding: "2px 6px", fontSize: 9.5 }} onClick={() => setOmniPreviewUrl(`${getApiUrl(p.play_url)}?token=${tok}`)}>
                            Oyna
                          </button>
                          <a className="hud-btn" style={{ padding: "2px 6px", fontSize: 9.5, textDecoration: "none" }} href={`${getApiUrl(p.zip_url)}?token=${tok}`}>
                            ZIP
                          </a>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            <div style={{ display: "flex", flexDirection: "column", minHeight: 0, borderRadius: 8, border: "1px solid var(--border-hud)", overflow: "hidden", background: "#020617" }}>
              <div className="mono" style={{ padding: "6px 10px", fontSize: 10.5, color: "var(--cyan)", background: "rgba(6,15,25,0.9)", borderBottom: "1px solid var(--border-hud)", display: "flex", justifyContent: "space-between" }}>
                <span>CANLI OMNI OYUN &amp; BENCHMARK SAHNESİ</span>
                {omniPreviewUrl && <a href={omniPreviewUrl} target="_blank" rel="noreferrer" style={{ color: "#38bdf8", textDecoration: "none" }}>Yeni Sekmede Aç ↗</a>}
              </div>
              {omniPreviewUrl ? (
                <iframe title="Omni Live Play" src={omniPreviewUrl} style={{ flex: 1, width: "100%", border: "none" }} />
              ) : (
                <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 10, color: "#64748b", fontSize: 12 }}>
                  <div>Soldan Otonom Omni İnşayı başlat veya "▶ Strada Apex GT Oyna" ile benchmark'ı hemen test et.</div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
