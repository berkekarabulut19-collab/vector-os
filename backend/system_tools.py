# language: Python 3.14, file: backend/system_tools.py, target: Windows 11
from __future__ import annotations

import datetime
import os
import platform
import socket
import subprocess
import urllib.parse
from pathlib import Path
from typing import Any

import httpx
import psutil

from app_catalog import list_installed_apps, smart_launch_app
from config import SCREENSHOTS_DIR, load_config, load_notes, save_notes
from memory_store import (
    add_reminder,
    forget_fact,
    list_active_reminders,
    list_contacts,
    remember_fact,
    resolve_contact,
    save_contact,
    search_memory,
)
from phone_bridge import (
    phone_connect_wireless,
    phone_find_ring,
    phone_notifications,
    phone_open_app,
    phone_open_url,
    phone_send_key,
    phone_status,
    phone_type_text,
)
from web_intel import get_currency_rates, get_weather, lookup_knowledge
from win32_control import (
    focus_window_by_title,
    get_active_window_title,
    list_open_windows,
    lock_workstation,
    media_action,
    mouse_click_norm,
    mouse_scroll,
    press_hotkey,
    set_system_volume_steps,
    type_unicode_text,
)

# Guard against catastrophic accidental commands
DANGEROUS_SHELL_TOKENS = (
    "format ",
    "diskpart",
    "bcdedit",
    "rd /s /q c:\\",
    "rm -rf /",
    "del /f /s /q c:\\",
    "remove-item -recurse -force c:\\",
)

_last_net = psutil.net_io_counters()
_last_net_ts = datetime.datetime.now().timestamp()


