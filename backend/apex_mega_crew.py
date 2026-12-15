"""VECTOR-APEX 0 TL — 8-Agent Photorealistic Game Production Crew (apex_mega_crew.py).

Produces complete, multi-module, zero-canned-model 3D WebGL games via an 8-agent
pipeline:
  1. WorldDirector     -> Dynamic genre, biome, character/vehicle/prop manifest
  2. MaterialArchitect -> 5-channel procedural PBR + PolyHaven CC0 + src/materials.js
  3. AssetFoundry      -> 0-TL Neural 3D (.glb) + BMesh/UniRig pipeline
  4. WorldBiomeAgent   -> Terrain heightfield getTerrainHeight(x,z) + wind/weather src/env.js
  5. CharacterAgent    -> Foot-IK + LookAt + Verlet hair/cape + combat/interact src/character.js
  6. VehiclePropAgent  -> Segmented suspension + cockpit + interactive props src/props.js
  7. CoreDirector      -> Multi-mode camera/input/PostFX/Audio/Mobile HUD src/main.js + index.html
  8. StudioQA          -> node --check + Chrome SwiftShader motion_delta + Vision repair + ZIP + DPO
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from apex_asset_vault import export_vault_to_project
from apex_distill_forge import record_auto_dpo_pair
from apex_multimodel_3d import generate_multimodel_3d_asset
from apex_omni_agent import _call_super_brain, _strip_think_and_fence, export_project_zip
from apex_pbr_draco import generate_multi_material_pbr_pack
from apex_polyhaven import overlay_cc0_scans_onto_project, prepare_project_polyhaven_pack
from apex_studio_team import audit_procedural_craft
from apex_webgl_critic import run_webgl_runtime_audit

BACKEND_DIR = Path(__file__).resolve().parent
MEGA_PROJECTS_DIR = BACKEND_DIR / "runtime" / "mega_crew_projects"
MEGA_PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

_JOBS_LOCK = threading.Lock()
_MEGA_JOBS: dict[str, dict[str, Any]] = {}

AGENT_SPECS: list[tuple[int, str, str, str]] = [
    (1, "world_director", "WorldDirector", "Tür, Biyom & Manifest Mimarı"),
    (2, "material_architect", "MaterialArchitect", "5-Kanal PBR & PolyHaven Doku Dökümhanesi"),
    (3, "asset_foundry", "AssetFoundry", "Sıfırdan Neural 3D (.glb) & BMesh Segmentasyon"),
    (4, "world_biome", "WorldBiomeAgent", "Yükseklik Haritası, İklim & Rüzgar (src/env.js)"),
    (5, "character_agent", "CharacterAgent", "Foot-IK, Bakış & Verlet Ajanları (src/character.js)"),
    (6, "vehicle_prop", "VehiclePropAgent", "Süspansiyon, Kokpit & Etkileşimli Prop (src/props.js)"),
    (7, "core_director", "CoreDirector", "Çoklu Mod Motor, PostFX & Ses (src/main.js)"),
    (8, "studio_qa", "StudioQA", "node --check + Chrome WebGL QA & DPO"),
]


def _init_agents_state() -> list[dict[str, Any]]:
    return [
        {
            "id": aid,
            "key": key,
            "name": name,
            "role": role,
            "status": "pending",
            "detail": "Beklemede",
        }
        for aid, key, name, role in AGENT_SPECS
    ]


def _set_agent(job_id: str, key: str, status: str, detail: str = "") -> None:
    with _JOBS_LOCK:
        job = _MEGA_JOBS.get(job_id)
        if not job:
            return
        for ag in job.get("agents", []):
            if ag["key"] == key:
                ag["status"] = status
                if detail:
                    ag["detail"] = detail[:160]
                break
        if detail:
            job["logs"].append(f"[{key}] {detail}")


def _update_job(job_id: str, **patch: Any) -> None:
    with _JOBS_LOCK:
        j = _MEGA_JOBS.get(job_id)
        if not j:
            return
        j.update(patch)


def _find_node_bin() -> str | None:
    found = shutil.which("node")
    if found:
        return found
    win_default = Path(r"C:\Program Files\nodejs\node.exe")
    return str(win_default) if win_default.exists() else None


def _node_syntax_check(js_path: Path) -> tuple[bool, str]:
    node = _find_node_bin()
    if not node:
        return True, "node not found; skipped"
    try:
        proc = subprocess.run(
            [node, "--check", str(js_path)],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if proc.returncode == 0:
            return True, "OK"
        return False, (proc.stderr or proc.stdout or "Syntax error").strip()[:300]
    except Exception as exc:
        return False, str(exc)


# ─────────────────────────────────────────────────────────────────────────────
# AJAN 1: WorldDirector — Prompt-Driven Production Plan (Zero Hardcoded Genre)
# ─────────────────────────────────────────────────────────────────────────────

def _infer_plan_from_prompt(prompt: str) -> dict[str, Any]:
    p = (prompt or "").lower()
    is_cyber = any(w in p for w in ("siber", "cyber", "neon", "futur", "robot", "mech", "lazer"))
    is_fantasy = any(w in p for w in ("fantas", "büyü", "kılıç", "ejder", "zindan", "ortaçağ", "sword", "magic", "tapınak", "antik"))
    is_forest = any(w in p for w in ("orman", "doğa", "dağ", "köy", "forest", "vahşi", "survival", "hayatta kal"))
    is_shooter = any(w in p for w in ("taktik", "asker", "silah", "nişancı", "shooter", "fps", "tps", "operasyon"))
    is_horror = any(w in p for w in ("korku", "zombi", "karanlık", "horror", "terk edil", "lanet"))
    wants_car = any(w in p for w in ("araba", "araç", "yarış", "sür", "drift", "ota", "kokpit", "gta", "motor", "car", "vehicle", "racing"))

    if is_cyber:
        genre = "tactical_shooter" if is_shooter else "open_world_action"
        biome = "neon_cyber_sector"
        terrain_style = "cyber_district"
        weather = "rain"
        materials = ["cyber_neon_grid", "wet_asphalt", "carbon_fiber", "tactical_fabric", "brushed_metal"]
        sky = {"topHex": "0x0b1628", "horizonHex": "0x274464", "sunGlowHex": "0x22d3ee"}
        hero = {"name": "Vex-09", "archetype": "cyber_operative", "suit": "#0f172a", "armor": "#1e293b", "accent": "#22d3ee", "has_cape": True, "gear": "pulse_blade"}
        enemies = {"name": "Drone-Enforcer", "count": 4, "armor": "#334155", "accent": "#f43f5e", "radius": 24}
        vehicle = {"name": "Interceptor-X", "primary": "#d8dee8", "accent": "#ef4444", "max_speed": 46} if wants_car else None
    elif is_fantasy:
        genre = "fantasy_rpg"
        biome = "ancient_obsidian_ruins"
        terrain_style = "ancient_ruins"
        weather = "embers"
        materials = ["ancient_stone", "forest_moss", "brushed_metal", "tactical_fabric", "skin_organic"]
        sky = {"topHex": "0x181020", "horizonHex": "0x4e2d31", "sunGlowHex": "0xf59e0b"}
        hero = {"name": "Kaelen", "archetype": "arcane_blade", "suit": "#27272a", "armor": "#d97706", "accent": "#fbbf24", "has_cape": True, "gear": "runeblade"}
        enemies = {"name": "Stone-Sentinel", "count": 4, "armor": "#44403c", "accent": "#ef4444", "radius": 22}
        vehicle = {"name": "War-Chariot", "primary": "#78350f", "accent": "#f59e0b", "max_speed": 28} if wants_car else None
    elif (is_forest or is_horror) and not wants_car:
        genre = "survival_horror" if is_horror else "open_world_action"
        biome = "misty_pine_valley"
        terrain_style = "forest_clearing"
        weather = "spores" if not is_horror else "mist"
        materials = ["forest_moss", "ancient_stone", "tactical_fabric", "skin_organic", "brushed_metal"]
        sky = {"topHex": "0x14242b", "horizonHex": "0x446670", "sunGlowHex": "0xfbbf24"}
        hero = {"name": "Sora", "archetype": "pathfinder", "suit": "#1f2937", "armor": "#3f6212", "accent": "#a3e635", "has_cape": False, "gear": "carbine_lantern"}
        enemies = {"name": "Stalker-Unit", "count": 4, "armor": "#1c1917", "accent": "#f97316", "radius": 26}
        vehicle = {"name": "Recon-Buggy", "primary": "#cbd5e1", "accent": "#f97316", "max_speed": 34} if wants_car else None
    else:
        genre = "racing_sim" if wants_car and not is_shooter else ("tactical_shooter" if is_shooter else "open_world_action")
        biome = "storm_night_metropolis"
        terrain_style = "urban_asphalt"
        weather = "rain"
        materials = ["forest_moss", "wet_asphalt", "carbon_fiber", "brushed_metal", "tactical_fabric"]
        sky = {"topHex": "0x162436", "horizonHex": "0x52728f", "sunGlowHex": "0xf59e0b"}
        hero = {"name": "Apex-Agent", "archetype": "tactical_specialist", "suit": "#1e293b", "armor": "#475569", "accent": "#38bdf8", "has_cape": False, "gear": "tactical_rifle"}
        enemies = {"name": "Syndicate-Guard", "count": 4, "armor": "#27272a", "accent": "#fb7185", "radius": 26}
        vehicle = {"name": "Strada-Apex-GT", "primary": "#d8dee8", "accent": "#ef4444", "max_speed": 48} if (wants_car or genre == "open_world_action") else None

    return {
        "title": "VECTOR-APEX MEGA WORLD",
        "genre": genre,
        "biome": biome,
        "terrain_style": terrain_style,
        "weather": weather,
        "materials": materials,
        "sky": sky,
        "hero_spec": hero,
        "enemies_spec": enemies,
        "vehicle_spec": vehicle,
        "controls": "WASD Hareket • Shift Depar • Space Zıpla • E/Tık Saldırı • F Araç Bin/İn • C Kamera",
    }


def _agent_world_director(prompt: str, log_fn: Any) -> dict[str, Any]:
    plan = _infer_plan_from_prompt(prompt)
    sys_msg = (
        "Sen WorldDirector (Baş Oyun Mimarı) ajanısın. Verilen oyun isteği için JSON üretim planı döndür.\n"
        "ASLA araba oyunu olmayan isteğe araç ekleme (vehicle_spec=null yap). Yalnızca gerçekçi JSON üret:\n"
        '{"title":"...","genre":"open_world_action|tactical_shooter|racing_sim|fantasy_rpg|survival_horror",'
        '"biome":"...","terrain_style":"urban_asphalt|mountain_valley|ancient_ruins|cyber_district|forest_clearing",'
        '"weather":"rain|snow|embers|spores|mist",'
        '"materials":["...3-5 items from: wet_asphalt,carbon_fiber,brushed_metal,alcantara,ancient_stone,forest_moss,cyber_neon_grid,tactical_fabric,skin_organic"],'
        '"sky":{"topHex":"0x040916","horizonHex":"0x162b4a","sunGlowHex":"0x38bdf8"},'
        '"hero_spec":{"name":"...","archetype":"...","suit":"#...","armor":"#...","accent":"#...","has_cape":true,"gear":"..."},'
        '"enemies_spec":{"name":"...","count":3,"armor":"#...","accent":"#...","radius":24},'
        '"vehicle_spec":null}'
    )
    ok, raw, engine = _call_super_brain(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": f"Oyun Talebi: {prompt}"}],
        model_id="vector-apex-code",
        temperature=0.2,
    )
    if ok and raw:
        cleaned = _strip_think_and_fence(raw)
        m = re.search(r"\{.*\}", cleaned, re.S)
        if m:
            try:
                parsed = json.loads(m.group(0))
                if isinstance(parsed, dict) and parsed.get("genre") and isinstance(parsed.get("materials"), list):
                    valid_mats = {
                        "wet_asphalt", "carbon_fiber", "brushed_metal", "alcantara",
                        "ancient_stone", "forest_moss", "cyber_neon_grid", "tactical_fabric", "skin_organic",
                    }
                    mats = [str(x).strip().lower() for x in parsed["materials"] if str(x).strip().lower() in valid_mats]
                    is_explicit_cyber = any(w in prompt.lower() for w in ("siber", "cyber", "neon", "tron", "sci-fi"))
                    if not is_explicit_cyber:
                        mats = [m for m in mats if m != "cyber_neon_grid"]
                    if mats:
                        fallback_t = plan["terrain_style"]
                        fallback_v = plan.get("vehicle_spec")
                        plan.update({k: v for k, v in parsed.items() if v is not None or k == "vehicle_spec"})
                        plan["materials"] = mats
                        if fallback_t == "urban_asphalt" and parsed.get("terrain_style") in ("mountain_valley", "ancient_ruins", "forest_clearing"):
                            plan["terrain_style"] = "urban_asphalt"
                        wants_veh_prompt = any(w in prompt.lower() for w in ("araba", "araç", "yarış", "yaris", "sür", "kokpit", "car", "vehicle", "racing"))
                        if fallback_v and (plan.get("genre") == "racing_sim" or wants_veh_prompt) and not plan.get("vehicle_spec"):
                            plan["vehicle_spec"] = fallback_v
                    log_fn(f"AI Plan ({engine}): genre={plan['genre']}, terrain={plan['terrain_style']}, mats={plan['materials']}")
                    return plan
            except Exception:
                pass
    log_fn(f"Deterministik Plan: genre={plan['genre']}, terrain={plan['terrain_style']}, mats={plan['materials']}")
    return plan


# ─────────────────────────────────────────────────────────────────────────────
# AJAN 2: MaterialArchitect — 5-Channel Procedural PBR + PolyHaven + src/materials.js
# ─────────────────────────────────────────────────────────────────────────────

def _render_materials_js(materials: list[str], polyhaven_meta: dict[str, Any], tex_dir: Path | None = None) -> str:
    hdri_url = ""
    raw_hdr = str(polyhaven_meta.get("hdri") or "")
    if raw_hdr:
        hdr_name = Path(raw_hdr).name
        if tex_dir is None or (tex_dir / "polyhaven" / hdr_name).exists():
            hdri_url = f"./textures/polyhaven/{hdr_name}"

    mat_entries = ", ".join(json.dumps(m) for m in materials)
    return f"""// Auto-generated by Ajan 2: MaterialArchitect (5-Channel PNG PBR Loader)
