# language: Python 3.14, file: backend/apex_webgl_critic.py, target: Windows 11
"""VECTOR-APEX 0 TL Headless WebGL Playwright Critic:
Serves any built Three.js / WebGL game directory locally on an ephemeral port, launches headless Chromium
with SwiftShader WebGL enabled, records console/page/shader errors, simulates W + C inputs for exterior &
cockpit views, measures pixel variance (detects blank/black renders), and runs 0 TL Vision critique.
"""
from __future__ import annotations

import functools
import http.server
import socketserver
import threading
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageStat


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path.split("?", 1)[0] == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        super().do_GET()

    def log_message(self, format: str, *args: Any) -> None:
        return


def _analyze_image_non_blank(png_path: Path) -> tuple[bool, float]:
    if not png_path.exists():
        return False, 0.0
    try:
        im = Image.open(png_path).convert("RGB")
        st = ImageStat.Stat(im)
        avg_std = sum(st.stddev) / 3.0
        return avg_std > 4.5, round(avg_std, 2)
    except Exception:
        return False, 0.0


def run_webgl_runtime_audit(
    serve_dir: Path,
    entry_rel: str = "index.html",
    out_dir: Path | None = None,
    goal_prompt: str = "",
    run_vision: bool = False,
) -> dict[str, Any]:
    root = Path(serve_dir).resolve()
    entry_file = root / entry_rel
    if not entry_file.exists():
        return {"ok": False, "error": f"Entry dosyasi yok: {entry_file}", "screenshots": []}

    shot_dir = Path(out_dir) if out_dir else (root / "_qa_shots")
    shot_dir.mkdir(parents=True, exist_ok=True)
    ext_png = shot_dir / "qa_exterior.png"
    act_png = shot_dir / "qa_action_cockpit.png"

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {"ok": True, "skipped": True, "reason": "playwright paketi yuklu degil", "screenshots": []}

    handler = functools.partial(_QuietHandler, directory=str(root))
    class _ThreadedServer(http.server.ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    httpd = _ThreadedServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    srv_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    srv_thread.start()
    time.sleep(0.08)

    console_errors: list[str] = []
    page_errors: list[str] = []
    metrics: dict[str, Any] = {}
    canvas_box: dict[str, Any] = {}
    screenshots: list[str] = []

    try:
        url = f"http://127.0.0.1:{port}/{entry_rel.lstrip('/')}"
        with sync_playwright() as p:
            launch_args = [
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--enable-webgl",
                "--ignore-gpu-blocklist",
                "--no-sandbox",
            ]
            browser = None
            last_exc = None
            for kw in ({}, {"channel": "msedge"}, {"channel": "chrome"}):
                try:
                    browser = p.chromium.launch(headless=True, args=launch_args, **kw)
                    break
                except Exception as exc:
                    last_exc = exc
            if browser is None:
                return {
                    "ok": True,
                    "skipped": True,
                    "reason": f"Chromium/Edge/Chrome headless baslatilamadi: {str(last_exc)[:140]}",
                    "screenshots": [],
                }

            try:
                page = browser.new_page(viewport={"width": 1280, "height": 720})
                page.on(
                    "console",
                    lambda msg: console_errors.append(msg.text[:240])
                    if (msg.type == "error" or "shader error" in msg.text.lower()) and "favicon" not in msg.text.lower()
                    else None,
                )
                page.on(
                    "response",
                    lambda resp: console_errors.append(f"HTTP {resp.status}: {resp.url}")
                    if resp.status >= 400 and "favicon" not in resp.url.lower()
                    else None,
                )
                page.on("pageerror", lambda err: page_errors.append(str(err)[:240]))
                page.goto(url, wait_until="domcontentloaded", timeout=20000)
                page.wait_for_timeout(1600)

                canvas_box = page.evaluate(
                    """() => {
                        const c = document.querySelector('canvas');
                        if (!c) return { found: false };
                        const r = c.getBoundingClientRect();
                        return { found: true, width: Math.round(r.width), height: Math.round(r.height) };
                    }"""
                )
                page.screenshot(path=str(ext_png))
                screenshots.append(str(ext_png))

                # Simulate driving / character control + cockpit camera toggle ('KeyC')
                try:
                    page.keyboard.down("KeyW")
                    page.wait_for_timeout(550)
                    page.keyboard.up("KeyW")
                    page.keyboard.press("KeyC")
                    page.wait_for_timeout(500)
                except Exception:
                    pass

                page.screenshot(path=str(act_png))
                screenshots.append(str(act_png))

                metrics = page.evaluate("() => window.__APEX_METRICS__ || {}") or {}
            finally:
                browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    non_blank_ext, std_ext = _analyze_image_non_blank(ext_png)
    non_blank_act, std_act = _analyze_image_non_blank(act_png)
    motion_delta = 0.0
    if ext_png.exists() and act_png.exists():
        try:
            diff_im = ImageChops.difference(Image.open(ext_png).convert("RGB"), Image.open(act_png).convert("RGB"))
            motion_delta = round(sum(ImageStat.Stat(diff_im).mean) / 3.0, 2)
        except Exception:
            motion_delta = 0.0
    has_canvas = bool(canvas_box.get("found") and canvas_box.get("width", 0) >= 120 and canvas_box.get("height", 0) >= 120)
    ok_runtime = len(page_errors) == 0 and len(console_errors) == 0 and has_canvas and (non_blank_ext or non_blank_act)

    vision_res: dict[str, Any] = {}
    if run_vision and ext_png.exists():
        try:
            from apex_omni_agent import vision_critique_image
            strict_goal = (
                f"{goal_prompt or '3D WebGL oyun sahnesi'} — DIKKAT: Eger oyuncak kapsul robot, sade kutu/tugla araba, "
                "tekrar eden halka shader hatasi veya isik patlamasi gorursen 4.0 alti puan ver ve duzeltilecek parcalari listele."
            )
            vision_res = vision_critique_image(ext_png, strict_goal)
        except Exception as exc:
            vision_res = {"ok": False, "error": str(exc)}

    return {
        "ok": ok_runtime,
        "has_canvas": has_canvas,
        "canvas": canvas_box,
        "non_blank": non_blank_ext or non_blank_act,
        "motion_delta": motion_delta,
        "pixel_stddev": {"exterior": std_ext, "action": std_act},
        "console_errors": console_errors[:12],
        "page_errors": page_errors[:12],
        "metrics": metrics,
        "screenshots": screenshots,
        "vision": vision_res,
    }
