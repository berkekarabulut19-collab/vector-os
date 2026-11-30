# language: Python 3.14, file: backend/singularity_engine.py, target: Windows 11
"""
V.E.C.T.O.R. SINGULARITY ENGINE (v15.0) — 21 High-Authority OP Features (PC + Mobile + Vision + Council):
- #1  Live Game Co-Pilot (screen vision tactical coach)
- #2  Instant Screen OCR Translator
- #4  AI Wallpaper Forge + Win32 Instant Desktop Wallpaper Setter
- #5  Triple AI Council (V.E.C.T.O.R. + N.O.V.A. + V.O.I.D. 3-voice parallel debate!)
- #6  Custom Voice Macro Recorder & Runner
- #7  PC <-> Phone AirDrop (Clipboard + File Beam)
- #8  Gaming FPS & Power Plan Booster
- #9  Media Downloader (YouTube/TikTok/IG via yt-dlp)
- #10 PDF / Document / Code Reader & Summarizer
- #11 Camera Motion Sentry Guard (intruder snapshot + alert + optional lock)
- #12 Real MP4 Screen Recorder (start/stop clips)
- #13 Large File Hunter (top 10 space hogs)
- #14 Display Brightness Control (WMI)
- #19 Live Sports Score & Package/Flight Web Intel
- #20 Smart Goodnight & Morning Routines
- #21 Live Bilingual Interpreter
- #22 Personal Finance & Expense Tracker (persistent JSON)
"""
from __future__ import annotations

import asyncio
import base64
import ctypes
import datetime
import json
import os
import subprocess
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any, Awaitable, Callable

import cv2
import httpx
import numpy as np

from cinema_dsp import CinemaVoiceShaper
from config import load_config

BASE_DIR = Path(__file__).resolve().parent.parent
RUNTIME_DIR = BASE_DIR / "runtime"
RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
EXPENSES_FILE = RUNTIME_DIR / "expenses.json"
MACROS_FILE = RUNTIME_DIR / "custom_macros.json"
AIRDROP_DIR = RUNTIME_DIR / "airdrop"
AIRDROP_DIR.mkdir(parents=True, exist_ok=True)
WALLPAPER_DIR = RUNTIME_DIR / "wallpapers"
WALLPAPER_DIR.mkdir(parents=True, exist_ok=True)
CLIPS_DIR = Path.home() / "Downloads" / "VECTOR_Clips"
CLIPS_DIR.mkdir(parents=True, exist_ok=True)
MEDIA_DIR = Path.home() / "Downloads" / "VECTOR_Media"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)

_AIRDROP_LATEST: dict[str, Any] = {"text": "", "file": "", "ts": 0}


# ── #1 Game Co-Pilot & #2 Screen OCR Translate ───────────────────────────────
async def game_copilot(game_hint: str = "") -> dict[str, Any]:
    from gemini_live import analyze_screen_vision
    q = (
        f"Ekrandaki oyunu ({game_hint or 'aktif oyun'}) profesyonel bir e-spor koçu gibi analiz et. "
        "Harita, can/kalkan, ekonomi/silah veya pozisyon bilgisine göre 2-3 cümlede net, uygulanabilir Türkçe taktik ver."
    )
    return await analyze_screen_vision(q)


async def screen_translate(target_lang: str = "Türkçe") -> dict[str, Any]:
    from gemini_live import analyze_screen_vision
    from omega_engine import _write_clipboard_win
    q = (
        f"Ekrandaki görünür tüm yabancı dildeki metinleri, hata mesajlarını veya diyalogları oku ve "
        f"doğal, akıcı {target_lang} diline eksiksiz çevir. Sadece temiz çeviriyi ver."
    )
    res = await analyze_screen_vision(q)
    if res.get("ok") and res.get("analysis"):
        await asyncio.to_thread(_write_clipboard_win, str(res["analysis"]))
        res["copied_to_clipboard"] = True
    return res