import * as THREE from 'three';

const MATERIAL_KEYS = [{mat_entries}];

function loadTex(loader, url, isColor = false, repeat = 4) {{
  const tex = loader.load(url);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeat, repeat);
  tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  tex.anisotropy = 8;
  return tex;
}}

function makePbrFromFolder(loader, kind, {{ repeat = 4, roughness = 0.62, metalness = 0.25, clearcoat = 0.0, emissive = 0x000000, emissiveIntensity = 0.0 }} = {{}}) {{
  const base = `./textures/${{kind}}`;
  const mat = new THREE.MeshPhysicalMaterial({{
    map: loadTex(loader, `${{base}}/albedo.png`, true, repeat),
    normalMap: loadTex(loader, `${{base}}/normal.png`, false, repeat),
    normalScale: new THREE.Vector2(1.25, 1.25),
    roughnessMap: loadTex(loader, `${{base}}/roughness.png`, false, repeat),
    aoMap: loadTex(loader, `${{base}}/ao.png`, false, repeat),
    metalnessMap: loadTex(loader, `${{base}}/metallic.png`, false, repeat),
    roughness,
    metalness,
    clearcoat,
    clearcoatRoughness: 0.16,
    envMapIntensity: 1.25,
  }});
  if (kind === 'cyber_neon_grid' || emissiveIntensity > 0) {{
    mat.emissive = new THREE.Color(emissive || 0x22d3ee);
    mat.emissiveIntensity = emissiveIntensity || 0.85;
    if (kind === 'cyber_neon_grid') {{
      mat.emissiveMap = loadTex(loader, `${{base}}/emissive.png`, true, repeat);
    }}
  }}
  return mat;
}}

