# language: Python 3.14, file: backend/apex_pro_extensions.py, target: Windows 11
"""APEX V31 Pro Extensions (Zero Extra Paid APIs):
  1. Instant CC0 3D Model Search & Downloader (PolyHaven Live 3D Models API -> VoxaGame assets/)
  2. Live API Health & Latency Monitor (Local /v1, Worker, VoxaGame, Colab)
  3. Telegram Remote Command Bridge (/codex, /status, /chat — zero pip deps, token in gitignored config.json)
  4. Automated Gameplay Trailer Recorder (Playwright Chromium WebM + optional FFmpeg MP4)
"""
from __future__ import annotations

import concurrent.futures
import json
import re
import shutil
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from apex_omni_agent import _call_super_brain
from apex_voxagame_bridge import get_voxagame_status
from apex_workspace_agent import get_attached_workspace
from config import PROJECT_ROOT, load_config, save_config

BACKEND_DIR = Path(__file__).resolve().parent
TRAILERS_DIR = BACKEND_DIR / "runtime" / "trailers"
TRAILERS_DIR.mkdir(parents=True, exist_ok=True)
_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) APEX-STUDIO/31"

_TG_LOCK = threading.Lock()
_TG_STATE: dict[str, Any] = {"running": False, "stop": False, "bot_username": "", "handled": 0, "last_msg": ""}


# ── 1. INSTANT CC0 3D MODEL SEARCH & DOWNLOADER (POLYHAVEN LIVE API) ────────
def search_cc0_3d_models(query: str = "", limit: int = 8) -> dict[str, Any]:
    """Search real CC0 3D models from PolyHaven live public API (zero auth, 100% free)."""
    q = str(query or "").strip().lower()
    lim = max(1, min(20, int(limit or 8)))
    req = urllib.request.Request("https://api.polyhaven.com/assets?t=models", headers={"User-Agent": _UA})
    try:
        with urllib.request.urlopen(req, timeout=14) as resp:
            data = json.loads(resp.read(2_500_000).decode("utf-8", errors="replace"))
    except Exception as exc:
        return {"ok": False, "error": str(exc), "models": []}

    hits: list[dict[str, Any]] = []
    for asset_id, meta in data.items():
        if not isinstance(meta, dict):
            continue
        name = str(meta.get("name") or asset_id)
        tags = [str(t).lower() for t in (meta.get("tags") or [])]
        cats = [str(c).lower() for c in (meta.get("categories") or [])]
        hay = f"{asset_id.lower()} {name.lower()} {' '.join(tags)} {' '.join(cats)}"
        if q and not all(tok in hay for tok in q.split()):
            continue
        hits.append(
            {
                "id": asset_id,
                "name": name,
                "downloads": int(meta.get("download_count") or 0),
                "categories": cats[:4],
                "tags": tags[:6],
                "thumb": f"https://cdn.polyhaven.com/asset_img/thumbs/{asset_id}.png?width=256",
            }
        )
    hits.sort(key=lambda x: x["downloads"], reverse=True)
    return {"ok": True, "query": q, "count": len(hits[:lim]), "models": hits[:lim]}


def download_cc0_3d_model(asset_id: str, target_dir: str = "") -> dict[str, Any]:
    """Download a real CC0 glTF + binary + 1K PBR textures from PolyHaven into VoxaGame/workspace assets."""
    aid = re.sub(r"[^a-zA-Z0-9_-]", "", str(asset_id or "").strip())
    if not aid:
        return {"ok": False, "error": "Gecerli asset_id gerekli."}
    req = urllib.request.Request(f"https://api.polyhaven.com/files/{aid}", headers={"User-Agent": _UA})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            files_meta = json.loads(resp.read(1_500_000).decode("utf-8", errors="replace"))
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    gltf_node = ((files_meta.get("gltf") or {}).get("1k") or {}).get("gltf")
    if not isinstance(gltf_node, dict) or not gltf_node.get("url"):
        return {"ok": False, "error": f"{aid} icin 1K glTF bulunamadi."}

    ws = get_attached_workspace()
    root = Path(target_dir).resolve() if target_dir else Path(ws.get("workspace_root") or (BACKEND_DIR / "runtime" / "voxagame_project")).resolve()
    dest = root / "public" / "assets" / "cc0" / aid
    dest.mkdir(parents=True, exist_ok=True)

    downloaded: list[str] = []
    # Main .gltf file
    main_url = gltf_node["url"]
    main_path = dest / f"{aid}.gltf"
    with urllib.request.urlopen(urllib.request.Request(main_url, headers={"User-Agent": _UA}), timeout=20) as r:
        main_path.write_bytes(r.read())
    downloaded.append(str(main_path.name))

    # Included .bin and textures
    for rel_name, inc in (gltf_node.get("include") or {}).items():
        if not isinstance(inc, dict) or not inc.get("url"):
            continue
        out_p = (dest / rel_name).resolve()
        if dest.resolve() not in out_p.parents and out_p.parent != dest.resolve():
            continue
        out_p.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(inc["url"], headers={"User-Agent": _UA}), timeout=20) as r:
            out_p.write_bytes(r.read())
        downloaded.append(rel_name)

    return {"ok": True, "asset_id": aid, "dest_dir": str(dest), "entry_gltf": str(main_path), "files": downloaded}


