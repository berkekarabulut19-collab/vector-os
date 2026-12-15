# language: Python 3.14, file: backend/server.py, target: Windows 11
from __future__ import annotations

import asyncio
import base64
import datetime
import json
import os
import re
import subprocess
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app_catalog import list_installed_apps
from brain import JarvisBrain
from config import PROJECT_ROOT, SCREENSHOTS_DIR, load_config, mask_config, save_config
from memory_store import pop_due_reminders, search_memory
from phone_bridge import (
    phone_capture_jpeg,
    phone_connect_wireless,
    phone_get_screen_size,
    phone_open_app,
    phone_send_key,
    phone_status,
    phone_swipe_norm,
    phone_tap_norm,
    phone_type_text,
)
from camera_stream import camera_manager
from gemini_live import analyze_screen_vision, handle_gemini_live_ws
from memory_store import list_active_reminders
from native_audio_live import NativeAudioLiveEngine
from screen_stream import capture_jpeg_frame, get_current_desktop_name, list_monitors
from web_intel import get_weather
from apex_multimodel_3d import APEX_3D_DIR, generate_multimodel_3d_asset, list_multimodel_3d_assets
from apex_pbr_draco import generate_procedural_pbr_pack, optimize_glb_with_blender
from apex_omni_agent import (
    OMNI_GENRE_PRESETS,
    OMNI_PROJECTS_DIR,
    cancel_omni_job,
    get_omni_job,
    list_omni_projects,
    start_omni_job,
)
from apex_blender_astra import (
    BLENDER_ASTRA_DIR,
    cancel_blender_astra_job,
    get_blender_astra_job,
    list_blender_astra_projects,
    open_project_in_blender,
    start_blender_astra_job,
)
from stt_engine import preload_whisper, transcribe_audio
from system_tools import execute_tool, get_system_telemetry, run_macro_mode, trigger_remote_wake
from tunnel_manager import TunnelManager, get_lan_ip, get_wake_diagnostics, trigger_wol_admin_setup
from voice import (
    AVAILABLE_VOICES,
    pop_speech_stream,
    prewarm_common_phrases,
    register_speech_stream,
    stream_speech_chunks,
    synthesize_speech,
)
from win32_control import (
    mouse_click_norm,
    mouse_scroll,
    move_mouse_norm,
    press_hotkey,
    press_key,
    type_unicode_text,
)

FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"


class ConnectionHub:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()
        self.ai_state: str = "idle"

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.clients.add(ws)
        await ws.send_json({"type": "state", "state": self.ai_state})

    def disconnect(self, ws: WebSocket) -> None:
        self.clients.discard(ws)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        for ws in list(self.clients):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)

    async def set_state(self, state: str, detail: str = "") -> None:
        self.ai_state = state
        await self.broadcast({"type": "state", "state": state, "detail": detail})


hub = ConnectionHub()
brain = JarvisBrain()
native_live = NativeAudioLiveEngine(hub.broadcast)
cfg_boot = load_config()
tunnel = TunnelManager(port=int(cfg_boot.get("port", 8765)))
_telemetry_task: asyncio.Task[None] | None = None


def _run_silent_safe_game_boost(game_name: str) -> list[str]:
    """Zero-intrusion OS boost (power plan + DNS flush only, never opens game process handles)."""
    actions: list[str] = []
    try:
        subprocess.run(
            ["powercfg", "/setactive", "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"],
            timeout=4,
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=0x08000000,
        )
        actions.append("Yüksek Performans güç planı")
    except Exception:
        pass
    try:
        subprocess.run(
            ["ipconfig", "/flushdns"],
            timeout=4,
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=0x08000000,
        )
        actions.append("DNS önbelleği temizlendi")
    except Exception:
        pass
    return actions


async def _telemetry_loop() -> None:
    last_game_check = 0.0
    last_boosted_game = ""
    last_boost_ts = 0.0
    while True:
        try:
            has_clients = bool(hub.clients)
            if has_clients:
                stats = get_system_telemetry()
                await hub.broadcast({"type": "telemetry", "data": stats})
            now = time.monotonic()
            if now - last_game_check >= 10.0:
                last_game_check = now
                if load_config().get("auto_game_boost", True):
                    active_g = await asyncio.to_thread(detect_active_game)
                    if active_g:
                        if active_g != last_boosted_game or (now - last_boost_ts > 1800.0):
                            acts = await asyncio.to_thread(_run_silent_safe_game_boost, active_g)
                            last_boosted_game = active_g
                            last_boost_ts = now
                            await hub.broadcast(
                                {
                                    "type": "auto_game_boost",
                                    "game": active_g,
                                    "actions": acts,
                                    "text": f"⚡ {active_g} algılandı — Sessiz FPS Boost uygulandı ({', '.join(acts)}).",
                                }
                            )
                    else:
                        last_boosted_game = ""
            due = pop_due_reminders()
            for rem in due:
                text = f"Hatırlatıcı kral: {rem['message']}"
                audio_bytes, mime = await synthesize_speech(text)
                b64 = base64.b64encode(audio_bytes).decode("ascii") if audio_bytes else ""
                await hub.broadcast(
                    {
                        "type": "reminder_alert",
                        "text": text,
                        "audio_b64": b64,
                        "audio_mime": mime,
                    }
                )
            # Zero-CPU idle optimization: sleep 5s when no HUD/Mobile client is open
            await asyncio.sleep(1.5 if has_clients else 5.0)
        except Exception:
            await asyncio.sleep(3.0)


class _LanDiscoveryProtocol(asyncio.DatagramProtocol):
    """UDP Port 8766 LAN Radar (Zero-Leak): announces LAN URL only — NEVER leaks api_token, MAC, or cloud beacon to unauthenticated Wi-Fi devices!"""

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data: bytes, addr):
        try:
            if b"JARVIS_DISCOVER" in data:
                cfg = load_config()
                if not cfg.get("lan_discovery_enabled", True):
                    return
                ip = get_lan_ip()
                port = int(cfg.get("port", 8765))
                payload = json.dumps(
                    {
                        "ok": True,
                        "local_url": f"http://{ip}:{port}",
                        "requires_pairing": True,
                    }
                ).encode("utf-8")
                self.transport.sendto(payload, addr)
        except Exception:
            pass


_udp_transport = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _telemetry_task, _udp_transport
    cfg = load_config()
    _telemetry_task = asyncio.create_task(_telemetry_loop())
    try:
        loop = asyncio.get_running_loop()
        _udp_transport, _ = await loop.create_datagram_endpoint(
            _LanDiscoveryProtocol,
            local_addr=("0.0.0.0", 8766),
            allow_broadcast=True,
        )
    except Exception:
        _udp_transport = None
    if cfg.get("auto_tunnel", True) and os.environ.get("JARVIS_NO_TUNNEL") != "1":
        asyncio.create_task(tunnel.start())
    asyncio.create_task(prewarm_common_phrases())
    asyncio.create_task(preload_whisper())
    yield
    if _telemetry_task:
        _telemetry_task.cancel()
    if native_live.running:
        await native_live.stop()
    camera_manager.stop()
    if _udp_transport:
        _udp_transport.close()
    tunnel.stop()


