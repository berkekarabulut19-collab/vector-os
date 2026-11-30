# language: Python 3.10+, file: remote_wake/wol_bridge_bot.py, target: Android Termux / Raspberry Pi / Home PC
"""
Evde açık duran eski bir Android telefon (Termux) veya Raspberry Pi üzerinde çalışır.
CGNAT / port açma olmadan dışarıdan 4G/5G üzerinden Telegram mesajı (/pcac) ile
evdeki PC'ye Wake-on-LAN (Magic Packet) gönderir!

Kurulum (Termux / Linux):
  pip install httpx
  python wol_bridge_bot.py
"""
from __future__ import annotations

import os
import socket
import time
import httpx

BOT_TOKEN = os.environ.get("JARVIS_TG_BOT_TOKEN", "TELEGRAM_BOT_TOKENINI_BURAYA_YAZ")
ALLOWED_CHAT_ID = os.environ.get("JARVIS_TG_CHAT_ID", "TELEGRAM_CHAT_ID_BURAYA_YAZ")
PC_MAC = os.environ.get("JARVIS_PC_MAC", "F4-B5-20-49-F7-40")
BROADCAST_IP = os.environ.get("JARVIS_WOL_BROADCAST", "255.255.255.255")


def send_wol(mac: str, broadcast: str = "255.255.255.255", port: int = 9) -> None:
    cleaned = mac.replace("-", "").replace(":", "").strip()
    magic = b"\xff" * 6 + bytes.fromhex(cleaned) * 16
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for _ in range(3):
            s.sendto(magic, (broadcast, port))
            time.sleep(0.15)


def reply(client: httpx.Client, chat_id: str, text: str) -> None:
    client.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        json={"chat_id": chat_id, "text": text},
    )


def main() -> None:
    print(f"[J.A.R.V.I.S. WoL Bridge] Aktif | Hedef MAC: {PC_MAC}")
    offset = 0
    with httpx.Client(timeout=35.0) as client:
        while True:
            try:
                r = client.get(
                    f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates",
                    params={"timeout": 25, "offset": offset + 1},
                )
                data = r.json()
                if not data.get("ok"):
                    time.sleep(3)
                    continue

                for upd in data.get("result", []):
                    offset = max(offset, int(upd["update_id"]))
                    msg = upd.get("message") or {}
                    chat_id = str(msg.get("chat", {}).get("id", ""))
                    text = (msg.get("text") or "").strip().lower()
                    if ALLOWED_CHAT_ID != "TELEGRAM_CHAT_ID_BURAYA_YAZ" and chat_id != str(ALLOWED_CHAT_ID):
                        continue

                    if text in ("/pcac", "/wake", "pc aç", "jarvis aç"):
                        send_wol(PC_MAC, BROADCAST_IP)
                        reply(
                            client,
                            chat_id,
                            f"Magic Packet gönderildi ({PC_MAC}). PC açıldığında J.A.R.V.I.S. otomatik çevrimiçi olacak.",
                        )
                    elif text in ("/durum", "/ping"):
                        reply(client, chat_id, f"WoL Köprüsü çevrimiçi. Hedef MAC: {PC_MAC}")
            except Exception as exc:
                print(f"[Uyarı] {exc}")
                time.sleep(4)


if __name__ == "__main__":
    main()