# ── 2. LIVE API HEALTH & LATENCY MONITOR ────────────────────────────────────
def _probe_url(name: str, url: str) -> dict[str, Any]:
    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": _UA})
        with urllib.request.urlopen(req, timeout=5) as resp:
            ms = int((time.perf_counter() - t0) * 1000)
            return {"name": name, "ok": 200 <= resp.status < 400, "status": resp.status, "ms": ms}
    except Exception as exc:
        ms = int((time.perf_counter() - t0) * 1000)
        return {"name": name, "ok": False, "status": 0, "ms": ms, "error": str(exc)[:90]}


def probe_live_api_health() -> dict[str, Any]:
    cfg = load_config()
    port = int(cfg.get("port", 8765))
    worker_url = str(cfg.get("super_brain_url") or "https://aegis-super-brain.berkekarabulut19.workers.dev").rstrip("/")
    targets = [
        ("APEX Local /v1", f"http://127.0.0.1:{port}/v1/models"),
        ("Cloudflare Worker", f"{worker_url}/health"),
        ("PolyHaven 3D CDN", "https://api.polyhaven.com/types"),
        ("GitHub API", "https://api.github.com/rate_limit"),
    ]
    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(_probe_url, n, u) for n, u in targets]
        for f in concurrent.futures.as_completed(futs):
            results.append(f.result())
    voxa = get_voxagame_status()
    results.append({"name": "VoxaGame Studio", "ok": bool(voxa.get("built")), "status": 200 if voxa.get("built") else 0, "ms": 0})
    return {"ok": True, "checks": results, "ts": int(time.time())}


# ── 3. TELEGRAM REMOTE COMMAND BRIDGE ───────────────────────────────────────
def _tg_api(token: str, method: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(payload or {}).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "User-Agent": _UA})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read(400_000).decode("utf-8", errors="replace"))


def _tg_poll_loop(token: str, allowed_chat_id: str) -> None:
    from apex_codex_operator import start_codex_job

    offset = 0
    while True:
        with _TG_LOCK:
            if _TG_STATE.get("stop"):
                _TG_STATE["running"] = False
                return
        try:
            res = _tg_api(token, f"getUpdates?timeout=15&offset={offset}")
            for upd in res.get("result") or []:
                offset = max(offset, int(upd.get("update_id", 0)) + 1)
                msg = upd.get("message") or {}
                chat_id = str((msg.get("chat") or {}).get("id") or "")
                text = str(msg.get("text") or "").strip()
                if not chat_id or not text:
                    continue
                if allowed_chat_id and chat_id != allowed_chat_id:
                    continue
                if text.startswith("/codex "):
                    job = start_codex_job(text[7:].strip(), max_turns=6, allow_commands=True)
                    reply = f"APEX Codex başlatıldı ({job.get('job_id')}): {text[7:].strip()[:120]}"
                elif text == "/status":
                    h = probe_live_api_health()
                    reply = "APEX Durum:\n" + "\n".join(f"• {c['name']}: {'OK' if c['ok'] else 'OFF'} ({c['ms']}ms)" for c in h["checks"])
                else:
                    ok, ans, _ = _call_super_brain([{"role": "user", "content": text}], model_id="apex", temperature=0.25)
                    reply = (ans or "Yanıt alınamadı.")[:3800] if ok else "Motor şu an meşgul."
                _tg_api(token, "sendMessage", {"chat_id": chat_id, "text": reply})
                with _TG_LOCK:
                    _TG_STATE["handled"] += 1
                    _TG_STATE["last_msg"] = text[:120]
        except Exception:
            time.sleep(3)