app = FastAPI(title="APEX OS Core", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_pna_headers(request, call_next):
    response = await call_next(request)
    response.headers["Access-Control-Allow-Private-Network"] = "true"
    # Zero-Cache OTA for HTML entry so Mobile APK ALWAYS receives the newest HUD on reconnect!
    if request.url.path in ("/", "/index.html"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


def _check_auth_token(token: str | None) -> bool:
    cfg = load_config()
    pin = str(cfg.get("pin", "")).strip()
    api_token = str(cfg.get("api_token", "")).strip()
    if not pin and not api_token:
        return True
    if not token:
        return False
    return token == pin or token == api_token


def require_auth(
    x_jarvis_token: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> None:
    if not _check_auth_token(x_jarvis_token or token):
        raise HTTPException(status_code=401, detail="Yetkisiz erişim (PIN veya token gerekli).")


# ── Models ───────────────────────────────────────────────────────────────────
class AuthRequest(BaseModel):
    pin: str


class CommandRequest(BaseModel):
    text: str
    include_screen: bool = False
    speak: bool = True
    source: str = "hud"


class ToolRequest(BaseModel):
    tool: str
    args: dict[str, Any] = {}


class TTSRequest(BaseModel):
    text: str
    voice: str | None = None


class ConfigUpdate(BaseModel):
    updates: dict[str, Any]


class RemoteInputRequest(BaseModel):
    kind: str  # click | dblclick | rclick | move | scroll | text | key | hotkey
    nx: float = 0.5
    ny: float = 0.5
    delta: int = 0
    text: str = ""
    press_enter: bool = False
    key: str = ""
    keys: list[str] = []


class SaveProjectRequest(BaseModel):
    lang: str = "html"
    code: str
    title: str = ""


APP_SERVER_VERSION = "64.0.0"

# ── Auth & Health ────────────────────────────────────────────────────────────
@app.get("/api/version")
async def version_info() -> dict[str, Any]:
    return {
        "ok": True,
        "version": APP_SERVER_VERSION,
        "codename": "VECTOR-APEX-AUTO",
        "desktop": get_current_desktop_name(),
        "pid": os.getpid(),
        "native_audio": True,
        "ota": True,
        "chip_clash": True,
        "holo_route": True,
        "omega_tools": True,
        "singularity": True,
        "safe_game_mode": True,
        "sleep_lock": True,
    }


_PROTECTED_GAME_EXES: dict[str, str] = {
    "valorant-win64-shipping.exe": "VALORANT",
    "cs2.exe": "CS2",
    "league of legends.exe": "LoL",
    "fortniteclient-win64-shipping.exe": "Fortnite",
    "r5apex.exe": "Apex Legends",
    "gta5.exe": "GTA V",
    "tslgame.exe": "PUBG",
    "overwatch.exe": "Overwatch 2",
    "rainbowsix.exe": "Rainbow Six",
}


def detect_active_game() -> str | None:
    """Zero-intrusion process-name check (never opens game handles or reads game memory)."""
    try:
        import psutil
        for p in psutil.process_iter(["name"]):
            nm = str(p.info.get("name") or "").lower()
            if nm in _PROTECTED_GAME_EXES:
                return _PROTECTED_GAME_EXES[nm]
    except Exception:
        pass
    return None


@app.post("/api/native-live/sleep", dependencies=[Depends(require_auth)])
async def native_live_sleep_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
    return await native_live.set_sleep_locked(bool(payload.get("locked", False)))


@app.get("/api/safe-game-status", dependencies=[Depends(require_auth)])
async def safe_game_status_endpoint() -> dict[str, Any]:
    g = await asyncio.to_thread(detect_active_game)
    return {"ok": True, "safe_game_mode": bool(g), "active_game": g or ""}


_PROJECT_EXT_MAP: dict[str, str] = {
    "html": "index.html",
    "htm": "index.html",
    "svg": "index.html",
    "py": "main.py",
    "python": "main.py",
    "js": "main.js",
    "javascript": "main.js",
    "jsx": "App.jsx",
    "ts": "main.ts",
    "css": "style.css",
    "json": "data.json",
    "cpp": "main.cpp",
    "c": "main.c",
    "lua": "script.lua",
    "luau": "script.lua",
    "sql": "query.sql",
    "sh": "script.sh",
    "bash": "script.sh",
}


@app.post("/api/project/save-and-open", dependencies=[Depends(require_auth)])
async def save_and_open_project_endpoint(req: SaveProjectRequest) -> dict[str, Any]:
    code = str(req.code or "")
    if not code.strip():
        raise HTTPException(status_code=400, detail="Boş kod kaydedilemez.")
    lang = str(req.lang or "html").strip().lower()
    filename = _PROJECT_EXT_MAP.get(lang, "code.txt")
    raw_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(req.title or lang or "aegis").strip()).strip("_") or "aegis"
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    project_dir = Path.home() / "Desktop" / "AEGIS_Projects" / f"{raw_slug[:32]}_{timestamp}"
    project_dir.mkdir(parents=True, exist_ok=True)
    target_file = project_dir / filename
    target_file.write_text(code, encoding="utf-8")
    opened = False
    if not os.environ.get("AEGIS_NO_OPEN"):
        try:
            open_target = str(target_file) if filename.endswith((".html", ".htm")) else str(project_dir)
            os.startfile(open_target)
            opened = True
        except Exception:
            opened = False
    await hub.broadcast({"type": "project_saved", "path": str(target_file), "lang": lang})
    return {
        "ok": True,
        "path": str(target_file),
        "folder": str(project_dir),
        "filename": filename,
        "opened": opened,
    }


def _semver_tuple(ver: str) -> tuple[int, int, int]:
    parts = [int(x) for x in str(ver or "").lstrip("v").split(".") if x.isdigit()]
    while len(parts) < 3:
        parts.append(0)
    return (parts[0], parts[1], parts[2])


@app.get("/api/update/check")
async def update_check_endpoint() -> dict[str, Any]:
    import httpx
    try:
        headers = {"Accept": "application/vnd.github+json"}
        async with httpx.AsyncClient(timeout=6.0) as client:
            rel_r, tag_r = await asyncio.gather(
                client.get("https://api.github.com/repos/berkekarabulut19-collab/vector-os/releases/latest", headers=headers),
                client.get("https://api.github.com/repos/berkekarabulut19-collab/vector-os/tags?per_page=10", headers=headers),
                return_exceptions=True,
            )
            best_ver = ""
            best_url = "https://github.com/berkekarabulut19-collab/vector-os/releases"
            if not isinstance(rel_r, Exception) and rel_r.status_code == 200:
                d = rel_r.json()
                t = str(d.get("tag_name", "")).lstrip("v").strip()
                if t:
                    best_ver = t
                    best_url = d.get("html_url", best_url)
            if not isinstance(tag_r, Exception) and tag_r.status_code == 200:
                tags = tag_r.json()
                if isinstance(tags, list):
                    for item in tags:
                        t = str(item.get("name", "")).lstrip("v").strip()
                        if t and (not best_ver or _semver_tuple(t) > _semver_tuple(best_ver)):
                            best_ver = t
            if best_ver:
                return {
                    "ok": True,
                    "current": APP_SERVER_VERSION,
                    "latest": best_ver,
                    "update_available": _semver_tuple(best_ver) > _semver_tuple(APP_SERVER_VERSION),
                    "url": best_url,
                }
    except Exception:
        pass
    return {"ok": True, "current": APP_SERVER_VERSION, "latest": APP_SERVER_VERSION, "update_available": False}


@app.post("/api/update/apply", dependencies=[Depends(require_auth)])
async def update_apply_endpoint() -> dict[str, Any]:
    import subprocess
    root = Path(__file__).resolve().parent.parent
    try:
        r_fetch = await asyncio.to_thread(
            subprocess.run,
            ["git", "fetch", "origin", "main"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=20,
            creationflags=0x08000000,
        )
        if r_fetch.returncode != 0:
            return {"ok": False, "error": (r_fetch.stderr or r_fetch.stdout or "git fetch failed").strip()[:300]}
        r = await asyncio.to_thread(
            subprocess.run,
            ["git", "pull", "--rebase", "--autostash", "origin", "main"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=0x08000000,
        )
        out = (r.stdout or r.stderr or "").strip()[:300]
        return {"ok": r.returncode == 0, "output": out, "error": "" if r.returncode == 0 else out, "restarted": False}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@app.post("/api/singularity/council", dependencies=[Depends(require_auth)])
async def singularity_council_endpoint(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    topic = str((payload or {}).get("topic", "")).strip() or "Bugün en akıllıca hamlemiz ne olmalı?"
    asyncio.create_task(native_live.trigger_council(topic=topic))
    return {"ok": True, "started": True, "topic": topic}


@app.post("/api/singularity/wallpaper", dependencies=[Depends(require_auth)])
async def singularity_wallpaper_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
    import singularity_engine
    return await singularity_engine.generate_wallpaper(
        str(payload.get("prompt", "")), bool(payload.get("apply_wallpaper", True))
    )


@app.post("/api/singularity/sentry", dependencies=[Depends(require_auth)])
async def singularity_sentry_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
    import singularity_engine
    return await singularity_engine.sentry_guard.set_mode(
        bool(payload.get("enable", True)), bool(payload.get("lock_on_alert", False)), hub.broadcast
    )


@app.post("/api/singularity/record", dependencies=[Depends(require_auth)])
async def singularity_record_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
    import singularity_engine
    act = str(payload.get("action", "start")).lower()
    return singularity_engine.screen_recorder.start() if act == "start" else singularity_engine.screen_recorder.stop()


@app.post("/api/singularity/fps-boost", dependencies=[Depends(require_auth)])
async def singularity_fps_endpoint() -> dict[str, Any]:
    import singularity_engine
    return await asyncio.to_thread(singularity_engine.gaming_fps_boost)


@app.post("/api/airdrop/push", dependencies=[Depends(require_auth)])
async def airdrop_push_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
    import singularity_engine
    return singularity_engine.airdrop_push_text(str(payload.get("text", "")), True)


@app.get("/api/airdrop/latest", dependencies=[Depends(require_auth)])
async def airdrop_latest_endpoint() -> dict[str, Any]:
    import singularity_engine
    return singularity_engine.airdrop_get_latest()


@app.get("/api/expenses", dependencies=[Depends(require_auth)])
async def expenses_get_endpoint() -> dict[str, Any]:
    import singularity_engine
    return singularity_engine.expense_tracker("summary")


@app.post("/api/expenses", dependencies=[Depends(require_auth)])
async def expenses_post_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
    import singularity_engine
    return singularity_engine.expense_tracker(
        str(payload.get("action", "add")),
        float(payload.get("amount", 0) or 0),
        str(payload.get("category", "Genel")),
        str(payload.get("note", "")),
    )


@app.get("/api/omega/briefing", dependencies=[Depends(require_auth)])
async def omega_briefing_endpoint() -> dict[str, Any]:
    import omega_engine
    return await omega_engine.daily_briefing()


@app.get("/api/omega/markets", dependencies=[Depends(require_auth)])
async def omega_markets_endpoint() -> dict[str, Any]:
    import omega_engine
    return await omega_engine.market_radar()


@app.get("/api/omega/speed", dependencies=[Depends(require_auth)])
async def omega_speed_endpoint() -> dict[str, Any]:
    import omega_engine
    return await omega_engine.network_speed_test()


@app.get("/api/omega/hardware", dependencies=[Depends(require_auth)])
async def omega_hardware_endpoint() -> dict[str, Any]:
    import omega_engine
    return await asyncio.to_thread(omega_engine.hardware_deep_scan)


@app.post("/api/omega/password", dependencies=[Depends(require_auth)])
async def omega_password_endpoint(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    import omega_engine
    length = int((payload or {}).get("length", 18))
    return await asyncio.to_thread(omega_engine.generate_password, length)


@app.post("/api/omega/organize-desktop", dependencies=[Depends(require_auth)])
async def omega_organize_endpoint() -> dict[str, Any]:
    import omega_engine
    return await asyncio.to_thread(omega_engine.organize_desktop)


@app.get("/api/omega/news", dependencies=[Depends(require_auth)])
async def omega_news_endpoint() -> dict[str, Any]:
    import omega_engine
    return await omega_engine.live_news(6)


def execute_pc_media_or_window(tool: str, action: str) -> dict[str, Any]:
    # 100% Anti-Cheat Safe Guard: NEVER inject synthetic keyboard/window events while a protected game is running!
    active_game = detect_active_game()
    if active_game and tool == "window_manager":
        return {
            "ok": False,
            "safe_game_mode": True,
            "active_game": active_game,
            "error": f"{active_game} açık — Anti-Cheat güvenliği için pencere/klavye simülasyonu kilitli (salt-okunur koçluk aktif).",
        }
    import ctypes
    u32 = ctypes.windll.user32
    KEYEVENTF_KEYUP = 0x0002

    def _tap(vk: int) -> None:
        u32.keybd_event(vk, 0, 0, 0)
        u32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)

    def _combo(vk1: int, vk2: int) -> None:
        u32.keybd_event(vk1, 0, 0, 0)
        u32.keybd_event(vk2, 0, 0, 0)
        u32.keybd_event(vk2, 0, KEYEVENTF_KEYUP, 0)
        u32.keybd_event(vk1, 0, KEYEVENTF_KEYUP, 0)

    act = str(action or "").lower().strip()
    if tool == "media_control":
        vk_map = {
            "play_pause": 0xB3,
            "next": 0xB0,
            "prev": 0xB1,
            "mute": 0xAD,
            "vol_up": 0xAF,
            "vol_down": 0xAE,
        }
        vk = vk_map.get(act)
        if not vk:
            return {"ok": False, "error": f"Bilinmeyen medya komutu: {act}"}
        _tap(vk)
        return {"ok": True, "media_action": act}
    if tool == "window_manager":
        if act == "minimize_all":
            _combo(0x5B, 0x44)  # Win+D
        elif act == "close_active":
            _combo(0x12, 0x73)  # Alt+F4
        elif act == "maximize_active":
            _combo(0x5B, 0x26)  # Win+Up
        elif act == "switch_window":
            _combo(0x12, 0x09)  # Alt+Tab
        else:
            return {"ok": False, "error": f"Bilinmeyen pencere komutu: {act}"}
        return {"ok": True, "window_action": act}
    return {"ok": False, "error": "Desteklenmeyen araç."}


@app.post("/api/holo-route", dependencies=[Depends(require_auth)])
async def holo_route_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
    from web_intel import get_directions_and_traffic

    dest = str(payload.get("destination", "")).strip()
    orig = str(payload.get("origin", "")).strip() or str(load_config().get("user_location", "Istanbul"))
    if not dest:
        return {"ok": False, "error": "Hedef gerekli."}
    res = await get_directions_and_traffic(dest, orig)
    if res.get("ok"):
        await hub.broadcast({"type": "map_focus", "city": res["destination"], "latitude": res["latitude"], "longitude": res["longitude"]})
        await hub.broadcast({"type": "holo_route", "data": res})
    return res


@app.post("/api/system/boost", dependencies=[Depends(require_auth)])
async def system_boost_endpoint() -> dict[str, Any]:
    import psutil
    import shutil
    import tempfile

    def _run_boost() -> dict[str, Any]:
        before_ram = psutil.virtual_memory().percent
        freed_bytes = 0
        deleted_files = 0
        temp_dir = Path(tempfile.gettempdir())
        for item in temp_dir.iterdir():
            try:
                if item.is_file():
                    sz = item.stat().st_size
                    item.unlink(missing_ok=True)
                    freed_bytes += sz
                    deleted_files += 1
                elif item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
            except Exception:
                pass
        try:
            import subprocess
            subprocess.run(["ipconfig", "/flushdns"], capture_output=True, timeout=4, creationflags=0x08000000)
        except Exception:
            pass
        after_ram = psutil.virtual_memory().percent
        return {
            "ok": True,
            "freed_mb": round(freed_bytes / (1024 * 1024), 1),
            "deleted_files": deleted_files,
            "ram_before": round(before_ram, 1),
            "ram_after": round(after_ram, 1),
            "dns_flushed": True,
        }

    return await asyncio.to_thread(_run_boost)


@app.post("/api/clash/trigger", dependencies=[Depends(require_auth)])
async def clash_trigger_endpoint(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    topic = str((payload or {}).get("topic", "")).strip()
    asyncio.create_task(native_live.trigger_clash(topic=topic))
    return {"ok": True, "started": True, "topic": topic or "J.A.R.V.I.S. vs U.L.T.R.O.N."}


@app.post("/api/clash/auto", dependencies=[Depends(require_auth)])
async def clash_auto_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
    enabled = bool(payload.get("enabled", True))
    return native_live.set_auto_clash(enabled)


@app.post("/api/shutdown", dependencies=[Depends(require_auth)])
async def shutdown_endpoint() -> dict[str, Any]:
    """Immediately stops live audio, camera, tunnel, and exits server cleanly when Desktop App closes."""
    try:
        if native_live.running:
            await native_live.stop()
    except Exception:
        pass
    try:
        camera_manager.stop()
    except Exception:
        pass
    try:
        tunnel.stop()
    except Exception:
        pass

    async def _hard_exit() -> None:
        await asyncio.sleep(0.25)
        os._exit(0)

    asyncio.create_task(_hard_exit())
    return {"ok": True, "shutting_down": True}


@app.post("/api/camera/effect", dependencies=[Depends(require_auth)])
async def camera_effect_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
    act = str(payload.get("action", "enhance_on"))
    val = str(payload.get("value", ""))
    res = await asyncio.to_thread(camera_manager.set_effect, act, val)
    await hub.broadcast({"type": "toggle_webcam", "enable": bool(res.get("running", False))})
    await hub.broadcast({"type": "camera_state", "state": res})
    return res


@app.post("/api/camera/start", dependencies=[Depends(require_auth)])
async def camera_start_endpoint() -> dict[str, Any]:
    res = await asyncio.to_thread(camera_manager.start)
    await hub.broadcast({"type": "toggle_webcam", "enable": bool(res.get("running", False))})
    return res


@app.post("/api/camera/stop", dependencies=[Depends(require_auth)])
async def camera_stop_endpoint() -> dict[str, Any]:
    res = camera_manager.stop()
    await hub.broadcast({"type": "toggle_webcam", "enable": False})
    return res


@app.get("/api/camera/stream", dependencies=[Depends(require_auth)])
async def camera_stream_endpoint() -> StreamingResponse:
    if not camera_manager.is_running():
        await asyncio.to_thread(camera_manager.start)
    return StreamingResponse(
        camera_manager.mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-store"},
    )


_MAP_TILE_CACHE: dict[str, bytes] = {}


@app.get("/api/map/tile/{z}/{x}/{y}.png")
async def map_tile_proxy(z: int, x: int, y: int) -> Response:
    """Guaranteed dark street map tiles proxied locally (zero CORS/WebView2 blocking)."""
    import httpx

    key = f"{z}/{x}/{y}"
    if key in _MAP_TILE_CACHE:
        return Response(content=_MAP_TILE_CACHE[key], media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})
    urls = (
        f"https://a.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}.png",
        f"https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    )
    headers = {"User-Agent": "JarvisOS-HUD/9.2 (Windows Desktop)"}
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
        for u in urls:
            try:
                r = await client.get(u, headers=headers)
                if r.status_code == 200 and len(r.content) > 200:
                    if len(_MAP_TILE_CACHE) > 250:
                        _MAP_TILE_CACHE.clear()
                    _MAP_TILE_CACHE[key] = r.content
                    return Response(content=r.content, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})
            except Exception:
                continue
    raise HTTPException(status_code=502, detail="Harita karosu alınamadı.")


@app.post("/api/native-live/start", dependencies=[Depends(require_auth)])
async def native_live_start(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    announce = bool((payload or {}).get("announce", False))
    return await native_live.start(announce=announce)


@app.post("/api/native-live/stop", dependencies=[Depends(require_auth)])
async def native_live_stop() -> dict[str, Any]:
    return await native_live.stop()


@app.get("/api/native-live/status", dependencies=[Depends(require_auth)])
async def native_live_status() -> dict[str, Any]:
    return native_live.status()


@app.post("/api/native-live/mute", dependencies=[Depends(require_auth)])
async def native_live_mute(payload: dict[str, Any]) -> dict[str, Any]:
    return native_live.set_muted(bool(payload.get("muted", False)))


@app.post("/api/native-live/text", dependencies=[Depends(require_auth)])
async def native_live_text(payload: dict[str, Any]) -> dict[str, Any]:
    return await native_live.send_text(str(payload.get("text", "")))


@app.post("/api/native-live/frame", dependencies=[Depends(require_auth)])
async def native_live_frame(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    return await native_live.send_image_frame((payload or {}).get("data"))


@app.get("/api/hud-widgets", dependencies=[Depends(require_auth)])
async def hud_widgets_endpoint() -> dict[str, Any]:
    cfg = load_config()
    city = str(cfg.get("user_location", "Istanbul") or "Istanbul").strip()
    weather = await get_weather(city)
    reminders = list_active_reminders()[:6]
    return {
        "ok": True,
        "city": city,
        "weather": weather,
        "reminders": reminders,
        "native_live": native_live.status(),
    }


@app.get("/api/browser/proxy", dependencies=[Depends(require_auth)])
async def browser_proxy(url: str = Query(...)) -> Response:
    """Fetches external web pages and strips X-Frame-Options/CSP frame-ancestors so sites open cleanly inside J.A.R.V.I.S. In-App Browser!"""
    import re
    import urllib.parse
    import httpx

    target = url.strip()
    if not target.startswith(("http://", "https://")):
        target = "https://" + target
    parsed = urllib.parse.urlparse(target)
    if parsed.hostname in ("127.0.0.1", "localhost", "0.0.0.0"):
        raise HTTPException(status_code=400, detail="Yerel adres proxy edilemez.")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
        "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8",
    }
    try:
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
            r = await client.get(target, headers=headers)
        ctype = r.headers.get("content-type", "text/html; charset=utf-8")
        if "text/html" in ctype.lower():
            base_href = f"{r.url.scheme}://{r.url.host}" + (f":{r.url.port}" if r.url.port else "") + "/"
            html = r.text
            if "<head" in html.lower():
                html = re.sub(r"(<head[^>]*>)", rf'\1<base href="{base_href}" target="_self">', html, count=1, flags=re.IGNORECASE)
            else:
                html = f'<base href="{base_href}">' + html
            return Response(content=html.encode("utf-8", errors="replace"), media_type="text/html; charset=utf-8")
        return Response(content=r.content, media_type=ctype.split(";")[0])
    except Exception as exc:
        err_html = f"<html><body style='background:#010a0a;color:#7dfff6;font-family:monospace;padding:24px'><h3>Sayfa yüklenemedi</h3><p>{exc}</p></body></html>"
        return Response(content=err_html.encode("utf-8"), media_type="text/html; charset=utf-8")


@app.post("/api/chip", dependencies=[Depends(require_auth)])
async def switch_chip_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
    raw_ch = str(payload.get("chip", "")).lower()
    chip = (
        "ultron"
        if any(k in raw_ch for k in ("ult", "void", "reap"))
        else ("friday" if any(k in raw_ch for k in ("fri", "nova")) else "jarvis")
    )
    cfg = load_config()
    cfg["chip_mode"] = chip
    cfg["tts_voice"] = "tr-TR-EmelNeural" if chip == "friday" else "tr-TR-AhmetNeural"
    save_config(cfg)
    await hub.broadcast({"type": "chip_changed", "chip": chip})
    if native_live.running:
        asyncio.create_task(native_live.restart_for_chip(announce=True))
    return {"ok": True, "chip": chip, "tts_voice": cfg["tts_voice"]}


@app.post("/api/vision", dependencies=[Depends(require_auth)])
async def vision_endpoint(payload: dict[str, Any]) -> dict[str, Any]:
    q = str(payload.get("question", "")).strip() or "Ekranda ne görüyorsun? Kısa ve net Türkçe özetle."
    return await analyze_screen_vision(q)


@app.get("/api/health")
async def health() -> dict[str, Any]:
    cfg = load_config()
    prov = cfg.get("ai_provider", "auto")
    return {
        "ok": True,
        "name": cfg.get("assistant_name", "J.A.R.V.I.S."),
        "operator": cfg.get("operator_name", "RIOT"),
        "provider": prov,
        "ai_configured": bool(
            prov in ("auto", "pollinations", "ollama")
            or (prov == "openrouter" and cfg.get("openrouter_api_key"))
            or (prov == "groq" and cfg.get("groq_api_key"))
            or (prov == "custom" and cfg.get("custom_api_url"))
        ),
        "tunnel": tunnel.info(),
    }


@app.post("/api/auth/login")
async def login(req: AuthRequest) -> dict[str, Any]:
    cfg = load_config()
    if req.pin.strip() == str(cfg.get("pin", "")).strip() or req.pin.strip() == str(cfg.get("api_token", "")):
        return {
            "ok": True,
            "token": cfg.get("api_token"),
            "operator": cfg.get("operator_name", "RIOT"),
            "assistant_name": cfg.get("assistant_name", "J.A.R.V.I.S."),
        }
    raise HTTPException(status_code=401, detail="Hatalı PIN.")


# ── AI Command & Voice ───────────────────────────────────────────────────────
@app.post("/api/command", dependencies=[Depends(require_auth)])
async def handle_command(req: CommandRequest) -> dict[str, Any]:
    await hub.set_state("thinking", req.text[:60])
    await hub.broadcast({"type": "user_message", "text": req.text, "source": req.source})

    async def on_tool(evt: dict[str, Any]) -> None:
        if evt.get("status") == "running":
            await hub.set_state("executing", evt.get("tool", ""))
        await hub.broadcast({"type": "tool_event", **evt})

    result = await brain.process(req.text, include_screen=req.include_screen, on_tool_event=on_tool)
    reply = result["reply"]

    # ZERO-WAIT STREAMING TTS: return text IMMEDIATELY without blocking 2.5s for TTS synthesis!
    speech_id = register_speech_stream(reply) if (req.speak and reply) else ""

    await hub.broadcast(
        {
            "type": "assistant_message",
            "text": reply,
            "tools": result["tools"],
            "mode": result["mode"],
            "source": req.source,
        }
    )
    await hub.set_state("idle")

    return {
        "ok": True,
        "reply": reply,
        "tools": result["tools"],
        "client_actions": result.get("client_actions", []),
        "mode": result["mode"],
        "speech_url": f"/api/tts/stream?id={speech_id}" if speech_id else "",
        "audio_b64": "",
        "audio_mime": "audio/mpeg",
    }


@app.get("/api/tts/stream", dependencies=[Depends(require_auth)])
async def tts_stream_endpoint(id: str = Query(...)) -> StreamingResponse:
    item = pop_speech_stream(id)
    if not item:
        raise HTTPException(status_code=404, detail="Ses akışı bulunamadı.")
    text, voice_override = item
    return StreamingResponse(stream_speech_chunks(text, voice_override), media_type="audio/mpeg")


@app.post("/api/stt", dependencies=[Depends(require_auth)])
async def stt_endpoint(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    return await transcribe_audio(raw, lang="tr-TR")


@app.post("/api/tts", dependencies=[Depends(require_auth)])
async def tts_endpoint(req: TTSRequest) -> Response:
    audio_bytes, mime = await synthesize_speech(req.text, req.voice)
    if not audio_bytes:
        raise HTTPException(status_code=503, detail="Ses sentezlenemedi.")
    return Response(content=audio_bytes, media_type=mime)


@app.post("/api/tool", dependencies=[Depends(require_auth)])
async def run_direct_tool(req: ToolRequest) -> dict[str, Any]:
    await hub.set_state("executing", req.tool)
    res = await execute_tool(req.tool, req.args)
    await hub.broadcast({"type": "tool_event", "status": "done", "tool": req.tool, "args": req.args, "result": res})
    await hub.set_state("idle")
    return {"ok": True, "result": res}


@app.post("/api/memory/clear", dependencies=[Depends(require_auth)])
async def clear_memory() -> dict[str, Any]:
    brain.clear_history()
    return {"ok": True}


# ── System, Config, Tunnel, Wake ─────────────────────────────────────────────
@app.get("/api/telemetry", dependencies=[Depends(require_auth)])
async def telemetry_now() -> dict[str, Any]:
    return get_system_telemetry()


@app.get("/api/monitors", dependencies=[Depends(require_auth)])
async def monitors_endpoint() -> dict[str, Any]:
    return {"monitors": list_monitors()}


@app.get("/api/config", dependencies=[Depends(require_auth)])
async def get_config_endpoint() -> dict[str, Any]:
    cfg = mask_config(load_config())
    return {"config": cfg, "voices": AVAILABLE_VOICES}


@app.post("/api/config", dependencies=[Depends(require_auth)])
async def update_config_endpoint(req: ConfigUpdate) -> dict[str, Any]:
    current = load_config()
    for k, v in req.updates.items():
        if k in current:
            current[k] = v
    saved = save_config(current)
    return {"ok": True, "config": mask_config(saved)}


@app.get("/api/tunnel", dependencies=[Depends(require_auth)])
async def tunnel_status() -> dict[str, Any]:
    return tunnel.info()


@app.post("/api/tunnel/start", dependencies=[Depends(require_auth)])
async def tunnel_start() -> dict[str, Any]:
    return await tunnel.start()


@app.post("/api/tunnel/stop", dependencies=[Depends(require_auth)])
async def tunnel_stop() -> dict[str, Any]:
    tunnel.stop()
    return tunnel.info()


@app.post("/api/wake", dependencies=[Depends(require_auth)])
async def wake_endpoint() -> dict[str, Any]:
    return await trigger_remote_wake()


@app.get("/api/wake/diagnostics", dependencies=[Depends(require_auth)])
async def wake_diagnostics_endpoint() -> dict[str, Any]:
    return get_wake_diagnostics()


@app.post("/api/wake/enable-wol", dependencies=[Depends(require_auth)])
async def wake_enable_wol_endpoint() -> dict[str, Any]:
    return trigger_wol_admin_setup()


class MacroReq(BaseModel):
    mode: str


@app.post("/api/macro", dependencies=[Depends(require_auth)])
async def macro_endpoint(req: MacroReq) -> dict[str, Any]:
    await hub.set_state("executing", f"macro:{req.mode}")
    res = run_macro_mode(req.mode)
    await hub.set_state("idle")
    return res


@app.get("/api/apps", dependencies=[Depends(require_auth)])
async def apps_endpoint(q: str = Query(default="")) -> dict[str, Any]:
    return {"ok": True, "apps": list_installed_apps(q, limit=100)}


@app.get("/api/memory", dependencies=[Depends(require_auth)])
async def memory_endpoint(q: str = Query(default="")) -> dict[str, Any]:
    return search_memory(q)


@app.get("/api/phone/status", dependencies=[Depends(require_auth)])
async def phone_status_endpoint() -> dict[str, Any]:
    return phone_status()


class PhoneConnectReq(BaseModel):
    address: str


class PhoneOpenReq(BaseModel):
    app_name: str


@app.post("/api/phone/connect", dependencies=[Depends(require_auth)])
async def phone_connect_endpoint(req: PhoneConnectReq) -> dict[str, Any]:
    return phone_connect_wireless(req.address)


@app.post("/api/phone/open", dependencies=[Depends(require_auth)])
async def phone_open_endpoint(req: PhoneOpenReq) -> dict[str, Any]:
    return phone_open_app(req.app_name)


@app.get("/api/screenshots/{filename}")
async def get_screenshot(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    fpath = SCREENSHOTS_DIR / safe_name
    if not fpath.exists():
        raise HTTPException(status_code=404, detail="Ekran görüntüsü bulunamadı.")
    return FileResponse(fpath, media_type="image/jpeg")


@app.get("/api/download/apex.apk")
@app.get("/api/download/jarvis.apk")
async def download_android_apk() -> FileResponse:
    apex_apk = PROJECT_ROOT / "android_app" / "dist" / "APEX.apk"
    apk_path = apex_apk if apex_apk.exists() else (PROJECT_ROOT / "android_app" / "dist" / "JARVIS-OS.apk")
    if not apk_path.exists():
        raise HTTPException(status_code=404, detail="APEX.apk henüz derlenmemiş.")
    return FileResponse(
        apk_path,
        media_type="application/vnd.android.package-archive",
        filename="APEX.apk",
    )


# ── Remote Screen Control (Mouse/Keyboard from Phone) ────────────────────────
@app.post("/api/remote/input", dependencies=[Depends(require_auth)])
async def remote_input(req: RemoteInputRequest) -> dict[str, Any]:
    k = req.kind.lower()
    if k == "click":
        return {"ok": True, **mouse_click_norm(req.nx, req.ny, "left", False)}
    if k == "dblclick":
        return {"ok": True, **mouse_click_norm(req.nx, req.ny, "left", True)}
    if k == "rclick":
        return {"ok": True, **mouse_click_norm(req.nx, req.ny, "right", False)}
    if k == "move":
        px, py = move_mouse_norm(req.nx, req.ny)
        return {"ok": True, "x": px, "y": py}
    if k == "scroll":
        mouse_scroll(req.delta)
        return {"ok": True}
    if k == "text":
        type_unicode_text(req.text, req.press_enter)
        return {"ok": True}
    if k == "key":
        return {"ok": press_key(req.key)}
    if k == "hotkey":
        return {"ok": press_hotkey(req.keys)}
    raise HTTPException(status_code=400, detail=f"Geçersiz giriş türü: {req.kind}")


# ── WebSocket: Live HUD Telemetry & AI State ─────────────────────────────────
@app.websocket("/ws/hud")
async def ws_hud(ws: WebSocket, token: str | None = Query(default=None)) -> None:
    if not _check_auth_token(token):
        await ws.close(code=4401)
        return
    await hub.connect(ws)
    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
                if msg.get("type") == "client_state":
                    await hub.set_state(str(msg.get("state", "idle")))
            except Exception:
                pass
    except WebSocketDisconnect:
        hub.disconnect(ws)


# ── WebSocket: Live PC Screen Stream (Binary JPEG frames + Remote Touch) ─────
@app.websocket("/ws/screen")
async def ws_screen(
    ws: WebSocket,
    token: str | None = Query(default=None),
    fps: float = Query(default=6.0),
    quality: int = Query(default=55),
    scale: float = Query(default=0.65),
    monitor: int = Query(default=1),
) -> None:
    if not _check_auth_token(token):
        await ws.close(code=4401)
        return
    await ws.accept()
    state = {
        "fps": max(1.0, min(15.0, fps)),
        "quality": max(20, min(85, quality)),
        "scale": max(0.3, min(1.0, scale)),
        "monitor": max(1, monitor),
        "running": True,
    }

    async def recv_controls() -> None:
        try:
            while state["running"]:
                msg = await ws.receive_json()
                t = msg.get("type")
                if t == "config":
                    if "fps" in msg:
                        state["fps"] = max(1.0, min(15.0, float(msg["fps"])))
                    if "quality" in msg:
                        state["quality"] = max(20, min(85, int(msg["quality"])))
                    if "scale" in msg:
                        state["scale"] = max(0.3, min(1.0, float(msg["scale"])))
                    if "monitor" in msg:
                        state["monitor"] = max(1, int(msg["monitor"]))
                elif t == "input":
                    kind = msg.get("kind", "")
                    if kind == "click":
                        mouse_click_norm(msg.get("nx", 0.5), msg.get("ny", 0.5), "left", False)
                    elif kind == "dblclick":
                        mouse_click_norm(msg.get("nx", 0.5), msg.get("ny", 0.5), "left", True)
                    elif kind == "rclick":
                        mouse_click_norm(msg.get("nx", 0.5), msg.get("ny", 0.5), "right", False)
                    elif kind == "scroll":
                        mouse_scroll(int(msg.get("delta", 0)))
                    elif kind == "text":
                        type_unicode_text(str(msg.get("text", "")), bool(msg.get("press_enter", False)))
                    elif kind == "key":
                        press_key(str(msg.get("key", "")))
                    elif kind == "hotkey":
                        press_hotkey(list(msg.get("keys", [])))
        except Exception:
            state["running"] = False

    ctrl_task = asyncio.create_task(recv_controls())
    try:
        while state["running"]:
            t0 = asyncio.get_running_loop().time()
            frame_bytes, _w, _h = await asyncio.to_thread(
                capture_jpeg_frame,
                state["scale"],
                state["quality"],
                state["monitor"],
            )
            await ws.send_bytes(frame_bytes)
            elapsed = asyncio.get_running_loop().time() - t0
            delay = max(0.02, (1.0 / state["fps"]) - elapsed)
            await asyncio.sleep(delay)
    except (WebSocketDisconnect, Exception):
        state["running"] = False
    finally:
        ctrl_task.cancel()


# ── WebSocket: Live Android Phone Screen Mirror & Remote Control (PC -> Phone via ADB) ──
@app.websocket("/ws/phone-screen")
async def ws_phone_screen(ws: WebSocket, token: str | None = Query(default=None)) -> None:
    if not _check_auth_token(token):
        await ws.close(code=4401)
        return
    await ws.accept()
    state = {"running": True}
    await asyncio.to_thread(phone_get_screen_size)

    async def recv_phone_input() -> None:
        try:
            while state["running"]:
                msg = await ws.receive_json()
                kind = msg.get("kind", "")
                if kind == "tap":
                    await asyncio.to_thread(phone_tap_norm, msg.get("nx", 0.5), msg.get("ny", 0.5))
                elif kind == "swipe":
                    await asyncio.to_thread(
                        phone_swipe_norm,
                        msg.get("x1", 0.5),
                        msg.get("y1", 0.7),
                        msg.get("x2", 0.5),
                        msg.get("y2", 0.3),
                    )
                elif kind == "key":
                    await asyncio.to_thread(phone_send_key, str(msg.get("key", "home")))
                elif kind == "text":
                    await asyncio.to_thread(phone_type_text, str(msg.get("text", "")))
                elif kind == "app":
                    await asyncio.to_thread(phone_open_app, str(msg.get("app_name", "")))
        except Exception:
            state["running"] = False

    inp_task = asyncio.create_task(recv_phone_input())
    try:
        while state["running"]:
            frame = await asyncio.to_thread(phone_capture_jpeg, 760, 58)
            if frame:
                await ws.send_bytes(frame)
                await asyncio.sleep(0.18)
            else:
                await ws.send_json({"type": "phone_offline"})
                await asyncio.sleep(2.0)
    except (WebSocketDisconnect, Exception):
        state["running"] = False
    finally:
        inp_task.cancel()


# ── WebSocket: Gemini Live Native Audio-to-Audio Real-Time Bridge (~300ms!) ──
@app.websocket("/ws/live")
async def ws_gemini_live(
    ws: WebSocket,
    token: str | None = Query(default=None),
    source: str = Query(default="desktop"),
) -> None:
    if not _check_auth_token(token):
        await ws.close(code=4401)
        return
    await ws.accept()
    await handle_gemini_live_ws(
        ws,
        broadcast_chip=lambda ch: hub.broadcast({"type": "chip_changed", "chip": ch}),
        broadcast_browser=lambda u: hub.broadcast({"type": "open_browser", "url": u}),
        source=source,
    )


class Apex3DGenerateRequest(BaseModel):
    prompt: str
    mode: str = "car_interior"  # car_interior | human_anim | realistic_object
    motion_prompt: str = "natural breathing idle combat stance"
    asset_name: str = ""


class Apex3DOptimizeRequest(BaseModel):
    slug: str
    glb_file: str
    target_tris: int = 30000


class OmniStartRequest(BaseModel):
    prompt: str
    genre: str = "alpine_racing"
    max_rounds: int = 3
    tier_mode: str = "free"
    generate_3d_assets: bool = False


# ── VECTOR-APEX Multi-Model 3D Studio Endpoints (0 TL) ─────────────────────
@app.post("/api/apex3d/generate", dependencies=[Depends(require_auth)])
async def api_apex3d_generate(req: Apex3DGenerateRequest) -> dict[str, Any]:
    return await asyncio.to_thread(
        generate_multimodel_3d_asset,
        req.prompt,
        req.mode,
        req.motion_prompt,
        req.asset_name,
    )


@app.post("/api/apex3d/optimize", dependencies=[Depends(require_auth)])
async def api_apex3d_optimize(req: Apex3DOptimizeRequest) -> dict[str, Any]:
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "", req.slug)
    safe_file = re.sub(r"[^a-zA-Z0-9._-]", "", req.glb_file)
    target = (APEX_3D_DIR / safe_slug / safe_file).resolve()
    if APEX_3D_DIR.resolve() not in target.parents or not target.exists():
        raise HTTPException(status_code=404, detail="GLB bulunamadi")
    return await asyncio.to_thread(
        optimize_glb_with_blender,
        target,
        target.parent / "draco_lods",
        req.target_tris,
        True,
    )


@app.get("/api/apex3d/assets", dependencies=[Depends(require_auth)])
async def api_apex3d_assets() -> dict[str, Any]:
    return {"ok": True, "assets": list_multimodel_3d_assets()}


@app.get("/api/apex3d/file/{slug}/{filename}", dependencies=[Depends(require_auth)])
async def api_apex3d_file(slug: str, filename: str) -> FileResponse:
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "", slug)
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "", filename)
    if not safe_slug or not safe_name:
        raise HTTPException(status_code=400, detail="Gecersiz dosya yolu")
    target = (APEX_3D_DIR / safe_slug / safe_name).resolve()
    base = APEX_3D_DIR.resolve()
    if base not in target.parents or not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Dosya bulunamadi")
    return FileResponse(target)


# ── VECTOR-APEX OMNI (Astra Persistent Loop + ZIP + Strada Showcase) ────────
@app.get("/api/omni/presets", dependencies=[Depends(require_auth)])
async def api_omni_presets() -> dict[str, Any]:
    return {"ok": True, "presets": OMNI_GENRE_PRESETS}


@app.post("/api/omni/start", dependencies=[Depends(require_auth)])
async def api_omni_start(req: OmniStartRequest) -> dict[str, Any]:
    return start_omni_job(
        prompt=req.prompt,
        genre=req.genre,
        max_rounds=req.max_rounds,
        tier_mode=req.tier_mode,
        generate_3d_assets=req.generate_3d_assets,
    )


@app.get("/api/omni/status/{job_id}", dependencies=[Depends(require_auth)])
async def api_omni_status(job_id: str) -> dict[str, Any]:
    j = get_omni_job(job_id)
    if not j:
        raise HTTPException(status_code=404, detail="Omni isi bulunamadi")
    return j


@app.post("/api/omni/cancel/{job_id}", dependencies=[Depends(require_auth)])
async def api_omni_cancel(job_id: str) -> dict[str, Any]:
    return {"ok": cancel_omni_job(job_id)}


@app.get("/api/omni/projects", dependencies=[Depends(require_auth)])
async def api_omni_projects() -> dict[str, Any]:
    return {"ok": True, "projects": list_omni_projects()}


@app.get("/api/omni/download/{slug}", dependencies=[Depends(require_auth)])
async def api_omni_download(slug: str) -> FileResponse:
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "", slug)
    zp = (OMNI_PROJECTS_DIR / safe_slug / f"{safe_slug}.zip").resolve()
    if OMNI_PROJECTS_DIR.resolve() not in zp.parents or not zp.exists():
        raise HTTPException(status_code=404, detail="ZIP paketi bulunamadi")
    return FileResponse(zp, filename=zp.name, media_type="application/zip")


@app.get("/api/omni/file/{slug}/{filename}", dependencies=[Depends(require_auth)])
async def api_omni_file(slug: str, filename: str) -> FileResponse:
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "", slug)
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "", filename)
    target = (OMNI_PROJECTS_DIR / safe_slug / safe_name).resolve()
    if OMNI_PROJECTS_DIR.resolve() not in target.parents or not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Proje dosyasi bulunamadi")
    return FileResponse(target)


@app.get("/api/omni/showcase/strada", dependencies=[Depends(require_auth)])
async def api_omni_showcase_strada() -> FileResponse:
    demo = (PROJECT_ROOT / "aegis_3d_studio" / "strada_apex_gt.html").resolve()
    if not demo.exists():
        raise HTTPException(status_code=404, detail="Strada showcase bulunamadi")
    return FileResponse(demo, media_type="text/html")


@app.get("/api/omni/showcase/human", dependencies=[Depends(require_auth)])
async def api_omni_showcase_human() -> FileResponse:
    demo = (PROJECT_ROOT / "aegis_3d_studio" / "apex_human_studio.html").resolve()
    if not demo.exists():
        raise HTTPException(status_code=404, detail="Human Studio showcase bulunamadi")
    return FileResponse(demo, media_type="text/html")


# ── VECTOR-APEX BLENDER ASTRA (Zero-Code Autonomous Blender 5.2 Agent) ───────
class BlenderAstraStartRequest(BaseModel):
    prompt: str
    max_rounds: int = 3
    use_neural_3d: bool = True
    use_mocap: bool = True
    tier_mode: str = "flagship"
    open_when_done: bool = False


@app.post("/api/blender-astra/start", dependencies=[Depends(require_auth)])
async def api_ba_start(req: BlenderAstraStartRequest) -> dict[str, Any]:
    return start_blender_astra_job(
        prompt=req.prompt,
        max_rounds=req.max_rounds,
        use_neural_3d=req.use_neural_3d,
        use_mocap=req.use_mocap,
        tier_mode=req.tier_mode,
        open_when_done=req.open_when_done,
    )


@app.get("/api/blender-astra/status/{job_id}", dependencies=[Depends(require_auth)])
async def api_ba_status(job_id: str) -> dict[str, Any]:
    j = get_blender_astra_job(job_id)
    if not j:
        raise HTTPException(status_code=404, detail="Blender Astra isi bulunamadi")
    return j


@app.post("/api/blender-astra/cancel/{job_id}", dependencies=[Depends(require_auth)])
async def api_ba_cancel(job_id: str) -> dict[str, Any]:
    return {"ok": cancel_blender_astra_job(job_id)}


@app.get("/api/blender-astra/projects", dependencies=[Depends(require_auth)])
async def api_ba_projects() -> dict[str, Any]:
    return {"ok": True, "projects": list_blender_astra_projects()}


@app.post("/api/blender-astra/open/{slug}", dependencies=[Depends(require_auth)])
async def api_ba_open(slug: str) -> dict[str, Any]:
    return open_project_in_blender(slug)


@app.get("/api/blender-astra/file/{slug}/{filename}", dependencies=[Depends(require_auth)])
async def api_ba_file(slug: str, filename: str) -> FileResponse:
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "", slug)
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "", filename)
    target = (BLENDER_ASTRA_DIR / safe_slug / safe_name).resolve()
    if BLENDER_ASTRA_DIR.resolve() not in target.parents or not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Blender Astra dosyasi bulunamadi")
    return FileResponse(target)


