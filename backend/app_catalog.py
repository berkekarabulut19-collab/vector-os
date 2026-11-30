# language: Python 3.14, file: backend/app_catalog.py, target: Windows 11
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any

from win32_control import APP_ALIASES, launch_application

_CACHE: list[dict[str, str]] = []
_CACHE_TS: float = 0.0
_TTL_SEC = 600.0


def refresh_app_catalog(force: bool = False) -> list[dict[str, str]]:
    global _CACHE, _CACHE_TS
    if not force and _CACHE and (time.time() - _CACHE_TS < _TTL_SEC):
        return _CACHE

    apps: list[dict[str, str]] = []
    seen: set[str] = set()

    # 1. Windows StartApps (includes ALL installed UWP, Win32, Steam & Store games!)
    try:
        proc = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress",
            ],
            capture_output=True,
            text=True,
            timeout=10,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode == 0 and proc.stdout.strip():
            raw = json.loads(proc.stdout)
            if isinstance(raw, dict):
                raw = [raw]
            for item in raw:
                name = str(item.get("Name") or "").strip()
                app_id = str(item.get("AppID") or "").strip()
                if not name or name.startswith(".") or not app_id:
                    continue
                low = name.lower()
                if low in seen:
                    continue
                seen.add(low)
                apps.append({"name": name, "app_id": app_id, "source": "startapps"})
    except Exception:
        pass

    # 2. Desktop shortcuts (.lnk / .url)
    desktop = Path.home() / "Desktop"
    if desktop.exists():
        for p in list(desktop.glob("*.lnk")) + list(desktop.glob("*.url")):
            low = p.stem.lower()
            if low not in seen:
                seen.add(low)
                apps.append({"name": p.stem, "app_id": str(p), "source": "desktop"})

    apps.sort(key=lambda a: a["name"].lower())
    _CACHE = apps
    _CACHE_TS = time.time()
    return _CACHE


def _normalize_tr(s: str) -> str:
    s = s.lower().strip()
    # Remove Turkish possessive/accusative/dative suffixes often spoken in voice commands
    s = re.sub(r"['’](?:a|e|ı|i|u|ü|ya|ye|yı|yi|yu|yü|da|de|ta|te|na|ne)$", "", s)
    return s.strip()


def smart_launch_app(query: str) -> dict[str, Any]:
    raw = query.strip()
    norm = _normalize_tr(raw)

    # 1. Exact alias check first (instant)
    if norm in APP_ALIASES or raw.lower() in APP_ALIASES:
        res = launch_application(norm if norm in APP_ALIASES else raw)
        if res.get("ok"):
            return res

    # 2. Search complete Windows StartApps & Desktop catalog
    catalog = refresh_app_catalog()
    best: dict[str, str] | None = None

    # Exact match -> prefix match -> substring match
    for entry in catalog:
        if entry["name"].lower() == norm:
            best = entry
            break
    if not best:
        for entry in catalog:
            if entry["name"].lower().startswith(norm) and len(norm) >= 3:
                best = entry
                break
    if not best:
        for entry in catalog:
            if norm in entry["name"].lower() and len(norm) >= 3:
                best = entry
                break

    if best:
        app_id = best["app_id"]
        try:
            if best["source"] == "desktop" or app_id.startswith(("steam://", "http://", "https://")):
                os.startfile(app_id)
            else:
                subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{app_id}"], close_fds=True)
            return {
                "ok": True,
                "launched": best["name"],
                "app_id": app_id,
                "method": best["source"],
            }
        except Exception as exc:
            return {"ok": False, "error": f"'{best['name']}' başlatılamadı: {exc}"}

    # 3. Fallback to generic Win32 launcher
    return launch_application(norm or raw)


def list_installed_apps(search: str = "", limit: int = 80) -> list[dict[str, str]]:
    catalog = refresh_app_catalog()
    if not search.strip():
        return catalog[:limit]
    q = search.lower().strip()
    return [a for a in catalog if q in a["name"].lower()][:limit]
