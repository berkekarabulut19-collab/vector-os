# language: Python 3.14, file: backend/apex_semantic_memory.py, target: Windows 11
"""VECTOR-APEX 0-TL Local Semantic Memory & Workspace Code Index (SQLite FTS5 + BM25).

Indexes both persistent chat/architecture memories and attached PC workspace source code
with zero external pip dependencies, instant sub-10ms BM25 retrieval, and safe FTS5 escaping.
"""
from __future__ import annotations

import hashlib
import math
import re
import sqlite3
import struct
import threading
import time
from pathlib import Path
from typing import Any

from config import PROJECT_ROOT

DB_PATH = PROJECT_ROOT / "runtime" / "apex_semantic_memory.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
_DB_LOCK = threading.Lock()

_CODE_EXTS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".cpp", ".c", ".h", ".hpp",
    ".cs", ".gd", ".lua", ".luau", ".rs", ".go", ".java", ".glsl", ".wgsl", ".shader",
    ".html", ".css", ".json", ".toml", ".yaml", ".yml", ".md", ".sql",
}
_SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".venv", "dist", "build", "runtime", ".next", ".apex_snapshots"}


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
            kind, source, title, content, ts UNINDEXED,
            tokenize='unicode61'
        );
        """
    )
    conn.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS code_fts USING fts5(
            workspace UNINDEXED, path, symbols, content, mtime UNINDEXED,
            tokenize='unicode61'
        );
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS hybrid_vectors (
            item_key TEXT PRIMARY KEY,
            scope TEXT NOT NULL,
            title TEXT NOT NULL,
            snippet TEXT NOT NULL,
            vec BLOB NOT NULL,
            ts REAL NOT NULL
        );
        """
    )
    conn.commit()
    return conn


_VEC_DIM = 128


def _compute_hash_embedding(text: str) -> list[float]:
    """Zero-dependency 128-dim character/word n-gram dense semantic vector (L2 normalized)."""
    vec = [0.0] * _VEC_DIM
    clean = re.sub(r"\s+", " ", str(text or "").lower()).strip()
    if not clean:
        return vec
    words = re.findall(r"[0-9a-zçğıöşü_]{2,}", clean)
    features: list[str] = list(words[:400])
    # Add word bigrams + char 3-grams for fuzzy/morphological Turkish & code similarity
    for i in range(len(words) - 1):
        features.append(f"{words[i]}_{words[i + 1]}")
    for w in words[:120]:
        if len(w) >= 4:
            for j in range(len(w) - 2):
                features.append(f"c:{w[j:j + 3]}")
    for feat in features:
        h = hashlib.blake2b(feat.encode("utf-8"), digest_size=4).digest()
        idx = int.from_bytes(h[:2], "little") % _VEC_DIM
        sign = 1.0 if (h[2] & 1) else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _pack_vec(vec: list[float]) -> bytes:
    return struct.pack(f"<{_VEC_DIM}f", *vec)


def _unpack_vec(blob: bytes) -> tuple[float, ...]:
    return struct.unpack(f"<{_VEC_DIM}f", blob)


