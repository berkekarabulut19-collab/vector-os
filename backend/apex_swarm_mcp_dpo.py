# language: Python 3.14, file: backend/apex_swarm_mcp_dpo.py, target: Windows 11
"""VECTOR-APEX Parallel Codex Swarm, Plug-and-Play MCP Client (stdio + HTTP JSON-RPC) & Auto-DPO Colab Packager."""
from __future__ import annotations

import concurrent.futures
import json
import os
import subprocess
import threading
import time
import urllib.request
import uuid
from pathlib import Path
from typing import Any

from apex_agentic_loop import _call_super_brain
from apex_semantic_memory import build_rag_context, build_repo_map, remember_entry
from apex_web_skills import match_skills_for_goal
from apex_workspace_agent import get_attached_workspace

BACKEND_DIR = Path(__file__).resolve().parent
RUNTIME_DIR = BACKEND_DIR / "runtime"
RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
MCP_CONFIG_PATH = RUNTIME_DIR / "mcp_servers.json"
DPO_EXPORT_DIR = RUNTIME_DIR / "dpo_export"
DPO_EXPORT_DIR.mkdir(parents=True, exist_ok=True)

_SWARM_LOCK = threading.Lock()
_SWARM_JOBS: dict[str, dict[str, Any]] = {}


# ── 1. PARALLEL CODEX SWARM (3 SPECIALIST WORKERS + SYNTHESIS) ───────────────
_SWARM_ROLES = [
    (
        "backend_architect",
        "Backend & Sistem Mimari",
        "Sen kıdemli Backend & Sistem Mühendisisin. API, veri modeli, performans, dosya yapısı ve eksiksiz backend implementasyon planını + kod bloklarını üret.",
    ),
    (
        "frontend_ui",
        "Frontend & UX Operatörü",
        "Sen kıdemli Frontend & UI Mühendisisin. React/Vite/CSS responsive bileşenleri, state akışı ve API entegrasyon kodunu eksiksiz üret.",
    ),
    (
        "qa_security",
        "QA, Test & Güvenlik Denetçisi",
        "Sen kıdemli QA ve Güvenlik Mühendisisin. Uçtan uca test senaryoları, edge-case'ler, LSP/build doğrulama komutları ve güvenlik kontrollerini üret.",
    ),
]


def _run_swarm_worker(role_id: str, title: str, sys_msg: str, goal: str, context_blob: str) -> dict[str, Any]:
    t0 = time.time()
    messages = [
        {"role": "system", "content": f"{sys_msg}\nSıfır placeholder, sıfır vaaz, doğrudan uygulanabilir teknik çıktı ver."},
        {"role": "user", "content": f"HEDEF: {goal}\n\nPROJE BAĞLAMI:\n{context_blob}"},
    ]
    ok, reply, engine = _call_super_brain(messages, model_id="vector-apex-code", temperature=0.22)
    return {
        "role_id": role_id,
        "title": title,
        "ok": bool(ok and reply),
        "engine": engine,
        "elapsed_sec": round(time.time() - t0, 2),
        "output": (reply or "Yanıt alınamadı.")[:6000],
    }


def _execute_swarm(job_id: str, goal: str, workspace_dir: str) -> None:
    try:
        ws = get_attached_workspace()
        root = Path(workspace_dir).resolve() if workspace_dir else (Path(ws["workspace_root"]).resolve() if ws.get("attached") else BACKEND_DIR.parent)
        rmap = build_repo_map(root, max_files=80, max_chars=2600) if root.exists() else {"map_text": ""}
        rag = build_rag_context(goal, max_chars=1600)
        skills = match_skills_for_goal(goal, max_skills=3)
        skill_txt = "\n".join(f"- [{s['id']}] {s['instructions']}" for s in skills)
        ctx = f"{rmap.get('map_text', '')}\n\nAKTİF SKILLER:\n{skill_txt}\n\nHAFIZA:\n{rag}"

        with _SWARM_LOCK:
            _SWARM_JOBS[job_id]["phase"] = "3 Paralel Ajan Çalışıyor"

        workers_out: list[dict[str, Any]] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            futs = [pool.submit(_run_swarm_worker, rid, title, smsg, goal, ctx) for rid, title, smsg in _SWARM_ROLES]
            for fut in concurrent.futures.as_completed(futs):
                res = fut.result()
                workers_out.append(res)
                with _SWARM_LOCK:
                    _SWARM_JOBS[job_id]["workers"] = list(workers_out)

        with _SWARM_LOCK:
            _SWARM_JOBS[job_id]["phase"] = "Lider Sentezi"

        merged_prompt = "\n\n".join(f"### {w['title']} ({w['engine']}, {w['elapsed_sec']}s)\n{w['output'][:2800]}" for w in workers_out)
        ok_s, synth, eng_s = _call_super_brain(
            [
                {"role": "system", "content": "Sen VECTOR-APEX Swarm Liderisin. 3 uzman ajanın çıktısını çelişkisiz, tek bir uygulanabilir teknik teslimatta birleştir."},
                {"role": "user", "content": f"HEDEF: {goal}\n\nUZMAN ÇIKTILARI:\n{merged_prompt}"},
            ],
            model_id="vector-apex-code",
            temperature=0.18,
        )
        final_text = synth if (ok_s and synth) else merged_prompt
        remember_entry(f"Swarm Görev: {goal[:200]} | Özet: {final_text[:500]}", kind="swarm_run", source="swarm", title=goal[:90])
        with _SWARM_LOCK:
            _SWARM_JOBS[job_id].update(
                {
                    "status": "done",
                    "phase": "Tamamlandı",
                    "synthesis": final_text,
                    "synthesis_engine": eng_s,
                    "workers": workers_out,
                }
            )
    except Exception as exc:
        with _SWARM_LOCK:
            _SWARM_JOBS[job_id].update({"status": "failed", "phase": "Hata", "error": str(exc)})


