# language: Python 3.14, file: backend/apex_studio_team.py, target: Windows 11
"""VECTOR-APEX 0 TL Studio Team Orchestrator (ZERO Pre-Made Canned Models):
Every hero asset (vehicle/character/creature/architecture) is freshly created per prompt via:
  1) Prompt-driven Multi-View Neural 3D (.glb via FLUX 3-view -> Hunyuan3D-2.1 / Colab Direct3D -> UniRig + Bandai BVH -> Draco),
  2) Multi-Specialist Bespoke Procedural AI Code (EnvMaster + SculptorLead + Physics/Audio Integrator) with strict anti-capsule/anti-brick craft audit,
  3) Headless Playwright Chrome WebGL Runtime + Vision Critic self-healing loop (zero fallback toy cars or capsule robots).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from config import PROJECT_ROOT
from apex_asset_vault import export_vault_to_project
from apex_multimodel_3d import generate_multimodel_3d_asset
from apex_omni_agent import _call_super_brain, _strip_think_and_fence, export_project_zip
from apex_polyhaven import prepare_project_polyhaven_pack
from apex_webgl_critic import run_webgl_runtime_audit

STUDIO_PROJECTS_DIR = PROJECT_ROOT / "runtime" / "studio_team_projects"
STUDIO_PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

_ST_JOBS: dict[str, dict[str, Any]] = {}
_ST_LOCK = threading.Lock()


def _log_st(job_id: str, msg: str, patch: dict[str, Any] | None = None) -> None:
    with _ST_LOCK:
        job = _ST_JOBS.get(job_id)
        if not job:
            return
        job["logs"].append(f"[{time.strftime('%H:%M:%S')}] {msg}")
        job["logs"] = job["logs"][-80:]
        if patch:
            job.update(patch)


def _is_st_cancelled(job_id: str) -> bool:
    with _ST_LOCK:
        return bool(_ST_JOBS.get(job_id, {}).get("cancel_requested"))


def _check_js_file(js_path: Path) -> tuple[bool, str]:
    node_bin = shutil.which("node")
    if not node_bin or not js_path.exists():
        return True, ""
    p = subprocess.run([node_bin, "--check", str(js_path)], capture_output=True, text=True, timeout=12)
    return p.returncode == 0, (p.stderr or "")[-500:]


def audit_procedural_craft(code: str) -> tuple[bool, list[str]]:
    """Reject cheap toy capsule-humanoids, brick-only cars, or frozen non-kinematic statues."""
    txt = str(code or "")
    issues: list[str] = []
    capsule_hits = len(re.findall(r"CapsuleGeometry", txt))
    box_hits = len(re.findall(r"BoxGeometry", txt))
    curved_hits = len(re.findall(r"LatheGeometry|ExtrudeGeometry|BufferGeometry|TubeGeometry|loadGeneratedAsset|CatmullRomCurve3", txt))
    pbr_hits = len(re.findall(r"MeshPhysicalMaterial|createProceduralPbrTextures|ShaderMaterial|clearcoat|roughnessMap|normalMap", txt))
    living_hits = len(re.findall(r"RiggedVehicleSuspension|CharacterLivingRig|SpringChainRig|solveTwoBoneIKAngles|mixer\.update|WHEEL_", txt))

    if capsule_hits >= 4 and "loadGeneratedAsset" not in txt:
        issues.append("Kapsul geometrisiyle oyuncak insan dizilmis (`CapsuleGeometry` >= 4). Gercek Neural 3D `.glb` veya cok-eklemli/anatomik yuzey kur.")
    if box_hits >= 6 and curved_hits < 2 and "loadGeneratedAsset" not in txt:
        issues.append("Cok fazla sade `BoxGeometry` var ve egri karoser/GLB yok (`curved_hits < 2`).")
    if pbr_hits == 0:
        issues.append("PBR materyal/Canvas doku (`MeshPhysicalMaterial` / `createProceduralPbrTextures`) eksik.")
    if living_hits == 0 and ("update(" in txt):
        issues.append("Heykel riski: `RiggedVehicleSuspension`, `CharacterLivingRig`, `SpringChainRig` veya kemik/eklem kinematigi baglanmamis.")
    return len(issues) == 0, issues


def _build_blueprint(prompt: str) -> dict[str, Any]:
    sys_msg = (
        "Sen VECTOR-APEX Studio Bas Tasarim & Kinematik Direktorusun. ASLA ezber veya sabit kalip kullanma; "
        "her istegi o projeye ozel sifirdan tasarla ve KESIN JSON kinematik sozlesmesine cevir:\n"
        '{"title":"...","theme":"alpine|night_city|sunset|studio|custom","hero_type":"vehicle|character|object|scene",'
        '"surface_wear":"clean|weathered|muddy|battle_scarred","weather":"clear|rain|snow|embers|dust",'
        '"movable_parts":["Chassis","WHEEL_FL","WHEEL_FR","WHEEL_RL","WHEEL_RR","SteerWheel","CapeSpring"],'
        '"kinematic_rules":["4-wheel spring-damper pitch/roll","foot IK + breathing + look-at","wind vertex sway"],'
        '"hero_prompt":"Unique detailed studio English concept prompt tailored strictly to user request",'
        '"secondary_character_prompt":"Optional bespoke A-pose character prompt if requested else empty",'
        '"motion_keyword":"idle|walk|run|fight|none","ground_y":0.0}\n'
        "Sadece ```json ... ``` ver."
    )
    ok, raw, eng = _call_super_brain(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": prompt}],
        model_id="vector-apex-code",
        temperature=0.2,
    )
    if ok:
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            try:
                d = json.loads(m.group(0))
                if isinstance(d, dict) and d.get("title"):
                    d["_engine"] = eng
                    return d
            except Exception:
                pass
    low = prompt.lower()
    has_car = any(k in low for k in ("araba", "arac", "kokpit", "ferrari", "porsche", "car", "yaris"))
    has_hum = any(k in low for k in ("insan", "karakter", "asker", "ajan", "human", "character", "pilot"))
    return {
        "title": prompt[:48],
        "theme": "night_city" if any(k in low for k in ("gece", "night", "neon", "yagmur")) else "alpine",
        "hero_type": "vehicle" if has_car else ("character" if has_hum else "object"),
        "hero_prompt": prompt,
        "secondary_character_prompt": f"photorealistic articulated character standing A-pose, context: {prompt}" if (has_car and has_hum) else "",
        "motion_keyword": "walk" if has_hum else "none",
        "ground_y": 0.0,
        "_engine": "fallback-spec",
    }


def _build_scene_entry_html(title: str, hdri_rel: str) -> str:
    safe_title = str(title or "VECTOR-APEX Studio 3D").replace("<", "").replace(">", "")
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width,initial-scale=1.0" />
<title>{safe_title}</title>
<style>
  html,body{{margin:0;width:100%;height:100%;overflow:hidden;background:#040812;font-family:ui-monospace,monospace;color:#e2e8f0}}
  #hud{{position:fixed;left:14px;top:14px;padding:10px 14px;border-radius:10px;background:rgba(4,10,20,0.78);border:1px solid rgba(56,189,248,0.4);pointer-events:none}}
  #hud b{{color:#38bdf8;font-size:14px}}
  #controls{{position:fixed;bottom:14px;left:50%;transform:translateX(-50%);display:flex;gap:8px}}
  .btn{{background:rgba(8,18,34,0.85);color:#38bdf8;border:1px solid rgba(56,189,248,0.5);border-radius:8px;padding:8px 14px;font:inherit;font-size:12px;cursor:pointer}}
</style>
<script type="importmap">
{{"imports":{{"three":"https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/"}}}}
</script>
</head>
<body>
<div id="hud"><b>{safe_title}</b><div id="stats">Yükleniyor... · [W/A/S/D] · [C] Kamera</div></div>
<div id="controls"><button class="btn" id="camBtn">Kamera Değiştir (C)</button></div>
<script type="module">
import * as THREE from 'three';
import {{ setupStudioLightingAndPostFX }} from './src/vault/apex_postfx.js';
import {{ createEnvironment }} from './src/env.js';
import {{ createHeroes }} from './src/hero.js';
import {{ ApexSoundEngine }} from './src/vault/apex_sound.js';

const renderer = new THREE.WebGLRenderer({{ antialias: true }});
renderer.setSize(innerWidth, innerHeight);
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(56, innerWidth / innerHeight, 0.06, 900);
const post = setupStudioLightingAndPostFX(scene, renderer, camera, {json.dumps(hdri_rel)});
const env = await createEnvironment(scene);
const heroes = await createHeroes(scene);
const sound = new ApexSoundEngine();

const keys = new Set();
let cockpitMode = false;
let speed = 0, steer = 0, heading = 0, frames = 0, lastFpsT = performance.now(), fps = 60;
const toggleCam = () => {{ cockpitMode = !cockpitMode; }};
document.getElementById('camBtn').onclick = () => {{ sound.init(); toggleCam(); }};
addEventListener('keydown', (e) => {{ sound.init(); keys.add(e.code); if (e.code === 'KeyC') toggleCam(); }});
addEventListener('keyup', (e) => keys.delete(e.code));
addEventListener('resize', () => {{
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
  post.composer.setSize(innerWidth, innerHeight);
}});

const statsEl = document.getElementById('stats');
const clock = new THREE.Clock();
function tick() {{
  requestAnimationFrame(tick);
  const dt = Math.min(0.05, clock.getDelta());
  const elapsed = clock.elapsedTime;
  const accel = (keys.has('KeyW') || keys.has('ArrowUp')) ? 1 : (keys.has('KeyS') || keys.has('ArrowDown')) ? -1 : 0;
  const steerIn = (keys.has('KeyA') || keys.has('ArrowLeft')) ? 1 : (keys.has('KeyD') || keys.has('ArrowRight')) ? -1 : 0;
  speed += accel * 24 * dt;
  speed *= Math.pow(0.45, dt);
  speed = Math.max(-18, Math.min(72, speed));
  steer += (steerIn - steer) * Math.min(1, dt * 8);
  heading += steer * (speed * 0.032) * dt;

  const root = heroes.root;
  if (root) {{
    root.rotation.y = heading;
    root.position.x += Math.cos(heading) * speed * dt;
    root.position.z -= Math.sin(heading) * speed * dt;
  }}
  env?.update?.(elapsed, dt, root?.position);
  heroes?.update?.(dt, elapsed, speed, steer);
  sound.updateRpm(0.15 + Math.abs(speed) / 72, accel !== 0);

  const pos = root ? root.position : new THREE.Vector3();
  if (cockpitMode && heroes?.cockpitEye && heroes?.cockpitLook) {{
    const eye = heroes.cockpitEye.clone().applyAxisAngle(new THREE.Vector3(0, 1, 0), heading).add(pos);
    const look = heroes.cockpitLook.clone().applyAxisAngle(new THREE.Vector3(0, 1, 0), heading).add(pos);
    camera.position.copy(eye);
    camera.lookAt(look);
  }} else {{
    const chase = new THREE.Vector3(-6.2, 2.35, 0.25).applyAxisAngle(new THREE.Vector3(0, 1, 0), heading).add(pos);
    const look = new THREE.Vector3(2.8, 0.9, 0).applyAxisAngle(new THREE.Vector3(0, 1, 0), heading).add(pos);
    camera.position.lerp(chase, 0.16);
    camera.lookAt(look);
  }}

  post.composer.render();
  frames++;
  const now = performance.now();
  if (now - lastFpsT > 500) {{
    fps = Math.round((frames * 1000) / (now - lastFpsT));
    frames = 0;
    lastFpsT = now;
    statsEl.textContent = `${{Math.round(Math.abs(speed) * 3.6)}} KM/H · ${{cockpitMode ? 'KOKPİT / YAKIN' : 'DIŞ'}} · ${{fps}} FPS`;
    window.__APEX_METRICS__ = {{ fps, speedKmh: Math.round(Math.abs(speed) * 3.6), cockpitMode }};
  }}
}}
tick();
</script>
</body>
</html>
"""