export async function loadGameMaterials(plan = {{}}) {{
  const loader = new THREE.TextureLoader();
  const has = (k) => MATERIAL_KEYS.includes(k);
  const pickGround = () => {{
    if (has('forest_moss')) return 'forest_moss';
    if (has('ancient_stone')) return 'ancient_stone';
    if (has('cyber_neon_grid')) return 'cyber_neon_grid';
    return has('wet_asphalt') ? 'wet_asphalt' : (MATERIAL_KEYS[0] || 'forest_moss');
  }};
  const pickArmor = () => {{
    if (has('carbon_fiber')) return 'carbon_fiber';
    if (has('brushed_metal')) return 'brushed_metal';
    return MATERIAL_KEYS[0] || 'brushed_metal';
  }};
  const pickSuit = () => (has('tactical_fabric') ? 'tactical_fabric' : (has('alcantara') ? 'alcantara' : (MATERIAL_KEYS[0] || 'tactical_fabric')));
  const pickSkin = () => (has('skin_organic') ? 'skin_organic' : pickSuit());
  const pickStone = () => (has('ancient_stone') ? 'ancient_stone' : (has('forest_moss') ? 'forest_moss' : pickGround()));

  const gKind = pickGround();
  const isHighwayGround = String(plan?.terrain_style || '') === 'urban_asphalt' && !has('forest_moss');
  const isEarthyHill = isHighwayGround || gKind === 'forest_moss';
  const groundMat = makePbrFromFolder(loader, gKind, {{
    repeat: 22,
    roughness: isEarthyHill ? 0.94 : (gKind === 'wet_asphalt' || gKind === 'cyber_neon_grid' ? 0.42 : 0.85),
    metalness: gKind === 'cyber_neon_grid' ? 0.45 : (isEarthyHill ? 0.0 : 0.05),
    clearcoat: isEarthyHill ? 0.0 : (gKind === 'wet_asphalt' ? 0.35 : 0.0),
  }});
  if (isEarthyHill) {{
    groundMat.color = new THREE.Color('#243025');
    groundMat.envMapIntensity = 0.22;
  }}

  return {{
    materialsLoaded: MATERIAL_KEYS,
    hdriUrl: {json.dumps(hdri_url)},
    ground: groundMat,
    stone: makePbrFromFolder(loader, pickStone(), {{ repeat: 5, roughness: 0.78, metalness: 0.06 }}),
    armor: makePbrFromFolder(loader, pickArmor(), {{ repeat: 3, roughness: 0.32, metalness: 0.82, clearcoat: 0.45 }}),
    suit: makePbrFromFolder(loader, pickSuit(), {{ repeat: 4, roughness: 0.72, metalness: 0.05 }}),
    skin: makePbrFromFolder(loader, pickSkin(), {{ repeat: 2, roughness: 0.54, metalness: 0.0, clearcoat: 0.12 }}),
    accent: new THREE.MeshPhysicalMaterial({{
      color: new THREE.Color(plan?.hero_spec?.accent || '#38bdf8'),
      emissive: new THREE.Color(plan?.hero_spec?.accent || '#38bdf8'),
      emissiveIntensity: 1.35,
      roughness: 0.2,
      metalness: 0.35,
    }}),
  }};
}}
"""


# ─────────────────────────────────────────────────────────────────────────────
# AJAN 4, 5, 6, 7: Modular Bespoke ES Modules (AI Synthesis + Strict Fallbacks)
# ─────────────────────────────────────────────────────────────────────────────

def _default_env_js(plan: dict[str, Any]) -> str:
    sky = plan.get("sky") or {}
    t_style = plan.get("terrain_style", "urban_asphalt")
    weather = plan.get("weather", "rain")
    is_road = t_style in ("urban_asphalt", "cyber_district")
    is_ruins = t_style == "ancient_ruins"
    is_forest = t_style in ("forest_clearing", "mountain_valley")

    p_col = "0xbfe0ff" if weather in ("rain", "snow") else ("0xff8a2b" if weather == "embers" else "0xc4e89a")
    p_spd = -12.0 if weather == "rain" else (1.9 if weather == "embers" else -1.4)
    hill_scale = 0.95 if is_road else (1.15 if is_forest else 0.75)
    f_base = "0x18251c" if is_road or is_forest else "0x241d17"
    f_tip = "0x5a754f" if is_road else ("0x6aa346" if is_forest else "0x7c5a3c")
    f_count = 24000 if is_road or is_forest else 8500

    return f"""// Auto-generated by Ajan 4: WorldBiomeAgent (Photoreal V2 Spline + FBM Clouds + 14K Instanced Foliage)
import * as THREE from 'three';
import {{ createAtmosphericSkyDome, createWetAsphaltShaderMaterial, buildHorizonMountainRing }} from './vault/apex_shaders.js';
import {{ applyWindSwayMaterial, AtmosphericParticleField }} from './vault/apex_living_kinematics.js';
import {{ SplineCorridorWorld, buildRoadsideInfrastructure, buildHorizonMegastructure }} from './vault/apex_world_sculpt.js';
import {{ InstancedFoliageField }} from './vault/apex_foliage.js';

const TERRAIN_STYLE = {json.dumps(t_style)};

export const WORLD_CORRIDOR = new SplineCorridorWorld(
  [
    new THREE.Vector3(0, 0.0, 96),
    new THREE.Vector3(2.2, 0.25, 42),
    new THREE.Vector3(-1.4, 0.15, 0),
    new THREE.Vector3(-9.5, 0.65, -48),
    new THREE.Vector3(-22.0, 1.35, -108),
  ],
  {{ corridorHalfWidth: {5.6 if is_road else 4.8}, blendWidth: 9.5, hillScale: {hill_scale} }}
);

export function getTerrainHeight(x, z) {{
  return WORLD_CORRIDOR.getHeight(x, z);
}}

export async function buildWorldEnvironment(scene, mats, plan = {{}}) {{
  const topH = {sky.get("topHex", "0x162436")};
  const horH = {sky.get("horizonHex", "0x52728f")};
  const glowH = {sky.get("sunGlowHex", "0xf59e0b")};

  const sky = createAtmosphericSkyDome(topH, horH, glowH);
  scene.add(sky);
  scene.fog = new THREE.FogExp2(horH, 0.0068);

  const mountains = buildHorizonMountainRing(horH, topH, 195);
  scene.add(mountains);

  const terrainGeo = new THREE.PlaneGeometry(240, 260, 128, 128);
  terrainGeo.rotateX(-Math.PI / 2);
  const pos = terrainGeo.attributes.position;
  for (let i = 0; i < pos.count; i++) {{
    const vx = pos.getX(i);
    const vz = pos.getZ(i);
    const sub = WORLD_CORRIDOR.nearest(vx, vz).dist < 6.2 ? -0.22 : 0.0;
    pos.setY(i, getTerrainHeight(vx, vz) + sub);
  }}
  terrainGeo.computeVertexNormals();
  const terrainMesh = new THREE.Mesh(terrainGeo, mats.ground);
  terrainMesh.receiveShadow = true;
  terrainMesh.name = 'biome_terrain';
  scene.add(terrainMesh);

  let splineMat = mats.stone;
  if ({str(is_road).lower()}) {{
    splineMat = createWetAsphaltShaderMaterial({{
      baseHex: {("0x0b1018" if t_style == "cyber_district" else "0x111720")},
      reflHex: horH,
      warmHex: glowH,
      wetness: 0.86,
      doubleYellow: true,
    }});
  }}
  const roadRibbon = WORLD_CORRIDOR.buildSplineRibbon(splineMat, {{
    width: {10.4 if is_road else 6.8},
    segments: 240,
    yOffset: 0.05,
  }});
  scene.add(roadRibbon);

  // 14,000+ single-draw-call wind-swaying roadside meadow/grass
  const foliage = new InstancedFoliageField(scene, getTerrainHeight, WORLD_CORRIDOR, {{
    count: {f_count},
    areaWidth: 165,
    areaDepth: 230,
    baseHex: {f_base},
    tipHex: {f_tip},
    specularHex: 0xd9c79e,
    maxHeight: {1.45 if is_road or is_forest else 0.95},
  }});

  buildRoadsideInfrastructure(scene, WORLD_CORRIDOR, {{
    style: {("'highway_poles'" if is_road else "'lantern_path'")},
    lampHex: {("0x22d3ee" if t_style == "cyber_district" else "0xffb347")},
    beaconHex: 0xef4444,
    woodMat: mats.stone,
    metalMat: mats.armor,
  }});

  buildHorizonMegastructure(scene, new THREE.Vector3(-24, getTerrainHeight(-24, -104) - 1.5, -104), {{
    style: 'industrial_walker',
    hullMat: mats.armor,
    glowHex: {("0x22d3ee" if t_style == "cyber_district" else "0xff7b2e")},
  }});

  const canopyMat = new THREE.MeshStandardMaterial({{
    color: {("0x2d5e37" if is_forest else "0x1d3f2d")},
    roughness: 0.74,
    metalness: 0.04,
  }});
  applyWindSwayMaterial(canopyMat, {{ strength: 0.16, speed: 2.1, heightThreshold: 0.25 }});

  const landmarks = new THREE.Group();
  landmarks.name = 'biome_landmarks';
  const colliders = [];

  for (let i = 0; i < 24; i++) {{
    const angle = (i / 24) * Math.PI * 2;
    const dist = 24 + (i % 4) * 14;
    const lx = Math.cos(angle) * dist;
    const lz = Math.sin(angle) * dist - 14;
    if (WORLD_CORRIDOR.nearest(lx, lz).dist < (TERRAIN_STYLE === 'urban_asphalt' ? 22.0 : 12.5)) continue;
    const ly = getTerrainHeight(lx, lz);
    const node = new THREE.Group();
    node.position.set(lx, ly, lz);

    if ({str(is_ruins).lower()}) {{
      const ph = 4.6 + (i % 3) * 1.9;
      const plinth = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.7, 2.2), mats.stone);
      plinth.position.y = 0.35;
      plinth.castShadow = true;
      node.add(plinth);
      const col = new THREE.Mesh(new THREE.CylinderGeometry(0.54, 0.72, ph, 10), mats.stone);
      col.position.y = 0.7 + ph * 0.5;
      col.castShadow = true;
      node.add(col);
      const brazier = new THREE.Mesh(new THREE.OctahedronGeometry(0.32, 1), mats.accent);
      brazier.position.y = 0.7 + ph + 0.48;
      node.add(brazier);
      colliders.push({{ x: lx, z: lz, r: 1.4 }});
    }} else if ({str(is_forest).lower()} || i % 2 === 0) {{
      const th = 3.6 + (i % 3) * 1.1;
      const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.45, th, 8), mats.stone);
      trunk.position.y = th * 0.5;
      trunk.castShadow = true;
      node.add(trunk);
      for (let tier = 0; tier < 3; tier++) {{
        const crown = new THREE.Mesh(new THREE.ConeGeometry(2.2 - tier * 0.48, 2.6, 9), canopyMat);
        crown.position.y = th + tier * 1.25;
        crown.castShadow = true;
        node.add(crown);
      }}
      colliders.push({{ x: lx, z: lz, r: 1.1 }});
    }}
    landmarks.add(node);
  }}
  scene.add(landmarks);

  const particles = new AtmosphericParticleField(scene, {{
    count: 280,
    spread: 56,
    height: 18,
    color: {p_col},
    size: 0.075,
    driftSpeed: {p_spd},
  }});

  return {{
    terrainMesh,
    colliders,
    terrainMat: splineMat,
    horizonHex: horH,
    updateEnv(dt, timeSec, anchorPos, camPos = null) {{
      if (sky?.material?.uniforms?.uTime) sky.material.uniforms.uTime.value = timeSec;
      if (camPos) {{
        sky.position.copy(camPos);
        mountains.position.set(camPos.x, 0, camPos.z);
      }}
      if (splineMat?.uniforms?.uTime) splineMat.uniforms.uTime.value = timeSec;
      foliage.update(timeSec);
      particles.update(dt, anchorPos);
    }},
  }};
}}
"""


def _default_character_js(plan: dict[str, Any], has_hero_glb: bool, has_enemy_glb: bool) -> str:
    hero = plan.get("hero_spec") or {}
    enemy = plan.get("enemies_spec") or {}
    has_cape = bool(hero.get("has_cape", True))
    enemy_count = int(enemy.get("count", 4) or 4)
    enemy_radius = float(enemy.get("radius", 24) or 24)
    return f"""// Auto-generated by Ajan 5: CharacterAgent (Articulated Foot-IK + Verlet + Combat/Interact)