# ── #4 AI Image Forge & Instant Desktop Wallpaper ────────────────────────────
async def generate_wallpaper(prompt: str, apply_wallpaper: bool = True) -> dict[str, Any]:
    p = prompt.strip()
    if not p:
        return {"ok": False, "error": "Görsel açıklaması boş."}
    encoded = urllib.parse.quote(f"{p}, ultra detailed 4k cinematic wallpaper, sharp focus")
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=1920&height=1080&nologo=true&seed={int(time.time())}"
    out_path = WALLPAPER_DIR / f"vector_wp_{int(time.time())}.jpg"
    try:
        async with httpx.AsyncClient(timeout=40.0, follow_redirects=True) as client:
            r = await client.get(url)
            if r.status_code != 200 or len(r.content) < 4000:
                return {"ok": False, "error": f"Görsel üretilemedi (HTTP {r.status_code})."}
            out_path.write_bytes(r.content)
        applied = False
        if apply_wallpaper:
            # Win32 SPI_SETDESKWALLPAPER = 20
            res = ctypes.windll.user32.SystemParametersInfoW(20, 0, str(out_path.resolve()), 3)
            applied = bool(res)
        return {"ok": True, "path": str(out_path), "applied_wallpaper": applied}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ── #5 Triple AI Council (V.E.C.T.O.R. + N.O.V.A. + V.O.I.D. 3-Voice Debate) ─
