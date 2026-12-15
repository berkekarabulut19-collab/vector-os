# language: Python 3.14, file: backend/apex_callgraph_watch.py, target: Windows 11
"""VECTOR-APEX Multi-Language Call-Graph, Vision Computer-Use (FPS/DOM/Actions) & Auto-Heal Watch Daemon."""
from __future__ import annotations

import ast
import re
import threading
import time
from pathlib import Path
from typing import Any

from apex_dev_ops import run_lsp_diagnostics
from apex_workspace_agent import get_attached_workspace

BACKEND_DIR = Path(__file__).resolve().parent
VISION_DIR = BACKEND_DIR / "runtime" / "vision_use"
VISION_DIR.mkdir(parents=True, exist_ok=True)

_SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".venv", "dist", "build", "runtime", ".next", ".apex_snapshots"}
_LANG_EXTS = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cpp", ".c", ".h", ".hpp", ".cs", ".rs", ".gd"}

_WATCH_LOCK = threading.Lock()
_WATCH_STATE: dict[str, Any] = {
    "running": False,
    "workspace": "",
    "events": [],
    "last_scan_ts": 0,
    "error_files": {},
    "stop_flag": False,
}


# ── 1. MULTI-LANGUAGE CALL-GRAPH & DEPENDENCY ANALYZER ───────────────────────
def _extract_defs_and_calls(fp: Path, text: str) -> tuple[list[str], list[str], list[str]]:
    ext = fp.suffix.lower()
    defs: list[str] = []
    calls: list[str] = []
    imports: list[str] = []

    if ext == ".py":
        try:
            tree = ast.parse(text)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    defs.append(node.name)
                elif isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name):
                        calls.append(node.func.id)
                    elif isinstance(node.func, ast.Attribute):
                        calls.append(node.func.attr)
                elif isinstance(node, ast.Import):
                    imports.extend(a.name.split(".")[0] for a in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imports.append(node.module.split(".")[0])
            return list(dict.fromkeys(defs))[:40], list(dict.fromkeys(calls))[:60], list(dict.fromkeys(imports))[:25]
        except SyntaxError:
            pass

    # Multi-language regex extractor (JS/TS/C++/C#/Rust/GDScript)
    defs = re.findall(r"\b(?:function|class|def|fn|func|struct|interface)\s+([A-Za-z_][A-Za-z0-9_]*)", text)
    calls = re.findall(r"\b([A-Za-z_][A-Za-z0-9_]{2,})\s*\(", text)
    imps = re.findall(r"""(?:from\s+['"]([^'"]+)['"]|import\s+['"]([^'"]+)['"]|#include\s+[<"]([^>"]+)[>"])""", text)
    imports = [a or b or c for a, b, c in imps if (a or b or c)]
    return list(dict.fromkeys(defs))[:40], list(dict.fromkeys(calls))[:60], list(dict.fromkeys(imports))[:25]


def build_multi_lang_call_graph(workspace_root: str | Path = "", max_files: int = 140) -> dict[str, Any]:
    """Build a multi-language symbol + call-edge graph with god-node hub ranking."""
    if not workspace_root:
        ws = get_attached_workspace()
        workspace_root = ws.get("workspace_root") or str(BACKEND_DIR.parent)
    root = Path(workspace_root).resolve()
    if not root.exists():
        return {"ok": False, "error": f"Klasor yok: {root}"}

    nodes: list[dict[str, Any]] = []
    symbol_owner: dict[str, str] = {}
    inbound_refs: dict[str, int] = {}

    for fp in sorted(root.rglob("*")):
        if len(nodes) >= max_files:
            break
        if not fp.is_file() or fp.suffix.lower() not in _LANG_EXTS:
            continue
        rel = fp.relative_to(root)
        if any(p in _SKIP_DIRS for p in rel.parts) or fp.stat().st_size > 260_000:
            continue
        text = fp.read_text(encoding="utf-8", errors="replace")
        defs, calls, imports = _extract_defs_and_calls(fp, text)
        rel_str = str(rel).replace("\\", "/")
        nodes.append({"file": rel_str, "defs": defs, "calls": calls, "imports": imports})
        for d in defs:
            symbol_owner.setdefault(d, rel_str)
            inbound_refs.setdefault(rel_str, 0)

    edges: list[dict[str, str]] = []
    seen_edges: set[tuple[str, str]] = set()
    for n in nodes:
        src = n["file"]
        for c in n["calls"]:
            dst = symbol_owner.get(c)
            if dst and dst != src and (src, dst) not in seen_edges:
                seen_edges.add((src, dst))
                edges.append({"from": src, "to": dst, "symbol": c})
                inbound_refs[dst] = inbound_refs.get(dst, 0) + 1

    god_nodes = sorted(
        [{"file": k, "inbound_calls": v} for k, v in inbound_refs.items()],
        key=lambda x: x["inbound_calls"],
        reverse=True,
    )[:12]

    return {
        "ok": True,
        "workspace": str(root),
        "file_count": len(nodes),
        "edge_count": len(edges),
        "god_nodes": god_nodes,
        "edges_sample": edges[:40],
    }


# ── 2. VISION COMPUTER-USE (LIVE FPS, DOM, ACTIONS & SCREENSHOTS) ───────────
def run_vision_computer_use(
    url: str,
    actions: list[dict[str, Any]] | None = None,
    viewport: tuple[int, int] = (1280, 720),
) -> dict[str, Any]:
    """Operate a live web app/game in headless Chromium, run actions, measure live FPS & capture evidence."""
    u = str(url or "").strip()
    if not re.match(r"^https?://", u, re.IGNORECASE):
        return {"ok": False, "error": "Gecerli http/https URL gerekli."}
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return {"ok": False, "error": "Playwright kurulu degil."}

    console_errs: list[str] = []
    page_errs: list[str] = []
    executed: list[str] = []
    ts = int(time.time())
    shot_path = VISION_DIR / f"vision_use_{ts}.png"

    try:
        with sync_playwright() as p:
            launch_args = ["--enable-webgl", "--ignore-gpu-blocklist"]
            try:
                browser = p.chromium.launch(channel="chrome", headless=True, args=launch_args)
            except Exception:
                try:
                    browser = p.chromium.launch(channel="msedge", headless=True, args=launch_args)
                except Exception:
                    browser = p.chromium.launch(headless=True, args=launch_args)
            page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
            page.on("console", lambda m: console_errs.append(m.text[:220]) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errs.append(str(e)[:220]))
            page.goto(u, wait_until="networkidle", timeout=20000)
            page.wait_for_timeout(600)

            for act in (actions or [])[:10]:
                kind = str(act.get("type") or "").lower()
                if kind == "click" and act.get("selector"):
                    page.locator(str(act["selector"])).first.click(timeout=5000)
                    executed.append(f"click:{act['selector']}")
                elif kind == "key" and act.get("key"):
                    page.keyboard.press(str(act["key"]))
                    executed.append(f"key:{act['key']}")
                elif kind == "wait":
                    page.wait_for_timeout(min(3000, int(act.get("ms") or 500)))
                    executed.append("wait")

            fps_metrics = page.evaluate(
                """() => new Promise(resolve => {
                    let frames = 0;
                    const t0 = performance.now();
                    function step() {
                        frames++;
                        if (performance.now() - t0 >= 500) {
                            resolve({
                                fps: Math.round(frames * 1000 / (performance.now() - t0)),
                                iw: window.innerWidth,
                                sw: document.documentElement.scrollWidth,
                                canvasCount: document.querySelectorAll('canvas').length,
                                title: document.title
                            });
                        } else {
                            requestAnimationFrame(step);
                        }
                    }
                    requestAnimationFrame(step);
                })"""
            )
            page.screenshot(path=str(shot_path), full_page=False)
            browser.close()

        overflow = int(fps_metrics.get("sw", 0)) > int(fps_metrics.get("iw", 0)) + 2
        passed = (not console_errs) and (not page_errs) and (not overflow)
        return {
            "ok": passed,
            "url": u,
            "fps": fps_metrics.get("fps", 0),
            "canvas_count": fps_metrics.get("canvasCount", 0),
            "overflow": overflow,
            "title": fps_metrics.get("title", ""),
            "executed_actions": executed,
            "console_errors": console_errs[:10],
            "page_errors": page_errs[:10],
            "screenshot": str(shot_path),
        }
    except Exception as exc:
        return {"ok": False, "url": u, "error": str(exc)}


# ── 3. AUTO-HEAL BACKGROUND WATCH DAEMON ─────────────────────────────────────
def _watch_loop(root: Path) -> None:
    mtimes: dict[str, float] = {}
    while True:
        with _WATCH_LOCK:
            if _WATCH_STATE.get("stop_flag"):
                _WATCH_STATE["running"] = False
                return
        try:
            for fp in root.rglob("*"):
                if not fp.is_file() or fp.suffix.lower() not in _LANG_EXTS:
                    continue
                rel = fp.relative_to(root)
                if any(p in _SKIP_DIRS for p in rel.parts):
                    continue
                rel_s = str(rel).replace("\\", "/")
                mt = fp.stat().st_mtime
                prev = mtimes.get(rel_s)
                mtimes[rel_s] = mt
                if prev is not None and mt > prev:
                    diag = run_lsp_diagnostics(root, rel_s)
                    with _WATCH_LOCK:
                        ev = {
                            "ts": time.strftime("%H:%M:%S"),
                            "file": rel_s,
                            "ok": diag.get("ok"),
                            "errors": diag.get("error_count", 0),
                            "diagnostics": (diag.get("diagnostics") or [])[:3],
                        }
                        _WATCH_STATE["events"] = (_WATCH_STATE["events"] + [ev])[-30:]
                        if not diag.get("ok"):
                            _WATCH_STATE["error_files"][rel_s] = diag.get("diagnostics") or []
                        else:
                            _WATCH_STATE["error_files"].pop(rel_s, None)
            with _WATCH_LOCK:
                _WATCH_STATE["last_scan_ts"] = int(time.time())
        except Exception:
            pass
        time.sleep(2.5)


def start_watch_daemon(workspace_root: str = "") -> dict[str, Any]:
    if not workspace_root:
        ws = get_attached_workspace()
        workspace_root = ws.get("workspace_root") or str(BACKEND_DIR.parent)
    root = Path(workspace_root).resolve()
    if not root.exists():
        return {"ok": False, "error": f"Klasor yok: {root}"}
    with _WATCH_LOCK:
        if _WATCH_STATE["running"]:
            return {"ok": True, "already_running": True, "workspace": _WATCH_STATE["workspace"]}
        _WATCH_STATE.update({"running": True, "workspace": str(root), "stop_flag": False, "events": [], "error_files": {}})
    threading.Thread(target=_watch_loop, args=(root,), daemon=True).start()
    return {"ok": True, "running": True, "workspace": str(root)}


def stop_watch_daemon() -> dict[str, Any]:
    with _WATCH_LOCK:
        _WATCH_STATE["stop_flag"] = True
        _WATCH_STATE["running"] = False
    return {"ok": True, "running": False}


def get_watch_status() -> dict[str, Any]:
    with _WATCH_LOCK:
        return {
            "ok": True,
            "running": _WATCH_STATE["running"],
            "workspace": _WATCH_STATE["workspace"],
            "last_scan_ts": _WATCH_STATE["last_scan_ts"],
            "error_count": len(_WATCH_STATE["error_files"]),
            "error_files": dict(_WATCH_STATE["error_files"]),
            "events": list(_WATCH_STATE["events"]),
        }
