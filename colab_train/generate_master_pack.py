# -*- coding: utf-8 -*-
"""AEGIS-3D-Forge Interior & Mechanical Animation Master Pack Generator ($0 CODE_ARCHITECT)."""

import ast
import concurrent.futures
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
STUDIO_DIR = ROOT_DIR / "aegis_3d_studio"
OUTPUT_PATH = Path(__file__).resolve().parent / "aegis_master_interior_pack.jsonl"
WORKER_URL = "https://aegis-super-brain.aegis-os-riot.workers.dev/v1/chat/completions"

FORBIDDEN_USER_TRIGGERS = re.compile(
    r"(?:opus|sonnet|claude|pro çöz|en güçlü model|3d model|3d karakter|"
    r"3d tasarla|3d çiz|3d sahne|3 boyutlu|karakter tasarla|3d oyun|three\.js)",
    re.IGNORECASE,
)

SYS_BPY_INTERIOR = (
    "Sen AEGIS-3D-Forge baş mekanik ve kokpit modelleme mühendisisin. Tek kapalı kabuk yerine şeffaf camların arkasında "
    "görünen gerçek iç mekân (koltuk, kokpit ekranı, döner direksiyon/kumanda kolu), bağımsız süspansiyon + sabit fren "
    "kaliperi + dönen jant/rotor, açılan kapı/kanopi ve gerçek `Armature` + `pose.bones` `keyframe_insert` animasyonlu "
    "`Blender Python (bpy)` kodları yazıp `export_animations=True` ile `.glb` dışa aktarırsın."
)

SYS_WEBGL_INTERIOR = (
    "Sen AEGIS-3D-Forge etkileşimli WebGL araç/kokpit oyun mühendisisin. Tek dosya `index.html` içinde Three.js r160+ "
    "kullanarak çok parçalı eklemli araç/mech (gerçek iç kokpit, canlı CanvasTexture gösterge paneli, ön tekerle senkron "
    "dönen direksiyon, açılan kapılar/hava freni kanadı, süspansiyon ağırlık transferi, sürücü kokpit kamerası + takip "
    "kamerası geçişi, Web Audio ses ve oyun HUD'ı) üretirsin."
)

