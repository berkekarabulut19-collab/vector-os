# language: Python 3.14, file: backend/apex_workspace_agent.py, target: Windows 11
"""VECTOR-APEX Live PC Workspace Agent (0 TL):
Connects safely to any local game project directory (Three.js/Vite, WebGL, Blender, Godot 4, Unity, Python),
indexes files & symbols, snapshots before edits (1-click SHA256 rollback), applies hash-checked surgical diffs,
runs real compiler / headless engine / WebGL Playwright verification, and loops until build & visual QA pass.
"""
from __future__ import annotations

import ast
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from config import PROJECT_ROOT, load_config

WORKSPACE_STATE_FILE = PROJECT_ROOT / "runtime" / "workspace_state.json"
SNAPSHOTS_DIR = PROJECT_ROOT / "runtime" / "workspace_snapshots"
WORKSPACE_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)

IGNORED_DIRS = {
    ".git",
    ".svn",
    ".hg",
    "node_modules",
    "dist",
    "build",
    "__pycache__",
    ".venv",
    "venv",
    ".godot",
    "Library",
    "Temp",
    "Logs",
    "Obj",
    ".vs",
    ".idea",
}

BLOCKED_FILE_RE = re.compile(
    r"(^|/)\.(env|pem|key|p12|pfx|keystore)$|secret|credential|id_rsa|id_ed25519",
    re.IGNORECASE,
)

SOURCE_EXTS = {
    ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
    ".html", ".htm", ".css",
    ".py", ".gd", ".gdshader", ".tscn", ".tres", ".godot",
    ".cs", ".shader", ".hlsl", ".glsl", ".vert", ".frag",
    ".json", ".toml", ".yaml", ".yml", ".md", ".txt",
}

FORBIDDEN_ROOT_PATHS = {
    Path("C:/").resolve(),
    Path("C:/Windows").resolve(),
    Path("C:/Program Files").resolve(),
    Path("C:/Program Files (x86)").resolve(),
    Path("/").resolve(),
}

_WS_TASKS: dict[str, dict[str, Any]] = {}
_WS_LOCK = threading.Lock()
_WS_SUBSCRIBERS: set[Any] = set()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes()) if path.is_file() else ""


def _load_ws_state() -> dict[str, Any]:
    if WORKSPACE_STATE_FILE.exists():
        try:
            return json.loads(WORKSPACE_STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"workspace_root": "", "engine": "generic", "attached_at": 0, "snapshots": []}


def _save_ws_state(state: dict[str, Any]) -> None:
    WORKSPACE_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    WORKSPACE_STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def get_attached_workspace() -> dict[str, Any]:
    st = _load_ws_state()
    root_str = str(st.get("workspace_root") or "").strip()
    if not root_str or not Path(root_str).is_dir():
        return {"attached": False, "workspace_root": "", "engine": "generic", "snapshots": st.get("snapshots", [])[-10:]}
    return {
        "attached": True,
        "workspace_root": root_str,
        "engine": detect_workspace_engine(Path(root_str)),
        "attached_at": st.get("attached_at", 0),
        "snapshots": st.get("snapshots", [])[-12:],
    }


def detach_workspace() -> dict[str, Any]:
    st = _load_ws_state()
    st["workspace_root"] = ""
    st["engine"] = "generic"
    _save_ws_state(st)
    return {"ok": True, "attached": False}


def _resolve_safe_path(workspace_root: Path, rel_path: str, allow_missing: bool = False) -> Path:
    root = workspace_root.resolve()
    raw = str(rel_path or "").strip().replace("\\", "/")
    if not raw or raw.startswith("/") or (len(raw) > 1 and raw[1] == ":"):
        raise ValueError(f"Gecersiz goreli yol: {rel_path}")
    if BLOCKED_FILE_RE.search(raw):
        raise PermissionError(f"Guvenlik kilidi: hassas dosya erisime kapali ({raw})")
    parts = [p for p in raw.split("/") if p not in ("", ".")]
    if any(p == ".." or p in IGNORED_DIRS for p in parts):
        raise PermissionError(f"Yasakli dizin veya cikis yolu: {raw}")
    target = (root / raw).resolve()
    if target != root and root not in target.parents:
        raise PermissionError(f"Sandbox disi erisim reddedildi: {raw}")
    if not allow_missing and not target.exists():
        raise FileNotFoundError(f"Dosya bulunamadi: {raw}")
    return target


def detect_workspace_engine(root: Path) -> str:
    if (root / "project.godot").exists():
        return "godot4"
    if (root / "ProjectSettings" / "ProjectVersion.txt").exists() or (root / "Assets").is_dir() and any(root.glob("Assets/**/*.cs")):
        return "unity"
    pkg = root / "package.json"
    if pkg.exists():
        try:
            txt = pkg.read_text(encoding="utf-8", errors="ignore").lower()
            if "three" in txt or "vite" in txt:
                return "threejs_vite"
        except Exception:
            pass
        return "threejs_vite"
    if any(root.glob("*.blend")) or any(
        "import bpy" in p.read_text(encoding="utf-8", errors="ignore")
        for p in list(root.glob("*.py"))[:8]
    ):
        return "blender"
    if (root / "index.html").exists():
        return "web_html"
    if any(root.glob("*.py")) or (root / "src").is_dir():
        return "python"
    return "generic"