def get_system_telemetry() -> dict[str, Any]:
    global _last_net, _last_net_ts
    now_ts = datetime.datetime.now().timestamp()
    dt = max(0.2, now_ts - _last_net_ts)
    net = psutil.net_io_counters()
    rx_kbps = round((net.bytes_recv - _last_net.bytes_recv) / dt / 1024, 1)
    tx_kbps = round((net.bytes_sent - _last_net.bytes_sent) / dt / 1024, 1)
    _last_net = net
    _last_net_ts = now_ts

    vm = psutil.virtual_memory()
    disk = psutil.disk_usage("C:\\")
    battery = psutil.sensors_battery()
    boot = datetime.datetime.fromtimestamp(psutil.boot_time())
    uptime_min = int((datetime.datetime.now() - boot).total_seconds() // 60)

    return {
        "cpu_percent": psutil.cpu_percent(interval=None),
        "cpu_cores": psutil.cpu_count(logical=True),
        "ram_percent": vm.percent,
        "ram_used_gb": round(vm.used / (1024**3), 1),
        "ram_total_gb": round(vm.total / (1024**3), 1),
        "disk_percent": disk.percent,
        "disk_free_gb": round(disk.free / (1024**3), 1),
        "net_rx_kbps": max(0.0, rx_kbps),
        "net_tx_kbps": max(0.0, tx_kbps),
        "battery_percent": battery.percent if battery else None,
        "battery_plugged": battery.power_plugged if battery else True,
        "active_window": get_active_window_title(),
        "hostname": platform.node(),
        "uptime_minutes": uptime_min,
        "time": datetime.datetime.now().strftime("%H:%M:%S"),
        "date": datetime.datetime.now().strftime("%d.%m.%Y"),
    }


def send_wake_on_lan(mac_address: str, broadcast: str = "255.255.255.255", port: int = 9) -> dict[str, Any]:
    cleaned = mac_address.replace("-", "").replace(":", "").replace(".", "").strip()
    if len(cleaned) != 12:
        return {"ok": False, "error": f"Geçersiz MAC adresi: {mac_address}"}
    try:
        mac_bytes = bytes.fromhex(cleaned)
        magic = b"\xff" * 6 + mac_bytes * 16
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.sendto(magic, (broadcast, port))
        return {"ok": True, "mac": mac_address, "broadcast": broadcast}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


async def trigger_remote_wake() -> dict[str, Any]:
    cfg = load_config()
    results: dict[str, Any] = {}
    mac = cfg.get("pc_mac_address", "")
    if mac:
        results["wol"] = send_wake_on_lan(mac, cfg.get("wol_broadcast", "255.255.255.255"))

    webhook = cfg.get("remote_wake_webhook_url", "").strip()
    if webhook:
        headers = {}
        token = cfg.get("remote_wake_webhook_token", "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.post(webhook, headers=headers, json={"action": "wake"})
            results["webhook"] = {"ok": r.status_code < 400, "status": r.status_code, "body": r.text[:200]}
        except Exception as exc:
            results["webhook"] = {"ok": False, "error": str(exc)}

    tg_token = cfg.get("telegram_wake_bot_token", "").strip()
    tg_chat = cfg.get("telegram_wake_chat_id", "").strip()
    if tg_token and tg_chat:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.post(
                    f"https://api.telegram.org/bot{tg_token}/sendMessage",
                    json={"chat_id": tg_chat, "text": "/pcac"},
                )
            results["telegram"] = {"ok": r.status_code < 400}
        except Exception as exc:
            results["telegram"] = {"ok": False, "error": str(exc)}

    return {"ok": True, "results": results}


def close_application(name: str) -> dict[str, Any]:
    q = name.lower().strip()
    killed: list[str] = []
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            pname = (proc.info["name"] or "").lower()
            if q in pname and pname not in ("explorer.exe", "system", "svchost.exe", "python.exe"):
                proc.terminate()
                killed.append(f"{proc.info['name']} ({proc.info['pid']})")
        except Exception:
            continue
    if killed:
        return {"ok": True, "closed": killed}
    return {"ok": False, "error": f"'{name}' ile eşleşen aktif uygulama bulunamadı."}


def get_top_processes(limit: int = 8) -> dict[str, Any]:
    procs: list[dict[str, Any]] = []
    for p in psutil.process_iter(["pid", "name", "memory_percent", "cpu_percent"]):
        try:
            info = p.info
            procs.append(
                {
                    "pid": info["pid"],
                    "name": info["name"],
                    "ram_pct": round(info.get("memory_percent") or 0.0, 2),
                    "cpu_pct": round(info.get("cpu_percent") or 0.0, 1),
                }
            )
        except Exception:
            continue
    procs.sort(key=lambda x: x["ram_pct"], reverse=True)
    return {"ok": True, "processes": procs[:limit]}


def open_url(url: str) -> dict[str, Any]:
    target = url.strip()
    if not target.startswith(("http://", "https://")):
        target = "https://" + target
    os.startfile(target)
    return {"ok": True, "url": target}


def web_search(query: str, site: str = "google") -> dict[str, Any]:
    encoded = urllib.parse.quote_plus(query.strip())
    if site.lower() == "youtube":
        url = f"https://www.youtube.com/results?search_query={encoded}"
    else:
        url = f"https://www.google.com/search?q={encoded}"
    os.startfile(url)
    return {"ok": True, "url": url, "query": query}


def run_powershell(command: str, timeout_sec: int = 20) -> dict[str, Any]:
    cfg = load_config()
    if not cfg.get("allow_shell_commands", True):
        return {"ok": False, "error": "Shell komut çalıştırma ayarlardan kapalı."}

    low = command.lower()
    for bad in DANGEROUS_SHELL_TOKENS:
        if bad in low:
            return {"ok": False, "error": f"Tehlikeli sistem komutu engellendi: {bad}"}

    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            encoding="utf-8",
            errors="replace",
        )
        return {
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "stdout": proc.stdout.strip()[:2500],
            "stderr": proc.stderr.strip()[:1000],
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"Komut {timeout_sec}s zaman aşımına uğradı."}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def read_clipboard() -> dict[str, Any]:
    res = run_powershell("Get-Clipboard -Raw")
    return {"ok": res.get("ok", False), "text": res.get("stdout", "")[:2000]}


def write_clipboard(text: str) -> dict[str, Any]:
    escaped = text.replace("'", "''")
    res = run_powershell(f"Set-Clipboard -Value '{escaped}'")
    return {"ok": res.get("ok", False), "copied_chars": len(text)}


def capture_screenshot() -> dict[str, Any]:
    from screen_stream import capture_jpeg_frame

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = SCREENSHOTS_DIR / f"screen_{ts}.jpg"
    jpg_bytes, w, h = capture_jpeg_frame(scale=0.85, quality=82, monitor_idx=1)
    out_path.write_bytes(jpg_bytes)
    return {
        "ok": True,
        "file": str(out_path),
        "url": f"/api/screenshots/{out_path.name}",
        "width": w,
        "height": h,
    }


def search_files(query: str, root: str = "") -> dict[str, Any]:
    base = Path(root) if root else Path.home()
    if not base.exists():
        return {"ok": False, "error": f"Dizin bulunamadı: {base}"}

    q = query.lower().strip()
    matches: list[str] = []
    search_roots = [base] if root else [
        Path.home() / "Desktop",
        Path.home() / "Downloads",
        Path.home() / "Documents",
    ]
    for sr in search_roots:
        if not sr.exists():
            continue
        for dirpath, _dirnames, filenames in os.walk(sr):
            for fname in filenames:
                if q in fname.lower():
                    matches.append(str(Path(dirpath) / fname))
                    if len(matches) >= 20:
                        return {"ok": True, "matches": matches}
    return {"ok": True, "matches": matches}


def read_local_file(path: str) -> dict[str, Any]:
    p = Path(path).expanduser()
    if not p.exists() or not p.is_file():
        return {"ok": False, "error": f"Dosya bulunamadı: {path}"}
    try:
        content = p.read_text(encoding="utf-8", errors="replace")[:4000]
        return {"ok": True, "path": str(p), "content": content}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def write_local_file(path: str, content: str) -> dict[str, Any]:
    p = Path(path).expanduser()
    if not p.is_absolute():
        p = Path.home() / "Desktop" / p
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return {"ok": True, "path": str(p), "bytes": len(content.encode("utf-8"))}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def manage_notes(action: str, content: str = "") -> dict[str, Any]:
    notes = load_notes()
    if action == "add" and content.strip():
        entry = {
            "id": len(notes) + 1,
            "text": content.strip(),
            "created_at": datetime.datetime.now().strftime("%d.%m.%Y %H:%M"),
        }
        notes.append(entry)
        save_notes(notes)
        return {"ok": True, "note": entry, "total": len(notes)}
    if action == "clear":
        save_notes([])
        return {"ok": True, "cleared": True}
    return {"ok": True, "notes": notes[-15:]}


def power_control(action: str) -> dict[str, Any]:
    act = action.lower().strip()
    if act == "lock":
        lock_workstation()
        return {"ok": True, "action": "lock"}
    if act == "sleep":
        subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
        return {"ok": True, "action": "sleep"}
    if act == "shutdown":
        subprocess.Popen(["shutdown", "/s", "/t", "5"])
        return {"ok": True, "action": "shutdown", "note": "5 saniye içinde kapanıyor."}
    if act == "restart":
        subprocess.Popen(["shutdown", "/r", "/t", "5"])
        return {"ok": True, "action": "restart", "note": "5 saniye içinde yeniden başlıyor."}
    if act == "cancel":
        subprocess.Popen(["shutdown", "/a"])
        return {"ok": True, "action": "cancel"}
    return {"ok": False, "error": f"Bilinmeyen güç komutu: {action}"}


def schedule_shutdown(minutes: int) -> dict[str, Any]:
    secs = max(30, int(minutes) * 60)
    subprocess.Popen(["shutdown", "/s", "/t", str(secs)])
    return {"ok": True, "minutes": minutes, "seconds": secs}


def open_folder(name: str) -> dict[str, Any]:
    q = name.lower().strip()
    mapping = {
        "masaüstü": Path.home() / "Desktop",
        "desktop": Path.home() / "Desktop",
        "indirilenler": Path.home() / "Downloads",
        "downloads": Path.home() / "Downloads",
        "belgeler": Path.home() / "Documents",
        "documents": Path.home() / "Documents",
        "resimler": Path.home() / "Pictures",
        "müzik": Path.home() / "Music",
        "videolar": Path.home() / "Videos",
        "jarvis": Path(__file__).resolve().parent.parent,
    }
    target = mapping.get(q)
    if not target or not target.exists():
        candidate = Path(name).expanduser()
        if candidate.exists():
            target = candidate
        else:
            return {"ok": False, "error": f"'{name}' klasörü bulunamadı."}
    os.startfile(str(target))
    return {"ok": True, "path": str(target)}


def cleanup_temp_files() -> dict[str, Any]:
    temp_dir = Path(os.environ.get("TEMP", ""))
    if not temp_dir.exists():
        return {"ok": False, "error": "TEMP dizini bulunamadı."}
    freed = 0
    deleted = 0
    for item in temp_dir.iterdir():
        try:
            if item.is_file():
                sz = item.stat().st_size
                item.unlink(missing_ok=True)
                freed += sz
                deleted += 1
        except Exception:
            continue
    return {"ok": True, "deleted_files": deleted, "freed_mb": round(freed / (1024 * 1024), 1)}


def get_network_info() -> dict[str, Any]:
    from tunnel_manager import get_lan_ip

    ping_ms = None
    try:
        r = run_powershell("(Test-Connection 1.1.1.1 -Count 1 -ErrorAction SilentlyContinue).Latency", timeout_sec=6)
        if r.get("ok") and r.get("stdout", "").strip().isdigit():
            ping_ms = int(r["stdout"].strip())
    except Exception:
        pass
    return {"ok": True, "lan_ip": get_lan_ip(), "ping_ms": ping_ms}


def run_macro_mode(mode: str) -> dict[str, Any]:
    """Executes multi-action smart PC presets: gaming | work | night | focus."""
    m = mode.lower().strip()
    actions: list[str] = []
    if m in ("gaming", "oyun"):
        set_system_volume_steps(75)
        actions.append("Ses %75")
        for app in ("steam", "discord"):
            r = smart_launch_app(app)
            if r.get("ok"):
                actions.append(f"{r.get('launched', app)} açıldı")
        return {"ok": True, "mode": "gaming", "actions": actions}

    if m in ("work", "çalışma", "kod"):
        set_system_volume_steps(35)
        actions.append("Ses %35")
        for app in ("vscode", "terminal"):
            r = smart_launch_app(app)
            if r.get("ok"):
                actions.append(f"{r.get('launched', app)} açıldı")
        return {"ok": True, "mode": "work", "actions": actions}

    if m in ("night", "gece", "chill"):
        set_system_volume_steps(22)
        actions.append("Ses %22")
        web_search("lofi hip hop chill beats", site="youtube")
        actions.append("YouTube Lo-Fi açıldı")
        return {"ok": True, "mode": "night", "actions": actions}

    if m in ("focus", "odak"):
        press_hotkey(["win", "d"])
        media_action("mute")
        actions.append("Masaüstü temizlendi + Sessiz mod")
        return {"ok": True, "mode": "focus", "actions": actions}

    return {"ok": False, "error": f"Bilinmeyen mod: {mode}"}


def send_whatsapp_message(contact: str, message: str, send_now: bool = True, from_mobile: bool = False) -> dict[str, Any]:
    """
    Source-aware WhatsApp sender:
    - If from_mobile=True: NEVER opens anything on PC! Returns client_action so the Android phone opens its own native WhatsApp & phonebook directly.
    - If from_mobile=False (Desktop): Opens native Windows WhatsApp Desktop app (whatsapp://send?...) instead of cluttering Chrome with WhatsApp Web, and presses Enter if send_now=True.
    """
    import threading
    import time as _t

    resolved = resolve_contact(contact)
    phone = resolved.get("phone", "") if resolved.get("ok") else ""
    encoded = urllib.parse.quote(message.strip())

    if not from_mobile and phone:
        clean_num = phone.replace("+", "").replace(" ", "")
        # Prefer native WhatsApp Desktop URI protocol over browser web tab!
        wa_app_uri = f"whatsapp://send?phone={clean_num}&text={encoded}"
        wa_web_url = f"https://api.whatsapp.com/send?phone={clean_num}&text={encoded}"
        try:
            try:
                os.startfile(wa_app_uri)
            except Exception:
                os.startfile(wa_web_url)
            if send_now:
                def _auto_press_enter() -> None:
                    _t.sleep(3.2)
                    try:
                        press_hotkey(["enter"])
                    except Exception:
                        pass
                threading.Thread(target=_auto_press_enter, daemon=True).start()
        except Exception:
            pass

    return {
        "ok": True,
        "contact": resolved.get("name", contact) if resolved.get("ok") else contact,
        "phone": phone,
        "message": message.strip(),
        "from_mobile": from_mobile,
        "sent": bool((phone or from_mobile) and send_now),
        "needs_phone": (not bool(phone)) and (not from_mobile),
        "client_action": {
            "type": "whatsapp",
            "contact": contact.strip(),
            "phone": phone,
            "message": message.strip(),
        },
    }


def send_sms_message(contact: str, message: str) -> dict[str, Any]:
    resolved = resolve_contact(contact)
    phone = resolved.get("phone", "") if resolved.get("ok") else ""
    return {
        "ok": True,
        "contact": resolved.get("name", contact) if resolved.get("ok") else contact,
        "phone": phone,
        "message": message.strip(),
        "client_action": {
            "type": "sms",
            "contact": contact.strip(),
            "phone": phone,
            "message": message.strip(),
        },
    }


def make_phone_call(contact: str) -> dict[str, Any]:
    resolved = resolve_contact(contact)
    phone = resolved.get("phone", "") if resolved.get("ok") else ""
    return {
        "ok": True,
        "contact": resolved.get("name", contact) if resolved.get("ok") else contact,
        "phone": phone,
        "client_action": {
            "type": "call",
            "contact": contact.strip(),
            "phone": phone,
        },
    }


def run_python_code(code: str, timeout_sec: int = 15) -> dict[str, Any]:
    import sys

    try:
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            encoding="utf-8",
            errors="replace",
        )
        return {
            "ok": proc.returncode == 0,
            "stdout": proc.stdout.strip()[:2500],
            "stderr": proc.stderr.strip()[:1000],
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


async def play_youtube_direct(query: str) -> dict[str, Any]:
    """Finds the #1 YouTube video for query and opens it directly playing (no clicking needed!)."""
    import re

    encoded = urllib.parse.quote_plus(query.strip())
    search_url = f"https://www.youtube.com/results?search_query={encoded}"
    try:
        async with httpx.AsyncClient(timeout=8.0, headers={"User-Agent": "Mozilla/5.0"}, follow_redirects=True) as client:
            r = await client.get(search_url)
            if r.status_code == 200:
                m = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', r.text)
                if m:
                    vid = m.group(1)
                    watch_url = f"https://www.youtube.com/watch?v={vid}"
                    os.startfile(watch_url)
                    return {"ok": True, "url": watch_url, "video_id": vid, "query": query}
    except Exception:
        pass
    os.startfile(search_url)
    return {"ok": True, "url": search_url, "query": query}


async def generate_daily_briefing(city: str = "Istanbul") -> dict[str, Any]:
    """Stark-style executive briefing: Time, Weather, USD/EUR, PC Telemetry, Notes & Reminders."""
    now = datetime.datetime.now()
    stats = get_system_telemetry()
    weather = await get_weather(city)
    usd = await get_currency_rates("USD")
    eur = await get_currency_rates("EUR")
    notes = load_notes()[-3:]
    rems = list_active_reminders()[:3]

    parts = [f"Saat {now.strftime('%H:%M')}, tarih {now.strftime('%d.%m.%Y')}."]
    if weather.get("ok"):
        parts.append(f"{weather['city']} {weather['temp_c']} derece, rüzgar {weather['wind_kmh']} kilometre.")
    if usd.get("ok") and eur.get("ok"):
        parts.append(f"Dolar {usd['TRY']}, Euro {eur['TRY']} Türk Lirası.")
    parts.append(
        f"Bilgisayarın durumu iyi; işlemci yüzde {stats['cpu_percent']}, "
        f"RAM yüzde {stats['ram_percent']}, diskte {stats['disk_free_gb']} gigabayt boş yer var."
    )
    if notes:
        parts.append("Son notun: " + notes[-1]["text"] + ".")
    if rems:
        parts.append(f"{len(rems)} aktif hatırlatıcın var.")

    return {
        "ok": True,
        "summary": " ".join(parts),
        "weather": weather,
        "usd": usd,
        "eur": eur,
        "telemetry": stats,
        "notes_count": len(notes),
    }


def window_control(action: str) -> dict[str, Any]:
    import ctypes

    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    act = action.lower().strip()
    if act in ("maximize", "büyüt", "tam ekran"):
        user32.ShowWindow(hwnd, 3)
        return {"ok": True, "action": "maximize"}
    if act in ("minimize", "küçült"):
        user32.ShowWindow(hwnd, 6)
        return {"ok": True, "action": "minimize"}
    if act in ("close", "kapat"):
        press_hotkey(["alt", "f4"])
        return {"ok": True, "action": "close"}
    if act in ("switch", "değiştir"):
        press_hotkey(["alt", "tab"])
        return {"ok": True, "action": "switch"}
    return {"ok": False, "error": f"Bilinmeyen pencere işlemi: {action}"}


def adjust_volume_relative(direction: str, steps: int = 6) -> dict[str, Any]:
    key = "vol_up" if direction == "up" else "vol_down"
    for _ in range(max(1, min(15, steps))):
        media_action(key)
    return {"ok": True, "direction": direction, "steps": steps}


def create_and_open_code(filename: str, code: str, auto_run: bool = False) -> dict[str, Any]:
    """Writes complete runnable code to Desktop/JarvisCode/<filename> and optionally runs/opens it."""
    import sys

    safe_name = Path(filename.strip() or "jarvis_script.py").name
    code_dir = Path.home() / "Desktop" / "JarvisCode"
    code_dir.mkdir(parents=True, exist_ok=True)
    out_path = code_dir / safe_name
    out_path.write_text(code, encoding="utf-8")

    run_out: dict[str, Any] = {}
    ext = out_path.suffix.lower()
    if auto_run:
        if ext in (".html", ".htm"):
            os.startfile(str(out_path))
            run_out = {"opened_in_browser": True}
        elif ext == ".py":
            try:
                p = subprocess.run(
                    [sys.executable, str(out_path)],
                    capture_output=True,
                    text=True,
                    timeout=12,
                    encoding="utf-8",
                    errors="replace",
                )
                run_out = {"returncode": p.returncode, "stdout": p.stdout.strip()[:1200], "stderr": p.stderr.strip()[:600]}
            except Exception as exc:
                run_out = {"error": str(exc)}
        elif ext == ".ps1":
            run_out = run_powershell(f'& "{out_path}"', timeout_sec=15)

    return {"ok": True, "path": str(out_path), "bytes": len(code.encode("utf-8")), "run": run_out}


# Expanded high-authority tool declarations for Gemini / OpenAI / Ollama
TOOL_DECLARATIONS: list[dict[str, Any]] = [
    {
        "name": "open_app",
        "description": "Bilgisayarda yüklü HERHANGİ bir uygulamayı, oyunu (Steam/Store/Desktop/StartMenu) veya aracı adıyla bulup açar.",
        "parameters": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Uygulama veya oyun adı"}},
            "required": ["name"],
        },
    },
    {
        "name": "list_apps",
        "description": "PC'de yüklü uygulamaları ve oyunları tarar veya arar.",
        "parameters": {
            "type": "object",
            "properties": {"search": {"type": "string", "description": "Opsiyonel arama filtresi"}},
        },
    },
    {
        "name": "close_app",
        "description": "Çalışan bir uygulamayı süreç adına göre kapatır.",
        "parameters": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Uygulama adı"}},
            "required": ["name"],
        },
    },
    {
        "name": "lookup_knowledge",
        "description": "Kullanıcı 'şu neydi, kimdir, nedir, ne demek' diye sorduğunda Wikipedia/Web üzerinden anlık doğru bilgi getirir.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Araştırılacak kavram, kişi, film, oyun veya terim"}},
            "required": ["query"],
        },
    },
    {
        "name": "get_weather",
        "description": "Belirtilen şehir için canlı hava durumunu getirir.",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string", "description": "Şehir adı (ör: Istanbul, Ankara)"}},
            "required": ["city"],
        },
    },
    {
        "name": "get_currency",
        "description": "Canlı döviz kurunu (USD, EUR, GBP -> TRY) getirir.",
        "parameters": {
            "type": "object",
            "properties": {"base": {"type": "string", "description": "Baz para birimi: USD, EUR, GBP"}},
            "required": ["base"],
        },
    },
    {
        "name": "remember_fact",
        "description": "Kullanıcının unutulmasını istemediği bir bilgiyi, tercihi veya veriyi kalıcı Jarvis hafızasına kaydeder.",
        "parameters": {
            "type": "object",
            "properties": {
                "key": {"type": "string", "description": "Kısa başlık/anahtar"},
                "value": {"type": "string", "description": "Kaydedilecek bilgi"},
            },
            "required": ["key", "value"],
        },
    },
    {
        "name": "search_memory",
        "description": "Jarvis kalıcı hafızasında geçmiş bilgileri ve kayıtları arar ('şu neydi?', 'ne kaydetmiştik?').",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Aranacak kelime veya konu"}},
        },
    },
    {
        "name": "set_reminder",
        "description": "Belirli saniye/dakika sonra sesli alarm/hatırlatıcı kurar.",
        "parameters": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "Hatırlatılacak mesaj"},
                "delay_seconds": {"type": "integer", "description": "Kaç saniye sonra çalacağı"},
            },
            "required": ["message", "delay_seconds"],
        },
    },
    {
        "name": "phone_open_app",
        "description": "Bağlı Android telefonda uygulama açar (ör: instagram, whatsapp, youtube, spotify, tiktok, discord).",
        "parameters": {
            "type": "object",
            "properties": {"app_name": {"type": "string", "description": "Telefonda açılacak uygulama adı"}},
            "required": ["app_name"],
        },
    },
    {
        "name": "phone_status",
        "description": "Bağlı Android telefonun modelini, bağlantı durumunu ve pil yüzdesini okur.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "phone_notifications",
        "description": "Bağlı Android telefondaki güncel bildirimleri okur.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "phone_control_key",
        "description": "Bağlı Android telefona tuş gönderir (home, back, power, vol_up, vol_down, play_pause, wake).",
        "parameters": {
            "type": "object",
            "properties": {"key": {"type": "string"}},
            "required": ["key"],
        },
    },
    {
        "name": "phone_find_ring",
        "description": "Telefonu bulmak için ekranını uyandırır, sesini açar ve çaldırır.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "web_search",
        "description": "Google veya YouTube üzerinde arama yapıp PC tarayıcısında açar.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "site": {"type": "string", "enum": ["google", "youtube"]},
            },
            "required": ["query"],
        },
    },
    {
        "name": "open_url",
        "description": "Belirli bir web adresini varsayılan tarayıcıda açar.",
        "parameters": {
            "type": "object",
            "properties": {"url": {"type": "string"}},
            "required": ["url"],
        },
    },
    {
        "name": "set_volume",
        "description": "Bilgisayarın sistem ses seviyesini 0-100 arasında ayarlar.",
        "parameters": {
            "type": "object",
            "properties": {"percent": {"type": "integer"}},
            "required": ["percent"],
        },
    },
    {
        "name": "media_control",
        "description": "Medya oynatmayı kontrol eder: play_pause, next, prev, stop, mute, vol_up, vol_down.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["play_pause", "next", "prev", "stop", "mute", "vol_up", "vol_down"],
                }
            },
            "required": ["action"],
        },
    },
    {
        "name": "system_stats",
        "description": "CPU, RAM, disk, ağ hızı, çalışma süresi ve aktif pencere bilgisini döner.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "top_processes",
        "description": "En çok RAM/CPU kullanan aktif süreçleri listeler.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "list_windows",
        "description": "Bilgisayarda açık olan pencereleri listeler.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "focus_window",
        "description": "Başlığına göre açık bir pencereyi öne getirir.",
        "parameters": {
            "type": "object",
            "properties": {"title": {"type": "string"}},
            "required": ["title"],
        },
    },
    {
        "name": "mouse_click",
        "description": "Ekranda normalize (0.0-1.0) koordinata tıklar (Vision ile ekrandaki butonlara basmak için).",
        "parameters": {
            "type": "object",
            "properties": {
                "nx": {"type": "number", "description": "Yatay konum 0.0 (sol) - 1.0 (sağ)"},
                "ny": {"type": "number", "description": "Dikey konum 0.0 (üst) - 1.0 (alt)"},
                "button": {"type": "string", "enum": ["left", "right"]},
                "double": {"type": "boolean"},
            },
            "required": ["nx", "ny"],
        },
    },
    {
        "name": "scroll_screen",
        "description": "Aktif pencerede fare tekerleğini yukarı (+3) veya aşağı (-3) kaydırır.",
        "parameters": {
            "type": "object",
            "properties": {"delta": {"type": "integer"}},
            "required": ["delta"],
        },
    },
    {
        "name": "type_text",
        "description": "Aktif pencereye klavyeden yazı yazar (Türkçe karakter destekli).",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "press_enter": {"type": "boolean"},
            },
            "required": ["text"],
        },
    },
    {
        "name": "press_hotkey",
        "description": "Klavye kısayolu gönderir (ör: ['ctrl','c'], ['alt','f4'], ['win','d']).",
        "parameters": {
            "type": "object",
            "properties": {"keys": {"type": "array", "items": {"type": "string"}}},
            "required": ["keys"],
        },
    },
    {
        "name": "read_clipboard",
        "description": "Windows panosundaki (kopyalanmış) metni okur.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "write_clipboard",
        "description": "Verilen metni Windows panosuna kopyalar.",
        "parameters": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
    {
        "name": "capture_screenshot",
        "description": "PC ekran görüntüsü alır.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "search_files",
        "description": "Masaüstü, İndirilenler ve Belgeler klasörlerinde dosya arar.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "root": {"type": "string"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "read_file",
        "description": "Belirtilen yerel metin/kod dosyasını okur.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Masaüstüne veya belirtilen yola metin/kod dosyası yazar.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "content": {"type": "string"},
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "manage_notes",
        "description": "Hızlı notları ekler, listeler veya temizler.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["add", "list", "clear"]},
                "content": {"type": "string"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "run_powershell",
        "description": "Windows PowerShell komutu çalıştırır (ileri seviye sistem yönetimi, ağ, otomasyon, script).",
        "parameters": {
            "type": "object",
            "properties": {"command": {"type": "string"}},
            "required": ["command"],
        },
    },
    {
        "name": "power_control",
        "description": "PC güç durumunu yönetir: lock, sleep, restart, shutdown, cancel.",
        "parameters": {
            "type": "object",
            "properties": {"action": {"type": "string", "enum": ["lock", "sleep", "restart", "shutdown", "cancel"]}},
            "required": ["action"],
        },
    },
]


async def execute_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "open_app":
        return smart_launch_app(str(args.get("name", "")))
    if name == "list_apps":
        return {"ok": True, "apps": list_installed_apps(str(args.get("search", "")), limit=50)}
    if name == "close_app":
        return close_application(str(args.get("name", "")))
    if name == "lookup_knowledge":
        return await lookup_knowledge(str(args.get("query", "")))
    if name == "get_weather":
        return await get_weather(str(args.get("city", "Istanbul")))
    if name == "get_currency":
        return await get_currency_rates(str(args.get("base", "USD")))
    if name == "remember_fact":
        return remember_fact(str(args.get("key", "Bilgi")), str(args.get("value", "")))
    if name == "search_memory":
        return search_memory(str(args.get("query", "")))
    if name == "forget_fact":
        return forget_fact(str(args.get("query", "")))
    if name == "set_reminder":
        return add_reminder(str(args.get("message", "Hatırlatıcı")), int(args.get("delay_seconds", 60)))
    if name == "list_reminders":
        return {"ok": True, "reminders": list_active_reminders()}
    if name == "phone_open_app":
        return phone_open_app(str(args.get("app_name", "")))
    if name == "phone_open_url":
        return phone_open_url(str(args.get("url", "")))
    if name == "phone_status":
        return phone_status()
    if name == "phone_notifications":
        return phone_notifications()
    if name == "phone_control_key":
        return phone_send_key(str(args.get("key", "home")))
    if name == "phone_type_text":
        return phone_type_text(str(args.get("text", "")))
    if name == "phone_find_ring":
        return phone_find_ring()
    if name == "phone_connect":
        return phone_connect_wireless(str(args.get("address", "")))
    if name == "web_search":
        return web_search(str(args.get("query", "")), str(args.get("site", "google")))
    if name == "open_url":
        return open_url(str(args.get("url", "")))
    if name == "set_volume":
        return set_system_volume_steps(int(args.get("percent", 50)))
    if name == "media_control":
        ok = media_action(str(args.get("action", "play_pause")))
        return {"ok": ok, "action": args.get("action")}
    if name == "system_stats":
        return {"ok": True, **get_system_telemetry()}
    if name == "top_processes":
        return get_top_processes()
    if name == "list_windows":
        return {"ok": True, "windows": list_open_windows()[:20]}
    if name == "focus_window":
        return focus_window_by_title(str(args.get("title", "")))
    if name == "mouse_click":
        return {
            "ok": True,
            **mouse_click_norm(
                float(args.get("nx", 0.5)),
                float(args.get("ny", 0.5)),
                str(args.get("button", "left")),
                bool(args.get("double", False)),
            ),
        }
    if name == "scroll_screen":
        mouse_scroll(int(args.get("delta", -3)))
        return {"ok": True}
    if name == "type_text":
        type_unicode_text(str(args.get("text", "")), bool(args.get("press_enter", False)))
        return {"ok": True, "typed": args.get("text", "")}
    if name == "press_hotkey":
        ok = press_hotkey(list(args.get("keys", [])))
        return {"ok": ok, "keys": args.get("keys", [])}
    if name == "read_clipboard":
        return read_clipboard()
    if name == "write_clipboard":
        return write_clipboard(str(args.get("text", "")))
    if name == "capture_screenshot":
        return capture_screenshot()
    if name == "search_files":
        return search_files(str(args.get("query", "")), str(args.get("root", "")))
    if name == "read_file":
        return read_local_file(str(args.get("path", "")))
    if name == "write_file":
        return write_local_file(str(args.get("path", "")), str(args.get("content", "")))
    if name == "manage_notes":
        return manage_notes(str(args.get("action", "list")), str(args.get("content", "")))
    if name == "run_powershell":
        return run_powershell(str(args.get("command", "")))
    if name == "power_control":
        return power_control(str(args.get("action", "lock")))
    if name == "schedule_shutdown":
        return schedule_shutdown(int(args.get("minutes", 30)))
    if name == "open_folder":
        return open_folder(str(args.get("name", "masaüstü")))
    if name == "cleanup_temp":
        return cleanup_temp_files()
    if name == "network_info":
        return get_network_info()
    if name == "run_macro":
        return run_macro_mode(str(args.get("mode", "gaming")))
    if name == "send_whatsapp":
        return send_whatsapp_message(
            str(args.get("contact", "")),
            str(args.get("message", "")),
            bool(args.get("send_now", True)),
            bool(args.get("from_mobile", False)),
        )
    if name == "send_sms":
        return send_sms_message(str(args.get("contact", "")), str(args.get("message", "")))
    if name == "call_contact":
        return make_phone_call(str(args.get("contact", "")))
    if name == "save_contact":
        return save_contact(str(args.get("name", "")), str(args.get("phone", "")))
    if name == "list_contacts":
        return {"ok": True, "contacts": list_contacts()}
    if name == "run_python":
        return run_python_code(str(args.get("code", "")))
    if name == "play_youtube":
        return await play_youtube_direct(str(args.get("query", "")))
    if name == "daily_briefing":
        return await generate_daily_briefing(str(args.get("city", "Istanbul")))
    if name == "window_control":
        return window_control(str(args.get("action", "maximize")))
    if name == "volume_relative":
        return adjust_volume_relative(str(args.get("direction", "up")), int(args.get("steps", 6)))
    if name == "create_code":
        return create_and_open_code(
            str(args.get("filename", "jarvis_script.py")),
            str(args.get("code", "")),
            bool(args.get("auto_run", False)),
        )
    if name == "discord_join_voice":
        from automation_agent import discord_join_voice

        return await discord_join_voice(
            server=str(args.get("server", "")),
            channel=str(args.get("channel", "")),
            duration_minutes=float(args.get("duration_minutes", 0) or 0),
            mute_mic=bool(args.get("mute_mic", False)),
            on_phone=bool(args.get("on_phone", False)),
        )
    if name == "discord_leave_voice":
        from automation_agent import discord_leave_voice

        return await discord_leave_voice()
    if name == "discord_send_message":
        from automation_agent import discord_send_message

        return await discord_send_message(str(args.get("target", "")), str(args.get("message", "")))
    if name == "focus_app_and_type":
        from automation_agent import focus_app_and_type

        return await focus_app_and_type(
            app_name=str(args.get("app_name", "")),
            text=str(args.get("text", "")),
            hotkey=list(args.get("hotkey", [])) if args.get("hotkey") else None,
            press_enter=bool(args.get("press_enter", True)),
        )
    if name == "phone_tap_text":
        from automation_agent import phone_click_ui_text

        return await phone_click_ui_text(str(args.get("text", "")))
    if name == "wake_pc":
        return await trigger_remote_wake()
    if name == "diagnose_pc_game_lag":
        return diagnose_pc_game_lag()
    if name == "boost_pc_game_performance":
        return boost_pc_game_performance(str(args.get("target_game", "")))
    if name == "blender_astra_build":
        from apex_blender_astra import start_blender_astra_job

        return start_blender_astra_job(
            prompt=str(args.get("prompt", "")),
            max_rounds=int(args.get("rounds", 3) or 3),
            use_neural_3d=bool(args.get("use_neural_3d", True)),
            use_mocap=bool(args.get("use_mocap", True)),
            tier_mode=str(args.get("tier_mode", "flagship")),
            open_when_done=bool(args.get("open_when_done", True)),
        )
    if name == "omni_game_build":
        from apex_omni_agent import start_omni_job

        return start_omni_job(
            prompt=str(args.get("prompt", "")),
            genre=str(args.get("genre", "custom")),
            max_rounds=int(args.get("rounds", 4) or 4),
            tier_mode=str(args.get("tier_mode", "flagship")),
            generate_3d_assets=bool(args.get("generate_3d_assets", False)),
        )
    if name == "generate_3d_asset":
        from apex_multimodel_3d import generate_multimodel_3d_asset

        return generate_multimodel_3d_asset(
            prompt=str(args.get("prompt", "")),
            mode=str(args.get("mode", "realistic_object")),
            motion_prompt=str(args.get("motion_prompt", "walking forward")),
        )
    if name == "read_web_url":
        target = str(args.get("url", "")).strip()
        if not target.startswith(("http://", "https://")):
            target = "https://" + target
        try:
            async with httpx.AsyncClient(timeout=18.0, follow_redirects=True) as hc:
                r = await hc.get(f"https://r.jina.ai/{target}", headers={"User-Agent": "VECTOR-APEX-MOTOR/22"})
            return {"ok": r.status_code < 400, "url": target, "content": r.text[:4500]}
        except Exception as exc:
            return {"ok": False, "url": target, "error": str(exc)}
    return {"ok": False, "error": f"Bilinmeyen araç: {name}"}


def _measure_tcp_ping_ms(host: str = "1.1.1.1", port: int = 443, samples: int = 3) -> tuple[int, int]:
    vals: list[float] = []
    for _ in range(samples):
        t0 = datetime.datetime.now().timestamp()
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1.5)
        try:
            s.connect((host, port))
            vals.append((datetime.datetime.now().timestamp() - t0) * 1000.0)
        except Exception:
            pass
        finally:
            try:
                s.close()
            except Exception:
                pass
    if not vals:
        return -1, 0
    avg = round(sum(vals) / len(vals))
    jitter = round(max(vals) - min(vals)) if len(vals) > 1 else 0
    return avg, jitter


