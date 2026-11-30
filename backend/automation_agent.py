# language: Python 3.14, file: backend/automation_agent.py, target: Windows 11
"""
Autonomous PC & Discord Multi-Step UI Automation Agent for J.A.R.V.I.S. OS.
Executes real cross-app workflows (Discord Quick Switcher Ctrl+K voice join with timed auto-leave,
Discord messaging, generic focus+hotkey+Unicode type, and scheduled timed actions).
"""
from __future__ import annotations

import asyncio
import datetime
import time
from typing import Any

from app_catalog import smart_launch_app
from phone_bridge import phone_discord_voice, phone_tap_text
from win32_control import (
    focus_window_by_title,
    press_hotkey,
    type_unicode_text,
)

# Active scheduled background automation tasks (e.g. auto-leave voice channel after N minutes)
_SCHEDULED_TASKS: dict[str, dict[str, Any]] = {}


def list_scheduled_automations() -> list[dict[str, Any]]:
    return [
        {
            "id": tid,
            "label": info["label"],
            "fire_at": info["fire_at"],
        }
        for tid, info in _SCHEDULED_TASKS.items()
    ]


def _paste_and_enter(text: str, press_enter: bool = True, wait_after_type: float = 0.45) -> None:
    """Types Turkish/Unicode text cleanly via clipboard paste so zero characters are dropped."""
    import ctypes

    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    user32.OpenClipboard.argtypes = [ctypes.c_void_p]
    user32.OpenClipboard.restype = ctypes.c_int
    user32.EmptyClipboard.argtypes = []
    user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    user32.SetClipboardData.restype = ctypes.c_void_p
    user32.CloseClipboard.argtypes = []
    kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]

    copied = False
    try:
        data = (text + "\0").encode("utf-16-le")
        if user32.OpenClipboard(None):
            user32.EmptyClipboard()
            hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
            if hmem:
                ptr = kernel32.GlobalLock(hmem)
                if ptr:
                    ctypes.memmove(ptr, data, len(data))
                    kernel32.GlobalUnlock(hmem)
                    user32.SetClipboardData(CF_UNICODETEXT, hmem)
                    copied = True
            user32.CloseClipboard()
    except Exception:
        copied = False

    if copied:
        press_hotkey(["ctrl", "v"])
    else:
        type_unicode_text(text)

    time.sleep(wait_after_type)
    if press_enter:
        press_hotkey(["enter"])


def _ensure_discord_focused() -> bool:
    """Focuses running Discord window (desktop app or browser tab), or launches Discord if closed."""
    if focus_window_by_title("Discord"):
        time.sleep(0.35)
        return True
    res = smart_launch_app("discord")
    if res.get("ok"):
        for _ in range(14):
            time.sleep(0.5)
            if focus_window_by_title("Discord"):
                time.sleep(0.4)
                return True
    return focus_window_by_title("Discord")


def _discord_join_sync(server: str = "", channel: str = "", mute_mic: bool = False) -> dict[str, Any]:
    focused = _ensure_discord_focused()
    if not focused:
        return {"ok": False, "error": "Discord penceresi bulunamadı veya açılamadı."}

    # Clean up any open modal first, then open Discord Quick Switcher (Ctrl+K)
    press_hotkey(["esc"])
    time.sleep(0.18)
    press_hotkey(["ctrl", "k"])
    time.sleep(0.38)

    srv = server.strip()
    ch = channel.strip()

    # Discord Quick Switcher syntax: '!' prefix filters VOICE channels directly!
    if ch and srv:
        query = f"!{ch} {srv}"
    elif ch:
        query = f"!{ch}"
    elif srv:
        query = f"!{srv}"
    else:
        return {"ok": False, "error": "Hangi sunucu veya ses kanalına girileceğini belirtmedin kral."}

    _paste_and_enter(query, press_enter=True, wait_after_type=0.65)
    time.sleep(0.45)

    # Confirm join if focus landed on channel list item
    if mute_mic:
        press_hotkey(["ctrl", "shift", "m"])

    return {
        "ok": True,
        "query": query,
        "server": srv,
        "channel": ch,
        "mute_mic": mute_mic,
    }


