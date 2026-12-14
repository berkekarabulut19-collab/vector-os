# language: Python 3.14, file: backend/apex_omni_agent.py, target: Windows 11
"""VECTOR-APEX OMNI — Autonomous Multi-Round Astra-Style Builder:
Plan -> Optional Neural 3D/PBR/Draco -> Generate -> Static & Runtime Validate ->
Vision Critique -> Auto-Checkpoint & Rollback -> Polish -> .ZIP Bundle Export.
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import threading
import time
import urllib.request
import uuid
import zipfile
from pathlib import Path
from typing import Any

from config import PROJECT_ROOT, load_config
from apex_multimodel_3d import generate_multimodel_3d_asset
from apex_pbr_draco import generate_procedural_pbr_pack, optimize_glb_with_blender

OMNI_PROJECTS_DIR = PROJECT_ROOT / "runtime" / "omni_projects"
OMNI_PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

OMNI_GENRE_PRESETS: dict[str, dict[str, Any]] = {
    "alpine_racing": {
        "title": "Alpine-to-Coast Racing (Strada-Grade)",
        "checklist": [
            "Curved multi-part sports car geometry with clearcoat PBR paint, LED taillights, active airbrake wing, and openable doors",
            "First-person cockpit POV with gloved driver hands on rotating steering wheel, digital RPM/speed cluster, and center GPS map",
            "Winding elevation mountain pass road with wet asphalt specular reflections, dynamic weather/rain toggle, pine trees, and guardrails",
            "Real-time collision sparks, fire particles, cracked windshield overlay, repair hotkey, AI rivals, and procedural Web Audio V10 sound",
        ],
        "pbr_material": "wet_asphalt",
    },
    "cyberpunk_city": {
        "title": "Cyberpunk Open-World City",
        "checklist": [
            "Procedural neon-lit city blocks with wet reflective streets, holographic billboards, volumetric fog, and dynamic day/night toggle",
            "Articulated third-person + first-person character controller with sprint, jump, dash, and smooth orbital camera collision",
            "Interactive NPC traffic/drones, dynamic point lights, rain shader particles, and diegetic HUD radar",
        ],
        "pbr_material": "wet_asphalt",
    },
    "tactical_fps": {
        "title": "Tactical 3D FPS Arena",
        "checklist": [
            "PointerLock FPS controller with smooth recoil, weapon sway, muzzle flash light, shell casings, and ADS zoom",
            "Multi-level industrial cover arena with PBR metallic crates, dynamic shadows, destructible targets, and AI patrol bots",
            "Hitmarker feedback, procedural gunshot/reload Web Audio synthesizer, ammo/health/wave HUD",
        ],
        "pbr_material": "brushed_metal",
    },
    "action_rpg": {
        "title": "Action RPG Combat Sandbox",
        "checklist": [
            "Third-person melee combat with dodge roll i-frames, sword slash trails, hitstop freeze frames, and camera shake",
            "Ruined temple terrain with atmospheric lighting, glowing runes, boss enemy AI with telegraph attacks, and stamina/HP bars",
        ],
        "pbr_material": "carbon_fiber",
    },
    "custom": {
        "title": "Serbest Özel Proje",
        "checklist": [
            "High-craft PBR materials (metallic/roughness/clearcoat), dynamic 3-point lighting, shadows, and smooth 60 FPS animation loop",
            "Responsive keyboard/mouse controls, multiple camera angles, procedural Web Audio feedback, and crisp zero-overlap HUD",
        ],
        "pbr_material": "carbon_fiber",
    },
}


class CheckpointVault:
    """Stores every round's artifact + score and automatically rolls back if quality drops."""

    def __init__(self, project_dir: Path, filename: str = "index.html") -> None:
        self.project_dir = project_dir
        self.filename = filename
        self.cp_dir = project_dir / "checkpoints"
        self.cp_dir.mkdir(parents=True, exist_ok=True)
        self.history: list[dict[str, Any]] = []
        self.best_score: float = -1.0
        self.best_round: int = 0
        self.best_code: str = ""

    def record(self, round_idx: int, code: str, score: float, errors: list[str], engine: str) -> dict[str, Any]:
        r_dir = self.cp_dir / f"round_{round_idx}"
        r_dir.mkdir(parents=True, exist_ok=True)
        (r_dir / self.filename).write_text(code, encoding="utf-8")
        entry = {
            "round": round_idx,
            "score": round(float(score), 2),
            "chars": len(code),
            "errors": errors,
            "engine": engine,
            "ts": int(time.time()),
            "rolled_back": False,
        }
        if score >= self.best_score and (len(errors) == 0 or not self.best_code):
            self.best_score = float(score)
            self.best_round = round_idx
            self.best_code = code
            (self.project_dir / self.filename).write_text(code, encoding="utf-8")
        else:
            entry["rolled_back"] = True
            if self.best_code:
                (self.project_dir / self.filename).write_text(self.best_code, encoding="utf-8")
        (r_dir / "meta.json").write_text(json.dumps(entry, indent=2, ensure_ascii=False), encoding="utf-8")
        self.history.append(entry)
        return entry