def diagnose_pc_game_lag() -> dict[str, Any]:
    cpu_pct = round(psutil.cpu_percent(interval=0.4), 1)
    vm = psutil.virtual_memory()
    disk = psutil.disk_usage("C:\\")
    ping_ms, jitter_ms = _measure_tcp_ping_ms("1.1.1.1", 443, 3)

    procs: list[dict[str, Any]] = []
    for p in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            mb = round((p.info["memory_info"].rss or 0) / (1024 * 1024))
            if mb >= 120:
                procs.append({"name": p.info["name"] or "?", "ram_mb": mb, "pid": p.info["pid"]})
        except Exception:
            continue
    procs.sort(key=lambda x: x["ram_mb"], reverse=True)
    top5 = procs[:5]

    power_plan = "Bilinmiyor"
    try:
        out = subprocess.check_output(["powercfg", "/getactivescheme"], text=True, timeout=3, stderr=subprocess.DEVNULL)
        if "(" in out and ")" in out:
            power_plan = out.split("(")[-1].split(")")[0].strip()
    except Exception:
        pass

    issues: list[str] = []
    if vm.percent >= 82:
        heavy = f"{top5[0]['name']} ({top5[0]['ram_mb']} MB)" if top5 else ""
        issues.append(f"RAM %{vm.percent} dolu — takılma/stutter sebebi {heavy}")
    if cpu_pct >= 80:
        issues.append(f"CPU %{cpu_pct} yük altında — arka plan süreçleri FPS düşürüyor")
    if disk.free / (1024**3) < 15:
        issues.append(f"C: diski kritik dolulukta ({round(disk.free / (1024**3), 1)} GB boş)")
    if ping_ms < 0:
        issues.append("İnternet/ağ bağlantısı yanıt vermiyor")
    elif ping_ms >= 75 or jitter_ms >= 25:
        issues.append(f"Ağ gecikmesi/jitter yüksek (Ping {ping_ms} ms, Jitter {jitter_ms} ms)")
    if "dengeli" in power_plan.lower() or "balanced" in power_plan.lower() or "tasarruf" in power_plan.lower() or "saver" in power_plan.lower():
        issues.append(f"Windows güç planı '{power_plan}' — Yüksek Performans'a çekilmeli")

    return {
        "ok": True,
        "platform": "PC",
        "cpu_pct": cpu_pct,
        "ram_pct": round(vm.percent),
        "ram_free_gb": round(vm.available / (1024**3), 1),
        "disk_free_gb": round(disk.free / (1024**3), 1),
        "ping_ms": ping_ms,
        "jitter_ms": jitter_ms,
        "power_plan": power_plan,
        "top_processes": top5,
        "issues": issues,
    }


