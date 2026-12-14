# language: Python 3.14, file: backend/apex_polyhaven.py, target: Windows 11
"""VECTOR-APEX 0 TL PolyHaven CC0 Fetcher:
Downloads real CC0 1K HDRI (.hdr) and PBR Texture maps (Diffuse, Normal, Roughness) from PolyHaven CDN,
with local runtime disk caching and offline procedural Canvas/Pillow fallback.
"""
from __future__ import annotations

import json
import shutil
import urllib.request
from pathlib import Path
from typing import Any

from config import PROJECT_ROOT

POLYHAVEN_CACHE = PROJECT_ROOT / "runtime" / "polyhaven_cache"
POLYHAVEN_CACHE.mkdir(parents=True, exist_ok=True)

THEME_PRESETS: dict[str, dict[str, str]] = {
    "alpine": {
        "hdri": "kloofendal_48d_partly_cloudy_puresky",
        "road_tex": "asphalt_02",
        "terrain_tex": "rock_face_03",
    },
    "night_city": {
        "hdri": "rogland_clear_night",
        "road_tex": "asphalt_02",
        "terrain_tex": "concrete_wall_004",
    },
    "sunset": {
        "hdri": "syferfontein_0d_clear_puresky",
        "road_tex": "asphalt_02",
        "terrain_tex": "sandy_gravel_02",
    },
    "studio": {
        "hdri": "studio_small_09",
        "road_tex": "concrete_floor_02",
        "terrain_tex": "concrete_wall_004",
    },
}


def detect_polyhaven_theme(prompt: str) -> str:
    low = str(prompt or "").lower()
    if any(k in low for k in ("gece", "night", "neon", "cyberpunk", "yagmur", "yağmur", "rain")):
        return "night_city"
    if any(k in low for k in ("gun batimi", "gün batımı", "sunset", "col", "çöl", "sahil")):
        return "sunset"
    if any(k in low for k in ("studyo", "stüdyo", "garaj", "showroom", "indoor")):
        return "studio"
    return "alpine"


def _download_file(url: str, dst: Path, timeout: int = 20) -> bool:
    if dst.exists() and dst.stat().st_size > 10_000:
        return True
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "VECTOR-APEX-OS/24"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        if len(data) > 10_000:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
            return True
    except Exception:
        pass
    return False


def fetch_polyhaven_hdri(hdri_id: str, res: str = "1k") -> Path | None:
    dst = POLYHAVEN_CACHE / f"{hdri_id}_{res}.hdr"
    direct_url = f"https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/{res}/{hdri_id}_{res}.hdr"
    if _download_file(direct_url, dst, timeout=22):
        return dst
    return None


def fetch_polyhaven_pbr_maps(tex_id: str, res: str = "1k") -> dict[str, Path]:
    """Fetch CC0 diffuse, nor_gl, and rough JPEG maps via PolyHaven JSON API (0 TL)."""
    out: dict[str, Path] = {}
    tex_dir = POLYHAVEN_CACHE / f"{tex_id}_{res}"
    tex_dir.mkdir(parents=True, exist_ok=True)
    cached_meta = tex_dir / "files.json"
    data: dict[str, Any] = {}
    if cached_meta.exists():
        try:
            data = json.loads(cached_meta.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    if not data:
        try:
            req = urllib.request.Request(
                f"https://api.polyhaven.com/files/{tex_id}",
                headers={"User-Agent": "VECTOR-APEX-OS/24"},
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            cached_meta.write_text(json.dumps(data), encoding="utf-8")
        except Exception:
            data = {}

    for channel, out_name in (("Diffuse", "albedo.jpg"), ("nor_gl", "normal.jpg"), ("Rough", "roughness.jpg")):
        url = (((data.get(channel) or {}).get(res) or {}).get("jpg") or {}).get("url")
        if url:
            fp = tex_dir / out_name
            if _download_file(url, fp, timeout=16):
                out[channel.lower()] = fp
    return out


def prepare_project_polyhaven_pack(prompt: str, project_textures_dir: Path, theme: str = "") -> dict[str, Any]:
    chosen_theme = theme if theme in THEME_PRESETS else detect_polyhaven_theme(prompt)
    spec = THEME_PRESETS[chosen_theme]
    project_textures_dir.mkdir(parents=True, exist_ok=True)
    copied: dict[str, str] = {}

    hdr = fetch_polyhaven_hdri(spec["hdri"], "1k")
    if hdr and hdr.exists():
        dst_hdr = project_textures_dir / hdr.name
        shutil.copy2(hdr, dst_hdr)
        copied["hdri"] = f"./textures/{dst_hdr.name}"

    road_maps = fetch_polyhaven_pbr_maps(spec["road_tex"], "1k")
    for ch, src in road_maps.items():
        dst_tex = project_textures_dir / f"{spec['road_tex']}_{src.name}"
        shutil.copy2(src, dst_tex)
        copied[f"road_{ch}"] = f"./textures/{dst_tex.name}"

    return {
        "ok": True,
        "theme": chosen_theme,
        "hdri_id": spec["hdri"],
        "road_tex": spec["road_tex"],
        "files": copied,
        "offline_fallback": len(copied) == 0,
    }
