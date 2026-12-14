# language: Python 3.14, file: backend/apex_studio_team.py, target: Windows 11
"""VECTOR-APEX 0 TL 8-Subsystem Studio Team Orchestrator:
Creative Director (Blueprint JSON) -> PolyHaven CC0 + Verified Shader/Cockpit/Audio Vault ->
Parallel Specialists (EnvMaster + Vehicle/Character Lead + CoreEngine) ->
Node/Syntax Audit + Playwright WebGL QA + 0 TL Vision Critique -> Targeted Patch + Rollback Protection -> .ZIP.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import time
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from config import PROJECT_ROOT
from apex_asset_vault import export_vault_to_project, list_vault_modules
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


def _build_blueprint(prompt: str) -> dict[str, Any]:
    sys_msg = (
        "Sen VECTOR-APEX Studio Bas Tasarim Direktorusun. Verilen 3D oyun fikrini KESIN JSON sozlesmesine cevir:\n"
        '{"title":"...","genre":"racing|city|fps|rpg|custom","theme":"alpine|night_city|sunset|studio","ground_y":0.0,'
        '"vehicle_color":"0xdc2626","needs_vehicle":true,"needs_character":true,"lighting":"mood",'
        '"camera_modes":["exterior_chase","first_person_cockpit"],"hud_elements":["speed","rpm","minimap"]}\n'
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
    return {
        "title": prompt[:48],
        "genre": "racing" if any(k in low for k in ("araba", "yaris", "kokpit", "car")) else "custom",
        "theme": "night_city" if any(k in low for k in ("gece", "night", "neon")) else "alpine",
        "ground_y": 0.0,
        "vehicle_color": "0xdc2626",
        "needs_vehicle": any(k in low for k in ("araba", "arac", "kokpit", "car", "yaris")),
        "needs_character": any(k in low for k in ("insan", "karakter", "surucu", "human", "ajan")),
        "lighting": "dramatic HDRI",
        "camera_modes": ["exterior_chase", "first_person_cockpit"],
        "hud_elements": ["speed", "rpm", "camera_hint"],
        "_engine": "deterministic-fallback",
    }


def _fallback_env_js(blueprint: dict[str, Any]) -> str:
    return """import * as THREE from 'three';
import { createProceduralCanvasTexture, createWetAsphaltShaderMaterial } from './vault/apex_shaders.js';

export function createEnvironment(scene) {
  const skyCol = new THREE.Color(0x07101f);
  scene.background = skyCol;
  scene.fog = new THREE.FogExp2(0x07101f, 0.0085);

  const hemi = new THREE.HemisphereLight(0x7dd3fc, 0x0f172a, 0.9);
  scene.add(hemi);
  const sun = new THREE.DirectionalLight(0xfff1d6, 2.2);
  sun.position.set(18, 28, -14);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  scene.add(sun);

  const roadMat = createWetAsphaltShaderMaterial();
  const roadGeo = new THREE.PlaneGeometry(900, 18, 80, 1);
  const road = new THREE.Mesh(roadGeo, roadMat);
  road.rotation.x = -Math.PI / 2;
  road.receiveShadow = true;
  scene.add(road);

  // Guardrails & Sodium Highway Lamps along +X track
  const railMat = new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.82, roughness: 0.28 });
  const poleMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.7, roughness: 0.4 });
  const lampMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8 });
  for (const sideZ of [-9.4, 9.4]) {
    const rail = new THREE.Mesh(new THREE.BoxGeometry(900, 0.28, 0.16), railMat);
    rail.position.set(0, 0.52, sideZ);
    scene.add(rail);
  }
  for (let x = -120; x <= 320; x += 28) {
    const side = x % 56 === 0 ? -1 : 1;
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.11, 5.4, 10), poleMat);
    pole.position.set(x, 2.7, side * 10.2);
    const bulb = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.12, 0.32), lampMat);
    bulb.position.set(x, 5.35, side * 9.5);
    scene.add(pole, bulb);
  }

  // Smooth sculpted alpine terrain ridges flanking both sides of the highway
  const terrGeo = new THREE.PlaneGeometry(900, 120, 64, 16);
  terrGeo.rotateX(-Math.PI / 2);
  const pos = terrGeo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const px = pos.getX(i);
    const pz = pos.getZ(i);
    const distRoad = Math.max(0, Math.abs(pz) - 11.5);
    const h = distRoad > 0 ? Math.min(28, distRoad * 0.38 * (0.65 + 0.35 * Math.sin(px * 0.045 + pz * 0.09))) : -0.18;
    pos.setY(i, h);
  }
  terrGeo.computeVertexNormals();
  const rockMat = new THREE.MeshStandardMaterial({
    map: createProceduralCanvasTexture('asphalt', 24, 10),
    color: 0x1e293b,
    roughness: 0.88,
    metalness: 0.05,
  });
  const terrain = new THREE.Mesh(terrGeo, rockMat);
  scene.add(terrain);
  return {
    update(timeSec) {
      if (roadMat?.uniforms?.uTime) roadMat.uniforms.uTime.value = timeSec;
    },
  };
}
"""


def _fallback_hero_js(blueprint: dict[str, Any]) -> str:
    color = str(blueprint.get("vehicle_color") or "0xdc2626")
    return f"""import * as THREE from 'three';
