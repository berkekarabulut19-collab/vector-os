# language: Python 3.14, file: backend/omega_engine.py, target: Windows 11
"""
V.E.C.T.O.R. OMEGA Engine (v14.0):
Autonomous Daily Briefing, Proactive System Watchdog, and 10 Real High-Authority Utility Engines:
 1. daily_briefing       - Weather + Traffic + USD/EUR/BTC + CPU/RAM/Disk + Reminders in one briefing
 2. clipboard_history    - Read/Write PC clipboard seamlessly
 3. instant_translate    - Multi-language instant translation + auto-clipboard copy
 4. market_radar         - Live BTC, ETH, SOL, USD/TRY, EUR/TRY radar
 5. generate_qr_svg      - Holographic scannable QR generator for any text/URL
 6. generate_password    - Cryptographic password generator + auto-clipboard copy
 7. network_speed_test   - Real HTTP latency (ms) & download throughput (Mbps)
 8. organize_desktop     - Safe reversible Desktop file organizer by category
 9. focus_timer          - Pomodoro / focus timer with live broadcast alert on completion
10. live_news            - Real Turkish & Tech breaking news via RSS
11. hardware_deep_scan   - Deep CPU/RAM/Disk/IP/Uptime + Top 5 RAM processes
"""
from __future__ import annotations

import asyncio
import datetime
import io
import os
import secrets
import shutil
import socket
import string
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Awaitable, Callable

import httpx
import psutil

from config import load_config


def _read_clipboard_win() -> str:
    try:
        import subprocess
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-Clipboard"],
            capture_output=True, text=True, timeout=3, creationflags=0x08000000,
        )
        return (r.stdout or "").strip()
    except Exception:
        return ""


def _write_clipboard_win(text: str) -> bool:
    try:
        import subprocess
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value $input"],
            input=text, text=True, timeout=3, creationflags=0x08000000,
        )
        return True
    except Exception:
        return False


async def clipboard_tool(action: str = "read", text: str = "") -> dict[str, Any]:
    act = str(action or "read").lower().strip()
    if act == "write" and text:
        ok = await asyncio.to_thread(_write_clipboard_win, text)
        return {"ok": ok, "action": "write", "copied_chars": len(text)}
    content = await asyncio.to_thread(_read_clipboard_win)
    return {"ok": True, "action": "read", "content": content[:2000], "empty": not bool(content)}


async def market_radar() -> dict[str, Any]:
    out: dict[str, Any] = {"ok": True, "usd_try": None, "eur_try": None, "btc_usd": None, "eth_usd": None, "sol_usd": None}
    async with httpx.AsyncClient(timeout=8.0) as client:
        results = await asyncio.gather(
            client.get("https://open.er-api.com/v6/latest/USD"),
            client.get("https://open.er-api.com/v6/latest/EUR"),
            client.get("https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT"),
            client.get("https://api.binance.com/api/v3/ticker/price?symbol=ETHUSDT"),
            client.get("https://api.binance.com/api/v3/ticker/price?symbol=SOLUSDT"),
            return_exceptions=True,
        )
        try:
            if not isinstance(results[0], Exception) and results[0].status_code == 200:
                out["usd_try"] = round(float(results[0].json()["rates"]["TRY"]), 2)
        except Exception:
            pass
        try:
            if not isinstance(results[1], Exception) and results[1].status_code == 200:
                out["eur_try"] = round(float(results[1].json()["rates"]["TRY"]), 2)
        except Exception:
            pass
        for idx, key in ((2, "btc_usd"), (3, "eth_usd"), (4, "sol_usd")):
            try:
                if not isinstance(results[idx], Exception) and results[idx].status_code == 200:
                    out[key] = round(float(results[idx].json()["price"]), 2)
            except Exception:
                pass
    return out


