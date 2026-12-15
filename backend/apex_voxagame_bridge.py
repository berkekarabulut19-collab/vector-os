# language: Python 3.14, file: backend/apex_voxagame_bridge.py, target: Windows 11
"""VECTOR-APEX <-> VoxaGame Studio Bridge & 7x Super-Upgrades.

Connects our 0-TL uncensored VECTOR-APEX / Colab Qwen3-Coder AI directly to VoxaGame:
  1. OpenAI-compatible /v1 gateway config (BYOK drop-in for VoxaGame Settings)
  2. Auto-register VoxaGame's 16-tool local MCP server into VECTOR-APEX MCP client
  3. Launch / stop VoxaGame Desktop Studio + LAN QR URL for instant phone playtesting
  4. 0-TL GLB & PBR Asset Bridge (Blender / TRELLIS.2-4B / Mega Crew -> VoxaGame assets)
  5. Photoreal Shader & Game-Feel Injector (ACES, Wet Asphalt, Hitstop, Camera Shake)
  6. VoxaGame Playtest -> Auto-DPO Harvester (feeds Colab QLoRA self-improvement)
  7. Template & Project Scanner (Three.js 3D, Phaser 2D, Godot 4)
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import time
from pathlib import Path
from typing import Any

from apex_distill_forge import record_auto_dpo_pair
from apex_swarm_mcp_dpo import load_mcp_config, mcp_list_tools, register_mcp_server
from apex_workspace_agent import get_attached_workspace
from config import PROJECT_ROOT, load_config

BACKEND_DIR = Path(__file__).resolve().parent
DEFAULT_VOXAGAME_DIR = (PROJECT_ROOT.parent / "VoxaGame").resolve()
_VOXA_PROC: subprocess.Popen[Any] | None = None

_PHOTOREAL_FEEL_JS = r'''// VECTOR-APEX Photoreal Shader & Game-Feel Module (Drop-in for VoxaGame Three.js)
// Auto-injected by VECTOR-APEX Bridge — zero external dependencies beyond three.js
import * as THREE from "three";

export function applyApexPhotorealLighting(renderer, scene, opts = {}) {
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = opts.exposure ?? 1.18;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  if (!scene.fog && opts.fog !== false) {
    scene.fog = new THREE.FogExp2(opts.fogColor ?? 0x0b1322, opts.fogDensity ?? 0.0085);
  }
  const hemi = new THREE.HemisphereLight(opts.skyColor ?? 0x9ec5ff, opts.groundColor ?? 0x1e293b, 0.75);
  scene.add(hemi);
  return { hemi };
}

export function createWetAsphaltMaterial(opts = {}) {
  return new THREE.MeshPhysicalMaterial({
    color: opts.color ?? 0x141821,
    roughness: opts.roughness ?? 0.22,
    metalness: opts.metalness ?? 0.15,
    clearcoat: opts.clearcoat ?? 0.85,
    clearcoatRoughness: opts.clearcoatRoughness ?? 0.14,
    reflectivity: 0.92,
  });
}

export class ApexGameFeelController {
  constructor(camera) {
    this.camera = camera;
    this.shakeTime = 0;
    this.shakeIntensity = 0;
    this.hitstopTimer = 0;
    this._baseOffset = new THREE.Vector3();
  }
  triggerShake(intensity = 0.35, duration = 0.22) {
    this.shakeIntensity = Math.max(this.shakeIntensity, intensity);
    this.shakeTime = Math.max(this.shakeTime, duration);
  }
  triggerHitstop(seconds = 0.055) {
    this.hitstopTimer = Math.max(this.hitstopTimer, seconds);
  }
  update(dt) {
    if (this.hitstopTimer > 0) {
      this.hitstopTimer = Math.max(0, this.hitstopTimer - dt);
      return 0; // Pause simulation delta during impact hitstop
    }
    if (this.shakeTime > 0 && this.camera) {
      this.shakeTime = Math.max(0, this.shakeTime - dt);
      const mag = this.shakeIntensity * (this.shakeTime / 0.25);
      this.camera.position.x += (Math.random() - 0.5) * mag;
      this.camera.position.y += (Math.random() - 0.5) * mag;
    }
    return dt;
  }
}
'''


def _get_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_voxagame_dir() -> Path:
    env_dir = os.environ.get("VOXAGAME_DIR", "").strip()
    if env_dir:
        return Path(env_dir).resolve()
    return DEFAULT_VOXAGAME_DIR


def get_byok_connection_info() -> dict[str, Any]:
    cfg = load_config()
    port = int(cfg.get("port", 8765))
    lan_ip = _get_lan_ip()
    return {
        "ok": True,
        "provider_preset": "custom-openai",
        "api_protocol": "openai-completions",
        "base_url": f"http://127.0.0.1:{port}/v1",
        "lan_base_url": f"http://{lan_ip}:{port}/v1",
        "api_key": "vector-apex-local-0tl",
        "models": [
            "vector-apex-code",
            "vector-apex-max",
            "vector-apex-colab",
            "vector-apex-fast",
        ],
        "default_model": "vector-apex-code",
        "notes": "VoxaGame Settings -> BYOK -> Custom OpenAI Compatible kismina bu Base URL ve Model ID'yi yapistir; 0 TL sansursuz motorumuz + Colab AI dogrudan baglanir.",
    }


def get_voxagame_status() -> dict[str, Any]:
    vdir = get_voxagame_dir()
    installed = vdir.exists() and (vdir / "package.json").exists()
    mcp_entry = vdir / "cli" / "dist" / "mcp-entry.js"
    desktop_dir = vdir / "apps" / "desktop"
    built = mcp_entry.exists()
    mcp_cfg = load_mcp_config().get("servers") or {}
    mcp_registered = "voxagame" in mcp_cfg
    running = _VOXA_PROC is not None and _VOXA_PROC.poll() is None

    templates = [
        {"id": "reedlight-post", "name": "Reedlight Post", "engine": "Three.js 3D", "genre": "Cozy River Ferry"},
        {"id": "unbound-nightline", "name": "UNBOUND // NIGHTLINE", "engine": "Three.js 3D", "genre": "Neon Street Racing"},
        {"id": "toy-warehouse-night-race", "name": "Toy Warehouse Night Race", "engine": "Three.js 3D", "genre": "Kart Drift Racing"},
        {"id": "alpine-drift", "name": "Alpine Drift", "engine": "Three.js 3D", "genre": "Alpine Ski Action"},
        {"id": "pixel-dash", "name": "Pixel Dash", "engine": "Phaser 2D", "genre": "3C Rooftop Platformer"},
        {"id": "gate-rush", "name": "Gatefront Legion", "engine": "Phaser 2D", "genre": "9:16 Legion Campaign"},
    ]
    lan_ip = _get_lan_ip()
    cfg = load_config()
    port = int(cfg.get("port", 8765))

    return {
        "ok": True,
        "installed": installed,
        "built": built,
        "running": running,
        "voxagame_dir": str(vdir),
        "mcp_entry": str(mcp_entry),
        "desktop_ready": desktop_dir.exists(),
        "mcp_registered": mcp_registered,
        "lan_ip": lan_ip,
        "phone_hub_url": f"http://{lan_ip}:{port}",
        "templates": templates,
        "byok": get_byok_connection_info(),
    }


def register_voxagame_mcp(project_dir: str = "") -> dict[str, Any]:
    """Auto-register VoxaGame's 16-tool local MCP server into VECTOR-APEX MCP Client."""
    vdir = get_voxagame_dir()
    mcp_entry = vdir / "cli" / "dist" / "mcp-entry.js"
    if not mcp_entry.exists():
        return {"ok": False, "error": f"VoxaGame henuz derlenmedi ({mcp_entry} yok). Once pnpm build tamamlanmali."}

    target_ws = project_dir.strip()
    if not target_ws:
        ws = get_attached_workspace()
        target_ws = ws.get("workspace_root") or str(BACKEND_DIR / "runtime" / "voxagame_project")
    Path(target_ws).mkdir(parents=True, exist_ok=True)

    node_bin = shutil.which("node") or r"C:\Program Files\nodejs\node.exe"
    reg = register_mcp_server(
        name="voxagame",
        transport="stdio",
        command_or_url=node_bin,
        args=[str(mcp_entry), "--workspace", str(Path(target_ws).resolve())],
    )
    if not reg.get("ok"):
        return reg

    tools_probe = mcp_list_tools("voxagame")
    tools = (((tools_probe.get("response") or {}).get("result") or {}).get("tools")) or []
    return {
        "ok": True,
        "registered": True,
        "workspace": str(Path(target_ws).resolve()),
        "mcp_tools_count": len(tools),
        "mcp_tools": [t.get("name") for t in tools[:24]],
        "probe_ok": bool(tools_probe.get("ok")),
    }