# 16 specialized interior + mechanical animation tasks (beyond the 2 handcrafted gold assets)
TASKS = [
    # --- 10 BPY INTERIOR & MECHANICAL RIGS ---
    (
        "bpy_anim", "cockpit_cars",
        "python script kod yaz: Blender bpy + Armature ile iç mekânlı fütüristik drift coupé (şeffaf cam ardında kova koltuklar, gösterge ekranı, dönen SteeringWheel kemiği, açılır Door_L/Door_R kapıları, 4 tekerlekte sabit Caliper kemikleri ve dönen Wheel kemikleri, keyframe_insert animasyon ve /tmp/drift_coupe_rig.glb export_animations=True).",
        "Oyun için içi görünür kokpitli, açılır kapılı, sabit kaliperli ve direksiyon animasyonlu drift arabası 3D modeli Blender bpy ile üret ve .glb çıkar.",
    ),
    (
        "bpy_anim", "cockpit_cars",
        "python script kod yaz: Blender bpy + Armature ile açık kokpitli Formula yarış aracı (Halo bar, kask başlığı, dönen dijital göstergeli F1 direksiyonu SteeringWheel, süspansiyon salıncak kemikleri Wishbone_FL/FR/RL/RR, dönen tekerlekler ve DRS arka kanat DRS_Flap keyframe_insert animasyonu, /tmp/f1_cockpit_rig.glb export).",
        "Yarış oyunu için DRS kanatlı, süspansiyon kollu ve direksiyonu dönen açık kokpit Formula arabası 3D modeli Blender bpy ile yaz.",
    ),
    (
        "bpy_anim", "cockpit_cars",
        "python script kod yaz: Blender bpy + Armature ile içi tam donanımlı off-road buggy / askeri keşif aracı (boru kafes roll-cage, iki yarış koltuğu, döner direksiyon, yukarı açılan yan fileler, 4 bağımsız uzun amortisör süspansiyon kemiği, tavan projektörü ve /tmp/offroad_buggy_rig.glb export).",
        "Açık dünya oyunu için roll-cage iç kokpitli ve uzun süspansiyon animasyonlu off-road buggy 3D modeli Blender bpy ile yap.",
    ),
    (
        "bpy_anim", "cockpit_aircraft",
        "python script kod yaz: Blender bpy + Armature ile kokpiti açılan jet savaş uçağı (şeffaf Canopy kemiği yukarı açılır, içeride fırlatma koltuğu + HOTAS kontrol kolu + HUD camı, katlanır iniş takımı LandingGear_F/L/R, hareketli elevatör/flap kanatçıkları keyframe_insert animasyonlu, /tmp/fighter_jet_rig.glb export).",
        "Uçuş oyunu için kanopisi açılan, içinde pilot koltuğu/HUD olan ve iniş takımı kapanan jet savaş uçağı 3D modeli Blender bpy ile üret.",
    ),
    (
        "bpy_anim", "cockpit_aircraft",
        "python script kod yaz: Blender bpy + Armature ile cam kokpitli taarruz helikopteri (şeffaf burun kanopisi ardında çift pilot koltuğu ve kontrol konsolu, dönen MainRotor ve TailRotor kemikleri, alt burun döner makineli top TurretGimbal, yan silah pilonları keyframe_insert animasyonu, /tmp/gunship_heli_rig.glb export).",
        "Oyun için şeffaf çift koltuklu kokpitli, döner rotorlu ve alt tareti hareketli savaş helikopteri 3D modeli Blender bpy ile oluştur.",
    ),
    (
        "bpy_anim", "cockpit_mechs",
        "python script kod yaz: Blender bpy + Armature ile ön zırhı açılan pilotlu ağır savaş mech (Hatch_Front açılınca içinde oturan pilot + neon kontrol kolları görünür, eklemli bacak yürüyüşü ve çift omuz topu geri tepme keyframe_insert animasyonu, PBR titanyum/emissive, /tmp/cockpit_mech_rig.glb export).",
        "Oyun için ön kokpit kapağı açılan, içinde pilot konsolu görünen ve yürüyen savaş mech 3D modeli Blender bpy ile tasarla.",
    ),
    (
        "bpy_anim", "cockpit_armor",
        "python script kod yaz: Blender bpy + Armature ile zırhlı tekerlekli APC personel taşıyıcı (açılan arka rampa RearRamp içinde sıra koltuklar görünür, üstte 360 derece döner top kulesi TurretYaw + namlu BarrelPitch, 6 tekerlek dönüşü ve süspansiyon keyframe_insert animasyonu, /tmp/apc_interior_rig.glb export).",
        "Aksiyon oyunu için arka rampası açılınca içi görünen ve tareti dönen zırhlı APC aracı 3D modeli Blender bpy ile yap.",
    ),
    (
        "bpy_anim", "cockpit_scifi",
        "python script kod yaz: Blender bpy + Armature ile kargo/keşif uzay mekiği (açılan şeffaf kanopi veya yan kapak ardında pilot koltuğu ve parlayan kokpit konsolu, dönen VTOL yan itici motorlar Thruster_L/R, kapanan iniş kızakları keyframe_insert animasyonlu, /tmp/vtol_shuttle_rig.glb export).",
        "Bilimkurgu oyunu için açılır kokpitli ve dönen VTOL motorlu uzay mekiği 3D modeli Blender bpy ile üret.",
    ),
    (
        "bpy_anim", "cockpit_vehicles",
        "python script kod yaz: Blender bpy + Armature ile şehir içi siber polis devriye arabası (camların arkasında iki koltuk, polis bilgisayarı ekranı ve dönen direksiyon; tavan LED çakar çubuğu, açılan ön kapılar ve dönen tekerlekler keyframe_insert animasyonu, /tmp/cyber_police_rig.glb export).",
        "Şehir oyunu için iç kokpitli, açılır kapılı ve çakarlı siber polis arabası 3D modeli Blender bpy ile oluştur.",
    ),
    (
        "bpy_anim", "cockpit_mechs",
        "python script kod yaz: Blender bpy + Armature ile animasyonlu mekanik kargo vinci ve kıskaç kol (operatör cam kabini içinde koltuk ve kumanda kolları, döner kule Turret, eklemli Boom/Stick ve açılıp kapanan iki çeneli kıskaç Clamp_L/R keyframe_insert animasyonu, /tmp/mech_crane_rig.glb export).",
        "Harita içi cam kabinli ve kıskacı açılıp kapanan rigli mekanik kargo vinci 3D modeli Blender bpy ile yap.",
    ),
    # --- 6 WEBGL PLAYABLE COCKPIT & MECHANICAL ANIMATION DEMOS ---
    (
        "webgl_playable", "webgl_cockpit",
        "html javascript kod yaz: Tek HTML dosyasında WebGL r160 kütüphanesi ile şehir otoyolunda sürülebilen iç kokpitli süper-araba demosu (şeffaf cam ardında koltuklar, CanvasTexture canlı dijital RPM/hız ekranı, ön tekerle dönen direksiyon, aktif arka kanat fren eğimi, 3 kamera C tuşu: Chase/Sürücü Kokpit/Orbit, WASD+Space+Shift, Web Audio sentezlenmiş motor sesi).",
        "Three.js ile sürücü kokpit kamerası, dönen direksiyonu, canlı dijital ekranı, aktif arka kanadı ve motor sesi olan oynanabilir süper araba 3D oyunu yaz.",
    ),
    (
        "webgl_playable", "webgl_cockpit",
        "html javascript kod yaz: Tek HTML dosyasında WebGL r160 ile açılır kanopili ve kokpit içinden sürülen jet uçuş oyunu (şeffaf kanopi O tuşu, kokpit içi HUD hedef göstergesi ve eğilen kumanda kolu, katlanır iniş takımı G tuşu, halkalardan geçme, WASD+Shift hızlanma, C kamera geçişi, Web Audio türbin sesi).",
        "Three.js ile kokpit kamerası, hareketli kumanda kolu, iniş takımı ve halkalı uçuş parkuru olan oynanabilir jet 3D oyunu yap.",
    ),
    (
        "webgl_playable", "webgl_cockpit",
        "html javascript kod yaz: Tek HTML dosyasında WebGL r160 ile iç kokpit kamerasından da yönetilen ağır savaş mech oyunu (1. şahıs kokpit cam çerçevesi + canlı radar HUD ile 3. şahıs geçişi C tuşu, yürürken gerçek adım sarsıntısı, mouse ile dönen gövde, sol tık çift omuz topu geri tepmesi, düşman hedefler, Web Audio lazer/adım sesi).",
        "Three.js ile iç kokpit/dış kamera geçişli, adım animasyonlu ve silah geri tepmeli oynanabilir 3D savaş mech oyunu yaz.",
    ),
    (
        "webgl_playable", "webgl_cockpit",
        "html javascript kod yaz: Tek HTML dosyasında WebGL r160 ile kelebek kapıları ve süspansiyonu test edilebilen lüks araba garaj + test pisti (renk seçici, kapılar O tuşu, süspansiyon zıplama testi, far/fren diski kızarma, sürücü koltuğuna geçip direksiyonu sağa sola çevirme, HOLD TO REV Web Audio egzoz sesi).",
        "Three.js ile kapıları açılan, fren diskleri kızaran, kokpitine girilebilen ve motor gazı verilebilen 3D araba garaj stüdyosu yap.",
    ),
    (
        "webgl_playable", "webgl_cockpit",
        "html javascript kod yaz: Tek HTML dosyasında WebGL r160 ile kokpit içi ve dışı kameralı taarruz helikopteri şehir devriyesi (dönen ana/kuyruk rotor, ileri gidince gövde öne pitch eğilmesi, kokpit içinde canlı irtifa/pusula CanvasTexture ekranı, WASD+Q/E+Space/Shift uçuş, binalar arası hedef vurma HUD).",
        "Three.js ile rotorları dönen, gövdesi eğilen ve kokpit ekranı canlı çalışan oynanabilir 3D helikopter oyunu kodla.",
    ),
    (
        "webgl_playable", "webgl_cockpit",
        "html javascript kod yaz: Tek HTML dosyasında WebGL r160 ile çok parçalı modüler şehir polis takip oyunu (çakar ışıklı polis aracı + kaçan hedef spor araba, şeffaf cam içi koltuk/direksiyon, virajda gövde roll ve süspansiyon, fren yapınca stop lambası & hava freni, minimap ve Web Audio siren/motor sesi).",
        "Three.js ile gövde yatışı, aktif ışıkları, iç kokpiti ve minimap'i olan oynanabilir 3D şehir polis takip oyunu yaz.",
    ),
]