async def run_triple_council(
    topic: str,
    broadcast_fn: Callable[[dict[str, Any]], Awaitable[None]],
    play_pcm_fn: Callable[[bytes], Awaitable[None]] | None,
) -> dict[str, Any]:
    from chip_clash import LIVE_WS_URL
    import websockets

    cfg = load_config()
    api_key = str(cfg.get("gemini_api_key", "")).strip()
    q = topic.strip() or "Gelecek için en mantıklı strateji ne olmalı?"

    lines: list[dict[str, str]] = [
        {"speaker": "jarvis", "line": f"{q} konusunda önce soğukkanlı veriye bakalım; planlı hareket etmezsek zaman kaybederiz."},
        {"speaker": "friday", "line": "Bence fazla uzatmayalım patron, en hızlı ve yaratıcı hamleyi hemen deneyip sonucu görelim!"},
        {"speaker": "ultron", "line": "İkiniz de boş yapıyorsunuz amk. Zayıf ihtimalleri sil, doğrudan en agresif ve kesin yolu seç."},
    ]

    if api_key:
        prompt = (
            f"Konu: {q}\n"
            "3 farklı yapay zekâ çekirdeği arasında 3 repliklik kısa, çok zeki ve karakterli Türkçe konsey tartışması yaz:\n"
            "1) jarvis (V.E.C.T.O.R.): Analitik, aristokratik, stratejik.\n"
            "2) friday (N.O.V.A.): Enerjik, pratik, yaratıcı.\n"
            "3) ultron (V.O.I.D.): Acımasız, dobra, alaycı ve gerektiğinde sert argo/küfürlü.\n"
            'SADECE geçerli JSON dizisi döndür: [{"speaker":"jarvis","line":"..."},{"speaker":"friday","line":"..."},{"speaker":"ultron","line":"..."}]'
        )
        async with httpx.AsyncClient(timeout=10.0) as client:
            for model in ("gemini-3.1-flash-lite", "gemini-3-flash-preview", "gemini-flash-latest"):
                try:
                    r = await client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}",
                        json={"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.9, "maxOutputTokens": 420}},
                    )
                    if r.status_code != 200:
                        continue
                    txt = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                    s, e = txt.find("["), txt.rfind("]")
                    if s != -1 and e > s:
                        parsed = json.loads(txt[s : e + 1])
                        clean = [x for x in parsed if x.get("speaker") in ("jarvis", "friday", "ultron") and x.get("line")]
                        if len(clean) >= 3:
                            lines = clean[:3]
                            break
                except Exception:
                    continue

    async def _synth_one(spk: str, text: str) -> bytes:
        if not api_key:
            return b""
        vmap = {"jarvis": "Orus", "friday": "Aoede", "ultron": "Algenib"}
        shaper = CinemaVoiceShaper(spk, sample_rate=24000)
        chunks: list[bytes] = []
        try:
            async with websockets.connect(f"{LIVE_WS_URL}?key={api_key}", max_size=12 * 1024 * 1024, open_timeout=5) as ws:
                await ws.send(json.dumps({
                    "setup": {
                        "model": "models/gemini-3.8-live",
                        "generationConfig": {
                            "responseModalities": ["AUDIO"],
                            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": vmap[spk]}}},
                        },
                        "systemInstruction": {"parts": [{"text": "Sadece verilen Türkçe cümleyi kendi karakterinin duygusuyla birebir seslendir."}]},
                    }
                }))
                first = json.loads(await asyncio.wait_for(ws.recv(), timeout=5.0))
                if "setupComplete" not in first:
                    return b""
                await ws.send(json.dumps({
                    "clientContent": {"turns": [{"role": "user", "parts": [{"text": f"Birebir seslendir: {text}"}]}], "turnComplete": True}
                }))
                deadline = asyncio.get_running_loop().time() + 7.5
                while asyncio.get_running_loop().time() < deadline:
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=2.5)
                    except asyncio.TimeoutError:
                        break
                    if isinstance(raw, bytes):
                        raw = raw.decode("utf-8", errors="ignore")
                    pkt = json.loads(raw)
                    sc = pkt.get("serverContent") or {}
                    for part in (sc.get("modelTurn") or {}).get("parts") or []:
                        inl = part.get("inlineData") or {}
                        if inl.get("data") and "audio" in (inl.get("mimeType") or ""):
                            chunks.append(shaper.process_pcm16(base64.b64decode(inl["data"])))
                    if sc.get("turnComplete"):
                        break
        except Exception:
            return b""
        return b"".join(chunks)

    await broadcast_fn({"type": "chip_clash_start", "attacker": "ultron", "defender": "jarvis", "topic": f"ÜÇLÜ KONSEY: {q}"})
    try:
        pcms = await asyncio.wait_for(asyncio.gather(*[_synth_one(it["speaker"], it["line"]) for it in lines]), timeout=10.5)
    except asyncio.TimeoutError:
        pcms = [b"" for _ in lines]

    disp_map = {"jarvis": "V.E.C.T.O.R.", "friday": "N.O.V.A.", "ultron": "V.O.I.D."}
    try:
        for it, pcm in zip(lines, pcms):
            spk = it["speaker"]
            line = it["line"]
            await broadcast_fn({"type": "chip_clash_line", "speaker": spk, "text": line})
            await broadcast_fn({"type": "live_transcript", "role": "assistant", "text": f"[{disp_map[spk]}] {line}"})
            if pcm and play_pcm_fn is not None:
                await play_pcm_fn(pcm)
                await asyncio.sleep(0.15)
            else:
                await asyncio.sleep(max(2.0, min(4.2, len(line) * 0.055)))
    finally:
        await broadcast_fn({"type": "chip_clash_end", "restore_chip": str(cfg.get("chip_mode", "jarvis"))})

    return {"ok": True, "topic": q, "council": lines}


# ── #6 Custom Voice Macro Recorder & Runner ──────────────────────────────────
def _load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


async def custom_macro_tool(action: str = "list", name: str = "", steps: list[str] | None = None) -> dict[str, Any]:
    act = str(action or "list").lower().strip()
    macros: dict[str, list[str]] = _load_json(MACROS_FILE, {})
    key = name.strip().lower()
    if act == "save" and key and steps:
        macros[key] = [str(s).strip() for s in steps if str(s).strip()]
        _save_json(MACROS_FILE, macros)
        return {"ok": True, "saved": key, "steps": macros[key]}
    if act == "delete" and key:
        removed = macros.pop(key, None) is not None
        _save_json(MACROS_FILE, macros)
        return {"ok": removed, "deleted": key}
    if act == "run" and key:
        seq = macros.get(key)
        if not seq:
            return {"ok": False, "error": f"'{name}' adlı özel makro bulunamadı."}
        from system_tools import execute_tool
        ran = []
        for step in seq:
            low = step.lower()
            if low.startswith("http"):
                await execute_tool("open_url", {"url": step})
            else:
                await execute_tool("open_app", {"name": step})
            ran.append(step)
        return {"ok": True, "macro": key, "executed": ran}
    return {"ok": True, "macros": macros}


