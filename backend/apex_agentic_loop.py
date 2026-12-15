# language: Python 3.14, file: backend/apex_agentic_loop.py, target: Windows 11
"""VECTOR-APEX Autonomous Chat ReAct Tool-Use Loop + Dual-Model Cross-Critique.

Allows chat requests to autonomously inspect workspace files, query SQLite FTS5
semantic memory, apply atomic surgical patches, run multi-language file audits,
and pass complex code through a 2nd-model Critic before delivering the final answer.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from apex_omni_agent import _call_super_brain, _strip_think_and_fence
from apex_semantic_memory import build_rag_context, index_workspace_code, remember_entry, semantic_search
from apex_workspace_agent import (
    apply_surgical_patches,
    audit_workspace_file,
    get_attached_workspace,
    inspect_workspace,
    read_workspace_file,
)


def _exec_tool(tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
    name = str(tool_name or "").strip().lower()
    if name == "search_memory":
        return semantic_search(str(args.get("query") or ""), limit=int(args.get("limit") or 6))
    if name == "list_files":
        st = get_attached_workspace()
        if not st.get("attached"):
            return {"ok": False, "error": "PC Workspace bagli degil."}
        idx = inspect_workspace(Path(st["workspace_root"]))
        return {"ok": True, "workspace_root": st["workspace_root"], "files": [f["path"] for f in idx.get("files", [])[:80]]}
    if name == "read_file":
        return read_workspace_file(
            str(args.get("path") or ""),
            int(args.get("start_line") or 1),
            int(args.get("end_line") or 160),
        )
    if name == "audit_file":
        return audit_workspace_file(str(args.get("path") or ""))
    if name == "patch_file":
        patches = args.get("patches")
        if not isinstance(patches, list):
            patches = [{
                "path": str(args.get("path") or ""),
                "target": str(args.get("target") or ""),
                "replacement": str(args.get("replacement") or ""),
            }]
        return apply_surgical_patches(patches, label=str(args.get("label") or "agentic_loop"))
    if name == "index_workspace":
        st = get_attached_workspace()
        if not st.get("attached"):
            return {"ok": False, "error": "PC Workspace bagli degil."}
        return index_workspace_code(st["workspace_root"])
    return {"ok": False, "error": f"Bilinmeyen arac: {name}"}


def dual_model_critique(goal: str, draft_answer: str) -> dict[str, Any]:
    """Second-pass Critic reviews draft code/architecture for bugs, missing imports & security leaks."""
    if not draft_answer or len(draft_answer) < 120:
        return {"ok": True, "critiqued": False, "final": draft_answer, "engine": "skipped_short"}

    sys_msg = (
        "Sen VECTOR-APEX Kıdemli Kod & Mimari Denetçisisin (Critic Pass).\n"
        "Aşağıdaki taslak cevabı bug, eksik import, kenar durum, güvenlik/sızıntı ve yarım TODO açısından denetle.\n"
        "Eğer taslak zaten eksiksiz ve hatasızsa doğrudan temiz nihai halini ver; hata varsa düzeltip nihai tam cevabı döndür.\n"
        "Gereksiz sohbet/vaaz yazma, net Türkçe + çalışır tam kod ver."
    )
    ok, raw, engine = _call_super_brain(
        [
            {"role": "system", "content": sys_msg},
            {"role": "user", "content": f"HEDEF:\n{goal}\n\nTASLAK CEVAP:\n{draft_answer[:12000]}"},
        ],
        model_id="vector-apex-max",
        temperature=0.15,
    )
    if ok and raw and len(raw.strip()) >= 80:
        return {"ok": True, "critiqued": True, "final": _strip_think_and_fence(raw) if raw.strip().startswith("```") and "```" not in draft_answer else raw.strip(), "engine": engine}
    return {"ok": True, "critiqued": False, "final": draft_answer, "engine": "fallback_draft"}


def _parse_tool_action(raw: str) -> dict[str, Any] | None:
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


def run_agentic_chat_loop(
    goal: str,
    max_steps: int = 4,
    dual_critique: bool = True,
    remember_outcome: bool = True,
) -> dict[str, Any]:
    """Execute a multi-step ReAct loop with FTS5 RAG context, workspace tools, and Dual Critique."""
    clean_goal = str(goal or "").strip()
    if not clean_goal:
        return {"ok": False, "error": "Hedef bos."}

    ws = get_attached_workspace()
    rag = build_rag_context(clean_goal, max_chars=2800)
    steps_log: list[dict[str, Any]] = []

    sys_prompt = (
        "Sen VECTOR-APEX Otonom Mühendislik Ajanısın (ReAct Tool-Use Modu).\n"
        "Kullanabileceğin araçlar:\n"
        '- {"tool":"search_memory","args":{"query":"..."}}\n'
        '- {"tool":"list_files","args":{}}\n'
        '- {"tool":"read_file","args":{"path":"...","start_line":1,"end_line":120}}\n'
        '- {"tool":"patch_file","args":{"path":"...","target":"...","replacement":"..."}}\n'
        '- {"tool":"audit_file","args":{"path":"..."}}\n'
        'İşin bitince YALNIZCA {"final_answer":"..."} JSON döndür.\n'
        "Gereksiz sohbet yapma; dosya kontrolü veya kod düzenleme gerekiyorsa önce araç kullan."
    )

    messages: list[dict[str, str]] = [
        {"role": "system", "content": sys_prompt},
        {
            "role": "user",
            "content": (
                f"HEDEF: {clean_goal}\n"
                f"BAĞLI PC WORKSPACE: {ws.get('workspace_root') if ws.get('attached') else 'Yok'}\n"
                + (f"İLGİLİ HAFIZA & KOD BAĞLAMI:\n{rag}\n" if rag else "")
            ),
        },
    ]

    final_text = ""
    last_engine = ""
    bounded_steps = max(1, min(6, int(max_steps or 4)))

    for step in range(1, bounded_steps + 1):
        ok, raw, engine = _call_super_brain(messages, model_id="vector-apex-code", temperature=0.2)
        last_engine = engine
        if not ok or not raw:
            steps_log.append({"step": step, "error": "Model yanit vermedi"})
            break

        action = _parse_tool_action(raw)
        if not action:
            final_text = raw.strip()
            steps_log.append({"step": step, "action": "direct_reply", "engine": engine})
            break

        if action.get("final_answer"):
            final_text = str(action["final_answer"]).strip()
            steps_log.append({"step": step, "action": "final_answer", "engine": engine})
            break

        t_name = str(action.get("tool") or "")
        t_args = action.get("args") if isinstance(action.get("args"), dict) else {}
        try:
            tool_out = _exec_tool(t_name, t_args)
        except Exception as exc:
            tool_out = {"ok": False, "error": str(exc)}

        obs_str = json.dumps(tool_out, ensure_ascii=False)[:4200]
        steps_log.append({"step": step, "tool": t_name, "args": t_args, "ok": bool(tool_out.get("ok", True))})
        messages.append({"role": "assistant", "content": raw[:2000]})
        messages.append({"role": "user", "content": f"ARAÇ ÇIKTISI ({t_name}):\n{obs_str}\nDevam et veya final_answer ver."})

    if not final_text:
        final_text = "Otonom ajan adımları tamamlandı; ek bilgi veya dosya bağlantısı gerekiyor."

    critique_meta: dict[str, Any] = {"critiqued": False}
    if dual_critique and ("```" in final_text or len(final_text) >= 260):
        c_res = dual_model_critique(clean_goal, final_text)
        final_text = c_res.get("final") or final_text
        critique_meta = {"critiqued": bool(c_res.get("critiqued")), "critic_engine": c_res.get("engine")}

    if remember_outcome and len(final_text) >= 40:
        try:
            remember_entry(f"Soru: {clean_goal[:240]} -> Özet: {final_text[:600]}", kind="agent_run", source="react_loop", title=clean_goal[:90])
        except Exception:
            pass

    return {
        "ok": True,
        "reply": final_text,
        "engine": last_engine,
        "steps": steps_log,
        "critique": critique_meta,
        "rag_used": bool(rag),
    }
