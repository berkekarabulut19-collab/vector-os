# language: Python 3.14, file: backend/camera_stream.py, target: Windows 11
"""
Stark AR Camera & Vision Engine (OpenCV + 227KB YuNet 5-Landmark Face Detector):
- Real-time HD Sharpening & Dynamic Contrast (CLAHE + Unsharp Mask) + Night Vision
- Live Face-Tracked AR Masks: Iron Man Mark-VII, Ultron Prime, Stark Helmet HUD
- Live Air Draw (finger-tip hand tracking excluding face region -> glowing neon canvas + save/clear)
- Smooth mirrored MJPEG stream for HUD + JPEG frames fed directly into Gemini 3.8 Live!
"""
from __future__ import annotations

import asyncio
import datetime
import math
import threading
import time
from pathlib import Path
from typing import Any, AsyncGenerator

import cv2
import numpy as np

YUNET_PATH = Path(__file__).resolve().parent / "models" / "face_detection_yunet_2023mar.onnx"

DRAW_COLORS: dict[str, tuple[int, int, int]] = {
    "cyan": (255, 240, 0),    # BGR
    "red": (60, 36, 255),
    "gold": (30, 200, 255),
    "green": (120, 255, 40),
    "white": (255, 255, 255),
}


class CameraManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running = False
        self._thread: threading.Thread | None = None
        self._latest_jpg: bytes = b""
        self._error: str = ""

        # Live AR & Enhancement state
        self._enhance: bool = False
        self._night_vision: bool = False
        self._hd_mode: bool = False
        self._mask_mode: str = "off"  # off | ironman | ultron | hud
        self._air_draw: bool = False
        self._draw_color: str = "cyan"
        self._canvas: np.ndarray | None = None
        self._last_pt: tuple[int, int] | None = None
        self._smooth_face: np.ndarray | None = None
        self._detector: Any = None
        self._detector_size: tuple[int, int] = (0, 0)
        self._want_resize: bool = False

    def is_running(self) -> bool:
        return self._running

    def get_state(self) -> dict[str, Any]:
        return {
            "ok": True,
            "running": self._running,
            "enhance": self._enhance,
            "night_vision": self._night_vision,
            "hd": self._hd_mode,
            "mask": self._mask_mode,
            "air_draw": self._air_draw,
            "draw_color": self._draw_color,
        }

    def set_effect(self, action: str, value: str = "") -> dict[str, Any]:
        act = action.lower().strip()
        if not self._running and act not in ("off", "stop"):
            self.start()

        if act in ("enhance_on", "sharpen", "netleştir", "hd"):
            self._enhance = True
            if act == "hd":
                self._hd_mode = True
                self._want_resize = True
        elif act in ("enhance_off",):
            self._enhance = False
        elif act in ("night_vision_on", "night_vision"):
            self._night_vision = not self._night_vision if act == "night_vision" else True
        elif act == "night_vision_off":
            self._night_vision = False
        elif act in ("mask_ironman", "ironman"):
            self._mask_mode = "ironman"
        elif act in ("mask_ultron", "ultron"):
            self._mask_mode = "ultron"
        elif act in ("mask_hud", "hud"):
            self._mask_mode = "hud"
        elif act in ("mask_off", "no_mask"):
            self._mask_mode = "off"
        elif act in ("air_draw_on", "draw_on"):
            self._air_draw = True
            self._last_pt = None
        elif act in ("air_draw_off", "draw_off"):
            self._air_draw = False
            self._last_pt = None
        elif act in ("air_draw_clear", "clear_draw"):
            if self._canvas is not None:
                self._canvas.fill(0)
            self._last_pt = None
        elif act in ("draw_color", "color") and value:
            c = value.lower().strip()
            if c in DRAW_COLORS:
                self._draw_color = c
        elif act in ("air_draw_save", "snapshot"):
            return self.save_snapshot(is_drawing=(act == "air_draw_save"))
        elif act == "reset":
            self._enhance = False
            self._night_vision = False
            self._mask_mode = "off"
            self._air_draw = False
            if self._canvas is not None:
                self._canvas.fill(0)
            self._last_pt = None

        return self.get_state()

    def save_snapshot(self, is_drawing: bool = False) -> dict[str, Any]:
        jpg = self._latest_jpg
        if not jpg:
            return {"ok": False, "error": "Kamera karesi henüz hazır değil."}
        folder = Path.home() / "Desktop" / ("JarvisDrawings" if is_drawing else "JarvisPhotos")
        folder.mkdir(parents=True, exist_ok=True)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        prefix = "air_draw" if is_drawing else "cam_shot"
        out_path = folder / f"{prefix}_{ts}.jpg"
        out_path.write_bytes(jpg)
        return {"ok": True, "path": str(out_path), **self.get_state()}

    def start(self, device_idx: int = 0) -> dict[str, Any]:
        with self._lock:
            if self._running:
                return self.get_state()
            self._error = ""
            self._running = True
            self._thread = threading.Thread(target=self._loop, args=(device_idx,), daemon=True)
            self._thread.start()
        for _ in range(15):
            if self._latest_jpg or not self._running:
                break
            time.sleep(0.1)
        if not self._running:
            return {"ok": False, "running": False, "error": self._error or "Kamera açılamadı."}
        return self.get_state()

    def stop(self) -> dict[str, Any]:
        with self._lock:
            self._running = False
            self._latest_jpg = b""
            self._last_pt = None
            self._smooth_face = None
        return self.get_state()

    def get_latest_jpeg(self) -> bytes:
        return self._latest_jpg

    def _ensure_detector(self, w: int, h: int) -> Any:
        if not YUNET_PATH.exists():
            return None
        if self._detector is None:
            try:
                self._detector = cv2.FaceDetectorYN.create(str(YUNET_PATH), "", (w, h), 0.55, 0.3, 5)
                self._detector_size = (w, h)
            except Exception:
                return None
        elif self._detector_size != (w, h):
            self._detector.setInputSize((w, h))
            self._detector_size = (w, h)
        return self._detector

    def _detect_primary_face(self, frame: np.ndarray) -> np.ndarray | None:
        h, w = frame.shape[:2]
        scale = 320.0 / float(w)
        small = cv2.resize(frame, (320, max(120, int(h * scale))))
        sh, sw = small.shape[:2]
        det = self._ensure_detector(sw, sh)
        if det is None:
            return None
        _, faces = det.detect(small)
        if faces is None or len(faces) == 0:
            self._smooth_face = None
            return None
        # Pick largest / highest-confidence face and scale coordinates back to frame
        f = faces[0].copy()
        f[0:14] = f[0:14] / scale
        if self._smooth_face is None:
            self._smooth_face = f
        else:
            self._smooth_face = self._smooth_face * 0.55 + f * 0.45
        return self._smooth_face

    def _apply_enhance(self, frame: np.ndarray) -> np.ndarray:
        # CLAHE dynamic contrast in LAB space + Unsharp Mask sharpening
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
        l_eq = clahe.apply(l_ch)
        merged = cv2.cvtColor(cv2.merge((l_eq, a_ch, b_ch)), cv2.COLOR_LAB2BGR)
        blur = cv2.GaussianBlur(merged, (0, 0), 1.6)
        return cv2.addWeighted(merged, 1.55, blur, -0.55, 4)

    def _apply_night_vision(self, frame: np.ndarray) -> np.ndarray:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=3.5, tileGridSize=(8, 8))
        boosted = clahe.apply(gray)
        nv = np.zeros_like(frame)
        nv[:, :, 0] = (boosted * 0.45).astype(np.uint8)
        nv[:, :, 1] = boosted
        nv[:, :, 2] = (boosted * 0.15).astype(np.uint8)
        return nv

    def _draw_face_mask(self, frame: np.ndarray, face: np.ndarray) -> np.ndarray:
        x, y, fw, fh = [int(v) for v in face[0:4]]
        rx, ry = int(face[4]), int(face[5])
        lx, ly = int(face[6]), int(face[7])
        nx, ny = int(face[8]), int(face[9])
        mrx, mry = int(face[10]), int(face[11])
        mlx, mly = int(face[12]), int(face[13])

        overlay = frame.copy()
        eye_dist = max(18, int(math.hypot(lx - rx, ly - ry)))
        eye_w = max(10, int(eye_dist * 0.34))
        eye_h = max(4, int(eye_dist * 0.12))

        if self._mask_mode == "ironman":
            # Crimson outer helmet shell
            outer = np.array([
                [x + int(fw * 0.14), y - int(fh * 0.08)],
                [x + int(fw * 0.86), y - int(fh * 0.08)],
                [x + int(fw * 1.04), y + int(fh * 0.36)],
                [x + int(fw * 0.90), y + int(fh * 0.88)],
                [x + int(fw * 0.66), y + int(fh * 1.08)],
                [x + int(fw * 0.34), y + int(fh * 1.08)],
                [x + int(fw * 0.10), y + int(fh * 0.88)],
                [x - int(fw * 0.04), y + int(fh * 0.36)],
            ], np.int32)
            cv2.fillPoly(overlay, [outer], (18, 22, 168))
            # Gold faceplate
            gold = np.array([
                [x + int(fw * 0.22), y + int(fh * 0.04)],
                [x + int(fw * 0.44), y + int(fh * 0.18)],
                [x + int(fw * 0.56), y + int(fh * 0.18)],
                [x + int(fw * 0.78), y + int(fh * 0.04)],
                [x + int(fw * 0.90), y + int(fh * 0.42)],
                [x + int(fw * 0.80), y + int(fh * 0.84)],
                [x + int(fw * 0.62), y + int(fh * 1.00)],
                [x + int(fw * 0.38), y + int(fh * 1.00)],
                [x + int(fw * 0.20), y + int(fh * 0.84)],
                [x + int(fw * 0.10), y + int(fh * 0.42)],
            ], np.int32)
            cv2.fillPoly(overlay, [gold], (42, 188, 232))
            cv2.polylines(overlay, [gold], True, (25, 115, 165), 2, cv2.LINE_AA)
            cv2.polylines(overlay, [outer], True, (30, 50, 210), 2, cv2.LINE_AA)
            # Jaw slit
            cv2.line(overlay, (mrx - 8, mry + 4), (mlx + 8, mly + 4), (20, 20, 40), 3, cv2.LINE_AA)
            frame = cv2.addWeighted(overlay, 0.76, frame, 0.24, 0)
            # Glowing Cyan Arc Eyes directly on real eye landmarks!
            for ex, ey in ((rx, ry), (lx, ly)):
                cv2.ellipse(frame, (ex, ey), (eye_w + 4, eye_h + 3), 0, 0, 360, (255, 220, 40), -1, cv2.LINE_AA)
                cv2.ellipse(frame, (ex, ey), (eye_w, eye_h), 0, 0, 360, (255, 255, 230), -1, cv2.LINE_AA)
            return frame

        if self._mask_mode == "ultron":
            # Dark Vibranium Titanium Armor Shell
            hull = np.array([
                [x + int(fw * 0.15), y - int(fh * 0.08)],
                [x + int(fw * 0.85), y - int(fh * 0.08)],
                [x + int(fw * 1.05), y + int(fh * 0.40)],
                [x + int(fw * 0.88), y + int(fh * 0.90)],
                [x + int(fw * 0.65), y + int(fh * 1.08)],
                [x + int(fw * 0.35), y + int(fh * 1.08)],
                [x + int(fw * 0.12), y + int(fh * 0.90)],
                [x - int(fw * 0.05), y + int(fh * 0.40)],
            ], np.int32)
            cv2.fillPoly(overlay, [hull], (42, 40, 46))
            cv2.polylines(overlay, [hull], True, (110, 108, 120), 2, cv2.LINE_AA)
            # Brow crest & cheek armor seams
            cv2.line(overlay, (x + int(fw * 0.2), y + int(fh * 0.2)), (nx, ny - 6), (25, 25, 30), 3, cv2.LINE_AA)
            cv2.line(overlay, (x + int(fw * 0.8), y + int(fh * 0.2)), (nx, ny - 6), (25, 25, 30), 3, cv2.LINE_AA)
            frame = cv2.addWeighted(overlay, 0.78, frame, 0.22, 0)
            # Menacing Glowing Crimson Ultron Eyes + Mechanical Mouth Core!
            for ex, ey in ((rx, ry), (lx, ly)):
                cv2.ellipse(frame, (ex, ey), (eye_w + 5, eye_h + 4), 0, 0, 360, (30, 20, 220), -1, cv2.LINE_AA)
                cv2.ellipse(frame, (ex, ey), (eye_w, eye_h), 0, 0, 360, (120, 130, 255), -1, cv2.LINE_AA)
            mouth_pts = np.array([
                [mrx - 10, mry - 3], [mlx + 10, mly - 3],
                [mlx + 4, mly + 10], [mrx - 4, mry + 10],
            ], np.int32)
            cv2.fillPoly(frame, [mouth_pts], (45, 35, 240))
            cv2.polylines(frame, [mouth_pts], True, (140, 140, 255), 1, cv2.LINE_AA)
            return frame

        # Stark Helmet Biometric HUD overlay
        col = (240, 235, 0)
        cv2.rectangle(frame, (x, y), (x + fw, y + fh), col, 1, cv2.LINE_AA)
        for ex, ey in ((rx, ry), (lx, ly)):
            cv2.circle(frame, (ex, ey), max(10, eye_w), col, 1, cv2.LINE_AA)
            cv2.line(frame, (ex - 6, ey), (ex + 6, ey), col, 1)
        cv2.putText(frame, "STARK BIOMETRIC LOCK", (x, max(18, y - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, col, 1, cv2.LINE_AA)
        return frame

    def _apply_air_draw(self, frame: np.ndarray, face: np.ndarray | None) -> np.ndarray:
        h, w = frame.shape[:2]
        if self._canvas is None or self._canvas.shape[:2] != (h, w):
            self._canvas = np.zeros((h, w, 3), dtype=np.uint8)

        # Skin detection in YCrCb space (robust under indoor lighting)
        ycrcb = cv2.cvtColor(frame, cv2.COLOR_BGR2YCrCb)
        mask = cv2.inRange(ycrcb, np.array([45, 133, 77], np.uint8), np.array([255, 175, 128], np.uint8))

        # Mask out detected face + neck region so ONLY raised hand/fingertip draws!
        if face is not None:
            fx, fy, fw, fh = [int(v) for v in face[0:4]]
            pad_x = int(fw * 0.35)
            pad_y_top = int(fh * 0.35)
            pad_y_bot = int(fh * 0.65)
            cv2.rectangle(
                mask,
                (max(0, fx - pad_x), max(0, fy - pad_y_top)),
                (min(w, fx + fw + pad_x), min(h, fy + fh + pad_y_bot)),
                0,
                -1,
            )

        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.erode(mask, kernel, iterations=1)
        mask = cv2.dilate(mask, kernel, iterations=2)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        best_tip: tuple[int, int] | None = None
        if contours:
            largest = max(contours, key=cv2.contourArea)
            if cv2.contourArea(largest) > 1600:
                # Topmost point of the raised hand contour = index fingertip!
                top_idx = largest[:, :, 1].argmin()
                tx, ty = int(largest[top_idx][0][0]), int(largest[top_idx][0][1])
                best_tip = (tx, ty)

        bgr = DRAW_COLORS.get(self._draw_color, DRAW_COLORS["cyan"])
        if best_tip is not None:
            if self._last_pt is not None:
                dist = math.hypot(best_tip[0] - self._last_pt[0], best_tip[1] - self._last_pt[1])
                if dist < 130:
                    sx = int(self._last_pt[0] * 0.35 + best_tip[0] * 0.65)
                    sy = int(self._last_pt[1] * 0.35 + best_tip[1] * 0.65)
                    cv2.line(self._canvas, self._last_pt, (sx, sy), bgr, 5, cv2.LINE_AA)
                    best_tip = (sx, sy)
            self._last_pt = best_tip
        else:
            self._last_pt = None

        # Composite glowing neon canvas over live video
        gray_c = cv2.cvtColor(self._canvas, cv2.COLOR_BGR2GRAY)
        _, inv_mask = cv2.threshold(gray_c, 8, 255, cv2.THRESH_BINARY)
        frame[inv_mask > 0] = cv2.addWeighted(frame, 0.25, self._canvas, 0.95, 0)[inv_mask > 0]

        if best_tip is not None:
            cv2.circle(frame, best_tip, 9, bgr, 2, cv2.LINE_AA)
            cv2.circle(frame, best_tip, 3, (255, 255, 255), -1, cv2.LINE_AA)

        cv2.putText(frame, "AIR DRAW AKTIF (ELINI KALDIR & CIZ)", (12, h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.48, bgr, 1, cv2.LINE_AA)
        return frame

    def _loop(self, device_idx: int) -> None:
        cap = None
        try:
            cap = cv2.VideoCapture(device_idx, cv2.CAP_DSHOW)
            if not cap.isOpened():
                cap = cv2.VideoCapture(device_idx)
            if not cap.isOpened():
                self._error = "PC kamerası bulunamadı."
                self._running = False
                return
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280 if self._hd_mode else 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720 if self._hd_mode else 360)
            cap.set(cv2.CAP_PROP_FPS, 20)

            while self._running:
                if self._want_resize:
                    self._want_resize = False
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280 if self._hd_mode else 640)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720 if self._hd_mode else 360)

                ok, frame = cap.read()
                if not ok or frame is None:
                    time.sleep(0.04)
                    continue
                frame = cv2.flip(frame, 1)

                if self._night_vision:
                    frame = self._apply_night_vision(frame)
                elif self._enhance:
                    frame = self._apply_enhance(frame)

                need_face = self._mask_mode != "off" or self._air_draw
                face = self._detect_primary_face(frame) if need_face else None

                if self._mask_mode != "off" and face is not None:
                    frame = self._draw_face_mask(frame, face)
                if self._air_draw:
                    frame = self._apply_air_draw(frame, face)

                q = 84 if (self._enhance or self._hd_mode) else 74
                ok_enc, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), q])
                if ok_enc:
                    self._latest_jpg = buf.tobytes()
                time.sleep(0.045)
        except Exception as exc:
            self._error = str(exc)
            self._running = False
        finally:
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass
            self._running = False

    async def mjpeg_generator(self) -> AsyncGenerator[bytes, None]:
        while self._running:
            jpg = self._latest_jpg
            if jpg:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n"
                    b"Content-Length: " + str(len(jpg)).encode("ascii") + b"\r\n\r\n"
                    + jpg + b"\r\n"
                )
            await asyncio.sleep(0.055)


camera_manager = CameraManager()
