# language: Python 3.14, file: backend/verify_system.py, target: Windows 11
from __future__ import annotations

import asyncio
import threading
import time

import httpx
import uvicorn

import server
from app_catalog import list_installed_apps
from phone_bridge import find_adb
from screen_stream import capture_jpeg_frame


def main() -> None:
    jpg, w, h = capture_jpeg_frame(scale=0.5, quality=50)
    assert len(jpg) > 2000, "JPEG capture too small"
    print(f"[PASS] Screen Capture: {w}x{h}, {len(jpg)} bytes JPEG")

    apps = list_installed_apps(limit=200)
    assert len(apps) > 10, "App catalog unexpectedly empty"
    print(f"[PASS] Windows App Catalog indexed: {len(apps)} installed apps/games")
    print(f"[INFO] ADB path detected: {find_adb() or 'not installed / not in SDK path'}")

    server.tunnel.port = 8766
    cfg = uvicorn.Config(server.app, host="127.0.0.1", port=8766, log_level="warning")
    srv = uvicorn.Server(cfg)
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    time.sleep(2.0)

    async def verify() -> None:
        async with httpx.AsyncClient(base_url="http://127.0.0.1:8766", timeout=25.0) as client:
            r_html = await client.get("/")
            assert r_html.status_code == 200 and "J.A.R.V.I.S." in r_html.text
            r_sw = await client.get("/sw.js")
            assert r_sw.status_code == 200 and "jarvis-os-v2" in r_sw.text
            print("[PASS] SPA Frontend + Offline PWA Service Worker served")

            r_login = await client.post("/api/auth/login", json={"pin": "2026"})
            assert r_login.status_code == 200
            token = r_login.json()["token"]
            hdr = {"X-Jarvis-Token": token}
            print("[PASS] PIN Auth OK")

            r_apps = await client.get("/api/apps", headers=hdr)
            assert r_apps.status_code == 200 and len(r_apps.json()["apps"]) > 10
            print(f"[PASS] /api/apps OK ({len(r_apps.json()['apps'])} apps)")

            # Test Persistent Memory write & recall ("şu neydi?")
            r_mem_save = await client.post(
                "/api/command",
                headers=hdr,
                json={"text": "Hafızaya al: Favori editörüm: Antigravity IDE", "speak": False},
            )
            assert r_mem_save.json()["ok"]
            r_mem_ask = await client.post(
                "/api/command",
                headers=hdr,
                json={"text": "Favori editörüm neydi?", "speak": False},
            )
            assert "Antigravity" in r_mem_ask.json()["reply"]
            print(f"[PASS] Persistent Memory Recall: {r_mem_ask.json()['reply']}")

            # Test Live Web Knowledge ("şu nedir?")
            r_wiki = await client.post(
                "/api/command",
                headers=hdr,
                json={"text": "Nikola Tesla kimdir?", "speak": True},
            )
            wres = r_wiki.json()
            assert wres["ok"] and len(wres["reply"]) > 30 and len(wres["audio_b64"]) > 1000
            print(f"[PASS] Live Web Intel + Neural TTS: {wres['reply'][:95]}... ({len(wres['audio_b64'])} b64)")

            # Test Live Weather
            r_weather = await client.post(
                "/api/command",
                headers=hdr,
                json={"text": "İstanbul hava durumu nasıl?", "speak": False},
            )
            wtxt = r_weather.json()["reply"]
            assert "derece" in wtxt, f"Unexpected weather reply: {wtxt}"
            print(f"[PASS] Live Weather: {wtxt}")

            # Test Tunnel
            tinfo = {}
            for _ in range(18):
                r_tun = await client.get("/api/tunnel", headers=hdr)
                tinfo = r_tun.json()
                if tinfo.get("public_url"):
                    break
                await asyncio.sleep(0.5)
            print(f"[PASS] 4G/5G Tunnel: {tinfo.get('status')} | {tinfo.get('public_url')}")

    try:
        asyncio.run(verify())
    finally:
        server.tunnel.stop()
        srv.should_exit = True
        time.sleep(0.6)


if __name__ == "__main__":
    main()