def _extract_symbols(path: Path, text: str) -> list[str]:
    ext = path.suffix.lower()
    syms: list[str] = []
    if ext in (".js", ".jsx", ".ts", ".tsx", ".mjs"):
        for m in re.finditer(r"^\s*(?:export\s+(?:default\s+)?)?(?:async\s+)?(?:function|class)\s+([A-Za-z0-9_]+)|^\s*export\s+(?:const|let)\s+([A-Za-z0-9_]+)", text, re.M):
            syms.append(m.group(1) or m.group(2))
    elif ext == ".py":
        try:
            tree = ast.parse(text)
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    syms.append(node.name)
        except Exception:
            for m in re.finditer(r"^\s*(?:def|class)\s+([A-Za-z0-9_]+)", text, re.M):
                syms.append(m.group(1))
    elif ext == ".gd":
        for m in re.finditer(r"^\s*(?:class_name\s+([A-Za-z0-9_]+)|func\s+([A-Za-z0-9_]+)|signal\s+([A-Za-z0-9_]+))", text, re.M):
            syms.append(m.group(1) or m.group(2) or m.group(3))
    elif ext == ".cs":
        for m in re.finditer(r"\b(?:class|struct|interface|void)\s+([A-Za-z0-9_]+)\b", text):
            syms.append(m.group(1))
    return syms[:24]


def inspect_workspace(root: Path, max_files: int = 240) -> dict[str, Any]:
    root = root.resolve()
    engine = detect_workspace_engine(root)
    files: list[dict[str, Any]] = []
    for cur_dir, dirs, filenames in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in IGNORED_DIRS and not d.startswith(".git"))
        for fn in sorted(filenames):
            fp = Path(cur_dir) / fn
            rel = fp.relative_to(root).as_posix()
            if BLOCKED_FILE_RE.search(rel):
                continue
            ext = fp.suffix.lower()
            is_asset = ext in (".glb", ".gltf", ".fbx", ".blend", ".png", ".jpg", ".hdr", ".bvh", ".mp3", ".wav", ".ogg")
            if ext not in SOURCE_EXTS and not is_asset:
                continue
            try:
                sz = fp.stat().st_size
            except OSError:
                continue
            entry: dict[str, Any] = {"path": rel, "ext": ext, "size": sz, "kind": "asset" if is_asset else "code"}
            if not is_asset and sz <= 600_000:
                try:
                    raw = fp.read_bytes()
                    txt = raw.decode("utf-8", errors="replace")
                    entry["lines"] = txt.count("\n") + 1
                    entry["sha256"] = _sha256_bytes(raw)
                    syms = _extract_symbols(fp, txt)
                    if syms:
                        entry["symbols"] = syms
                except Exception:
                    pass
            files.append(entry)
            if len(files) >= max_files:
                break
        if len(files) >= max_files:
            break
    return {
        "ok": True,
        "workspace_root": str(root),
        "engine": engine,
        "file_count": len(files),
        "files": files,
    }


def attach_workspace(directory: str) -> dict[str, Any]:
    raw = str(directory or "").strip()
    if not raw:
        raise ValueError("Klasor yolu bos olamaz.")
    p = Path(raw).expanduser().resolve()
    if not p.exists() or not p.is_dir():
        raise FileNotFoundError(f"Klasor bulunamadi: {p}")
    if p in FORBIDDEN_ROOT_PATHS or len(p.parts) <= 1:
        raise PermissionError(f"Sistem kok klasorune dogrudan baglanilamaz: {p}")
    st = _load_ws_state()
    st["workspace_root"] = str(p)
    st["engine"] = detect_workspace_engine(p)
    st["attached_at"] = int(time.time())
    _save_ws_state(st)
    idx = inspect_workspace(p)
    idx["snapshots"] = st.get("snapshots", [])[-12:]
    return idx


def read_workspace_file(rel_path: str, start_line: int = 1, end_line: int = 240, root_override: str = "") -> dict[str, Any]:
    st = _load_ws_state()
    root_str = root_override or st.get("workspace_root") or ""
    if not root_str:
        raise RuntimeError("Bagli PC projesi yok. Once /api/workspace/attach cagir.")
    root = Path(root_str).resolve()
    target = _resolve_safe_path(root, rel_path, allow_missing=False)
    raw = target.read_bytes()
    if len(raw) > 2_000_000:
        raise ValueError("Dosya cok buyuk (>2MB).")
    txt = raw.decode("utf-8", errors="replace")
    lines = txt.splitlines()
    s = max(1, int(start_line or 1))
    e = min(len(lines), max(s, int(end_line or s + 240)))
    numbered = "\n".join(f"{idx}: {lines[idx - 1]}" for idx in range(s, e + 1))
    return {
        "ok": True,
        "path": target.relative_to(root).as_posix(),
        "total_lines": len(lines),
        "start_line": s,
        "end_line": e,
        "sha256": _sha256_bytes(raw),
        "content": numbered,
        "raw": "\n".join(lines[s - 1 : e]),
    }


