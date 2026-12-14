# -*- coding: utf-8 -*-
"""AEGIS-Qwen3-14B-Titan3D Live Colab Polish + Fixed-Fence .glb Verification Script.
Designed for `%run -i /content/run_polish_and_verify.py` inside the live Colab kernel.
"""

import inspect
import json
import os
import re
import subprocess
import traceback
import urllib.request
import torch
from datasets import load_dataset
from trl import SFTConfig, SFTTrainer
from unsloth import FastLanguageModel

MASTER_URL = "https://raw.githubusercontent.com/berkekarabulut19-collab/vector-os/main/colab_train/aegis_master_interior_pack.jsonl"
LORA_DIR = "/content/aegis_qwen3_14b_titan3d_lora"
GGUF_DIR = "/content/aegis_qwen3_14b_titan3d_gguf"


def _list_dir_sizes(path):
    if not os.path.isdir(path):
        return []
    items = []
    for root, _, files in os.walk(path):
        for fn in sorted(files):
            fp = os.path.join(root, fn)
            rel = os.path.relpath(fp, path)
            items.append(f"{rel} ({os.path.getsize(fp):,} B)")
    return items


def _strip_think(txt: str) -> str:
    txt = re.sub(r"<think>.*?</think>", "", txt, flags=re.DOTALL)
    txt = re.sub(r"<think>.*$", "", txt, flags=re.DOTALL)
    return txt.strip()


def _extract_block(txt: str, langs: tuple = ("python", "py", "")) -> str:
    clean = _strip_think(txt)
    matches = re.findall(r"```([a-zA-Z0-9_-]*)\s*\n(.*?)```", clean, re.DOTALL)
    if matches:
        for lang, code in matches:
            if lang.lower() in langs:
                return code.strip()
        return matches[0][1].strip()
    # Handle truncated/unclosed markdown code fences cleanly
    m_open = re.search(r"```[a-zA-Z0-9_-]*\s*\n(.*)", clean, re.DOTALL)
    if m_open:
        code = m_open.group(1)
        code = re.sub(r"\n?```\s*$", "", code)
        return code.strip()
    return clean.strip()


def _chat_generate(messages: list, max_new_tokens: int = 3800, temperature: float = 0.25) -> str:
    try:
        pt = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
        )
    except TypeError:
        pt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inp = tokenizer(pt, return_tensors="pt").to("cuda")
    out = model.generate(**inp, max_new_tokens=max_new_tokens, use_cache=True, temperature=temperature)
    return tokenizer.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True)


