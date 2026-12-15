# language: Python 3.14, file: backend/apex_semantic_memory.py, target: Windows 11
"""VECTOR-APEX 0-TL Local Semantic Memory & Workspace Code Index (SQLite FTS5 + BM25).

Indexes both persistent chat/architecture memories and attached PC workspace source code
with zero external pip dependencies, instant sub-10ms BM25 retrieval, and safe FTS5 escaping.
"""
from __future__ import annotations

import re
import sqlite3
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
_SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".venv", "dist", "build", "runtime", ".next"}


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
    conn.commit()
    return conn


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
                conn.execute(
                    "INSERT INTO code_fts(workspace, path, symbols, content, mtime) VALUES (?, ?, ?, ?, ?)",
                    (ws_key, str(rel).replace("\\", "/"), syms, text[:24000], str(int(fp.stat().st_mtime))),
                )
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
    return {"ok": True, "query": query, "memories": mem_hits, "code": code_hits}


def build_rag_context(query: str, max_chars: int = 3800) -> str:
    res = semantic_search(query, limit=6, scope="all")
    parts: list[str] = []
    for m in res.get("memories") or []:
        parts.append(f"[HAFIZA/{m.get('kind')}] {m.get('title') or ''}: {m.get('snip')}")
    for c in res.get("code") or []:
        parts.append(f"[KOD:{c.get('path')}] {c.get('snip')}")
    joined = "\n".join(parts)
    return joined[:max_chars]