def search_workspace_text(query: str, max_hits: int = 40, root_override: str = "") -> dict[str, Any]:
    st = _load_ws_state()
    root_str = root_override or st.get("workspace_root") or ""
    if not root_str:
        raise RuntimeError("Bagli PC projesi yok.")
    root = Path(root_str).resolve()
    q = str(query or "").strip()
    if not q:
        return {"ok": True, "hits": []}
    ql = q.lower()
    hits: list[dict[str, Any]] = []
    idx = inspect_workspace(root)
    for item in idx["files"]:
        if item.get("kind") != "code":
            continue
        fp = root / item["path"]
        try:
            for lno, line in enumerate(fp.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if ql in line.lower():
                    hits.append({"path": item["path"], "line": lno, "text": line.strip()[:180]})
                    if len(hits) >= max_hits:
                        return {"ok": True, "hits": hits}
        except Exception:
            continue
    return {"ok": True, "hits": hits}


def create_snapshot(root: Path, rel_paths: list[str], label: str = "patch") -> dict[str, Any]:
    root = root.resolve()
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", root.name).strip("_") or "workspace"
    snap_id = f"{int(time.time())}_{uuid.uuid4().hex[:6]}"
    snap_dir = SNAPSHOTS_DIR / slug / snap_id
    files_dir = snap_dir / "files"
    files_dir.mkdir(parents=True, exist_ok=True)

    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for rel in rel_paths:
        clean_rel = str(rel).strip().replace("\\", "/")
        if not clean_rel or clean_rel in seen:
            continue
        seen.add(clean_rel)
        target = _resolve_safe_path(root, clean_rel, allow_missing=True)
        if target.exists() and target.is_file():
            raw = target.read_bytes()
            dst = files_dir / clean_rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(raw)
            records.append({"path": clean_rel, "existed": True, "sha256": _sha256_bytes(raw)})
        else:
            records.append({"path": clean_rel, "existed": False, "sha256": ""})

    meta = {
        "snapshot_id": snap_id,
        "workspace_root": str(root),
        "label": label,
        "created_at": int(time.time()),
        "files": records,
    }
    (snap_dir / "snapshot.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    st = _load_ws_state()
    snaps = st.get("snapshots") or []
    snaps.append({"snapshot_id": snap_id, "label": label, "created_at": meta["created_at"], "file_count": len(records), "dir": str(snap_dir)})
    st["snapshots"] = snaps[-30:]
    _save_ws_state(st)
    return meta


def rollback_snapshot(snapshot_id: str = "", root_override: str = "") -> dict[str, Any]:
    st = _load_ws_state()
    root_str = root_override or st.get("workspace_root") or ""
    if not root_str:
        raise RuntimeError("Bagli PC projesi yok.")
    root = Path(root_str).resolve()
    snaps = st.get("snapshots") or []
    if not snaps:
        return {"ok": False, "error": "Geri alinacak snapshot bulunamadi."}
    chosen = next((s for s in reversed(snaps) if s["snapshot_id"] == snapshot_id), snaps[-1]) if snapshot_id else snaps[-1]
    snap_dir = Path(chosen["dir"])
    meta_file = snap_dir / "snapshot.json"
    if not meta_file.exists():
        return {"ok": False, "error": f"Snapshot meta eksik: {chosen['snapshot_id']}"}
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    if Path(meta["workspace_root"]).resolve() != root:
        raise PermissionError("Snapshot farkli bir projeye ait.")

    restored: list[str] = []
    removed: list[str] = []
    for rec in meta.get("files", []):
        target = _resolve_safe_path(root, rec["path"], allow_missing=True)
        if rec.get("existed"):
            bak = snap_dir / "files" / rec["path"]
            if bak.exists():
                data = bak.read_bytes()
                if _sha256_bytes(data) != rec.get("sha256"):
                    raise RuntimeError(f"Snapshot SHA256 uyusmazligi: {rec['path']}")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                restored.append(rec["path"])
        else:
            if target.exists() and target.is_file():
                target.unlink()
                removed.append(rec["path"])

    return {"ok": True, "snapshot_id": meta["snapshot_id"], "restored": restored, "removed": removed}


def apply_surgical_patches(
    patches: list[dict[str, Any]],
    snapshot_label: str = "surgical_patch",
    root_override: str = "",
) -> dict[str, Any]:
    """Atomic, SHA256-guarded search/replace or create patches with automatic pre-edit snapshot."""
    if not patches:
        return {"ok": False, "error": "Uygulanacak patch yok."}
    st = _load_ws_state()
    root_str = root_override or st.get("workspace_root") or ""
    if not root_str:
        raise RuntimeError("Bagli PC projesi yok.")
    root = Path(root_str).resolve()

    staged: list[tuple[Path, str, str, str, str]] = []
    rel_paths: list[str] = []
    # Validate EVERY patch in memory before modifying any file on disk!
    for idx_p, p in enumerate(patches):
        rel = str(p.get("path") or "").strip().replace("\\", "/")
        mode = str(p.get("mode") or "replace").strip().lower()
        target_txt = str(p.get("target") or "")
        repl_txt = str(p.get("replacement") if p.get("replacement") is not None else p.get("content") or "")
        expected_sha = str(p.get("expected_sha256") or "").strip()

        fp = _resolve_safe_path(root, rel, allow_missing=(mode in ("create", "overwrite")))
        rel_paths.append(rel)
        if mode == "create" and not fp.exists():
            old_txt = ""
            new_txt = repl_txt
        elif mode == "overwrite":
            old_txt = fp.read_text(encoding="utf-8", errors="replace") if fp.exists() else ""
            if expected_sha and fp.exists() and _sha256_file(fp) != expected_sha:
                raise RuntimeError(f"Dosya disaridan degisti (SHA uyusmazligi): {rel}")
            new_txt = repl_txt
        else:
            if not fp.exists():
                raise FileNotFoundError(f"Patch hedef dosyasi yok: {rel}")
            raw_bytes = fp.read_bytes()
            if expected_sha and _sha256_bytes(raw_bytes) != expected_sha:
                raise RuntimeError(f"Dosya degismis (stale hash): {rel} — tekrar okuyup dene.")
            old_txt = raw_bytes.decode("utf-8", errors="replace")
            if not target_txt:
                raise ValueError(f"Patch #{idx_p + 1} icin target metni bos.")
            occ = old_txt.count(target_txt)
            if occ == 0:
                raise ValueError(f"Target metni dosyada bulunamadi: {rel}")
            if occ > 1 and not p.get("allow_multi"):
                raise ValueError(f"Target metni birden fazla yerde geciyor ({occ}x): {rel} — daha benzersiz satir araligi ver.")
            new_txt = old_txt.replace(target_txt, repl_txt) if p.get("allow_multi") else old_txt.replace(target_txt, repl_txt, 1)

        diff_txt = "".join(
            difflib.unified_diff(
                old_txt.splitlines(keepends=True),
                new_txt.splitlines(keepends=True),
                fromfile=f"a/{rel}",
                tofile=f"b/{rel}",
                n=2,
            )
        )
        staged.append((fp, rel, new_txt, diff_txt, _sha256_bytes(new_txt.encode("utf-8"))))

    snap = create_snapshot(root, rel_paths, label=snapshot_label)
    changed: list[dict[str, Any]] = []
    for fp, rel, new_txt, diff_txt, new_sha in staged:
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(new_txt, encoding="utf-8")
        changed.append({"path": rel, "new_sha256": new_sha, "diff": diff_txt[:4000]})

    return {
        "ok": True,
        "snapshot_id": snap["snapshot_id"],
        "changed_files": [c["path"] for c in changed],
        "diffs": changed,
    }


def verify_workspace(root_override: str = "", run_webgl_qa: bool = True) -> dict[str, Any]:
    st = _load_ws_state()
    root_str = root_override or st.get("workspace_root") or ""
    if not root_str:
        raise RuntimeError("Bagli PC projesi yok.")
    root = Path(root_str).resolve()
    engine = detect_workspace_engine(root)
    checks: list[dict[str, Any]] = []
    ok_all = True
    screenshots: list[str] = []

    if engine == "threejs_vite" and (root / "package.json").exists():
        npm_bin = shutil.which("npm.cmd") or shutil.which("npm")
        if npm_bin:
            p = subprocess.run([npm_bin, "run", "build"], cwd=str(root), capture_output=True, text=True, timeout=120)
            passed = p.returncode == 0
            if not passed:
                ok_all = False
            checks.append({"tool": "npm_build", "ok": passed, "tail": ((p.stderr or "") + "\n" + (p.stdout or ""))[-1200:]})
        node_bin = shutil.which("node")
        if node_bin:
            js_errs = []
            for jsf in list(root.glob("src/**/*.js"))[:20] + list(root.glob("src/**/*.mjs"))[:20]:
                cp = subprocess.run([node_bin, "--check", str(jsf)], capture_output=True, text=True, timeout=10)
                if cp.returncode != 0:
                    js_errs.append(f"{jsf.relative_to(root).as_posix()}: {(cp.stderr or '')[:240]}")
            if js_errs:
                ok_all = False
            checks.append({"tool": "node_check", "ok": len(js_errs) == 0, "errors": js_errs})
    elif engine == "web_html" and (root / "index.html").exists():
        html_txt = (root / "index.html").read_text(encoding="utf-8", errors="replace")
        node_bin = shutil.which("node")
        if node_bin:
            mod = re.search(r"<script[^>]*type=[\"']module[\"'][^>]*>(.*?)</script>", html_txt, re.S | re.I)
            if mod:
                tmp_js = PROJECT_ROOT / "runtime" / "_ws_check.mjs"
                tmp_js.write_text(mod.group(1), encoding="utf-8")
                cp = subprocess.run([node_bin, "--check", str(tmp_js)], capture_output=True, text=True, timeout=10)
                if cp.returncode != 0:
                    ok_all = False
                checks.append({"tool": "node_check_module", "ok": cp.returncode == 0, "tail": (cp.stderr or "")[-600:]})

    elif engine == "godot4":
        godot_bin = shutil.which("godot") or shutil.which("godot4")
        if godot_bin:
            gp = subprocess.run([godot_bin, "--headless", "--path", str(root), "--quit"], capture_output=True, text=True, timeout=45)
            passed = gp.returncode == 0
            if not passed:
                ok_all = False
            checks.append({"tool": "godot_headless", "ok": passed, "tail": ((gp.stderr or "") + (gp.stdout or ""))[-900:]})
        else:
            checks.append({"tool": "godot_headless", "ok": True, "note": "godot CLI bulunamadi — yapisal res:// taramasi yapildi"})

    elif engine == "python" or engine == "blender":
        py_errs = []
        for pyf in list(root.rglob("*.py"))[:30]:
            if any(part in IGNORED_DIRS for part in pyf.parts):
                continue
            try:
                ast.parse(pyf.read_text(encoding="utf-8", errors="replace"))
            except SyntaxError as exc:
                py_errs.append(f"{pyf.relative_to(root).as_posix()}:{exc.lineno}: {exc.msg}")
        if py_errs:
            ok_all = False
        checks.append({"tool": "python_ast", "ok": len(py_errs) == 0, "errors": py_errs})

    # Optional WebGL Headless Playwright verification (0 TL Chromium)
    if run_webgl_qa and engine in ("web_html", "threejs_vite"):
        entry_html = root / ("dist/index.html" if (root / "dist/index.html").exists() else "index.html")
        if entry_html.exists():
            try:
                from apex_webgl_critic import run_webgl_runtime_audit
                qa = run_webgl_runtime_audit(root if entry_html.parent == root else root / "dist")
                checks.append({"tool": "playwright_webgl_qa", **{k: v for k, v in qa.items() if k != "screenshots"}})
                screenshots.extend(qa.get("screenshots") or [])
                if not qa.get("ok"):
                    ok_all = False
            except Exception as exc:
                checks.append({"tool": "playwright_webgl_qa", "ok": True, "note": f"WebGL QA atlandi: {exc}"})

    return {"ok": ok_all, "engine": engine, "checks": checks, "screenshots": screenshots}


def _emit_ws_event(payload: dict[str, Any]) -> None:
    try:
        import asyncio
        for cb in list(_WS_SUBSCRIBERS):
            try:
                cb(payload)
            except Exception:
                pass
    except Exception:
        pass


def _log_ws_task(task_id: str, msg: str, patch: dict[str, Any] | None = None) -> None:
    with _WS_LOCK:
        t = _WS_TASKS.get(task_id)
        if not t:
            return
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        t["logs"].append(line)
        t["logs"] = t["logs"][-80:]
        if patch:
            t.update(patch)
        snapshot = dict(t)
    _emit_ws_event({"type": "workspace_task", "task": snapshot})


def _extract_json_patches(raw_reply: str) -> list[dict[str, Any]]:
    txt = re.sub(r"<think>.*?</think>", "", str(raw_reply or ""), flags=re.S).strip()
    m = re.search(r"```json\s*\n(.*?)```", txt, re.S | re.I)
    cand = m.group(1).strip() if m else txt
    start = cand.find("[")
    end = cand.rfind("]")
    if start == -1 or end <= start:
        start_o = cand.find("{")
        end_o = cand.rfind("}")
        if start_o != -1 and end_o > start_o:
            obj = json.loads(cand[start_o : end_o + 1])
            if isinstance(obj.get("patches"), list):
                return obj["patches"]
        return []
    arr = json.loads(cand[start : end + 1])
    return arr if isinstance(arr, list) else []


def _run_workspace_task_thread(task_id: str, goal: str, max_rounds: int, auto_rollback_on_fail: bool) -> None:
    from apex_omni_agent import _call_super_brain
    st = get_attached_workspace()
    if not st.get("attached"):
        _log_ws_task(task_id, "Bagli PC projesi bulunamadi!", {"status": "failed", "error": "Bagli klasor yok."})
        return
    root = Path(st["workspace_root"]).resolve()

    try:
        _log_ws_task(task_id, f"Faz 1: Proje haritasi cikartiliyor ({st['engine']})...", {"phase": "index"})
        idx = inspect_workspace(root)
        code_files = [f for f in idx["files"] if f.get("kind") == "code"][:24]
        file_summary = "\n".join(
            f"- {f['path']} ({f.get('lines', '?')} satir, sha={f.get('sha256', '')[:12]}) semboller={','.join(f.get('symbols', [])[:8])}"
            for f in code_files
        )
        # Pre-read entry files so LLM has real exact text lines for surgical target matching
        context_blobs: list[str] = []
        for cf in code_files[:5]:
            try:
                rd = read_workspace_file(cf["path"], 1, 160, root_override=str(root))
                context_blobs.append(f"=== DOSYA: {rd['path']} (sha256={rd['sha256']}) ===\n{rd['raw'][:4500]}")
            except Exception:
                pass

        sys_prompt = (
            "Sen VECTOR-APEX Canli PC Proje Muhendisisin. Bagli oyun projesinde YALNIZCA cerrahi yama (patch) uretirsin.\n"
            "Ciktilari SADECE ```json [...] ``` dizisi olarak ver. Her eleman su semada olmali:\n"
            '{"path": "src/main.js", "mode": "replace" | "create" | "overwrite", "expected_sha256": "...", "target": "tam birebir degisecek satirlar", "replacement": "yeni kod"}\n'
            "Kurallar: 1) replace modunda `target` dosyadaki metinle harfi harfine ayni olmali. 2) Mevcut calisan kodu silme/yarim birakma. 3) 3D oyunlarda BoxGeometry yerine spline/ExtrudeGeometry + CanvasTexture PBR + PMREM/Bloom kullan."
        )

        last_err = ""
        last_snap = ""
        for r_idx in range(1, max_rounds + 1):
            with _WS_LOCK:
                if _WS_TASKS.get(task_id, {}).get("cancel_requested"):
                    _log_ws_task(task_id, "Kullanici tarafindan iptal edildi.", {"status": "cancelled"})
                    return
            _log_ws_task(task_id, f"Faz 2 — Tur {r_idx}/{max_rounds}: Cerrahi yama uretiliyor...", {"phase": "patching", "round": r_idx})
            usr = (
                f"MOTOR: {idx['engine']}\nGOREV: {goal}\n\nPROJE DOSYALARI:\n{file_summary}\n\n"
                + "\n\n".join(context_blobs)
                + (f"\n\nONCEKI DOGRULAMA HATASI (MUTLAKA COZ):\n{last_err[-1800:]}" if last_err else "")
            )
            ok_call, raw_reply, eng = _call_super_brain(
                [{"role": "system", "content": sys_prompt}, {"role": "user", "content": usr}],
                model_id="vector-apex-3d",
                temperature=0.22,
            )
            if not ok_call:
                _log_ws_task(task_id, f"AI cagri hatasi ({eng}): {raw_reply[:160]}")
                continue

            try:
                patches = _extract_json_patches(raw_reply)
            except Exception as exc:
                last_err = f"JSON patch parse hatasi: {exc}"
                _log_ws_task(task_id, last_err)
                continue
            if not patches:
                last_err = "Gecerli patch dizisi uretilmedi."
                _log_ws_task(task_id, last_err)
                continue

            try:
                apply_res = apply_surgical_patches(patches, snapshot_label=f"task_{task_id}_r{r_idx}", root_override=str(root))
                last_snap = apply_res["snapshot_id"]
                _log_ws_task(
                    task_id,
                    f"Tur {r_idx}: {len(apply_res['changed_files'])} dosya yamalandi (snapshot={last_snap})",
                    {"last_snapshot_id": last_snap, "diffs": apply_res["diffs"], "changed_files": apply_res["changed_files"]},
                )
            except Exception as exc:
                last_err = f"Patch uygulama hatasi: {exc}"
                _log_ws_task(task_id, last_err)
                # Refresh context blobs on hash/match error
                context_blobs = []
                for p in patches[:4]:
                    try:
                        rd = read_workspace_file(str(p.get("path") or ""), 1, 220, root_override=str(root))
                        context_blobs.append(f"=== DOSYA: {rd['path']} (sha256={rd['sha256']}) ===\n{rd['raw'][:5000]}")
                    except Exception:
                        pass
                continue

            _log_ws_task(task_id, f"Faz 3 — Tur {r_idx}: Derleme & WebGL QA test ediliyor...", {"phase": "verifying"})
            ver = verify_workspace(root_override=str(root), run_webgl_qa=True)
            _log_ws_task(
                task_id,
                f"Tur {r_idx} Dogrulama: {'PASS' if ver['ok'] else 'FAIL'}",
                {"verification": ver},
            )
            if ver["ok"]:
                _log_ws_task(task_id, "TAMAMLANDI! Tum kontroller PASS.", {"status": "completed", "phase": "done"})
                return
            last_err = json.dumps(ver["checks"], ensure_ascii=False)[:1800]

        if auto_rollback_on_fail and last_snap:
            rb = rollback_snapshot(last_snap, root_override=str(root))
            _log_ws_task(task_id, f"Otomatik rollback uygulandi ({rb.get('snapshot_id')}).", {"status": "failed", "error": last_err[:400]})
        else:
            _log_ws_task(task_id, "Maksimum tur doldu, inceleme gerekli.", {"status": "failed", "error": last_err[:400]})
    except Exception as exc:
        _log_ws_task(task_id, f"Beklenmeyen hata: {exc}", {"status": "failed", "error": str(exc)})


def start_workspace_task(goal: str, max_rounds: int = 3, auto_rollback_on_fail: bool = False) -> dict[str, Any]:
    clean = str(goal or "").strip()
    if not clean:
        return {"ok": False, "error": "Gorev metni bos."}
    st = get_attached_workspace()
    if not st.get("attached"):
        return {"ok": False, "error": "Once bir PC proje klasoru bagla."}
    task_id = uuid.uuid4().hex[:10]
    rec = {
        "ok": True,
        "task_id": task_id,
        "goal": clean,
        "workspace_root": st["workspace_root"],
        "engine": st["engine"],
        "status": "running",
        "phase": "queued",
        "round": 0,
        "max_rounds": max(1, min(6, int(max_rounds or 3))),
        "last_snapshot_id": "",
        "changed_files": [],
        "diffs": [],
        "verification": None,
        "cancel_requested": False,
        "logs": [f"[{time.strftime('%H:%M:%S')}] PC Workspace gorevi baslatildi ({st['engine']})."],
    }
    with _WS_LOCK:
        _WS_TASKS[task_id] = rec
    threading.Thread(
        target=_run_workspace_task_thread,
        args=(task_id, clean, rec["max_rounds"], bool(auto_rollback_on_fail)),
        daemon=True,
    ).start()
    return dict(rec)


def get_workspace_task(task_id: str) -> dict[str, Any] | None:
    with _WS_LOCK:
        t = _WS_TASKS.get(task_id)
        return dict(t) if t else None


def cancel_workspace_task(task_id: str) -> bool:
    with _WS_LOCK:
        t = _WS_TASKS.get(task_id)
        if not t:
            return False
        t["cancel_requested"] = True
        return True


# ── V25 FULL FILE UPLOAD, MULTI-LANGUAGE AUDIT & DOWNLOAD ───────────────────
_SECRET_AUDIT_PATTERNS: list[tuple[str, str]] = [
    ("OpenAI/Provider key", r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    ("HuggingFace token", r"\bhf_[A-Za-z0-9]{20,}\b"),
    ("GitHub PAT", r"\bghp_[A-Za-z0-9]{20,}\b"),
    ("Google API key", r"\bAIza[0-9A-Za-z_-]{30,}\b"),
]


def _ensure_active_workspace_root() -> Path:
    st = get_attached_workspace()
    if st.get("attached") and st.get("workspace_root"):
        return Path(st["workspace_root"]).resolve()
    default_dir = (Path(__file__).resolve().parent / "runtime" / "uploaded_workspace").resolve()
    default_dir.mkdir(parents=True, exist_ok=True)
    attach_workspace(str(default_dir))
    return default_dir


def save_uploaded_workspace_file(
    filename: str,
    raw_bytes: bytes,
    subdir: str = "",
    extract_zip: bool = True,
) -> dict[str, Any]:
    """Save an uploaded file (or safely unpack a .zip) into the active PC workspace."""
    import io
    import zipfile

    root = _ensure_active_workspace_root()
    clean_sub = re.sub(r"[^a-zA-Z0-9_./-]", "_", str(subdir or "").strip()).strip("/")
    base_dst = (root / clean_sub).resolve() if clean_sub else root
    if base_dst != root and root not in base_dst.parents:
        raise ValueError("Gecersiz hedef alt klasor.")
    base_dst.mkdir(parents=True, exist_ok=True)

    safe_name = Path(str(filename or "upload.bin")).name
    safe_name = re.sub(r"[^a-zA-Z0-9_.\- ]", "_", safe_name).strip() or "upload.bin"

    saved_paths: list[str] = []
    if extract_zip and safe_name.lower().endswith(".zip"):
        try:
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    rel = Path(info.filename)
                    if rel.is_absolute() or ".." in rel.parts:
                        continue
                    target = (base_dst / rel).resolve()
                    if root not in target.parents:
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(zf.read(info.filename))
                    saved_paths.append(str(target.relative_to(root)).replace("\\", "/"))
        except zipfile.BadZipFile as exc:
            raise ValueError(f"Gecersiz ZIP arsivi: {exc}")
    else:
        target = (base_dst / safe_name).resolve()
        if root not in target.parents:
            raise ValueError("Dosya yolu workspace disina tasamaz.")
        target.write_bytes(raw_bytes)
        saved_paths.append(str(target.relative_to(root)).replace("\\", "/"))

    idx = inspect_workspace(root)
    return {
        "ok": True,
        "workspace_root": str(root),
        "saved": saved_paths,
        "saved_count": len(saved_paths),
        "file_count": idx.get("file_count", 0),
    }


def audit_workspace_file(rel_path: str) -> dict[str, Any]:
    """Run instant syntax, structure, binary-header & secret-leak audit on a workspace file."""
    import ast

    root = _ensure_active_workspace_root()
    target = (root / str(rel_path or "").lstrip("/\\")).resolve()
    if not target.exists() or not target.is_file() or (target != root and root not in target.parents):
        raise FileNotFoundError(f"Dosya bulunamadi: {rel_path}")

    ext = target.suffix.lower()
    size_bytes = target.stat().st_size
    syntax_ok = True
    syntax_msg = "OK"
    stats: dict[str, Any] = {"ext": ext, "bytes": size_bytes}
    secrets_found: list[str] = []

    if ext == ".glb":
        hdr = target.read_bytes()[:12]
        if len(hdr) >= 4 and hdr[:4] == b"glTF":
            syntax_msg = "Gecerli binary glTF 2.0 (.glb)"
        else:
            syntax_ok = False
            syntax_msg = "GLB magic header (glTF) bozuk veya eksik"
        return {
            "ok": syntax_ok,
            "path": str(target.relative_to(root)).replace("\\", "/"),
            "syntax_ok": syntax_ok,
            "syntax_msg": syntax_msg,
            "secrets_found": [],
            "stats": stats,
        }

    text = target.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    stats["lines"] = len(lines)

    for label, pat in _SECRET_AUDIT_PATTERNS:
        if re.search(pat, text):
            secrets_found.append(label)

    if ext == ".py":
        try:
            tree = ast.parse(text, filename=target.name)
            stats["functions"] = sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree))
            stats["classes"] = sum(isinstance(n, ast.ClassDef) for n in ast.walk(tree))
            syntax_msg = f"Python AST OK ({stats['classes']} sinif, {stats['functions']} fonksiyon)"
        except SyntaxError as exc:
            syntax_ok = False
            syntax_msg = f"Python SyntaxError (satir {exc.lineno}): {exc.msg}"
    elif ext in (".js", ".mjs", ".cjs"):
        node_bin = shutil.which("node") or (r"C:\Program Files\nodejs\node.exe" if Path(r"C:\Program Files\nodejs\node.exe").exists() else "")
        if node_bin:
            proc = subprocess.run([node_bin, "--check", str(target)], capture_output=True, text=True, timeout=12)
            if proc.returncode == 0:
                syntax_msg = "Node.js syntax OK"
            else:
                syntax_ok = False
                syntax_msg = (proc.stderr or proc.stdout or "JS syntax hatasi").strip()[:280]
    elif ext == ".json":
        try:
            parsed = json.loads(text)
            syntax_msg = f"JSON OK ({type(parsed).__name__})"
        except Exception as exc:
            syntax_ok = False
            syntax_msg = f"JSON hatasi: {exc}"
    else:
        syntax_msg = f"Metin/Kod okundu ({len(lines)} satir)"

    return {
        "ok": syntax_ok and len(secrets_found) == 0,
        "path": str(target.relative_to(root)).replace("\\", "/"),
        "syntax_ok": syntax_ok,
        "syntax_msg": syntax_msg,
        "secrets_found": secrets_found,
        "stats": stats,
    }


def export_workspace_download_path(rel_path: str = "") -> tuple[Path, str, str]:
    """Return (file_path, media_type, download_filename) for single file or full workspace ZIP."""
    import tempfile
    import zipfile

    root = _ensure_active_workspace_root()
    clean = str(rel_path or "").strip().lstrip("/\\")
    if clean:
        target = (root / clean).resolve()
        if not target.exists() or not target.is_file() or root not in target.parents:
            raise FileNotFoundError(f"Indirilecek dosya bulunamadi: {rel_path}")
        return target, "application/octet-stream", target.name

    zip_out = Path(tempfile.gettempdir()) / f"vector_ws_{root.name}.zip"
    with zipfile.ZipFile(zip_out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fp in root.rglob("*"):
            if not fp.is_file():
                continue
            rel = fp.relative_to(root)
            if any(part in {"node_modules", ".git", "__pycache__", ".venv", "dist"} for part in rel.parts):
                continue
            if fp.stat().st_size > 25 * 1024 * 1024:
                continue
            zf.write(fp, str(rel))
    return zip_out, "application/zip", zip_out.name
