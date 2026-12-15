# language: Python 3.14, file: backend/desktop_app.py, target: Windows 11 Native App (pywebview / WebView2)
"""
Gerçek yerel Windows Masaüstü Uygulaması (tarayıcı çubuğu / sekme YOK!).
APEX arka plan sunucusu açık değilse veya takılıysa temizleyip başlatır,
ardından yerel WebView2 penceresinde otomatik girişli (?auto=<token>) APEX HUD'unu açar.
Pencere kapatıldığında (X) mikrofon, kamera, tünel ve arka plan sunucusunu ANINDA ve TEMİZ kapatır.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

os.environ.setdefault(
    "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS",
    "--autoplay-policy=no-user-gesture-required --disable-background-timer-throttling --disable-renderer-backgrounding",
)

import webview

from config import load_config

BACKEND_DIR = Path(__file__).resolve().parent


def _port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.35):
            return True
    except Exception:
        return False


def _backend_healthy(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/version", timeout=1.5) as r:
            if r.status == 200:
                data = json.loads(r.read().decode("utf-8", "ignore"))
                return bool(data.get("ok"))
    except Exception:
        pass
    return False


def _kill_port_occupants(port: int) -> None:
    ps = (
        f"$pids = @(); "
        f"Get-NetTCPConnection -LocalPort {port} -ErrorAction SilentlyContinue | ForEach-Object {{ if ($_.OwningProcess -gt 4) {{ $pids += $_.OwningProcess }} }}; "
        f"Get-CimInstance Win32_Process | Where-Object {{ $_.CommandLine -match 'server\\.py' }} | ForEach-Object {{ $pids += $_.ProcessId }}; "
        f"$pids | Select-Object -Unique | ForEach-Object {{ Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }}"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            timeout=6,
        )
    except Exception:
        pass


def _ensure_backend(port: int) -> None:
    if _backend_healthy(port):
        return
    if _port_open(port):
        _kill_port_occupants(port)
        time.sleep(0.6)
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(
        [sys.executable, str(BACKEND_DIR / "server.py")],
        cwd=str(BACKEND_DIR),
        creationflags=creationflags,
    )
    for _ in range(48):
        if _backend_healthy(port):
            break
        time.sleep(0.25)


def _shutdown_backend(port: int, raw_token: str) -> None:
    """Gracefully shuts down server + live mic/speaker + camera + tunnel; force-kills PID if still alive."""
    pid: int | None = None
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/version", timeout=1.2) as r:
            data = json.loads(r.read().decode("utf-8", errors="ignore"))
            if data.get("pid"):
                pid = int(data["pid"])
    except Exception:
        pass

    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/shutdown",
            data=b"{}",
            headers={
                "Content-Type": "application/json",
                "X-Jarvis-Token": raw_token,
            },
            method="POST",
        )
        urllib.request.urlopen(req, timeout=2.0).read()
    except Exception:
        pass

    for _ in range(12):
        if not _port_open(port):
            return
        time.sleep(0.1)

    if pid and pid != os.getpid():
        _kill_port_occupants(port)


def main() -> None:
    cfg = load_config()
    port = int(cfg.get("port", 8765))
    raw_token = str(cfg.get("api_token", ""))
    token = urllib.parse.quote(raw_token)
    _ensure_backend(port)

    url = f"http://127.0.0.1:{port}/?mode=desktop&v={int(time.time())}&auto={token}"
    webview.create_window(
        title="APEX",
        url=url,
        width=1380,
        height=840,
        min_size=(1060, 680),
        background_color="#030712",
        text_select=True,
    )
    storage_dir = str(BACKEND_DIR.parent / "runtime" / "webview_profile")
    try:
        webview.start(gui="edgechromium", debug=False, private_mode=False, storage_path=storage_dir)
    finally:
        _shutdown_backend(port, raw_token)
        os._exit(0)


if __name__ == "__main__":
    main()