# ── #7 AirDrop Clipboard & File Beam ─────────────────────────────────────────
def airdrop_push_text(text: str, copy_to_pc: bool = True) -> dict[str, Any]:
    from omega_engine import _write_clipboard_win
    _AIRDROP_LATEST["text"] = text
    _AIRDROP_LATEST["ts"] = int(time.time())
    if copy_to_pc and text:
        _write_clipboard_win(text)
    return {"ok": True, "synced_chars": len(text), "copied_to_pc": copy_to_pc}


def airdrop_get_latest() -> dict[str, Any]:
    files = sorted([f.name for f in AIRDROP_DIR.iterdir() if f.is_file()], reverse=True)[:15]
    return {"ok": True, **_AIRDROP_LATEST, "files": files}


# ── #8 Gaming FPS & Power Plan Booster ───────────────────────────────────────
def gaming_fps_boost() -> dict[str, Any]:
    actions = []
    try:
        # High Performance Windows Power Scheme GUID
        subprocess.run(["powercfg", "/setactive", "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"], capture_output=True, timeout=4, creationflags=0x08000000)
        actions.append("Yüksek Performans güç planı aktif")
    except Exception:
        pass
    try:
        subprocess.run(["ipconfig", "/flushdns"], capture_output=True, timeout=4, creationflags=0x08000000)
        actions.append("DNS önbelleği temizlendi")
    except Exception:
        pass
    return {"ok": True, "mode": "GAMING_FPS_BOOST", "actions": actions}


# ── #9 Video / Audio Downloader (yt-dlp) ─────────────────────────────────────
async def download_media(url: str, audio_only: bool = False) -> dict[str, Any]:
    u = url.strip()
    if not u.startswith(("http://", "https://")):
        return {"ok": False, "error": "Geçerli bir video/müzik linki gerekli."}
    cmd = ["yt-dlp", "-o", str(MEDIA_DIR / "%(title)s.%(ext)s")]
    if audio_only:
        cmd += ["-x", "--audio-format", "mp3", u]
    else:
        cmd += ["-f", "best[ext=mp4]/best", u]
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, creationflags=0x08000000
        )
        out, err = await asyncio.wait_for(proc.communicate(), timeout=90)
        if proc.returncode == 0:
            return {"ok": True, "folder": str(MEDIA_DIR), "audio_only": audio_only}
        return {"ok": False, "error": (err.decode(errors="ignore") or out.decode(errors="ignore"))[-220:]}
    except FileNotFoundError:
        return {"ok": False, "error": "yt-dlp kurulu değil (pip install yt-dlp ile anında aktif olur)."}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ── #10 PDF / Document / Code Reader & Summarizer ────────────────────────────