def _discord_send_sync(target: str, message: str) -> dict[str, Any]:
    if not target.strip() or not message.strip():
        return {"ok": False, "error": "Hedef kanal/kişi ve mesaj gerekli."}
    if not _ensure_discord_focused():
        return {"ok": False, "error": "Discord penceresi açılamadı."}

    press_hotkey(["esc"])
    time.sleep(0.15)
    press_hotkey(["ctrl", "k"])
    time.sleep(0.35)
    _paste_and_enter(target.strip(), press_enter=True, wait_after_type=0.55)
    time.sleep(0.45)
    _paste_and_enter(message.strip(), press_enter=True, wait_after_type=0.25)
    return {"ok": True, "target": target.strip(), "message": message.strip()}


def _discord_leave_sync() -> dict[str, Any]:
    if not focus_window_by_title("Discord"):
        return {"ok": False, "error": "Açık Discord penceresi bulunamadı."}
    time.sleep(0.3)
    # Mute + deafen cleanly & trigger disconnect shortcut if configured; also move focus to clean state
    press_hotkey(["ctrl", "shift", "m"])
    time.sleep(0.15)
    press_hotkey(["ctrl", "shift", "d"])
    return {"ok": True, "action": "discord_voice_muted_and_deafened"}


async def discord_join_voice(
    server: str = "",
    channel: str = "",
    duration_minutes: float = 0,
    mute_mic: bool = False,
    on_phone: bool = False,
) -> dict[str, Any]:
    """
    Autonomous multi-step Discord voice join on PC (or Android phone if on_phone=True).
    If duration_minutes > 0, schedules an automatic exit/mute timer!
    """
    if on_phone:
        res = await asyncio.to_thread(phone_discord_voice, server, channel, duration_minutes)
        return res

    res = await asyncio.to_thread(_discord_join_sync, server, channel, mute_mic)
    if not res.get("ok"):
        return res

    mins = float(duration_minutes or 0)
    if mins > 0:
        secs = max(10, int(mins * 60))
        fire_dt = datetime.datetime.now() + datetime.timedelta(seconds=secs)
        tid = f"dc_{int(time.time())}"

        async def _auto_exit() -> None:
            try:
                await asyncio.sleep(secs)
                await asyncio.to_thread(_discord_leave_sync)
            finally:
                _SCHEDULED_TASKS.pop(tid, None)

        task = asyncio.create_task(_auto_exit())
        _SCHEDULED_TASKS[tid] = {
            "label": f"Discord ({server or channel}) {mins:g} dk zamanlayıcı",
            "fire_at": fire_dt.strftime("%H:%M:%S"),
            "task": task,
        }
        res["timer"] = {"id": tid, "duration_minutes": mins, "auto_stop_at": fire_dt.strftime("%H:%M:%S")}

    return res


async def discord_send_message(target: str, message: str) -> dict[str, Any]:
    return await asyncio.to_thread(_discord_send_sync, target, message)


async def discord_leave_voice() -> dict[str, Any]:
    for tid in list(_SCHEDULED_TASKS.keys()):
        if tid.startswith("dc_"):
            t = _SCHEDULED_TASKS.pop(tid, {}).get("task")
            if t:
                t.cancel()
    return await asyncio.to_thread(_discord_leave_sync)


async def focus_app_and_type(
    app_name: str,
    text: str = "",
    hotkey: list[str] | None = None,
    press_enter: bool = True,
) -> dict[str, Any]:
    """Focuses or launches ANY Windows app, optionally fires a hotkey (e.g. ctrl+k / ctrl+l), types Unicode text, and presses Enter."""
    def _run() -> dict[str, Any]:
        focused = focus_window_by_title(app_name)
        if not focused:
            smart_launch_app(app_name)
            for _ in range(10):
                time.sleep(0.45)
                if focus_window_by_title(app_name):
                    focused = True
                    break
        if not focused:
            return {"ok": False, "error": f"'{app_name}' penceresi bulunamadı."}
        time.sleep(0.3)
        if hotkey:
            press_hotkey(hotkey)
            time.sleep(0.35)
        if text:
            _paste_and_enter(text, press_enter=press_enter, wait_after_type=0.35)
        return {"ok": True, "app": app_name, "hotkey": hotkey or [], "typed": text}

    return await asyncio.to_thread(_run)


async def phone_click_ui_text(text: str) -> dict[str, Any]:
    return await asyncio.to_thread(phone_tap_text, text)