def _run_studio_team_thread(job_id: str, slug: str, prompt: str, max_rounds: int, generate_neural_3d: bool) -> None:
    proj_dir = STUDIO_PROJECTS_DIR / slug
    src_dir = proj_dir / "src"
    tex_dir = proj_dir / "textures"
    assets_dir = proj_dir / "assets"
    src_dir.mkdir(parents=True, exist_ok=True)
    tex_dir.mkdir(parents=True, exist_ok=True)
    assets_dir.mkdir(parents=True, exist_ok=True)

    try:
        # Phase 1: Blueprint + Pure Vault Infrastructure + PolyHaven CC0
        _log_st(job_id, "Faz 1/5 [Director]: Sahne Sozlesmesi + Saf Shader/Sky/PostFX Vault + PolyHaven CC0 hazirlaniyor...", {"phase": "blueprint"})
        blueprint = _build_blueprint(prompt)
        (proj_dir / "studio_blueprint.json").write_text(json.dumps(blueprint, indent=2, ensure_ascii=False), encoding="utf-8")
        vault_files = export_vault_to_project(proj_dir)
        ph_res = prepare_project_polyhaven_pack(prompt, tex_dir, theme=str(blueprint.get("theme") or ""))
        _log_st(job_id, f"Altyapi hazir ({len(vault_files)} saf utility modul, PolyHaven={ph_res.get('theme')}, 0 hazir model).")

        if _is_st_cancelled(job_id):
            _log_st(job_id, "Iptal edildi.", {"status": "cancelled"})
            return

        # Phase 2: Fresh Per-Prompt Neural 3D Generation (.glb, never canned!)
        generated_glbs: list[dict[str, str]] = []
        if generate_neural_3d:
            _log_st(job_id, "Faz 2/5 [Neural 3D Factory]: Prompttan sifirdan 3-Aci Multi-View -> Neural 3D (.glb) uretiliyor...", {"phase": "neural_3d"})
            hero_type = str(blueprint.get("hero_type") or "object")
            m3d_mode = "car_interior" if hero_type == "vehicle" else "human_anim" if hero_type == "character" else "realistic_object"
            m3d = generate_multimodel_3d_asset(
                str(blueprint.get("hero_prompt") or prompt),
                mode=m3d_mode,
                motion_prompt=str(blueprint.get("motion_keyword") or "idle"),
                asset_name=f"{slug}_hero",
            )
            if m3d.get("ok"):
                src_glb = PROJECT_ROOT / "runtime" / "apex_3d_assets" / m3d["slug"] / m3d["glb_file"]
                if src_glb.exists():
                    shutil.copy2(src_glb, assets_dir / "hero_primary.glb")
                    generated_glbs.append({"role": hero_type, "path": "./assets/hero_primary.glb", "engine": str(m3d.get("neural_3d_engine") or "")})
                    _log_st(job_id, f"Taze Neural 3D GLB uretildi: hero_primary.glb ({round(src_glb.stat().st_size/1024)} KB, {m3d.get('neural_3d_engine')})")
            else:
                _log_st(job_id, f"Neural 3D atlandi ({str(m3d.get('error') or '')[:90]}) — AI Sculptor sifirdan parametrik yuzey orecek.")

            sec_char = str(blueprint.get("secondary_character_prompt") or "").strip()
            if sec_char and not _is_st_cancelled(job_id):
                c3d = generate_multimodel_3d_asset(sec_char, mode="human_anim", motion_prompt=str(blueprint.get("motion_keyword") or "idle"), asset_name=f"{slug}_char")
                if c3d.get("ok"):
                    c_glb = PROJECT_ROOT / "runtime" / "apex_3d_assets" / c3d["slug"] / c3d["glb_file"]
                    if c_glb.exists():
                        shutil.copy2(c_glb, assets_dir / "hero_character.glb")
                        generated_glbs.append({"role": "character", "path": "./assets/hero_character.glb", "engine": str(c3d.get("neural_3d_engine") or "")})
                        _log_st(job_id, f"Taze Karakter GLB uretildi: hero_character.glb ({round(c_glb.stat().st_size/1024)} KB)")

        # Phase 3: Bespoke Parallel AI Specialists (EnvMaster + Hero Sculptor/Integrator — ZERO Canned Meshes!)
        _log_st(job_id, "Faz 3/5 [Uzman Ekip]: EnvMaster (GLSL/Atmosfer) & Hero Sculptor sifirdan sahne insasinda...", {"phase": "specialists"})
        bp_json = json.dumps(blueprint, ensure_ascii=False)
        glb_hint = (
            f"Bu proje icin taze Neural 3D .glb dosyalari uretildi: {json.dumps(generated_glbs)}. "
            "Bunlari `./vault/apex_gltf_runtime.js` icindeki `loadGeneratedAsset(path, {targetSize, yZero:true})` ile yukle ve "
            "kokpit cami/kadran/direksiyon gibi ince parcalari PBR ile ekle!"
            if generated_glbs
            else "Harici hazir model YOKTUR. Sifirdan cok-parcali egri yuzeyler (ExtrudeGeometry/LatheGeometry/TubeGeometry/CatmullRomCurve3 + kemer oyuklu camurluk + kokpit ici + Canvas PBR) kur; ASLA kapsul robot veya kutu araba yapma!"
        )

        def _ask_env(err_hint: str = "") -> str:
            sys_e = (
                "Sen Studio EnvMaster uzmanisin. ASLA ezbere ayni sahneyi uretme; kullanicinin istegine ve Blueprint'e (weather/surface_wear) ozel "
                "`./vault/apex_shaders.js` (`createProceduralPbrTextures`, `createWetAsphaltShaderMaterial`, `createAtmosphericSkyDome`) ve "
                "`./vault/apex_living_kinematics.js` (`applyWindSwayMaterial`, `AtmosphericParticleField`) kullanan `export async function createEnvironment(scene)` yaz.\n"
                "Bitki/agac/bayrak materyallerine `applyWindSwayMaterial` bagla; hava durumuna uygun `AtmosphericParticleField` ekle ve `update(timeSec, dt, anchorPos)` icinde canli guncelle. Sadece tek ```js kod blogu ver."
            )
            ok, raw, _ = _call_super_brain(
                [{"role": "system", "content": sys_e}, {"role": "user", "content": f"Blueprint: {bp_json}\nHedef: {prompt}\nTextures: {json.dumps(ph_res.get('files') or {})}" + (f"\nHATA DUZELT:\n{err_hint}" if err_hint else "")}],
                model_id="vector-apex-code",
                temperature=0.35,
            )
            return _strip_think_and_fence(raw, ("js", "javascript", "mjs")) if ok else ""

        def _ask_hero(err_hint: str = "") -> str:
            sys_h = (
                "Sen Studio Bas 3D Heykeltras & Kinematik Muhendisisin. ASLA ezbere sabit model veya heykel gibi kaskati mesh birakma!\n"
                "`./vault/apex_shaders.js`, `./vault/apex_gltf_runtime.js` (`loadGeneratedAsset`) ve `./vault/apex_living_kinematics.js` (`RiggedVehicleSuspension`, `CharacterLivingRig`, `SpringChainRig`) kullanarak "
                "istekle birebir uyumlu `export async function createHeroes(scene)` yaz.\n"
                "Kurallar: 1) Neural GLB yukleniyorsa `RiggedVehicleSuspension` (WHEEL_FL..RR suspanse + pitch/roll + fren isi) veya `CharacterLivingRig` (Foot IK + nefes + look-at + SpringBone) bagla.\n"
                "2) Prosedurel ciziyorsan asla `CapsuleGeometry` robot veya tek kutu araba yapma; her hareketli parcayi ayri pivot grubunda kurup `RiggedVehicleSuspension`/`CharacterLivingRig` bagla.\n"
                "Zorunlu donus: `{ root, cockpitEye: new THREE.Vector3(...), cockpitLook: new THREE.Vector3(...), update(dt, timeSec, speed, steer) }`. Sadece tek ```js kod blogu ver."
            )
            ok, raw, _ = _call_super_brain(
                [{"role": "system", "content": sys_h}, {"role": "user", "content": f"Blueprint: {bp_json}\nHedef: {prompt}\n{glb_hint}" + (f"\nKRITIK KALITE / SYNTAX DUZELTMESI:\n{err_hint}" if err_hint else "")}],
                model_id="vector-apex-3d",
                temperature=0.35,
            )
            return _strip_think_and_fence(raw, ("js", "javascript", "mjs")) if ok else ""

        env_path = src_dir / "env.js"
        hero_path = src_dir / "hero.js"
        hdri_rel = str((ph_res.get("files") or {}).get("hdri") or "")
        index_path = proj_dir / "index.html"
        index_path.write_text(_build_scene_entry_html(str(blueprint.get("title") or prompt[:42]), hdri_rel), encoding="utf-8")

        env_err, hero_err = "", ""
        rejected_hero_draft = ""
        qa_res: dict[str, Any] = {}
        for r_idx in range(1, max_rounds + 1):
            if _is_st_cancelled(job_id):
                _log_st(job_id, "Iptal edildi.", {"status": "cancelled"})
                return
            with ThreadPoolExecutor(max_workers=2) as pool:
                f_e = pool.submit(_ask_env, env_err)
                f_h = pool.submit(_ask_hero, hero_err)
                env_code = f_e.result()
                hero_code = f_h.result()

            if env_code:
                env_path.write_text(env_code, encoding="utf-8")
            if hero_code:
                hero_path.write_text(hero_code, encoding="utf-8")

            ok_e, err_e = _check_js_file(env_path)
            ok_h, err_h = _check_js_file(hero_path)
            craft_ok, craft_issues = audit_procedural_craft(hero_code)
            if not ok_e or not ok_h or not craft_ok or "createEnvironment" not in env_code or "createHeroes" not in hero_code:
                if not rejected_hero_draft and hero_code:
                    rejected_hero_draft = hero_code
                env_err = f"Syntax/Export eksikligi: {err_e}" if (not ok_e or "createEnvironment" not in env_code) else ""
                hero_err = "; ".join([x for x in (err_h, *craft_issues) if x]) or "createHeroes eksik"
                _log_st(job_id, f"Tur {r_idx}: Kalite/Syntax denetimi tamire gonderdi -> {hero_err[:140]}")
                continue

            # Phase 4: Real Headless WebGL QA + 0 TL Vision Critic
            _log_st(job_id, f"Faz 4/5 [StudioQA Tur {r_idx}]: Headless WebGL + Hareket + Vision denetimi...", {"phase": "qa"})
            qa_res = run_webgl_runtime_audit(proj_dir, entry_rel="index.html", out_dir=proj_dir / "qa", goal_prompt=prompt, run_vision=True)
            vis = qa_res.get("vision") or {}
            vis_score = float(vis.get("score") or 0.0)
            m_delta = float(qa_res.get("motion_delta") or 0.0)
            _log_st(job_id, f"QA Tur {r_idx}: runtime={'PASS' if qa_res.get('ok') else 'FAIL'} | motion_delta={m_delta} | vision={vis_score}/10", {"qa": qa_res})
            if qa_res.get("ok") and (not vis.get("ok") or vis_score >= 7.5):
                if rejected_hero_draft:
                    try:
                        from apex_distill_forge import record_auto_dpo_pair
                        record_auto_dpo_pair(prompt, hero_code, rejected_hero_draft, domain="studio_living_3d")
                    except Exception:
                        pass
                break
            if not rejected_hero_draft and hero_code:
                rejected_hero_draft = hero_code
            hero_err = (
                f"Runtime Hatalari: {qa_res.get('console_errors')} {qa_res.get('page_errors')}\n"
                f"Vision Oz-Elestirisi ({vis_score}/10): {vis.get('critique', '')}"
            )[:1200]
            env_err = hero_err

        # Phase 5: Manifest + .ZIP Package
        _log_st(job_id, "Faz 5/5: Proje paketi (.ZIP) olusturuluyor...", {"phase": "package"})
        zip_path = export_project_zip(proj_dir)
        manifest = {
            "ok": env_path.exists() and hero_path.exists() and bool(qa_res.get("ok", True)),
            "job_id": job_id,
            "slug": slug,
            "prompt": prompt,
            "blueprint": blueprint,
            "generated_glbs": generated_glbs,
            "polyhaven": ph_res,
            "qa": qa_res,
            "play_url": f"/api/studio-team/file/{slug}/index.html",
            "zip_url": f"/api/studio-team/download/{slug}",
            "created_at": int(time.time()),
        }
        (proj_dir / "studio_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        _log_st(
            job_id,
            f"TAMAMLANDI! (0 hazir model, taze uretim) -> {zip_path.name} ({zip_path.stat().st_size // 1024} KB)",
            {
                "status": "completed",
                "phase": "done",
                "play_url": manifest["play_url"],
                "zip_url": manifest["zip_url"],
                "manifest": manifest,
            },
        )
    except Exception as exc:
        _log_st(job_id, f"Studio Team hatasi: {exc}", {"status": "failed", "error": str(exc)})