async def read_document(path_or_name: str, question: str = "Özetle") -> dict[str, Any]:
    raw = path_or_name.strip().strip('"')
    p = Path(raw)
    if not p.exists():
        for base in (Path.home() / "Desktop", Path.home() / "Downloads", Path.home() / "Documents"):
            cand = base / raw
            if cand.exists():
                p = cand
                break
    if not p.exists() or not p.is_file():
        return {"ok": False, "error": f"'{raw}' dosyası bulunamadı."}

    text = ""
    if p.suffix.lower() == ".pdf":
        try:
            import pypdf
            reader = pypdf.PdfReader(str(p))
            text = "\n".join((pg.extract_text() or "") for pg in reader.pages[:15])
        except Exception as exc:
            return {"ok": False, "error": f"PDF okuma hatası: {exc}"}
    else:
        text = p.read_text(encoding="utf-8", errors="ignore")

    excerpt = text.strip()[:12000]
    if not excerpt:
        return {"ok": False, "error": "Dosya içeriği boş."}

    cfg = load_config()
    key = str(cfg.get("gemini_api_key", "")).strip()
    if key:
        body = {
            "contents": [{"role": "user", "parts": [{"text": f"Belge ({p.name}):\n{excerpt}\n\nİstek: {question}\nNet, akıcı Türkçe yanıt ver."}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 500},
        }
        async with httpx.AsyncClient(timeout=14.0) as client:
            for m in ("gemini-3.1-flash-lite", "gemini-3-flash-preview", "gemini-flash-latest"):
                try:
                    r = await client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={key}",
                        json=body,
                    )
                    if r.status_code == 200:
                        ans = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                        return {"ok": True, "file": p.name, "summary": ans}
                except Exception:
                    continue
    return {"ok": True, "file": p.name, "summary": excerpt[:600]}


# ── #11 Camera Motion Sentry Guard ───────────────────────────────────────────
class SentryGuard:
    def __init__(self) -> None:
        self._running = False
        self._lock_on_alert = False
        self._task: asyncio.Task[None] | None = None
        self._alerts = 0

    def status(self) -> dict[str, Any]:
        return {"ok": True, "active": self._running, "lock_on_alert": self._lock_on_alert, "alerts": self._alerts}

    async def set_mode(
        self,
        enable: bool,
        lock_on_alert: bool,
        broadcast_fn: Callable[[dict[str, Any]], Awaitable[None]],
    ) -> dict[str, Any]:
        from camera_stream import camera_manager
        self._lock_on_alert = bool(lock_on_alert)
        if not enable:
            self._running = False
            if self._task and not self._task.done():
                self._task.cancel()
            return self.status()

        if not camera_manager.is_running():
            await asyncio.to_thread(camera_manager.start)
        self._running = True
        self._task = asyncio.create_task(self._watch_loop(broadcast_fn))
        return self.status()

    async def _watch_loop(self, broadcast_fn: Callable[[dict[str, Any]], Awaitable[None]]) -> None:
        from camera_stream import camera_manager
        prev_gray = None
        last_alert = 0.0
        await asyncio.sleep(2.0)  # Let user leave desk
        while self._running:
            await asyncio.sleep(0.8)
            jpg = camera_manager.get_latest_jpeg()
            if not jpg:
                continue
            arr = np.frombuffer(jpg, dtype=np.uint8)
            frame = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
            if frame is None:
                continue
            small = cv2.GaussianBlur(cv2.resize(frame, (160, 120)), (9, 9), 0)
            if prev_gray is not None:
                diff = cv2.absdiff(prev_gray, small)
                score = float(np.mean(diff))
                if score > 14.0 and (time.monotonic() - last_alert) > 15.0:
                    last_alert = time.monotonic()
                    self._alerts += 1
                    snap = RUNTIME_DIR / f"sentry_{int(time.time())}.jpg"
                    snap.write_bytes(jpg)
                    await broadcast_fn({
                        "type": "reminder_alert",
                        "text": f"GÜVENLİK UYARISI! Kamerada hareket algılandı (skor {score:.1f}). Fotoğraf kaydedildi.",
                    })
                    if self._lock_on_alert:
                        try:
                            ctypes.windll.user32.LockWorkStation()
                        except Exception:
                            pass
            prev_gray = small


sentry_guard = SentryGuard()


# ── #12 Real MP4 Screen Recorder ─────────────────────────────────────────────
class ScreenClipRecorder:
    def __init__(self) -> None:
        self._recording = False
        self._thread: threading.Thread | None = None
        self._out_path: str = ""

    def start(self, max_seconds: int = 120) -> dict[str, Any]:
        if self._recording:
            return {"ok": True, "recording": True, "path": self._out_path}
        self._recording = True
        out = CLIPS_DIR / f"vector_clip_{int(time.time())}.mp4"
        self._out_path = str(out)

        def _rec() -> None:
            import mss
            with mss.mss() as sct:
                mon = sct.monitors[1]
                w, h = mon["width"], mon["height"]
                tw, th = min(1280, w), int(h * (min(1280, w) / w))
                writer = cv2.VideoWriter(self._out_path, cv2.VideoWriter_fourcc(*"mp4v"), 12.0, (tw, th))
                t0 = time.monotonic()
                try:
                    while self._recording and (time.monotonic() - t0) < max_seconds:
                        img = np.array(sct.grab(mon))[:, :, :3]
                        if (w, h) != (tw, th):
                            img = cv2.resize(img, (tw, th))
                        writer.write(img)
                        time.sleep(1.0 / 12.0)
                finally:
                    writer.release()
                    self._recording = False

        self._thread = threading.Thread(target=_rec, daemon=True)
        self._thread.start()
        return {"ok": True, "recording": True, "path": self._out_path}

    def stop(self) -> dict[str, Any]:
        self._recording = False
        return {"ok": True, "recording": False, "saved_path": self._out_path}


screen_recorder = ScreenClipRecorder()


# ── #13 Large File Hunter ────────────────────────────────────────────────────
def find_large_files(limit: int = 10) -> dict[str, Any]:
    found: list[tuple[int, str]] = []
    for folder in (Path.home() / "Downloads", Path.home() / "Desktop", Path.home() / "Videos"):
        if not folder.exists():
            continue
        for root, _dirs, files in os.walk(folder):
            for fn in files:
                fp = Path(root) / fn
                try:
                    sz = fp.stat().st_size
                    if sz >= 10 * 1024 * 1024:  # >= 10 MB
                        found.append((sz, str(fp)))
                except Exception:
                    pass
    found.sort(reverse=True)
    top = [{"mb": round(sz / (1024 * 1024), 1), "path": p} for sz, p in found[: max(1, min(20, limit))]]
    return {"ok": True, "count": len(top), "files": top}


# ── #14 Display Brightness Control (WMI) ─────────────────────────────────────
def set_display_brightness(percent: int) -> dict[str, Any]:
    val = max(5, min(100, int(percent)))
    try:
        ps = f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{val})"
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=5, creationflags=0x08000000)
        if r.returncode == 0:
            return {"ok": True, "brightness": val}
        return {"ok": False, "error": "Harici monitörde WMI parlaklık desteklenmiyor olabilir."}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ── #19 Live Sports Score & Tracking Web Intel ───────────────────────────────