def extract_code_block(text: str, lang_hints: tuple[str, ...]) -> str | None:
    pattern = re.compile(r"```([a-zA-Z0-9_-]*)\s*\n(.*?)```", re.DOTALL)
    matches = pattern.findall(text)
    if not matches:
        return None
    for lang, code in matches:
        if lang.lower() in lang_hints:
            return code.strip()
    return matches[0][1].strip()


def validate_response(kind: str, text: str) -> tuple[bool, str]:
    if not text or len(text) < 700:
        return False, "too_short"
    if "TODO" in text or "placeholder" in text.lower():
        return False, "contains_todo"

    if kind == "bpy_anim":
        code = extract_code_block(text, ("python", "py", ""))
        if not code or len(code) < 1200:
            return False, "bpy_code_too_short"
        try:
            ast.parse(code)
        except SyntaxError as exc:
            return False, f"bpy_syntax_error:{exc.lineno}"
        if "import bpy" not in code:
            return False, "missing_import_bpy"
        if "export_scene.gltf" not in code and ".glb" not in code:
            return False, "missing_glb_export"
        if "armatures" not in code and "ARMATURE" not in code:
            return False, "missing_armature"
        if "keyframe_insert" not in code:
            return False, "missing_keyframe_insert"
        return True, "ok"

    code = extract_code_block(text, ("html", "htm", "javascript", "js", ""))
    if not code or len(code) < 1800:
        return False, "webgl_code_too_short"
    for req in ("WebGLRenderer", "PerspectiveCamera", "Scene", "keydown"):
        if req not in code:
            return False, f"missing_{req}"
    if "requestAnimationFrame" not in code and "setAnimationLoop" not in code:
        return False, "missing_render_loop"
    return True, "ok"


