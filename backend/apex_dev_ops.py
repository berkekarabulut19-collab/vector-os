# language: Python 3.14, file: backend/apex_dev_ops.py, target: Windows 11
"""VECTOR-APEX DevOps Engine: LSP/Type Diagnostics, Git-Native Branch Isolation & Self-Healing UI Verifier."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parent
UI_SHOTS_DIR = BACKEND_DIR / "runtime" / "ui_verify"
UI_SHOTS_DIR.mkdir(parents=True, exist_ok=True)


def _run_cmd(args: list[str], cwd: Path, timeout: int = 30) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(args, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
        return proc.returncode, (proc.stdout or "").strip(), (proc.stderr or "").strip()
    except subprocess.TimeoutExpired:
        return -1, "", f"Timeout ({timeout}s)"
    except Exception as exc:
        return -1, "", str(exc)


# ── 1. LSP / STATIC TYPE & SYNTAX DIAGNOSTICS ────────────────────────────────
def run_lsp_diagnostics(workspace_root: str | Path, rel_path: str = "") -> dict[str, Any]:
    """Run real language-specific syntax/type/lint diagnostics (py_compile, ruff, pyright, node, tsc, json)."""
    root = Path(workspace_root).resolve()
    if not root.exists():
        return {"ok": False, "error": f"Klasor yok: {root}", "diagnostics": []}

    diagnostics: list[dict[str, Any]] = []
    tools_run: list[str] = []

    if rel_path:
        target = (root / rel_path.lstrip("/\\")).resolve()
        if not target.exists():
            return {"ok": False, "error": f"Dosya yok: {rel_path}", "diagnostics": []}
        ext = target.suffix.lower()

        if ext == ".py":
            tools_run.append("py_compile")
            rc, out, err = _run_cmd([sys.executable, "-m", "py_compile", str(target)], root, timeout=15)
            if rc != 0:
                diagnostics.append({"tool": "py_compile", "severity": "error", "file": rel_path, "message": (err or out)[:800]})
            if shutil.which("ruff"):
                tools_run.append("ruff")
                rc, out, err = _run_cmd(["ruff", "check", "--output-format=concise", str(target)], root, timeout=20)
                if rc != 0 and out:
                    for line in out.splitlines()[:15]:
                        diagnostics.append({"tool": "ruff", "severity": "warning", "file": rel_path, "message": line[:260]})
            if shutil.which("pyright"):
                tools_run.append("pyright")
                rc, out, err = _run_cmd(["pyright", str(target)], root, timeout=25)
                if rc != 0 and (out or err):
                    for line in (out or err).splitlines()[:12]:
                        if "error:" in line.lower():
                            diagnostics.append({"tool": "pyright", "severity": "error", "file": rel_path, "message": line[:260]})

        elif ext in (".js", ".mjs", ".cjs"):
            node_bin = shutil.which("node") or r"C:\Program Files\nodejs\node.exe"
            if Path(node_bin).exists() or shutil.which("node"):
                tools_run.append("node --check")
                rc, out, err = _run_cmd([node_bin, "--check", str(target)], root, timeout=15)
                if rc != 0:
                    diagnostics.append({"tool": "node", "severity": "error", "file": rel_path, "message": (err or out)[:800]})

        elif ext in (".ts", ".tsx"):
            if shutil.which("npx") and (root / "tsconfig.json").exists():
                tools_run.append("tsc --noEmit")
                rc, out, err = _run_cmd(["npx", "--no-install", "tsc", "--noEmit"], root, timeout=30)
                if rc != 0 and (out or err):
                    for line in (out or err).splitlines()[:15]:
                        diagnostics.append({"tool": "tsc", "severity": "error", "file": rel_path, "message": line[:260]})

        elif ext == ".json":
            tools_run.append("json.loads")
            try:
                json.loads(target.read_text(encoding="utf-8", errors="replace"))
            except Exception as exc:
                diagnostics.append({"tool": "json", "severity": "error", "file": rel_path, "message": str(exc)})
    else:
        # Project-wide quick check on Python + tsconfig
        py_files = [p for p in root.rglob("*.py") if ".git" not in p.parts and "node_modules" not in p.parts and ".apex_snapshots" not in p.parts][:60]
        if py_files:
            tools_run.append("py_compile(batch)")
            for pf in py_files:
                rc, out, err = _run_cmd([sys.executable, "-m", "py_compile", str(pf)], root, timeout=10)
                if rc != 0:
                    rel = str(pf.relative_to(root)).replace("\\", "/")
                    diagnostics.append({"tool": "py_compile", "severity": "error", "file": rel, "message": (err or out)[:500]})
        if (root / "tsconfig.json").exists() and shutil.which("npx"):
            tools_run.append("tsc --noEmit")
            rc, out, err = _run_cmd(["npx", "--no-install", "tsc", "--noEmit"], root, timeout=30)
            if rc != 0:
                for line in (out or err).splitlines()[:12]:
                    diagnostics.append({"tool": "tsc", "severity": "error", "file": "tsconfig", "message": line[:260]})

    has_errors = any(d["severity"] == "error" for d in diagnostics)
    return {
        "ok": not has_errors,
        "tools_run": tools_run,
        "error_count": sum(1 for d in diagnostics if d["severity"] == "error"),
        "warning_count": sum(1 for d in diagnostics if d["severity"] != "error"),
        "diagnostics": diagnostics[:25],
    }


# ── 2. GIT-NATIVE ISOLATION & AUTO-BRANCHING ─────────────────────────────────
def git_status_summary(workspace_root: str | Path) -> dict[str, Any]:
    root = Path(workspace_root).resolve()
    if not (root / ".git").exists():
        return {"ok": False, "is_git": False, "error": "Bu klasor bir Git deposu degil."}
    rc_b, branch, _ = _run_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"], root)
    rc_s, status, _ = _run_cmd(["git", "status", "--short"], root)
    rc_l, log_out, _ = _run_cmd(["git", "log", "-n", "5", "--oneline"], root)
    return {
        "ok": rc_b == 0,
        "is_git": True,
        "branch": branch,
        "dirty": bool(status.strip()),
        "changes": status.splitlines()[:40],
        "recent_commits": log_out.splitlines()[:5],
    }


def git_create_task_branch(workspace_root: str | Path, task_slug: str = "") -> dict[str, Any]:
    root = Path(workspace_root).resolve()
    if not (root / ".git").exists():
        return {"ok": False, "error": "Git deposu bulunamadi."}
    _, orig_branch, _ = _run_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"], root)
    safe = re.sub(r"[^a-zA-Z0-9_-]", "-", str(task_slug or "task")).strip("-").lower()[:28] or "task"
    branch_name = f"apex/{safe}-{int(time.time()) % 100000}"
    rc, out, err = _run_cmd(["git", "checkout", "-b", branch_name], root)
    if rc != 0:
        return {"ok": False, "error": err or out, "orig_branch": orig_branch}
    return {"ok": True, "branch": branch_name, "orig_branch": orig_branch}


def git_rollback_task_branch(workspace_root: str | Path, orig_branch: str, task_branch: str) -> dict[str, Any]:
    root = Path(workspace_root).resolve()
    if not (root / ".git").exists():
        return {"ok": False, "error": "Git deposu bulunamadi."}
    _run_cmd(["git", "reset", "--hard", "HEAD"], root)
    _run_cmd(["git", "clean", "-fd"], root)
    rc, out, err = _run_cmd(["git", "checkout", orig_branch], root)
    if rc != 0:
        return {"ok": False, "error": err or out}
    if task_branch and task_branch.startswith("apex/"):
        _run_cmd(["git", "branch", "-D", task_branch], root)
    return {"ok": True, "restored_branch": orig_branch, "deleted_branch": task_branch}


def git_diff_summary(workspace_root: str | Path) -> dict[str, Any]:
    root = Path(workspace_root).resolve()
    if not (root / ".git").exists():
        return {"ok": False, "error": "Git deposu bulunamadi."}
    rc, stat, _ = _run_cmd(["git", "diff", "--stat"], root)
    _, diff_txt, _ = _run_cmd(["git", "diff", "--unified=2"], root)
    return {"ok": rc == 0, "stat": stat[:1500], "diff": diff_txt[:6000]}


# ── 3. SELF-HEALING LIVE BROWSER UI VERIFIER ─────────────────────────────────
def verify_live_ui_url(url: str, viewports: list[tuple[int, int]] | None = None) -> dict[str, Any]:
    """Open a live/local web UI in headless Playwright, check console/page errors and horizontal overflow."""
    u = str(url or "").strip()
    if not re.match(r"^https?://", u, re.IGNORECASE):
        return {"ok": False, "error": "Gecerli http/https URL gerekli."}
    vps = viewports or [(1440, 900), (412, 915)]
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return {"ok": False, "error": "Playwright kurulu degil (pip install playwright)."}

    reports: list[dict[str, Any]] = []
    any_fail = False
    ts = int(time.time())
    try:
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(channel="chrome", headless=True)
            except Exception:
                try:
                    browser = p.chromium.launch(channel="msedge", headless=True)
                except Exception:
                    browser = p.chromium.launch(headless=True)
            for w, h in vps:
                page = browser.new_page(viewport={"width": w, "height": h})
                console_errs: list[str] = []
                page_errs: list[str] = []
                page.on("console", lambda m: console_errs.append(m.text[:220]) if m.type == "error" else None)
                page.on("pageerror", lambda e: page_errs.append(str(e)[:220]))
                page.goto(u, wait_until="networkidle", timeout=20000)
                page.wait_for_timeout(800)
                metrics = page.evaluate(
                    "() => ({ iw: window.innerWidth, sw: document.documentElement.scrollWidth, title: document.title, h: document.body.scrollHeight })"
                )
                overflow = int(metrics.get("sw", 0)) > int(metrics.get("iw", 0)) + 2
                shot = UI_SHOTS_DIR / f"ui_{w}x{h}_{ts}.png"
                page.screenshot(path=str(shot), full_page=False)
                passed = (not console_errs) and (not page_errs) and (not overflow)
                if not passed:
                    any_fail = True
                reports.append(
                    {
                        "viewport": f"{w}x{h}",
                        "ok": passed,
                        "overflow": overflow,
                        "innerWidth": metrics.get("iw"),
                        "scrollWidth": metrics.get("sw"),
                        "title": metrics.get("title"),
                        "console_errors": console_errs[:10],
                        "page_errors": page_errs[:10],
                        "screenshot": str(shot),
                    }
                )
                page.close()
            browser.close()
    except Exception as exc:
        return {"ok": False, "url": u, "error": str(exc), "reports": reports}

    return {"ok": not any_fail, "url": u, "reports": reports}