def forge_3d_verified(prompt: str, out_glb: str, max_repairs: int = 2, render_preview: bool = True):
    sys_msg = (
        "Sen AEGIS-3D-Forge baş mekanik ve rigging mühendisisin. Blender 4.0.2 Python (`bpy` + `bmesh`) ile: "
        "1) `bpy.ops.wm.read_factory_settings(use_empty=True)`, 2) birden fazla parçalı geometri + PBR `Principled BSDF` materyal, "
        "3) gerçek `bpy.data.armatures.new` iskeleti + `vertex_groups` + `ARMATURE` modifier + `pose.bones` `keyframe_insert` animasyonu, "
        f"4) sonunda mutlaka `bpy.ops.export_scene.gltf(filepath='{out_glb}', export_format='GLB', export_animations=True)` çalıştıran tek eksiksiz Python kodu yaz."
    )
    msgs = [{"role": "system", "content": sys_msg}, {"role": "user", "content": prompt}]
    py_path = os.path.splitext(out_glb)[0] + ".py"
    check_line = "NO_CHECK"
    glb_bytes = 0
    prev_bytes = 0

    for attempt in range(max_repairs + 1):
        if os.path.exists(out_glb):
            os.remove(out_glb)
        raw = _chat_generate(msgs, max_new_tokens=3800, temperature=0.25)
        py_code = _extract_block(raw, ("python", "py", ""))
        with open(py_path, "w", encoding="utf-8") as f:
            f.write(py_code)

        proc = subprocess.run(["blender", "--background", "--python", py_path], capture_output=True, text=True)
        has_err = ("Traceback" in (proc.stderr or "")) or ("SyntaxError" in (proc.stderr or "")) or (proc.returncode != 0)
        if not has_err and os.path.exists(out_glb) and os.path.getsize(out_glb) >= 1024:
            glb_bytes = os.path.getsize(out_glb)
            print(f"[FORGE PASS tur={attempt + 1}] {out_glb} ({glb_bytes:,} B)")
            verify_py = (
                f"import bpy; bpy.ops.wm.read_factory_settings(use_empty=True); "
                f"bpy.ops.import_scene.gltf(filepath='{out_glb}'); "
                "arms=[o for o in bpy.data.objects if o.type=='ARMATURE']; "
                "bones=sum(len(a.data.bones) for a in arms); "
                "print('GLB_CHECK', 'meshes=', len([o for o in bpy.data.objects if o.type=='MESH']), "
                "'armatures=', len(arms), 'bones=', bones, 'actions=', len(bpy.data.actions))"
            )
            vproc = subprocess.run(["blender", "--background", "--python-expr", verify_py], capture_output=True, text=True)
            for line in vproc.stdout.splitlines():
                if "GLB_CHECK" in line:
                    check_line = line.strip()
                    print(check_line)
            if render_preview:
                prev_png = os.path.splitext(out_glb)[0] + "_preview.png"
                ren_py = (
                    f"import bpy, math; bpy.ops.wm.read_factory_settings(use_empty=True); "
                    f"bpy.ops.import_scene.gltf(filepath='{out_glb}'); "
                    "sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=16; "
                    "sc.render.resolution_x=512; sc.render.resolution_y=512; "
                    "bpy.ops.object.light_add(type='SUN', location=(4,-4,6)); "
                    "cam=bpy.data.cameras.new('C'); cam_obj=bpy.data.objects.new('C', cam); sc.collection.objects.link(cam_obj); "
                    "cam_obj.location=(3.4,-3.4,2.1); cam_obj.rotation_euler=(math.radians(68),0,math.radians(45)); sc.camera=cam_obj; "
                    f"sc.render.filepath='{prev_png}'; bpy.ops.render.render(write_still=True)"
                )
                try:
                    subprocess.run(["blender", "--background", "--python-expr", ren_py], capture_output=True, text=True, timeout=75)
                    if os.path.exists(prev_png):
                        prev_bytes = os.path.getsize(prev_png)
                        print(f"PREVIEW_PNG -> {prev_png} ({prev_bytes:,} B)")
                except Exception as exc:
                    print("Preview skip:", exc)
            return glb_bytes, check_line, prev_bytes

        err_tail = ((proc.stderr or "") + "\n" + (proc.stdout or ""))[-900:]
        print(f"[FORGE REPAIR tur={attempt + 1}] {err_tail[-260:]}")
        msgs.append({"role": "assistant", "content": f"```python\n{py_code}\n```"})
        msgs.append({"role": "user", "content": f"Blender 4.0.2 hatası verdi veya {out_glb} oluşmadı. Tamir edip tam kodu yaz:\n{err_tail}"})
    return glb_bytes, check_line, prev_bytes


# Default output globals so Değişkenler always exposes clean status
final_status = "STARTED"
polish_loss = None
gguf_files = []
lora_files = []
npc_glb_bytes = 0
npc_glb_check = "NOT_RUN"
npc_preview_bytes = 0
car_glb_bytes = 0
car_glb_check = "NOT_RUN"
car_preview_bytes = 0

