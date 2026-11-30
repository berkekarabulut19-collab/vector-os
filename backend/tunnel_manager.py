# language: Python 3.14, file: backend/tunnel_manager.py, target: Windows 11
from __future__ import annotations

import asyncio
import io
import os
import re
import shutil
import socket
import subprocess
import urllib.parse
from pathlib import Path
from typing import Any

import httpx
import qrcode
import qrcode.image.svg

from config import PROJECT_ROOT, load_config

CLOUDFLARED_CANDIDATES = [
    r"C:\Program Files (x86)\cloudflared\cloudflared.exe",
    r"C:\Program Files\cloudflared\cloudflared.exe",
    "cloudflared",
]

TRYCLOUDFLARE_RE = re.compile(r"(https://[a-zA-Z0-9-]+\.trycloudflare\.com)")


def get_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def find_cloudflared() -> str | None:
    for cand in CLOUDFLARED_CANDIDATES:
        if Path(cand).exists():
            return cand
        resolved = shutil.which(cand)
        if resolved:
            return resolved
    return None


def make_qr_svg(url: str) -> str:
    factory = qrcode.image.svg.SvgPathImage
    img = qrcode.make(url, image_factory=factory, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue().decode("utf-8")


def get_wake_diagnostics() -> dict[str, Any]:
    """Inspects live Windows Auto-Start, Intel NIC Wake-on-LAN status, and Fast Startup."""
    startup_lnk = (
        Path(os.environ.get("APPDATA", ""))
        / r"Microsoft\Windows\Start Menu\Programs\Startup\JARVIS_OS_AutoStart.lnk"
    )
    autostart_ok = startup_lnk.exists()

    wol_enabled = False
    nic_name = ""
    mac_addr = ""
    try:
        ps = (
            "$nic = Get-NetAdapter | Where-Object { $_.Status -eq 'Up' -and $_.InterfaceDescription -notlike '*VPN*' } | Select-Object -First 1; "
            "if ($nic) { "
            "$p = Get-NetAdapterAdvancedProperty -Name $nic.Name -RegistryKeyword '*WakeOnMagicPacket' -ErrorAction SilentlyContinue; "
            "Write-Output \"$($nic.Name)|$($nic.MacAddress)|$($p.DisplayValue)\" "
            "}"
        )
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
            capture_output=True,
            text=True,
            timeout=6,
            creationflags=creationflags,
        )
        parts = proc.stdout.strip().split("|")
        if len(parts) >= 3:
            nic_name, mac_addr = parts[0], parts[1]
            wol_enabled = parts[2].strip().lower() == "enabled"
    except Exception:
        pass

    cfg = load_config()
    return {
        "autostart_ok": autostart_ok,
        "nic_name": nic_name or "Ethernet",
        "mac_address": mac_addr or cfg.get("pc_mac_address", ""),
        "wol_enabled": wol_enabled,
        "telegram_configured": bool(cfg.get("telegram_wake_bot_token") and cfg.get("telegram_wake_chat_id")),
        "webhook_configured": bool(cfg.get("remote_wake_webhook_url")),
    }


def trigger_wol_admin_setup() -> dict[str, Any]:
    script = PROJECT_ROOT / "scripts" / "setup_wol_admin.ps1"
    if not script.exists():
        return {"ok": False, "error": "setup_wol_admin.ps1 bulunamadı."}
    try:
        subprocess.Popen(["powershell", "-ExecutionPolicy", "Bypass", "-File", str(script)])
        return {"ok": True, "message": "Yönetici onay penceresi (UAC) açıldı; onayladığınızda WoL etkinleşecek."}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