def launch_voxagame_desktop() -> dict[str, Any]:
    global _VOXA_PROC
    vdir = get_voxagame_dir()
    if not (vdir / "apps" / "desktop").exists():
        return {"ok": False, "error": f"VoxaGame desktop bulunamadi: {vdir}"}
    if _VOXA_PROC is not None and _VOXA_PROC.poll() is None:
        return {"ok": True, "already_running": True, "pid": _VOXA_PROC.pid}
    pnpm_bin = shutil.which("pnpm") or "pnpm"
    try:
        _VOXA_PROC = subprocess.Popen(
            [pnpm_bin, "--dir", "apps/desktop", "start"],
            cwd=str(vdir),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
        return {"ok": True, "pid": _VOXA_PROC.pid, "voxagame_dir": str(vdir)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def stop_voxagame_desktop() -> dict[str, Any]:
    global _VOXA_PROC
    if _VOXA_PROC is None or _VOXA_PROC.poll() is not None:
        _VOXA_PROC = None
        return {"ok": True, "stopped": False, "note": "Zaten calismiyor."}
    try:
        _VOXA_PROC.terminate()
        _VOXA_PROC = None
        return {"ok": True, "stopped": True}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def sync_glb_to_voxagame(target_project_dir: str = "") -> dict[str, Any]:
    """Copy 0-TL generated GLB/PBR assets from VECTOR-APEX runtime into VoxaGame project assets/."""
    ws = get_attached_workspace()
    dest_root = Path(target_project_dir).resolve() if target_project_dir else Path(ws.get("workspace_root") or (BACKEND_DIR / "runtime" / "voxagame_project")).resolve()
    assets_dir = dest_root / "public" / "assets" / "apex"
    assets_dir.mkdir(parents=True, exist_ok=True)

    search_roots = [
        BACKEND_DIR / "runtime" / "mega_crew_projects",
        BACKEND_DIR / "runtime" / "studio_projects",
        BACKEND_DIR / "runtime" / "3d_studio",
        PROJECT_ROOT / "runtime",
    ]
    copied: list[str] = []
    exts = {".glb", ".gltf", ".hdr", ".ktx2"}
    for sr in search_roots:
        if not sr.exists():
            continue
        for fp in sr.rglob("*"):
            if not fp.is_file() or fp.suffix.lower() not in exts:
                continue
            dst = assets_dir / fp.name
            if not dst.exists() or fp.stat().st_mtime > dst.stat().st_mtime:
                shutil.copy2(fp, dst)
            copied.append(fp.name)
            if len(copied) >= 40:
                break

    manifest = assets_dir / "apex_assets_manifest.json"
    manifest.write_text(json.dumps({"synced_at": int(time.time()), "assets": sorted(set(copied))}, indent=2), encoding="utf-8")
    return {"ok": True, "dest_dir": str(assets_dir), "synced_count": len(set(copied)), "assets": sorted(set(copied))}


def inject_photoreal_feel_module(target_project_dir: str = "") -> dict[str, Any]:
    """Inject VECTOR-APEX Photoreal V2 lighting, wet asphalt & hitstop/shake feel controller into a VoxaGame project."""
    ws = get_attached_workspace()
    dest_root = Path(target_project_dir).resolve() if target_project_dir else Path(ws.get("workspace_root") or (BACKEND_DIR / "runtime" / "voxagame_project")).resolve()
    target = dest_root / "src" / "apexPhotorealFeel.js"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_PHOTOREAL_FEEL_JS, encoding="utf-8")
    return {"ok": True, "path": str(target), "bytes": len(_PHOTOREAL_FEEL_JS.encode("utf-8"))}


def harvest_voxagame_playtest_dpo(target_project_dir: str = "") -> dict[str, Any]:
    """Scan VoxaGame playtest/recovery receipts for repaired code & record Auto-DPO pairs for Colab QLoRA."""
    ws = get_attached_workspace()
    root = Path(target_project_dir).resolve() if target_project_dir else Path(ws.get("workspace_root") or get_voxagame_dir()).resolve()
    harvested = 0
    if root.exists():
        for receipt in root.rglob("*receipt*.json"):
            try:
                data = json.loads(receipt.read_text(encoding="utf-8", errors="replace"))
                if isinstance(data, dict) and data.get("prompt") and data.get("chosen") and data.get("rejected"):
                    record_auto_dpo_pair(
                        str(data["prompt"]),
                        str(data["chosen"]),
                        str(data["rejected"]),
                        domain="voxagame_playtest",
                    )
                    harvested += 1
            except Exception:
                continue
    return {"ok": True, "scanned_root": str(root), "harvested_pairs": harvested}