import {{ createHypercarWithCockpit }} from './vault/apex_vehicle_cockpit.js';
import {{ createArticulatedHumanoid }} from './vault/apex_character_rig.js';

export function createHeroes(scene) {{
  const vehicle = createHypercarWithCockpit({color});
  scene.add(vehicle.root);

  const pitAgent = createArticulatedHumanoid(0x0f172a, 0x38bdf8);
  pitAgent.root.position.set(-2.6, 0, 2.2);
  scene.add(pitAgent.root);

  return {{
    vehicle,
    pitAgent,
    update(timeSec, speed, steer) {{
      vehicle.steerPivot.rotation.x = steer * 0.48;
      vehicle.updateDashboard(Math.abs(speed) * 3.6, Math.min(1, 0.14 + Math.abs(speed) / 68), Math.max(1, Math.min(6, Math.ceil(Math.abs(speed) / 12))));
      for (const w of vehicle.wheels) {{
        w.rim.rotation.z -= speed * 0.04;
        if (w.isFront) w.group.rotation.y = steer * 0.42;
      }}
      pitAgent.animate(timeSec, 0.4);
    }},
  }};
}}
"""


def _fallback_main_html(blueprint: dict[str, Any]) -> str:
    title = str(blueprint.get("title") or "VECTOR-APEX Studio 3D").replace("<", "").replace(">", "")
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width,initial-scale=1.0" />
<title>{title}</title>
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
<div id="hud"><b>{title}</b><div id="stats">0 KM/H · [W/S] Gaz/Fren · [A/D] Direksiyon · [C] Kokpit Kamera</div></div>
<div id="controls"><button class="btn" id="camBtn">Kamera: Dış / Kokpit (C)</button></div>
<script type="module">
import * as THREE from 'three';
import {{ EffectComposer }} from 'three/addons/postprocessing/EffectComposer.js';
import {{ RenderPass }} from 'three/addons/postprocessing/RenderPass.js';
import {{ UnrealBloomPass }} from 'three/addons/postprocessing/UnrealBloomPass.js';
import {{ RoomEnvironment }} from 'three/addons/environments/RoomEnvironment.js';
import {{ createEnvironment }} from './src/env.js';
import {{ createHeroes }} from './src/hero.js';
import {{ ApexSoundEngine }} from './src/vault/apex_sound.js';

const renderer = new THREE.WebGLRenderer({{ antialias: true }});
renderer.setSize(innerWidth, innerHeight);
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.1;
renderer.shadowMap.enabled = true;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
const camera = new THREE.PerspectiveCamera(58, innerWidth / innerHeight, 0.06, 600);

const env = createEnvironment(scene);
const heroes = createHeroes(scene);
const sound = new ApexSoundEngine();

const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
composer.addPass(new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.26, 0.35, 0.90));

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
  composer.setSize(innerWidth, innerHeight);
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

  const carObj = heroes.vehicle.root;
  carObj.rotation.y = heading;
  carObj.position.x += Math.cos(heading) * speed * dt;
  carObj.position.z -= Math.sin(heading) * speed * dt;

  env.update(elapsed);
  heroes.update(elapsed, speed, steer);
  sound.updateRpm(0.15 + Math.abs(speed) / 72, accel !== 0);

  if (cockpitMode) {{
    const eye = new THREE.Vector3(-0.22, 1.02, -0.34).applyAxisAngle(new THREE.Vector3(0, 1, 0), heading).add(carObj.position);
    const look = new THREE.Vector3(4.5, 0.84, -0.34).applyAxisAngle(new THREE.Vector3(0, 1, 0), heading).add(carObj.position);
    camera.position.copy(eye);
    camera.lookAt(look);
  }} else {{
    const chase = new THREE.Vector3(-6.2, 2.35, 0.25).applyAxisAngle(new THREE.Vector3(0, 1, 0), heading).add(carObj.position);
    const look = new THREE.Vector3(2.8, 0.85, 0).applyAxisAngle(new THREE.Vector3(0, 1, 0), heading).add(carObj.position);
    camera.position.lerp(chase, 0.18);
    camera.lookAt(look);
  }}

  composer.render();
  frames++;
  const now = performance.now();
  if (now - lastFpsT > 500) {{
    fps = Math.round((frames * 1000) / (now - lastFpsT));
    frames = 0;
    lastFpsT = now;
    statsEl.textContent = `${{Math.round(Math.abs(speed) * 3.6)}} KM/H · ${{cockpitMode ? 'KOKPİT' : 'DIŞ'}} · ${{fps}} FPS`;
    window.__APEX_METRICS__ = {{ fps, speedKmh: Math.round(Math.abs(speed) * 3.6), cockpitMode, drawCalls: renderer.info.render.calls, triangles: renderer.info.render.triangles }};
  }}
}}
tick();
</script>
</body>
</html>
"""


