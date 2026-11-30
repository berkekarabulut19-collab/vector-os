# language: Python 3.14, file: backend/win32_control.py, target: Windows 11
from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

# Make process DPI aware so screen coordinates match mss captures 1:1
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_ABSOLUTE = 0x8000

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

SW_RESTORE = 9
SW_MINIMIZE = 6
SW_MAXIMIZE = 3

VK_MAP: dict[str, int] = {
    "backspace": 0x08,
    "tab": 0x09,
    "enter": 0x0D,
    "return": 0x0D,
    "shift": 0x10,
    "ctrl": 0x11,
    "control": 0x11,
    "alt": 0x12,
    "pause": 0x13,
    "capslock": 0x14,
    "esc": 0x1B,
    "escape": 0x1B,
    "space": 0x20,
    "pageup": 0x21,
    "pagedown": 0x22,
    "end": 0x23,
    "home": 0x24,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "printscreen": 0x2C,
    "insert": 0x2D,
    "delete": 0x2E,
    "del": 0x2E,
    "win": 0x5B,
    "lwin": 0x5B,
    "rwin": 0x5C,
    "f1": 0x70,
    "f2": 0x71,
    "f3": 0x72,
    "f4": 0x73,
    "f5": 0x74,
    "f6": 0x75,
    "f7": 0x76,
    "f8": 0x77,
    "f9": 0x78,
    "f10": 0x79,
    "f11": 0x7A,
    "f12": 0x7B,
    "volume_mute": 0xAD,
    "volume_down": 0xAE,
    "volume_up": 0xAF,
    "media_next": 0xB0,
    "media_prev": 0xB1,
    "media_stop": 0xB2,
    "media_play_pause": 0xB3,
}


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", INPUT_UNION),
    ]


def _send_inputs(items: list[INPUT]) -> None:
    arr = (INPUT * len(items))(*items)
    user32.SendInput(len(items), arr, ctypes.sizeof(INPUT))


def get_screen_size() -> tuple[int, int]:
    return int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1))


def move_mouse_norm(nx: float, ny: float) -> tuple[int, int]:
    w, h = get_screen_size()
    nx = max(0.0, min(1.0, float(nx)))
    ny = max(0.0, min(1.0, float(ny)))
    px = int(nx * (w - 1))
    py = int(ny * (h - 1))
    user32.SetCursorPos(px, py)
    return px, py


def mouse_click_norm(nx: float, ny: float, button: str = "left", double: bool = False) -> dict[str, Any]:
    px, py = move_mouse_norm(nx, ny)
    if button == "right":
        down_f, up_f = MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP
    elif button == "middle":
        down_f, up_f = MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP
    else:
        down_f, up_f = MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP

    clicks = 2 if double else 1
    for _ in range(clicks):
        down = INPUT(type=INPUT_MOUSE, union=INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, down_f, 0, 0)))
        up = INPUT(type=INPUT_MOUSE, union=INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, up_f, 0, 0)))
        _send_inputs([down, up])
        if double:
            time.sleep(0.05)
    return {"x": px, "y": py, "button": button, "double": double}


def mouse_scroll(delta: int) -> None:
    # delta > 0 scrolls up, delta < 0 scrolls down
    evt = INPUT(
        type=INPUT_MOUSE,
        union=INPUT_UNION(mi=MOUSEINPUT(0, 0, ctypes.c_uint32(delta * 120).value, MOUSEEVENTF_WHEEL, 0, 0)),
    )
    _send_inputs([evt])


def _resolve_vk(key: str) -> int | None:
    k = key.strip().lower()
    if k in VK_MAP:
        return VK_MAP[k]
    if len(k) == 1:
        ch = k.upper()
        if "A" <= ch <= "Z" or "0" <= ch <= "9":
            return ord(ch)
    return None


def press_key(key: str) -> bool:
    vk = _resolve_vk(key)
    if vk is None:
        return False
    down = INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(vk, 0, 0, 0, 0)))
    up = INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(vk, 0, KEYEVENTF_KEYUP, 0, 0)))
    _send_inputs([down, up])
    return True