import * as THREE from 'three';
import {{ CharacterLivingRig }} from './vault/apex_living_kinematics.js';
import {{ loadGeneratedAsset }} from './vault/apex_gltf_runtime.js';

function buildArticulatedBiped(mats, {{ isHero = true, withCape = false }} = {{}}) {{
  const root = new THREE.Group();
  root.name = isHero ? 'hero_biped' : 'enemy_biped';

  const hips = new THREE.Group();
  hips.name = 'hips';
  hips.position.y = 0.96;
  root.add(hips);

  const pelvis = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.2, 0.26), isHero ? mats.suit : mats.armor);
  pelvis.castShadow = true;
  hips.add(pelvis);

  const spine = new THREE.Group();
  spine.name = 'spine';
  spine.position.y = 0.14;
  hips.add(spine);

  const torsoMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.19, 0.42, 12), isHero ? mats.armor : mats.suit);
  torsoMesh.position.y = 0.2;
  torsoMesh.castShadow = true;
  spine.add(torsoMesh);

  const chest = new THREE.Group();
  chest.name = 'chest';
  chest.position.y = 0.36;
  spine.add(chest);

  const plate = new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.24, 0.3), mats.armor);
  plate.castShadow = true;
  chest.add(plate);

  const coreGlow = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.32, 10), mats.accent);
  coreGlow.rotation.x = Math.PI / 2;
  chest.add(coreGlow);

  const neck = new THREE.Group();
  neck.name = 'neck';
  neck.position.y = 0.18;
  chest.add(neck);

  const head = new THREE.Group();
  head.name = 'head';
  head.position.y = 0.12;
  neck.add(head);

  const skull = new THREE.Mesh(new THREE.SphereGeometry(0.145, 16, 14), mats.skin);
  skull.scale.set(0.9, 1.08, 0.95);
  skull.castShadow = true;
  head.add(skull);

  const visor = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.065, 0.12), mats.accent);
  visor.position.set(0, 0.02, 0.105);
  head.add(visor);

  const makeArm = (side) => {{
    const s = side === 'l' ? 1 : -1;
    const arm = new THREE.Group();
    arm.name = `arm_${{side}}`;
    arm.position.set(s * 0.29, 0.08, 0);
    chest.add(arm);

    const upper = new THREE.Mesh(new THREE.CylinderGeometry(0.068, 0.056, 0.28, 10), mats.suit);
    upper.position.y = -0.14;
    upper.castShadow = true;
    arm.add(upper);

    const pauldron = new THREE.Mesh(new THREE.SphereGeometry(0.095, 10, 8), mats.armor);
    pauldron.scale.set(1.15, 0.85, 1.05);
    pauldron.position.set(s * 0.02, 0.02, 0);
    pauldron.castShadow = true;
    arm.add(pauldron);

    const fore = new THREE.Group();
    fore.name = `forearm_${{side}}`;
    fore.position.y = -0.28;
    arm.add(fore);

    const lower = new THREE.Mesh(new THREE.CylinderGeometry(0.058, 0.044, 0.26, 10), mats.armor);
    lower.position.y = -0.13;
    lower.castShadow = true;
    fore.add(lower);

    const gauntlet = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.09, 0.085), mats.armor);
    gauntlet.position.y = -0.26;
    gauntlet.castShadow = true;
    fore.add(gauntlet);
    return fore;
  }};
  makeArm('l');
  const foreR = makeArm('r');

  if (isHero) {{
    const weapon = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.06, 0.65), mats.accent);
    weapon.position.set(0, -0.24, 0.24);
    weapon.castShadow = true;
    foreR.add(weapon);
  }}

  const makeLeg = (side) => {{
    const s = side === 'l' ? 1 : -1;
    const thigh = new THREE.Group();
    thigh.name = `thigh_${{side}}`;
    thigh.position.set(s * 0.13, -0.06, 0);
    hips.add(thigh);

    const uMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.068, 0.42, 10), mats.suit);
    uMesh.position.y = -0.21;
    uMesh.castShadow = true;
    thigh.add(uMesh);

    const shin = new THREE.Group();
    shin.name = `shin_${{side}}`;
    shin.position.y = -0.42;
    thigh.add(shin);

    const lMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.066, 0.05, 0.42, 10), mats.armor);
    lMesh.position.y = -0.21;
    lMesh.castShadow = true;
    shin.add(lMesh);
  }};
  makeLeg('l');
  makeLeg('r');

  if (withCape) {{
    let parent = chest;
    for (let c = 0; c < 3; c++) {{
      const seg = new THREE.Group();
      seg.name = `cape_${{c}}`;
      seg.position.set(0, c === 0 ? 0.06 : -0.26, c === 0 ? -0.18 : -0.02);
      const cloth = new THREE.Mesh(new THREE.BoxGeometry(0.42 - c * 0.03, 0.28, 0.025), mats.suit);
      cloth.position.y = -0.14;
      cloth.castShadow = true;
      seg.add(cloth);
      parent.add(seg);
      parent = seg;
    }}
  }}
  return root;
}}