def start_telegram_bridge(bot_token: str = "", allowed_chat_id: str = "") -> dict[str, Any]:
    cfg = load_config()
    tok = str(bot_token or cfg.get("telegram_bot_token") or "").strip()
    cid = str(allowed_chat_id or cfg.get("telegram_chat_id") or "").strip()
    if not tok:
        return {"ok": False, "error": "Telegram Bot Token gerekli (BotFather'dan alip gir)."}
    try:
        me = _tg_api(tok, "getMe")
        if not me.get("ok"):
            return {"ok": False, "error": "Gecersiz Telegram token."}
        uname = (me.get("result") or {}).get("username") or "apex_bot"
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    if bot_token:
        cfg["telegram_bot_token"] = tok
        if cid:
            cfg["telegram_chat_id"] = cid
        save_config(cfg)

    with _TG_LOCK:
        if _TG_STATE["running"]:
            return {"ok": True, "already_running": True, "bot_username": uname}
        _TG_STATE.update({"running": True, "stop": False, "bot_username": uname})
    threading.Thread(target=_tg_poll_loop, args=(tok, cid), daemon=True).start()
    return {"ok": True, "running": True, "bot_username": uname}


def stop_telegram_bridge() -> dict[str, Any]:
    with _TG_LOCK:
        _TG_STATE["stop"] = True
        _TG_STATE["running"] = False
    return {"ok": True, "running": False}


def get_telegram_status() -> dict[str, Any]:
    with _TG_LOCK:
        return {
            "ok": True,
            "running": _TG_STATE["running"],
            "bot_username": _TG_STATE["bot_username"],
            "handled": _TG_STATE["handled"],
            "last_msg": _TG_STATE["last_msg"],
        }


# ── 4. AUTOMATED GAMEPLAY TRAILER RECORDER (PLAYWRIGHT WEBM + FFMPEG MP4) ───
def record_gameplay_trailer(url: str, duration_sec: int = 8, viewport: tuple[int, int] = (1280, 720)) -> dict[str, Any]:
    """Record a live WebGL gameplay video trailer from any local/VoxaGame URL."""
    u = str(url or "").strip()
    if not re.match(r"^https?://", u, re.IGNORECASE):
        return {"ok": False, "error": "Gecerli http/https URL gerekli."}
    dur = max(2, min(20, int(duration_sec or 8)))
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return {"ok": False, "error": "Playwright kurulu degil."}

    ts = int(time.time())
    tmp_dir = TRAILERS_DIR / f"rec_{ts}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    webm_out = TRAILERS_DIR / f"apex_trailer_{ts}.webm"
    mp4_out = TRAILERS_DIR / f"apex_trailer_{ts}.mp4"

    try:
        with sync_playwright() as p:
            args = ["--enable-webgl", "--ignore-gpu-blocklist"]
            try:
                browser = p.chromium.launch(channel="chrome", headless=True, args=args)
            except Exception:
                browser = p.chromium.launch(headless=True, args=args)
            ctx = browser.new_context(
                viewport={"width": viewport[0], "height": viewport[1]},
                record_video_dir=str(tmp_dir),
                record_video_size={"width": viewport[0], "height": viewport[1]},
            )
            page = ctx.new_page()
            page.goto(u, wait_until="networkidle", timeout=20000)
            page.wait_for_timeout(dur * 1000)
            vid_path = page.video.path() if page.video else None
            ctx.close()
            browser.close()

        if vid_path and Path(vid_path).exists():
            shutil.move(vid_path, webm_out)
        shutil.rmtree(tmp_dir, ignore_errors=True)

        final_path = webm_out
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg and webm_out.exists():
            proc = subprocess.run(
                [ffmpeg, "-y", "-i", str(webm_out), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(mp4_out)],
                capture_output=True,
                timeout=35,
            )
            if proc.returncode == 0 and mp4_out.exists():
                final_path = mp4_out

        return {
            "ok": final_path.exists(),
            "video_path": str(final_path),
            "bytes": final_path.stat().st_size if final_path.exists() else 0,
            "duration_sec": dur,
        }
    except Exception as exc:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return {"ok": False, "error": str(exc)}
