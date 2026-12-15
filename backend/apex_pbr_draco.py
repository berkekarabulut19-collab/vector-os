# language: Python 3.14, file: backend/apex_pbr_draco.py, target: Windows 11
"""VECTOR-APEX 0 TL 4-Channel PBR Map Generator & Blender 5.x Draco + 3-LOD Optimizer."""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from apex_multimodel_3d import find_blender_bin


def _sobel_normal_map(gray_f32: np.ndarray, strength: float = 2.6) -> np.ndarray:
    """Compute tangent-space RGB normal map from a [0..1] float height field."""
    padded = np.pad(gray_f32, 1, mode="wrap")
    dx = (
        (padded[:-2, 2:] + 2.0 * padded[1:-1, 2:] + padded[2:, 2:])
        - (padded[:-2, :-2] + 2.0 * padded[1:-1, :-2] + padded[2:, :-2])
    )
    dy = (
        (padded[2:, :-2] + 2.0 * padded[2:, 1:-1] + padded[2:, 2:])
        - (padded[:-2, :-2] + 2.0 * padded[:-2, 1:-1] + padded[:-2, 2:])
    )
    nx = -dx * strength
    ny = -dy * strength
    nz = np.ones_like(gray_f32, dtype=np.float32)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    rgb = np.stack([(nx / norm) * 0.5 + 0.5, (ny / norm) * 0.5 + 0.5, (nz / norm) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def generate_pbr_maps_from_image(albedo_path: str | Path, out_dir: str | Path, normal_strength: float = 2.6) -> dict[str, Any]:
    src = Path(albedo_path)
    if not src.exists():
        return {"ok": False, "error": f"Kaynak gorsel bulunamadi: {src}"}
    dst = Path(out_dir)
    dst.mkdir(parents=True, exist_ok=True)

    img = Image.open(src).convert("RGB")
    arr = np.asarray(img, dtype=np.float32) / 255.0
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]

    # 1. Albedo copy
    albedo_out = dst / "albedo.png"
    img.save(albedo_out)

    # 2. Normal Map (tangent space)
    normal_rgb = _sobel_normal_map(luma, strength=normal_strength)
    normal_out = dst / "normal.png"
    Image.fromarray(normal_rgb, mode="RGB").save(normal_out)

    # 3. Roughness Map (bright smooth highlights -> lower roughness, darker cavities -> higher roughness)
    blurred = np.asarray(Image.fromarray((luma * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=3)), dtype=np.float32) / 255.0
    micro_detail = np.abs(luma - blurred)
    rough = np.clip(0.68 - 0.35 * luma + 0.85 * micro_detail, 0.08, 0.96)
    rough_out = dst / "roughness.png"
    Image.fromarray((rough * 255).astype(np.uint8), mode="L").save(rough_out)

    # 4. Ambient Occlusion Map
    ao_blur = np.asarray(Image.fromarray((luma * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=7)), dtype=np.float32) / 255.0
    ao = np.clip(0.45 + 0.55 * (luma / (ao_blur + 0.12)), 0.15, 1.0)
    ao_out = dst / "ao.png"
    Image.fromarray((ao * 255).astype(np.uint8), mode="L").save(ao_out)

    # 5. Metallic Mask (smooth continuous response, zero harsh binary banding)
    max_c = np.max(arr, axis=2)
    min_c = np.min(arr, axis=2)
    sat = (max_c - min_c) / (max_c + 1e-6)
    metal = np.clip((1.0 - sat * 0.7) * np.clip((luma - 0.08) * 1.35, 0.0, 1.0) * 0.85, 0.0, 1.0)
    metal_out = dst / "metallic.png"
    Image.fromarray((metal * 255).astype(np.uint8), mode="L").save(metal_out)

    return {
        "ok": True,
        "width": img.width,
        "height": img.height,
        "maps": {
            "albedo": str(albedo_out),
            "normal": str(normal_out),
            "roughness": str(rough_out),
            "ao": str(ao_out),
            "metallic": str(metal_out),
        },
    }


def _tile_value_noise(rng: np.random.Generator, size: int, freq: int) -> np.ndarray:
    """Seamless periodic cubic-smoothed value noise for tileable PBR maps."""
    g = rng.uniform(0.0, 1.0, (freq, freq))
    gx = np.linspace(0, freq, size, endpoint=False)
    gy = np.linspace(0, freq, size, endpoint=False)
    ix0 = np.floor(gx).astype(np.int32) % freq
    iy0 = np.floor(gy).astype(np.int32) % freq
    ix1 = (ix0 + 1) % freq
    iy1 = (iy0 + 1) % freq
    fx = gx - np.floor(gx)
    fy = gy - np.floor(gy)
    fx = fx * fx * (3.0 - 2.0 * fx)
    fy = fy * fy * (3.0 - 2.0 * fy)
    v00 = g[iy0[:, None], ix0[None, :]]
    v10 = g[iy0[:, None], ix1[None, :]]
    v01 = g[iy1[:, None], ix0[None, :]]
    v11 = g[iy1[:, None], ix1[None, :]]
    return (v00 * (1 - fx[None, :]) + v10 * fx[None, :]) * (1 - fy[:, None]) + (v01 * (1 - fx[None, :]) + v11 * fx[None, :]) * fy[:, None]


def generate_procedural_pbr_pack(
    material_kind: str,
    out_dir: str | Path,
    size: int = 512,
    isolate_subdir: bool = False,
) -> dict[str, Any]:
    """Generate procedural 5-channel PBR textures (zero external fetch needed).

    Supports 9 domain materials: carbon_fiber, brushed_metal, alcantara,
    wet_asphalt, ancient_stone, forest_moss, cyber_neon_grid, tactical_fabric,
    and skin_organic. When isolate_subdir=True, saves under <out_dir>/<kind>/.
    """
    dst = Path(out_dir)
    kind = str(material_kind or "wet_asphalt").lower().strip()
    target_dir = (dst / kind) if isolate_subdir else dst
    target_dir.mkdir(parents=True, exist_ok=True)
    y, x = np.mgrid[0:size, 0:size]
    u = x / float(size)
    v = y / float(size)
    rng = np.random.default_rng(abs(hash(kind)) % (2**32 - 1) or 42)
    emissive_mask: np.ndarray | None = None
    metal_bias: float | None = None

    if kind == "carbon_fiber":
        weave = ((np.sin(2 * np.pi * u * 32.0 + np.floor(v * 32.0) * 1.57) * 0.5 + 0.5) * 0.65 +
                 (np.sin(2 * np.pi * v * 32.0) * 0.5 + 0.5) * 0.35)
        base = np.stack([0.04 + 0.07 * weave, 0.045 + 0.075 * weave, 0.055 + 0.085 * weave], axis=-1)
        normal_strength = 3.2
        metal_bias = 0.25
    elif kind == "brushed_metal":
        streaks = np.repeat(rng.normal(0.0, 0.045, (size, 1)), size, axis=1)
        fine = rng.normal(0.0, 0.015, (size, size))
        val = np.clip(0.58 + streaks + fine, 0.25, 0.90)
        base = np.stack([val * 0.96, val * 0.98, val], axis=-1)
        normal_strength = 1.8
        metal_bias = 0.92
    elif kind == "alcantara":
        grain = rng.normal(0.0, 0.035, (size, size))
        val = np.clip(0.11 + grain, 0.04, 0.22)
        base = np.stack([val, val * 1.02, val * 1.06], axis=-1)
        normal_strength = 2.2
        metal_bias = 0.0
    elif kind == "ancient_stone":
        fbm = (
            _tile_value_noise(rng, size, 6) * 0.50
            + _tile_value_noise(rng, size, 14) * 0.28
            + _tile_value_noise(rng, size, 32) * 0.14
            + _tile_value_noise(rng, size, 64) * 0.08
        )
        ridge = 1.0 - np.abs(fbm * 2.0 - 1.0)
        crevice = np.clip((0.18 - np.abs(_tile_value_noise(rng, size, 8) - 0.5)) * 5.2, 0.0, 1.0)
        pitting = rng.normal(0.0, 0.025, (size, size))
        val = np.clip(0.18 + 0.34 * fbm + 0.10 * ridge - 0.20 * crevice + pitting, 0.06, 0.72)
        warm = _tile_value_noise(rng, size, 5) * 0.05
        base = np.stack([val * (0.98 + warm), val * 0.95, val * 0.89], axis=-1)
        normal_strength = 4.0
        metal_bias = 0.02
    elif kind == "forest_moss":
        soil = _tile_value_noise(rng, size, 5) * 0.65 + _tile_value_noise(rng, size, 16) * 0.35
        moss_patch = np.clip(
            _tile_value_noise(rng, size, 7) * 0.6 + _tile_value_noise(rng, size, 24) * 0.4 + rng.normal(0.0, 0.05, (size, size)) - 0.1,
            0.0,
            1.0,
        )
        tuft = rng.normal(0.0, 0.035, (size, size))
        r = np.clip(0.15 * (1.0 - moss_patch) + 0.07 * moss_patch + tuft * 0.5 + soil * 0.04, 0.03, 0.32)
        g = np.clip(0.11 * (1.0 - moss_patch) + 0.30 * moss_patch + tuft + soil * 0.06, 0.05, 0.52)
        b = np.clip(0.07 * (1.0 - moss_patch) + 0.08 * moss_patch + tuft * 0.4, 0.03, 0.24)
        base = np.stack([r, g, b], axis=-1)
        normal_strength = 3.4
        metal_bias = 0.0
    elif kind == "cyber_neon_grid":
        gx = np.abs(np.sin(2 * np.pi * u * 8.0))
        gy = np.abs(np.sin(2 * np.pi * v * 8.0))
        lines = np.clip(np.maximum(np.exp(-gx * 32.0), np.exp(-gy * 32.0)), 0.0, 1.0)
        sub = np.clip(np.sin(2 * np.pi * u * 16.0) * np.sin(2 * np.pi * v * 16.0) * 0.5 + 0.5, 0.0, 1.0)
        grain = rng.normal(0.0, 0.015, (size, size))
        dark = np.clip(0.045 + 0.03 * sub + grain, 0.02, 0.14)
        r = np.clip(dark + lines * 0.05, 0.0, 1.0)
        g = np.clip(dark + lines * 0.72, 0.0, 1.0)
        b = np.clip(dark * 1.2 + lines * 0.95, 0.0, 1.0)
        base = np.stack([r, g, b], axis=-1)
        normal_strength = 2.5
        metal_bias = 0.65
        emissive_mask = np.clip(lines * 255.0, 0, 255).astype(np.uint8)
    elif kind == "tactical_fabric":
        rip_x = (np.sin(2 * np.pi * u * 48.0) > 0.85).astype(np.float32)
        rip_y = (np.sin(2 * np.pi * v * 48.0) > 0.85).astype(np.float32)
        ripstop = np.maximum(rip_x, rip_y) * 0.04
        micro_weave = (np.sin(2 * np.pi * u * 96.0) * np.sin(2 * np.pi * v * 96.0)) * 0.02
        camo = np.sin(2 * np.pi * u * 2.5 + np.cos(2 * np.pi * v * 2.0)) * 0.04
        val = np.clip(0.16 + ripstop + micro_weave + camo + rng.normal(0.0, 0.015, (size, size)), 0.06, 0.38)
        base = np.stack([val * 0.95, val * 1.02, val * 0.92], axis=-1)
        normal_strength = 2.6
        metal_bias = 0.02
    elif kind == "skin_organic":
        subsurface = np.sin(2 * np.pi * u * 3.0) * np.cos(2 * np.pi * v * 3.0) * 0.025
        pores = rng.normal(0.0, 0.02, (size, size))
        fine_crease = np.sin(2 * np.pi * (u * 28.0 + v * 14.0)) * 0.012
        tone = np.clip(0.68 + subsurface + pores + fine_crease, 0.42, 0.88)
        base = np.stack([tone, np.clip(tone * 0.77, 0.25, 0.72), np.clip(tone * 0.66, 0.20, 0.64)], axis=-1)
        normal_strength = 1.6
        metal_bias = 0.0
    else:
        # wet_asphalt: pebble aggregate + specular puddle patches
        kind = "wet_asphalt"
        coarse = np.sin(2 * np.pi * u * 3.0) * np.cos(2 * np.pi * v * 3.0) * 0.5 + 0.5
        grain = rng.normal(0.0, 0.055, (size, size))
        val = np.clip(0.12 + 0.05 * coarse + grain, 0.03, 0.34)
        base = np.stack([val * 0.95, val * 0.98, val * 1.05], axis=-1)
        normal_strength = 3.0
        metal_bias = 0.05

    tmp_albedo = target_dir / f"_{kind}_src.png"
    Image.fromarray(np.clip(base * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(tmp_albedo)
    res = generate_pbr_maps_from_image(tmp_albedo, target_dir, normal_strength=normal_strength)
    try:
        tmp_albedo.unlink(missing_ok=True)
    except Exception:
        pass
    if metal_bias is not None and res.get("maps", {}).get("metallic"):
        m_path = Path(res["maps"]["metallic"])
        m_val = np.full((size, size), int(np.clip(metal_bias * 255.0, 0, 255)), dtype=np.uint8)
        Image.fromarray(m_val, mode="L").save(m_path)
    if emissive_mask is not None:
        em_path = target_dir / "emissive.png"
        em_rgb = np.stack([
            (emissive_mask * 0.05).astype(np.uint8),
            (emissive_mask * 0.82).astype(np.uint8),
            emissive_mask,
        ], axis=-1)
        Image.fromarray(em_rgb, mode="RGB").save(em_path)
        res["maps"]["emissive"] = str(em_path)
    res["material"] = kind
    res["dir"] = str(target_dir)
    return res


def generate_multi_material_pbr_pack(
    materials: list[str],
    textures_root: str | Path,
    size: int = 512,
) -> dict[str, Any]:
    """Generate isolated 5-channel PBR folders under <textures_root>/<material>/."""
    root = Path(textures_root)
    root.mkdir(parents=True, exist_ok=True)
    packs: dict[str, Any] = {}
    seen: set[str] = set()
    for raw_m in (materials or ["wet_asphalt"]):
        m = str(raw_m or "").lower().strip()
        if not m or m in seen:
            continue
        seen.add(m)
        packs[m] = generate_procedural_pbr_pack(m, root, size=size, isolate_subdir=True)
    return {"ok": bool(packs), "count": len(packs), "materials": packs}


def optimize_glb_with_blender(
    in_glb: str | Path,
    out_dir: str | Path,
    target_tris: int = 30000,
    render_quad: bool = True,
) -> dict[str, Any]:
    """Run local Blender 5.x to produce Draco-compressed LOD0/LOD1/LOD2 .glb + 4-angle 1024px studio preview."""
    src = Path(in_glb)
    if not src.exists():
        return {"ok": False, "error": f"GLB bulunamadi: {src}"}
    blender = find_blender_bin()
    if not blender:
        return {"ok": False, "error": "Lokal Blender kurulumu bulunamadi."}

    dst = Path(out_dir)
    dst.mkdir(parents=True, exist_ok=True)
    orig_bytes = src.stat().st_size
    stem = src.stem
    lod0 = dst / f"{stem}_LOD0_draco.glb"
    lod1 = dst / f"{stem}_LOD1_draco.glb"
    lod2 = dst / f"{stem}_LOD2_draco.glb"
    quad_png = dst / f"{stem}_quad_preview.png"
    script_py = dst / "_blender_draco_lod.py"

    in_s = str(src).replace("\\", "\\\\")
    dst_s = str(dst).replace("\\", "\\\\")
    l0_s = str(lod0).replace("\\", "\\\\")
    l1_s = str(lod1).replace("\\", "\\\\")
    l2_s = str(lod2).replace("\\", "\\\\")
    try:
        from apex_multimodel_3d import ensure_studio_hdri
        hdri_p = ensure_studio_hdri()
    except Exception:
        hdri_p = None
    hdri_s = str(hdri_p).replace("\\", "\\\\") if hdri_p else ""

    blender_code = f'''import bpy, json, math
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath="{in_s}")

meshes = [o for o in bpy.data.objects if o.type == "MESH"]
if not meshes:
    raise RuntimeError("GLB icinde mesh bulunamadi")

def count_tris():
    depsgraph = bpy.context.evaluated_depsgraph_get()
    total = 0
    for o in bpy.data.objects:
        if o.type == "MESH":
            eo = o.evaluated_get(depsgraph)
            me = eo.to_mesh()
            me.calc_loop_triangles()
            total += len(me.loop_triangles)
            eo.to_mesh_clear()
    return total

orig_tris = count_tris()

# Smooth shading + Z=0 grounding (preserve armature/animation hierarchy)
mn = Vector((1e9, 1e9, 1e9))
mx = Vector((-1e9, -1e9, -1e9))
for m in meshes:
    for p in m.data.polygons:
        p.use_smooth = True
    for c in m.bound_box:
        w = m.matrix_world @ Vector(c)
        mn.x, mn.y, mn.z = min(mn.x, w.x), min(mn.y, w.y), min(mn.z, w.z)
        mx.x, mx.y, mx.z = max(mx.x, w.x), max(mx.y, w.y), max(mx.z, w.z)

sz = mx - mn
center = (mn + mx) * 0.5
max_dim = max(sz.x, sz.y, sz.z, 0.5)

def export_draco(path_str):
    bpy.ops.export_scene.gltf(
        filepath=path_str,
        export_format="GLB",
        export_apply=True,
        export_animations=True,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
    )

# LOD0 (capped at target_tris)
target_l0 = {int(target_tris)}
if orig_tris > target_l0:
    ratio = max(0.05, min(1.0, target_l0 / float(orig_tris)))
    for m in meshes:
        mod = m.modifiers.new(name="ApexLOD0", type="DECIMATE")
        mod.ratio = ratio
export_draco("{l0_s}")
l0_tris = count_tris()

# Render 4-angle studio views at LOD0 before reducing to LOD1/LOD2
if {str(bool(render_quad))}:
    sc = bpy.context.scene
    wd = bpy.data.worlds.new("DracoStudio"); sc.world = wd
    wd.use_nodes = True
    nt = wd.node_tree; nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputWorld")
    bg_n = nt.nodes.new("ShaderNodeBackground")
    if "{hdri_s}":
        env_n = nt.nodes.new("ShaderNodeTexEnvironment")
        env_n.image = bpy.data.images.load("{hdri_s}")
        bg_n.inputs["Strength"].default_value = 1.35
        nt.links.new(env_n.outputs["Color"], bg_n.inputs["Color"])
    else:
        bg_n.inputs["Color"].default_value = (0.03, 0.05, 0.09, 1.0)
        bg_n.inputs["Strength"].default_value = 1.6
    nt.links.new(bg_n.outputs["Background"], out_n.inputs["Surface"])
    for lname, offset, eng in (("Key", (-1.5,-1.5,1.6), 700), ("Rim", (1.6,1.4,1.2), 500)):
        ld = bpy.data.lights.new(lname, type="AREA"); ld.energy = eng; ld.size = max_dim * 0.9
        lo = bpy.data.objects.new(lname, ld); sc.collection.objects.link(lo)
        lo.location = center + Vector((offset[0]*max_dim, offset[1]*max_dim, offset[2]*max_dim))
        lo.rotation_euler = (center - lo.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 16
    if hasattr(sc.cycles, "use_denoising"): sc.cycles.use_denoising = True
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        sc.view_settings.view_transform = "Filmic"
    sc.render.resolution_x = 512; sc.render.resolution_y = 512; sc.render.image_settings.file_format = "PNG"
    cd = bpy.data.cameras.new("QCam"); co = bpy.data.objects.new("QCam", cd); sc.collection.objects.link(co); sc.camera = co
    views = [
        ("front", (1.15, -1.25, 0.45)),
        ("rear", (-1.15, 1.25, 0.45)),
        ("top", (0.01, -0.02, 1.85)),
        ("close", (0.55, -0.65, 0.35)),
    ]
    for vn, off in views:
        co.location = center + Vector((off[0]*max_dim, off[1]*max_dim, off[2]*max_dim))
        co.rotation_euler = (center - co.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = "{dst_s}\\\\_q_" + vn + ".png"
        bpy.ops.render.render(write_still=True)

# LOD1 (35%) & LOD2 (12%)
for m in meshes:
    mod1 = m.modifiers.new(name="ApexLOD1", type="DECIMATE")
    mod1.ratio = 0.35
export_draco("{l1_s}")
l1_tris = count_tris()

for m in meshes:
    mod2 = m.modifiers.new(name="ApexLOD2", type="DECIMATE")
    mod2.ratio = 0.35
export_draco("{l2_s}")
l2_tris = count_tris()

print("DRACO_LOD_JSON:" + json.dumps({{"orig_tris": orig_tris, "lod0_tris": l0_tris, "lod1_tris": l1_tris, "lod2_tris": l2_tris}}))
'''
    script_py.write_text(blender_code, encoding="utf-8")
    proc = subprocess.run([blender, "--background", "--python", str(script_py)], capture_output=True, text=True, timeout=180)
    if proc.returncode != 0 or not lod0.exists():
        return {"ok": False, "error": (proc.stderr or proc.stdout or "Draco optimize basarisiz")[-500:]}

    meta: dict[str, Any] = {}
    for line in proc.stdout.splitlines():
        if line.startswith("DRACO_LOD_JSON:"):
            try:
                meta = json.loads(line.split("DRACO_LOD_JSON:", 1)[1])
            except Exception:
                pass

    quad_ok = False
    if render_quad:
        parts = [
            (dst / "_q_front.png", "ON 3/4", (0, 0)),
            (dst / "_q_rear.png", "ARKA 3/4", (512, 0)),
            (dst / "_q_top.png", "UST", (0, 512)),
            (dst / "_q_close.png", "YAKIN CEKIM", (512, 512)),
        ]
        if all(p.exists() for p, _, _ in parts):
            sheet = Image.new("RGB", (1024, 1024))
            draw = ImageDraw.Draw(sheet)
            for p, lbl, xy in parts:
                sheet.paste(Image.open(p).convert("RGB").resize((512, 512)), xy)
                draw.text((xy[0] + 12, xy[1] + 10), lbl, fill=(0, 229, 255))
                try:
                    p.unlink(missing_ok=True)
                except Exception:
                    pass
            sheet.save(quad_png)
            quad_ok = True

    lod0_bytes = lod0.stat().st_size
    saving_pct = round((1.0 - (lod0_bytes / max(orig_bytes, 1))) * 100.0, 1)
    return {
        "ok": True,
        "orig_bytes": orig_bytes,
        "lod0_bytes": lod0_bytes,
        "lod1_bytes": lod1.stat().st_size if lod1.exists() else 0,
        "lod2_bytes": lod2.stat().st_size if lod2.exists() else 0,
        "compression_saving_pct": saving_pct,
        "orig_tris": meta.get("orig_tris", 0),
        "lod0_tris": meta.get("lod0_tris", 0),
        "lod1_tris": meta.get("lod1_tris", 0),
        "lod2_tris": meta.get("lod2_tris", 0),
        "lod0_path": str(lod0),
        "lod1_path": str(lod1),
        "lod2_path": str(lod2),
        "quad_preview_path": str(quad_png) if quad_ok else "",
    }