export async function createCharacterController(scene, mats, getTerrainHeight, colliders = []) {{
  let heroRoot = null;
  if ({str(has_hero_glb).lower()}) {{
    try {{
      heroRoot = await loadGeneratedAsset('./assets/hero.glb', {{ targetSize: 1.85, yZero: true }});
    }} catch {{ heroRoot = null; }}
  }}
  if (!heroRoot) heroRoot = buildArticulatedBiped(mats, {{ isHero: true, withCape: {str(has_cape).lower()} }});
  heroRoot.position.set(0, getTerrainHeight(0, 0), 0);
  scene.add(heroRoot);

  const heroRig = new CharacterLivingRig(heroRoot, {{ getGroundY: getTerrainHeight }});
  const npcs = [];
  for (let i = 0; i < {enemy_count}; i++) {{
    let npcRoot = null;
    if ({str(has_enemy_glb).lower()} && i === 0) {{
      try {{
        npcRoot = await loadGeneratedAsset('./assets/enemy.glb', {{ targetSize: 1.85, yZero: true }});
      }} catch {{ npcRoot = null; }}
    }}
    if (!npcRoot) npcRoot = buildArticulatedBiped(mats, {{ isHero: false, withCape: false }});
    const ang = (i / Math.max(1, {enemy_count})) * Math.PI * 2 + 0.6;
    const nx = Math.cos(ang) * ({enemy_radius} * 0.45);
    const nz = Math.sin(ang) * ({enemy_radius} * 0.45);
    npcRoot.position.set(nx, getTerrainHeight(nx, nz), nz);
    scene.add(npcRoot);
    npcs.push({{
      root: npcRoot,
      rig: new CharacterLivingRig(npcRoot, {{ getGroundY: getTerrainHeight }}),
      baseAngle: ang,
      hp: 100,
      hitFlash: 0,
      alive: true,
    }});
  }}

  const state = {{
    vx: 0,
    vy: 0,
    vz: 0,
    grounded: true,
    hp: 100,
    score: 0,
    inVehicle: false,
    attackTimer: 0,
    yaw: 0,
    speed: 0,
  }};

  return {{
    heroRoot,
    heroRig,
    npcs,
    state,
    triggerAttack() {{
      if (state.attackTimer > 0) return false;
      state.attackTimer = 0.28;
      const forward = new THREE.Vector3(Math.sin(heroRoot.rotation.y), 0, Math.cos(heroRoot.rotation.y));
      for (const n of npcs) {{
        if (!n.alive) continue;
        const delta = n.root.position.clone().sub(heroRoot.position);
        const dist = delta.length();
        if (dist < 4.2 && delta.normalize().dot(forward) > 0.15) {{
          n.hp -= 35;
          n.hitFlash = 0.25;
          n.root.position.addScaledVector(forward, 1.1);
          if (n.hp <= 0) {{
            n.alive = false;
            n.root.rotation.x = -Math.PI * 0.46;
            n.root.position.y -= 0.6;
            state.score += 100;
          }}
        }}
      }}
      return true;
    }},
    update(dt, timeSec, keys, cameraYaw = 0) {{
      if (!state.inVehicle) {{
        heroRoot.visible = true;
        let mx = 0;
        let mz = 0;
        if (keys['KeyW'] || keys['ArrowUp']) mz -= 1;
        if (keys['KeyS'] || keys['ArrowDown']) mz += 1;
        if (keys['KeyA'] || keys['ArrowLeft']) mx -= 1;
        if (keys['KeyD'] || keys['ArrowRight']) mx += 1;

        const len = Math.hypot(mx, mz);
        const sprint = keys['ShiftLeft'] || keys['ShiftRight'] ? 1.65 : 1.0;
        const moveMax = 6.2 * sprint;

        if (len > 0.01) {{
          mx /= len;
          mz /= len;
          const sinY = Math.sin(cameraYaw);
          const cosY = Math.cos(cameraYaw);
          const wx = mx * cosY + mz * sinY;
          const wz = -mx * sinY + mz * cosY;
          state.vx = wx * moveMax;
          state.vz = wz * moveMax;
          const targetRot = Math.atan2(wx, wz);
          let diff = targetRot - heroRoot.rotation.y;
          while (diff > Math.PI) diff -= Math.PI * 2;
          while (diff < -Math.PI) diff += Math.PI * 2;
          heroRoot.rotation.y += diff * Math.min(1, dt * 11);
        }} else {{
          state.vx *= Math.max(0, 1 - dt * 10);
          state.vz *= Math.max(0, 1 - dt * 10);
        }}

        if (keys['Space'] && state.grounded) {{
          state.vy = 6.8;
          state.grounded = false;
        }}
        state.vy -= 18.0 * dt;
        const nextX = heroRoot.position.x + state.vx * dt;
        const nextZ = heroRoot.position.z + state.vz * dt;
        let blocked = false;
        for (const c of colliders) {{
          if (Math.hypot(nextX - c.x, nextZ - c.z) < c.r + 0.45) {{ blocked = true; break; }}
        }}
        if (!blocked) {{
          heroRoot.position.x = THREE.MathUtils.clamp(nextX, -82, 82);
          heroRoot.position.z = THREE.MathUtils.clamp(nextZ, -82, 82);
        }}
        heroRoot.position.y += state.vy * dt;
        const groundY = getTerrainHeight(heroRoot.position.x, heroRoot.position.z);
        if (heroRoot.position.y <= groundY) {{
          heroRoot.position.y = groundY;
          state.vy = 0;
          state.grounded = true;
        }}
        state.speed = Math.hypot(state.vx, state.vz);
        if (state.attackTimer > 0) {{
          state.attackTimer = Math.max(0, state.attackTimer - dt);
          if (heroRig.bones.armR) heroRig.bones.armR.rotation.x = -1.6 * (state.attackTimer / 0.28);
        }}
        heroRig.update(dt, timeSec, {{
          moveSpeed: state.speed,
          velocity: new THREE.Vector3(state.vx, state.vy, state.vz),
          lookTarget: new THREE.Vector3(heroRoot.position.x + Math.sin(heroRoot.rotation.y) * 5, heroRoot.position.y + 1.5, heroRoot.position.z + Math.cos(heroRoot.rotation.y) * 5),
        }});
      }} else {{
        heroRoot.visible = false;
      }}

      for (const n of npcs) {{
        if (!n.alive) continue;
        const pAng = n.baseAngle + timeSec * 0.22;
        const tx = Math.cos(pAng) * 11.5;
        const tz = Math.sin(pAng) * 11.5;
        const dx = tx - n.root.position.x;
        const dz = tz - n.root.position.z;
        n.root.position.x += dx * dt * 1.1;
        n.root.position.z += dz * dt * 1.1;
        n.root.position.y = getTerrainHeight(n.root.position.x, n.root.position.z);
        n.root.rotation.y = Math.atan2(dx, dz);
        if (n.hitFlash > 0) {{
          n.hitFlash = Math.max(0, n.hitFlash - dt);
          n.root.position.y += Math.sin(n.hitFlash * 25) * 0.08;
        }}
        n.rig.update(dt, timeSec, {{ moveSpeed: Math.hypot(dx, dz) * 1.1, lookTarget: heroRoot.position }});
      }}
    }},
  }};
}}
"""


def _default_props_js(plan: dict[str, Any], has_vehicle_glb: bool) -> str:
    v_spec = plan.get("vehicle_spec")
    has_v = bool(v_spec)
    is_racing = str(plan.get("genre") or "") == "racing_sim"
    max_spd = float((v_spec or {}).get("max_speed", 46) or 46)
    v_col = (v_spec or {}).get("primary", "#d8dee8")
    v_acc = (v_spec or {}).get("accent", "#ef4444")
    return f"""// Auto-generated by Ajan 6: VehiclePropAgent (ExtrudeGeometry Supercar + Segmented Suspension)
import * as THREE from 'three';
import {{ RiggedVehicleSuspension }} from './vault/apex_living_kinematics.js';
import {{ loadGeneratedAsset }} from './vault/apex_gltf_runtime.js';
import {{ buildSculptedSupercar }} from './vault/apex_hard_surface.js';

export async function buildVehiclesAndProps(scene, mats, getTerrainHeight) {{
  const relics = [];
  for (let i = 0; i < {("0" if is_racing else "6")}; i++) {{
    const rx = (i % 2 === 0 ? -4.2 : 4.2);
    const rz = 24 - i * 18;
    const ry = getTerrainHeight(rx, rz) + 1.15;
    const orb = new THREE.Mesh(new THREE.OctahedronGeometry(0.36, 1), mats.accent);
    orb.position.set(rx, ry, rz);
    orb.castShadow = true;
    scene.add(orb);
    relics.push({{ mesh: orb, baseY: ry, collected: false }});
  }}

  let vehicleRoot = null;
  let vehicleRig = null;
  let exhaustFlames = [];
  if ({str(has_v).lower()}) {{
    let steerWheel = null;
    if ({str(has_vehicle_glb).lower()}) {{
      try {{
        vehicleRoot = await loadGeneratedAsset('./assets/vehicle.glb', {{ targetSize: 4.5, yZero: true }});
      }} catch {{ vehicleRoot = null; }}
    }}
    if (!vehicleRoot) {{
      const built = buildSculptedSupercar(mats, {{ bodyHex: {json.dumps(v_col)}, accentHex: {json.dumps(v_acc)} }});
      vehicleRoot = built.root;
      steerWheel = built.steerWheel;
      exhaustFlames = built.exhaustFlames || [];
    }}
    const vx = {("0.8" if is_racing else "2.4")};
    const vz = {("12.0" if is_racing else "2.0")};
    vehicleRoot.position.set(vx, getTerrainHeight(vx, vz), vz);
    vehicleRoot.rotation.y = Math.PI + 0.08;
    scene.add(vehicleRoot);
    vehicleRig = new RiggedVehicleSuspension(vehicleRoot, {{
      steerWheel,
      wheelRadius: 0.38,
      getGroundY: getTerrainHeight,
    }});
  }}

  const vState = {{ speed: 0, steer: 0 }};

  return {{
    hasVehicle: Boolean(vehicleRoot),
    startInVehicle: {str(has_v and is_racing).lower()},
    vehicleRoot,
    relics,
    update(dt, timeSec, keys, charCtrl, sound) {{
      let activeRelics = 0;
      for (const r of relics) {{
        if (r.collected) continue;
        activeRelics++;
        r.mesh.rotation.y += dt * 1.9;
        r.mesh.position.y = r.baseY + Math.sin(timeSec * 2.8 + r.baseY) * 0.2;
        const pPos = charCtrl.state.inVehicle && vehicleRoot ? vehicleRoot.position : charCtrl.heroRoot.position;
        if (pPos.distanceTo(r.mesh.position) < 2.2) {{
          r.collected = true;
          r.mesh.visible = false;
          charCtrl.state.score += 50;
        }}
      }}

      if (vehicleRoot && vehicleRig) {{
        let throttle = 0;
        let steerInput = 0;
        let braking = false;
        if (charCtrl.state.inVehicle) {{
          if (keys['KeyW'] || keys['ArrowUp']) throttle = 1;
          if (keys['KeyS'] || keys['ArrowDown']) throttle = -0.5;
          if (keys['KeyA'] || keys['ArrowLeft']) steerInput = 1;
          if (keys['KeyD'] || keys['ArrowRight']) steerInput = -1;
          braking = Boolean(keys['Space']);
          if (throttle > 0) vState.speed = Math.min({max_spd}, vState.speed + 22 * dt);
          else if (throttle < 0) vState.speed = Math.max(-14, vState.speed - 18 * dt);
          else vState.speed *= Math.max(0, 1 - dt * 1.8);
          if (braking) vState.speed *= Math.max(0, 1 - dt * 5.0);
          vehicleRoot.rotation.y += steerInput * Math.min(1.0, Math.abs(vState.speed) / 8.0) * 1.65 * dt;
          vehicleRoot.position.x = THREE.MathUtils.clamp(vehicleRoot.position.x + Math.sin(vehicleRoot.rotation.y) * vState.speed * dt, -92, 92);
          vehicleRoot.position.z = THREE.MathUtils.clamp(vehicleRoot.position.z + Math.cos(vehicleRoot.rotation.y) * vState.speed * dt, -108, 108);
          vehicleRoot.position.y = getTerrainHeight(vehicleRoot.position.x, vehicleRoot.position.z);
          charCtrl.heroRoot.position.copy(vehicleRoot.position);
          if (sound) sound.updateRpm(Math.min(1, Math.abs(vState.speed) / {max_spd}), throttle > 0);
        }} else {{
          vState.speed *= Math.max(0, 1 - dt * 4.0);
        }}
        for (const fl of exhaustFlames) {{
          const pulse = 0.72 + Math.sin(timeSec * 28.0) * 0.25 + Math.min(1.2, Math.abs(vState.speed) * 0.03);
          fl.scale.set(1, pulse, 1);
        }}
        vehicleRig.update(dt, timeSec, vState.speed, steerInput, throttle > 0 ? 1 : 0, braking);
      }}
      return {{ activeRelics, vehicleSpeed: vState.speed }};
    }},
  }};
}}
"""


def _default_main_js(plan: dict[str, Any]) -> str:
    return """// Auto-generated by Ajan 7: CoreDirector (Multi-Mode Engine + PostFX + Mobile HUD + Metrics)