def validate_web_build(html_text: str) -> dict[str, Any]:
    """Static structural + 3D/gameplay quality audit returning errors, warnings, and rubric score (0..10)."""
    txt = str(html_text or "")
    errors: list[str] = []
    warnings: list[str] = []
    score = 0.0

    if len(txt) < 1200:
        errors.append("HTML cok kisa (<1200 karakter), muhtemelen kesilmis.")
    else:
        score += 1.5

    low = txt.lower()
    if "<html" not in low or "</html>" not in low:
        errors.append("Eksik <html> veya </html> kapanis etiketi.")
    else:
        score += 1.0

    open_scripts = len(re.findall(r"<script\b", low))
    close_scripts = len(re.findall(r"</script>", low))
    if open_scripts == 0 or open_scripts != close_scripts:
        errors.append(f"Dengesiz <script> etiketleri (acik={open_scripts}, kapali={close_scripts}).")
    else:
        score += 1.2

    if re.search(r"\bTODO\b|//\s*\.\.\.", txt):
        warnings.append("Kod icinde TODO veya placeholder izi bulundu.")
    else:
        score += 0.8

    # Feature depth checks (PBR, lighting, controls, audio, HUD, camera, effects)
    checks = [
        (r"three|WebGLRenderer|canvas", 1.2, "3D/WebGL renderer eksik"),
        (r"MeshPhysicalMaterial|MeshStandardMaterial|clearcoat|roughness", 1.0, "PBR materyal/clearcoat zayif"),
        (r"DirectionalLight|HemisphereLight|PointLight|shadowMap", 0.8, "Dinamik isik/golge eksik"),
        (r"keydown|keyup|pointerlock|addEventListener", 0.8, "Etkilesimli kontroller eksik"),
        (r"AudioContext|webkitAudioContext|OscillatorNode", 0.7, "Prosedurel Web Audio ses eksik"),
        (r"requestAnimationFrame|setAnimationLoop", 0.6, "Animasyon dongusu eksik"),
        (r"hud|speed|rpm|score|health|camera", 0.4, "HUD/kamera geri bildirimi zayif"),
    ]
    for pat, pts, warn_msg in checks:
        if re.search(pat, txt, re.IGNORECASE):
            score += pts
        else:
            warnings.append(warn_msg)

    if errors:
        score = min(score, 4.5)
    return {
        "ok": len(errors) == 0,
        "score": round(min(10.0, score), 2),
        "errors": errors,
        "warnings": warnings,
        "chars": len(txt),
    }


def _strip_think_and_fence(raw: str, preferred: tuple[str, ...] = ("html", "htm")) -> str:
    clean = re.sub(r"<think>[\s\S]*?</think>", "", str(raw or ""), flags=re.IGNORECASE)
    clean = re.sub(r"<think>[\s\S]*$", "", clean, flags=re.IGNORECASE).strip()
    matches = re.findall(r"```([a-zA-Z0-9_-]*)\s*\n([\s\S]*?)```", clean)
    if matches:
        for lang, code in matches:
            if lang.lower() in preferred:
                return code.strip()
        return matches[0][1].strip()
    m_open = re.search(r"```[a-zA-Z0-9_-]*\s*\n([\s\S]*)$", clean)
    if m_open:
        return re.sub(r"\n?```\s*$", "", m_open.group(1)).strip()
    return clean


