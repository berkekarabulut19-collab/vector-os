# language: Python 3.14, file: backend/apex_world_ecosystem.py, target: Windows 11
"""VECTOR-APEX V28 3D World, Gaussian Splatting, TPS Controller, Multiplayer Kit & Open-Source Ecosystem Hub.

Provides:
  1. Curated 0-TL 2026 Ecosystem Registry (VoxaGame, Hunyuan3D-2.1, HunyuanWorld-1.0, WorldGen,
     UniRig, SummerEngine, Qwen3.5-4B-3D-Coder, Agentic-Harness-3D-Coder, GaussianSplats3D, SpatialGen)
  2. One-click 3D World / Gaussian Splatting + Third-Person Character Controller injector (`src/apexWorldSplat.js`)
  3. One-click Real-Time Multiplayer WebSocket Server + Client Interpolation Kit (`multiplayer_server.py` + `src/apexMultiplayer.js`)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from apex_voxagame_bridge import get_voxagame_dir
from apex_workspace_agent import get_attached_workspace

BACKEND_DIR = Path(__file__).resolve().parent

_WORLD_SPLAT_AND_TPS_JS = r'''// VECTOR-APEX V28: 3D World / Gaussian Splatting + 360 HDRI + TPS Camera Controller
// Drop-in for VoxaGame / Three.js projects — supports WorldGen & HunyuanWorld exports
import * as THREE from "three";

export async function loadGaussianSplatWorld(scene, splatUrl, opts = {}) {
  try {
    const GS3D = await import("https://esm.sh/@mkkellogg/gaussian-splats-3d@0.4.7");
    const viewer = new GS3D.DropInViewer({
      gpuAcceleratedSort: opts.gpuSort ?? false,
      sharedMemoryForWorkers: false,
    });
    await viewer.addSplatScene(splatUrl, {
      splatAlphaRemovalThreshold: opts.alphaThreshold ?? 5,
      position: opts.position ?? [0, 0, 0],
      scale: opts.scale ?? [1, 1, 1],
    });
    scene.add(viewer);
    return { ok: true, viewer };
  } catch (err) {
    console.warn("[APEX WorldSplat] fallback:", err);
    return { ok: false, error: String(err) };
  }
}

export function apply360PanoramaWorld(scene, textureUrl) {
  const loader = new THREE.TextureLoader();
  const tex = loader.load(textureUrl);
  tex.mapping = THREE.EquirectangularReflectionMapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  scene.background = tex;
  scene.environment = tex;
  return tex;
}

export class ApexTPSController {
  constructor(target, camera, opts = {}) {
    this.target = target;
    this.camera = camera;
    this.distance = opts.distance ?? 6.5;
    this.height = opts.height ?? 2.6;
    this.smoothness = opts.smoothness ?? 8.0;
    this.yaw = 0;
    this.pitch = 0.22;
    this._desiredPos = new THREE.Vector3();
    this._lookAt = new THREE.Vector3();
  }
  rotate(dx, dy, sensitivity = 0.003) {
    this.yaw -= dx * sensitivity;
    this.pitch = Math.max(-0.35, Math.min(0.85, this.pitch + dy * sensitivity));
  }
  update(dt) {
    if (!this.target || !this.camera) return;
    const horiz = Math.cos(this.pitch) * this.distance;
    const ox = Math.sin(this.yaw) * horiz;
    const oz = Math.cos(this.yaw) * horiz;
    const oy = Math.sin(this.pitch) * this.distance + this.height;
    this._desiredPos.set(this.target.position.x + ox, this.target.position.y + oy, this.target.position.z + oz);
    this.camera.position.lerp(this._desiredPos, 1 - Math.exp(-this.smoothness * dt));
    this._lookAt.set(this.target.position.x, this.target.position.y + 1.4, this.target.position.z);
    this.camera.lookAt(this._lookAt);
  }
}
'''

_MULTIPLAYER_CLIENT_JS = r'''// VECTOR-APEX V28: Zero-Dependency Real-Time Multiplayer WebSocket Client + Interpolation
export class ApexMultiplayerClient {
  constructor(wsUrl, onPlayersUpdate) {
    this.wsUrl = wsUrl;
    this.onPlayersUpdate = onPlayersUpdate;
    this.playerId = "p_" + Math.random().toString(36).slice(2, 8);
    this.peers = new Map();
    this.ws = null;
    this._lastSent = 0;
  }
  connect() {
    this.ws = new WebSocket(this.wsUrl);
    this.ws.onopen = () => this.ws.send(JSON.stringify({ type: "join", id: this.playerId }));
    this.ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.type === "state" && msg.players) {
          for (const [id, st] of Object.entries(msg.players)) {
            if (id !== this.playerId) this.peers.set(id, st);
          }
          for (const id of Array.from(this.peers.keys())) {
            if (!msg.players[id]) this.peers.delete(id);
          }
          if (this.onPlayersUpdate) this.onPlayersUpdate(this.peers);
        }
      } catch {}
    };
  }
  sendTransform(pos, rotY, anim = "idle") {
    const now = performance.now();
    if (!this.ws || this.ws.readyState !== 1 || now - this._lastSent < 45) return;
    this._lastSent = now;
    this.ws.send(JSON.stringify({
      type: "move",
      id: this.playerId,
      x: +pos.x.toFixed(3),
      y: +pos.y.toFixed(3),
      z: +pos.z.toFixed(3),
      ry: +rotY.toFixed(3),
      anim,
    }));
  }
}
'''

_MULTIPLAYER_SERVER_PY = r'''# VECTOR-APEX V28: Minimal Authoritative WebSocket Multiplayer Room Server (FastAPI / Uvicorn)
# Run: uvicorn multiplayer_server:app --host 0.0.0.0 --port 8799
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import json

app = FastAPI(title="VECTOR-APEX Multiplayer Room")
clients: dict[str, WebSocket] = {}
players: dict[str, dict] = {}

async def broadcast_state():
    payload = json.dumps({"type": "state", "players": players})
    for pid, ws in list(clients.items()):
        try:
            await ws.send_text(payload)
        except Exception:
            clients.pop(pid, None)
            players.pop(pid, None)

@app.websocket("/ws/room")
async def ws_room(ws: WebSocket):
    await ws.accept()
    pid = None
    try:
        while True:
            msg = json.loads(await ws.receive_text())
            if msg.get("type") == "join":
                pid = str(msg.get("id"))
                clients[pid] = ws
                players[pid] = {"x": 0, "y": 0, "z": 0, "ry": 0, "anim": "idle"}
                await broadcast_state()
            elif msg.get("type") == "move" and pid:
                players[pid] = {k: msg.get(k, 0) for k in ("x", "y", "z", "ry", "anim")}
                await broadcast_state()
    except WebSocketDisconnect:
        if pid:
            clients.pop(pid, None)
            players.pop(pid, None)
            await broadcast_state()
'''


def list_ecosystem_tools() -> dict[str, Any]:
    vdir = get_voxagame_dir()
    skills_dir = BACKEND_DIR / "skills"
    installed_skills = [p.stem for p in sorted(skills_dir.glob("*.md"))] if skills_dir.exists() else []
    tools = [
        {"id": "voxagame", "name": "VoxaGame Studio", "category": "Game Studio", "runtime": "Local PC", "status": "installed" if vdir.exists() else "available", "url": "https://github.com/VoxaAILabs/VoxaGame"},
        {"id": "hunyuan3d_2_1", "name": "Hunyuan3D-2.1", "category": "3D Mesh + PBR", "runtime": "Colab V28", "status": "colab_ready", "url": "https://huggingface.co/Comfy-Org/Hunyuan-3D-2.1"},
        {"id": "hunyuan_world", "name": "HunyuanWorld-1.0", "category": "Full 3D World", "runtime": "Colab V28", "status": "colab_ready", "url": "https://github.com/Tencent-Hunyuan/HunyuanWorld-1.0"},
        {"id": "worldgen", "name": "WorldGen (360° Scene)", "category": "Full 3D World", "runtime": "Colab V28", "status": "colab_ready", "url": "https://github.com/ZiYang-xie/WorldGen"},
        {"id": "unirig", "name": "UniRig Auto-Rigging", "category": "3D Auto-Rig", "runtime": "Colab V28", "status": "colab_ready", "url": "https://github.com/VAST-AI-Research/UniRig"},
        {"id": "qwen_3d_coder", "name": "Qwen3.5-4B-3D-Coder", "category": "3D Code Model", "runtime": "Colab V28", "status": "colab_ready", "url": "https://huggingface.co/ccore/Qwen3.5-4B-3D-Coder"},
        {"id": "agentic_3d_coder", "name": "Agentic-Harness-3D-Coder", "category": "3D Agent Model", "runtime": "Colab V28", "status": "colab_ready", "url": "https://huggingface.co/ponzles/Agentic-Harness-3D-Coder-GGUF"},
        {"id": "gaussian_splats_3d", "name": "GaussianSplats3D + TPS", "category": "WebGL World", "runtime": "1-Click Inject", "status": "ready", "url": "https://github.com/mkkellogg/GaussianSplats3D"},
        {"id": "multiplayer_kit", "name": "Multiplayer Room Kit", "category": "Netcode", "runtime": "1-Click Inject", "status": "ready", "url": "local://apex_world_ecosystem"},
        {"id": "summer_engine", "name": "SummerEngine (MCP)", "category": "AI Multiplayer", "runtime": "Reference", "status": "available", "url": "https://github.com/SummerEngine/summer"},
    ]
    return {"ok": True, "tools": tools, "installed_skills": installed_skills, "updated_at": int(time.time())}


def inject_3d_world_splat_loader(project_dir: str = "") -> dict[str, Any]:
    ws = get_attached_workspace()
    root = Path(project_dir).resolve() if project_dir else Path(ws.get("workspace_root") or (BACKEND_DIR / "runtime" / "voxagame_project")).resolve()
    target = root / "src" / "apexWorldSplat.js"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_WORLD_SPLAT_AND_TPS_JS, encoding="utf-8")
    return {"ok": True, "path": str(target), "bytes": target.stat().st_size}


def inject_multiplayer_kit(project_dir: str = "") -> dict[str, Any]:
    ws = get_attached_workspace()
    root = Path(project_dir).resolve() if project_dir else Path(ws.get("workspace_root") or (BACKEND_DIR / "runtime" / "voxagame_project")).resolve()
    client_p = root / "src" / "apexMultiplayer.js"
    server_p = root / "multiplayer_server.py"
    client_p.parent.mkdir(parents=True, exist_ok=True)
    client_p.write_text(_MULTIPLAYER_CLIENT_JS, encoding="utf-8")
    server_p.write_text(_MULTIPLAYER_SERVER_PY, encoding="utf-8")
    return {
        "ok": True,
        "client_path": str(client_p),
        "server_path": str(server_p),
        "run_cmd": "uvicorn multiplayer_server:app --host 0.0.0.0 --port 8799",
    }