def press_hotkey(keys: list[str]) -> bool:
    vks = [_resolve_vk(k) for k in keys]
    if not vks or any(v is None for v in vks):
        return False
    downs = [
        INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(vk, 0, 0, 0, 0)))
        for vk in vks
        if vk is not None
    ]
    ups = [
        INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(vk, 0, KEYEVENTF_KEYUP, 0, 0)))
        for vk in reversed(vks)
        if vk is not None
    ]
    _send_inputs(downs + ups)
    return True


def type_unicode_text(text: str, press_enter: bool = False) -> None:
    inputs: list[INPUT] = []
    for ch in text:
        if ch == "\n":
            inputs.append(INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(0x0D, 0, 0, 0, 0))))
            inputs.append(INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(0x0D, 0, KEYEVENTF_KEYUP, 0, 0))))
            continue
        code = ord(ch)
        inputs.append(INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(0, code, KEYEVENTF_UNICODE, 0, 0))))
        inputs.append(
            INPUT(
                type=INPUT_KEYBOARD,
                union=INPUT_UNION(ki=KEYBDINPUT(0, code, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, 0)),
            )
        )
    if press_enter:
        inputs.append(INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(0x0D, 0, 0, 0, 0))))
        inputs.append(INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(0x0D, 0, KEYEVENTF_KEYUP, 0, 0))))
    if inputs:
        _send_inputs(inputs)


def set_system_volume_steps(percent: int) -> dict[str, Any]:
    """Deterministic zero-dependency volume setter via Win32 VK_VOLUME keys."""
    pct = max(0, min(100, int(percent)))
    # Reset to 0 (50 down steps = 100% drop), then step up to target
    downs: list[INPUT] = []
    for _ in range(50):
        downs.append(INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(0xAE, 0, 0, 0, 0))))
        downs.append(INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(0xAE, 0, KEYEVENTF_KEYUP, 0, 0))))
    _send_inputs(downs)
    time.sleep(0.03)
    steps_up = round(pct / 2)
    if steps_up > 0:
        ups: list[INPUT] = []
        for _ in range(steps_up):
            ups.append(INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(0xAF, 0, 0, 0, 0))))
            ups.append(INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(0xAF, 0, KEYEVENTF_KEYUP, 0, 0))))
        _send_inputs(ups)
    return {"volume_percent": pct}


def media_action(action: str) -> bool:
    mapping = {
        "play_pause": "media_play_pause",
        "play": "media_play_pause",
        "pause": "media_play_pause",
        "next": "media_next",
        "prev": "media_prev",
        "previous": "media_prev",
        "stop": "media_stop",
        "mute": "volume_mute",
        "vol_up": "volume_up",
        "vol_down": "volume_down",
    }
    key = mapping.get(action.lower())
    if not key:
        return False
    return press_key(key)


def get_active_window_title() -> str:
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return ""
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def list_open_windows() -> list[dict[str, Any]]:
    windows: list[dict[str, Any]] = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def callback(hwnd: int, _lparam: int) -> bool:
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value.strip()
                if title and title != "Program Manager":
                    pid = wintypes.DWORD()
                    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                    windows.append({"hwnd": int(hwnd), "title": title, "pid": int(pid.value)})
        return True

    user32.EnumWindows(WNDENUMPROC(callback), 0)
    return windows


def focus_window_by_title(query: str) -> dict[str, Any]:
    q = query.lower().strip()
    for w in list_open_windows():
        if q in w["title"].lower():
            hwnd = w["hwnd"]
            user32.ShowWindow(hwnd, SW_RESTORE)
            # Alt trick avoids Windows foreground focus lock
            press_key("alt")
            user32.SetForegroundWindow(hwnd)
            return {"ok": True, "window": w}
    return {"ok": False, "error": f"'{query}' penceresi bulunamadı."}


def lock_workstation() -> None:
    user32.LockWorkStation()