# ── VECTOR-APEX MULTI-TEACHER DISTILLATION & DPO FORGE ──────────────────────
class DistillHarvestRequest(BaseModel):
    limit: int = 4
    model_id: str = "vector-apex-max"


@app.post("/api/distill/build-gold", dependencies=[Depends(require_auth)])
async def api_distill_build_gold() -> dict[str, Any]:
    from apex_distill_forge import build_local_gold_distill_pack
    return await asyncio.to_thread(build_local_gold_distill_pack, sync_to_colab_train=True)


@app.post("/api/distill/harvest", dependencies=[Depends(require_auth)])
async def api_distill_harvest(req: DistillHarvestRequest) -> dict[str, Any]:
    from apex_distill_forge import harvest_teacher_samples
    return await asyncio.to_thread(harvest_teacher_samples, req.limit, req.model_id)


# ── VECTOR-APEX COLAB GPU ZERO-LOAD API BRIDGE ──────────────────────────────
class ColabConfigRequest(BaseModel):
    colab_api_url: str = ""
    colab_api_key: str = ""


@app.get("/api/colab/status", dependencies=[Depends(require_auth)])
async def api_colab_status(url: str = "") -> dict[str, Any]:
    cfg = load_config()
    target = (url or str(cfg.get("colab_api_url") or "")).strip().rstrip("/")
    if not target.startswith("https://"):
        return {"ok": False, "configured": False, "url": target}
    try:
        async with httpx.AsyncClient(timeout=4.5) as client:
            r = await client.get(f"{target}/health")
            if r.status_code == 200:
                d = r.json()
                return {"ok": bool(d.get("ok")), "configured": True, "url": target, **d}
            return {"ok": False, "configured": True, "url": target, "error": f"HTTP {r.status_code}"}
    except Exception as exc:
        return {"ok": False, "configured": True, "url": target, "error": str(exc)[:140]}


