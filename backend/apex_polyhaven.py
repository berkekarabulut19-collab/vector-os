# language: Python 3.14, file: backend/apex_polyhaven.py, target: Windows 11
"""VECTOR-APEX 0 TL PolyHaven & AmbientCG CC0 Fetcher:
Downloads real CC0 1K/2K HDRIs (.hdr) from PolyHaven CDN and scanned PBR maps
(Color, NormalGL, Roughness, AmbientOcclusion) from PolyHaven & AmbientCG v2 API,
with local runtime disk caching and non-blocking offline fallback.
"""
from __future__ import annotations

import io
import json
import shutil
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from config import PROJECT_ROOT

POLYHAVEN_CACHE = PROJECT_ROOT / "runtime" / "polyhaven_cache"
AMBIENTCG_CACHE = PROJECT_ROOT / "runtime" / "ambientcg_cache"
POLYHAVEN_CACHE.mkdir(parents=True, exist_ok=True)
AMBIENTCG_CACHE.mkdir(parents=True, exist_ok=True)

AMBIENTCG_QUERY_MAP: dict[str, str] = {
    "wet_asphalt": "Asphalt",
    "ancient_stone": "Rock",
    "forest_moss": "Forest Ground",
    "brushed_metal": "Brushed Metal",
    "tactical_fabric": "Fabric",
    "carbon_fiber": "Metal Plates",
    "cyber_neon_grid": "Diamond Plate",
    "alcantara": "Leather",
}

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


def fetch_ambientcg_pbr_maps(material_kind: str, res: str = "1K-JPG", timeout: int = 8) -> dict[str, Path]:
    """Query ambientCG v2 CC0 API and unpack Color/NormalGL/Roughness/AO into cache (0 TL)."""
    kind = str(material_kind or "wet_asphalt").lower().strip()
    cache_dir = AMBIENTCG_CACHE / f"{kind}_{res}"
    expected = {
        "albedo": cache_dir / "albedo.jpg",
        "normal": cache_dir / "normal.jpg",
        "roughness": cache_dir / "roughness.jpg",
        "ao": cache_dir / "ao.jpg",
    }
    if expected["albedo"].exists() and expected["normal"].exists():
        return {k: p for k, p in expected.items() if p.exists()}

    query = AMBIENTCG_QUERY_MAP.get(kind, kind.replace("_", " "))
    api_url = (
        f"https://ambientcg.com/api/v2/full_json?q={urllib.parse.quote(query)}"
        "&limit=2&type=Material&include=downloadData"
    )
    try:
        req = urllib.request.Request(api_url, headers={"User-Agent": "VECTOR-APEX-OS/25"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        assets = payload.get("foundAssets") or []
        dl_url = ""
        for asset in assets:
            downloads = (
                (((asset.get("downloadFolders") or {}).get("default") or {}).get("downloadFiletypeCategories") or {})
                .get("zip", {})
                .get("downloads", [])
            )
            for item in downloads:
                if str(item.get("attribute") or "").upper() == res.upper() and item.get("downloadLink"):
                    dl_url = str(item["downloadLink"])
                    break
            if dl_url:
                break
        if not dl_url:
            return {}
        dl_req = urllib.request.Request(dl_url, headers={"User-Agent": "VECTOR-APEX-OS/25"})
        with urllib.request.urlopen(dl_req, timeout=max(timeout, 12)) as zresp:
            raw_zip = zresp.read()
        cache_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(raw_zip)) as zf:
            for member in zf.namelist():
                low = member.lower()
                target = None
                if "_color." in low:
                    target = expected["albedo"]
                elif "_normalgl." in low:
                    target = expected["normal"]
                elif "_roughness." in low:
                    target = expected["roughness"]
                elif "_ambientocclusion." in low or "_ao." in low:
                    target = expected["ao"]
                if target:
                    target.write_bytes(zf.read(member))
        return {k: p for k, p in expected.items() if p.exists()}
    except Exception:
        return {}


def overlay_cc0_scans_onto_project(materials: list[str], textures_root: Path, theme: str = "") -> dict[str, Any]:
    """Enrich generated <textures_root>/<mat>/ folders with CC0 ambientCG/PolyHaven scans when reachable."""
    root = Path(textures_root)
    enriched: dict[str, list[str]] = {}
    for mat in (materials or [])[:4]:
        k = str(mat or "").lower().strip()
        if not k or k == "skin_organic" or k == "cyber_neon_grid":
            continue
        maps = fetch_ambientcg_pbr_maps(k, res="1K-JPG", timeout=6)
        if not maps:
            continue
        dst_dir = root / k
        dst_dir.mkdir(parents=True, exist_ok=True)
        copied_keys: list[str] = []
        for ch, src in maps.items():
            dst_png = dst_dir / f"{ch}.png"
            try:
                from PIL import Image
                Image.open(src).convert("RGB" if ch in ("albedo", "normal") else "L").save(dst_png, format="PNG")
                copied_keys.append(dst_png.name)
            except Exception:
                try:
                    shutil.copy2(src, dst_dir / f"{ch}.jpg")
                    copied_keys.append(f"{ch}.jpg")
                except Exception:
                    pass
        if copied_keys:
            enriched[k] = copied_keys
    poly = prepare_project_polyhaven_pack(theme or "night rain road", root / "polyhaven", theme=theme)
    return {"ok": True, "cc0_enriched": enriched, "polyhaven": poly}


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