class TunnelManager:
    """
    Exposes J.A.R.V.I.S. over 4G/5G via Cloudflare Tunnel (Quick or Permanent Token),
    generates One-Scan Auto-Login Magic QRs (both 4G/5G and Local Wi-Fi),
    and pushes the live link to Telegram automatically on boot!
    """

    def __init__(self, port: int) -> None:
        self.port = port
        self.process: subprocess.Popen[str] | None = None
        self.public_url: str | None = None
        self.status: str = "stopped"
        self.error: str = ""
        self._reader_task: asyncio.Task[None] | None = None
        self._watchdog_task: asyncio.Task[None] | None = None
        self._notified_url: str | None = None
        self._beacon_published_url: str | None = None
        self._beacon_ok: bool = False
        self._manual_stop: bool = False

    async def start(self) -> dict[str, Any]:
        if self.process and self.process.poll() is None and self.public_url:
            return self.info()

        exe = find_cloudflared()
        if not exe:
            self.status = "unavailable"
            self.error = "cloudflared kurulu değil."
            return self.info()

        cfg = load_config()
        named_token = str(cfg.get("cloudflare_tunnel_token", "")).strip()
        perm_url = str(cfg.get("permanent_public_url", "")).strip().rstrip("/")

        self.stop(manual=False)
        self._manual_stop = False
        self.status = "starting"
        self.error = ""
        self.public_url = perm_url if (named_token and perm_url) else None

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        if named_token:
            cmd = [exe, "tunnel", "--no-autoupdate", "run", "--token", named_token]
        else:
            cmd = [exe, "tunnel", "--url", f"http://127.0.0.1:{self.port}", "--no-autoupdate"]

        self.process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=creationflags,
        )
        self._reader_task = asyncio.create_task(self._watch_output())

        if named_token and perm_url:
            self.status = "connected"
            asyncio.create_task(self._publish_cloud_beacon())
            asyncio.create_task(self._notify_telegram_online())
            self._ensure_watchdog()
            return self.info()

        for _ in range(48):
            if self.public_url:
                break
            if self.process.poll() is not None:
                self.status = "error"
                break
            await asyncio.sleep(0.25)

        if self.public_url:
            asyncio.create_task(self._publish_cloud_beacon())
            asyncio.create_task(self._notify_telegram_online())
        self._ensure_watchdog()
        return self.info()

    def _ensure_watchdog(self) -> None:
        if self._watchdog_task is None or self._watchdog_task.done():
            self._watchdog_task = asyncio.create_task(self._watchdog_loop())

    async def _watchdog_loop(self) -> None:
        """24/7 Self-Healing Tunnel Watchdog: auto-restarts Cloudflare tunnel if network drops and refreshes Cloud Beacon."""
        ticks = 0
        while not self._manual_stop:
            await asyncio.sleep(45.0)
            if self._manual_stop:
                break
            ticks += 1
            dead = self.process is None or self.process.poll() is not None
            if dead or not self.public_url:
                try:
                    await self.start()
                except Exception:
                    pass
            elif ticks % 12 == 0:
                # Re-publish beacon every ~9 minutes so 24h ntfy window always stays warm
                self._beacon_published_url = None
                await self._publish_cloud_beacon()

    async def _publish_cloud_beacon(self) -> None:
        """Publishes current 4G/5G tunnel URL to private ntfy.sh beacon so Android phone ALWAYS finds PC off-network!"""
        if not self.public_url or self._beacon_published_url == self.public_url:
            return
        cfg = load_config()
        topic = str(cfg.get("cloud_beacon_topic", "")).strip()
        if not topic:
            return
        import json, time

        payload = json.dumps({"url": self.public_url, "ts": int(time.time())})
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.post(
                    f"https://ntfy.sh/{topic}",
                    content=payload.encode("utf-8"),
                    headers={"Title": "JARVIS-BEACON", "Priority": "min"},
                )
                if r.status_code < 400:
                    self._beacon_published_url = self.public_url
                    self._beacon_ok = True
        except Exception:
            pass

    async def _watch_output(self) -> None:
        assert self.process is not None and self.process.stdout is not None
        loop = asyncio.get_running_loop()

        def read_line() -> str:
            if not self.process or not self.process.stdout:
                return ""
            return self.process.stdout.readline()

        while True:
            line = await loop.run_in_executor(None, read_line)
            if not line:
                if self.process and self.process.poll() is not None:
                    if not self.public_url:
                        self.status = "error"
                    break
                await asyncio.sleep(0.1)
                continue
            m = TRYCLOUDFLARE_RE.search(line)
            if m:
                self.public_url = m.group(1)
                self.status = "connected"
                asyncio.create_task(self._publish_cloud_beacon())
                asyncio.create_task(self._notify_telegram_online())

    async def _notify_telegram_online(self) -> None:
        """When PC boots remotely, automatically sends the ready-to-tap Magic Link to Telegram!"""
        if not self.public_url or self._notified_url == self.public_url:
            return
        cfg = load_config()
        bot = str(cfg.get("telegram_wake_bot_token", "")).strip()
        chat = str(cfg.get("telegram_wake_chat_id", "")).strip()
        if not bot or not chat:
            return
        self._notified_url = self.public_url
        magic = self._build_magic_url(self.public_url)
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                await client.post(
                    f"https://api.telegram.org/bot{bot}/sendMessage",
                    json={
                        "chat_id": chat,
                        "text": f"J.A.R.V.I.S. Çevrimiçi! Tek dokunuşla PC ekranı ve sesli AI'ya bağlan:\n{magic}",
                    },
                )
        except Exception:
            pass

    def _build_magic_url(self, base: str) -> str:
        cfg = load_config()
        tok = urllib.parse.quote(str(cfg.get("api_token", "")))
        return f"{base}/?mode=mobile&auto={tok}"

    def stop(self, manual: bool = True) -> None:
        if manual:
            self._manual_stop = True
            if self._watchdog_task and not self._watchdog_task.done():
                self._watchdog_task.cancel()
        if self._reader_task and not self._reader_task.done():
            self._reader_task.cancel()
        if self.process and self.process.poll() is None:
            try:
                self.process.terminate()
                self.process.wait(timeout=3)
            except Exception:
                try:
                    self.process.kill()
                except Exception:
                    pass
        self.process = None
        self.public_url = None
        self.status = "stopped"

    def info(self) -> dict[str, Any]:
        lan_ip = get_lan_ip()
        local_base = f"http://{lan_ip}:{self.port}"
        local_magic = self._build_magic_url(local_base)
        public_magic = self._build_magic_url(self.public_url) if self.public_url else None
        primary_url = public_magic or local_magic
        cfg = load_config()
        return {
            "status": self.status,
            "public_url": self.public_url,
            "local_url": local_base,
            "mobile_url": primary_url,
            "local_mobile_url": local_magic,
            "cloud_beacon_topic": cfg.get("cloud_beacon_topic", ""),
            "cloud_beacon_ok": self._beacon_ok,
            "apk_url": f"{self.public_url or local_base}/api/download/jarvis.apk",
            "apk_local_url": f"{local_base}/api/download/jarvis.apk",
            "apk_qr_svg": make_qr_svg(f"{local_base}/api/download/jarvis.apk"),
            "qr_svg": make_qr_svg(primary_url),
            "local_qr_svg": make_qr_svg(local_magic),
            "error": self.error,
        }