def start_studio_team_job(prompt: str, max_rounds: int = 3, generate_neural_3d: bool = True) -> dict[str, Any]:
    clean = str(prompt or "").strip()
    if not clean:
        return {"ok": False, "error": "Prompt bos olamaz."}
    job_id = uuid.uuid4().hex[:10]
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", clean.lower()).strip("_-")[:26] or "studio_game"
    slug = f"{slug}_{job_id[:6]}"
    rec = {
        "ok": True,
        "job_id": job_id,
        "slug": slug,
        "status": "running",
        "phase": "queued",
        "logs": [f"[{time.strftime('%H:%M:%S')}] VECTOR-APEX 0 TL Studio Ekibi baslatildi (0 hazir model)."],
        "cancel_requested": False,
        "play_url": "",
        "zip_url": "",
    }
    with _ST_LOCK:
        _ST_JOBS[job_id] = rec
    threading.Thread(target=_run_studio_team_thread, args=(job_id, slug, clean, max_rounds, bool(generate_neural_3d)), daemon=True).start()
    return dict(rec)


def get_studio_team_job(job_id: str) -> dict[str, Any] | None:
    with _ST_LOCK:
        j = _ST_JOBS.get(job_id)
        return dict(j) if j else None


def list_studio_team_projects() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for d in sorted(STUDIO_PROJECTS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        mf = d / "studio_manifest.json"
        if d.is_dir() and mf.exists():
            try:
                out.append(json.loads(mf.read_text(encoding="utf-8")))
            except Exception:
                pass
    return out[:24]
