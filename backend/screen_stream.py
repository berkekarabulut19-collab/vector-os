# language: Python 3.14, file: backend/screen_stream.py, target: Windows 11
from __future__ import annotations

import ctypes
import io
from typing import Any

import mss
from PIL import Image, ImageDraw, ImageGrab


def get_current_desktop_name() -> str:
    """Returns the Win32 desktop name for the current thread (e.g. 'Default' on real interactive desktop)."""
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        hdesk = user32.GetThreadDesktop(kernel32.GetCurrentThreadId())
        buf = ctypes.create_unicode_buffer(256)
        needed = ctypes.c_uint(0)
        if user32.GetUserObjectInformationW(hdesk, 2, buf, 512, ctypes.byref(needed)):
            return buf.value or "Unknown"
    except Exception:
        pass
    return "Unknown"


def _fallback_placeholder(reason: str = "EKRAN KİLİTLİ / İZOLE MASAÜSTÜ") -> tuple[bytes, int, int]:
    w, h = 960, 540
    img = Image.new("RGB", (w, h), (3, 7, 18))
    draw = ImageDraw.Draw(img)
    draw.rectangle([24, 24, w - 24, h - 24], outline=(0, 229, 255), width=2)
    draw.text((w // 2 - 190, h // 2 - 20), "J.A.R.V.I.S. LIVE SCREEN", fill=(0, 229, 255))
    draw.text((w // 2 - 230, h // 2 + 12), reason[:64], fill=(148, 163, 184))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=60)
    return buf.getvalue(), w, h


def _grab_win32_bitblt() -> Image.Image | None:
    """Fallback pure Win32 GDI BitBlt (SRCCOPY without CAPTUREBLT) for compatibility."""
    try:
        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass
        w = int(user32.GetSystemMetrics(0))
        h = int(user32.GetSystemMetrics(1))
        if w <= 0 or h <= 0:
            return None
        hdc = user32.GetDC(0)
        memdc = gdi32.CreateCompatibleDC(hdc)
        hbmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
        old = gdi32.SelectObject(memdc, hbmp)
        ok = gdi32.BitBlt(memdc, 0, 0, w, h, hdc, 0, 0, 0x00CC0020)
        img = None
        if ok:
            class BITMAPINFOHEADER(ctypes.Structure):
                _fields_ = [
                    ("biSize", ctypes.c_uint32),
                    ("biWidth", ctypes.c_int32),
                    ("biHeight", ctypes.c_int32),
                    ("biPlanes", ctypes.c_uint16),
                    ("biBitCount", ctypes.c_uint16),
                    ("biCompression", ctypes.c_uint32),
                    ("biSizeImage", ctypes.c_uint32),
                    ("biXPelsPerMeter", ctypes.c_int32),
                    ("biYPelsPerMeter", ctypes.c_int32),
                    ("biClrUsed", ctypes.c_uint32),
                    ("biClrImportant", ctypes.c_uint32),
                ]

            bmi = BITMAPINFOHEADER()
            bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            bmi.biWidth = w
            bmi.biHeight = -h
            bmi.biPlanes = 1
            bmi.biBitCount = 32
            bmi.biCompression = 0
            buf = ctypes.create_string_buffer(w * h * 4)
            lines = gdi32.GetDIBits(memdc, hbmp, 0, h, buf, ctypes.byref(bmi), 0)
            if lines:
                img = Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1).copy()
        gdi32.SelectObject(memdc, old)
        gdi32.DeleteObject(hbmp)
        gdi32.DeleteDC(memdc)
        user32.ReleaseDC(0, hdc)
        return img
    except Exception:
        return None


def capture_jpeg_frame_info(
    scale: float = 0.65, quality: int = 55, monitor_idx: int = 1
) -> tuple[bytes, int, int, bool]:
    """Captures active monitor and returns (jpeg_bytes, width, height, is_real)."""
    scale = max(0.25, min(1.0, float(scale)))
    quality = max(20, min(90, int(quality)))
    img: Image.Image | None = None

    try:
        with mss.mss() as sct:
            idx = monitor_idx if monitor_idx < len(sct.monitors) else 0
            mon = sct.monitors[idx]
            raw = sct.grab(mon)
            img = Image.frombytes("RGB", raw.size, raw.rgb)
    except Exception:
        img = None

    if img is None:
        try:
            img = ImageGrab.grab().convert("RGB")
        except Exception:
            img = None

    if img is None:
        img = _grab_win32_bitblt()

    if img is None:
        desk = get_current_desktop_name()
        reason = (
            f"IZOLE OTURUM ({desk[:24]}) — MASAUSTU KISAYOLUNDAN AC"
            if desk.lower() != "default"
            else "EKRAN KILITLI VEYA UAC AKTIF — BEKLENIYOR"
        )
        jpg, w, h = _fallback_placeholder(reason)
        return jpg, w, h, False

    if scale < 0.99:
        new_w = max(320, int(img.width * scale))
        new_h = max(180, int(img.height * scale))
        img = img.resize((new_w, new_h), Image.Resampling.BILINEAR)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=False)
    return buf.getvalue(), img.width, img.height, True


def capture_jpeg_frame(scale: float = 0.65, quality: int = 55, monitor_idx: int = 1) -> tuple[bytes, int, int]:
    """Captures the active monitor and returns (jpeg_bytes, width, height) with resilient fallbacks."""
    jpg, w, h, _is_real = capture_jpeg_frame_info(scale=scale, quality=quality, monitor_idx=monitor_idx)
    return jpg, w, h


def list_monitors() -> list[dict[str, Any]]:
    with mss.mss() as sct:
        result = []
        for idx, mon in enumerate(sct.monitors):
            if idx == 0:
                continue
            result.append(
                {
                    "index": idx,
                    "width": mon["width"],
                    "height": mon["height"],
                    "left": mon["left"],
                    "top": mon["top"],
                }
            )
        return result