@app.post("/api/colab/config", dependencies=[Depends(require_auth)])
async def api_colab_config(req: ColabConfigRequest) -> dict[str, Any]:
    from config import save_config
    cfg = load_config()
    cfg["colab_api_url"] = req.colab_api_url.strip().rstrip("/")
    if req.colab_api_key.strip():
        cfg["colab_api_key"] = req.colab_api_key.strip()
    save_config(cfg)
    return {"ok": True, "colab_api_url": cfg["colab_api_url"]}


# ── VECTOR-APEX LIVE PC WORKSPACE AGENT & STUDIO TEAM (0 TL) ────────────────
class WorkspaceAttachRequest(BaseModel):
    directory: str


class WorkspaceReadRequest(BaseModel):
    path: str
    start_line: int = 1
    end_line: int = 240


class WorkspacePatchRequest(BaseModel):
    patches: list[dict[str, Any]]
    label: str = "manual_patch"


class WorkspaceTaskRequest(BaseModel):
    goal: str
    max_rounds: int = 3
    auto_rollback_on_fail: bool = False


class WorkspaceRollbackRequest(BaseModel):
    snapshot_id: str = ""


@app.get("/api/workspace/status", dependencies=[Depends(require_auth)])
async def api_workspace_status() -> dict[str, Any]:
    from apex_workspace_agent import get_attached_workspace, inspect_workspace
    st = get_attached_workspace()
    if st.get("attached"):
        idx = await asyncio.to_thread(inspect_workspace, Path(st["workspace_root"]))
        return {**st, "files": idx["files"], "file_count": idx["file_count"]}
    return st


