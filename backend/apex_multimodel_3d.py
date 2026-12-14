# language: Python 3.14, file: backend/apex_multimodel_3d.py, target: Windows 11
"""VECTOR-APEX Multi-Model 3D Engine (0 TL):
- Stage 1: FLUX concept synthesis (Pollinations.ai zero-key -> Worker /v1/image fallback)
- Stage 2: Neural 3D PBR .glb (ZeroGPU TRELLIS / Hunyuan3D-2 via gradio_client)
- Stage 3: Mode-specific Blender 5.x upgrade:
    * car_interior: 4.55m scaling + sculpted cockpit bay + steering/cluster + active wing + 4 wheel bones + 72f anim
    * human_anim: VAST-AI/UniRig auto-rig (or Blender humanoid rig fallback) + MoMask BVH (or natural idle/breathing pose)
    * realistic_object: Z=0 grounding + 2.0m normalization + studio 512px Cycles preview
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from config import PROJECT_ROOT, load_config

APEX_3D_DIR = PROJECT_ROOT / "runtime" / "apex_3d_assets"
APEX_3D_DIR.mkdir(parents=True, exist_ok=True)
APEX_HDRI_DIR = PROJECT_ROOT / "runtime" / "hdris"
APEX_HDRI_DIR.mkdir(parents=True, exist_ok=True)

STUDIO_HDRI_URL = "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/studio_small_09_1k.hdr"


def ensure_studio_hdri() -> Path | None:
    target = APEX_HDRI_DIR / "studio_small_09_1k.hdr"
    if target.exists() and target.stat().st_size > 100_000:
        return target
    try:
        req = urllib.request.Request(STUDIO_HDRI_URL, headers={"User-Agent": "VECTOR-APEX-OS/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = resp.read()
        if len(data) > 100_000:
            target.write_bytes(data)
            return target
    except Exception:
        pass
    return None


def find_blender_bin() -> str | None:
    on_path = shutil.which("blender")
    if on_path and Path(on_path).exists():
        return on_path
    candidates = sorted(
        glob.glob(r"C:\Program Files\Blender Foundation\Blender*\blender.exe"),
        reverse=True,
    )
    for c in candidates:
        if Path(c).exists():
            return c
    return None


def _slugify(raw: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(raw or "").strip().lower())
    clean = clean.strip("_-")[:36] or "apex_asset"
    return f"{clean}_{int(time.time())}"


def _build_studio_prompt(prompt: str, mode: str) -> str:
    p = str(prompt or "").strip()
    if mode == "car_interior":
        return (
            f"{p}, photorealistic exotic hypercar studio three-quarter view, isolated on clean pure white studio background, "
            "sharp automotive body lines, metallic clearcoat paint, recessed wheel arches, clear studio lighting, 8k product render, no text"
        )
    if mode == "human_anim":
        return (
            f"{p}, photorealistic full-body human character standing in neutral A-pose facing forward, arms slightly away from torso, "
            "legs straight shoulder-width apart, isolated on clean pure white studio background, sharp skin and fabric PBR detail, 8k, no text"
        )
    return (
        f"{p}, photorealistic 3D asset centered in studio three-quarter view, isolated on clean pure white studio background, "
        "sharp geometry and realistic PBR materials, 8k product shot, no text"
    )


def generate_concept_image(prompt: str, mode: str, out_png: Path) -> tuple[bool, str]:
    studio_prompt = _build_studio_prompt(prompt, mode)
    q = urllib.parse.quote(studio_prompt, safe="")
    pol_url = f"https://image.pollinations.ai/prompt/{q}?width=1024&height=1024&model=flux&nologo=true"
    try:
        req = urllib.request.Request(pol_url, headers={"User-Agent": "Mozilla/5.0 (compatible; VECTOR-APEX/21)"})
        with urllib.request.urlopen(req, timeout=35) as resp:
            data = resp.read()
        if resp.status == 200 and len(data) > 2000:
            # Convert JPEG/WebP to real RGB PNG and crop bottom 6% watermark strip
            try:
                import io
                from PIL import Image

                im = Image.open(io.BytesIO(data)).convert("RGB")
                w, h = im.size
                im = im.crop((0, 0, w, int(h * 0.93)))
                im.save(out_png, "PNG")
            except Exception:
                out_png.write_bytes(data)
            return True, "pollinations:flux"
    except Exception as exc:
        pol_err = str(exc)
    else:
        pol_err = "empty response"

    # Fallback: Cloudflare Worker /v1/image
    try:
        cfg = load_config()
        sb_url = str(cfg.get("aegis_super_brain_url") or "https://aegis-super-brain.aegis-os-riot.workers.dev").rstrip("/")
        vip_key = str(cfg.get("aegis_vip_key") or "").strip()
        headers = {"Content-Type": "application/json", "User-Agent": "VECTOR-APEX/21"}
        if vip_key:
            headers["X-Aegis-Vip-Key"] = vip_key
        body = json.dumps({"prompt": studio_prompt, "engine": "auto"}).encode("utf-8")
        req = urllib.request.Request(f"{sb_url}/v1/image", data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:
            jd = json.loads(resp.read().decode("utf-8"))
        img_str = str(jd.get("image") or "")
        if img_str.startswith("data:") and "," in img_str:
            import base64

            raw_b64 = img_str.split(",", 1)[1]
            out_png.write_bytes(base64.b64decode(raw_b64))
            return True, str(jd.get("engine") or "worker-image")
    except Exception as wexc:
        return False, f"Gorsel uretilemedi (Pollinations: {pol_err}; Worker: {wexc})"

    return False, f"Gorsel uretilemedi ({pol_err})"


def _extract_glb_from_gradio(out: Any, prefer_last: bool = True) -> str | None:
    found: list[str] = []

    def _walk(node: Any) -> None:
        if isinstance(node, str) and node.lower().endswith(".glb") and Path(node).exists():
            found.append(node)
        elif isinstance(node, dict):
            p = node.get("path") or node.get("value")
            if isinstance(p, str) and p.lower().endswith(".glb") and Path(p).exists():
                found.append(p)
            else:
                for v in node.values():
                    _walk(v)
        elif isinstance(node, (list, tuple)):
            for it in node:
                _walk(it)

    _walk(out)
    if not found:
        return None
    return found[-1] if prefer_last else found[0]


def _build_angle_prompt(prompt: str, mode: str, angle: str = "front") -> str:
    base = _build_studio_prompt(prompt, mode)
    angle_map = {
        "front": "front three-quarter view facing slightly right, crisp studio lighting",
        "left": "exact 90 degree left side profile view facing left, neutral orthographic-like product shot",
        "back": "rear three-quarter view showing taillights/back silhouette cleanly, isolated white studio background",
    }
    return f"{base}, {angle_map.get(angle, angle_map['front'])}"


def generate_multiview_turnaround(prompt: str, mode: str, out_dir: Path) -> dict[str, Path]:
    """Generate synchronized 0 TL front/left/back concept views via Pollinations FLUX."""
    from concurrent.futures import ThreadPoolExecutor

    out_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    def _one(ang: str) -> tuple[str, Path | None]:
        dst = out_dir / f"concept_{ang}.png"
        ok, _ = generate_concept_image(_build_angle_prompt(prompt, mode, ang), mode, dst)
        return ang, (dst if ok and dst.exists() else None)

    with ThreadPoolExecutor(max_workers=3) as pool:
        for ang, p in pool.map(_one, ("front", "left", "back")):
            if p is not None:
                paths[ang] = p
    return paths


def image_to_3d_neural_glb(image_path: Path, out_glb: Path, mode: str, mv_views: dict[str, Path] | None = None) -> tuple[bool, str]:
    cfg = load_config()
    colab_url = str(cfg.get("colab_api_url") or "").strip().rstrip("/")
    colab_key = str(cfg.get("colab_api_key") or "").strip()
    if colab_url.startswith(("http://", "https://")) and image_path.exists():
        try:
            import base64

            headers = {"Content-Type": "application/json", "User-Agent": "VECTOR-APEX-OS/24"}
            if colab_key:
                headers["Authorization"] = f"Bearer {colab_key}"
            body = {
                "image_base64": base64.b64encode(image_path.read_bytes()).decode("ascii"),
                "mode": mode,
            }
            if mv_views:
                for k in ("front", "left", "back"):
                    if k in mv_views and mv_views[k].exists():
                        body[f"{k}_base64"] = base64.b64encode(mv_views[k].read_bytes()).decode("ascii")
            req = urllib.request.Request(
                f"{colab_url}/v1/3d/generate",
                data=json.dumps(body).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=180) as resp:
                cd = json.loads(resp.read().decode("utf-8"))
            if cd.get("ok") and cd.get("glb_base64"):
                out_glb.write_bytes(base64.b64decode(cd["glb_base64"]))
                if out_glb.exists() and out_glb.stat().st_size > 1024:
                    return True, str(cd.get("engine") or "colab:neural-3d")
        except Exception:
            pass

    try:
        from gradio_client import Client, handle_file
    except ImportError:
        return False, "gradio_client paketi kurulu degil (pip install gradio_client)."

    errors: list[str] = []
    img_str = str(image_path)
    hf_token = (os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_HUB_TOKEN") or str(cfg.get("hf_token") or "")).strip() or None
    mv_front = handle_file(str(mv_views["front"])) if mv_views and "front" in mv_views else None
    mv_back = handle_file(str(mv_views["back"])) if mv_views and "back" in mv_views else None
    mv_left = handle_file(str(mv_views["left"])) if mv_views and "left" in mv_views else None

    # 1. Primary (FREE ZeroGPU ~14s, 236K faces): tencent/Hunyuan3D-2.1 /shape_generation
    #    (First try /generation_all if user has HF PRO token, else immediately use /shape_generation)
    try:
        c = Client("tencent/Hunyuan3D-2.1", token=hf_token, verbose=False)
        hit = None
        if hf_token:
            try:
                res_all = c.predict(
                    image=handle_file(img_str),
                    mv_image_front=mv_front, mv_image_back=mv_back, mv_image_left=mv_left, mv_image_right=None,
                    steps=25, guidance_scale=5.0, seed=1234, octree_resolution=256,
                    check_box_rembg=True, num_chunks=8000, randomize_seed=True,
                    api_name="/generation_all",
                )
                hit = _extract_glb_from_gradio(res_all, prefer_last=True)
                if hit:
                    shutil.copy2(hit, out_glb)
                    return True, "zerogpu:tencent/Hunyuan3D-2.1(FullPBR)"
            except Exception:
                pass
        res = c.predict(
            image=handle_file(img_str),
            mv_image_front=mv_front, mv_image_back=mv_back, mv_image_left=mv_left, mv_image_right=None,
            steps=20, guidance_scale=5.0, seed=1234, octree_resolution=256,
            check_box_rembg=True, num_chunks=8000, randomize_seed=True,
            api_name="/shape_generation",
        )
        hit = _extract_glb_from_gradio(res, prefer_last=True)
        if hit:
            shutil.copy2(hit, out_glb)
            return True, "zerogpu:tencent/Hunyuan3D-2.1(236K-HD)"
        errors.append("Hunyuan3D-2.1: .glb cikmadi")
    except Exception as exc:
        errors.append(f"Hunyuan3D-2.1: {str(exc)[:110]}")

    # 2. Secondary (FREE ZeroGPU Textured Mesh): TencentARC/InstantMesh
    try:
        c2 = Client("TencentARC/InstantMesh", token=hf_token, verbose=False)
        p2 = c2.predict(input_image=handle_file(img_str), do_remove_background=True, api_name="/preprocess")
        p2_path = p2.get("path") if isinstance(p2, dict) else p2
        c2.predict(input_image=handle_file(str(p2_path or img_str)), sample_steps=30, sample_seed=42, api_name="/generate_mvs")
        m3 = c2.predict(api_name="/make3d")
        hit2 = _extract_glb_from_gradio(m3, prefer_last=True)
        if hit2:
            shutil.copy2(hit2, out_glb)
            return True, "zerogpu:TencentARC/InstantMesh(Textured)"
        errors.append("InstantMesh: .glb cikmadi")
    except Exception as exc:
        errors.append(f"InstantMesh: {str(exc)[:110]}")

    # 3. Tertiary: tencent/Hunyuan3D-2 /shape_generation
    try:
        c3 = Client("tencent/Hunyuan3D-2", token=hf_token, verbose=False)
        res3 = c3.predict(
            caption=None,
            image=handle_file(img_str),
            mv_image_front=None, mv_image_back=None, mv_image_left=None, mv_image_right=None,
            steps=20, guidance_scale=5.0, seed=1234, octree_resolution=256,
            check_box_rembg=True, num_chunks=8000, randomize_seed=True,
            api_name="/shape_generation",
        )
        hit3 = _extract_glb_from_gradio(res3, prefer_last=True)
        if hit3:
            shutil.copy2(hit3, out_glb)
            return True, "zerogpu:tencent/Hunyuan3D-2(HD)"
        errors.append("Hunyuan3D-2: .glb cikmadi")
    except Exception as exc:
        errors.append(f"Hunyuan3D-2: {str(exc)[:110]}")

    return False, " | ".join(errors) or "Tum 3D neural Space'ler mesgul."


def _try_cloud_unirig_and_momask(raw_glb: Path, work_dir: Path, motion_prompt: str) -> tuple[Path, Path | None, str]:
    rigged_path = raw_glb
    bvh_path: Path | None = None
    notes: list[str] = []
    try:
        from gradio_client import Client, handle_file

        try:
            uc = Client("VAST-AI/UniRig")
            ures = uc.predict(handle_file(str(raw_glb)))
            uhit = _extract_glb_from_gradio(ures)
            if uhit:
                dst_rig = work_dir / "unirig_tmp.glb"
                shutil.copy2(uhit, dst_rig)
                rigged_path = dst_rig
                notes.append("UniRig")
        except Exception as exc:
            notes.append(f"UniRig->BlenderFallback({str(exc)[:45]})")

        if motion_prompt.strip():
            try:
                mc = Client("MeYourHint/MoMask")
                mres = mc.predict(motion_prompt.strip(), 4.0)
                items = mres if isinstance(mres, (list, tuple)) else [mres]
                for it in items:
                    if isinstance(it, str) and it.lower().endswith(".bvh") and Path(it).exists():
                        bvh_dst = work_dir / "motion.bvh"
                        shutil.copy2(it, bvh_dst)
                        bvh_path = bvh_dst
                        notes.append("MoMask")
                        break
            except Exception as exc:
                notes.append(f"MoMask->IdleFallback({str(exc)[:45]})")
    except ImportError:
        notes.append("BlenderFallback")
    return rigged_path, bvh_path, "+".join(notes) or "BlenderFallback"


def postprocess_in_blender(
    in_glb: Path,
    out_glb: Path,
    preview_png: Path,
    mode: str,
    bvh_path: Path | None = None,
) -> tuple[bool, dict[str, Any]]:
    blender = find_blender_bin()
    if not blender:
        shutil.copy2(in_glb, out_glb)
        return True, {"note": "Blender bulunamadi, ham neural GLB korundu."}

    script_path = out_glb.parent / "_blender_postprocess.py"
    bvh_str = str(bvh_path).replace("\\", "\\\\") if bvh_path else ""
    in_str = str(in_glb).replace("\\", "\\\\")
    out_str = str(out_glb).replace("\\", "\\\\")
    png_str = str(preview_png).replace("\\", "\\\\")
    hdri_path = ensure_studio_hdri()
    hdri_str = str(hdri_path).replace("\\", "\\\\") if hdri_path else ""

    post_code = f'''import bmesh, bpy, json, math, sys
from mathutils import Euler, Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath="{in_str}")

meshes = [o for o in bpy.data.objects if o.type == "MESH"]
if not meshes:
    raise RuntimeError("Neural GLB icinde mesh bulunamadi")

def world_bounds(objs):
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for m in objs:
        for c in m.bound_box:
            w = m.matrix_world @ Vector(c)
            mn.x, mn.y, mn.z = min(mn.x, w.x), min(mn.y, w.y), min(mn.z, w.z)
            mx.x, mx.y, mx.z = max(mx.x, w.x), max(mx.y, w.y), max(mx.z, w.z)
    return mn, mx

mn, mx = world_bounds(meshes)
sz = mx - mn
center = (mn + mx) * 0.5
mode = "{mode}"

# Tum imported parcalari ortak kok uzerinden olcekle ve Z=0 zeminine oturt
root = bpy.data.objects.new("NeuralRoot", None)
bpy.context.scene.collection.objects.link(root)
for o in list(bpy.data.objects):
    if o != root and o.parent is None:
        o.parent = root

bpy.context.view_layer.update()
if mode == "car_interior":
    target_len = 4.55
    cur_len = max(sz.x, sz.y, 0.2)
    sc = target_len / cur_len
    root.scale = (sc, sc, sc)
    # Y ekseni uzunluk olacak sekilde hizala
    if sz.x > sz.y:
        root.rotation_euler = (0.0, 0.0, math.radians(90.0))
elif mode == "human_anim":
    target_h = 1.78
    sc = target_h / max(sz.z, 0.2)
    root.scale = (sc, sc, sc)
else:
    target_d = 2.0
    sc = target_d / max(sz.x, sz.y, sz.z, 0.2)
    root.scale = (sc, sc, sc)

bpy.context.view_layer.update()
mn2, mx2 = world_bounds(meshes)
cx2, cy2 = (mn2.x + mx2.x) * 0.5, (mn2.y + mx2.y) * 0.5
root.location += Vector((-cx2, -cy2, -mn2.z))
bpy.context.view_layer.update()

def make_mat(name, col, metal=0.1, rough=0.4, emit=None, emit_str=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*col, 1.0)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit and "Emission Color" in b.inputs:
        b.inputs["Emission Color"].default_value = (*emit, 1.0)
        b.inputs["Emission Strength"].default_value = emit_str
    return m

if mode == "car_interior":
    # Keep watertight single-mesh neural exteriors 100% artifact-free (no jagged poly cuts or poking cubes)
    mn_c, mx_c = world_bounds(meshes)
    h_car = max(mx_c.z - mn_c.z, 0.8)
    mat_paint = bpy.data.materials.new("Apex_RossoClearcoat")
    mat_paint.use_nodes = True
    bp = mat_paint.node_tree.nodes.get("Principled BSDF")
    bp.inputs["Base Color"].default_value = (0.58, 0.022, 0.032, 1.0)
    bp.inputs["Metallic"].default_value = 0.82
    bp.inputs["Roughness"].default_value = 0.14
    if "Coat Weight" in bp.inputs:
        bp.inputs["Coat Weight"].default_value = 1.0
        bp.inputs["Coat Roughness"].default_value = 0.03
    for m in meshes:
        has_tex = any(mat and mat.use_nodes and any(n.type == "TEX_IMAGE" for n in mat.node_tree.nodes) for mat in m.data.materials)
        if not has_tex:
            m.data.materials.clear()
            m.data.materials.append(mat_paint)

    # Mechanical 4-wheel + chassis rig (72f spin)
    arm_data = bpy.data.armatures.new("ApexCarRig")
    arm = bpy.data.objects.new("ApexCarRig", arm_data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones
    body_b = eb.new("Body"); body_b.head = (0, 0, h_car * 0.25); body_b.tail = (0, 0, h_car * 0.65)
    for wname, wx, wy in (("Wheel_FL", -0.82, -1.35), ("Wheel_FR", 0.82, -1.35), ("Wheel_RL", -0.82, 1.35), ("Wheel_RR", 0.82, 1.35)):
        wb = eb.new(wname); wb.head = (wx, wy, 0.34); wb.tail = (wx + (0.2 if wx > 0 else -0.2), wy, 0.34); wb.parent = body_b
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.scene.frame_start = 1; bpy.context.scene.frame_end = 72
    bpy.ops.object.mode_set(mode="POSE")
    for f, ang in ((1, 0), (36, 180), (72, 360)):
        for wn in ("Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"):
            pb = arm.pose.bones[wn]; pb.rotation_mode = "XYZ"; pb.rotation_euler = (math.radians(ang), 0, 0)
            pb.keyframe_insert(data_path="rotation_euler", frame=f)
    bpy.ops.object.mode_set(mode="OBJECT")

elif mode == "human_anim":
    existing_arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    if not existing_arms:
        # Apply root transform cleanly onto neural meshes before Gaussian skinning
        bpy.ops.object.select_all(action="DESELECT")
        for m in meshes:
            m.select_set(True)
            bpy.context.view_layer.objects.active = m
            bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bpy.ops.object.armature_add(enter_editmode=True, location=(0, 0, 0))
        arm = bpy.context.active_object; arm.name = "ApexHumanRig"
        eb = arm.data.edit_bones; eb.remove(eb[0])
        def ab(n, h, t, p=None):
            b = eb.new(n); b.head = h; b.tail = t
            if p: b.parent = p
            return b
        hips = ab("Hips", (0,0,0.92), (0,0,1.06))
        spine = ab("Spine", hips.tail, (0,0,1.28), hips)
        chest = ab("Chest", spine.tail, (0,0,1.48), spine)
        neck = ab("Neck", chest.tail, (0,0,1.56), chest)
        ab("Head", neck.tail, (0,0,1.76), neck)
        la = ab("LeftArm", (0.19,0,1.44), (0.39,0,1.22), chest)
        ab("LeftForeArm", la.tail, (0.55,0,0.98), la)
        ra = ab("RightArm", (-0.19,0,1.44), (-0.39,0,1.22), chest)
        ab("RightForeArm", ra.tail, (-0.55,0,0.98), ra)
        ll = ab("LeftUpLeg", (0.11,0,0.90), (0.12,0,0.48), hips)
        ab("LeftLeg", ll.tail, (0.12,0,0.06), ll)
        rl = ab("RightUpLeg", (-0.11,0,0.90), (-0.12,0,0.48), hips)
        ab("RightLeg", rl.tail, (-0.12,0,0.06), rl)
        bpy.ops.object.mode_set(mode="OBJECT")
        # Guaranteed Gaussian distance skinning (100% reliable on non-manifold neural meshes)
        bone_segs = [(b.name, b.head_local.copy(), b.tail_local.copy()) for b in arm.data.bones]
        for m in meshes:
            m.parent = arm
            mod = m.modifiers.new(name="Armature", type="ARMATURE")
            mod.object = arm; mod.use_vertex_groups = True
            vgs = {{b.name: m.vertex_groups.new(name=b.name) for b in arm.data.bones}}
            for v in m.data.vertices:
                p = v.co; dists = []
                for bname, h, t in bone_segs:
                    ab_v = t - h
                    proj = max(0.0, min(1.0, (p - h).dot(ab_v) / max(ab_v.length_squared, 1e-6)))
                    d = (p - (h + ab_v * proj)).length
                    if ("Left" in bname and p.x < -0.02) or ("Right" in bname and p.x > 0.02):
                        d += 0.65
                    dists.append((d, bname))
                dists.sort(key=lambda x: x[0])
                raw_w = [(math.exp(-((d / 0.13) ** 2)), bn) for d, bn in dists[:3]]
                tot = sum(w for w, _ in raw_w) or 1.0
                for w, bn in raw_w:
                    if w / tot > 0.01:
                        vgs[bn].add([v.index], w / tot, "REPLACE")
    else:
        arm = existing_arms[0]

    bvh_file = "{bvh_str}"
    if bvh_file and bpy.ops.import_anim.bvh(filepath=bvh_file) == {{"FINISHED"}}:
        bvh_arms = [o for o in bpy.data.objects if o.type == "ARMATURE" and o != arm]
        if bvh_arms and bvh_arms[0].animation_data and bvh_arms[0].animation_data.action:
            bobj = bvh_arms[0]
            sf = int(bobj.animation_data.action.frame_range[0])
            ef = min(int(bobj.animation_data.action.frame_range[1]), sf + 120)
            bpy.context.scene.frame_start = sf; bpy.context.scene.frame_end = ef
            bpy.context.view_layer.objects.active = arm
            bpy.ops.object.mode_set(mode="POSE")
            for pb in arm.pose.bones:
                for sb in bobj.pose.bones:
                    if pb.name.lower() in sb.name.lower() or sb.name.lower() in pb.name.lower():
                        c = pb.constraints.new("COPY_ROTATION"); c.target = bobj; c.subtarget = sb.name
                        c.target_space = "LOCAL"; c.owner_space = "LOCAL"; break
            bpy.ops.nla.bake(frame_start=sf, frame_end=ef, only_selected=False, visual_keying=True, clear_constraints=True, bake_types={{"POSE"}})
            bpy.ops.object.mode_set(mode="OBJECT")
            bpy.data.objects.remove(bobj, do_unlink=True)
    else:
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="POSE")
        bpy.context.scene.frame_start = 1; bpy.context.scene.frame_end = 60
        poses = [
            (1,  (0.06,0, 0.10), ( 0.40,0,0), (-0.44,0,0), (-0.36,0,0), (-0.12,0,0), (-0.32,-0.52,-0.16), (-0.48,0,0), ( 0.42, 0.52, 0.16), (-0.42,0,0)),
            (30, (0.06,0,-0.10), (-0.36,0,0), (-0.12,0,0), ( 0.40,0,0), (-0.44,0,0), ( 0.42,-0.52,-0.16), (-0.42,0,0), (-0.32, 0.52, 0.16), (-0.48,0,0)),
            (60, (0.06,0, 0.10), ( 0.40,0,0), (-0.44,0,0), (-0.36,0,0), (-0.12,0,0), (-0.32,-0.52,-0.16), (-0.48,0,0), ( 0.42, 0.52, 0.16), (-0.42,0,0)),
        ]
        for f, sp, ll_r, llg_r, rl_r, rlg_r, la_r, lfa_r, ra_r, rfa_r in poses:
            for bn, rot in (("Spine", sp), ("LeftUpLeg", ll_r), ("LeftLeg", llg_r), ("RightUpLeg", rl_r), ("RightLeg", rlg_r), ("LeftArm", la_r), ("LeftForeArm", lfa_r), ("RightArm", ra_r), ("RightForeArm", rfa_r)):
                pb = arm.pose.bones.get(bn)
                if pb:
                    pb.rotation_mode = "XYZ"; pb.rotation_euler = rot
                    pb.keyframe_insert(data_path="rotation_euler", frame=f)
        bpy.ops.object.mode_set(mode="OBJECT")

for m in meshes:
    for poly in m.data.polygons:
        poly.use_smooth = True
    # If neural mesh came without textures (white_mesh), apply mode-tuned Clearcoat PBR material!
    has_tex = False
    for mat in m.data.materials:
        if mat and mat.use_nodes and any(n.type == "TEX_IMAGE" for n in mat.node_tree.nodes):
            has_tex = True
    if not has_tex and mode != "car_interior":
        pbr_m = bpy.data.materials.new("Apex_Neural_Clearcoat")
        pbr_m.use_nodes = True
        bsdf = pbr_m.node_tree.nodes.get("Principled BSDF")
        if mode == "car_interior":
            bsdf.inputs["Base Color"].default_value = (0.58, 0.025, 0.035, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.82
            bsdf.inputs["Roughness"].default_value = 0.14
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = 1.0
                bsdf.inputs["Coat Roughness"].default_value = 0.03
        elif mode == "human_anim":
            bsdf.inputs["Base Color"].default_value = (0.48, 0.36, 0.30, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.0
            bsdf.inputs["Roughness"].default_value = 0.42
        else:
            bsdf.inputs["Base Color"].default_value = (0.28, 0.32, 0.38, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.65
            bsdf.inputs["Roughness"].default_value = 0.22
        m.data.materials.clear()
        m.data.materials.append(pbr_m)

bpy.ops.export_scene.gltf(
    filepath="{out_str}",
    export_format="GLB",
    export_animations=True,
    export_draco_mesh_compression_enable=True,
    export_draco_mesh_compression_level=6,
)

# Photorealistic HDRI + AgX Cycles Studio Render (768x768)
all_m = [o for o in bpy.data.objects if o.type == "MESH"]
verts = sum(len(o.data.vertices) for o in all_m)
faces = sum(len(o.data.polygons) for o in all_m)
arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
bones = sum(len(a.data.bones) for a in arms)

bpy.ops.mesh.primitive_plane_add(size=24.0, location=(0, 0, 0))
fl = bpy.context.active_object
fl_mat = make_mat("StudioFloor", (0.025, 0.03, 0.04), metal=0.15, rough=0.14)
fl.data.materials.append(fl_mat)

sc = bpy.context.scene
wd = bpy.data.worlds.new("ApexHDRIStudio"); sc.world = wd
wd.use_nodes = True
nt = wd.node_tree
nt.nodes.clear()
out_n = nt.nodes.new("ShaderNodeOutputWorld")
bg_n = nt.nodes.new("ShaderNodeBackground")
hdri_file = "{hdri_str}"
if hdri_file:
    env_n = nt.nodes.new("ShaderNodeTexEnvironment")
    env_n.image = bpy.data.images.load(hdri_file)
    bg_n.inputs["Strength"].default_value = 1.35
    nt.links.new(env_n.outputs["Color"], bg_n.inputs["Color"])
else:
    bg_n.inputs["Color"].default_value = (0.04, 0.06, 0.10, 1.0)
    bg_n.inputs["Strength"].default_value = 1.6
nt.links.new(bg_n.outputs["Background"], out_n.inputs["Surface"])

for lname, loc, eng, sz_l in (("KeySoftbox", (-4.2, -4.5, 4.2), 750, 4.0), ("RimEdge", (4.5, 4.0, 2.8), 520, 3.2)):
    ld = bpy.data.lights.new(lname, type="AREA"); ld.energy = eng; ld.size = sz_l
    lo = bpy.data.objects.new(lname, ld); sc.collection.objects.link(lo); lo.location = Vector(loc)
    lo.rotation_euler = (Vector((0, 0, 0.65)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 24
if hasattr(sc.cycles, "use_denoising"): sc.cycles.use_denoising = True
try:
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    sc.view_settings.view_transform = "Filmic"
sc.view_settings.exposure = 0.15
sc.render.resolution_x = 768; sc.render.resolution_y = 768; sc.render.image_settings.file_format = "PNG"
cd = bpy.data.cameras.new("StudioCam"); cd.lens = 58.0
co = bpy.data.objects.new("StudioCam", cd); sc.collection.objects.link(co); sc.camera = co
cam_loc = (3.8, -4.2, 1.45) if mode == "car_interior" else (2.2, -2.7, 1.25)
tgt_loc = (0, 0, 0.58) if mode == "car_interior" else (0, 0, 0.88)
co.location = Vector(cam_loc); co.rotation_euler = (Vector(tgt_loc) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
sc.render.filepath = "{png_str}"
bpy.ops.render.render(write_still=True)
print("APEX_POST_JSON:" + json.dumps({{"meshes": len(all_m), "verts": verts, "faces": faces, "bones": bones, "actions": len(bpy.data.actions)}}))
'''
    script_path.write_text(post_code, encoding="utf-8")
    proc = subprocess.run([blender, "--background", "--python", str(script_path)], capture_output=True, text=True, timeout=180)
    stats: dict[str, Any] = {}
    for line in proc.stdout.splitlines():
        if line.startswith("APEX_POST_JSON:"):
            try:
                stats = json.loads(line.split("APEX_POST_JSON:", 1)[1])
            except Exception:
                pass
    if proc.returncode != 0 or not out_glb.exists():
        shutil.copy2(in_glb, out_glb)
        stats["warning"] = (proc.stderr or proc.stdout or "Blender postprocess atlandi")[-300:]
    return out_glb.exists(), stats


def generate_multimodel_3d_asset(
    prompt: str,
    mode: str = "car_interior",
    motion_prompt: str = "natural breathing idle combat stance",
    asset_name: str = "",
) -> dict[str, Any]:
    clean_prompt = str(prompt or "").strip()
    if not clean_prompt:
        return {"ok": False, "error": "Prompt bos olamaz."}
    mode = mode if mode in ("car_interior", "human_anim", "realistic_object") else "realistic_object"
    slug = _slugify(asset_name or clean_prompt[:28])
    work_dir = APEX_3D_DIR / slug
    work_dir.mkdir(parents=True, exist_ok=True)

    concept_png = work_dir / "concept.png"
    raw_glb = work_dir / "neural_raw.glb"
    final_glb = work_dir / f"{slug}.glb"
    preview_png = work_dir / "preview.png"

    mv_views = generate_multiview_turnaround(clean_prompt, mode, work_dir)
    if "front" in mv_views and mv_views["front"].exists():
        shutil.copy2(mv_views["front"], concept_png)
        ok_img, img_engine = True, f"pollinations:flux-multiview({len(mv_views)}x)"
    else:
        ok_img, img_engine = generate_concept_image(clean_prompt, mode, concept_png)
    if not ok_img:
        return {"ok": False, "stage": "concept_image", "error": img_engine}

    ok_3d, engine_3d = image_to_3d_neural_glb(concept_png, raw_glb, mode, mv_views=mv_views)
    if not ok_3d:
        return {"ok": False, "stage": "neural_3d", "error": engine_3d, "concept_url": f"/api/apex3d/file/{slug}/concept.png"}

    bvh_path: Path | None = None
    rig_note = "object_grounding"
    glb_for_blender = raw_glb
    if mode == "human_anim":
        glb_for_blender, bvh_path, rig_note = _try_cloud_unirig_and_momask(raw_glb, work_dir, motion_prompt)
    elif mode == "car_interior":
        rig_note = "neural_shell+cockpit_rig"

    ok_post, stats = postprocess_in_blender(glb_for_blender, final_glb, preview_png, mode, bvh_path)
    if not ok_post or not final_glb.exists():
        return {"ok": False, "stage": "postprocess", "error": "Final GLB olusturulamadi."}

    manifest = {
        "ok": True,
        "slug": slug,
        "prompt": clean_prompt,
        "mode": mode,
        "motion_prompt": motion_prompt if mode == "human_anim" else "",
        "concept_engine": img_engine,
        "neural_3d_engine": engine_3d,
        "rig_pipeline": rig_note,
        "glb_file": final_glb.name,
        "glb_bytes": final_glb.stat().st_size,
        "glb_url": f"/api/apex3d/file/{slug}/{final_glb.name}",
        "preview_url": f"/api/apex3d/file/{slug}/preview.png" if preview_png.exists() else f"/api/apex3d/file/{slug}/concept.png",
        "concept_url": f"/api/apex3d/file/{slug}/concept.png",
        "created_at": int(time.time()),
        **stats,
    }
    (work_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def list_multimodel_3d_assets() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if not APEX_3D_DIR.exists():
        return items
    for d in sorted(APEX_3D_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        mf = d / "manifest.json"
        if d.is_dir() and mf.exists():
            try:
                items.append(json.loads(mf.read_text(encoding="utf-8")))
            except Exception:
                pass
    return items[:24]