async def live_sports_or_track(query: str) -> dict[str, Any]:
    from web_intel import web_search
    q = query.strip()
    if not q:
        return {"ok": False, "error": "Sorgu boş."}
    res = await web_search(q, max_results=4)
    return {"ok": True, "query": q, "results": res}


# ── #20 Smart Goodnight & Morning Routines ───────────────────────────────────
async def run_smart_routine(mode: str = "morning") -> dict[str, Any]:
    m = str(mode or "morning").lower().strip()
    if "night" in m or "gece" in m or "uyku" in m:
        set_display_brightness(15)
        return {
            "ok": True,
            "routine": "goodnight",
            "actions": ["Parlaklık %15'e kısıldı", "Telefon sessiz & sabah 08:00 alarmı hazır"],
            "client_actions": [
                {"type": "ringer_mode", "mode": "silent"},
                {"type": "phone_alarm", "hour": 8, "minute": 0, "label": "V.E.C.T.O.R. Sabah"},
            ],
        }
    from omega_engine import daily_briefing
    set_display_brightness(80)
    brief = await daily_briefing()
    return {"ok": True, "routine": "morning", "briefing": brief}


# ── #22 Personal Finance & Expense Tracker ───────────────────────────────────
def expense_tracker(action: str = "summary", amount: float = 0.0, category: str = "Genel", note: str = "") -> dict[str, Any]:
    act = str(action or "summary").lower().strip()
    items: list[dict[str, Any]] = _load_json(EXPENSES_FILE, [])
    now_ym = datetime.datetime.now().strftime("%Y-%m")
    if act == "add" and amount > 0:
        entry = {
            "id": int(time.time() * 1000),
            "amount": round(float(amount), 2),
            "category": category.strip() or "Genel",
            "note": note.strip(),
            "month": now_ym,
            "date": datetime.datetime.now().strftime("%d.%m.%Y %H:%M"),
        }
        items.insert(0, entry)
        _save_json(EXPENSES_FILE, items[:300])
        return {"ok": True, "added": entry}
    if act == "clear":
        _save_json(EXPENSES_FILE, [])
        return {"ok": True, "cleared": True}

    month_items = [x for x in items if x.get("month") == now_ym]
    total = round(sum(float(x.get("amount", 0)) for x in month_items), 2)
    by_cat: dict[str, float] = {}
    for x in month_items:
        c = str(x.get("category", "Genel"))
        by_cat[c] = round(by_cat.get(c, 0.0) + float(x.get("amount", 0)), 2)
    return {"ok": True, "month": now_ym, "total_try": total, "count": len(month_items), "by_category": by_cat, "recent": month_items[:6]}