def _cosine_dot(a: list[float], b: tuple[float, ...]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _upsert_vector(conn: sqlite3.Connection, item_key: str, scope: str, title: str, text: str) -> None:
    vec = _compute_hash_embedding(f"{title} {text[:3500]}")
    conn.execute(
        """
        INSERT INTO hybrid_vectors(item_key, scope, title, snippet, vec, ts)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(item_key) DO UPDATE SET
            scope=excluded.scope,
            title=excluded.title,
            snippet=excluded.snippet,
            vec=excluded.vec,
            ts=excluded.ts
        """,
        (item_key, scope, title[:180], text[:420], _pack_vec(vec), time.time()),
    )


def hybrid_vector_search(query: str, limit: int = 8, scope: str = "all") -> list[dict[str, Any]]:
    """Semantic cosine similarity search over local dense vectors (catches non-exact matches)."""
    q_vec = _compute_hash_embedding(query)
    if not any(q_vec):
        return []
    scored: list[tuple[float, dict[str, Any]]] = []
    with _DB_LOCK:
        conn = _connect()
        try:
            if scope in ("memories", "code"):
                rows = conn.execute(
                    "SELECT item_key, scope, title, snippet, vec FROM hybrid_vectors WHERE scope = ?",
                    (scope,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT item_key, scope, title, snippet, vec FROM hybrid_vectors"
                ).fetchall()
            for r in rows:
                try:
                    sim = _cosine_dot(q_vec, _unpack_vec(r["vec"]))
                except Exception:
                    continue
                if sim >= 0.16:
                    scored.append(
                        (
                            sim,
                            {
                                "key": r["item_key"],
                                "scope": r["scope"],
                                "title": r["title"],
                                "snip": r["snippet"],
                                "score": round(sim, 4),
                            },
                        )
                    )
        finally:
            conn.close()
    scored.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in scored[: max(1, min(20, limit))]]


def _sanitize_fts_query(raw: str) -> str:
    tokens = re.findall(r"[0-9A-Za-zçğıöşüÇĞİÖŞÜ_]{2,}", str(raw or ""))
    if not tokens:
        return ""
    uniq = list(dict.fromkeys(tokens))[:10]
    return " OR ".join(f'"{t}"' for t in uniq)


def _extract_symbols(text: str) -> str:
    pats = [
        r"\b(?:def|class|async def)\s+([A-Za-z_][A-Za-z0-9_]*)",
        r"\b(?:function|class|const|let|export\s+function|export\s+class)\s+([A-Za-z_][A-Za-z0-9_]*)",
    ]
    found: list[str] = []
    for p in pats:
        found.extend(re.findall(p, text))
    return " ".join(dict.fromkeys(found[:120]))


def remember_entry(content: str, kind: str = "decision", source: str = "chat", title: str = "") -> dict[str, Any]:
    clean = str(content or "").strip()
    if not clean:
        return {"ok": False, "error": "Bos icerik"}
    ts = int(time.time())
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                "INSERT INTO memories_fts(kind, source, title, content, ts) VALUES (?, ?, ?, ?, ?)",
                (str(kind or "decision")[:40], str(source or "chat")[:60], str(title or "")[:140], clean[:12000], str(ts)),
            )
            _upsert_vector(conn, f"mem:{ts}:{hashlib.md5(clean[:120].encode()).hexdigest()[:8]}", "memories", str(title or kind)[:140], clean)
            conn.commit()
        finally:
            conn.close()
    return {"ok": True, "ts": ts, "kind": kind}


def index_workspace_code(workspace_root: str | Path, max_files: int = 400) -> dict[str, Any]:
    root = Path(workspace_root).resolve()
    if not root.exists() or not root.is_dir():
        return {"ok": False, "error": f"Klasor yok: {root}"}

    indexed = 0
    ws_key = str(root)
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute("DELETE FROM code_fts WHERE workspace = ?", (ws_key,))
            for fp in root.rglob("*"):
                if indexed >= max_files:
                    break
                if not fp.is_file() or fp.suffix.lower() not in _CODE_EXTS:
                    continue
                rel = fp.relative_to(root)
                if any(part in _SKIP_DIRS for part in rel.parts):
                    continue
                if fp.stat().st_size > 240_000:
                    continue
                text = fp.read_text(encoding="utf-8", errors="replace")
                syms = _extract_symbols(text)
                rel_str = str(rel).replace("\\", "/")
                conn.execute(
                    "INSERT INTO code_fts(workspace, path, symbols, content, mtime) VALUES (?, ?, ?, ?, ?)",
                    (ws_key, rel_str, syms, text[:24000], str(int(fp.stat().st_mtime))),
                )
                _upsert_vector(conn, f"code:{ws_key}:{rel_str}", "code", rel_str, f"{syms}\n{text[:3000]}")
                indexed += 1
            conn.commit()
        finally:
            conn.close()
    return {"ok": True, "workspace": ws_key, "indexed_files": indexed}


def semantic_search(query: str, limit: int = 8, scope: str = "all") -> dict[str, Any]:
    fts_q = _sanitize_fts_query(query)
    if not fts_q:
        return {"ok": True, "query": query, "memories": [], "code": []}

    lim = max(1, min(20, int(limit or 8)))
    mem_hits: list[dict[str, Any]] = []
    code_hits: list[dict[str, Any]] = []
    with _DB_LOCK:
        conn = _connect()
        try:
            if scope in ("all", "memory"):
                rows = conn.execute(
                    """
                    SELECT kind, source, title, snippet(memories_fts, 3, '[', ']', '...', 24) AS snip, ts, bm25(memories_fts) AS rank
                    FROM memories_fts
                    WHERE memories_fts MATCH ?
                    ORDER BY rank
                    LIMIT ?
                    """,
                    (fts_q, lim),
                ).fetchall()
                mem_hits = [dict(r) for r in rows]
            if scope in ("all", "code"):
                rows = conn.execute(
                    """
                    SELECT workspace, path, symbols, snippet(code_fts, 3, '[', ']', '...', 28) AS snip, bm25(code_fts) AS rank
                    FROM code_fts
                    WHERE code_fts MATCH ?
                    ORDER BY rank
                    LIMIT ?
                    """,
                    (fts_q, lim),
                ).fetchall()
                code_hits = [dict(r) for r in rows]
        except sqlite3.OperationalError:
            pass
        finally:
            conn.close()
    vec_scope = "memories" if scope == "memory" else ("code" if scope == "code" else "all")
    vec_hits = hybrid_vector_search(query, limit=lim, scope=vec_scope)
    return {"ok": True, "query": query, "memories": mem_hits, "code": code_hits, "vectors": vec_hits}


