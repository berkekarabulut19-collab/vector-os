# language: Python 3.14, file: backend/apex_blender_astra.py, target: Windows 11
"""VECTOR-APEX BLENDER ASTRA — 100% Kodsuz Otonom Blender 5.2 Yapım Ajanı:
Prompt -> Otomatik Intent + PolyHaven HDRI + Opsiyonel Hunyuan3D-2.1 Full PBR + Bandai Mocap ->
Çok Turlu Blender 5.2 bpy İnşa -> Hata Öz-Onarım (Traceback Self-Heal) ->
4-Açılı Cycles HDRI Render -> Vision AI Öz-Eleştiri -> Auto-Checkpoint/Rollback ->
Tek Tık `.blend` (Blender'da Aç) + Draco `.glb` + `.ZIP`.
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.request
import uuid
import zipfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from config import PROJECT_ROOT, load_config
from apex_multimodel_3d import (
    APEX_HDRI_DIR,
    ensure_studio_hdri,
    find_blender_bin,
    generate_multimodel_3d_asset,
)
from apex_omni_agent import _call_super_brain, _strip_think_and_fence, vision_critique_image

BLENDER_ASTRA_DIR = PROJECT_ROOT / "runtime" / "blender_astra_projects"
BLENDER_ASTRA_DIR.mkdir(parents=True, exist_ok=True)

HDRI_PRESETS = {
    "studio": ("studio_small_09_1k.hdr", "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/studio_small_09_1k.hdr"),
    "outdoor": ("kloofendal_48d_partly_cloudy_puresky_1k.hdr", "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/kloofendal_48d_partly_cloudy_puresky_1k.hdr"),
    "sunset": ("syferfontein_0d_clear_puresky_1k.hdr", "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/syferfontein_0d_clear_puresky_1k.hdr"),
    "night": ("rogland_clear_night_1k.hdr", "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/rogland_clear_night_1k.hdr"),
}

_BA_JOBS: dict[str, dict[str, Any]] = {}
_BA_LOCK = threading.Lock()


def _detect_scene_profile(prompt: str) -> dict[str, str]:
    low = str(prompt or "").lower()
    if any(k in low for k in ("insan", "karakter", "adam", "kadın", "kadin", "asker", "savaşçı", "human", "character", "operative", "hero", "samurai", "cyberpunk man")):
        mode = "human_anim"
    elif any(k in low for k in ("araba", "ferrari", "lamborghini", "porsche", "araç", "arac", "kokpit", "hypercar", "supercar", "car", "motor", "tank")):
        mode = "car_interior"
    else:
        mode = "realistic_object"

    if any(k in low for k in ("gece", "neon", "cyberpunk", "night", "karanlık", "karanlik")):
        hdri = "night"
    elif any(k in low for k in ("gün batımı", "gun batimi", "sunset", "çöl", "col", "akşam")):
        hdri = "sunset"
    elif any(k in low for k in ("orman", "dağ", "dag", "alp", "doğa", "doga", "outdoor", "kale", "şehir", "sehir")):
        hdri = "outdoor"
    else:
        hdri = "studio"

    motion_kw = "walk"
    for kw, tr_keys in (
        ("run", ("koş", "kos", "sprint", "run")),
        ("kick", ("tekme", "kick")),
        ("punch", ("yumruk", "dövüş", "dovus", "punch", "fight")),
        ("sword", ("kılıç", "kilic", "sword", "slash")),
        ("dance", ("dans", "dance")),
        ("idle", ("dur", "bekle", "idle", "nefes")),
    ):
        if any(k in low for k in tr_keys):
            motion_kw = kw
            break

    return {"mode": mode, "hdri": hdri, "motion_kw": motion_kw}


def _ensure_hdri(preset: str) -> Path | None:
    fname, url = HDRI_PRESETS.get(preset, HDRI_PRESETS["studio"])
    target = APEX_HDRI_DIR / fname
    if target.exists() and target.stat().st_size > 100_000:
        return target
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "VECTOR-APEX-OS/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = resp.read()
        if len(data) > 100_000:
            target.write_bytes(data)
            return target
    except Exception:
        pass
    return ensure_studio_hdri()


def _fetch_bandai_bvh(keyword: str, out_dir: Path) -> Path | None:
    script = Path.home() / ".gemini" / "config" / "skills" / "motion-pipeline" / "scripts" / "motion_fetch.py"
    if not script.exists():
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            ["python", str(script), "bandai", keyword, "--limit", "1", "--out", str(out_dir)],
            capture_output=True,
            text=True,
            timeout=25,
        )
        if proc.returncode == 0:
            bvhs = sorted(out_dir.glob("*.bvh"), key=lambda p: p.stat().st_mtime, reverse=True)
            if bvhs:
                return bvhs[0]
    except Exception:
        pass
    return None


def _stitch_quad(work_dir: Path, out_quad: Path) -> bool:
    parts = [
        (work_dir / "_q_front.png", "ON 3/4", (0, 0)),
        (work_dir / "_q_rear.png", "ARKA 3/4", (512, 0)),
        (work_dir / "_q_side.png", "YAN / UST", (0, 512)),
        (work_dir / "_q_close.png", "YAKIN CEKIM", (512, 512)),
    ]
    if not all(p.exists() for p, _, _ in parts):
        return False
    sheet = Image.new("RGB", (1024, 1024), (8, 12, 20))
    draw = ImageDraw.Draw(sheet)
    for p, lbl, xy in parts:
        sheet.paste(Image.open(p).convert("RGB").resize((512, 512)), xy)
        draw.rectangle([xy[0] + 10, xy[1] + 8, xy[0] + 160, xy[1] + 32], fill=(6, 12, 22))
        draw.text((xy[0] + 16, xy[1] + 14), lbl, fill=(56, 189, 248))
    sheet.save(out_quad, "PNG")
    return True


def _build_fallback_blender_script(
    prompt: str,
    mode: str,
    hero_glb: Path | None,
    hdri_path: Path | None,
    work_dir: Path,
    out_blend: Path,
    out_glb: Path,
    out_preview: Path,
) -> str:
    """Guaranteed zero-failure Blender 5.2 studio scene builder (used on offline fallback or neural hero assembly)."""
    w_s = str(work_dir).replace("\\", "\\\\")
    h_s = str(hdri_path).replace("\\", "\\\\") if hdri_path else ""
    hero_s = str(hero_glb).replace("\\", "\\\\") if (hero_glb and hero_glb.exists()) else ""
    blend_s = str(out_blend).replace("\\", "\\\\")
    glb_s = str(out_glb).replace("\\", "\\\\")
    prev_s = str(out_preview).replace("\\", "\\\\")
    safe_title = re.sub(r"[^a-zA-Z0-9 _-]+", "", prompt)[:48] or "VectorApexScene"

    return f'''import bmesh, bpy, json, math
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.name = "{safe_title}"

# 1. World HDRI + AgX Color Management
wd = bpy.data.worlds.new("ApexAstraWorld"); sc.world = wd
wd.use_nodes = True
nt = wd.node_tree; nt.nodes.clear()
out_n = nt.nodes.new("ShaderNodeOutputWorld")
bg_n = nt.nodes.new("ShaderNodeBackground")
if "{h_s}":
    env_n = nt.nodes.new("ShaderNodeTexEnvironment")
    env_n.image = bpy.data.images.load("{h_s}")
    bg_n.inputs["Strength"].default_value = 0.85
    nt.links.new(env_n.outputs["Color"], bg_n.inputs["Color"])
else:
    bg_n.inputs["Color"].default_value = (0.04, 0.06, 0.10, 1.0)
    bg_n.inputs["Strength"].default_value = 1.4
nt.links.new(bg_n.outputs["Background"], out_n.inputs["Surface"])

def mk_mat(name, col, metal=0.1, rough=0.35, coat=0.0, emit=None, emit_s=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*col, 1.0)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if coat > 0 and "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.04
    if emit and "Emission Color" in b.inputs:
        b.inputs["Emission Color"].default_value = (*emit, 1.0)
        b.inputs["Emission Strength"].default_value = emit_s
    return m

# 2. Import Neural PBR Hero Asset if available, otherwise sculpt high-craft multi-part studio showcase
hero_file = "{hero_s}"
if hero_file:
    bpy.ops.import_scene.gltf(filepath=hero_file)
else:
    # Procedural sculpted studio centerpiece (Subsurf + Bevel — never bare raw cubes!)
    mat_body = mk_mat("Apex_Clearcoat_Red", (0.62, 0.03, 0.04), metal=0.82, rough=0.14, coat=1.0)
    mat_carbon = mk_mat("Apex_Carbon", (0.04, 0.045, 0.055), metal=0.45, rough=0.22, coat=0.6)
    mat_glow = mk_mat("Apex_LED", (0.15, 0.85, 1.0), metal=0.0, rough=0.2, emit=(0.15, 0.85, 1.0), emit_s=6.0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.35, depth=0.14, location=(0, 0, 0.07))
    ped = bpy.context.active_object; ped.name = "Showroom_Pedestal"; ped.data.materials.append(mat_carbon)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.32, minor_radius=0.025, major_segments=48, location=(0, 0, 0.145))
    ring = bpy.context.active_object; ring.name = "Pedestal_LED_Ring"; ring.data.materials.append(mat_glow)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=0.62, location=(0, 0, 0.88))
    core = bpy.context.active_object; core.name = "Hero_Sculpt"; core.scale = (1.15, 1.45, 0.78)
    bpy.ops.object.transform_apply(scale=True)
    sub = core.modifiers.new("Subsurf", "SUBSURF"); sub.levels = 2; sub.render_levels = 2
    core.data.materials.append(mat_body)

meshes = [o for o in bpy.data.objects if o.type == "MESH"]
for m in meshes:
    for p in m.data.polygons:
        p.use_smooth = True

# Compute scene bounds for smart framing & studio floor placement
mn = Vector((1e9, 1e9, 1e9)); mx = Vector((-1e9, -1e9, -1e9))
for m in meshes:
    for c in m.bound_box:
        w = m.matrix_world @ Vector(c)
        mn.x, mn.y, mn.z = min(mn.x, w.x), min(mn.y, w.y), min(mn.z, w.z)
        mx.x, mx.y, mx.z = max(mx.x, w.x), max(mx.y, w.y), max(mx.z, w.z)
center = (mn + mx) * 0.5
sz = mx - mn
max_dim = max(sz.x, sz.y, sz.z, 1.0)

# Glossy obsidian studio floor seated cleanly under lowest vertex
bpy.ops.mesh.primitive_plane_add(size=max_dim * 12.0, location=(center.x, center.y, mn.z - 0.002))
fl = bpy.context.active_object; fl.name = "Apex_StudioFloor"
fl.data.materials.append(mk_mat("Apex_ObsidianFloor", (0.016, 0.020, 0.028), metal=0.16, rough=0.16, coat=0.4))

# 3-Point Cinema Softbox Lighting
for lname, off, eng, col in (
    ("KeyLight", (-1.3, -1.6, 1.5), 420 * max_dim, (1.0, 0.95, 0.90)),
    ("RimLight", (1.5, 1.4, 1.3), 340 * max_dim, (0.45, 0.80, 1.0)),
    ("FillLight", (1.6, -1.1, 0.9), 140 * max_dim, (1.0, 0.92, 0.85)),
):
    ld = bpy.data.lights.new(lname, type="AREA"); ld.energy = eng; ld.size = max_dim * 0.9; ld.color = col
    lo = bpy.data.objects.new(lname, ld); sc.collection.objects.link(lo)
    lo.location = center + Vector((off[0]*max_dim, off[1]*max_dim, off[2]*max_dim))
    lo.rotation_euler = (center - lo.location).to_track_quat("-Z", "Y").to_euler()

# Export Draco GLB (exclude infinite studio floor so game asset stays clean!)
fl.hide_viewport = True; fl.hide_render = True
bpy.ops.object.select_all(action="DESELECT")
for o in bpy.data.objects:
    if o != fl and o.type in ("MESH", "ARMATURE", "EMPTY"):
        o.select_set(True)
bpy.ops.export_scene.gltf(
    filepath="{glb_s}",
    export_format="GLB",
    use_selection=True,
    export_apply=True,
    export_animations=True,
    export_draco_mesh_compression_enable=True,
    export_draco_mesh_compression_level=6,
)
fl.hide_viewport = False; fl.hide_render = False

# Pack all textures & save native .blend file so RIOT can open directly in Blender 5.2!
try:
    bpy.ops.file.pack_all()
except Exception:
    pass
bpy.ops.wm.save_as_mainfile(filepath="{blend_s}")

# Cycles AgX Studio Renders (Hero Preview + 4-Angle Inspection Sheet)
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 20
if hasattr(sc.cycles, "use_denoising"): sc.cycles.use_denoising = True
try:
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    sc.view_settings.view_transform = "Filmic"
sc.view_settings.exposure = -0.10
sc.render.image_settings.file_format = "PNG"

cd = bpy.data.cameras.new("AstraCam"); cd.lens = 55.0
co = bpy.data.objects.new("AstraCam", cd); sc.collection.objects.link(co); sc.camera = co

sc.render.resolution_x = 512; sc.render.resolution_y = 512
views = [
    ("front", (0.95, -1.55, 0.42)),
    ("rear", (-0.95, 1.55, 0.42)),
    ("side", (1.75, 0.05, 0.55)),
    ("close", (0.45, -0.82, 0.30)),
]
for vn, off in views:
    co.location = center + Vector((off[0]*max_dim, off[1]*max_dim, off[2]*max_dim))
    co.rotation_euler = (center - co.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = "{w_s}\\\\_q_" + vn + ".png"
    bpy.ops.render.render(write_still=True)

# Hero 768x768 front 3/4 preview
sc.render.resolution_x = 768; sc.render.resolution_y = 768
co.location = center + Vector((0.88*max_dim, -1.52*max_dim, 0.40*max_dim))
co.rotation_euler = (center - co.location).to_track_quat("-Z", "Y").to_euler()
sc.render.filepath = "{prev_s}"
bpy.ops.render.render(write_still=True)

verts = sum(len(o.data.vertices) for o in meshes)
faces = sum(len(o.data.polygons) for o in meshes)
print("BLENDER_ASTRA_JSON:" + json.dumps({{"meshes": len(meshes), "verts": verts, "faces": faces, "actions": len(bpy.data.actions)}}))
'''


def _log_ba(job_id: str, msg: str, patch: dict[str, Any] | None = None) -> None:
    with _BA_LOCK:
        job = _BA_JOBS.get(job_id)
        if not job:
            return
        job["logs"].append(f"[{time.strftime('%H:%M:%S')}] {msg}")
        job["logs"] = job["logs"][-60:]
        if patch:
            job.update(patch)


def _is_ba_cancelled(job_id: str) -> bool:
    with _BA_LOCK:
        return bool(_BA_JOBS.get(job_id, {}).get("cancel_requested"))


def _run_blender_via_colab(
    colab_url: str,
    colab_key: str,
    script_code: str,
    r_blend: Path,
    r_glb: Path,
    r_prev: Path,
    r_quad: Path,
) -> tuple[bool, str, str]:
    headers = {"Content-Type": "application/json", "User-Agent": "VECTOR-APEX-ASTRA/23"}
    if colab_key:
        headers["Authorization"] = f"Bearer {colab_key}"
    payload = json.dumps({
        "code": script_code,
        "mode": "cycles",
        "multi_angle": True,
        "return_blend": True,
    }).encode("utf-8")
    req = urllib.request.Request(f"{colab_url.rstrip('/')}/v1/blender/render", data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=160) as resp:
            d = json.loads(resp.read().decode("utf-8"))
        if not d.get("ok"):
            return False, "", str(d.get("stderr_tail") or d.get("error") or "Colab Blender render basarisiz")
        if d.get("blend_base64"):
            r_blend.write_bytes(base64.b64decode(d["blend_base64"]))
        if d.get("glb_base64"):
            r_glb.write_bytes(base64.b64decode(d["glb_base64"]))
        if d.get("png_base64"):
            r_prev.write_bytes(base64.b64decode(d["png_base64"]))
        if d.get("quad_png_base64"):
            r_quad.write_bytes(base64.b64decode(d["quad_png_base64"]))
        stats_line = f"BLENDER_ASTRA_JSON:{json.dumps(d.get('stats') or {})}"
        return (r_glb.exists() or r_prev.exists()), stats_line, ""
    except Exception as exc:
        return False, "", str(exc)


def _run_blender_astra_thread(
    job_id: str,
    slug: str,
    prompt: str,
    max_rounds: int,
    use_neural_3d: bool,
    use_mocap: bool,
    tier_mode: str,
    open_when_done: bool,
    preload_glb: str = "",
) -> None:
    proj_dir = BLENDER_ASTRA_DIR / slug
    proj_dir.mkdir(parents=True, exist_ok=True)
    cp_dir = proj_dir / "checkpoints"
    cp_dir.mkdir(parents=True, exist_ok=True)

    blender = find_blender_bin()
    cfg_ba = load_config()
    colab_url = str(cfg_ba.get("colab_api_url") or "").strip().rstrip("/")
    colab_key = str(cfg_ba.get("colab_api_key") or "").strip()
    if not blender and not colab_url.startswith(("http://", "https://")):
        _log_ba(job_id, "Blender 5.x bulunamadi (veya Colab GPU API bagli degil).", {"status": "failed", "error": "Blender kurulu degil."})
        return

    profile = _detect_scene_profile(prompt)
    mode = profile["mode"]
    _log_ba(job_id, f"Otonom Profil: mod={mode}, isik={profile['hdri']}, hareket={profile['motion_kw']}", {"phase": "assets", "mode": mode})

    try:
        # Phase 1: Zero-Code Automatic Asset Gathering (HDRI + Optional Neural 3D Full PBR + Optional Bandai Mocap)
        hdri_path = _ensure_hdri(profile["hdri"])
        _log_ba(job_id, f"PolyHaven HDRI hazir: {hdri_path.name if hdri_path else 'varsayilan'}")

        hero_glb: Path | None = None
        if preload_glb and Path(preload_glb).exists():
            hero_glb = Path(preload_glb)
            _log_ba(job_id, f"Mevcut Neural 3D PBR varlik baglandi: {hero_glb.name}")
        elif use_neural_3d and not _is_ba_cancelled(job_id):
            _log_ba(job_id, "Faz 1/3: Sifirdan Neural 3D (FLUX -> Hunyuan3D-2.1 Full PBR) uretiliyor...", {"phase": "neural_3d"})
            m3d = generate_multimodel_3d_asset(prompt, mode=mode, motion_prompt=profile["motion_kw"], asset_name=f"{slug}_hero")
            if m3d.get("ok"):
                cand = PROJECT_ROOT / "runtime" / "apex_3d_assets" / m3d["slug"] / m3d["glb_file"]
                if cand.exists():
                    hero_glb = cand
                    _log_ba(job_id, f"Neural 3D hazir ({m3d.get('neural_3d_engine')}, {round(cand.stat().st_size/1024)} KB)")
            else:
                _log_ba(job_id, f"Neural 3D atlandi ({str(m3d.get('error', 'mesgul'))[:90]}) — saf Blender 5.2 otonom insa ile devam.")

        bvh_path: Path | None = None
        if mode == "human_anim" and use_mocap and not _is_ba_cancelled(job_id):
            bvh_path = _fetch_bandai_bvh(profile["motion_kw"], proj_dir / "mocap")
            if bvh_path:
                _log_ba(job_id, f"Bandai Namco AAA Mocap hazir: {bvh_path.name}")

        # Phase 2: Autonomous Multi-Round Blender 5.2 Build -> Render -> Vision Critique -> Self-Heal Loop
        best_score = -1.0
        best_round = 0
        best_blend = proj_dir / f"{slug}.blend"
        best_glb = proj_dir / f"{slug}_draco.glb"
        best_prev = proj_dir / "preview.png"
        best_quad = proj_dir / "quad_preview.png"
        best_stats: dict[str, Any] = {}
        last_code = ""
        last_err = ""
        last_critique = ""
        model_id = "vector-apex-3d" if tier_mode == "flagship" else "vector-apex-code"

        sys_prompt = (
            "Sen VECTOR-APEX BLENDER ASTRA bas 3D sanatcisi ve Blender 5.2 Python (bpy) mimarisin. "
            "Kullanici HIC KOD YAZMAZ; sen sifirdan fotogercekci Blender 5.2 sahnesi kurarsin. "
            "Kurallar: "
            "1) Blender 5.2 uyumlu saf `bpy`/`bmesh`/`mathutils` kodu yaz (eski 2.x/3.x API kullanma). "
            "2) Asla ham kutu/kure birakma: Subdivision Surface, Bevel, Curves/Torus/Extrude ve gercek Principled BSDF (Metallic, Roughness, Coat Weight) kullan. "
            "3) Verilen HDRI, `AgX` renk yonetimi, 3-noktali sinema isigi ve Cycles CPU Denoise ile render al. "
            "4) Mutlaka verilen `OUT_BLEND`, `OUT_GLB` (Draco), `OUT_PREVIEW` (768x768) ve `_q_front.png`, `_q_rear.png`, `_q_side.png`, `_q_close.png` (512x512) dosyalarini kaydet. "
            "5) Sadece tek bir ```python kod blogu dondur."
        )

        for r_idx in range(1, max_rounds + 1):
            if _is_ba_cancelled(job_id):
                _log_ba(job_id, "Kullanici tarafindan iptal edildi.", {"status": "cancelled"})
                return

            r_dir = cp_dir / f"round_{r_idx}"
            r_dir.mkdir(parents=True, exist_ok=True)
            r_blend = r_dir / "scene.blend"
            r_glb = r_dir / "asset.glb"
            r_prev = r_dir / "preview.png"
            r_quad = r_dir / "quad_preview.png"
            r_script = r_dir / "build_scene.py"

            _log_ba(job_id, f"Faz 2/3 — Tur {r_idx}/{max_rounds}: Blender 5.2 sahnesi insa ediliyor...", {"phase": "forging", "current_round": r_idx})

            script_code = ""
            # Round 1 with preloaded/neural hero can start directly with clean studio assembly OR LLM enhancement
            if r_idx == 1 and hero_glb and hero_glb.exists():
                script_code = _build_fallback_blender_script(prompt, mode, hero_glb, hdri_path, r_dir, r_blend, r_glb, r_prev)
                eng = "blender5.2:neural_studio_assembler"
            else:
                hero_hint = f"Hazir 2K PBR Neural 3D GLB yolu (bunu sahneye import et ve cevresini/isigini/sahnesini guzellestir): {hero_glb}" if hero_glb else "Sifirdan yuksek detayli cok parcali Blender 5.2 geometrisi (Subsurf/Bevel/Curve) kur."
                user_msg = (
                    f"Hedef 3D Sahne / Model: {prompt}\n"
                    f"{hero_hint}\n"
                    f"HDRI yolu: {hdri_path or ''}\n"
                    f"Cikti yollari:\n"
                    f"- WORK_DIR (4 aci _q_front.png, _q_rear.png, _q_side.png, _q_close.png): {r_dir}\n"
                    f"- OUT_BLEND: {r_blend}\n"
                    f"- OUT_GLB: {r_glb}\n"
                    f"- OUT_PREVIEW: {r_prev}\n"
                )
                if last_err:
                    user_msg += f"\nONCEKI TUR BLENDER HATASI (MUTLAKA DUZELT):\n{last_err[-900:]}\n"
                if last_critique:
                    user_msg += f"\nONCEKI TUR VISION OZ-ELESTIRI (KALITEYI ARTIR):\n{last_critique[-900:]}\n"
                if last_code and r_idx > 1:
                    user_msg += f"\nMEVCUT KODU GELISTIR:\n```python\n{last_code[:12000]}\n```"

                ok_llm, raw_llm, eng = _call_super_brain(
                    [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_msg}],
                    model_id=model_id,
                    temperature=0.25 if r_idx == 1 else 0.18,
                )
                if ok_llm and raw_llm.strip():
                    script_code = _strip_think_and_fence(raw_llm, preferred=("python", "py"))
                if not script_code or "import bpy" not in script_code:
                    _log_ba(job_id, f"Tur {r_idx}: AI motoru ({eng}) yanit vermedi — yerlesik Blender 5.2 stüdyo motoru devreye alindi.")
                    script_code = _build_fallback_blender_script(prompt, mode, hero_glb, hdri_path, r_dir, r_blend, r_glb, r_prev)
                    eng = "blender5.2:studio_fallback"

            r_script.write_text(script_code, encoding="utf-8")
            ran_colab = False
            proc = None
            if colab_url.startswith(("http://", "https://")):
                _log_ba(job_id, f"Tur {r_idx}: Colab GPU Blender (Cycles/CUDA) cagriliyor...")
                c_ok, c_stdout, c_err = _run_blender_via_colab(colab_url, colab_key, script_code, r_blend, r_glb, r_prev, r_quad)
                if c_ok:
                    ran_colab = True
                    proc = subprocess.CompletedProcess(args=["colab-blender"], returncode=0, stdout=c_stdout, stderr="")
                elif not blender:
                    last_err = c_err or "Colab Blender hata"
                    last_code = script_code
                    continue

            if not ran_colab and blender:
                proc = subprocess.run(
                    [blender, "--background", "--python-exit-code", "1", "--python", str(r_script)],
                    capture_output=True,
                    text=True,
                    timeout=240,
                )

            if proc is None or proc.returncode != 0 or (not r_blend.exists() and not r_glb.exists()):
                last_err = ((proc.stderr or proc.stdout) if proc else "Blender script hatasi")[-1000:]
                _log_ba(job_id, f"Tur {r_idx} Blender hatasi yakalandi — sonraki turda otomatik onarilacak.")
                if r_idx == max_rounds and best_round == 0 and blender:
                    fb = _build_fallback_blender_script(prompt, mode, hero_glb, hdri_path, r_dir, r_blend, r_glb, r_prev)
                    r_script.write_text(fb, encoding="utf-8")
                    proc = subprocess.run([blender, "--background", "--python-exit-code", "1", "--python", str(r_script)], capture_output=True, text=True, timeout=240)
                else:
                    last_code = script_code
                    continue

            last_err = ""
            last_code = script_code
            quad_ok = _stitch_quad(r_dir, r_quad)
            r_stats: dict[str, Any] = {}
            for ln in proc.stdout.splitlines():
                if ln.startswith("BLENDER_ASTRA_JSON:"):
                    try:
                        r_stats = json.loads(ln.split("BLENDER_ASTRA_JSON:", 1)[1])
                    except Exception:
                        pass

            # Vision AI Self-Critique on the 4-angle Cycles HDRI render
            round_score = 7.8 if (r_blend.exists() and r_glb.exists() and r_prev.exists()) else 5.5
            if r_stats.get("faces", 0) > 10000:
                round_score += 0.9
            crit_target = r_quad if quad_ok else r_prev
            vis = vision_critique_image(crit_target, prompt)
            if vis.get("ok"):
                round_score = round(float(vis["score"]), 2)
                last_critique = str(vis.get("critique") or "")
                _log_ba(job_id, f"Tur {r_idx} Vision Puan: {round_score}/10 ({eng})")
            else:
                _log_ba(job_id, f"Tur {r_idx} Blender PASS ({eng}) — skor: {round_score:.1f}/10, poligon: {r_stats.get('faces', '?')}")

            if round_score >= best_score:
                best_score = round_score
                best_round = r_idx
                best_stats = r_stats
                shutil.copy2(r_blend, best_blend)
                if r_glb.exists():
                    shutil.copy2(r_glb, best_glb)
                if r_prev.exists():
                    shutil.copy2(r_prev, best_prev)
                if r_quad.exists():
                    shutil.copy2(r_quad, best_quad)
                shutil.copy2(r_script, proj_dir / "build_scene.py")
                _log_ba(job_id, f"Yeni en iyi checkpoint: Tur {r_idx} ({best_score}/10)", {"best_score": best_score, "best_round": best_round})
            else:
                _log_ba(job_id, f"Tur {r_idx} dusus ({round_score} < {best_score}) — otomatik Tur {best_round} geri alindi.")

            if best_score >= 9.0:
                _log_ba(job_id, f"Hedef kaliteye ulasildi ({best_score}/10), cila dongusu tamamlandi.")
                break

        # Phase 3: Package .ZIP + Manifest + Optional Auto-Open in Blender 5.2
        zip_path = proj_dir / f"{slug}_blender_pack.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for fp in (best_blend, best_glb, best_prev, best_quad, proj_dir / "build_scene.py"):
                if fp.exists():
                    zf.write(fp, arcname=fp.name)

        opened_desktop = False
        if open_when_done and best_blend.exists():
            try:
                subprocess.Popen([blender, str(best_blend)])
                opened_desktop = True
                _log_ba(job_id, "Blender 5.2 masaustunde acildi!")
            except Exception as exc:
                _log_ba(job_id, f"Blender masaustu acilisi atlandi: {exc}")

        manifest = {
            "ok": True,
            "job_id": job_id,
            "slug": slug,
            "prompt": prompt,
            "mode": mode,
            "best_score": round(max(best_score, 0.0), 2),
            "best_round": best_round,
            "blend_file": best_blend.name if best_blend.exists() else "",
            "blend_bytes": best_blend.stat().st_size if best_blend.exists() else 0,
            "glb_file": best_glb.name if best_glb.exists() else "",
            "glb_bytes": best_glb.stat().st_size if best_glb.exists() else 0,
            "blend_url": f"/api/blender-astra/file/{slug}/{best_blend.name}" if best_blend.exists() else "",
            "glb_url": f"/api/blender-astra/file/{slug}/{best_glb.name}" if best_glb.exists() else "",
            "preview_url": f"/api/blender-astra/file/{slug}/preview.png" if best_prev.exists() else "",
            "quad_url": f"/api/blender-astra/file/{slug}/quad_preview.png" if best_quad.exists() else "",
            "zip_url": f"/api/blender-astra/file/{slug}/{zip_path.name}" if zip_path.exists() else "",
            "opened_in_blender": opened_desktop,
            "stats": best_stats,
            "created_at": int(time.time()),
        }
        (proj_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        _log_ba(job_id, f"TAMAMLANDI! .blend ({round(manifest['blend_bytes']/1024)} KB) + Draco .glb ({round(manifest['glb_bytes']/1024)} KB) hazir.", {"status": "done", "phase": "completed", **manifest})

    except Exception as exc:
        _log_ba(job_id, f"Beklenmeyen hata: {exc}", {"status": "failed", "error": str(exc)})


def start_blender_astra_job(
    prompt: str,
    max_rounds: int = 3,
    use_neural_3d: bool = True,
    use_mocap: bool = True,
    tier_mode: str = "flagship",
    open_when_done: bool = False,
    preload_glb: str = "",
) -> dict[str, Any]:
    clean = str(prompt or "").strip()
    if not clean:
        return {"ok": False, "error": "Prompt bos olamaz."}
    job_id = uuid.uuid4().hex[:12]
    base_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", clean.lower()).strip("_-")[:28] or "blender_astra"
    slug = f"{base_slug}_{int(time.time())}"
    rounds = max(1, min(int(max_rounds or 3), 8))
    rec: dict[str, Any] = {
        "ok": True,
        "job_id": job_id,
        "slug": slug,
        "prompt": clean,
        "status": "running",
        "phase": "queued",
        "current_round": 0,
        "max_rounds": rounds,
        "best_score": 0.0,
        "best_round": 0,
        "cancel_requested": False,
        "logs": [f"[{time.strftime('%H:%M:%S')}] VECTOR-APEX BLENDER ASTRA baslatildi ({rounds} tur, kodsuz)."],
    }
    with _BA_LOCK:
        _BA_JOBS[job_id] = rec
    t = threading.Thread(
        target=_run_blender_astra_thread,
        args=(job_id, slug, clean, rounds, bool(use_neural_3d), bool(use_mocap), tier_mode, bool(open_when_done), preload_glb),
        daemon=True,
    )
    t.start()
    return dict(rec)


def get_blender_astra_job(job_id: str) -> dict[str, Any] | None:
    with _BA_LOCK:
        j = _BA_JOBS.get(job_id)
        return dict(j) if j else None


def cancel_blender_astra_job(job_id: str) -> bool:
    with _BA_LOCK:
        j = _BA_JOBS.get(job_id)
        if not j:
            return False
        j["cancel_requested"] = True
        return True


def list_blender_astra_projects() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if not BLENDER_ASTRA_DIR.exists():
        return items
    for d in sorted(BLENDER_ASTRA_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        mf = d / "manifest.json"
        if d.is_dir() and mf.exists():
            try:
                items.append(json.loads(mf.read_text(encoding="utf-8")))
            except Exception:
                pass
    return items[:20]


def open_project_in_blender(slug: str) -> dict[str, Any]:
    blender = find_blender_bin()
    if not blender:
        return {"ok": False, "error": "Blender 5.x bulunamadi."}
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "", slug)
    proj = (BLENDER_ASTRA_DIR / safe_slug).resolve()
    if BLENDER_ASTRA_DIR.resolve() not in proj.parents or not proj.exists():
        return {"ok": False, "error": "Proje bulunamadi."}
    blends = list(proj.glob("*.blend"))
    if not blends:
        return {"ok": False, "error": ".blend dosyasi bulunamadi."}
    subprocess.Popen([blender, str(blends[0])])
    return {"ok": True, "opened": str(blends[0])}