def start_swarm_job(goal: str, workspace_dir: str = "") -> dict[str, Any]:
    clean = str(goal or "").strip()
    if not clean:
        return {"ok": False, "error": "Swarm hedefi bos."}
    job_id = f"swm_{uuid.uuid4().hex[:10]}"
    rec = {
        "ok": True,
        "job_id": job_id,
        "goal": clean,
        "status": "running",
        "phase": "Başlatılıyor",
        "workers": [],
        "synthesis": "",
        "synthesis_engine": "",
    }
    with _SWARM_LOCK:
        _SWARM_JOBS[job_id] = rec
    threading.Thread(target=_execute_swarm, args=(job_id, clean, workspace_dir), daemon=True).start()
    return dict(rec)


def get_swarm_job(job_id: str) -> dict[str, Any] | None:
    with _SWARM_LOCK:
        j = _SWARM_JOBS.get(job_id)
        return dict(j) if j else None


# ── 2. PLUG-AND-PLAY MCP CLIENT (STDIO + HTTP JSON-RPC 2.0) ──────────────────
def load_mcp_config() -> dict[str, Any]:
    if not MCP_CONFIG_PATH.exists():
        return {"servers": {}}
    try:
        data = json.loads(MCP_CONFIG_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("servers"), dict):
            return data
    except Exception:
        pass
    return {"servers": {}}


def _save_mcp_config(cfg: dict[str, Any]) -> None:
    MCP_CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def register_mcp_server(name: str, transport: str, command_or_url: str, args: list[str] | None = None, env: dict[str, str] | None = None) -> dict[str, Any]:
    safe = "".join(c for c in str(name or "").strip() if c.isalnum() or c in "-_").lower()
    if not safe or not str(command_or_url or "").strip():
        return {"ok": False, "error": "Sunucu adi ve komut/URL gerekli."}
    t = "http" if str(transport or "").lower() in ("http", "sse", "url") else "stdio"
    cfg = load_mcp_config()
    cfg["servers"][safe] = {
        "name": safe,
        "transport": t,
        "target": str(command_or_url).strip(),
        "args": list(args or []),
        "env": dict(env or {}),
        "added_at": int(time.time()),
    }
    _save_mcp_config(cfg)
    return {"ok": True, "server": cfg["servers"][safe]}


def remove_mcp_server(name: str) -> dict[str, Any]:
    cfg = load_mcp_config()
    existed = cfg["servers"].pop(str(name or "").strip().lower(), None) is not None
    _save_mcp_config(cfg)
    return {"ok": existed, "removed": name}


def _mcp_http_rpc(url: str, method: str, params: dict[str, Any] | None = None, timeout: int = 15) -> dict[str, Any]:
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "Accept": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {"ok": True, "response": json.loads(resp.read(400_000).decode("utf-8", errors="replace"))}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _mcp_stdio_rpc(command: str, args: list[str], extra_env: dict[str, str], method: str, params: dict[str, Any] | None = None, timeout: int = 15) -> dict[str, Any]:
    env = os.environ.copy()
    env.update(extra_env or {})
    init_req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "vector-apex", "version": "2.6"}}})
    notif = json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"})
    call_req = json.dumps({"jsonrpc": "2.0", "id": 2, "method": method, "params": params or {}})
    stdin_blob = f"{init_req}\n{notif}\n{call_req}\n"
    try:
        proc = subprocess.run([command, *(args or [])], input=stdin_blob, capture_output=True, text=True, env=env, timeout=timeout)
        last_obj = None
        for line in (proc.stdout or "").splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                obj = json.loads(line)
                if obj.get("id") == 2:
                    last_obj = obj
                    break
                last_obj = obj
            except Exception:
                continue
        if last_obj is None:
            return {"ok": False, "error": (proc.stderr or proc.stdout or "MCP yanit vermedi")[:600]}
        return {"ok": "error" not in last_obj, "response": last_obj}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def mcp_list_tools(server_name: str) -> dict[str, Any]:
    cfg = load_mcp_config()
    srv = cfg["servers"].get(str(server_name or "").strip().lower())
    if not srv:
        return {"ok": False, "error": f"MCP sunucusu bulunamadi: {server_name}"}
    if srv["transport"] == "http":
        return _mcp_http_rpc(srv["target"], "tools/list", {})
    return _mcp_stdio_rpc(srv["target"], srv.get("args") or [], srv.get("env") or {}, "tools/list", {})