# Common Windows application aliases -> executable / URI / path candidates
APP_ALIASES: dict[str, list[str]] = {
    "chrome": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        "chrome",
    ],
    "google chrome": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "chrome",
    ],
    "edge": [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "msedge",
    ],
    "opera": [
        str(Path.home() / r"AppData\Local\Programs\Opera GX\launcher.exe"),
        str(Path.home() / r"AppData\Local\Programs\Opera\launcher.exe"),
        "opera",
    ],
    "brave": [
        r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
        "brave",
    ],
    "discord": [
        str(Path.home() / r"AppData\Local\Discord\Update.exe"),
        "discord:",
    ],
    "spotify": ["spotify:", "spotify"],
    "steam": [r"C:\Program Files (x86)\Steam\steam.exe", "steam://open/main"],
    "vscode": [
        str(Path.home() / r"AppData\Local\Programs\Microsoft VS Code\Code.exe"),
        "code",
    ],
    "vs code": [
        str(Path.home() / r"AppData\Local\Programs\Microsoft VS Code\Code.exe"),
        "code",
    ],
    "notepad": ["notepad.exe"],
    "not defteri": ["notepad.exe"],
    "hesap makinesi": ["calc.exe"],
    "calculator": ["calc.exe"],
    "cmd": ["cmd.exe"],
    "terminal": ["wt.exe", "powershell.exe"],
    "powershell": ["powershell.exe"],
    "dosya gezgini": ["explorer.exe"],
    "explorer": ["explorer.exe"],
    "ayarlar": ["ms-settings:"],
    "settings": ["ms-settings:"],
    "görev yöneticisi": ["taskmgr.exe"],
    "task manager": ["taskmgr.exe"],
    "paint": ["mspaint.exe"],
    "whatsapp": ["whatsapp:"],
    "youtube": ["https://www.youtube.com"],
    "netflix": ["https://www.netflix.com"],
    "whatsapp web": ["https://web.whatsapp.com"],
    "github": ["https://github.com"],
    "valorant": [r"C:\Riot Games\Riot Client\RiotClientServices.exe"],
    "epic games": [r"C:\Program Files (x86)\Epic Games\Launcher\Portal\Binaries\Win32\EpicGamesLauncher.exe"],
    "obs": [r"C:\Program Files\obs-studio\bin\64bit\obs64.exe"],
    "blender": [r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe", "blender"],
}


def launch_application(name: str) -> dict[str, Any]:
    raw = name.strip()
    key = raw.lower()

    # Check direct URL
    if key.startswith(("http://", "https://")):
        os.startfile(raw)
        return {"ok": True, "launched": raw, "method": "url"}

    candidates = APP_ALIASES.get(key, [raw])
    for cand in candidates:
        if cand.endswith(":") or cand.startswith(("http://", "https://", "steam://", "ms-")):
            try:
                os.startfile(cand)
                return {"ok": True, "launched": cand, "method": "uri"}
            except Exception:
                continue

        if Path(cand).exists():
            # Special case for Discord Update.exe
            if cand.lower().endswith(r"discord\update.exe"):
                subprocess.Popen([cand, "--processStart", "Discord.exe"], close_fds=True)
            else:
                subprocess.Popen([cand], close_fds=True)
            return {"ok": True, "launched": cand, "method": "path"}

        resolved = shutil.which(cand)
        if resolved:
            subprocess.Popen([resolved], close_fds=True)
            return {"ok": True, "launched": resolved, "method": "which"}

    # Fallback: search Windows Start Menu .lnk shortcuts
    start_dirs = [
        Path(os.environ.get("ProgramData", r"C:\ProgramData")) / r"Microsoft\Windows\Start Menu\Programs",
        Path.home() / r"AppData\Roaming\Microsoft\Windows\Start Menu\Programs",
        Path.home() / "Desktop",
    ]
    for sdir in start_dirs:
        if not sdir.exists():
            continue
        for lnk in sdir.rglob("*.lnk"):
            if key in lnk.stem.lower():
                os.startfile(str(lnk))
                return {"ok": True, "launched": str(lnk), "method": "shortcut"}

    # Last resort: Windows ShellExecute / start
    try:
        os.startfile(raw)
        return {"ok": True, "launched": raw, "method": "shell"}
    except Exception as exc:
        return {"ok": False, "error": f"'{raw}' uygulaması bulunamadı: {exc}"}