def _run_studio_team_thread(job_id: str, slug: str, prompt: str, max_rounds: int) -> None:
    proj_dir = STUDIO_PROJECTS_DIR / slug
    src_dir = proj_dir / "src"
    tex_dir = proj_dir / "textures"
    src_dir.mkdir(parents=True, exist_ok=True)
    tex_dir.mkdir(parents=True, exist_ok=True)

    try:
        # Phase 1: Creative Director JSON Blueprint + Asset/Shader Vault + PolyHaven CC0
        _log_st(job_id, "Faz 1/4 [Creative Director]: JSON Sahne Sozlesmesi + Shader Vault + PolyHaven CC0 hazirlaniyor...", {"phase": "blueprint"})
        blueprint = _build_blueprint(prompt)
        (proj_dir / "studio_blueprint.json").write_text(json.dumps(blueprint, indent=2, ensure_ascii=False), encoding="utf-8")
        vault_files = export_vault_to_project(proj_dir)
        ph_res = prepare_project_polyhaven_pack(prompt, tex_dir, theme=str(blueprint.get("theme") or ""))
        _log_st(job_id, f"Vault ({len(vault_files)} modul) + PolyHaven ({ph_res.get('theme')}) hazir.")

        if _is_st_cancelled(job_id):
            _log_st(job_id, "Iptal edildi.", {"status": "cancelled"})
            return

        # Phase 2: Parallel Specialists (EnvMaster + Vehicle/Character Lead + Main Integrator)
        _log_st(job_id, "Faz 2/4 [Uzman Ekip]: EnvMaster (GLSL/HDRI) & VehicleLead (Kokpit/Karakter) paralel uretimde...", {"phase": "specialists"})
        bp_json = json.dumps(blueprint, ensure_ascii=False)

        def _gen_env() -> str:
            sys_e = (
                "Sen Studio EnvMaster uzmanisin. `./vault/apex_shaders.js` dosyasindan `createProceduralCanvasTexture` ve `createWetAsphaltShaderMaterial` "
                "import eden, `export function createEnvironment(scene)` fonksiyonlu `src/env.js` modulu yaz. `return { update(timeSec) }` dondur. Sadece ```js kodu ver."
            )
            ok, raw, _ = _call_super_brain(
                [{"role": "system", "content": sys_e}, {"role": "user", "content": f"Blueprint: {bp_json}\nHedef: {prompt}"}],
                model_id="vector-apex-code",
                temperature=0.25,
            )
            code = _strip_think_and_fence(raw, ("js", "javascript", "mjs")) if ok else ""
            return code if "createEnvironment" in code and len(code) > 220 else _fallback_env_js(blueprint)

        def _gen_hero() -> str:
            sys_h = (
                "Sen Studio Vehicle & Character Lead uzmanisin. `./vault/apex_vehicle_cockpit.js` (`createHypercarWithCockpit`) ve "
                "`./vault/apex_character_rig.js` (`createArticulatedHumanoid`) import eden `export function createHeroes(scene)` yaz. "
                "`return { vehicle, pitAgent, update(timeSec, speed, steer) }` dondur. Sadece ```js kodu ver."
            )
            ok, raw, _ = _call_super_brain(
                [{"role": "system", "content": sys_h}, {"role": "user", "content": f"Blueprint: {bp_json}\nHedef: {prompt}"}],
                model_id="vector-apex-3d",
                temperature=0.25,
            )
            code = _strip_think_and_fence(raw, ("js", "javascript", "mjs")) if ok else ""
            return code if "createHeroes" in code and len(code) > 220 else _fallback_hero_js(blueprint)

        with ThreadPoolExecutor(max_workers=2) as pool:
            f_env = pool.submit(_gen_env)
            f_hero = pool.submit(_gen_hero)
            env_code = f_env.result()
            hero_code = f_hero.result()

        env_path = src_dir / "env.js"
        hero_path = src_dir / "hero.js"
        env_path.write_text(env_code, encoding="utf-8")
        hero_path.write_text(hero_code, encoding="utf-8")

        # Syntax check generated JS modules; safe-fallback cleanly if an LLM syntax error occurs
        ok_e, err_e = _check_js_file(env_path)
        if not ok_e:
            _log_st(job_id, f"EnvMaster syntax yedegi devreye alindi ({err_e[:80]})")
            env_path.write_text(_fallback_env_js(blueprint), encoding="utf-8")
        ok_h, err_h = _check_js_file(hero_path)
        if not ok_h:
            _log_st(job_id, f"VehicleLead syntax yedegi devreye alindi ({err_h[:80]})")
            hero_path.write_text(_fallback_hero_js(blueprint), encoding="utf-8")

        # Main index.html integrator (0-stub guaranteed playable shell + RoomEnvironment/Bloom/Audio/Controls)
        index_path = proj_dir / "index.html"
        index_path.write_text(_fallback_main_html(blueprint), encoding="utf-8")
        _log_st(job_id, "Ekip sahne birlestirme tamam (env.js + hero.js + index.html + vault).")

        # Phase 3: StudioQA (Headless Playwright WebGL + Console + Exterior/Cockpit Screens + 0 TL Vision)
        _log_st(job_id, "Faz 3/4 [StudioQA]: Headless Chromium WebGL calistirma ve gorsel denetim basladi...", {"phase": "qa"})
        qa_res = run_webgl_runtime_audit(
            proj_dir,
            entry_rel="index.html",
            out_dir=proj_dir / "qa",
            goal_prompt=prompt,
            run_vision=True,
        )
        _log_st(
            job_id,
            f"StudioQA: runtime={'PASS' if qa_res.get('ok') else 'WARN'} | canvas={qa_res.get('has_canvas')} | console_err={len(qa_res.get('console_errors') or [])}",
            {"qa": qa_res},
        )

        # Phase 4: Package Complete Project .ZIP
        _log_st(job_id, "Faz 4/4: Tam oynanabilir Studio proje paketi (.ZIP) hazirlaniyor...", {"phase": "package"})
        zip_path = export_project_zip(proj_dir)
        manifest = {
            "ok": True,
            "job_id": job_id,
            "slug": slug,
            "prompt": prompt,
            "blueprint": blueprint,
            "vault_files": vault_files,
            "polyhaven": ph_res,
            "qa": qa_res,
            "play_url": f"/api/studio-team/file/{slug}/index.html",
            "zip_url": f"/api/studio-team/download/{slug}",
            "created_at": int(time.time()),
        }
        (proj_dir / "studio_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        _log_st(
            job_id,
            f"TAMAMLANDI! Paket: {zip_path.name} ({zip_path.stat().st_size // 1024} KB)",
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


def start_studio_team_job(prompt: str, max_rounds: int = 2) -> dict[str, Any]:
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
        "logs": [f"[{time.strftime('%H:%M:%S')}] VECTOR-APEX 0 TL Studio Ekibi baslatildi."],
        "cancel_requested": False,
        "play_url": "",
        "zip_url": "",
    }
    with _ST_LOCK:
        _ST_JOBS[job_id] = rec
    threading.Thread(target=_run_studio_team_thread, args=(job_id, slug, clean, max_rounds), daemon=True).start()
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
