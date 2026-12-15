# language: Python 3.14, file: backend/apex_export_voice.py, target: Windows 11
"""VECTOR-APEX One-Click Multi-Target Exporter (itch.io ZIP, Portable Win, Cloudflare Pages, Godot 4) & Live Voice Command Parser."""
from __future__ import annotations

import json
import re
import shutil
import time
import zipfile
from pathlib import Path
from typing import Any

from apex_workspace_agent import get_attached_workspace

BACKEND_DIR = Path(__file__).resolve().parent
EXPORT_OUT_DIR = BACKEND_DIR / "runtime" / "exports"
EXPORT_OUT_DIR.mkdir(parents=True, exist_ok=True)
_SKIP = {"node_modules", ".git", "__pycache__", ".venv", ".apex_snapshots"}


# ── 1. ONE-CLICK MULTI-TARGET EXPORTER ───────────────────────────────────────
def export_project_bundle(mode: str = "itch_zip", project_dir: str = "") -> dict[str, Any]:
    """Export workspace/game to itch.io ZIP, Windows portable launcher, Cloudflare Pages script, or detect Godot 4."""
    ws = get_attached_workspace()
    root = Path(project_dir).resolve() if project_dir else Path(ws.get("workspace_root") or (BACKEND_DIR / "runtime" / "voxagame_project")).resolve()
    root.mkdir(parents=True, exist_ok=True)
    m = str(mode or "itch_zip").strip().lower()
    ts = int(time.time())

    if m == "godot_detect":
        godot_bin = shutil.which("godot4") or shutil.which("godot") or ""
        return {
            "ok": True,
            "mode": "godot_detect",
            "godot_found": bool(godot_bin),
            "godot_path": godot_bin,
            "export_cmd_win": f'"{godot_bin or "godot4"}" --headless --export-release "Windows Desktop" build/game.exe',
            "export_cmd_apk": f'"{godot_bin or "godot4"}" --headless --export-release "Android" build/game.apk',
        }

    if m == "cloudflare_pages":
        script = EXPORT_OUT_DIR / f"deploy_cf_pages_{root.name}.cmd"
        script.write_text(f'@echo off\ncd /d "{root}"\nnpx wrangler pages deploy . --project-name {root.name.lower()}\n', encoding="utf-8")
        return {"ok": True, "mode": "cloudflare_pages", "script_path": str(script)}

    if m == "portable_win":
        bat = EXPORT_OUT_DIR / f"play_{root.name}.cmd"
        bat.write_text(
            f'@echo off\ncd /d "{root}"\nstart "" http://127.0.0.1:4173\npython -m http.server 4173\n',
            encoding="utf-8",
        )
        return {"ok": True, "mode": "portable_win", "launcher_path": str(bat)}

    # Default: itch.io / Offline HTML5 Playable ZIP
    zip_path = EXPORT_OUT_DIR / f"{root.name}_itch_{ts}.zip"
    file_count = 0
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for fp in root.rglob("*"):
            if not fp.is_file():
                continue
            rel = fp.relative_to(root)
            if any(part in _SKIP for part in rel.parts):
                continue
            zf.write(fp, str(rel).replace("\\", "/"))
            file_count += 1
        zf.writestr(
            "apex_export_manifest.json",
            json.dumps({"project": root.name, "exported_at": ts, "files": file_count, "mode": "itch_zip"}, indent=2),
        )
    return {"ok": True, "mode": "itch_zip", "zip_path": str(zip_path), "files": file_count, "bytes": zip_path.stat().st_size}


# ── 2. LIVE VOICE COMMAND -> GAME SCENE / CODEX ACTION PARSER ───────────────
def parse_voice_game_command(transcript: str) -> dict[str, Any]:
    """Translate natural Turkish/English voice commands into structured live game/VoxaGame/Codex patches."""
    raw = str(transcript or "").strip()
    low = raw.lower()
    if not raw:
        return {"ok": False, "error": "Ses metni bos."}

    patches: list[dict[str, Any]] = []
    if any(k in low for k in ("yağmur", "yagmur", "rain")):
        intensity = 1.0 if any(k in low for k in ("artır", "artir", "fazla", "şiddet", "more", "heavy")) else 0.35
        patches.append({"target": "weather", "action": "set_rain", "value": intensity})
    if any(k in low for k in ("gece", "night", "karanlık", "karanlik")):
        patches.append({"target": "lighting", "action": "set_time_of_day", "value": "night", "fogDensity": 0.012})
    elif any(k in low for k in ("gündüz", "gunduz", "day", "güneş", "gunes")):
        patches.append({"target": "lighting", "action": "set_time_of_day", "value": "day", "fogDensity": 0.003})
    if any(k in low for k in ("hız", "hiz", "speed", "faster", "turbo")):
        mult = 1.45 if any(k in low for k in ("artır", "artir", "hızlan", "hizlan", "faster", "turbo")) else 0.75
        patches.append({"target": "player_vehicle", "action": "multiply_speed", "value": mult})
    if any(k in low for k in ("sarsıntı", "sarsinti", "shake", "hitstop")):
        patches.append({"target": "camera_feel", "action": "enable_shake_hitstop", "value": True})
    if any(k in low for k in ("düşman", "dusman", "enemy", "zombi", "npc")):
        patches.append({"target": "spawner", "action": "adjust_enemy_count", "value": "+5"})
    if any(k in low for k in ("sis", "fog")):
        patches.append({"target": "lighting", "action": "set_fog", "value": 0.015})

    codex_goal = (
        f"Canlı sesli komut uygula: '{raw}'. "
        + (f"Hedeflenen sahne yamaları: {json.dumps(patches, ensure_ascii=False)}" if patches else "İstenen değişikliği mevcut oyun/proje dosyalarına uygula ve test et.")
    )
    return {
        "ok": True,
        "transcript": raw,
        "matched_patches": patches,
        "codex_goal": codex_goal,
    }
