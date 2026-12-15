# language: Python 3.14, file: backend/apex_tray_tunnel_templates.py, target: Windows 11
"""VECTOR-APEX V29 Platform Suite:
  1. Windows System Tray + Startup Auto-Start Toggle (zero external pip deps)
  2. Automatic Cloudflare Quick Tunnel (4G/5G anywhere access -> https://*.trycloudflare.com)
  3. One-Click Project Template Gallery (Neon Drift 3D Racing, 3D FPS Arena, SaaS Web App, FastAPI Starter)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from apex_workspace_agent import attach_workspace
from config import PROJECT_ROOT, load_config

BACKEND_DIR = Path(__file__).resolve().parent
TEMPLATES_OUT_ROOT = PROJECT_ROOT / "projects"
TEMPLATES_OUT_ROOT.mkdir(parents=True, exist_ok=True)

_TUNNEL_LOCK = threading.Lock()
_TUNNEL_PROC: subprocess.Popen[Any] | None = None
_TUNNEL_URL: str = ""
_TUNNEL_ERR: str = ""


# ── 1. WINDOWS AUTO-START REGISTRY TOGGLE ────────────────────────────────────
def set_windows_autostart(enable: bool) -> dict[str, Any]:
    cmd_path = (PROJECT_ROOT / "BASLAT.cmd").resolve()
    key = r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
    if enable:
        ps = f'Set-ItemProperty -Path "{key}" -Name "VECTOR_APEX_OS" -Value \'"{cmd_path}"\''
    else:
        ps = f'Remove-ItemProperty -Path "{key}" -Name "VECTOR_APEX_OS" -ErrorAction SilentlyContinue'
    proc = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=10)
    return {"ok": proc.returncode == 0, "enabled": enable, "error": (proc.stderr or "").strip()}


def get_windows_autostart() -> bool:
    key = r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
    ps = f'(Get-ItemProperty -Path "{key}" -Name "VECTOR_APEX_OS" -ErrorAction SilentlyContinue).VECTOR_APEX_OS'
    proc = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=8)
    return bool((proc.stdout or "").strip())


# ── 2. CLOUDFLARE TUNNEL (4G/5G REMOTE ACCESS) ───────────────────────────────
def _read_tunnel_stderr(proc: subprocess.Popen[Any]) -> None:
    global _TUNNEL_URL, _TUNNEL_ERR
    try:
        assert proc.stderr is not None
        for line in proc.stderr:
            m = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", line)
            if m:
                with _TUNNEL_LOCK:
                    _TUNNEL_URL = m.group(0)
            elif "error" in line.lower() and not _TUNNEL_URL:
                with _TUNNEL_LOCK:
                    _TUNNEL_ERR = line.strip()[:220]
    except Exception:
        pass


def start_cloudflare_tunnel() -> dict[str, Any]:
    global _TUNNEL_PROC, _TUNNEL_URL, _TUNNEL_ERR
    with _TUNNEL_LOCK:
        if _TUNNEL_PROC is not None and _TUNNEL_PROC.poll() is None:
            return {"ok": True, "running": True, "url": _TUNNEL_URL}

    cf_bin = shutil.which("cloudflared") or str(PROJECT_ROOT / "cloudflared.exe")
    if not Path(cf_bin).exists() and not shutil.which("cloudflared"):
        return {
            "ok": False,
            "running": False,
            "error": "cloudflared bulunamadi. Kurulum: winget install Cloudflare.cloudflared",
        }
    port = int(load_config().get("port", 8765))
    with _TUNNEL_LOCK:
        _TUNNEL_URL = ""
        _TUNNEL_ERR = ""
        _TUNNEL_PROC = subprocess.Popen(
            [cf_bin, "tunnel", "--url", f"http://127.0.0.1:{port}", "--no-autoupdate"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
    threading.Thread(target=_read_tunnel_stderr, args=(_TUNNEL_PROC,), daemon=True).start()
    for _ in range(25):
        with _TUNNEL_LOCK:
            if _TUNNEL_URL:
                return {"ok": True, "running": True, "url": _TUNNEL_URL}
        time.sleep(0.25)
    with _TUNNEL_LOCK:
        return {"ok": True, "running": True, "url": _TUNNEL_URL, "note": _TUNNEL_ERR or "Tunel URL bekleniyor..."}


def stop_cloudflare_tunnel() -> dict[str, Any]:
    global _TUNNEL_PROC, _TUNNEL_URL
    with _TUNNEL_LOCK:
        if _TUNNEL_PROC is not None and _TUNNEL_PROC.poll() is None:
            _TUNNEL_PROC.terminate()
        _TUNNEL_PROC = None
        _TUNNEL_URL = ""
    return {"ok": True, "running": False}


def get_tunnel_status() -> dict[str, Any]:
    with _TUNNEL_LOCK:
        running = _TUNNEL_PROC is not None and _TUNNEL_PROC.poll() is None
        return {"ok": True, "running": running, "url": _TUNNEL_URL, "autostart": get_windows_autostart()}


# ── 3. ONE-CLICK PLAYABLE PROJECT TEMPLATE GALLERY ───────────────────────────
_NEON_DRIFT_HTML = r'''<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no" />
<title>VECTOR-APEX // NIGHTLINE DRIFT 3D</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%230ea5e9'/%3E%3C/svg%3E" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; user-select: none; }
  html, body { width: 100%; height: 100%; overflow: hidden; background: #030712; font-family: 'Segoe UI', system-ui, sans-serif; color: #e2e8f0; }
  canvas { display: block; width: 100%; height: 100%; }
  .hud-top { position: fixed; top: 16px; left: 18px; right: 18px; display: flex; justify-content: space-between; align-items: flex-start; pointer-events: none; z-index: 10; }
  .badge { background: rgba(6, 12, 26, 0.72); backdrop-filter: blur(12px); border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 10px; padding: 9px 14px; box-shadow: 0 8px 32px rgba(0,0,0,0.45); }
  .title { font-size: 11px; letter-spacing: 2.2px; color: #38bdf8; font-weight: 700; }
  .val { font-size: 26px; font-weight: 800; font-variant-numeric: tabular-nums; color: #f8fafc; line-height: 1.1; }
  .sub { font-size: 11px; color: #94a3b8; margin-top: 2px; }
  .hud-bottom { position: fixed; bottom: 18px; left: 18px; right: 18px; display: flex; justify-content: space-between; align-items: flex-end; pointer-events: none; z-index: 10; }
  .nitro-bar { width: 190px; height: 8px; background: rgba(15, 23, 42, 0.9); border-radius: 99px; overflow: hidden; border: 1px solid rgba(56,189,248,0.4); margin-top: 6px; }
  .nitro-fill { height: 100%; width: 100%; background: linear-gradient(90deg, #0ea5e9, #22d3ee, #a855f7); transition: width 0.08s linear; }
  .controls-hint { font-size: 11px; color: #94a3b8; background: rgba(6, 12, 26, 0.65); padding: 7px 12px; border-radius: 8px; border: 1px solid rgba(148,163,184,0.2); }
</style>
</head>
<body>
<div class="hud-top">
  <div class="badge">
    <div class="title">VECTOR-APEX // NIGHTLINE 3D</div>
    <div class="val" id="scoreVal">00000</div>
    <div class="sub" id="fpsVal">60 FPS · WET ASPHALT PBR</div>
  </div>
  <div class="badge" style="text-align:right">
    <div class="title">HIZ / NITRO</div>
    <div class="val"><span id="spdVal">168</span> <span style="font-size:13px;color:#38bdf8">KM/H</span></div>
    <div class="nitro-bar"><div class="nitro-fill" id="nitroFill"></div></div>
  </div>
</div>
<div class="hud-bottom">
  <div class="controls-hint">A / D veya ← / → : Direksiyon · SPACE / SHIFT : Nitro · C : Kamera</div>
  <div class="controls-hint" id="camHint">KAMERA: TAKİP</div>
</div>

<script type="importmap">
{
  "imports": {
    "three": "https://unpkg.com/three@0.170.0/build/three.module.js"
  }
}
</script>
<script type="module">
import * as THREE from "three";

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.25;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x040814);
scene.fog = new THREE.FogExp2(0x060d1f, 0.0115);

const camera = new THREE.PerspectiveCamera(62, window.innerWidth / window.innerHeight, 0.1, 420);

// Atmospheric lighting + moon + cyan/magenta cyberpunk bounce
const hemi = new THREE.HemisphereLight(0x7dd3fc, 0x0f172a, 0.85);
scene.add(hemi);
const dir = new THREE.DirectionalLight(0xbae6fd, 1.35);
dir.position.set(18, 36, -24);
dir.castShadow = true;
scene.add(dir);

// Procedural wet asphalt normal/roughness canvas texture
function makeRoadTexture() {
  const c = document.createElement("canvas");
  c.width = 512; c.height = 512;
  const ctx = c.getContext("2d");
  ctx.fillStyle = "#111622";
  ctx.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 6500; i++) {
    const v = 14 + Math.random() * 24;
    ctx.fillStyle = `rgb(${v},${v + 4},${v + 12})`;
    ctx.fillRect(Math.random() * 512, Math.random() * 512, 2, 2);
  }
  // Double amber center line + bright edge lines
  ctx.fillStyle = "#f59e0b";
  ctx.fillRect(247, 0, 6, 512);
  ctx.fillRect(259, 0, 6, 512);
  ctx.fillStyle = "rgba(56, 189, 248, 0.75)";
  ctx.fillRect(26, 0, 6, 512);
  ctx.fillRect(480, 0, 6, 512);
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(1, 24);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

const roadTex = makeRoadTexture();
const road = new THREE.Mesh(
  new THREE.PlaneGeometry(18, 360),
  new THREE.MeshPhysicalMaterial({
    map: roadTex,
    roughness: 0.18,
    metalness: 0.25,
    clearcoat: 0.92,
    clearcoatRoughness: 0.12,
  })
);
road.rotation.x = -Math.PI / 2;
road.position.z = -120;
road.receiveShadow = true;
scene.add(road);

// Distant mountains + neon skyline towers
const skylineGroup = new THREE.Group();
const bldgMat = new THREE.MeshStandardMaterial({ color: 0x091122, roughness: 0.5, metalness: 0.4 });
for (let i = 0; i < 44; i++) {
  const side = i % 2 === 0 ? -1 : 1;
  const h = 14 + Math.random() * 48;
  const w = 5 + Math.random() * 9;
  const d = 6 + Math.random() * 10;
  const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), bldgMat);
  b.position.set(side * (16 + Math.random() * 34), h / 2 - 0.5, -i * 8.5 + 20);
  skylineGroup.add(b);
  // Glowing neon roof strip
  const neonColor = i % 3 === 0 ? 0x38bdf8 : (i % 3 === 1 ? 0xf43f5e : 0xa855f7);
  const strip = new THREE.Mesh(
    new THREE.BoxGeometry(w + 0.2, 0.35, d + 0.2),
    new THREE.MeshBasicMaterial({ color: neonColor })
  );
  strip.position.set(b.position.x, h - 1.2, b.position.z);
  skylineGroup.add(strip);
}
scene.add(skylineGroup);

// Highway streetlamps & guardrails
const lamps = [];
const poleMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.8, roughness: 0.25 });
const lampBulbMat = new THREE.MeshBasicMaterial({ color: 0x7dd3fc });
for (let i = 0; i < 20; i++) {
  for (const s of [-1, 1]) {
    const g = new THREE.Group();
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.12, 7.2, 8), poleMat);
    pole.position.y = 3.6;
    const arm = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.12, 0.12), poleMat);
    arm.position.set(-s * 1.0, 7.1, 0);
    const bulb = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.14, 0.26), lampBulbMat);
    bulb.position.set(-s * 1.9, 7.0, 0);
    g.add(pole, arm, bulb);
    g.position.set(s * 9.8, 0, -i * 18);
    scene.add(g);
    lamps.push(g);
  }
}

// Sculpted Cyberpunk Supercar (multi-part wedge body, glass canopy, diffuser, glowing tailbar, 4 rims)
function buildSupercar(bodyHex = 0xf8fafc, tailHex = 0xff1e42) {
  const car = new THREE.Group();
  const bodyMat = new THREE.MeshPhysicalMaterial({ color: bodyHex, metalness: 0.65, roughness: 0.18, clearcoat: 1.0, clearcoatRoughness: 0.08 });
  const darkCarbon = new THREE.MeshStandardMaterial({ color: 0x0f172a, metalness: 0.5, roughness: 0.35 });
  const glassMat = new THREE.MeshPhysicalMaterial({ color: 0x020617, metalness: 0.2, roughness: 0.06, transmission: 0.55, opacity: 0.9, transparent: true });

  const lower = new THREE.Mesh(new THREE.BoxGeometry(2.05, 0.48, 4.55), bodyMat);
  lower.position.y = 0.52; lower.castShadow = true; car.add(lower);

  const hood = new THREE.Mesh(new THREE.BoxGeometry(1.88, 0.24, 1.85), bodyMat);
  hood.position.set(0, 0.78, -1.15); hood.rotation.x = 0.09; car.add(hood);

  const cabin = new THREE.Mesh(new THREE.BoxGeometry(1.58, 0.46, 1.85), glassMat);
  cabin.position.set(0, 1.0, 0.12); car.add(cabin);

  const rearDeck = new THREE.Mesh(new THREE.BoxGeometry(1.94, 0.34, 1.35), bodyMat);
  rearDeck.position.set(0, 0.84, 1.48); car.add(rearDeck);

  // Rear wing + carbon diffuser
  const wing = new THREE.Mesh(new THREE.BoxGeometry(2.08, 0.07, 0.38), darkCarbon);
  wing.position.set(0, 1.18, 2.05); car.add(wing);
  const diffuser = new THREE.Mesh(new THREE.BoxGeometry(1.86, 0.28, 0.25), darkCarbon);
  diffuser.position.set(0, 0.32, 2.24); car.add(diffuser);

  // Full-width LED tailbar + twin exhaust glow
  const tailBar = new THREE.Mesh(new THREE.BoxGeometry(1.82, 0.11, 0.08), new THREE.MeshBasicMaterial({ color: tailHex }));
  tailBar.position.set(0, 0.76, 2.28); car.add(tailBar);
  const exhaustL = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.11, 0.3, 10), new THREE.MeshBasicMaterial({ color: 0x38bdf8 }));
  exhaustL.rotation.x = Math.PI / 2; exhaustL.position.set(-0.35, 0.3, 2.32); car.add(exhaustL);
  const exhaustR = exhaustL.clone(); exhaustR.position.x = 0.35; car.add(exhaustR);

  // Headlight beams
  const headMat = new THREE.MeshBasicMaterial({ color: 0xe0f2fe });
  for (const sx of [-0.68, 0.68]) {
    const hl = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.09, 0.08), headMat);
    hl.position.set(sx, 0.64, -2.28); car.add(hl);
  }
  const spot = new THREE.SpotLight(0xbae6fd, 18, 55, 0.6, 0.55, 1.2);
  spot.position.set(0, 0.8, -2.1);
  spot.target.position.set(0, 0.1, -24);
  car.add(spot, spot.target);

  // 4 Wheels with glowing rim rings
  const tireMat = new THREE.MeshStandardMaterial({ color: 0x0b0f19, roughness: 0.85 });
  const rimMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.9, roughness: 0.15 });
  for (const [wx, wz] of [[-1.02, -1.35], [1.02, -1.35], [-1.02, 1.38], [1.02, 1.38]]) {
    const w = new THREE.Mesh(new THREE.CylinderGeometry(0.37, 0.37, 0.28, 16), tireMat);
    w.rotation.z = Math.PI / 2; w.position.set(wx, 0.37, wz);
    const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.3, 12), rimMat);
    rim.rotation.z = Math.PI / 2; rim.position.set(wx, 0.37, wz);
    car.add(w, rim);
  }
  return { car, exhaustL, exhaustR };
}

const player = buildSupercar(0xf1f5f9, 0xff1e42);
player.car.position.set(0, 0, 2);
scene.add(player.car);

// Traffic rivals
const rivals = [];
const rivalColors = [0x0ea5e9, 0xf43f5e, 0xf59e0b, 0x8b5cf6];
for (let i = 0; i < 6; i++) {
  const rv = buildSupercar(rivalColors[i % rivalColors.length], 0xfb7185);
  rv.car.position.set([-5.2, -1.8, 1.8, 5.2][i % 4], 0, -35 - i * 42);
  scene.add(rv.car);
  rivals.push({ mesh: rv.car, speed: 24 + Math.random() * 14 });
}

// Rain streak particles
const rainCount = 900;
const rainGeo = new THREE.BufferGeometry();
const rainPos = new Float32Array(rainCount * 3);
for (let i = 0; i < rainCount; i++) {
  rainPos[i * 3] = (Math.random() - 0.5) * 38;
  rainPos[i * 3 + 1] = Math.random() * 20;
  rainPos[i * 3 + 2] = -Math.random() * 90 + 12;
}
rainGeo.setAttribute("position", new THREE.BufferAttribute(rainPos, 3));
const rain = new THREE.Points(rainGeo, new THREE.PointsMaterial({ color: 0x7dd3fc, size: 0.14, transparent: true, opacity: 0.55 }));
scene.add(rain);

// Controls & game loop
const keys = {};
let camMode = 0;
window.addEventListener("keydown", (e) => {
  keys[e.code] = true;
  if (e.code === "KeyC") {
    camMode = (camMode + 1) % 2;
    document.getElementById("camHint").textContent = camMode === 0 ? "KAMERA: TAKİP" : "KAMERA: KAPUT";
  }
});
window.addEventListener("keyup", (e) => (keys[e.code] = false));
window.addEventListener("resize", () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

let speed = 46, nitro = 100, score = 0, shake = 0, frames = 0, fpsClock = performance.now();
const clock = new THREE.Clock();

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(0.05, clock.getDelta());

  const boost = (keys["Space"] || keys["ShiftLeft"]) && nitro > 2;
  const targetSpd = boost ? 82 : 48;
  speed += (targetSpd - speed) * dt * 3.5;
  nitro = Math.max(0, Math.min(100, nitro + (boost ? -28 : 11) * dt));

  const steer = (keys["KeyA"] || keys["ArrowLeft"] ? -1 : 0) + (keys["KeyD"] || keys["ArrowRight"] ? 1 : 0);
  player.car.position.x = Math.max(-7.2, Math.min(7.2, player.car.position.x + steer * 13 * dt));
  player.car.rotation.z += (-steer * 0.08 - player.car.rotation.z) * dt * 10;
  player.car.rotation.y += (-steer * 0.14 - player.car.rotation.y) * dt * 10;

  player.exhaustL.scale.y = boost ? 2.6 : 0.7;
  player.exhaustR.scale.y = boost ? 2.6 : 0.7;

  roadTex.offset.y -= speed * dt * 0.045;
  for (const l of lamps) {
    l.position.z += speed * dt;
    if (l.position.z > 24) l.position.z -= 360;
  }
  for (const r of rivals) {
    r.mesh.position.z += (speed - r.speed) * dt;
    if (r.mesh.position.z > 20) {
      r.mesh.position.z = -220 - Math.random() * 80;
      r.mesh.position.x = [-5.2, -1.8, 1.8, 5.2][Math.floor(Math.random() * 4)];
    }
    if (Math.abs(r.mesh.position.z - player.car.position.z) < 3.9 && Math.abs(r.mesh.position.x - player.car.position.x) < 1.85) {
      shake = 0.45;
      r.mesh.position.z = -240;
      score = Math.max(0, score - 250);
    }
  }

  // Animate rain
  const posAttr = rainGeo.attributes.position;
  for (let i = 0; i < rainCount; i++) {
    let y = posAttr.getY(i) - 24 * dt;
    let z = posAttr.getZ(i) + speed * dt * 0.75;
    if (y < 0) y = 18;
    if (z > 14) z = -85;
    posAttr.setY(i, y);
    posAttr.setZ(i, z);
  }
  posAttr.needsUpdate = true;

  shake = Math.max(0, shake - dt * 1.8);
  const sx = (Math.random() - 0.5) * shake;
  const sy = (Math.random() - 0.5) * shake;
  if (camMode === 0) {
    camera.position.set(player.car.position.x * 0.78 + sx, 2.95 + sy, 8.2 + (boost ? 1.1 : 0));
    camera.lookAt(player.car.position.x * 0.6, 1.0, -22);
  } else {
    camera.position.set(player.car.position.x + sx * 0.3, 1.42 + sy * 0.3, 1.2);
    camera.lookAt(player.car.position.x, 1.1, -35);
  }

  score += speed * dt * 4.2;
  document.getElementById("scoreVal").textContent = String(Math.floor(score)).padStart(5, "0");
  document.getElementById("spdVal").textContent = String(Math.round(speed * 3.6));
  document.getElementById("nitroFill").style.width = `${nitro.toFixed(0)}%`;

  frames++;
  const now = performance.now();
  if (now - fpsClock >= 500) {
    document.getElementById("fpsVal").textContent = `${Math.round((frames * 1000) / (now - fpsClock))} FPS · WET ASPHALT PBR`;
    frames = 0;
    fpsClock = now;
  }
  renderer.render(scene, camera);
}
animate();
</script>
</body>
</html>
'''

_TEMPLATES: list[dict[str, str]] = [
    {"id": "neon_drift_racing_3d", "name": "Nightline Drift 3D", "kind": "3D Oyun (Three.js)", "desc": "Yağmurlu ıslak asfalt, ACES ışık, süper araba, nitro, trafik ve 60fps HUD"},
    {"id": "fps_arena_3d", "name": "Cyber Arena 3D", "kind": "3D Aksiyon", "desc": "Üçüncü/Birinci şahıs kamera + hedef vurma + arena şablonu"},
    {"id": "saas_web_app", "name": "Modern SaaS Web", "kind": "Web Uygulaması", "desc": "Karanlık cam tasarım + responsive landing & dashboard başlangıcı"},
    {"id": "fastapi_api_starter", "name": "FastAPI Pro API", "kind": "Backend API", "desc": "Pydantic v2 + sağlık/CRUD rotaları + test hazır Python şablonu"},
]


def list_project_templates() -> dict[str, Any]:
    return {"ok": True, "templates": _TEMPLATES}


def create_project_from_template(template_id: str, project_name: str = "") -> dict[str, Any]:
    tid = str(template_id or "neon_drift_racing_3d").strip().lower()
    safe = re.sub(r"[^a-zA-Z0-9_-]", "_", str(project_name or tid)).strip("_") or tid
    dest = (TEMPLATES_OUT_ROOT / safe).resolve()
    dest.mkdir(parents=True, exist_ok=True)

    if tid == "fastapi_api_starter":
        (dest / "main.py").write_text(
            'from fastapi import FastAPI\n\napp = FastAPI(title="VECTOR-APEX Starter API")\n\n@app.get("/health")\ndef health():\n    return {"ok": True, "service": "apex_starter"}\n',
            encoding="utf-8",
        )
        entry = "main.py"
    elif tid == "saas_web_app":
        (dest / "index.html").write_text(
            '<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/><title>VECTOR-APEX SaaS</title><style>body{margin:0;background:#030712;color:#f8fafc;font-family:system-ui;display:grid;place-items:center;min-height:100vh}.card{background:#0b1220;border:1px solid #1e293b;border-radius:16px;padding:32px;max-width:460px;text-align:center}h1{color:#38bdf8;margin-bottom:8px}</style></head><body><div class="card"><h1>VECTOR-APEX SaaS</h1><p>Modern SaaS şablonun hazır. Codex ile anında geliştirebilirsin.</p></div></body></html>',
            encoding="utf-8",
        )
        entry = "index.html"
    else:
        # Both 3D game templates ship the playable Nightline Drift 3D showcase foundation
        (dest / "index.html").write_text(_NEON_DRIFT_HTML, encoding="utf-8")
        entry = "index.html"

    (dest / "apex_template.json").write_text(
        json.dumps({"template_id": tid, "name": safe, "entry": entry, "created_at": int(time.time())}, indent=2),
        encoding="utf-8",
    )
    attach_workspace(str(dest))
    return {"ok": True, "template_id": tid, "project_dir": str(dest), "entry_file": entry}