def _call_super_brain(messages: list[dict[str, str]], model_id: str = "vector-apex-code", temperature: float = 0.3) -> tuple[bool, str, str]:
    cfg = load_config()
    colab_url = str(cfg.get("colab_api_url") or "").strip().rstrip("/")
    if colab_url.startswith("https://"):
        try:
            hreq = urllib.request.Request(f"{colab_url}/health", headers={"User-Agent": "VECTOR-APEX-OMNI/26"})
            with urllib.request.urlopen(hreq, timeout=3.5) as hr:
                hjson = json.loads(hr.read().decode("utf-8"))
            if hjson.get("ok"):
                colab_headers = {"Content-Type": "application/json", "User-Agent": "VECTOR-APEX-OMNI/26"}
                ck = str(cfg.get("colab_api_key") or "").strip()
                if ck:
                    colab_headers["Authorization"] = f"Bearer {ck}"
                cpayload = json.dumps({"model": "vector-apex-colab", "messages": messages, "temperature": temperature, "max_tokens": 12000}).encode("utf-8")
                creq = urllib.request.Request(f"{colab_url}/v1/chat/completions", data=cpayload, headers=colab_headers, method="POST")
                with urllib.request.urlopen(creq, timeout=120) as resp:
                    cd = json.loads(resp.read().decode("utf-8"))
                ctxt = str((cd.get("choices") or [{}])[0].get("message", {}).get("content") or "").strip()
                if ctxt:
                    return True, ctxt, str(cd.get("engine") or f"colab:{hjson.get('model', 'gpu')}")
        except Exception:
            pass

    sb_key = str(cfg.get("sandbase_api_key") or "").strip()
    if sb_key:
        # Strictly zero-credit :free Sandbase model only (never burns paid credit)
        sb_payload = json.dumps({
            "model": "deepseek/deepseek-v4.1-flash:free",
            "messages": messages,
            "temperature": temperature,
            "max_tokens": 12000,
        }).encode("utf-8")
        sb_req = urllib.request.Request(
            "https://api.sandbase.ai/v1/chat/completions",
            data=sb_payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {sb_key}",
                "User-Agent": "VECTOR-APEX-OMNI/24",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(sb_req, timeout=75) as resp:
                d = json.loads(resp.read().decode("utf-8"))
            msg = (d.get("choices") or [{}])[0].get("message") or {}
            txt = str(msg.get("content") or "").strip()
            if txt:
                return True, txt, "sandbase:dsv4.1-free"
        except Exception:
            pass

    url = str(cfg.get("aegis_super_brain_url") or "https://aegis-super-brain.aegis-os-riot.workers.dev").rstrip("/")
    vip = str(cfg.get("aegis_vip_key") or "").strip()
    headers = {"Content-Type": "application/json", "User-Agent": "VECTOR-APEX-OMNI/21"}
    if vip:
        headers["X-Aegis-Vip-Key"] = vip
    payload = json.dumps({"model": model_id, "messages": messages, "temperature": temperature, "chip": "jarvis"}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=75) as resp:
            d = json.loads(resp.read().decode("utf-8"))
        txt = str(d.get("choices", [{}])[0].get("message", {}).get("content") or "")
        eng = str(d.get("engine") or "worker")
        return bool(txt.strip()), txt, eng
    except Exception as exc:
        return False, str(exc), "error"


def vision_critique_image(png_path: str | Path, goal_prompt: str) -> dict[str, Any]:
    p = Path(png_path)
    if not p.exists():
        return {"ok": False, "score": 0.0, "critique": "Gorsel yok."}
    cfg = load_config()
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    colab_url = str(cfg.get("colab_api_url") or "").strip().rstrip("/")
    colab_key = str(cfg.get("colab_api_key") or "").strip()
    if colab_url.startswith(("http://", "https://")):
        c_headers = {"Content-Type": "application/json", "User-Agent": "VECTOR-APEX-OMNI/23"}
        if colab_key:
            c_headers["Authorization"] = f"Bearer {colab_key}"
        c_payload = json.dumps({"image_base64": b64, "goal": goal_prompt}).encode("utf-8")
        c_req = urllib.request.Request(f"{colab_url}/v1/vision/critique", data=c_payload, headers=c_headers, method="POST")
        try:
            with urllib.request.urlopen(c_req, timeout=30) as c_resp:
                cd = json.loads(c_resp.read().decode("utf-8"))
            if cd.get("ok") and cd.get("critique"):
                return {
                    "ok": True,
                    "score": min(10.0, max(0.0, float(cd.get("score") or 7.5))),
                    "critique": str(cd.get("critique") or ""),
                    "engine": str(cd.get("engine") or "colab-vision"),
                }
        except Exception:
            pass

    vip = str(cfg.get("aegis_vip_key") or "").strip()
    if not vip:
        return {"ok": False, "score": 0.0, "critique": "VIP key tanimli degil, statik rubrik kullanildi."}
    url = str(cfg.get("aegis_super_brain_url") or "https://aegis-super-brain.aegis-os-riot.workers.dev").rstrip("/")
    payload = json.dumps({
        "image_url": f"data:image/png;base64,{b64}",
        "prompt": (
            f"Hedef 3D proje: {goal_prompt}. Bu goruntuyu 0-10 arasi puanla (ilk satirda 'PUAN: X.X' yaz) ve "
            "isik/PBR, geometri, kokpit/HUD ve kusurlar icin somut duzeltme maddeleri ver."
        ),
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{url}/v1/vision",
        data=payload,
        headers={"Content-Type": "application/json", "X-Aegis-Vip-Key": vip, "User-Agent": "VECTOR-APEX-OMNI/21"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=35) as resp:
            d = json.loads(resp.read().decode("utf-8"))
        reply = str(d.get("reply") or "")
        m = re.search(r"PUAN\s*[:=]\s*(\d+(?:\.\d+)?)", reply, re.IGNORECASE)
        sc = float(m.group(1)) if m else 7.5
        return {"ok": True, "score": min(10.0, max(0.0, sc)), "critique": reply}
    except Exception as exc:
        return {"ok": False, "score": 0.0, "critique": str(exc)}


def export_project_zip(project_dir: str | Path, out_zip: str | Path | None = None) -> Path:
    src = Path(project_dir)
    zip_path = Path(out_zip) if out_zip else (src / f"{src.name}.zip")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(src.rglob("*")):
            if f.is_file() and f.resolve() != zip_path.resolve() and "checkpoints" not in f.parts:
                zf.write(f, arcname=f.relative_to(src).as_posix())
    return zip_path


# ── Background Job Manager ───────────────────────────────────────────────────
_JOBS: dict[str, dict[str, Any]] = {}
_JOBS_LOCK = threading.Lock()


def _log(job_id: str, msg: str, patch: dict[str, Any] | None = None) -> None:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return
        job["logs"].append(f"[{time.strftime('%H:%M:%S')}] {msg}")
        job["logs"] = job["logs"][-60:]
        if patch:
            job.update(patch)


def _is_cancelled(job_id: str) -> bool:
    with _JOBS_LOCK:
        return bool(_JOBS.get(job_id, {}).get("cancel_requested"))


def _run_job_thread(
    job_id: str,
    slug: str,
    prompt: str,
    genre: str,
    max_rounds: int,
    tier_mode: str,
    generate_3d_assets: bool,
) -> None:
    proj_dir = OMNI_PROJECTS_DIR / slug
    proj_dir.mkdir(parents=True, exist_ok=True)
    preset = OMNI_GENRE_PRESETS.get(genre, OMNI_GENRE_PRESETS["custom"])
    vault = CheckpointVault(proj_dir, "index.html")
    model_id = "vector-apex-3d" if tier_mode in ("flagship", "multimodel") else "vector-apex-code"

    try:
        # Phase 1: Procedural PBR Texture Pack (offline, 0 TL, instant)
        _log(job_id, f"Faz 1/4: 4-kanalli PBR doku paketi ({preset['pbr_material']}) uretiliyor...", {"phase": "pbr"})
        pbr_dir = proj_dir / "textures"
        pbr_res = generate_procedural_pbr_pack(preset["pbr_material"], pbr_dir, size=512)
        _log(job_id, f"PBR hazir ({pbr_res.get('material')}, 512px Albedo+Normal+Roughness+AO+Metallic)")

        # Phase 2: Optional Real Multi-Model Neural 3D + Draco LOD Optimization
        asset_manifest = None
        if generate_3d_assets and not _is_cancelled(job_id):
            _log(job_id, "Faz 2/4: Multi-Model Gercekci 3D (.glb) uretiliyor...", {"phase": "neural_3d"})
            asset_mode = "car_interior" if genre == "alpine_racing" else "human_anim" if genre in ("action_rpg", "tactical_fps") else "realistic_object"
            m3d = generate_multimodel_3d_asset(prompt, mode=asset_mode, asset_name=f"{slug}_hero")
            if m3d.get("ok"):
                raw_glb = PROJECT_ROOT / "runtime" / "apex_3d_assets" / m3d["slug"] / m3d["glb_file"]
                opt = optimize_glb_with_blender(raw_glb, proj_dir / "assets", target_tris=30000, render_quad=True)
                asset_manifest = {"neural": m3d, "draco": opt}
                _log(job_id, f"3D + Draco LOD tamam (tasarruf: %{opt.get('compression_saving_pct', 0)})")
            else:
                _log(job_id, f"Neural 3D atlandi ({m3d.get('error', 'mesgul')}) — yuksek detayli prosedurel Three.js ile devam.")

        # Phase 3: Persistent Multi-Round Code Forge + Multi-Model Co-Pilot + Auto-Checkpoint
        checklist_txt = "\n".join(f"- {c}" for c in preset["checklist"])
        extra_glb_hint = ""
        if asset_manifest and asset_manifest.get("draco", {}).get("ok"):
            lod0_name = Path(asset_manifest["draco"]["lod0_path"]).name
            extra_glb_hint = (
                f" Uretilmis gercek Neural 3D Draco GLB dosyasini (`./assets/{lod0_name}`) "
                "GLTFLoader + DRACOLoader ile sahneye ana model olarak yukle!"
            )
        sys_msg = (
            "Sen VECTOR-APEX OMNI bas fotogercekci 3D oyun & shader mimarisin. "
            "Asla duz kutu/kure (Lego/Roblox gorunumu) kullanma: ExtrudeGeometry/LatheGeometry/CatmullRomCurve3 egri karoser "
            "ve HTMLCanvasElement prosedurel CanvasTexture PBR (karbon, deri, islak asfalt, canli RPM/GPS kadran) uret! "
            "Tek dosya `index.html` icinde Three.js r170 (`three` + `three/addons/` jsDelivr ES module importmap), "
            "RoomEnvironment veya PolyHaven HDRI (`RGBELoader` + `PMREMGenerator`), "
            "`EffectComposer` + `RenderPass` + `UnrealBloomPass` + `OutputPass` + `ACESFilmicToneMapping`, "
            "`MeshPhysicalMaterial` (clearcoat=1.0, transmission/IOR=1.52 seffaf cam, kokpit ici koltuk + donen direksiyon), "
            "eklemli karakter/NPC, C tusu kamera gecisi, Web Audio motor sesi ve sifir TODO ile eksiksiz oyun yaz."
            + extra_glb_hint
            + " Sadece tek bir ```html kod blogu dondur."
        )

        best_code = ""
        for r_idx in range(1, max_rounds + 1):
            if _is_cancelled(job_id):
                _log(job_id, "Kullanici tarafindan iptal edildi.", {"status": "cancelled"})
                return
            _log(job_id, f"Faz 3/4: Tur {r_idx}/{max_rounds} ({tier_mode}) kod insa/cila basladi...", {"phase": "forge", "round": r_idx})
            if r_idx == 1 and tier_mode == "multimodel":
                colab_mm_done = False
                cfg_mm = load_config()
                colab_url = str(cfg_mm.get("colab_api_url") or "").strip().rstrip("/")
                colab_key = str(cfg_mm.get("colab_api_key") or "").strip()
                if colab_url.startswith(("http://", "https://")):
                    try:
                        _log(job_id, "Multi-Model Colab GPU: Cevre/Shader + Arac Kokpit + Birlestirici baslatildi...")
                        hdrs = {"Content-Type": "application/json", "User-Agent": "VECTOR-APEX-OMNI/23"}
                        if colab_key:
                            hdrs["Authorization"] = f"Bearer {colab_key}"
                        req_mm = urllib.request.Request(
                            f"{colab_url}/v1/multimodel/chat",
                            data=json.dumps({"prompt": f"{prompt}\n{checklist_txt}", "mode": "html"}).encode("utf-8"),
                            headers=hdrs,
                            method="POST",
                        )
                        with urllib.request.urlopen(req_mm, timeout=160) as resp_mm:
                            d_mm = json.loads(resp_mm.read().decode("utf-8"))
                        if d_mm.get("ok") and d_mm.get("reply"):
                            ok_call, raw_reply, eng = True, str(d_mm["reply"]), str(d_mm.get("engine") or "colab-multimodel")
                            colab_mm_done = True
                    except Exception as mm_exc:
                        _log(job_id, f"Colab Multi-Model atlaniyor ({mm_exc}), Bulut Konseyi devrede...")
                if not colab_mm_done:
                    _log(job_id, "Multi-Model Bulut: Uzman 1 (Cevre/Shader) -> Uzman 2 (Arac Kokpit/Karakter) -> Integrator...")
                    ok_e, env_out, _ = _call_super_brain(
                        [
                            {"role": "system", "content": "Sen Cevre, HDRI/PMREM, CatmullRomCurve3 yol, HTMLCanvasElement prosedurel PBR doku ve GLSL post-processing uzmanisin. Yalnizca temiz JS yardimci fonksiyon/modul taslagi ver."},
                            {"role": "user", "content": f"Sahne: {prompt}\nCevre/yol/isik/shader plan ve CanvasTexture fonksiyonlarini yaz:\n{checklist_txt}"},
                        ],
                        model_id="vector-apex-code",
                        temperature=0.25,
                    )
                    ok_v, hero_out, _ = _call_super_brain(
                        [
                            {"role": "system", "content": "Sen ExtrudeGeometry/LatheGeometry spline arac govde, seffaf kokpit (direksiyon, dijital kadran, el), ve eklemli karakter geometri uzmanisin."},
                            {"role": "user", "content": f"Sahne: {prompt}\nKutu/BoxGeometry yerine spline+bevel arac kokpiti ve karakter modulu tasarla."},
                        ],
                        model_id="vector-apex-3d",
                        temperature=0.25,
                    )
                    fused_usr = (
                        f"html javascript kod yaz: {prompt}\n\nZORUNLU KRITERLER:\n{checklist_txt}\n\n"
                        + (f"CEVRE & SHADER MODULU:\n{env_out[:6000]}\n\n" if ok_e else "")
                        + (f"ARAC KOKPIT & KARAKTER MODULU:\n{hero_out[:6000]}\n\n" if ok_v else "")
                        + "Hepsini tek dosya tam calisir index.html icinde birlestir."
                    )
                    ok_call, raw_reply, eng = _call_super_brain(
                        [{"role": "system", "content": sys_msg}, {"role": "user", "content": fused_usr}],
                        model_id="vector-apex-3d",
                        temperature=0.26,
                    )
            elif r_idx == 1:
                usr = f"html javascript kod yaz: {prompt}\n\nZORUNLU KALITE KRITERLERI:\n{checklist_txt}"
                ok_call, raw_reply, eng = _call_super_brain(
                    [{"role": "system", "content": sys_msg}, {"role": "user", "content": usr}],
                    model_id=model_id,
                    temperature=0.32,
                )
            else:
                prev_audit = validate_web_build(best_code)
                issues = prev_audit["errors"] + prev_audit["warnings"]
                usr = (
                    f"html javascript kod yaz: Asagidaki oyunu Tur {r_idx}/{max_rounds} icin bir ust kaliteye yukselt.\n"
                    f"HEDEF: {prompt}\n"
                    f"TESPIT EDILEN EKSIKLER: {'; '.join(issues) or 'Gorsel detay, Canvas PBR dokular, spline egri govde, kokpit kadran ve ses zenginligini artir.'}\n"
                    f"KRITERLER:\n{checklist_txt}\n\nMEVCUT KOD:\n```html\n{best_code[:24000]}\n```"
                )
                ok_call, raw_reply, eng = _call_super_brain(
                    [{"role": "system", "content": sys_msg}, {"role": "user", "content": usr}],
                    model_id=model_id,
                    temperature=0.22,
                )
            if not ok_call:
                _log(job_id, f"Tur {r_idx} API hatasi: {raw_reply[:120]}")
                continue
            code = _strip_think_and_fence(raw_reply, ("html", "htm"))
            audit = validate_web_build(code)
            cp = vault.record(r_idx, code, audit["score"], audit["errors"], eng)
            best_code = vault.best_code
            _log(
                job_id,
                f"Tur {r_idx} skor={audit['score']}/10 | hata={len(audit['errors'])} | motor={eng}"
                + (" (GERI ALINDI -> en iyi checkpoint korundu)" if cp["rolled_back"] else " (YENI EN IYI)"),
                {"best_score": vault.best_score, "best_round": vault.best_round, "checkpoints": vault.history},
            )
            if vault.best_score >= 9.0 and len(audit["errors"]) == 0 and r_idx >= 2:
                _log(job_id, "Hedef kalite esigi (>=9.0/10, 0 hata) yakalandi, erken final!")
                break

        # Phase 4: Manifest + ZIP Export
        _log(job_id, "Faz 4/4: Proje paketi (.zip) hazirlaniyor...", {"phase": "package"})
        manifest = {
            "ok": True,
            "job_id": job_id,
            "slug": slug,
            "prompt": prompt,
            "genre": genre,
            "tier_mode": tier_mode,
            "best_score": vault.best_score,
            "best_round": vault.best_round,
            "checkpoints": vault.history,
            "pbr": pbr_res,
            "assets": asset_manifest,
            "play_url": f"/api/omni/file/{slug}/index.html",
            "zip_url": f"/api/omni/download/{slug}",
            "created_at": int(time.time()),
        }
        (proj_dir / "omni_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        zip_path = export_project_zip(proj_dir)
        _log(
            job_id,
            f"TAMAMLANDI! En iyi skor: {vault.best_score}/10 | Paket: {zip_path.name} ({zip_path.stat().st_size // 1024} KB)",
            {
                "status": "completed",
                "phase": "done",
                "play_url": manifest["play_url"],
                "zip_url": manifest["zip_url"],
                "manifest": manifest,
            },
        )
    except Exception as exc:
        _log(job_id, f"Beklenmeyen hata: {exc}", {"status": "failed", "error": str(exc)})


def start_omni_job(
    prompt: str,
    genre: str = "alpine_racing",
    max_rounds: int = 3,
    tier_mode: str = "free",
    generate_3d_assets: bool = False,
) -> dict[str, Any]:
    clean = str(prompt or "").strip()
    if not clean:
        return {"ok": False, "error": "Prompt bos olamaz."}
    max_rounds = max(1, min(10, int(max_rounds or 3)))
    job_id = uuid.uuid4().hex[:10]
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", clean.lower()).strip("_-")[:28] or "omni_proj"
    slug = f"{slug}_{job_id[:6]}"
    job = {
        "ok": True,
        "job_id": job_id,
        "slug": slug,
        "status": "running",
        "phase": "init",
        "round": 0,
        "max_rounds": max_rounds,
        "best_score": 0.0,
        "best_round": 0,
        "checkpoints": [],
        "logs": [f"[{time.strftime('%H:%M:%S')}] VECTOR-APEX OMNI gorevi baslatildi ({genre}, {max_rounds} tur)."],
        "cancel_requested": False,
        "play_url": "",
        "zip_url": "",
    }
    with _JOBS_LOCK:
        _JOBS[job_id] = job
    t = threading.Thread(
        target=_run_job_thread,
        args=(job_id, slug, clean, genre, max_rounds, tier_mode, bool(generate_3d_assets)),
        daemon=True,
    )
    t.start()
    return dict(job)


def get_omni_job(job_id: str) -> dict[str, Any] | None:
    with _JOBS_LOCK:
        j = _JOBS.get(job_id)
        return dict(j) if j else None


def cancel_omni_job(job_id: str) -> bool:
    with _JOBS_LOCK:
        j = _JOBS.get(job_id)
        if not j:
            return False
        j["cancel_requested"] = True
        return True


def list_omni_projects() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if not OMNI_PROJECTS_DIR.exists():
        return items
    for d in sorted(OMNI_PROJECTS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        mf = d / "omni_manifest.json"
        if d.is_dir() and mf.exists():
            try:
                items.append(json.loads(mf.read_text(encoding="utf-8")))
            except Exception:
                pass
    return items[:24]
