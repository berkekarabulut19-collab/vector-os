# language: Python 3.14, file: backend/apex_codex_operator.py, target: Windows 11
"""VECTOR-APEX CODEX OPERATOR — Autonomous PC Software Engineering Agent & CLI.

Works like Antigravity / Codex directly on any local Windows project directory:
  - Tools: repo_map, glob_files, grep_code, read_file, write_file, edit_file,
           run_command, audit_file, search_memory, final_answer
  - Automatic atomic snapshot before every write/edit + unified diff tracking
  - Context Compaction for long 8-10 turn sessions (Zero Context-Drift)
  - Execution-Verified Auto-DPO capture on compile/test FAIL -> PASS recovery
  - Dual-Model Critic pass for final quality verification
  - Usable via FastAPI (/api/codex/*), Desktop/Mobile HUD, or Windows CLI (apex.cmd)
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from apex_agentic_loop import dual_model_critique
from apex_callgraph_watch import build_multi_lang_call_graph, run_vision_computer_use
from apex_dev_ops import git_create_task_branch, git_diff_summary, git_status_summary, run_lsp_diagnostics, verify_live_ui_url
from apex_distill_forge import record_auto_dpo_pair
from apex_export_voice import export_project_bundle
from apex_media_3d_pipeline import generate_game_sfx, generate_hud_skin_pack, optimize_glb_asset
from apex_omni_agent import _call_super_brain, _strip_think_and_fence
from apex_semantic_memory import build_rag_context, build_repo_map, index_workspace_code, remember_entry, semantic_search
from apex_swarm_mcp_dpo import load_mcp_config, mcp_call_tool, mcp_list_tools
from apex_web_skills import (
    fetch_url,
    github_search,
    huggingface_search,
    install_skill_from_url,
    match_skills_for_goal,
    package_lookup,
    stackoverflow_search,
    web_search,
)
from apex_workspace_agent import (
    attach_workspace,
    audit_workspace_file,
    get_attached_workspace,
    read_workspace_file,
    rollback_snapshot,
)

_CODEX_LOCK = threading.Lock()
_CODEX_JOBS: dict[str, dict[str, Any]] = {}

_BLOCKED_CMD_PATTERNS = (
    r"\bformat\s+[a-z]:",
    r"\bdiskpart\b",
    r"\brm\s+-rf\s+/(?:\s|$)",
    r"remove-item\s+.*-recurse.*[a-z]:\\(?:windows|users|program files)",
    r"\bshutdown\s+/[sr]\b",
)


def _safe_resolve_in_root(root: Path, rel_path: str) -> Path:
    clean = str(rel_path or "").strip().lstrip("/\\")
    if not clean:
        raise ValueError("Bos dosya yolu.")
    target = (root / clean).resolve()
    if target != root and root not in target.parents:
        raise PermissionError(f"Proje disi yol engellendi: {rel_path}")
    return target


def _snapshot_file(root: Path, target: Path, snap_id: str) -> None:
    snap_dir = root / ".apex_snapshots" / snap_id
    snap_dir.mkdir(parents=True, exist_ok=True)
    rel = target.relative_to(root)
    dst = snap_dir / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and target.is_file():
        dst.write_bytes(target.read_bytes())


def _tool_glob(root: Path, pattern: str = "**/*") -> dict[str, Any]:
    skip = {"node_modules", ".git", "__pycache__", ".venv", "dist", ".apex_snapshots"}
    hits: list[str] = []
    for p in root.glob(pattern or "**/*"):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if any(part in skip for part in rel.parts):
            continue
        hits.append(str(rel).replace("\\", "/"))
        if len(hits) >= 120:
            break
    return {"ok": True, "pattern": pattern, "count": len(hits), "files": hits}


def _tool_grep(root: Path, query: str, glob_pat: str = "**/*") -> dict[str, Any]:
    if not query.strip():
        return {"ok": False, "error": "Bos arama sorgusu."}
    rx = re.compile(query, re.IGNORECASE)
    skip = {"node_modules", ".git", "__pycache__", ".venv", "dist", ".apex_snapshots"}
    matches: list[dict[str, Any]] = []
    for p in root.glob(glob_pat or "**/*"):
        if not p.is_file() or p.stat().st_size > 350_000:
            continue
        rel = p.relative_to(root)
        if any(part in skip for part in rel.parts):
            continue
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception:
            continue
        for idx, line in enumerate(lines, 1):
            if rx.search(line):
                matches.append({"file": str(rel).replace("\\", "/"), "line": idx, "text": line.strip()[:180]})
                if len(matches) >= 50:
                    return {"ok": True, "query": query, "matches": matches, "truncated": True}
    return {"ok": True, "query": query, "matches": matches, "truncated": False}


def _tool_write_file(root: Path, rel_path: str, content: str, snap_id: str) -> dict[str, Any]:
    target = _safe_resolve_in_root(root, rel_path)
    old_text = target.read_text(encoding="utf-8", errors="replace") if target.exists() else ""
    if target.exists():
        _snapshot_file(root, target, snap_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    rel_str = str(target.relative_to(root)).replace("\\", "/")
    diff = "".join(
        difflib.unified_diff(
            old_text.splitlines(keepends=True),
            content.splitlines(keepends=True),
            fromfile=f"a/{rel_str}",
            tofile=f"b/{rel_str}",
            n=2,
        )
    )
    return {
        "ok": True,
        "path": rel_str,
        "created": not bool(old_text),
        "bytes": len(content.encode("utf-8")),
        "lines": content.count("\n") + 1,
        "diff": diff[:3500],
    }


def _tool_edit_file(root: Path, rel_path: str, target_str: str, replacement_str: str, snap_id: str) -> dict[str, Any]:
    target = _safe_resolve_in_root(root, rel_path)
    if not target.exists():
        return {"ok": False, "error": f"Dosya yok: {rel_path}"}
    old_text = target.read_text(encoding="utf-8", errors="replace")
    if target_str not in old_text:
        return {"ok": False, "error": f"Target metni dosyada bulunamadi: {rel_path}"}
    _snapshot_file(root, target, snap_id)
    new_text = old_text.replace(target_str, replacement_str, 1)
    target.write_text(new_text, encoding="utf-8")
    rel_str = str(target.relative_to(root)).replace("\\", "/")
    diff = "".join(
        difflib.unified_diff(
            old_text.splitlines(keepends=True),
            new_text.splitlines(keepends=True),
            fromfile=f"a/{rel_str}",
            tofile=f"b/{rel_str}",
            n=2,
        )
    )
    return {"ok": True, "path": rel_str, "diff": diff[:3500], "old_text": old_text, "new_text": new_text}


def _tool_run_command(root: Path, command: str, timeout_sec: int = 40) -> dict[str, Any]:
    cmd = str(command or "").strip()
    if not cmd:
        return {"ok": False, "error": "Bos komut."}
    low = cmd.lower()
    for pat in _BLOCKED_CMD_PATTERNS:
        if re.search(pat, low):
            return {"ok": False, "error": "Yikici sistem komutu guvenlik kuraliyla engellendi."}
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=max(5, min(90, int(timeout_sec or 40))),
        )
        return {
            "ok": proc.returncode == 0,
            "exit_code": proc.returncode,
            "stdout": (proc.stdout or "")[-3500:],
            "stderr": (proc.stderr or "")[-2500:],
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "exit_code": -1, "stderr": f"Komut zaman asimina ugradi ({timeout_sec}s)"}
    except Exception as exc:
        return {"ok": False, "exit_code": -1, "stderr": str(exc)}


def _compact_history(messages: list[dict[str, str]], max_total_chars: int = 18000) -> list[dict[str, str]]:
    total = sum(len(m.get("content", "")) for m in messages)
    if total <= max_total_chars or len(messages) <= 6:
        return messages
    head = messages[:2]
    tail = messages[-4:]
    middle = messages[2:-4]
    summary_lines = []
    for m in middle:
        snippet = m.get("content", "").replace("\n", " ")[:180]
        summary_lines.append(f"- [{m.get('role')}] {snippet}")
    compacted_msg = {
        "role": "user",
        "content": "ONCEKI ADIM OZETI (Context Compaction):\n" + "\n".join(summary_lines[:16]),
    }
    return head + [compacted_msg] + tail


def _parse_codex_json(raw: str) -> dict[str, Any] | None:
    cleaned = _strip_think_and_fence(raw)
    m = re.search(r"\{.*\}", cleaned, re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
        if isinstance(obj, dict) and (obj.get("tool") or obj.get("final_answer")):
            return obj
    except Exception:
        pass
    return None


def _update_codex(job_id: str, **patch: Any) -> None:
    with _CODEX_LOCK:
        j = _CODEX_JOBS.get(job_id)
        if j:
            j.update(patch)


def _log_codex(job_id: str, line: str) -> None:
    with _CODEX_LOCK:
        j = _CODEX_JOBS.get(job_id)
        if j:
            j["logs"].append(f"[{time.strftime('%H:%M:%S')}] {line}")


def _run_codex_pipeline(
    job_id: str,
    goal: str,
    workspace_dir: str,
    max_turns: int,
    allow_commands: bool,
    dual_critique: bool,
) -> None:
    try:
        if workspace_dir:
            attach_workspace(workspace_dir)
        ws = get_attached_workspace()
        if not ws.get("attached") or not ws.get("workspace_root"):
            default_ws = (BACKEND_DIR / "runtime" / "codex_workspace").resolve()
            default_ws.mkdir(parents=True, exist_ok=True)
            attach_workspace(str(default_ws))
            ws = get_attached_workspace()

        root = Path(ws["workspace_root"]).resolve()
        snap_id = f"codex_{time.strftime('%Y%m%d_%H%M%S')}_{job_id[-6:]}"
        _update_codex(job_id, workspace_root=str(root), snapshot_id=snap_id, phase="Repo Map & FTS5 İndeksleme")
        _log_codex(job_id, f"Workspace: {root} | Snapshot: {snap_id}")

        repo_map = build_repo_map(root, max_files=120, max_chars=4200)
        index_workspace_code(root, max_files=250)
        rag = build_rag_context(goal, max_chars=2400)
        matched_skills = match_skills_for_goal(goal, max_skills=3)
        mcp_servers = list((load_mcp_config().get("servers") or {}).keys())
        skill_block = "\n".join(f"- [{s['id']}] {s['name']}: {s['instructions'][:320]}" for s in matched_skills)
        _log_codex(
            job_id,
            f"AST Repo Map hazır ({repo_map.get('file_count', 0)} dosya) | Aktif Skiller: {[s['id'] for s in matched_skills]}",
        )

        sys_prompt = (
            "Sen VECTOR-APEX CODEX — kıdemli, doğrudan icra odaklı otonom yazılım ve sistem mühendisisin.\n"
            "Gereksiz sohbet, ahlaki vaaz, placeholder veya `// TODO` ASLA yazma. Tam, derlenebilir, çalışan kod üret.\n"
            "Her turda YALNIZCA geçerli tek bir JSON nesnesi döndür:\n"
            '- {"tool":"glob_files","args":{"pattern":"**/*.py"}}\n'
            '- {"tool":"grep_code","args":{"query":"regex","glob":"**/*"}}\n'
            '- {"tool":"read_file","args":{"path":"rel/path","start_line":1,"end_line":140}}\n'
            '- {"tool":"write_file","args":{"path":"rel/path","content":"tam dosya icerigi"}}\n'
            '- {"tool":"edit_file","args":{"path":"rel/path","target":"eski blok","replacement":"yeni blok"}}\n'
            '- {"tool":"audit_file","args":{"path":"rel/path"}}\n'
            '- {"tool":"lsp_check","args":{"path":"rel/path veya bos"}}\n'
            '- {"tool":"git_status","args":{}} | {"tool":"git_branch","args":{"name":"task-adi"}} | {"tool":"git_diff","args":{}}\n'
            '- {"tool":"verify_ui","args":{"url":"http://127.0.0.1:8765"}}\n'
            '- {"tool":"call_graph","args":{}} | {"tool":"vision_use","args":{"url":"http://...","actions":[]}}\n'
            '- {"tool":"generate_sfx","args":{"kind":"laser|explosion|engine|rain|sword|synth_bgm|ui_click"}}\n'
            '- {"tool":"generate_hud_skin","args":{"theme":"cyber|fantasy|emerald"}}\n'
            '- {"tool":"optimize_glb","args":{"path":"rel/model.glb"}}\n'
            '- {"tool":"export_bundle","args":{"mode":"itch_zip|portable_win|cloudflare_pages|godot_detect"}}\n'
            '- {"tool":"search_memory","args":{"query":"..."}}\n'
            '- {"tool":"web_search","args":{"query":"...","max_results":6}}\n'
            '- {"tool":"fetch_url","args":{"url":"https://..."}}\n'
            '- {"tool":"github_search","args":{"query":"...","kind":"repositories"}}\n'
            '- {"tool":"huggingface_search","args":{"query":"..."}}\n'
            '- {"tool":"package_lookup","args":{"ecosystem":"pypi|npm","name":"paket"}}\n'
            '- {"tool":"stackoverflow_search","args":{"query":"..."}}\n'
            '- {"tool":"install_skill","args":{"name":"skill_adi","url":"https://raw..."}}\n'
            + (f'- MCP Sunuculari ({mcp_servers}): {{"tool":"mcp_list_tools","args":{{"server":"..."}}}} | {{"tool":"mcp_call_tool","args":{{"server":"...","tool":"...","arguments":{{}}}}}}\n' if mcp_servers else "")
            + ('- {"tool":"run_command","args":{"command":"python -m py_compile ..."}}\n' if allow_commands else "")
            + (f"\nAKTİF SKILL TALİMATLARI:\n{skill_block}\n" if skill_block else "")
            + 'Tüm kodları yazıp test/LSP ile doğrulayınca YALNIZCA {"final_answer":"özet ve değiştirilen dosyalar"} döndür.'
        )

        messages: list[dict[str, str]] = [
            {"role": "system", "content": sys_prompt},
            {
                "role": "user",
                "content": (
                    f"GÖREV: {goal}\n\n"
                    f"{repo_map.get('map_text', '')}\n\n"
                    + (f"SEMANTİK HAFIZA:\n{rag}\n" if rag else "")
                ),
            },
        ]

        changed_files: list[str] = []
        diffs: list[dict[str, str]] = []
        steps: list[dict[str, Any]] = []
        broken_code_for_dpo: dict[str, str] = {}
        final_answer = ""

        for turn in range(1, max(1, min(10, int(max_turns or 6))) + 1):
            with _CODEX_LOCK:
                if _CODEX_JOBS.get(job_id, {}).get("cancel_requested"):
                    _update_codex(job_id, status="cancelled", phase="İptal Edildi")
                    return

            _update_codex(job_id, turn=turn, phase=f"Tur {turn}/{max_turns} — Düşünüyor")
            messages = _compact_history(messages)
            ok, raw, engine = _call_super_brain(messages, model_id="vector-apex-code", temperature=0.18)
            if not ok or not raw:
                _log_codex(job_id, f"Tur {turn}: Model yanıt vermedi.")
                break

            action = _parse_codex_json(raw)
            if not action:
                final_answer = raw.strip()
                steps.append({"turn": turn, "action": "direct_reply", "engine": engine})
                break

            if action.get("final_answer"):
                final_answer = str(action["final_answer"]).strip()
                steps.append({"turn": turn, "action": "final_answer", "engine": engine})
                _log_codex(job_id, f"Tur {turn}: Nihai teslimat hazır ({engine}).")
                break

            t_name = str(action.get("tool") or "").strip().lower()
            t_args = action.get("args") if isinstance(action.get("args"), dict) else {}
            _update_codex(job_id, phase=f"Tur {turn}: {t_name}")
            _log_codex(job_id, f"Tur {turn} -> {t_name}({list(t_args.keys())})")

            try:
                if t_name == "repo_map":
                    out = build_repo_map(root)
                elif t_name == "glob_files":
                    out = _tool_glob(root, str(t_args.get("pattern") or "**/*"))
                elif t_name == "grep_code":
                    out = _tool_grep(root, str(t_args.get("query") or ""), str(t_args.get("glob") or "**/*"))
                elif t_name == "read_file":
                    out = read_workspace_file(str(t_args.get("path") or ""), int(t_args.get("start_line") or 1), int(t_args.get("end_line") or 160))
                elif t_name == "write_file":
                    out = _tool_write_file(root, str(t_args.get("path") or ""), str(t_args.get("content") or ""), snap_id)
                    if out.get("ok"):
                        if out["path"] not in changed_files:
                            changed_files.append(out["path"])
                        if out.get("diff"):
                            diffs.append({"path": out["path"], "diff": out["diff"]})
                elif t_name == "edit_file":
                    out = _tool_edit_file(root, str(t_args.get("path") or ""), str(t_args.get("target") or ""), str(t_args.get("replacement") or ""), snap_id)
                    if out.get("ok"):
                        if out["path"] not in changed_files:
                            changed_files.append(out["path"])
                        if out.get("diff"):
                            diffs.append({"path": out["path"], "diff": out["diff"]})
                        out = {k: v for k, v in out.items() if k not in ("old_text", "new_text")}
                elif t_name == "audit_file":
                    rel_p = str(t_args.get("path") or "")
                    out = audit_workspace_file(rel_p)
                    if not out.get("ok") and rel_p:
                        fp = _safe_resolve_in_root(root, rel_p)
                        if fp.exists():
                            broken_code_for_dpo[rel_p] = fp.read_text(encoding="utf-8", errors="replace")[:10000]
                    elif out.get("ok") and rel_p in broken_code_for_dpo:
                        fp = _safe_resolve_in_root(root, rel_p)
                        if fp.exists():
                            fixed_txt = fp.read_text(encoding="utf-8", errors="replace")[:10000]
                            record_auto_dpo_pair(goal, fixed_txt, broken_code_for_dpo.pop(rel_p), domain="apex_codex_execution")
                            _log_codex(job_id, f"Auto-DPO yakalandı: {rel_p} (FAIL -> PASS)")
                elif t_name == "run_command":
                    if not allow_commands:
                        out = {"ok": False, "error": "Komut calistirma kapali."}
                    else:
                        out = _tool_run_command(root, str(t_args.get("command") or ""))
                elif t_name == "search_memory":
                    out = semantic_search(str(t_args.get("query") or ""), limit=6)
                elif t_name == "lsp_check":
                    out = run_lsp_diagnostics(root, str(t_args.get("path") or ""))
                elif t_name == "git_status":
                    out = git_status_summary(root)
                elif t_name == "git_branch":
                    out = git_create_task_branch(root, str(t_args.get("name") or job_id))
                elif t_name == "git_diff":
                    out = git_diff_summary(root)
                elif t_name == "verify_ui":
                    out = verify_live_ui_url(str(t_args.get("url") or ""))
                elif t_name == "call_graph":
                    out = build_multi_lang_call_graph(root)
                elif t_name == "vision_use":
                    out = run_vision_computer_use(str(t_args.get("url") or ""), t_args.get("actions") if isinstance(t_args.get("actions"), list) else None)
                elif t_name == "generate_sfx":
                    out = generate_game_sfx(str(t_args.get("kind") or "laser"), float(t_args.get("duration_sec") or 0.8), str(root / "public" / "audio"))
                elif t_name == "generate_hud_skin":
                    out = generate_hud_skin_pack(str(t_args.get("theme") or "cyber"), str(root / "public" / "ui"))
                elif t_name == "optimize_glb":
                    out = optimize_glb_asset(_safe_resolve_in_root(root, str(t_args.get("path") or "")))
                elif t_name == "export_bundle":
                    out = export_project_bundle(str(t_args.get("mode") or "itch_zip"), str(root))
                elif t_name == "web_search":
                    out = web_search(str(t_args.get("query") or ""), int(t_args.get("max_results") or 6))
                elif t_name == "fetch_url":
                    out = fetch_url(str(t_args.get("url") or ""), int(t_args.get("max_chars") or 7000))
                elif t_name == "github_search":
                    out = github_search(str(t_args.get("query") or ""), str(t_args.get("kind") or "repositories"), int(t_args.get("limit") or 6))
                elif t_name == "huggingface_search":
                    out = huggingface_search(str(t_args.get("query") or ""), int(t_args.get("limit") or 6))
                elif t_name == "package_lookup":
                    out = package_lookup(str(t_args.get("ecosystem") or "pypi"), str(t_args.get("name") or ""))
                elif t_name == "stackoverflow_search":
                    out = stackoverflow_search(str(t_args.get("query") or ""), int(t_args.get("limit") or 5))
                elif t_name == "install_skill":
                    out = install_skill_from_url(str(t_args.get("name") or ""), str(t_args.get("url") or ""))
                elif t_name == "mcp_list_tools":
                    out = mcp_list_tools(str(t_args.get("server") or ""))
                elif t_name == "mcp_call_tool":
                    out = mcp_call_tool(
                        str(t_args.get("server") or ""),
                        str(t_args.get("tool") or ""),
                        t_args.get("arguments") if isinstance(t_args.get("arguments"), dict) else {},
                    )
                else:
                    out = {"ok": False, "error": f"Bilinmeyen arac: {t_name}"}
            except Exception as exc:
                out = {"ok": False, "error": str(exc)}

            steps.append({"turn": turn, "tool": t_name, "ok": bool(out.get("ok", True))})
            _update_codex(job_id, changed_files=list(changed_files), diffs=list(diffs), steps=list(steps))
            messages.append({"role": "assistant", "content": raw[:2400]})
            messages.append({"role": "user", "content": f"TOOL_RESULT ({t_name}):\n{json.dumps(out, ensure_ascii=False)[:4200]}"})

        if not final_answer:
            final_answer = f"Codex döngüsü tamamlandı. Değişen dosyalar: {', '.join(changed_files) or 'yok'}."

        if dual_critique and len(final_answer) >= 180 and "```" in final_answer:
            c_res = dual_model_critique(goal, final_answer)
            if c_res.get("final"):
                final_answer = c_res["final"]

        if changed_files:
            index_workspace_code(root, max_files=250)
        remember_entry(f"Codex Görev: {goal[:220]} | Dosyalar: {', '.join(changed_files)} | Özet: {final_answer[:500]}", kind="codex_run", source="codex", title=goal[:90])

        _update_codex(
            job_id,
            status="done",
            phase="Tamamlandı",
            reply=final_answer,
            changed_files=changed_files,
            diffs=diffs,
            steps=steps,
        )
    except Exception as exc:
        _log_codex(job_id, f"Hata: {exc}")
        _update_codex(job_id, status="failed", phase="Hata", error=str(exc))


def start_codex_job(
    goal: str,
    workspace_dir: str = "",
    max_turns: int = 6,
    allow_commands: bool = True,
    dual_critique: bool = False,
) -> dict[str, Any]:
    clean = str(goal or "").strip()
    if not clean:
        return {"ok": False, "error": "Gorev metni bos."}
    job_id = f"cdx_{uuid.uuid4().hex[:10]}"
    rec: dict[str, Any] = {
        "ok": True,
        "job_id": job_id,
        "goal": clean,
        "status": "running",
        "phase": "Başlatılıyor",
        "turn": 0,
        "max_turns": max(1, min(10, int(max_turns or 6))),
        "workspace_root": workspace_dir,
        "snapshot_id": "",
        "changed_files": [],
        "diffs": [],
        "steps": [],
        "reply": "",
        "logs": [f"[{time.strftime('%H:%M:%S')}] VECTOR-APEX Codex başlatıldı ({job_id})"],
        "cancel_requested": False,
    }
    with _CODEX_LOCK:
        _CODEX_JOBS[job_id] = rec
    threading.Thread(
        target=_run_codex_pipeline,
        args=(job_id, clean, workspace_dir, rec["max_turns"], allow_commands, dual_critique),
        daemon=True,
    ).start()
    return dict(rec)


def get_codex_job(job_id: str) -> dict[str, Any] | None:
    with _CODEX_LOCK:
        j = _CODEX_JOBS.get(job_id)
        if not j:
            return None
        return {**j, "logs": list(j.get("logs", [])), "diffs": list(j.get("diffs", [])), "steps": list(j.get("steps", []))}


def cancel_codex_job(job_id: str) -> bool:
    with _CODEX_LOCK:
        j = _CODEX_JOBS.get(job_id)
        if not j:
            return False
        j["cancel_requested"] = True
        return True


def main() -> int:
    parser = argparse.ArgumentParser(description="VECTOR-APEX CODEX — Autonomous PC Coding CLI")
    parser.add_argument("goal", nargs="+", help="Kodlama / sistem görevi")
    parser.add_argument("--cwd", default=os.getcwd(), help="Hedef proje klasörü")
    parser.add_argument("--turns", type=int, default=6, help="Maksimum ajan turu")
    parser.add_argument("--no-cmd", action="store_true", help="Komut çalıştırmayı kapat")
    args = parser.parse_args()

    goal_str = " ".join(args.goal).strip()
    job = start_codex_job(goal_str, workspace_dir=args.cwd, max_turns=args.turns, allow_commands=not args.no_cmd)
    seen = 0
    while True:
        st = get_codex_job(job["job_id"])
        logs = st.get("logs", [])
        for line in logs[seen:]:
            print(line, flush=True)
        seen = len(logs)
        if st.get("status") != "running":
            print("\n=== SONUÇ ===")
            print(st.get("reply") or st.get("error") or "")
            if st.get("changed_files"):
                print("DEĞİŞEN DOSYALAR:", ", ".join(st["changed_files"]))
            return 0 if st.get("status") == "done" else 1
        time.sleep(0.4)


if __name__ == "__main__":
    raise SystemExit(main())