def mcp_call_tool(server_name: str, tool_name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = load_mcp_config()
    srv = cfg["servers"].get(str(server_name or "").strip().lower())
    if not srv:
        return {"ok": False, "error": f"MCP sunucusu bulunamadi: {server_name}"}
    params = {"name": tool_name, "arguments": arguments or {}}
    if srv["transport"] == "http":
        return _mcp_http_rpc(srv["target"], "tools/call", params)
    return _mcp_stdio_rpc(srv["target"], srv.get("args") or [], srv.get("env") or {}, "tools/call", params)


# ── 3. AUTO-DPO -> COLAB QLORA TRAINING PACKAGER ─────────────────────────────
def _find_dpo_sources() -> list[Path]:
    candidates = [
        RUNTIME_DIR / "auto_dpo_pairs.jsonl",
        BACKEND_DIR.parent / "runtime" / "auto_dpo_pairs.jsonl",
        BACKEND_DIR / "auto_dpo_pairs.jsonl",
    ]
    return [p for p in candidates if p.exists()]


def get_dpo_stats() -> dict[str, Any]:
    pairs = 0
    domains: dict[str, int] = {}
    sources = _find_dpo_sources()
    for p in sources:
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                if obj.get("prompt") and obj.get("chosen") and obj.get("rejected"):
                    pairs += 1
                    dom = str(obj.get("domain") or "general")
                    domains[dom] = domains.get(dom, 0) + 1
            except Exception:
                continue
    return {"ok": True, "total_pairs": pairs, "domains": domains, "sources": [str(s) for s in sources]}


def export_dpo_colab_bundle(base_model: str = "Qwen/Qwen3-Coder-30B-A3B-Instruct") -> dict[str, Any]:
    """Package all locally captured execution-verified Auto-DPO pairs + a ready Colab QLoRA/DPO trainer script."""
    rows: list[dict[str, str]] = []
    for p in _find_dpo_sources():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                if obj.get("prompt") and obj.get("chosen") and obj.get("rejected"):
                    rows.append(
                        {
                            "prompt": str(obj["prompt"]),
                            "chosen": str(obj["chosen"]),
                            "rejected": str(obj["rejected"]),
                        }
                    )
            except Exception:
                continue

    dataset_path = DPO_EXPORT_DIR / "vector_apex_dpo_dataset.jsonl"
    with dataset_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    trainer_script = DPO_EXPORT_DIR / "train_vector_apex_dpo.py"
    trainer_script.write_text(
        f'''# VECTOR-APEX Auto-DPO QLoRA Trainer (Colab / L4 / A100 / T4)
# Usage: pip install unsloth trl datasets accelerate bitsandbytes && python train_vector_apex_dpo.py
from datasets import load_dataset
from unsloth import FastLanguageModel
from trl import DPOTrainer, DPOConfig

BASE_MODEL = "{base_model}"
DATASET_FILE = "vector_apex_dpo_dataset.jsonl"

model, tokenizer = FastLanguageModel.from_pretrained(
    model_name=BASE_MODEL,
    max_seq_length=4096,
    load_in_4bit=True,
)
model = FastLanguageModel.get_peft_model(
    model, r=16, lora_alpha=16,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
)
ds = load_dataset("json", data_files=DATASET_FILE, split="train")
trainer = DPOTrainer(
    model=model,
    ref_model=None,
    tokenizer=tokenizer,
    train_dataset=ds,
    args=DPOConfig(
        output_dir="vector_apex_lora_out",
        per_device_train_batch_size=1,
        gradient_accumulation_steps=4,
        num_train_epochs=2,
        learning_rate=5e-5,
        beta=0.1,
        bf16=True,
        logging_steps=5,
        save_strategy="epoch",
    ),
)
trainer.train()
model.save_pretrained("vector_apex_lora_final")
tokenizer.save_pretrained("vector_apex_lora_final")
print("VECTOR_APEX_DPO_TRAIN_DONE")
''',
        encoding="utf-8",
    )
    return {
        "ok": True,
        "exported_pairs": len(rows),
        "dataset_path": str(dataset_path),
        "trainer_script": str(trainer_script),
        "base_model": base_model,
    }