def call_worker(vip_key: str, system_prompt: str, user_prompt: str, timeout: int = 70) -> tuple[dict, str]:
    if FORBIDDEN_USER_TRIGGERS.search(user_prompt):
        raise ValueError(f"Unsafe trigger term leaked: {user_prompt[:80]}")
    payload = {
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.3,
        "stream": False,
    }
    req = urllib.request.Request(
        WORKER_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-Aegis-Vip-Key": vip_key,
            "User-Agent": "AEGIS-Master-Interior-Pack/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        data = json.loads(raw)
        agent_hdr = resp.headers.get("X-Aegis-Agent") or data.get("agent") or "UNKNOWN"
        return data, agent_hdr


def process_task(idx: int, task: tuple[str, str, str, str], vip_key: str) -> dict | None:
    kind, category, safe_user_prompt, stored_prompt = task
    sys_prompt = SYS_BPY_INTERIOR if kind == "bpy_anim" else SYS_WEBGL_INTERIOR
    last_reason = "init"
    for attempt in range(3):
        try:
            prompt_for_call = safe_user_prompt
            if attempt > 0:
                prompt_for_call += (
                    f" (Önceki deneme eksik kaldı [{last_reason}]. Tam, hatasız, sıfırdan çalışan tek eksiksiz kod bloğu ver.)"
                )
            data, agent = call_worker(vip_key, sys_prompt, prompt_for_call)
            if agent == "CLAUDE_EXPLICIT":
                raise RuntimeError("GUARDRAIL TRIPPED: CLAUDE_EXPLICIT!")
            choices = data.get("choices") or []
            content = (choices[0].get("message") or {}).get("content", "") if choices else ""
            engine = data.get("engine", "unknown")
            ok, reason = validate_response(kind, content)
            if ok:
                print(f"[{idx:02d}/{len(TASKS)}] PASS ({kind}/{category}) via {engine} [{agent}] ({len(content)} chars)", flush=True)
                return {
                    "meta": {"kind": kind, "category": category, "engine": engine, "agent": agent},
                    "row": {
                        "messages": [
                            {"role": "system", "content": sys_prompt},
                            {"role": "user", "content": stored_prompt},
                            {"role": "assistant", "content": content.strip()},
                        ]
                    },
                }
            last_reason = reason
            print(f"[{idx:02d}/{len(TASKS)}] RETRY {attempt + 1} ({kind}/{category}) via {engine}: {reason}", flush=True)
        except urllib.error.HTTPError as exc:
            last_reason = f"http_{exc.code}"
            time.sleep(1.5 * (attempt + 1))
        except Exception as exc:
            last_reason = str(exc)[:60]
            if "CLAUDE_EXPLICIT" in str(exc):
                raise
            time.sleep(1.5 * (attempt + 1))
    print(f"[{idx:02d}/{len(TASKS)}] DROP ({kind}/{category}) reason={last_reason}", flush=True)
    return None


def main() -> int:
    vip_key = os.environ.get("AEGIS_VIP_KEY", "").strip()
    if not vip_key:
        print("ERROR: Set AEGIS_VIP_KEY environment variable.", file=sys.stderr)
        return 1

    # Seed first 2 handcrafted gold master rows
    gold_py = (STUDIO_DIR / "supercar_cockpit_rig.py").read_text(encoding="utf-8")
    gold_html = (STUDIO_DIR / "coastline_cockpit_demo.html").read_text(encoding="utf-8")
    rows = [
        {
            "meta": {"kind": "bpy_anim", "category": "gold_cockpit", "engine": "handcrafted_gold", "agent": "CODE_ARCHITECT"},
            "row": {
                "messages": [
                    {"role": "system", "content": SYS_BPY_INTERIOR},
                    {
                        "role": "user",
                        "content": "Oyun için şeffaf cam ardında koltukları, dijital ekranı, dönen direksiyonu, açılır kelebek kapıları, aktif arka kanadı ve sabit kaliper + bağımsız 4 tekerlek rigi olan süper-araba 3D modelini Blender bpy ile üret ve .glb dışa aktar.",
                    },
                    {"role": "assistant", "content": f"```python\n{gold_py}\n```"},
                ]
            },
        },
        {
            "meta": {"kind": "webgl_playable", "category": "gold_cockpit", "engine": "handcrafted_gold", "agent": "CODE_ARCHITECT"},
            "row": {
                "messages": [
                    {"role": "system", "content": SYS_WEBGL_INTERIOR},
                    {
                        "role": "user",
                        "content": "Blue Hour atmosferli, ıslak asfalt yansımalı, kelebek kapıları açılan, aktif hava freni kanatlı, fren diskleri kızaran, sürücü kokpit kamerası + canlı dijital göstergeli + Web Audio V10 motor sesli oynanabilir Three.js 3D yarış & garaj oyunu yaz.",
                    },
                    {"role": "assistant", "content": f"```html\n{gold_html}\n```"},
                ]
            },
        },
    ]

    print(f"Generating Master Interior & Mechanical Pack: 2 handcrafted + {len(TASKS)} synthetic ($0 CODE_ARCHITECT)...")
    t0 = time.time()
    ordered = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futs = {pool.submit(process_task, i + 1, t, vip_key): i for i, t in enumerate(TASKS)}
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            if res is not None:
                ordered[futs[fut]] = res
    for i in sorted(ordered):
        rows.append(ordered[i])

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        for item in rows:
            f.write(json.dumps(item["row"], ensure_ascii=False) + "\n")

    kinds = Counter(r["meta"]["kind"] for r in rows)
    engines = Counter(r["meta"]["engine"] for r in rows)
    agents = Counter(r["meta"]["agent"] for r in rows)
    print(f"\n=== MASTER PACK SUMMARY ({time.time() - t0:.1f}s) ===")
    print(f"Total verified master rows: {len(rows)} / {len(TASKS) + 2}")
    print(f"Output: {OUTPUT_PATH} ({OUTPUT_PATH.stat().st_size:,} bytes)")
    print(f"Kinds: {dict(kinds)} | Engines: {dict(engines)} | Agents: {dict(agents)}")
    assert "CLAUDE_EXPLICIT" not in agents
    return 0 if len(rows) >= 14 else 2


if __name__ == "__main__":
    raise SystemExit(main())