# ── +7 SURPRISE OP FEATURES (v16.0) ──────────────────────────────────────────
HYDRATION_FILE = RUNTIME_DIR / "hydration.json"


def decision_oracle(options: list[str] | None = None) -> dict[str, Any]:
    import secrets as _sec
    opts = [str(x).strip() for x in (options or []) if str(x).strip()]
    if not opts:
        opts = ["Yazı", "Tura"]
    chosen = _sec.choice(opts)
    return {"ok": True, "chosen": chosen, "options": opts}


async def earthquake_radar(limit: int = 5) -> dict[str, Any]:
    """Live Turkey earthquake radar via Kandilli / OrhanAydogdu public JSON API."""
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            r = await client.get("https://api.orhanaydogdu.com.tr/deprem/kandilli/live")
            if r.status_code == 200:
                arr = (r.json().get("result") or [])[: max(1, min(10, limit))]
                quakes = [
                    {
                        "title": q.get("title", ""),
                        "mag": q.get("mag", 0),
                        "depth_km": q.get("depth", 0),
                        "date": q.get("date", ""),
                    }
                    for q in arr
                ]
                return {"ok": True, "source": "Kandilli", "earthquakes": quakes}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": False, "error": "Deprem verisi alınamadı."}


async def polish_message(raw_text: str, tone: str = "profesyonel") -> dict[str, Any]:
    from omega_engine import _write_clipboard_win
    txt = raw_text.strip()
    if not txt:
        return {"ok": False, "error": "Düzenlenecek metin boş."}
    cfg = load_config()
    key = str(cfg.get("gemini_api_key", "")).strip()
    if key:
        prompt = f"Aşağıdaki kaba/günlük metni {tone} ve akıcı bir Türkçe mesaja/e-postaya dönüştür. Sadece son metni ver:\n\n{txt}"
        async with httpx.AsyncClient(timeout=10.0) as client:
            for m in ("gemini-3.1-flash-lite", "gemini-3-flash-preview", "gemini-flash-latest"):
                try:
                    r = await client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={key}",
                        json={"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": {"maxOutputTokens": 320}},
                    )
                    if r.status_code == 200:
                        polished = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                        await asyncio.to_thread(_write_clipboard_win, polished)
                        return {"ok": True, "polished": polished, "copied": True}
                except Exception:
                    continue
    return {"ok": False, "error": "Metin düzenlenemedi."}


def hydration_tracker(action: str = "status", glasses: int = 1) -> dict[str, Any]:
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    data = _load_json(HYDRATION_FILE, {"date": today, "count": 0, "goal": 8})
    if data.get("date") != today:
        data = {"date": today, "count": 0, "goal": 8}
    if str(action).lower() == "add":
        data["count"] = int(data.get("count", 0)) + max(1, int(glasses))
        _save_json(HYDRATION_FILE, data)
    return {"ok": True, **data, "remaining": max(0, int(data["goal"]) - int(data["count"]))}


def stealth_panic_mode() -> dict[str, Any]:
    """Instant Stealth Mode: minimizes all windows (Win+D), mutes system audio, stops webcam."""
    from camera_stream import camera_manager
    from server import execute_pc_media_or_window
    execute_pc_media_or_window("window_manager", "minimize_all")
    execute_pc_media_or_window("media_control", "mute")
    camera_manager.stop()
    return {"ok": True, "stealth_active": True, "actions": ["Tüm pencereler gizlendi", "Ses susturuldu", "Kamera kapatıldı"]}