def build_rag_context(query: str, max_chars: int = 3800) -> str:
    res = semantic_search(query, limit=6, scope="all")
    parts: list[str] = []
    seen_titles: set[str] = set()
    for m in res.get("memories") or []:
        t = str(m.get("title") or "")
        seen_titles.add(t)
        parts.append(f"[HAFIZA/{m.get('kind')}] {t}: {m.get('snip')}")
    for c in res.get("code") or []:
        p = str(c.get("path") or "")
        seen_titles.add(p)
        parts.append(f"[KOD:{p}] {c.get('snip')}")
    for v in (res.get("vectors") or [])[:4]:
        vt = str(v.get("title") or "")
        if vt not in seen_titles:
            parts.append(f"[VEKTOR/{v.get('scope')}:{vt} ({v.get('score')})] {v.get('snip', '')[:220]}")
    joined = "\n".join(parts)
    return joined[:max_chars]


def _parse_python_ast_summary(text: str) -> tuple[list[str], list[str]]:
    import ast

    symbols: list[str] = []
    imports: list[str] = []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return _extract_symbols(text).split()[:20], []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = [n.name for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))][:6]
            sig = f"class {node.name}({', '.join(methods)})" if methods else f"class {node.name}"
            symbols.append(sig)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = [a.arg for a in node.args.args[:5]]
            symbols.append(f"def {node.name}({', '.join(args)})")
        elif isinstance(node, ast.Import):
            imports.extend(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module.split(".")[0])
    return symbols[:18], list(dict.fromkeys(imports))[:8]


def _parse_generic_summary(text: str) -> tuple[list[str], list[str]]:
    syms = _extract_symbols(text).split()[:16]
    imps = re.findall(r"""(?:import\s+.*?\s+from\s+['"]([^'"]+)['"]|#include\s+[<"]([^>"]+)[>"])""", text)
    flat_imps = [a or b for a, b in imps if (a or b)]
    return syms, list(dict.fromkeys(flat_imps))[:8]


def build_repo_map(workspace_root: str | Path, max_files: int = 120, max_chars: int = 4500) -> dict[str, Any]:
    """Generate a compact AST symbol + import Repo Map for zero context-drift navigation."""
    root = Path(workspace_root).resolve()
    if not root.exists() or not root.is_dir():
        return {"ok": False, "error": f"Klasor yok: {root}", "map_text": "", "files": []}

    entries: list[dict[str, Any]] = []
    lines_out: list[str] = [f"# REPO MAP: {root.name}"]
    count = 0
    for fp in sorted(root.rglob("*")):
        if count >= max_files:
            break
        if not fp.is_file() or fp.suffix.lower() not in _CODE_EXTS:
            continue
        rel = fp.relative_to(root)
        if any(part in _SKIP_DIRS for part in rel.parts):
            continue
        if fp.stat().st_size > 260_000:
            continue
        text = fp.read_text(encoding="utf-8", errors="replace")
        line_cnt = text.count("\n") + 1
        if fp.suffix.lower() == ".py":
            syms, imps = _parse_python_ast_summary(text)
        else:
            syms, imps = _parse_generic_summary(text)
        rel_str = str(rel).replace("\\", "/")
        entries.append({"path": rel_str, "lines": line_cnt, "symbols": syms, "imports": imps})
        sym_str = "; ".join(syms[:10]) if syms else "-"
        lines_out.append(f"- {rel_str} ({line_cnt}L): {sym_str}")
        count += 1

    map_text = "\n".join(lines_out)[:max_chars]
    return {"ok": True, "workspace": str(root), "file_count": count, "map_text": map_text, "files": entries}