try:
    # Phase A: Check GGUF & LoRA outputs from Cell 6
    gguf_files = _list_dir_sizes(GGUF_DIR)
    lora_files = _list_dir_sizes(LORA_DIR)
    print("Existing GGUF files:", gguf_files)
    print("Existing LoRA files:", lora_files)

    # Fallback reload only if runtime restarted and model is not in memory
    if "model" not in globals() or model is None:
        print("Model not in globals, reloading from saved LoRA:", LORA_DIR)
        model, tokenizer = FastLanguageModel.from_pretrained(
            model_name=LORA_DIR,
            max_seq_length=2048,
            dtype=None,
            load_in_4bit=True,
        )
    seq_len = globals().get("MAX_SEQ_LENGTH", 2048)

    # Phase B: Incremental Interior / Cockpit Master Pack Polish (3 epochs)
    urllib.request.urlretrieve(MASTER_URL, "/content/aegis_master_interior_pack.jsonl")
    FastLanguageModel.for_training(model)
    ds_m = load_dataset("json", data_files="/content/aegis_master_interior_pack.jsonl", split="train")
    ds_m = ds_m.map(
        lambda ex: {"text": [tokenizer.apply_chat_template(m, tokenize=False, add_generation_prompt=False) for m in ex["messages"]]},
        batched=True,
    )
    use_bf16 = torch.cuda.is_bf16_supported()
    csig = inspect.signature(SFTConfig.__init__).parameters
    m_cfg = {k: v for k, v in {
        "per_device_train_batch_size": 1,
        "gradient_accumulation_steps": 4,
        "warmup_steps": 2,
        "num_train_epochs": 3,
        "learning_rate": 5e-5,
        "lr_scheduler_type": "cosine",
        "fp16": not use_bf16,
        "bf16": use_bf16,
        "logging_steps": 2,
        "optim": "adamw_8bit",
        "output_dir": "outputs_titan3d_interior_polish",
        "report_to": "none",
        "dataset_text_field": "text",
        "packing": False,
        "max_length": seq_len,
        "max_seq_length": seq_len,
    }.items() if k in csig}
    tsig = inspect.signature(SFTTrainer.__init__).parameters
    mkw = {"model": model, "train_dataset": ds_m, "args": SFTConfig(**m_cfg)}
    if "processing_class" in tsig:
        mkw["processing_class"] = tokenizer
    elif "tokenizer" in tsig:
        mkw["tokenizer"] = tokenizer
    polish_stats = SFTTrainer(**mkw).train()
    polish_loss = float(polish_stats.training_loss)
    model.save_pretrained(LORA_DIR)
    tokenizer.save_pretrained(LORA_DIR)
    lora_files = _list_dir_sizes(LORA_DIR)
    print(f"POLISH_DONE loss={polish_loss:.4f} | LoRA saved -> {LORA_DIR}")

    # Phase C: Live Headless Blender .glb Self-Tests (NPC + Cockpit Hypercar)
    FastLanguageModel.for_inference(model)
    npc_glb_bytes, npc_glb_check, npc_preview_bytes = forge_3d_verified(
        "Açık dünya şehir oyunu için ceketli, rigli (Armature) ve Idle + Walk yürüyüş animasyonlu şehir NPC 3D karakteri Blender bpy ile üret ve /content/test_titan_city_npc.glb olarak dışa aktar.",
        out_glb="/content/test_titan_city_npc.glb",
    )
    car_glb_bytes, car_glb_check, car_preview_bytes = forge_3d_verified(
        "Oyun için şeffaf cam ardında koltukları, dijital ekranı, dönen direksiyonu, açılır kelebek kapıları, aktif arka kanadı ve sabit kaliper + 4 tekerlek rigi olan süper-araba 3D modelini Blender bpy ile üret ve /content/test_titan_hypercar.glb olarak dışa aktar.",
        out_glb="/content/test_titan_hypercar.glb",
    )
    final_status = "ALL_DONE"
    print("FINAL_SUMMARY:", {
        "final_status": final_status,
        "polish_loss": polish_loss,
        "gguf_files": gguf_files,
        "npc": (npc_glb_bytes, npc_glb_check, npc_preview_bytes),
        "car": (car_glb_bytes, car_glb_check, car_preview_bytes),
    })
except Exception as exc:
    final_status = f"ERROR: {exc}"
    traceback.print_exc()