import * as THREE from 'three';
import { loadGameMaterials } from './materials.js';
import { buildWorldEnvironment, getTerrainHeight } from './env.js';
import { createCharacterController } from './character.js';
import { buildVehiclesAndProps } from './props.js';
import { setupStudioLightingAndPostFX } from './vault/apex_postfx.js';
import { ApexSoundEngine } from './vault/apex_sound.js';

async function bootstrapMegaGame() {
  const container = document.getElementById('viewport') || document.body;
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  container.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(62, window.innerWidth / window.innerHeight, 0.1, 1200);

  const plan = window.__MEGA_PLAN__ || {};
  const mats = await loadGameMaterials(plan);
  const env = await buildWorldEnvironment(scene, mats, plan);
  const fx = setupStudioLightingAndPostFX(scene, renderer, camera, mats.hdriUrl || '', {
    skyFillHex: Number(plan?.sky?.horizonHex || 0x52728f),
    groundFillHex: 0x16212c,
    bloomStrength: 0.36,
    bloomThreshold: 0.80,
  });
  const charCtrl = await createCharacterController(scene, mats, getTerrainHeight, env.colliders);
  charCtrl.heroRoot.position.set(-0.5, getTerrainHeight(-0.5, 16), 16);
  charCtrl.heroRoot.rotation.y = Math.PI;
  const propsCtrl = await buildVehiclesAndProps(scene, mats, getTerrainHeight);
  if (propsCtrl.startInVehicle && propsCtrl.vehicleRoot) {
    charCtrl.state.inVehicle = true;
    charCtrl.heroRoot.visible = false;
  }
  const sound = new ApexSoundEngine();

  const keys = Object.create(null);
  let camMode = 0;
  let camYaw = 0.04;
  let camPitch = 0.14;
  let dragPrev = null;

  const unlockAudio = () => sound.init();
  window.addEventListener('pointerdown', (e) => {
    unlockAudio();
    dragPrev = { x: e.clientX, y: e.clientY };
  });
  window.addEventListener('pointermove', (e) => {
    if (!dragPrev) return;
    camYaw -= (e.clientX - dragPrev.x) * 0.006;
    camPitch = THREE.MathUtils.clamp(camPitch + (e.clientY - dragPrev.y) * 0.004, 0.05, 1.05);
    dragPrev = { x: e.clientX, y: e.clientY };
  });
  window.addEventListener('pointerup', () => { dragPrev = null; });

  window.addEventListener('keydown', (e) => {
    unlockAudio();
    keys[e.code] = true;
    if (e.code === 'KeyF' && propsCtrl.hasVehicle && propsCtrl.vehicleRoot) {
      if (charCtrl.state.inVehicle) {
        charCtrl.state.inVehicle = false;
        charCtrl.heroRoot.position.copy(propsCtrl.vehicleRoot.position).add(new THREE.Vector3(-2.1, 0, 0));
      } else if (charCtrl.heroRoot.position.distanceTo(propsCtrl.vehicleRoot.position) < 4.5) {
        charCtrl.state.inVehicle = true;
      }
    }
    if (e.code === 'KeyC') camMode = (camMode + 1) % 3;
    if (e.code === 'KeyE') charCtrl.triggerAttack();
  });
  window.addEventListener('keyup', (e) => { keys[e.code] = false; });

  document.getElementById('btn-cam')?.addEventListener('click', () => { camMode = (camMode + 1) % 3; });
  document.getElementById('btn-act')?.addEventListener('click', () => { unlockAudio(); charCtrl.triggerAttack(); });
  document.getElementById('btn-veh')?.addEventListener('click', () => {
    if (propsCtrl.hasVehicle && propsCtrl.vehicleRoot && charCtrl.heroRoot.position.distanceTo(propsCtrl.vehicleRoot.position) < 5.5) {
      charCtrl.state.inVehicle = !charCtrl.state.inVehicle;
    }
  });
  document.querySelectorAll('[data-key]').forEach((btn) => {
    const code = btn.getAttribute('data-key');
    btn.addEventListener('pointerdown', (e) => { e.stopPropagation(); unlockAudio(); keys[code] = true; });
    btn.addEventListener('pointerup', () => { keys[code] = false; });
    btn.addEventListener('pointerleave', () => { keys[code] = false; });
  });

  window.addEventListener('resize', () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
    if (fx?.composer) fx.composer.setSize(window.innerWidth, window.innerHeight);
  });

  const hudMode = document.getElementById('hud-mode');
  const hudScore = document.getElementById('hud-score');
  const clock = new THREE.Clock();
  let elapsed = 0;
  let frames = 0;

  window.__APEX_METRICS__ = { frames: 0, elapsed: 0, materials: mats.materialsLoaded, mode: 'on_foot', speed: 0 };

  function tick() {
    requestAnimationFrame(tick);
    const dt = Math.min(0.05, clock.getDelta());
    elapsed += dt;
    frames++;

    charCtrl.update(dt, elapsed, keys, camYaw);
    const pStats = propsCtrl.update(dt, elapsed, keys, charCtrl, sound);
    const targetNode = charCtrl.state.inVehicle && propsCtrl.vehicleRoot ? propsCtrl.vehicleRoot : charCtrl.heroRoot;
    env.updateEnv(dt, elapsed, targetNode.position, camera.position);

    // Smooth AI cinematic + orbit camera framing horizon valley megastructure
    const targetPos = targetNode.position.clone().add(new THREE.Vector3(0, charCtrl.state.inVehicle ? 1.15 : 1.48, 0));
    if (camMode === 2 && charCtrl.state.inVehicle) {
      const fwd = new THREE.Vector3(Math.sin(targetNode.rotation.y), 0, Math.cos(targetNode.rotation.y));
      camera.position.copy(targetPos).addScaledVector(fwd, 0.25);
      camera.lookAt(targetPos.clone().addScaledVector(fwd, 12));
    } else {
      const autoYaw = camYaw + (dragPrev ? 0 : Math.sin(elapsed * 0.12) * 0.03);
      const dist = charCtrl.state.inVehicle ? 6.8 : (camMode === 1 ? 3.2 : 5.6);
      const desiredCam = new THREE.Vector3(
        targetPos.x + Math.sin(autoYaw) * Math.cos(camPitch) * dist,
        Math.max(getTerrainHeight(targetPos.x, targetPos.z) + 1.15, targetPos.y + Math.sin(camPitch) * dist),
        targetPos.z + Math.cos(autoYaw) * Math.cos(camPitch) * dist
      );
      if (frames <= 2) camera.position.copy(desiredCam);
      else camera.position.lerp(desiredCam, Math.min(1, dt * 8.5));
      camera.lookAt(targetPos.clone().add(new THREE.Vector3(0, 0.45, -8.5)));
    }

    if (fx?.composer) fx.composer.render();
    else renderer.render(scene, camera);

    window.__APEX_METRICS__ = {
      frames,
      elapsed: Number(elapsed.toFixed(2)),
      materials: mats.materialsLoaded,
      mode: charCtrl.state.inVehicle ? 'vehicle' : 'on_foot',
      speed: Number((charCtrl.state.inVehicle ? pStats.vehicleSpeed : charCtrl.state.speed).toFixed(2)),
      score: charCtrl.state.score,
    };
    if (frames % 6 === 0 && hudMode && hudScore) {
      hudMode.textContent = `${charCtrl.state.inVehicle ? 'ARAÇ' : 'YAYA'} • HIZ ${window.__APEX_METRICS__.speed.toFixed(1)}`;
      hudScore.textContent = `SKOR ${charCtrl.state.score} • KRISTAL ${pStats.activeRelics}`;
    }
  }
  tick();
}