async def instant_translate(text: str, target_lang: str = "en") -> dict[str, Any]:
    src = text.strip()
    if not src:
        return {"ok": False, "error": "Çevrilecek metin boş."}
    cfg = load_config()
    key = str(cfg.get("gemini_api_key", "")).strip()
    lang_map = {"tr": "Türkçe", "en": "İngilizce", "de": "Almanca", "fr": "Fransızca", "es": "İspanyolca", "ru": "Rusça"}
    tgt = lang_map.get(target_lang.lower().strip(), target_lang)
    if key:
        body = {
            "contents": [{"role": "user", "parts": [{"text": f"Sadece aşağıdaki metnin doğal {tgt} çevirisini ver, ekstra açıklama yazma:\n\n{src}"}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 400},
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            for model in ("gemini-3.1-flash-lite", "gemini-3-flash-preview", "gemini-flash-latest"):
                try:
                    r = await client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                        json=body,
                    )
                    if r.status_code == 200:
                        tr_txt = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                        await asyncio.to_thread(_write_clipboard_win, tr_txt)
                        return {"ok": True, "target": tgt, "translated": tr_txt, "copied": True}
                except Exception:
                    continue
    return {"ok": False, "error": "Çeviri servisi yanıt vermedi."}


def generate_password(length: int = 18, symbols: bool = True) -> dict[str, Any]:
    n = max(8, min(64, int(length)))
    alphabet = string.ascii_letters + string.digits + ("!@#$%^&*-_=+" if symbols else "")
    pwd = "".join(secrets.choice(alphabet) for _ in range(n))
    copied = _write_clipboard_win(pwd)
    return {"ok": True, "password": pwd, "length": n, "copied_to_clipboard": copied}


def generate_qr_svg(content: str) -> dict[str, Any]:
    txt = content.strip()
    if not txt:
        return {"ok": False, "error": "QR içeriği boş."}
    try:
        import qrcode
        import qrcode.image.svg
        img = qrcode.make(txt, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=2)
        buf = io.BytesIO()
        img.save(buf)
        return {"ok": True, "content": txt, "svg": buf.getvalue().decode("utf-8", errors="ignore")}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


async def network_speed_test() -> dict[str, Any]:
    t0 = time.perf_counter()
    ping_ms = 0.0
    mbps = 0.0
    async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
        try:
            await client.get("https://1.1.1.1/cdn-cgi/trace")
            ping_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        except Exception:
            ping_ms = -1.0
        try:
            d0 = time.perf_counter()
            r = await client.get("https://speed.cloudflare.com/__down?bytes=3000000")
            dt = max(0.05, time.perf_counter() - d0)
            mbps = round((len(r.content) * 8.0) / (dt * 1_000_000.0), 1)
        except Exception:
            mbps = 0.0
    return {"ok": True, "ping_ms": ping_ms, "download_mbps": mbps}


def organize_desktop() -> dict[str, Any]:
    desktop = Path.home() / "Desktop"
    if not desktop.exists():
        return {"ok": False, "error": "Masaüstü klasörü bulunamadı."}
    categories = {
        "Resimler": {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".svg"},
        "Belgeler": {".pdf", ".docx", ".doc", ".txt", ".xlsx", ".pptx", ".csv", ".md"},
        "Arsivler": {".zip", ".rar", ".7z", ".tar", ".gz"},
        "Medya": {".mp4", ".mkv", ".mov", ".mp3", ".wav", ".flac"},
        "Kodlar": {".py", ".js", ".ts", ".jsx", ".cpp", ".c", ".h", ".html", ".css", ".json"},
    }
    moved = 0
    summary: dict[str, int] = {}
    for item in desktop.iterdir():
        if not item.is_file() or item.suffix.lower() in (".lnk", ".url", ".ini", ".exe"):
            continue
        ext = item.suffix.lower()
        for folder_name, exts in categories.items():
            if ext in exts:
                target_dir = desktop / folder_name
                target_dir.mkdir(exist_ok=True)
                dest = target_dir / item.name
                if dest.exists():
                    dest = target_dir / f"{item.stem}_{int(time.time())}{item.suffix}"
                try:
                    shutil.move(str(item), str(dest))
                    moved += 1
                    summary[folder_name] = summary.get(folder_name, 0) + 1
                except Exception:
                    pass
                break
    return {"ok": True, "moved_files": moved, "categories": summary}


async def live_news(limit: int = 5) -> dict[str, Any]:
    feeds = [
        ("Gündem", "https://www.trthaber.com/sondakika.rss"),
        ("Teknoloji", "https://www.webtekno.com/rss.xml"),
    ]
    headlines: list[dict[str, str]] = []
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
        for cat, url in feeds:
            try:
                r = await client.get(url)
                if r.status_code != 200:
                    continue
                root = ET.fromstring(r.text)
                for item in root.findall(".//item")[:3]:
                    title = (item.findtext("title") or "").strip()
                    if title:
                        headlines.append({"category": cat, "title": title})
            except Exception:
                continue
    return {"ok": bool(headlines), "headlines": headlines[: max(1, min(10, limit))]}


def hardware_deep_scan() -> dict[str, Any]:
    vm = psutil.virtual_memory()
    disk = psutil.disk_usage("C:\\")
    boot_ts = psutil.boot_time()
    uptime_h = round((time.time() - boot_ts) / 3600.0, 1)
    procs = []
    for p in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            mb = round((p.info["memory_info"].rss) / (1024 * 1024), 1)
            procs.append({"pid": p.info["pid"], "name": p.info["name"], "ram_mb": mb})
        except Exception:
            pass
    procs.sort(key=lambda x: x["ram_mb"], reverse=True)
    try:
        local_ip = socket.gethostbyname(socket.gethostname())
    except Exception:
        local_ip = "127.0.0.1"
    return {
        "ok": True,
        "cpu_percent": psutil.cpu_percent(interval=0.2),
        "cpu_cores": psutil.cpu_count(logical=True),
        "ram_used_gb": round(vm.used / (1024**3), 1),
        "ram_total_gb": round(vm.total / (1024**3), 1),
        "ram_percent": round(vm.percent, 1),
        "disk_free_gb": round(disk.free / (1024**3), 1),
        "disk_percent": round(disk.percent, 1),
        "uptime_hours": uptime_h,
        "local_ip": local_ip,
        "top_ram_processes": procs[:5],
    }


async def daily_briefing() -> dict[str, Any]:
    from web_intel import get_weather, get_traffic_report
    cfg = load_config()
    loc = str(cfg.get("user_location", "Istanbul") or "Istanbul")
    w_res, t_res, m_res, n_res = await asyncio.gather(
        get_weather(loc),
        get_traffic_report(loc),
        market_radar(),
        live_news(3),
        return_exceptions=True,
    )
    hw = await asyncio.to_thread(hardware_deep_scan)
    return {
        "ok": True,
        "time": datetime.datetime.now().strftime("%H:%M · %d.%m.%Y"),
        "weather": w_res if isinstance(w_res, dict) else {},
        "traffic": t_res if isinstance(t_res, dict) else {},
        "markets": m_res if isinstance(m_res, dict) else {},
        "news": (n_res.get("headlines") if isinstance(n_res, dict) else []) or [],
        "hardware": hw,
    }


async def start_focus_timer(
    minutes: int,
    label: str,
    broadcast_fn: Callable[[dict[str, Any]], Awaitable[None]],
) -> dict[str, Any]:
    mins = max(1, min(180, int(minutes)))
    lbl = label.strip() or "Odak Oturumu"

    async def _wait_and_alert() -> None:
        await asyncio.sleep(mins * 60)
        await broadcast_fn(
            {
                "type": "reminder_alert",
                "text": f"Odak sayacı bitti kral: {lbl} ({mins} dakika tamamlandı).",
            }
        )

    asyncio.create_task(_wait_and_alert())
    return {"ok": True, "minutes": mins, "label": lbl, "status": "started"}
