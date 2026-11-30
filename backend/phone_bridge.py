# language: Python 3.14, file: backend/phone_bridge.py, target: Windows 11
"""
PC -> Android Telefon Kontrol Köprüsü (USB veya Kablosuz ADB).
PC'deki Jarvis'e 'telefondan Instagram aç', 'telefonun şarjı kaç?', 'telefonu çaldır',
'telefondaki bildirimleri oku' diyebilmeni sağlar.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

PHONE_APP_PACKAGES: dict[str, str] = {
    "whatsapp": "com.whatsapp",
    "instagram": "com.instagram.android",
    "youtube": "com.google.android.youtube",
    "spotify": "com.spotify.music",
    "tiktok": "com.zhiliaoapp.musically",
    "discord": "com.discord",
    "chrome": "com.android.chrome",
    "telegram": "org.telegram.messenger",
    "twitter": "com.twitter.android",
    "x": "com.twitter.android",
    "kamera": "com.android.camera",
    "camera": "com.android.camera",
    "ayarlar": "com.android.settings",
    "settings": "com.android.settings",
    "galeri": "com.sec.android.gallery3d",
    "netflix": "com.netflix.mediaclient",
    "twitch": "tv.twitch.android.app",
    "kick": "com.kick.mobile",
    "haritalar": "com.google.android.apps.maps",
    "maps": "com.google.android.apps.maps",
    "gmail": "com.google.android.gm",
    "play store": "com.android.vending",
}

ANDROID_KEYS: dict[str, str] = {
    "home": "KEYCODE_HOME",
    "back": "KEYCODE_BACK",
    "geri": "KEYCODE_BACK",
    "power": "KEYCODE_POWER",
    "vol_up": "KEYCODE_VOLUME_UP",
    "vol_down": "KEYCODE_VOLUME_DOWN",
    "play_pause": "KEYCODE_MEDIA_PLAY_PAUSE",
    "next": "KEYCODE_MEDIA_NEXT",
    "prev": "KEYCODE_MEDIA_PREVIOUS",
    "enter": "KEYCODE_ENTER",
    "wake": "KEYCODE_WAKEUP",
}


def find_adb() -> str | None:
    found = shutil.which("adb")
    if found:
        return found
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / r"Android\Sdk\platform-tools\adb.exe",
        Path.home() / r"AppData\Local\Android\Sdk\platform-tools\adb.exe",
        Path(r"C:\platform-tools\adb.exe"),
    ]
    for p in candidates:
        if p.exists():
            return str(p)
    return None


def _run_adb(args: list[str], timeout: int = 8) -> dict[str, Any]:
    adb = find_adb()
    if not adb:
        return {
            "ok": False,
            "error": "ADB bulunamadı. Android Studio platform-tools kuruluysa PATH'e ekleyin veya USB/Kablosuz Hata Ayıklama açın.",
        }
    try:
        proc = subprocess.run(
            [adb, *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
        return {
            "ok": proc.returncode == 0,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def phone_status() -> dict[str, Any]:
    res = _run_adb(["devices", "-l"])
    if not res["ok"]:
        return res
    lines = [l.strip() for l in res["stdout"].splitlines()[1:] if l.strip() and "device" in l and "unauthorized" not in l]
    if not lines:
        return {
            "ok": False,
            "connected": False,
            "error": "Bağlı Android telefon yok. USB kablo takın veya Ayarlar'dan Kablosuz ADB IP:Port bağlayın.",
        }
    bat = _run_adb(["shell", "dumpsys", "battery"])
    level = None
    m = re.search(r"level:\s*(\d+)", bat.get("stdout", ""))
    if m:
        level = int(m.group(1))
    model_r = _run_adb(["shell", "getprop", "ro.product.model"])
    return {
        "ok": True,
        "connected": True,
        "device": lines[0],
        "model": model_r.get("stdout", "Android"),
        "battery_percent": level,
    }


def phone_connect_wireless(ip_port: str) -> dict[str, Any]:
    return _run_adb(["connect", ip_port.strip()], timeout=10)


def phone_open_app(app_name: str) -> dict[str, Any]:
    q = app_name.lower().strip()
    pkg = PHONE_APP_PACKAGES.get(q)

    # Dynamic package discovery on connected phone
    if not pkg:
        pkgs = _run_adb(["shell", "pm", "list", "packages"])
        if pkgs.get("ok"):
            for line in pkgs["stdout"].splitlines():
                p = line.replace("package:", "").strip()
                if q in p.lower():
                    pkg = p
                    break

    if not pkg:
        return {"ok": False, "error": f"Telefonda '{app_name}' paketi bulunamadı."}

    # Wake screen first, then launch package via monkey launcher intent
    _run_adb(["shell", "input", "keyevent", "KEYCODE_WAKEUP"])
    res = _run_adb(["shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"])
    return {"ok": res["ok"], "package": pkg, "detail": res.get("stdout") or res.get("stderr") or res.get("error")}


def phone_open_url(url: str) -> dict[str, Any]:
    target = url if url.startswith(("http://", "https://")) else "https://" + url
    _run_adb(["shell", "input", "keyevent", "KEYCODE_WAKEUP"])
    res = _run_adb(["shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", target])
    return {"ok": res["ok"], "url": target}


def phone_send_key(key: str) -> dict[str, Any]:
    kc = ANDROID_KEYS.get(key.lower().strip(), key.upper())
    return _run_adb(["shell", "input", "keyevent", kc])


def phone_type_text(text: str) -> dict[str, Any]:
    escaped = text.replace(" ", "%s").replace("'", "")
    return _run_adb(["shell", "input", "text", escaped])


def phone_notifications() -> dict[str, Any]:
    res = _run_adb(["shell", "dumpsys", "notification", "--noredact"], timeout=10)
    if not res["ok"]:
        return res
    titles = re.findall(r"android\.title=String\s*\((.*?)\)", res["stdout"])
    texts = re.findall(r"android\.text=String\s*\((.*?)\)", res["stdout"])
    items = []
    for t, b in zip(titles[:10], texts[:10]):
        if t.strip() or b.strip():
            items.append({"title": t.strip(), "body": b.strip()})
    return {"ok": True, "notifications": items[:8]}


def phone_find_ring() -> dict[str, Any]:
    _run_adb(["shell", "input", "keyevent", "KEYCODE_WAKEUP"])
    for _ in range(5):
        _run_adb(["shell", "input", "keyevent", "KEYCODE_VOLUME_UP"])
    res = _run_adb(
        ["shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"]
    )
    return {"ok": res["ok"], "action": "phone_wake_and_ring"}


_PHONE_SIZE_CACHE: tuple[int, int] = (1080, 2400)


def phone_get_screen_size() -> tuple[int, int]:
    global _PHONE_SIZE_CACHE
    res = _run_adb(["shell", "wm", "size"], timeout=4)
    if res.get("ok"):
        m = re.search(r"(\d+)x(\d+)", res.get("stdout", ""))
        if m:
            _PHONE_SIZE_CACHE = (int(m.group(1)), int(m.group(2)))
    return _PHONE_SIZE_CACHE


def phone_tap_norm(nx: float, ny: float) -> dict[str, Any]:
    w, h = _PHONE_SIZE_CACHE
    px = max(0, min(w - 1, int(float(nx) * w)))
    py = max(0, min(h - 1, int(float(ny) * h)))
    res = _run_adb(["shell", "input", "tap", str(px), str(py)], timeout=4)
    return {"ok": res.get("ok", False), "x": px, "y": py}


def phone_swipe_norm(x1: float, y1: float, x2: float, y2: float, duration_ms: int = 240) -> dict[str, Any]:
    w, h = _PHONE_SIZE_CACHE
    p1x, p1y = int(x1 * w), int(y1 * h)
    p2x, p2y = int(x2 * w), int(y2 * h)
    res = _run_adb(["shell", "input", "swipe", str(p1x), str(p1y), str(p2x), str(p2y), str(duration_ms)], timeout=5)
    return {"ok": res.get("ok", False)}


def phone_capture_jpeg(max_height: int = 760, quality: int = 58) -> bytes | None:
    """Captures live Android screen over USB/Wireless ADB and returns compressed JPEG bytes."""
    import io
    from PIL import Image

    adb = find_adb()
    if not adb:
        return None
    try:
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.run(
            [adb, "exec-out", "screencap", "-p"],
            capture_output=True,
            timeout=5,
            creationflags=creationflags,
        )
        if proc.returncode != 0 or len(proc.stdout) < 512:
            return None
        img = Image.open(io.BytesIO(proc.stdout)).convert("RGB")
        global _PHONE_SIZE_CACHE
        _PHONE_SIZE_CACHE = (img.width, img.height)
        if img.height > max_height:
            ratio = max_height / float(img.height)
            img = img.resize((max(180, int(img.width * ratio)), max_height), Image.Resampling.BILINEAR)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality)
        return buf.getvalue()
    except Exception:
        return None


def phone_tap_text(target_text: str) -> dict[str, Any]:
    """
    Autonomous Android UI Element Clicker via ADB uiautomator XML dump:
    Finds ANY visible button, server, channel, or label matching target_text on the phone screen and taps its center!
    """
    import xml.etree.ElementTree as ET

    q = target_text.strip().lower()
    if not q:
        return {"ok": False, "error": "Tıklanacak metin boş."}

    _run_adb(["shell", "uiautomator", "dump", "/sdcard/jarvis_ui.xml"], timeout=6)
    xml_res = _run_adb(["shell", "cat", "/sdcard/jarvis_ui.xml"], timeout=6)
    if not xml_res.get("ok") or "<hierarchy" not in xml_res.get("stdout", ""):
        return {"ok": False, "error": "Telefon ekran arayüzü okunamadı (ADB bağlı değil veya ekran kilitli)."}

    try:
        root = ET.fromstring(xml_res["stdout"])
    except Exception as exc:
        return {"ok": False, "error": f"UI XML hatası: {exc}"}

    best_bounds = None
    best_label = ""
    for node in root.iter("node"):
        txt = (node.attrib.get("text") or "").strip()
        desc = (node.attrib.get("content-desc") or "").strip()
        combined = f"{txt} {desc}".lower()
        if q in combined:
            bounds = node.attrib.get("bounds", "")
            m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
            if m:
                x1, y1, x2, y2 = map(int, m.groups())
                best_bounds = ((x1 + x2) // 2, (y1 + y2) // 2)
                best_label = txt or desc
                if txt.lower() == q or desc.lower() == q:
                    break

    if not best_bounds:
        return {"ok": False, "error": f"Telefon ekranında '{target_text}' öğesi bulunamadı."}

    cx, cy = best_bounds
    tap = _run_adb(["shell", "input", "tap", str(cx), str(cy)], timeout=4)
    return {"ok": tap.get("ok", False), "tapped": best_label, "x": cx, "y": cy}


def phone_discord_voice(server: str = "", channel: str = "", duration_minutes: float = 0) -> dict[str, Any]:
    """Opens Discord on ADB-connected Android phone, navigates to server & voice channel by UI text, and taps Join Voice."""
    import time as _time

    opened = phone_open_app("discord")
    if not opened.get("ok"):
        return {"ok": False, "error": opened.get("error") or "Telefonda Discord açılamadı (ADB bağlı mı?)."}

    steps: list[str] = ["Discord açıldı"]
    _time.sleep(2.2)

    if server.strip():
        r_srv = phone_tap_text(server.strip())
        if r_srv.get("ok"):
            steps.append(f"Sunucu seçildi: {r_srv.get('tapped')}")
            _time.sleep(1.2)
        else:
            steps.append(f"Sunucu ekranda bulunamadı: {server}")

    if channel.strip():
        r_ch = phone_tap_text(channel.strip())
        if r_ch.get("ok"):
            steps.append(f"Kanal tıklandı: {r_ch.get('tapped')}")
            _time.sleep(1.1)
            for join_lbl in ("sese katıl", "join voice", "katıl", "bağlan"):
                r_join = phone_tap_text(join_lbl)
                if r_join.get("ok"):
                    steps.append(f"Sese bağlanıldı: {r_join.get('tapped')}")
                    break

    return {"ok": True, "device": "phone_adb", "steps": steps, "duration_minutes": duration_minutes}