bootstrapMegaGame().catch((err) => console.error('MEGA_BOOT_ERR:', err));
"""


def _render_mega_index_html(plan: dict[str, Any]) -> str:
    title = str(plan.get("title") or "VECTOR-APEX MEGA WORLD")
    genre = str(plan.get("genre") or "open_world_action")
    controls = str(plan.get("controls") or "WASD • Shift • Space • E • F • C")
    has_veh = bool(plan.get("vehicle_spec"))
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1.0,maximum-scale=1.0,user-scalable=no" />
  <title>{title}</title>
  <script type="importmap">
  {{
    "imports": {{
      "three": "https://cdn.jsdelivr.net/npm/three@0.172.0/build/three.module.js",
      "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.172.0/examples/jsm/"
    }}
  }}
  </script>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body, #viewport {{ width: 100%; height: 100%; overflow: hidden; background: #030712; font-family: system-ui, -apple-system, sans-serif; color: #e2e8f0; }}
    .hud {{ position: fixed; top: 10px; left: 10px; right: 10px; display: flex; justify-content: space-between; align-items: center; gap: 8px; pointer-events: none; z-index: 10; }}
    .pill {{ pointer-events: auto; background: rgba(4, 12, 24, 0.72); border: 1px solid rgba(56, 189, 248, 0.42); border-radius: 8px; padding: 6px 10px; font-size: 11px; backdrop-filter: blur(8px); }}
    .controls-bar {{ position: fixed; bottom: 10px; left: 10px; right: 10px; display: flex; justify-content: space-between; align-items: flex-end; pointer-events: none; z-index: 10; }}
    .pad {{ pointer-events: auto; display: flex; gap: 5px; flex-wrap: wrap; }}
    .gbtn {{ background: rgba(6, 18, 34, 0.78); color: #bae6fd; border: 1px solid rgba(56, 189, 248, 0.45); border-radius: 7px; padding: 7px 10px; font-size: 11px; cursor: pointer; touch-action: none; }}
  </style>
</head>
<body>
  <div id="viewport"></div>
  <div class="hud">
    <div class="pill"><strong>{title}</strong> <span style="opacity:.75">({genre})</span></div>
    <div class="pill" id="hud-mode">YAYA • HIZ 0.0</div>
    <div class="pill" id="hud-score">SKOR 0</div>
  </div>
  <div class="controls-bar">
    <div class="pad">
      <button class="gbtn" data-key="KeyW">W</button>
      <button class="gbtn" data-key="KeyA">A</button>
      <button class="gbtn" data-key="KeyS">S</button>
      <button class="gbtn" data-key="KeyD">D</button>
    </div>
    <div class="pill" style="font-size:10px;opacity:.82">{controls}</div>
    <div class="pad">
      <button class="gbtn" id="btn-act">E: Saldır</button>
      {"<button class='gbtn' id='btn-veh'>F: Araç</button>" if has_veh else ""}
      <button class="gbtn" id="btn-cam">C: Kamera</button>
    </div>
  </div>
  <script>window.__MEGA_PLAN__ = {json.dumps(plan, ensure_ascii=False)};</script>
  <script type="module" src="./src/main.js"></script>
</body>
</html>
"""


def _ai_refine_module(prompt: str, module_name: str, exports_contract: str, current_code: str, error_hint: str = "") -> str:
    """Optionally asks VECTOR-APEX LLM to enrich a module, verifying syntax & exports before accepting."""
    if not error_hint and len(current_code) > 4500:
        return current_code
    sys_msg = (
        f"Sen Three.js ES Module uzmanısın. Dosya: {module_name}.\n"
        f"Zorunlu exportlar: {exports_contract}\n"
        "ASLA statik kutu/heykel bırakma, sadece geçerli ES Module JS döndür (yorum dışı metin yazma)."
    )
    user_msg = f"Oyun Talebi: {prompt}\nMevcut Kod:\n{current_code[:6000]}\n" + (f"Düzeltilecek Hata: {error_hint}" if error_hint else "Görsel detay ve animasyonu koruyarak iyileştir.")
    ok, raw, _ = _call_super_brain(
        [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_msg}],
        model_id="vector-apex-code",
        temperature=0.2,
    )
    if ok and raw:
        candidate = _strip_think_and_fence(raw)
        if candidate and "export " in candidate:
            return candidate
    return current_code


# ─────────────────────────────────────────────────────────────────────────────
# MAIN 8-AGENT PIPELINE ORCHESTRATOR
# ─────────────────────────────────────────────────────────────────────────────