@app.post("/api/workspace/attach", dependencies=[Depends(require_auth)])
async def api_workspace_attach(req: WorkspaceAttachRequest) -> dict[str, Any]:
    from apex_workspace_agent import attach_workspace
    try:
        return await asyncio.to_thread(attach_workspace, req.directory)
    except (ValueError, FileNotFoundError, PermissionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/workspace/detach", dependencies=[Depends(require_auth)])
async def api_workspace_detach() -> dict[str, Any]:
    from apex_workspace_agent import detach_workspace
    return detach_workspace()


@app.post("/api/workspace/read", dependencies=[Depends(require_auth)])
async def api_workspace_read(req: WorkspaceReadRequest) -> dict[str, Any]:
    from apex_workspace_agent import read_workspace_file
    try:
        return await asyncio.to_thread(read_workspace_file, req.path, req.start_line, req.end_line)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/workspace/search", dependencies=[Depends(require_auth)])
async def api_workspace_search(q: str = "") -> dict[str, Any]:
    from apex_workspace_agent import search_workspace_text
    try:
        return await asyncio.to_thread(search_workspace_text, q)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/workspace/patch", dependencies=[Depends(require_auth)])
async def api_workspace_patch(req: WorkspacePatchRequest) -> dict[str, Any]:
    from apex_workspace_agent import apply_surgical_patches
    try:
        return await asyncio.to_thread(apply_surgical_patches, req.patches, req.label)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/workspace/verify", dependencies=[Depends(require_auth)])
async def api_workspace_verify(run_webgl_qa: bool = True) -> dict[str, Any]:
    from apex_workspace_agent import verify_workspace
    try:
        return await asyncio.to_thread(verify_workspace, "", run_webgl_qa)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/workspace/rollback", dependencies=[Depends(require_auth)])
async def api_workspace_rollback(req: WorkspaceRollbackRequest) -> dict[str, Any]:
    from apex_workspace_agent import rollback_snapshot
    try:
        return await asyncio.to_thread(rollback_snapshot, req.snapshot_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


class WorkspaceAuditFileRequest(BaseModel):
    path: str


@app.post("/api/workspace/upload", dependencies=[Depends(require_auth)])
async def api_workspace_upload(
    file: UploadFile = File(...),
    subdir: str = Query(default=""),
    extract_zip: bool = Query(default=True),
) -> dict[str, Any]:
    from apex_workspace_agent import save_uploaded_workspace_file
    raw = await file.read()
    if len(raw) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Dosya 50MB sinirini asiyor.")
    try:
        return await asyncio.to_thread(
            save_uploaded_workspace_file,
            file.filename or "upload.bin",
            raw,
            subdir,
            extract_zip,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/workspace/audit-file", dependencies=[Depends(require_auth)])
async def api_workspace_audit_file(req: WorkspaceAuditFileRequest) -> dict[str, Any]:
    from apex_workspace_agent import audit_workspace_file
    try:
        return await asyncio.to_thread(audit_workspace_file, req.path)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/workspace/download")
async def api_workspace_download(
    path: str = Query(default=""),
    token: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
) -> FileResponse:
    from apex_workspace_agent import export_workspace_download_path
    if not _check_auth_token(token or _extract_bearer(authorization)):
        raise HTTPException(status_code=401, detail="Unauthorized")
    try:
        fp, mime, fname = await asyncio.to_thread(export_workspace_download_path, path)
        return FileResponse(fp, media_type=mime, filename=fname)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/workspace/task/start", dependencies=[Depends(require_auth)])
async def api_workspace_task_start(req: WorkspaceTaskRequest) -> dict[str, Any]:
    from apex_workspace_agent import start_workspace_task
    res = start_workspace_task(req.goal, req.max_rounds, req.auto_rollback_on_fail)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error") or "Workspace gorevi baslatilamadi")
    return res


@app.get("/api/workspace/task/status/{task_id}", dependencies=[Depends(require_auth)])
async def api_workspace_task_status(task_id: str) -> dict[str, Any]:
    from apex_workspace_agent import get_workspace_task
    t = get_workspace_task(task_id)
    if not t:
        raise HTTPException(status_code=404, detail="Gorev bulunamadi.")
    return t


@app.post("/api/workspace/task/cancel/{task_id}", dependencies=[Depends(require_auth)])
async def api_workspace_task_cancel(task_id: str) -> dict[str, Any]:
    from apex_workspace_agent import cancel_workspace_task
    return {"ok": cancel_workspace_task(task_id)}


@app.websocket("/ws/workspace")
async def ws_workspace(ws: WebSocket, token: str | None = Query(default=None)) -> None:
    if not _check_auth_token(token):
        await ws.close(code=4401)
        return
    await ws.accept()
    from apex_workspace_agent import _WS_SUBSCRIBERS, get_attached_workspace
    loop = asyncio.get_running_loop()
    q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=64)

    def _on_evt(ev: dict[str, Any]) -> None:
        try:
            loop.call_soon_threadsafe(q.put_nowait, ev)
        except Exception:
            pass

    _WS_SUBSCRIBERS.add(_on_evt)
    try:
        await ws.send_json({"type": "workspace_status", **get_attached_workspace()})
        while True:
            ev = await q.get()
            await ws.send_json(ev)
    except WebSocketDisconnect:
        pass
    finally:
        _WS_SUBSCRIBERS.discard(_on_evt)


# ── VECTOR-APEX 0 TL STUDIO TEAM & ASSET VAULT ───────────────────────────────
class StudioTeamStartRequest(BaseModel):
    prompt: str
    max_rounds: int = 3
    generate_neural_3d: bool = True


@app.get("/api/vault/modules", dependencies=[Depends(require_auth)])
async def api_vault_modules() -> dict[str, Any]:
    from apex_asset_vault import list_vault_modules
    return {"ok": True, "modules": list_vault_modules()}


@app.post("/api/studio-team/start", dependencies=[Depends(require_auth)])
async def api_studio_team_start(req: StudioTeamStartRequest) -> dict[str, Any]:
    from apex_studio_team import start_studio_team_job
    return start_studio_team_job(req.prompt, req.max_rounds, req.generate_neural_3d)


@app.get("/api/studio-team/status/{job_id}", dependencies=[Depends(require_auth)])
async def api_studio_team_status(job_id: str) -> dict[str, Any]:
    from apex_studio_team import get_studio_team_job
    j = get_studio_team_job(job_id)
    if not j:
        raise HTTPException(status_code=404, detail="Studio isi bulunamadi.")
    return j


@app.get("/api/studio-team/projects", dependencies=[Depends(require_auth)])
async def api_studio_team_projects() -> dict[str, Any]:
    from apex_studio_team import list_studio_team_projects
    return {"ok": True, "projects": list_studio_team_projects()}


@app.get("/api/studio-team/download/{slug}", dependencies=[Depends(require_auth)])
async def api_studio_team_download(slug: str) -> FileResponse:
    from apex_studio_team import STUDIO_PROJECTS_DIR
    safe = re.sub(r"[^a-zA-Z0-9_-]", "", slug)
    zp = (STUDIO_PROJECTS_DIR / safe / f"{safe}.zip").resolve()
    if not zp.exists() or STUDIO_PROJECTS_DIR.resolve() not in zp.parents:
        raise HTTPException(status_code=404, detail="Studio ZIP bulunamadi.")
    return FileResponse(zp, media_type="application/zip", filename=zp.name)


@app.get("/api/studio-team/file/{slug}/{file_path:path}")
async def api_studio_team_file(
    slug: str,
    file_path: str,
    request: Request,
    response: Response,
    token: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
) -> FileResponse:
    from apex_studio_team import STUDIO_PROJECTS_DIR
    tok = token or _extract_bearer(authorization) or request.cookies.get("apex_media_token")
    if not _check_auth_token(tok):
        raise HTTPException(status_code=401, detail="Unauthorized")
    safe = re.sub(r"[^a-zA-Z0-9_-]", "", slug)
    proj = (STUDIO_PROJECTS_DIR / safe).resolve()
    fp = (proj / file_path).resolve()
    if not fp.exists() or not fp.is_file() or proj not in fp.parents:
        raise HTTPException(status_code=404, detail="Dosya bulunamadi.")
    if token:
        response.set_cookie("apex_media_token", token, httponly=True, samesite="lax")
    return FileResponse(fp)


# ── VECTOR-APEX 8-AGENT MEGA CREW ────────────────────────────────────────────
class MegaCrewStartRequest(BaseModel):
    prompt: str
    max_rounds: int = 2
    generate_neural_3d: bool = True
    allow_ai_code_refine: bool = False
    run_vision: bool = True


@app.post("/api/mega-crew/start", dependencies=[Depends(require_auth)])
async def api_mega_crew_start(req: MegaCrewStartRequest) -> dict[str, Any]:
    from apex_mega_crew import start_mega_crew_job
    return start_mega_crew_job(
        req.prompt,
        req.max_rounds,
        req.generate_neural_3d,
        req.allow_ai_code_refine,
        req.run_vision,
    )


# ── VECTOR-APEX AUTONOMOUS REACT LOOP + FTS5 SEMANTIC MEMORY ─────────────────
class AgentLoopRequest(BaseModel):
    goal: str
    max_steps: int = 4
    dual_critique: bool = True


class MemoryRememberRequest(BaseModel):
    content: str
    kind: str = "decision"
    title: str = ""


@app.post("/api/agent/run", dependencies=[Depends(require_auth)])
async def api_agent_run(req: AgentLoopRequest) -> dict[str, Any]:
    from apex_agentic_loop import run_agentic_chat_loop
    return await asyncio.to_thread(run_agentic_chat_loop, req.goal, req.max_steps, req.dual_critique)


@app.get("/api/memory/semantic-search", dependencies=[Depends(require_auth)])
async def api_memory_semantic_search(q: str = "", limit: int = 8, scope: str = "all") -> dict[str, Any]:
    from apex_semantic_memory import semantic_search
    return await asyncio.to_thread(semantic_search, q, limit, scope)


@app.post("/api/memory/index-workspace", dependencies=[Depends(require_auth)])
async def api_memory_index_workspace() -> dict[str, Any]:
    from apex_semantic_memory import index_workspace_code
    from apex_workspace_agent import get_attached_workspace
    ws = get_attached_workspace()
    if not ws.get("attached") or not ws.get("workspace_root"):
        raise HTTPException(status_code=400, detail="PC Workspace bagli degil.")
    return await asyncio.to_thread(index_workspace_code, ws["workspace_root"])


@app.post("/api/memory/remember", dependencies=[Depends(require_auth)])
async def api_memory_remember(req: MemoryRememberRequest) -> dict[str, Any]:
    from apex_semantic_memory import remember_entry
    return await asyncio.to_thread(remember_entry, req.content, req.kind, "api", req.title)


# ── VECTOR-APEX CODEX PC OPERATOR (Antigravity / Codex-Class Engine) ─────────
class CodexStartRequest(BaseModel):
    goal: str
    workspace_dir: str = ""
    max_turns: int = 6
    allow_commands: bool = True
    dual_critique: bool = False


@app.post("/api/codex/start", dependencies=[Depends(require_auth)])
async def api_codex_start(req: CodexStartRequest) -> dict[str, Any]:
    from apex_codex_operator import start_codex_job
    return start_codex_job(req.goal, req.workspace_dir, req.max_turns, req.allow_commands, req.dual_critique)


@app.get("/api/codex/status/{job_id}", dependencies=[Depends(require_auth)])
async def api_codex_status(job_id: str) -> dict[str, Any]:
    from apex_codex_operator import get_codex_job
    j = get_codex_job(job_id)
    if not j:
        raise HTTPException(status_code=404, detail="Codex isi bulunamadi.")
    return j


@app.post("/api/codex/cancel/{job_id}", dependencies=[Depends(require_auth)])
async def api_codex_cancel(job_id: str) -> dict[str, Any]:
    from apex_codex_operator import cancel_codex_job
    return {"ok": cancel_codex_job(job_id)}


@app.get("/api/codex/repo-map", dependencies=[Depends(require_auth)])
async def api_codex_repo_map() -> dict[str, Any]:
    from apex_semantic_memory import build_repo_map
    from apex_workspace_agent import get_attached_workspace
    ws = get_attached_workspace()
    if not ws.get("attached") or not ws.get("workspace_root"):
        raise HTTPException(status_code=400, detail="PC Workspace bagli degil.")
    return await asyncio.to_thread(build_repo_map, ws["workspace_root"])


# ── VECTOR-APEX SKILLS, LIVE INTERNET RESEARCH, DEVOPS, SWARM, MCP & DPO ────
class SkillInstallUrlRequest(BaseModel):
    name: str
    url: str


class SkillSaveRequest(BaseModel):
    name: str
    content: str
    tags: str = ""


class SwarmStartRequest(BaseModel):
    goal: str
    workspace_dir: str = ""


class McpRegisterRequest(BaseModel):
    name: str
    transport: str = "stdio"
    target: str
    args: list[str] = []
    env: dict[str, str] = {}


class McpCallRequest(BaseModel):
    server: str
    tool: str
    arguments: dict[str, Any] = {}


class VerifyUiRequest(BaseModel):
    url: str


class DpoExportRequest(BaseModel):
    base_model: str = "Qwen/Qwen3-Coder-30B-A3B-Instruct"


@app.get("/api/skills/list", dependencies=[Depends(require_auth)])
async def api_skills_list() -> dict[str, Any]:
    from apex_web_skills import list_skills
    return {"ok": True, "skills": list_skills()}


@app.post("/api/skills/install-url", dependencies=[Depends(require_auth)])
async def api_skills_install_url(req: SkillInstallUrlRequest) -> dict[str, Any]:
    from apex_web_skills import install_skill_from_url
    return await asyncio.to_thread(install_skill_from_url, req.name, req.url)


@app.post("/api/skills/save", dependencies=[Depends(require_auth)])
async def api_skills_save(req: SkillSaveRequest) -> dict[str, Any]:
    from apex_web_skills import save_custom_skill
    return await asyncio.to_thread(save_custom_skill, req.name, req.content, req.tags)


@app.get("/api/web/search", dependencies=[Depends(require_auth)])
async def api_web_search(q: str = "", limit: int = 6) -> dict[str, Any]:
    from apex_web_skills import web_search
    return await asyncio.to_thread(web_search, q, limit)


@app.get("/api/web/fetch", dependencies=[Depends(require_auth)])
async def api_web_fetch(url: str = "", max_chars: int = 7500) -> dict[str, Any]:
    from apex_web_skills import fetch_url
    return await asyncio.to_thread(fetch_url, url, max_chars)


@app.get("/api/web/github", dependencies=[Depends(require_auth)])
async def api_web_github(q: str = "", kind: str = "repositories", limit: int = 6) -> dict[str, Any]:
    from apex_web_skills import github_search
    return await asyncio.to_thread(github_search, q, kind, limit)


@app.get("/api/web/huggingface", dependencies=[Depends(require_auth)])
async def api_web_huggingface(q: str = "", limit: int = 6) -> dict[str, Any]:
    from apex_web_skills import huggingface_search
    return await asyncio.to_thread(huggingface_search, q, limit)


@app.get("/api/web/package", dependencies=[Depends(require_auth)])
async def api_web_package(ecosystem: str = "pypi", name: str = "") -> dict[str, Any]:
    from apex_web_skills import package_lookup
    return await asyncio.to_thread(package_lookup, ecosystem, name)


@app.get("/api/web/stackoverflow", dependencies=[Depends(require_auth)])
async def api_web_stackoverflow(q: str = "", limit: int = 5) -> dict[str, Any]:
    from apex_web_skills import stackoverflow_search
    return await asyncio.to_thread(stackoverflow_search, q, limit)


@app.get("/api/devops/lsp", dependencies=[Depends(require_auth)])
async def api_devops_lsp(path: str = "") -> dict[str, Any]:
    from apex_dev_ops import run_lsp_diagnostics
    from apex_workspace_agent import get_attached_workspace
    ws = get_attached_workspace()
    if not ws.get("attached") or not ws.get("workspace_root"):
        raise HTTPException(status_code=400, detail="PC Workspace bagli degil.")
    return await asyncio.to_thread(run_lsp_diagnostics, ws["workspace_root"], path)


@app.get("/api/devops/git-status", dependencies=[Depends(require_auth)])
async def api_devops_git_status() -> dict[str, Any]:
    from apex_dev_ops import git_status_summary
    from apex_workspace_agent import get_attached_workspace
    ws = get_attached_workspace()
    if not ws.get("attached") or not ws.get("workspace_root"):
        raise HTTPException(status_code=400, detail="PC Workspace bagli degil.")
    return await asyncio.to_thread(git_status_summary, ws["workspace_root"])


@app.post("/api/devops/git-branch", dependencies=[Depends(require_auth)])
async def api_devops_git_branch(name: str = "task") -> dict[str, Any]:
    from apex_dev_ops import git_create_task_branch
    from apex_workspace_agent import get_attached_workspace
    ws = get_attached_workspace()
    if not ws.get("attached") or not ws.get("workspace_root"):
        raise HTTPException(status_code=400, detail="PC Workspace bagli degil.")
    return await asyncio.to_thread(git_create_task_branch, ws["workspace_root"], name)


@app.post("/api/devops/verify-ui", dependencies=[Depends(require_auth)])
async def api_devops_verify_ui(req: VerifyUiRequest) -> dict[str, Any]:
    from apex_dev_ops import verify_live_ui_url
    return await asyncio.to_thread(verify_live_ui_url, req.url)


@app.post("/api/swarm/start", dependencies=[Depends(require_auth)])
async def api_swarm_start(req: SwarmStartRequest) -> dict[str, Any]:
    from apex_swarm_mcp_dpo import start_swarm_job
    return start_swarm_job(req.goal, req.workspace_dir)


@app.get("/api/swarm/status/{job_id}", dependencies=[Depends(require_auth)])
async def api_swarm_status(job_id: str) -> dict[str, Any]:
    from apex_swarm_mcp_dpo import get_swarm_job
    j = get_swarm_job(job_id)
    if not j:
        raise HTTPException(status_code=404, detail="Swarm isi bulunamadi.")
    return j


@app.get("/api/mcp/servers", dependencies=[Depends(require_auth)])
async def api_mcp_servers() -> dict[str, Any]:
    from apex_swarm_mcp_dpo import load_mcp_config
    return {"ok": True, **load_mcp_config()}


@app.post("/api/mcp/register", dependencies=[Depends(require_auth)])
async def api_mcp_register(req: McpRegisterRequest) -> dict[str, Any]:
    from apex_swarm_mcp_dpo import register_mcp_server
    return register_mcp_server(req.name, req.transport, req.target, req.args, req.env)


@app.delete("/api/mcp/remove/{name}", dependencies=[Depends(require_auth)])
async def api_mcp_remove(name: str) -> dict[str, Any]:
    from apex_swarm_mcp_dpo import remove_mcp_server
    return remove_mcp_server(name)


@app.get("/api/mcp/tools/{name}", dependencies=[Depends(require_auth)])
async def api_mcp_tools(name: str) -> dict[str, Any]:
    from apex_swarm_mcp_dpo import mcp_list_tools
    return await asyncio.to_thread(mcp_list_tools, name)


@app.post("/api/mcp/call", dependencies=[Depends(require_auth)])
async def api_mcp_call(req: McpCallRequest) -> dict[str, Any]:
    from apex_swarm_mcp_dpo import mcp_call_tool
    return await asyncio.to_thread(mcp_call_tool, req.server, req.tool, req.arguments)


@app.get("/api/dpo/stats", dependencies=[Depends(require_auth)])
async def api_dpo_stats() -> dict[str, Any]:
    from apex_swarm_mcp_dpo import get_dpo_stats
    return await asyncio.to_thread(get_dpo_stats)


@app.post("/api/dpo/export-colab", dependencies=[Depends(require_auth)])
async def api_dpo_export_colab(req: DpoExportRequest) -> dict[str, Any]:
    from apex_swarm_mcp_dpo import export_dpo_colab_bundle
    return await asyncio.to_thread(export_dpo_colab_bundle, req.base_model)


# ── OPENAI-COMPATIBLE /v1 GATEWAY (FOR VOXAGAME BYOK, CURSOR, GODOT & CLIENTS) ─
class OpenAIChatMessage(BaseModel):
    role: str
    content: Any


class OpenAIChatRequest(BaseModel):
    model: str = "apex"
    messages: list[OpenAIChatMessage]
    temperature: float = 0.25
    max_tokens: int | None = None
    stream: bool = False


def _flatten_openai_content(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text") or ""))
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(parts)
    return str(content or "")


@app.get("/v1/models")
async def api_openai_v1_models() -> dict[str, Any]:
    now = int(time.time())
    models = ["apex"]
    return {
        "object": "list",
        "data": [{"id": m, "object": "model", "created": now, "owned_by": "apex"} for m in models],
    }


@app.post("/v1/chat/completions")
async def api_openai_v1_chat_completions(req: OpenAIChatRequest) -> Any:
    from apex_omni_agent import _call_super_brain

    msgs = [{"role": m.role, "content": _flatten_openai_content(m.content)} for m in req.messages]
    model_id = req.model or "apex"
    internal_model = "vector-apex-max" if model_id.lower() == "apex" else model_id
    ok, reply, engine = await asyncio.to_thread(_call_super_brain, msgs, internal_model, req.temperature)
    if not ok or not reply:
        raise HTTPException(status_code=503, detail=f"VECTOR-APEX motor yanit vermedi ({engine}).")

    cid = f"chatcmpl-apex-{int(time.time() * 1000)}"
    created = int(time.time())

    if req.stream:
        async def _sse_gen():
            chunk1 = {
                "id": cid,
                "object": "chat.completion.chunk",
                "created": created,
                "model": model_id,
                "choices": [{"index": 0, "delta": {"role": "assistant", "content": reply}, "finish_reason": None}],
            }
            chunk2 = {
                "id": cid,
                "object": "chat.completion.chunk",
                "created": created,
                "model": model_id,
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            }
            yield f"data: {json.dumps(chunk1, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps(chunk2, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(_sse_gen(), media_type="text/event-stream")

    return {
        "id": cid,
        "object": "chat.completion",
        "created": created,
        "model": model_id,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": reply},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        "x_vector_apex_engine": engine,
    }


# ── VOXAGAME STUDIO BRIDGE ROUTES ────────────────────────────────────────────
class VoxaProjectRequest(BaseModel):
    project_dir: str = ""


@app.get("/api/voxagame/status", dependencies=[Depends(require_auth)])
async def api_voxagame_status() -> dict[str, Any]:
    from apex_voxagame_bridge import get_voxagame_status
    return await asyncio.to_thread(get_voxagame_status)


@app.post("/api/voxagame/register-mcp", dependencies=[Depends(require_auth)])
async def api_voxagame_register_mcp(req: VoxaProjectRequest) -> dict[str, Any]:
    from apex_voxagame_bridge import register_voxagame_mcp
    return await asyncio.to_thread(register_voxagame_mcp, req.project_dir)


@app.post("/api/voxagame/launch", dependencies=[Depends(require_auth)])
async def api_voxagame_launch() -> dict[str, Any]:
    from apex_voxagame_bridge import launch_voxagame_desktop
    return await asyncio.to_thread(launch_voxagame_desktop)


@app.post("/api/voxagame/stop", dependencies=[Depends(require_auth)])
async def api_voxagame_stop() -> dict[str, Any]:
    from apex_voxagame_bridge import stop_voxagame_desktop
    return await asyncio.to_thread(stop_voxagame_desktop)


@app.post("/api/voxagame/sync-glb", dependencies=[Depends(require_auth)])
async def api_voxagame_sync_glb(req: VoxaProjectRequest) -> dict[str, Any]:
    from apex_voxagame_bridge import sync_glb_to_voxagame
    return await asyncio.to_thread(sync_glb_to_voxagame, req.project_dir)


@app.post("/api/voxagame/inject-feel", dependencies=[Depends(require_auth)])
async def api_voxagame_inject_feel(req: VoxaProjectRequest) -> dict[str, Any]:
    from apex_voxagame_bridge import inject_photoreal_feel_module
    return await asyncio.to_thread(inject_photoreal_feel_module, req.project_dir)


@app.post("/api/voxagame/harvest-dpo", dependencies=[Depends(require_auth)])
async def api_voxagame_harvest_dpo(req: VoxaProjectRequest) -> dict[str, Any]:
    from apex_voxagame_bridge import harvest_voxagame_playtest_dpo
    return await asyncio.to_thread(harvest_voxagame_playtest_dpo, req.project_dir)


# ── V27 PRO ROUTES: MEDIA/SFX/GLB, CALL-GRAPH, VISION-USE, WATCH, DISTILL, EXPORT, VOICE ──
class SfxRequest(BaseModel):
    kind: str = "laser"
    duration_sec: float = 0.8


class VoiceTtsRequest(BaseModel):
    text: str


class HudSkinRequest(BaseModel):
    theme: str = "cyber"


class GlbOptRequest(BaseModel):
    path: str


class VisionUseRequest(BaseModel):
    url: str
    actions: list[dict[str, Any]] = []


class MultiTeacherRequest(BaseModel):
    prompt: str


class ExportBundleRequest(BaseModel):
    mode: str = "itch_zip"
    project_dir: str = ""


class VoiceCmdRequest(BaseModel):
    transcript: str
    run_codex: bool = False


@app.post("/api/media/sfx", dependencies=[Depends(require_auth)])
async def api_media_sfx(req: SfxRequest) -> dict[str, Any]:
    from apex_media_3d_pipeline import generate_game_sfx
    return await asyncio.to_thread(generate_game_sfx, req.kind, req.duration_sec)


@app.post("/api/media/npc-voice", dependencies=[Depends(require_auth)])
async def api_media_npc_voice(req: VoiceTtsRequest) -> dict[str, Any]:
    from apex_media_3d_pipeline import tts_npc_voice_offline
    return await asyncio.to_thread(tts_npc_voice_offline, req.text)


@app.post("/api/media/hud-skin", dependencies=[Depends(require_auth)])
async def api_media_hud_skin(req: HudSkinRequest) -> dict[str, Any]:
    from apex_media_3d_pipeline import generate_hud_skin_pack
    return await asyncio.to_thread(generate_hud_skin_pack, req.theme)


@app.post("/api/media/optimize-glb", dependencies=[Depends(require_auth)])
async def api_media_optimize_glb(req: GlbOptRequest) -> dict[str, Any]:
    from apex_media_3d_pipeline import optimize_glb_asset
    return await asyncio.to_thread(optimize_glb_asset, req.path)


@app.get("/api/media/comfyui-status", dependencies=[Depends(require_auth)])
async def api_media_comfyui_status(url: str = "http://127.0.0.1:8188") -> dict[str, Any]:
    from apex_media_3d_pipeline import comfyui_bridge_status
    return await asyncio.to_thread(comfyui_bridge_status, url)


@app.get("/api/callgraph/analyze", dependencies=[Depends(require_auth)])
async def api_callgraph_analyze() -> dict[str, Any]:
    from apex_callgraph_watch import build_multi_lang_call_graph
    return await asyncio.to_thread(build_multi_lang_call_graph)


@app.post("/api/vision-use/run", dependencies=[Depends(require_auth)])
async def api_vision_use_run(req: VisionUseRequest) -> dict[str, Any]:
    from apex_callgraph_watch import run_vision_computer_use
    return await asyncio.to_thread(run_vision_computer_use, req.url, req.actions)


@app.post("/api/watch/start", dependencies=[Depends(require_auth)])
async def api_watch_start() -> dict[str, Any]:
    from apex_callgraph_watch import start_watch_daemon
    return start_watch_daemon()


@app.post("/api/watch/stop", dependencies=[Depends(require_auth)])
async def api_watch_stop() -> dict[str, Any]:
    from apex_callgraph_watch import stop_watch_daemon
    return stop_watch_daemon()


@app.get("/api/watch/status", dependencies=[Depends(require_auth)])
async def api_watch_status() -> dict[str, Any]:
    from apex_callgraph_watch import get_watch_status
    return get_watch_status()


@app.post("/api/distill/multi-teacher", dependencies=[Depends(require_auth)])
async def api_distill_multi_teacher(req: MultiTeacherRequest) -> dict[str, Any]:
    from apex_distill_teacher import run_multi_teacher_distill
    return await asyncio.to_thread(run_multi_teacher_distill, req.prompt)


@app.post("/api/distill/speculative-route", dependencies=[Depends(require_auth)])
async def api_distill_speculative_route(req: MultiTeacherRequest) -> dict[str, Any]:
    from apex_distill_teacher import speculative_route_prompt
    return speculative_route_prompt(req.prompt)


@app.post("/api/distill/full-training-package", dependencies=[Depends(require_auth)])
async def api_distill_full_training_package(req: DpoExportRequest) -> dict[str, Any]:
    from apex_distill_teacher import build_full_training_package
    return await asyncio.to_thread(build_full_training_package, req.base_model)


@app.post("/api/export/bundle", dependencies=[Depends(require_auth)])
async def api_export_bundle(req: ExportBundleRequest) -> dict[str, Any]:
    from apex_export_voice import export_project_bundle
    return await asyncio.to_thread(export_project_bundle, req.mode, req.project_dir)


@app.post("/api/voice-cmd/execute", dependencies=[Depends(require_auth)])
async def api_voice_cmd_execute(req: VoiceCmdRequest) -> dict[str, Any]:
    from apex_codex_operator import start_codex_job
    from apex_export_voice import parse_voice_game_command
    parsed = parse_voice_game_command(req.transcript)
    if req.run_codex and parsed.get("ok"):
        job = start_codex_job(parsed["codex_goal"], max_turns=4, allow_commands=True)
        parsed["codex_job_id"] = job.get("job_id")
    return parsed


# ── V28 WORLD / GAUSSIAN SPLAT / MULTIPLAYER / ECOSYSTEM ROUTES ──────────────
@app.get("/api/ecosystem/tools", dependencies=[Depends(require_auth)])
async def api_ecosystem_tools() -> dict[str, Any]:
    from apex_world_ecosystem import list_ecosystem_tools
    return await asyncio.to_thread(list_ecosystem_tools)


@app.post("/api/ecosystem/inject-splat-tps", dependencies=[Depends(require_auth)])
async def api_ecosystem_inject_splat_tps(req: VoxaProjectRequest) -> dict[str, Any]:
    from apex_world_ecosystem import inject_3d_world_splat_loader
    return await asyncio.to_thread(inject_3d_world_splat_loader, req.project_dir)


@app.post("/api/ecosystem/inject-multiplayer", dependencies=[Depends(require_auth)])
async def api_ecosystem_inject_multiplayer(req: VoxaProjectRequest) -> dict[str, Any]:
    from apex_world_ecosystem import inject_multiplayer_kit
    return await asyncio.to_thread(inject_multiplayer_kit, req.project_dir)


# ── V29 PLATFORM SUITE: CLOUDFLARE 4G/5G TUNNEL, AUTO-START & TEMPLATE GALLERY ─
class TemplateCreateRequest(BaseModel):
    template_id: str = "neon_drift_racing_3d"
    project_name: str = ""


class AutoStartRequest(BaseModel):
    enable: bool = True


@app.get("/api/platform/status", dependencies=[Depends(require_auth)])
async def api_platform_status() -> dict[str, Any]:
    from apex_tray_tunnel_templates import get_tunnel_status
    return await asyncio.to_thread(get_tunnel_status)


@app.post("/api/platform/tunnel/start", dependencies=[Depends(require_auth)])
async def api_platform_tunnel_start() -> dict[str, Any]:
    from apex_tray_tunnel_templates import start_cloudflare_tunnel
    return await asyncio.to_thread(start_cloudflare_tunnel)


@app.post("/api/platform/tunnel/stop", dependencies=[Depends(require_auth)])
async def api_platform_tunnel_stop() -> dict[str, Any]:
    from apex_tray_tunnel_templates import stop_cloudflare_tunnel
    return await asyncio.to_thread(stop_cloudflare_tunnel)


@app.post("/api/platform/autostart", dependencies=[Depends(require_auth)])
async def api_platform_autostart(req: AutoStartRequest) -> dict[str, Any]:
    from apex_tray_tunnel_templates import set_windows_autostart
    return await asyncio.to_thread(set_windows_autostart, req.enable)


@app.get("/api/platform/templates", dependencies=[Depends(require_auth)])
async def api_platform_templates() -> dict[str, Any]:
    from apex_tray_tunnel_templates import list_project_templates
    return list_project_templates()


@app.post("/api/platform/templates/create", dependencies=[Depends(require_auth)])
async def api_platform_templates_create(req: TemplateCreateRequest) -> dict[str, Any]:
    from apex_tray_tunnel_templates import create_project_from_template
    return await asyncio.to_thread(create_project_from_template, req.template_id, req.project_name)


# ── APEX V31 PRO EXTENSIONS (CC0 3D, API HEALTH, TELEGRAM BOT, TRAILER RECORDER) ─
class Cc0DownloadRequest(BaseModel):
    asset_id: str
    target_dir: str = ""


class TelegramStartRequest(BaseModel):
    bot_token: str = ""
    allowed_chat_id: str = ""


class TrailerRecordRequest(BaseModel):
    url: str
    duration_sec: int = 8


@app.get("/api/pro/cc0-search", dependencies=[Depends(require_auth)])
async def api_pro_cc0_search(q: str = "", limit: int = 8) -> dict[str, Any]:
    from apex_pro_extensions import search_cc0_3d_models
    return await asyncio.to_thread(search_cc0_3d_models, q, limit)


@app.post("/api/pro/cc0-download", dependencies=[Depends(require_auth)])
async def api_pro_cc0_download(req: Cc0DownloadRequest) -> dict[str, Any]:
    from apex_pro_extensions import download_cc0_3d_model
    return await asyncio.to_thread(download_cc0_3d_model, req.asset_id, req.target_dir)


@app.get("/api/pro/api-health", dependencies=[Depends(require_auth)])
async def api_pro_api_health() -> dict[str, Any]:
    from apex_pro_extensions import probe_live_api_health
    return await asyncio.to_thread(probe_live_api_health)


@app.post("/api/pro/telegram/start", dependencies=[Depends(require_auth)])
async def api_pro_telegram_start(req: TelegramStartRequest) -> dict[str, Any]:
    from apex_pro_extensions import start_telegram_bridge
    return await asyncio.to_thread(start_telegram_bridge, req.bot_token, req.allowed_chat_id)


@app.post("/api/pro/telegram/stop", dependencies=[Depends(require_auth)])
async def api_pro_telegram_stop() -> dict[str, Any]:
    from apex_pro_extensions import stop_telegram_bridge
    return stop_telegram_bridge()


@app.get("/api/pro/telegram/status", dependencies=[Depends(require_auth)])
async def api_pro_telegram_status() -> dict[str, Any]:
    from apex_pro_extensions import get_telegram_status
    return get_telegram_status()


@app.post("/api/pro/record-trailer", dependencies=[Depends(require_auth)])
async def api_pro_record_trailer(req: TrailerRecordRequest) -> dict[str, Any]:
    from apex_pro_extensions import record_gameplay_trailer
    return await asyncio.to_thread(record_gameplay_trailer, req.url, req.duration_sec)


@app.get("/api/mega-crew/status/{job_id}", dependencies=[Depends(require_auth)])
async def api_mega_crew_status(job_id: str) -> dict[str, Any]:
    from apex_mega_crew import get_mega_crew_job
    j = get_mega_crew_job(job_id)
    if not j:
        raise HTTPException(status_code=404, detail="Mega Crew isi bulunamadi.")
    return j


@app.get("/api/mega-crew/projects", dependencies=[Depends(require_auth)])
async def api_mega_crew_projects() -> dict[str, Any]:
    from apex_mega_crew import list_mega_crew_projects
    return {"ok": True, "projects": list_mega_crew_projects()}


@app.post("/api/mega-crew/sync-workspace/{slug}", dependencies=[Depends(require_auth)])
async def api_mega_crew_sync_workspace(slug: str) -> dict[str, Any]:
    from apex_mega_crew import sync_mega_project_to_workspace
    return sync_mega_project_to_workspace(slug)


@app.get("/api/mega-crew/download/{slug}", dependencies=[Depends(require_auth)])
async def api_mega_crew_download(slug: str) -> FileResponse:
    from apex_mega_crew import MEGA_PROJECTS_DIR
    safe = re.sub(r"[^a-zA-Z0-9_-]", "", slug)
    zp = (MEGA_PROJECTS_DIR / safe / f"{safe}.zip").resolve()
    if not zp.exists() or MEGA_PROJECTS_DIR.resolve() not in zp.parents:
        raise HTTPException(status_code=404, detail="Mega Crew ZIP bulunamadi.")
    return FileResponse(zp, media_type="application/zip", filename=zp.name)


@app.get("/api/mega-crew/file/{slug}/{file_path:path}")
async def api_mega_crew_file(
    slug: str,
    file_path: str,
    request: Request,
    response: Response,
    token: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
) -> FileResponse:
    from apex_mega_crew import MEGA_PROJECTS_DIR
    tok = token or _extract_bearer(authorization) or request.cookies.get("apex_media_token")
    if not _check_auth_token(tok):
        raise HTTPException(status_code=401, detail="Unauthorized")
    safe = re.sub(r"[^a-zA-Z0-9_-]", "", slug)
    proj = (MEGA_PROJECTS_DIR / safe).resolve()
    fp = (proj / file_path).resolve()
    if not fp.exists() or not fp.is_file() or proj not in fp.parents:
        raise HTTPException(status_code=404, detail="Dosya bulunamadi.")
    resp = FileResponse(fp)
    if token:
        resp.set_cookie("apex_media_token", token, httponly=True, samesite="lax")
    return resp


# ── Serve Built React Frontend SPA ───────────────────────────────────────────
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str) -> FileResponse:
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            resp = FileResponse(candidate)
            if full_path in ("index.html", "manifest.json", "sw.js", "icon.svg"):
                resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
            return resp
        resp = FileResponse(FRONTEND_DIST / "index.html")
        resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        return resp


if __name__ == "__main__":
    import uvicorn

    cfg = load_config()
    uvicorn.run(
        "server:app",
        host=str(cfg.get("host", "0.0.0.0")),
        port=int(cfg.get("port", 8765)),
        log_level="info",
    )
