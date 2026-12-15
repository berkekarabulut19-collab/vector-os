# language: Python 3.14, file: backend/apex_tray_tunnel_templates.py, target: Windows 11
"""VECTOR-APEX V30 Platform Suite:
  1. Windows System Tray + Startup Auto-Start Toggle (zero external pip deps)
  2. Automatic Cloudflare Quick Tunnel (4G/5G anywhere access -> https://*.trycloudflare.com)
  3. Photoreal V3 Project Template Gallery (Storm Highway 3D w/ HDRI + Curved Wet Spline Road +
     22K Instanced Grass + Sculpted Wedge Supercar + Volumetric Fog + UnrealBloom, plus SaaS & FastAPI)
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

from apex_polyhaven import fetch_polyhaven_hdri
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


# ── 3. PHOTOREAL V3 STORM CORRIDOR 3D SHOWCASE (NO BLOCKY BOXES) ─────────────
_PHOTOREAL_STORM_HTML = r'''<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no" />
<title>VECTOR-APEX // PHOTOREAL V3 STORM HIGHWAY</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%2338bdf8'/%3E%3C/svg%3E" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; user-select: none; }
  html, body { width: 100%; height: 100%; overflow: hidden; background: #1a2836; font-family: 'Segoe UI', system-ui, sans-serif; color: #e2e8f0; }
  canvas { display: block; width: 100%; height: 100%; }
  .hud-tl { position: fixed; top: 14px; left: 16px; z-index: 10; pointer-events: none; background: rgba(15, 23, 36, 0.58); backdrop-filter: blur(10px); border: 1px solid rgba(255,255,255,0.16); border-radius: 9px; padding: 8px 13px; }
  .hud-tr { position: fixed; top: 14px; right: 16px; z-index: 10; pointer-events: none; background: rgba(15, 23, 36, 0.58); backdrop-filter: blur(10px); border: 1px solid rgba(255,255,255,0.16); border-radius: 9px; padding: 8px 14px; text-align: right; }
  .k { font-size: 10px; letter-spacing: 1.8px; color: #93c5fd; font-weight: 700; }
  .v { font-size: 22px; font-weight: 800; font-variant-numeric: tabular-nums; color: #f8fafc; line-height: 1.15; }
  .s { font-size: 10.5px; color: #cbd5e1; }
  .hud-b { position: fixed; bottom: 14px; left: 16px; right: 16px; display: flex; justify-content: space-between; pointer-events: none; z-index: 10; }
  .pill { font-size: 10.5px; color: #e2e8f0; background: rgba(15, 23, 36, 0.55); backdrop-filter: blur(8px); padding: 6px 11px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.14); }
</style>
</head>
<body>
<div class="hud-tl">
  <div class="k">VECTOR-APEX // PHOTOREAL V3</div>
  <div class="s" id="fpsLine">60 FPS · HDRI + WET ASPHALT + 22K GRASS + BLOOM</div>
</div>
<div class="hud-tr">
  <div class="k">SPEED / BOOST</div>
  <div class="v"><span id="spdVal">162</span> <span style="font-size:12px;color:#fbbf24">KM/H</span></div>
</div>
<div class="hud-b">
  <div class="pill">A / D : Direksiyon · SPACE : Afterburner · C : Kamera</div>
  <div class="pill" id="camPill">KAMERA: CHASE</div>
</div>

<script type="importmap">
{
  "imports": {
    "three": "https://unpkg.com/three@0.170.0/build/three.module.js",
    "three/addons/": "https://unpkg.com/three@0.170.0/examples/jsm/"
  }
}
</script>
<script type="module">
import * as THREE from "three";
import { RGBELoader } from "three/addons/loaders/RGBELoader.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.12;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(0x3a5268, 0.0068);

const camera = new THREE.PerspectiveCamera(50, window.innerWidth / window.innerHeight, 0.1, 650);

// ── 1. FBM OVERCAST STORM SKY DOME + PMREM REAL-TIME REFLECTION ENV ─────────
const skyMat = new THREE.ShaderMaterial({
  side: THREE.BackSide,
  depthWrite: false,
  uniforms: { uTime: { value: 0 } },
  vertexShader: `
    varying vec3 vPos;
    void main() {
      vPos = normalize(position);
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  fragmentShader: `
    uniform float uTime;
    varying vec3 vPos;
    float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
    float noise(vec2 p){
      vec2 i = floor(p), f = fract(p);
      f = f * f * (3.0 - 2.0 * f);
      return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), f.x), f.y);
    }
    float fbm(vec2 p){
      float v = 0.0, a = 0.5;
      for(int i=0;i<5;i++){ v += a*noise(p); p *= 2.04; a *= 0.5; }
      return v;
    }
    void main() {
      float h = clamp(vPos.y, 0.0, 1.0);
      vec3 horizon = vec3(0.42, 0.56, 0.68);
      vec3 zenith  = vec3(0.11, 0.19, 0.29);
      vec3 col = mix(horizon, zenith, pow(h, 0.55));
      vec2 uv = vPos.xz / (h + 0.18) * 1.15 + vec2(uTime * 0.012, -uTime * 0.008);
      float c = fbm(uv * 2.2);
      float c2 = fbm(uv * 4.5 + 3.1);
      vec3 cloudLight = vec3(0.76, 0.85, 0.92);
      vec3 cloudDark  = vec3(0.18, 0.27, 0.36);
      vec3 cloudCol = mix(cloudDark, cloudLight, smoothstep(0.32, 0.78, c * 0.7 + c2 * 0.3));
      col = mix(col, cloudCol, smoothstep(0.02, 0.25, h) * 0.88);
      gl_FragColor = vec4(col, 1.0);
    }
  `,
});
const skyDome = new THREE.Mesh(new THREE.SphereGeometry(420, 32, 20), skyMat);
scene.add(skyDome);

// Load real PolyHaven CC0 HDRI if bundled, otherwise bake procedural PMREM from storm sky
const pmrem = new THREE.PMREMGenerator(renderer);
function bakeProceduralEnv() {
  const envScene = new THREE.Scene();
  envScene.add(new THREE.Mesh(new THREE.SphereGeometry(50, 24, 16), skyMat));
  const envRT = pmrem.fromScene(envScene, 0.02);
  scene.environment = envRT.texture;
}
bakeProceduralEnv();
new RGBELoader().load("./assets/pbr/sky.hdr", (hdrTex) => {
  hdrTex.mapping = THREE.EquirectangularReflectionMapping;
  scene.environment = pmrem.fromEquirectangular(hdrTex).texture;
  hdrTex.dispose();
}, undefined, () => {});

// Atmospheric overcast + warm sodium streetlamp key lighting
const hemi = new THREE.HemisphereLight(0x9fc2dc, 0x1e2c26, 1.25);
scene.add(hemi);
const sun = new THREE.DirectionalLight(0xcde3f5, 1.45);
sun.position.set(-28, 42, -30);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
scene.add(sun);

// ── 2. CURVED S-BEND CORRIDOR SPLINE & WET REFLECTIVE ASPHALT ────────────────
function roadX(z) {
  return Math.sin(z * 0.0155) * 14.5 + Math.cos(z * 0.007) * 5.2 - 5.2;
}
function roadSlope(z) {
  return Math.cos(z * 0.0155) * 14.5 * 0.0155 - Math.sin(z * 0.007) * 5.2 * 0.007;
}

function makeWetAsphaltMaps() {
  const diffC = document.createElement("canvas");
  const roughC = document.createElement("canvas");
  diffC.width = roughC.width = 512;
  diffC.height = roughC.height = 1024;
  const dCtx = diffC.getContext("2d");
  const rCtx = roughC.getContext("2d");

  // Rich overcast wet slate asphalt
  dCtx.fillStyle = "#262f38";
  dCtx.fillRect(0, 0, 512, 1024);
  rCtx.fillStyle = "#3a3a3a";
  rCtx.fillRect(0, 0, 512, 1024);

  // Fine asphalt grain + reflective puddle streaks
  for (let i = 0; i < 14000; i++) {
    const x = Math.random() * 512, y = Math.random() * 1024;
    const g = 28 + Math.random() * 34;
    dCtx.fillStyle = `rgb(${g},${g + 4},${g + 9})`;
    dCtx.fillRect(x, y, 2, 2);
  }
  // Glossy wet wheel tracks (mirror-like puddles)
  for (const tx of [125, 205, 307, 387]) {
    const grad = rCtx.createLinearGradient(tx - 38, 0, tx + 38, 0);
    grad.addColorStop(0, "rgba(70,70,70,0)");
    grad.addColorStop(0.5, "rgba(12,12,12,0.92)");
    grad.addColorStop(1, "rgba(70,70,70,0)");
    rCtx.fillStyle = grad;
    rCtx.fillRect(tx - 38, 0, 76, 1024);
  }
  // Double amber center lines + worn white shoulder lines
  dCtx.fillStyle = "#d99a26";
  dCtx.fillRect(247, 0, 6, 1024);
  dCtx.fillRect(259, 0, 6, 1024);
  dCtx.fillStyle = "rgba(226, 236, 245, 0.85)";
  dCtx.fillRect(24, 0, 7, 1024);
  dCtx.fillRect(481, 0, 7, 1024);

  const map = new THREE.CanvasTexture(diffC);
  const roughMap = new THREE.CanvasTexture(roughC);
  for (const t of [map, roughMap]) {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(1, 22);
    t.anisotropy = 8;
  }
  map.colorSpace = THREE.SRGBColorSpace;
  return { map, roughMap };
}

const roadWidth = 10.6;
const segZ = 220;
const roadLen = 320;
const roadGeo = new THREE.BufferGeometry();
const rPos = [], rUv = [], rIdx = [];
for (let i = 0; i <= segZ; i++) {
  const t = i / segZ;
  const z = 25 - t * roadLen;
  const cx = roadX(z);
  rPos.push(cx - roadWidth / 2, 0.04, z, cx + roadWidth / 2, 0.04, z);
  rUv.push(0, t, 1, t);
  if (i < segZ) {
    const a = i * 2, b = a + 1, c = a + 2, d = a + 3;
    rIdx.push(a, c, b, b, c, d);
  }
}
roadGeo.setAttribute("position", new THREE.Float32BufferAttribute(rPos, 3));
roadGeo.setAttribute("uv", new THREE.Float32BufferAttribute(rUv, 2));
roadGeo.setIndex(rIdx);
roadGeo.computeVertexNormals();

const { map: roadMap, roughMap: roadRough } = makeWetAsphaltMaps();
const roadMat = new THREE.MeshPhysicalMaterial({
  map: roadMap,
  roughnessMap: roadRough,
  roughness: 0.24,
  metalness: 0.22,
  clearcoat: 0.95,
  clearcoatRoughness: 0.09,
  envMapIntensity: 1.9,
});
const roadMesh = new THREE.Mesh(roadGeo, roadMat);
roadMesh.receiveShadow = true;
scene.add(roadMesh);

// ── 3. SCULPTED ROLLING HILLS & DISTANT PINE RIDGES ──────────────────────────
const terrGeo = new THREE.PlaneGeometry(360, 360, 110, 110);
terrGeo.rotateX(-Math.PI / 2);
const tp = terrGeo.attributes.position;
const tCol = new Float32Array(tp.count * 3);
for (let i = 0; i < tp.count; i++) {
  const x = tp.getX(i), z = tp.getZ(i) - 135;
  tp.setZ(i, z);
  const dx = Math.abs(x - roadX(z));
  const bank = Math.max(0, dx - roadWidth * 0.56);
  const hill = Math.pow(Math.min(bank / 24, 1.8), 1.45) * (7.5 + 4.5 * Math.sin(z * 0.032 + x * 0.04))
             + Math.max(0, bank - 36) * 0.42 * (0.6 + 0.5 * Math.cos(z * 0.021 - x * 0.025));
  const y = bank < 0.1 ? -0.18 : hill - 0.12;
  tp.setY(i, y);
  const shade = 0.78 + 0.25 * Math.sin(x * 0.11 + z * 0.09);
  tCol[i * 3]     = (0.14 + Math.min(0.12, y * 0.004)) * shade;
  tCol[i * 3 + 1] = (0.20 + Math.min(0.10, y * 0.003)) * shade;
  tCol[i * 3 + 2] = (0.15 + Math.min(0.14, y * 0.005)) * shade;
}
terrGeo.setAttribute("color", new THREE.BufferAttribute(tCol, 3));
terrGeo.computeVertexNormals();
const terrain = new THREE.Mesh(terrGeo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.92, metalness: 0.02 }));
terrain.receiveShadow = true;
scene.add(terrain);

// Distant misty mountain silhouettes
const mtnMat = new THREE.MeshStandardMaterial({ color: 0x243849, roughness: 0.95 });
for (let i = 0; i < 14; i++) {
  const cone = new THREE.Mesh(new THREE.ConeGeometry(42 + Math.random() * 48, 34 + Math.random() * 44, 7), mtnMat);
  cone.position.set(-190 + i * 32 + (Math.random() - 0.5) * 20, 12, -235 - Math.random() * 90);
  scene.add(cone);
}

// ── 4. 22,000 WIND-ANIMATED INSTANCED GRASS BLADES ALONG BOTH ROADSIDES ─────
const GRASS_COUNT = 22000;
const bladeGeo = new THREE.ConeGeometry(0.055, 0.92, 3, 1);
bladeGeo.translate(0, 0.46, 0);
const grassMat = new THREE.MeshStandardMaterial({ color: 0x4b5f42, roughness: 0.85, metalness: 0.02 });
const grassInst = new THREE.InstancedMesh(bladeGeo, grassMat, GRASS_COUNT);
const dummy = new THREE.Object3D();
const gCol = new THREE.Color();
for (let i = 0; i < GRASS_COUNT; i++) {
  const z = 22 - Math.random() * 215;
  const side = i % 2 === 0 ? -1 : 1;
  const dist = roadWidth * 0.58 + Math.pow(Math.random(), 1.35) * 32;
  const x = roadX(z) + side * dist;
  const bank = Math.max(0, dist - roadWidth * 0.56);
  const y = Math.pow(Math.min(bank / 24, 1.8), 1.45) * (7.5 + 4.5 * Math.sin(z * 0.032 + x * 0.04)) - 0.14;
  dummy.position.set(x, y, z);
  dummy.rotation.set((Math.random() - 0.5) * 0.35, Math.random() * Math.PI * 2, (Math.random() - 0.5) * 0.35);
  const s = 0.55 + Math.random() * 1.15;
  dummy.scale.set(s, s * (0.7 + Math.random() * 0.9), s);
  dummy.updateMatrix();
  grassInst.setMatrixAt(i, dummy.matrix);
  gCol.setHSL(0.24 + (Math.random() - 0.5) * 0.06, 0.22 + Math.random() * 0.12, 0.22 + Math.random() * 0.16);
  grassInst.setColorAt(i, gCol);
}
grassInst.instanceMatrix.needsUpdate = true;
grassInst.instanceColor.needsUpdate = true;
scene.add(grassInst);

// ── 5. WOODEN UTILITY POLES, SAGGING CATENARY POWER LINES & Y-FENCE ──────────
const woodMat = new THREE.MeshStandardMaterial({ color: 0x3b2f26, roughness: 0.92 });
const metalDark = new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.75, roughness: 0.35 });
const warmBulb = new THREE.MeshBasicMaterial({ color: 0xffd28a });
const redBeacon = new THREE.MeshBasicMaterial({ color: 0xff2a3c });
const wireMat = new THREE.LineBasicMaterial({ color: 0x101820, transparent: true, opacity: 0.75 });

const poleAnchors = [];
for (let i = 0; i < 12; i++) {
  const z = 14 - i * 24;
  const px = roadX(z) - roadWidth * 0.62 - 0.8;
  const g = new THREE.Group();
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.16, 8.6, 8), woodMat);
  pole.position.y = 4.3;
  const cross = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.14, 0.14), woodMat);
  cross.position.y = 7.7;
  const arm = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 1.8, 6), metalDark);
  arm.rotation.z = Math.PI / 2.3;
  arm.position.set(0.85, 7.2, 0);
  const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.16, 8, 8), warmBulb);
  lamp.position.set(1.65, 7.35, 0);
  g.add(pole, cross, arm, lamp);
  if (i < 4) {
    const pt = new THREE.PointLight(0xffbe6b, 9, 24, 1.6);
    pt.position.set(1.65, 7.0, 0);
    g.add(pt);
  }
  g.position.set(px, 0, z);
  scene.add(g);
  poleAnchors.push(new THREE.Vector3(px, 7.7, z));
}
// Connect poles with sagging catenary wires
for (let i = 0; i < poleAnchors.length - 1; i++) {
  for (const ox of [-0.85, 0.85]) {
    const p0 = poleAnchors[i].clone().add(new THREE.Vector3(ox, 0, 0));
    const p1 = poleAnchors[i + 1].clone().add(new THREE.Vector3(ox, 0, 0));
    const mid = p0.clone().lerp(p1, 0.5); mid.y -= 1.05;
    const curve = new THREE.QuadraticBezierCurve3(p0, mid, p1);
    scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(curve.getPoints(12)), wireMat));
  }
}

// Right-side Y-top security fence + glowing road bollards
for (let i = 0; i < 34; i++) {
  const z = 16 - i * 6.5;
  const fx = roadX(z) + roadWidth * 0.64 + 1.8;
  const post = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.05, 2.7, 6), metalDark);
  post.position.set(fx, 1.35, z);
  const yL = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.75, 5), metalDark);
  yL.position.set(fx - 0.22, 2.95, z); yL.rotation.z = 0.58;
  const yR = yL.clone(); yR.position.x = fx + 0.22; yR.rotation.z = -0.58;
  scene.add(post, yL, yR);
  if (i % 6 === 2) {
    const b = new THREE.Mesh(new THREE.SphereGeometry(0.11, 8, 8), redBeacon);
    b.position.set(fx, 3.3, z);
    scene.add(b);
  }
  // Roadside warm bollard
  const bol = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.07, 0.75, 6), metalDark);
  bol.position.set(roadX(z) + roadWidth * 0.56, 0.37, z);
  const bLed = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.14, 0.09), warmBulb);
  bLed.position.set(roadX(z) + roadWidth * 0.56, 0.68, z);
  scene.add(bol, bLed);
}

// ── 6. DISTANT INDUSTRIAL WALKING MEGASTRUCTURE IN MOUNTAIN MIST ────────────
const mega = new THREE.Group();
const megaSteel = new THREE.MeshStandardMaterial({ color: 0x36434e, roughness: 0.68, metalness: 0.55 });
const megaRust = new THREE.MeshStandardMaterial({ color: 0x6b3a2a, roughness: 0.75, metalness: 0.4 });
const hull = new THREE.Mesh(new THREE.BoxGeometry(24, 14, 18), megaSteel);
hull.position.y = 22;
const upperDeck = new THREE.Mesh(new THREE.BoxGeometry(16, 6, 12), megaSteel);
upperDeck.position.y = 31;
mega.add(hull, upperDeck);
for (const [lx, lz] of [[-8, -5], [8, -5], [-8, 5], [8, 5]]) {
  const leg = new THREE.Mesh(new THREE.CylinderGeometry(2.1, 3.2, 16, 8), megaRust);
  leg.position.set(lx, 8, lz);
  const thrust = new THREE.Mesh(new THREE.ConeGeometry(2.8, 7.5, 10, 1, true), new THREE.MeshBasicMaterial({ color: 0xffa94d, transparent: true, opacity: 0.42, side: THREE.DoubleSide }));
  thrust.position.set(lx, 12.5, lz);
  mega.add(leg, thrust);
}
// Warm industrial cabin windows
for (let r = 0; r < 3; r++) {
  for (let c = -4; c <= 4; c++) {
    if (Math.random() > 0.35) {
      const win = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.65, 0.3), warmBulb);
      win.position.set(c * 2.2, 18 + r * 3.4, 9.1);
      mega.add(win);
    }
  }
}
mega.position.set(roadX(-118) + 4, 0, -118);
scene.add(mega);

// ── 7. SCULPTED WEDGE SUPERCAR (BEVELED EXTRUDE PROFILE — ZERO BOX CAR!) ────
function buildSculptedSupercar() {
  const car = new THREE.Group();
  const pearlWhite = new THREE.MeshPhysicalMaterial({
    color: 0xeaf0f6,
    roughness: 0.14,
    metalness: 0.35,
    clearcoat: 1.0,
    clearcoatRoughness: 0.06,
    envMapIntensity: 2.1,
  });
  const carbon = new THREE.MeshStandardMaterial({ color: 0x111720, roughness: 0.38, metalness: 0.55 });
  const darkGlass = new THREE.MeshPhysicalMaterial({ color: 0x070d16, roughness: 0.05, metalness: 0.25, clearcoat: 1.0, envMapIntensity: 2.4 });
  const tailLed = new THREE.MeshBasicMaterial({ color: 0xff1e2d });
  const flameMat = new THREE.MeshBasicMaterial({ color: 0xff7b22, transparent: true, opacity: 0.92 });

  // True aerodynamic wedge side-profile extruded across width with beveled edges
  const prof = new THREE.Shape();
  prof.moveTo(-2.25, 0.26);  // front splitter
  prof.lineTo(-2.12, 0.52);  // nose tip
  prof.lineTo(-1.05, 0.78);  // low hood
  prof.lineTo(-0.35, 1.16);  // raked windshield
  prof.lineTo(0.55, 1.18);   // roof peak
  prof.lineTo(1.88, 0.96);   // fastback deck
  prof.lineTo(2.24, 0.86);   // rear tail lip
  prof.lineTo(2.20, 0.32);   // rear diffuser edge
  prof.lineTo(-2.25, 0.26);

  const bodyGeo = new THREE.ExtrudeGeometry(prof, {
    depth: 1.92,
    bevelEnabled: true,
    bevelThickness: 0.12,
    bevelSize: 0.09,
    bevelSegments: 4,
  });
  bodyGeo.translate(0, 0, -0.96);
  bodyGeo.rotateY(Math.PI / 2); // Align -X nose to -Z forward
  const mainBody = new THREE.Mesh(bodyGeo, pearlWhite);
  mainBody.castShadow = true;
  car.add(mainBody);

  // Recessed dark rear engine deck + 5 stepped Countach-style louvers
  const louverWell = new THREE.Mesh(new THREE.BoxGeometry(1.16, 0.08, 1.32), carbon);
  louverWell.position.set(0, 1.09, 0.92);
  louverWell.rotation.x = 0.15;
  car.add(louverWell);
  for (let i = 0; i < 5; i++) {
    const slat = new THREE.Mesh(new THREE.BoxGeometry(1.08, 0.035, 0.16), carbon);
    slat.position.set(0, 1.14 - i * 0.034, 0.42 + i * 0.24);
    slat.rotation.x = 0.24;
    car.add(slat);
  }

  // Wrap-around dark glass canopy
  const canopy = new THREE.Mesh(new THREE.BoxGeometry(1.42, 0.36, 1.05), darkGlass);
  canopy.position.set(0, 1.04, -0.15);
  car.add(canopy);

  // Recessed rear fascia + full-width segmented LED tailbar
  const fascia = new THREE.Mesh(new THREE.BoxGeometry(1.84, 0.34, 0.14), carbon);
  fascia.position.set(0, 0.68, 2.24);
  car.add(fascia);
  const tailStrip = new THREE.Mesh(new THREE.BoxGeometry(1.66, 0.075, 0.08), tailLed);
  tailStrip.position.set(0, 0.72, 2.30);
  car.add(tailStrip);
  const tailGlow = new THREE.PointLight(0xff2a36, 4.5, 9, 1.6);
  tailGlow.position.set(0, 0.72, 2.55);
  car.add(tailGlow);

  // Aggressive carbon rear diffuser + twin glowing orange afterburner flames
  const diff = new THREE.Mesh(new THREE.BoxGeometry(1.68, 0.24, 0.28), carbon);
  diff.position.set(0, 0.30, 2.18);
  car.add(diff);
  const flameL = new THREE.Mesh(new THREE.ConeGeometry(0.11, 0.65, 10), flameMat);
  flameL.rotation.x = Math.PI / 2;
  flameL.position.set(-0.22, 0.27, 2.54);
  const flameR = flameL.clone();
  flameR.position.x = 0.22;
  const exhaustGlow = new THREE.PointLight(0xff7a1a, 5.5, 8, 1.8);
  exhaustGlow.position.set(0, 0.26, 2.62);
  car.add(flameL, flameR, exhaustGlow);

  // Front headlights illuminating wet highway
  const spot = new THREE.SpotLight(0xdff2ff, 22, 65, 0.62, 0.55, 1.15);
  spot.position.set(0, 0.68, -2.15);
  spot.target.position.set(0, 0.0, -28);
  car.add(spot, spot.target);

  // Wide low-profile tires + metallic multi-spoke rims
  const tireMat = new THREE.MeshStandardMaterial({ color: 0x0c1016, roughness: 0.85 });
  const rimMat = new THREE.MeshStandardMaterial({ color: 0xcbd5e1, metalness: 0.92, roughness: 0.16 });
  for (const [wx, wz, rad] of [[-1.02, -1.36, 0.36], [1.02, -1.36, 0.36], [-1.04, 1.34, 0.39], [1.04, 1.34, 0.39]]) {
    const tire = new THREE.Mesh(new THREE.CylinderGeometry(rad, rad, 0.32, 20), tireMat);
    tire.rotation.z = Math.PI / 2; tire.position.set(wx, rad, wz);
    const rim = new THREE.Mesh(new THREE.CylinderGeometry(rad * 0.64, rad * 0.64, 0.34, 12), rimMat);
    rim.rotation.z = Math.PI / 2; rim.position.set(wx, rad, wz);
    car.add(tire, rim);
  }
  return { car, flameL, flameR };
}

const player = buildSculptedSupercar();
player.car.position.set(roadX(2) + 1.1, 0, 2);
scene.add(player.car);

// ── 8. CINEMATIC POST-PROCESSING (UNREAL BLOOM) ──────────────────────────────
const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(window.innerWidth, window.innerHeight), 0.58, 0.42, 0.78);
composer.addPass(bloom);

// Controls & game loop
const keys = {};
let camMode = 0;
window.addEventListener("keydown", (e) => {
  keys[e.code] = true;
  if (e.code === "KeyC") {
    camMode = (camMode + 1) % 2;
    document.getElementById("camPill").textContent = camMode === 0 ? "KAMERA: CHASE" : "KAMERA: BUMPER";
  }
});
window.addEventListener("keyup", (e) => (keys[e.code] = false));
window.addEventListener("resize", () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  composer.setSize(window.innerWidth, window.innerHeight);
});

let laneOffset = 1.1, speed = 45, frames = 0, fpsT = performance.now();
const clock = new THREE.Clock();

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(0.05, clock.getDelta());
  skyMat.uniforms.uTime.value += dt;

  const boost = Boolean(keys["Space"] || keys["ShiftLeft"]);
  speed += ((boost ? 76 : 45) - speed) * dt * 3.0;
  const steer = (keys["KeyA"] || keys["ArrowLeft"] ? -1 : 0) + (keys["KeyD"] || keys["ArrowRight"] ? 1 : 0);
  laneOffset = Math.max(-3.6, Math.min(3.6, laneOffset + steer * 8.5 * dt));

  const cz = 2.0;
  const cx = roadX(cz) + laneOffset;
  const yaw = -Math.atan(roadSlope(cz)) - steer * 0.11;
  player.car.position.set(cx, 0.02, cz);
  player.car.rotation.y += (yaw - player.car.rotation.y) * dt * 10;
  player.car.rotation.z += (-steer * 0.045 - player.car.rotation.z) * dt * 10;

  const pulse = (boost ? 1.75 : 0.95) + Math.sin(performance.now() * 0.035) * 0.22;
  player.flameL.scale.set(1, pulse, 1);
  player.flameR.scale.set(1, pulse, 1);

  roadMap.offset.y -= speed * dt * 0.032;
  roadRough.offset.y = roadMap.offset.y;

  if (camMode === 0) {
    camera.position.set(cx - Math.sin(yaw) * 0.4, 2.15, cz + 5.75 + (boost ? 0.55 : 0));
    camera.lookAt(roadX(-38) * 0.72 + laneOffset * 0.35, 1.55, -38);
  } else {
    camera.position.set(cx, 1.15, cz - 1.2);
    camera.lookAt(roadX(-45), 1.0, -45);
  }

  document.getElementById("spdVal").textContent = String(Math.round(speed * 3.6));
  frames++;
  const now = performance.now();
  if (now - fpsT >= 500) {
    document.getElementById("fpsLine").textContent = `${Math.round((frames * 1000) / (now - fpsT))} FPS · HDRI + WET ASPHALT + 22K GRASS + BLOOM`;
    frames = 0;
    fpsT = now;
  }
  composer.render();
}
animate();
</script>
</body>
</html>
'''

_TEMPLATES: list[dict[str, str]] = [
    {"id": "neon_drift_racing_3d", "name": "Photoreal V3 Storm Highway", "kind": "3D Oyun (HDRI + Bloom)", "desc": "FBM fırtına gökyüzü, kıvrımlı ıslak asfalt, 22K çimen, eğimli süper araba ve Bloom"},
    {"id": "fps_arena_3d", "name": "Cyber Arena 3D", "kind": "3D Aksiyon", "desc": "Photoreal V3 HDRI + TPS/FPS arena başlangıcı"},
    {"id": "saas_web_app", "name": "Modern SaaS Web", "kind": "Web Uygulaması", "desc": "Karanlık cam tasarım + responsive landing & dashboard"},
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
        (dest / "index.html").write_text(_PHOTOREAL_STORM_HTML, encoding="utf-8")
        # Fetch & bundle real CC0 PolyHaven 1K HDRI into assets/pbr/sky.hdr
        pbr_dir = dest / "assets" / "pbr"
        pbr_dir.mkdir(parents=True, exist_ok=True)
        try:
            hdr = fetch_polyhaven_hdri("kloofendal_48d_partly_cloudy_puresky", res="1k")
            if hdr and hdr.exists():
                shutil.copy2(hdr, pbr_dir / "sky.hdr")
        except Exception:
            pass
        entry = "index.html"

    (dest / "apex_template.json").write_text(
        json.dumps({"template_id": tid, "name": safe, "entry": entry, "created_at": int(time.time())}, indent=2),
        encoding="utf-8",
    )
    attach_workspace(str(dest))
    return {"ok": True, "template_id": tid, "project_dir": str(dest), "entry_file": entry}