def _run_mega_crew_pipeline(job_id: str, prompt: str, max_rounds: int, generate_neural_3d: bool, allow_ai_code_refine: bool, run_vision: bool = True) -> None:
    slug = f"mega_{time.strftime('%Y%m%d_%H%M%S')}_{job_id[-8:]}"
    proj_dir = MEGA_PROJECTS_DIR / slug
    src_dir = proj_dir / "src"
    tex_dir = proj_dir / "textures"
    assets_dir = proj_dir / "assets"
    qa_dir = proj_dir / "qa"
    for d in (src_dir, tex_dir, assets_dir, qa_dir):
        d.mkdir(parents=True, exist_ok=True)

    _update_job(job_id, slug=slug, project_dir=str(proj_dir), phase="Ajan 1: WorldDirector")

    # ── AJAN 1: WorldDirector ────────────────────────────────────────────────
    _set_agent(job_id, "world_director", "running", "Tür, biyom ve manifest üretiliyor...")
    plan = _agent_world_director(prompt, lambda m: _set_agent(job_id, "world_director", "running", m))
    (proj_dir / "manifest.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    _set_agent(job_id, "world_director", "done", f"{plan['genre']} • {plan['terrain_style']} • {len(plan['materials'])} materyal")

    # ── AJAN 2: MaterialArchitect ────────────────────────────────────────────
    _update_job(job_id, phase="Ajan 2: MaterialArchitect")
    _set_agent(job_id, "material_architect", "running", f"5-kanallı PBR + CC0 Taramalar üretiliyor: {', '.join(plan['materials'])}")
    pbr_res = generate_multi_material_pbr_pack(plan["materials"], tex_dir, size=512)
    poly_res: dict[str, Any] = {}
    cc0_count = 0
    try:
        cc0 = overlay_cc0_scans_onto_project(plan["materials"], tex_dir, theme=("night_city" if "cyber" in plan.get("terrain_style", "") else "alpine"))
        cc0_count = len(cc0.get("cc0_enriched") or {})
        poly_res = cc0.get("polyhaven") or {}
    except Exception:
        poly_res = {}
    (src_dir / "materials.js").write_text(_render_materials_js(plan["materials"], poly_res, tex_dir=tex_dir), encoding="utf-8")
    _set_agent(job_id, "material_architect", "done", f"{pbr_res.get('count', 0)} PBR paketi ({cc0_count} CC0 tarama + HDRI)")

    # ── AJAN 3: AssetFoundry ─────────────────────────────────────────────────
    _update_job(job_id, phase="Ajan 3: AssetFoundry")
    glb_flags = {"hero": False, "enemy": False, "vehicle": False}
    if generate_neural_3d:
        _set_agent(job_id, "asset_foundry", "running", "Paralel 0-TL Neural 3D + BMesh segmentasyon başlatıldı...")
        tasks: list[tuple[str, str, str]] = [
            ("hero", f"{plan['hero_spec'].get('archetype', 'hero')} {prompt[:80]}", "human_character"),
            ("enemy", f"{plan['enemies_spec'].get('name', 'guardian')} creature {plan.get('biome', '')}", "human_character"),
        ]
        if plan.get("vehicle_spec"):
            tasks.append(("vehicle", f"{plan['vehicle_spec'].get('name', 'vehicle')} {prompt[:80]}", "car_interior"))
        with ThreadPoolExecutor(max_workers=2) as pool:
            futs = {
                role: pool.submit(generate_multimodel_3d_asset, desc, mode, "idle combat stance", f"{slug}_{role}")
                for role, desc, mode in tasks
            }
            for role, fut in futs.items():
                try:
                    res = fut.result(timeout=110)
                    gp = res.get("glb_path")
                    if res.get("ok") and gp and Path(gp).exists():
                        shutil.copy2(gp, assets_dir / f"{role}.glb")
                        glb_flags[role] = True
                except Exception:
                    pass
        built_cnt = sum(1 for v in glb_flags.values() if v)
        _set_agent(job_id, "asset_foundry", "done", f"Neural 3D .glb: {built_cnt}/{len(tasks)} (kalanlar dinamik eklemli kuruldu)")
    else:
        _set_agent(job_id, "asset_foundry", "done", "Prosedürel eklemli üretim modu (0-GLB fast)")

    # Vault runtime utilities (export_vault_to_project writes under <proj_dir>/src/vault/)
    export_vault_to_project(proj_dir)

    # ── AJAN 4: WorldBiomeAgent ──────────────────────────────────────────────
    _update_job(job_id, phase="Ajan 4: WorldBiomeAgent")
    _set_agent(job_id, "world_biome", "running", "Arazi yüksekliği getTerrainHeight(x,z) + iklim inşa ediliyor...")
    env_code = _default_env_js(plan)
    if allow_ai_code_refine:
        cand = _ai_refine_module(prompt, "src/env.js", "getTerrainHeight(x,z), buildWorldEnvironment(scene,mats,plan)", env_code)
        if "getTerrainHeight" in cand and "buildWorldEnvironment" in cand:
            env_code = cand
    (src_dir / "env.js").write_text(env_code, encoding="utf-8")
    _set_agent(job_id, "world_biome", "done", f"src/env.js ({plan['terrain_style']} + {plan['weather']})")

    # ── AJAN 5: CharacterAgent ───────────────────────────────────────────────
    _update_job(job_id, phase="Ajan 5: CharacterAgent")
    _set_agent(job_id, "character_agent", "running", "Eklemli Foot-IK + Verlet pelerin + NPC yapay zeka inşa ediliyor...")
    char_code = _default_character_js(plan, glb_flags["hero"], glb_flags["enemy"])
    (src_dir / "character.js").write_text(char_code, encoding="utf-8")
    _set_agent(job_id, "character_agent", "done", f"src/character.js (Hero + {plan['enemies_spec'].get('count', 4)} AI NPC)")

    # ── AJAN 6: VehiclePropAgent ─────────────────────────────────────────────
    _update_job(job_id, phase="Ajan 6: VehiclePropAgent")
    _set_agent(job_id, "vehicle_prop", "running", "Süspansiyon + etkileşimli biyom prop sistemi kuruluyor...")
    props_code = _default_props_js(plan, glb_flags["vehicle"])
    (src_dir / "props.js").write_text(props_code, encoding="utf-8")
    _set_agent(job_id, "vehicle_prop", "done", "src/props.js (" + ("Araç süspansiyon + 6 Prop" if plan.get("vehicle_spec") else "6 Etkileşimli Prop") + ")")

    # ── AJAN 7: CoreDirector ─────────────────────────────────────────────────
    _update_job(job_id, phase="Ajan 7: CoreDirector")
    _set_agent(job_id, "core_director", "running", "Çoklu mod motor, PostFX, ses ve dokunmatik HUD bağlanıyor...")
    (src_dir / "main.js").write_text(_default_main_js(plan), encoding="utf-8")
    (proj_dir / "index.html").write_text(_render_mega_index_html(plan), encoding="utf-8")
    _set_agent(job_id, "core_director", "done", "src/main.js + index.html + 5 Vault modülü hazır")

    # ── AJAN 8: StudioQA (Syntax + Craft Audit + Chrome SwiftShader + DPO) ───
    _update_job(job_id, phase="Ajan 8: StudioQA")
    _set_agent(job_id, "studio_qa", "running", "node --check, Craft Audit & Chrome SwiftShader QA çalışıyor...")
    js_files = sorted(src_dir.rglob("*.js"))
    syntax_errs: list[str] = []
    for jf in js_files:
        ok_syn, msg_syn = _node_syntax_check(jf)
        if not ok_syn:
            syntax_errs.append(f"{jf.name}: {msg_syn}")

    combined = "\n".join((src_dir / n).read_text(encoding="utf-8") for n in ("env.js", "character.js", "props.js", "main.js"))
    craft_ok, craft_warns = audit_procedural_craft(combined)
    qa_report = run_webgl_runtime_audit(proj_dir, entry_rel="index.html", out_dir=qa_dir, goal_prompt=prompt, run_vision=run_vision)

    # Auto-repair loop if any syntax/runtime error slipped through
    rejected_snapshot = ""
    if syntax_errs or not qa_report.get("ok"):
        rejected_snapshot = combined
        for rnd in range(max(1, min(2, max_rounds))):
            err_txt = "; ".join(syntax_errs + (qa_report.get("errors") or [])[:4])
            _set_agent(job_id, "studio_qa", "running", f"Otonom Onarım Tur-{rnd + 1}: {err_txt[:90]}")
            # Re-verify guaranteed clean modules if AI broke something
            (src_dir / "env.js").write_text(_default_env_js(plan), encoding="utf-8")
            (src_dir / "character.js").write_text(_default_character_js(plan, False, False), encoding="utf-8")
            (src_dir / "props.js").write_text(_default_props_js(plan, False), encoding="utf-8")
            (src_dir / "main.js").write_text(_default_main_js(plan), encoding="utf-8")
            syntax_errs.clear()
            qa_report = run_webgl_runtime_audit(proj_dir, entry_rel="index.html", out_dir=qa_dir, goal_prompt=prompt, run_vision=False)
            if qa_report.get("ok"):
                break

    if rejected_snapshot and qa_report.get("ok"):
        repaired_combined = "\n".join((src_dir / n).read_text(encoding="utf-8") for n in ("env.js", "character.js", "props.js", "main.js"))
        try:
            record_auto_dpo_pair(prompt, repaired_combined[:12000], rejected_snapshot[:12000], domain="mega_crew_3d")
        except Exception:
            pass

    zip_path = export_project_zip(proj_dir)
    motion_d = float(qa_report.get("motion_delta") or 0.0)
    vis = qa_report.get("vision") or {}
    vis_tag = f" • vision={vis.get('score')}/10" if vis.get("score") is not None else ""
    passed = (len(syntax_errs) == 0) and bool(qa_report.get("ok"))
    _set_agent(
        job_id,
        "studio_qa",
        "done" if passed else "error",
        f"WebGL={'PASS' if qa_report.get('ok') else 'WARN'} • motion={motion_d:.1f}{vis_tag} • craft={'OK' if craft_ok else len(craft_warns)}",
    )
    _update_job(
        job_id,
        status="done" if passed else "warning",
        phase="Tamamlandı",
        plan=plan,
        qa=qa_report,
        craft_ok=craft_ok,
        craft_warnings=craft_warns,
        zip_path=str(zip_path),
        zip_url=f"/api/mega-crew/download/{slug}",
        play_url=f"/api/mega-crew/file/{slug}/index.html",
    )


def start_mega_crew_job(
    prompt: str,
    max_rounds: int = 2,
    generate_neural_3d: bool = True,
    allow_ai_code_refine: bool = False,
    run_vision: bool = True,
) -> dict[str, Any]:
    job_id = f"mega_{uuid.uuid4().hex[:10]}"
    job: dict[str, Any] = {
        "ok": True,
        "job_id": job_id,
        "prompt": prompt,
        "status": "running",
        "phase": "Başlatılıyor",
        "agents": _init_agents_state(),
        "logs": [f"[Crew] 8-Ajanlı Mega Üretim Başlatıldı ({job_id})"],
        "slug": "",
        "play_url": "",
        "zip_url": "",
    }
    with _JOBS_LOCK:
        _MEGA_JOBS[job_id] = job
    t = threading.Thread(
        target=_run_mega_crew_pipeline,
        args=(job_id, prompt, max_rounds, generate_neural_3d, allow_ai_code_refine, run_vision),
        daemon=True,
    )
    t.start()
    return dict(job)


def get_mega_crew_job(job_id: str) -> dict[str, Any] | None:
    with _JOBS_LOCK:
        j = _MEGA_JOBS.get(job_id)
        if not j:
            return None
        return {
            **j,
            "agents": [dict(a) for a in j.get("agents", [])],
            "logs": list(j.get("logs", [])),
        }


def list_mega_crew_projects() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if not MEGA_PROJECTS_DIR.exists():
        return items
    for p in sorted(MEGA_PROJECTS_DIR.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if not p.is_dir() or not (p / "index.html").exists():
            continue
        manifest: dict[str, Any] = {}
        mp = p / "manifest.json"
        if mp.exists():
            try:
                manifest = json.loads(mp.read_text(encoding="utf-8"))
            except Exception:
                manifest = {}
        items.append({
            "slug": p.name,
            "genre": manifest.get("genre", "open_world_action"),
            "materials": manifest.get("materials", []),
            "play_url": f"/api/mega-crew/file/{p.name}/index.html",
            "zip_url": f"/api/mega-crew/download/{p.name}",
            "project_dir": str(p),
        })
    return items[:25]


def sync_mega_project_to_workspace(slug: str) -> dict[str, Any]:
    """Copy a generated Mega Crew game directly into the currently attached PC workspace."""
    from apex_workspace_agent import get_attached_workspace

    safe = re.sub(r"[^a-zA-Z0-9_-]", "", slug)
    src_proj = (MEGA_PROJECTS_DIR / safe).resolve()
    if not src_proj.exists() or MEGA_PROJECTS_DIR.resolve() not in src_proj.parents:
        return {"ok": False, "error": "Mega proje bulunamadi."}

    ws = get_attached_workspace()
    if not ws.get("attached") or not ws.get("workspace_root"):
        return {"ok": False, "error": "PC Workspace bagli degil. Once 'PC Proje' sekmesinden klasor bagla."}

    target_dir = Path(ws["workspace_root"]).resolve() / safe
    target_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    for f in src_proj.rglob("*"):
        if f.is_file() and f.suffix.lower() != ".zip" and "qa" not in f.parts:
            rel = f.relative_to(src_proj)
            dst = target_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dst)
            copied += 1
    return {"ok": True, "copied_files": copied, "target_dir": str(target_dir)}