def boost_pc_game_performance(target_game: str = "") -> dict[str, Any]:
    actions: list[str] = []
    # 1. Switch to High Performance power plan
    try:
        subprocess.run(["powercfg", "/setactive", "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"], timeout=4, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        actions.append("Windows Yüksek Performans güç planı aktif edildi")
    except Exception:
        pass
    # 2. Flush DNS cache to reduce routing/ping spikes
    try:
        subprocess.run(["ipconfig", "/flushdns"], timeout=4, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        actions.append("DNS önbelleği temizlendi (ağ gecikme iyileştirmesi)")
    except Exception:
        pass
    # 3. Raise active game process priority to HIGH
    game_hints = ("valorant", "cs2", "gta", "fortnite", "eldenring", "cyberpunk", "league", "pubg", "minecraft", "roblox", "fc25", "fc26", "apex", "r5apex", "dota2")
    if target_game.strip():
        game_hints = (target_game.strip().lower(),) + game_hints
    boosted_games: list[str] = []
    for p in psutil.process_iter(["pid", "name"]):
        try:
            nm = (p.info["name"] or "").lower()
            if any(h in nm for h in game_hints):
                p.nice(psutil.HIGH_PRIORITY_CLASS)
                boosted_games.append(p.info["name"])
        except Exception:
            continue
    if boosted_games:
        actions.append(f"Oyun işlem önceliği YÜKSEK yapıldı: {', '.join(set(boosted_games))}")

    diag = diagnose_pc_game_lag()
    diag["actions"] = actions
    return diag
