# language: Python 3.14, file: backend/apex_web_skills.py, target: Windows 11
"""VECTOR-APEX Live Internet Research & Dynamic Skill Hub (0-TL, Zero External Dependencies).

Provides:
1. Live internet fetchers: Web Search (DuckDuckGo Lite + Wikipedia fallback), URL Reader,
   GitHub REST API search + README reader, HuggingFace Hub model search, PyPI/npm package lookup,
   and StackOverflow solved Q&A search.
2. Dynamic Skill Registry: Built-in high-leverage engineering skills + persistent custom skills
   loaded from `backend/skills/*.md` or installed directly from any raw URL / GitHub skill link.
"""
from __future__ import annotations

import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parent
SKILLS_DIR = BACKEND_DIR / "skills"
SKILLS_DIR.mkdir(parents=True, exist_ok=True)

_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) VECTOR-APEX-CODEX/2.6"

_BUILTIN_SKILLS: list[dict[str, Any]] = [
    {
        "id": "web_live_research",
        "name": "Live Web & Docs Research",
        "tags": ["web", "search", "docs", "api", "latest", "guncel", "arastir", "internet"],
        "summary": "Canlı web araması, dokümantasyon okuma, GitHub/HuggingFace/PyPI/npm/StackOverflow sorgulama.",
        "instructions": (
            "Güncel kütüphane, API veya hata çözümünde tahmin yürütme: `web_search`, `github_search`, "
            "`huggingface_search`, `package_lookup`, `stackoverflow_search` ve `fetch_url` araçlarını kullan."
        ),
    },
    {
        "id": "systems_low_level",
        "name": "Win32 / C++ / Reverse Engineering",
        "tags": ["cpp", "c++", "win32", "memory", "hook", "syscall", "dll", "pe", "asm", "pointer", "aob"],
        "summary": "Win32 API, RAII kaynak yönetimi, CMake/MSVC derleme, PE/bellek analizi ve sıfır placeholder C++20.",
        "instructions": (
            "C/C++ hedeflerinde tam başlıklar, RAII handle sarmalayıcıları, GetLastError kontrolü ve derlenebilir "
            "yapı kur. Eksik gövde veya TODO bırakma."
        ),
    },
    {
        "id": "fullstack_react_fastapi",
        "name": "FastAPI + React/Vite Full-Stack",
        "tags": ["react", "vite", "fastapi", "frontend", "backend", "api", "ui", "css", "tailwind", "jsx", "ts"],
        "summary": "FastAPI Pydantic v2 uçları, React hook state yönetimi, sıfır taşmalı responsive UI ve Vite build doğrulaması.",
        "instructions": (
            "Backend değişiminde `py_compile` + uç testi; frontend değişiminde `npm run build` + `verify_ui` ile "
            "sıfır konsol hatası ve sıfır yatay taşma doğrula."
        ),
    },
    {
        "id": "gamedev_3d_shaders",
        "name": "Three.js / Godot / Blender 3D Pipeline",
        "tags": ["three", "webgl", "3d", "shader", "glsl", "godot", "blender", "pbr", "glb", "oyun", "game"],
        "summary": "PBR materyaller, instanced geometri, ACES Filmic tonemapping, GLSL shader ve 60fps döngü.",
        "instructions": (
            "3D sahnelerde sahne/kamera/renderer/resize/disposal tam olsun; PBR roughness/metalness ve gölge "
            "kalitesini doğrula, tek renk plastik blok üretme."
        ),
    },
    {
        "id": "security_testing_qa",
        "name": "Automated QA, LSP & Git-Safe Delivery",
        "tags": ["test", "pytest", "lint", "lsp", "git", "branch", "debug", "fix", "hata", "bug"],
        "summary": "LSP/tip kontrolü (`lsp_check`), izole git dalı (`git_branch`), otomatik test ve sıfır sızıntı.",
        "instructions": (
            "Her kod düzenlemesinden sonra `lsp_check` ve `run_command` ile gerçek test çalıştır; başarısız test "
            "varsa düzeltip tekrar doğrula. Secret/API key asla koda gömme."
        ),
    },
    {
        "id": "ai_ml_training",
        "name": "HuggingFace / QLoRA / Auto-DPO Pipeline",
        "tags": ["model", "lora", "qlora", "dpo", "colab", "huggingface", "vllm", "gguf", "train", "egitim"],
        "summary": "HuggingFace model seçimi, Auto-DPO veri seti paketleme ve Colab QLoRA/GRPO eğitim boru hattı.",
        "instructions": (
            "Model arayışında `huggingface_search` ile güncel indirme/etiket verisini çek; yerel Auto-DPO "
            "çiftlerini `export_dpo_dataset` ile Colab eğitim paketine hazırla."
        ),
    },
]


def _http_get(url: str, headers: dict[str, str] | None = None, timeout: int = 12) -> tuple[bool, int, str]:
    req_headers = {"User-Agent": _UA, "Accept": "*/*"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(650_000)
            enc = resp.headers.get_content_charset() or "utf-8"
            return True, int(resp.status), raw.decode(enc, errors="replace")
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read(4000).decode("utf-8", errors="replace")
        except Exception:
            pass
        return False, int(e.code), body or str(e)
    except Exception as exc:
        return False, 0, str(exc)


def _strip_html(raw_html: str) -> str:
    txt = re.sub(r"(?is)<(script|style|noscript|svg|iframe)[^>]*>.*?</\1>", " ", raw_html)
    txt = re.sub(r"(?i)<br\s*/?>", "\n", txt)
    txt = re.sub(r"(?i)</(p|div|li|h[1-6]|tr|pre|code)>", "\n", txt)
    txt = re.sub(r"(?s)<[^>]+>", " ", txt)
    txt = html.unescape(txt)
    txt = re.sub(r"[ \t\r\f\v]+", " ", txt)
    txt = re.sub(r"\n\s*\n+", "\n\n", txt)
    return txt.strip()


def web_search(query: str, max_results: int = 6) -> dict[str, Any]:
    """Live multi-source web search: DuckDuckGo + Wikipedia Full-Text Search + HackerNews Algolia."""
    q = str(query or "").strip()
    if not q:
        return {"ok": False, "error": "Bos arama sorgusu."}
    lim = max(1, min(12, int(max_results or 6)))
    results: list[dict[str, str]] = []

    # 1. DuckDuckGo HTML
    ddg_url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": q})
    ok, _, body = _http_get(ddg_url, timeout=10)
    if ok and body:
        blocks = re.findall(
            r'(?is)<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?'
            r'(?:<a[^>]+class="result__snippet"[^>]*>(.*?)</a>|<div[^>]+class="result__snippet"[^>]*>(.*?)</div>)',
            body,
        )
        for href, title_html, snip1, snip2 in blocks:
            clean_url = html.unescape(href)
            if "uddg=" in clean_url:
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(clean_url).query)
                if qs.get("uddg"):
                    clean_url = qs["uddg"][0]
            results.append(
                {
                    "title": _strip_html(title_html)[:160],
                    "url": clean_url,
                    "snippet": _strip_html(snip1 or snip2)[:300],
                    "source": "duckduckgo",
                }
            )
            if len(results) >= lim:
                break

    # 2. Wikipedia Full-Text Search API (fast, reliable for multi-word queries)
    if len(results) < lim:
        wiki_url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
            {"action": "query", "list": "search", "srsearch": q, "srlimit": lim - len(results), "format": "json"}
        )
        ok_w, _, w_body = _http_get(wiki_url, timeout=10)
        if ok_w:
            try:
                for it in (json.loads(w_body).get("query") or {}).get("search") or []:
                    title = str(it.get("title") or "")
                    results.append(
                        {
                            "title": title,
                            "url": f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}",
                            "snippet": _strip_html(str(it.get("snippet") or ""))[:280],
                            "source": "wikipedia",
                        }
                    )
            except Exception:
                pass

    # 3. HackerNews Algolia Tech Search (high-signal engineering/dev articles)
    if len(results) < lim:
        hn_url = "https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode(
            {"query": q, "hitsPerPage": lim - len(results)}
        )
        ok_h, _, h_body = _http_get(hn_url, timeout=10)
        if ok_h:
            try:
                for hit in (json.loads(h_body).get("hits") or [])[: lim - len(results)]:
                    title = str(hit.get("title") or hit.get("story_title") or "").strip()
                    u = str(hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}")
                    if title:
                        results.append(
                            {
                                "title": title[:160],
                                "url": u,
                                "snippet": f"HN points={hit.get('points', 0)} comments={hit.get('num_comments', 0)}",
                                "source": "hackernews",
                            }
                        )
            except Exception:
                pass

    return {"ok": bool(results), "query": q, "count": len(results), "results": results[:lim]}


def fetch_url(url: str, max_chars: int = 7500) -> dict[str, Any]:
    """Fetch any live URL (docs, raw GitHub, JSON API) and return clean readable text."""
    u = str(url or "").strip()
    if not re.match(r"^https?://", u, re.IGNORECASE):
        return {"ok": False, "error": "Gecerli http/https URL gerekli."}
    ok, status, body = _http_get(u, timeout=14)
    if not ok:
        return {"ok": False, "url": u, "status": status, "error": body[:500]}
    is_html = "<html" in body[:1200].lower() or "<!doctype" in body[:1200].lower() or "<body" in body[:2000].lower()
    text = _strip_html(body) if is_html else body.strip()
    return {
        "ok": True,
        "url": u,
        "status": status,
        "chars": len(text),
        "content": text[: max(500, min(16000, int(max_chars or 7500)))],
    }


def github_search(query: str, kind: str = "repositories", limit: int = 6) -> dict[str, Any]:
    """Live GitHub REST API search for repositories or issues."""
    q = str(query or "").strip()
    if not q:
        return {"ok": False, "error": "Bos GitHub sorgusu."}
    ep = "issues" if kind == "issues" else "repositories"
    lim = max(1, min(10, int(limit or 6)))
    url = f"https://api.github.com/search/{ep}?" + urllib.parse.urlencode(
        {"q": q, "sort": "stars" if ep == "repositories" else "reactions", "per_page": lim}
    )
    ok, status, body = _http_get(url, headers={"Accept": "application/vnd.github+json"}, timeout=12)
    if not ok:
        return {"ok": False, "status": status, "error": body[:400]}
    try:
        data = json.loads(body)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    items = []
    for it in (data.get("items") or [])[:lim]:
        if ep == "repositories":
            items.append(
                {
                    "full_name": it.get("full_name"),
                    "stars": it.get("stargazers_count"),
                    "language": it.get("language"),
                    "description": (it.get("description") or "")[:220],
                    "url": it.get("html_url"),
                    "updated_at": it.get("updated_at"),
                }
            )
        else:
            items.append(
                {
                    "title": (it.get("title") or "")[:180],
                    "state": it.get("state"),
                    "comments": it.get("comments"),
                    "url": it.get("html_url"),
                }
            )
    return {"ok": True, "kind": ep, "query": q, "count": len(items), "items": items}


def huggingface_search(query: str, limit: int = 6) -> dict[str, Any]:
    """Live HuggingFace Hub API model search sorted by downloads."""
    q = str(query or "").strip()
    if not q:
        return {"ok": False, "error": "Bos HuggingFace sorgusu."}
    lim = max(1, min(12, int(limit or 6)))
    url = "https://huggingface.co/api/models?" + urllib.parse.urlencode(
        {"search": q, "sort": "downloads", "direction": "-1", "limit": lim}
    )
    ok, status, body = _http_get(url, timeout=12)
    if not ok:
        return {"ok": False, "status": status, "error": body[:400]}
    try:
        arr = json.loads(body)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    models = []
    for m in arr[:lim]:
        models.append(
            {
                "id": m.get("id") or m.get("modelId"),
                "downloads": m.get("downloads", 0),
                "likes": m.get("likes", 0),
                "pipeline_tag": m.get("pipeline_tag"),
                "tags": (m.get("tags") or [])[:6],
                "url": f"https://huggingface.co/{m.get('id') or m.get('modelId')}",
            }
        )
    return {"ok": True, "query": q, "count": len(models), "models": models}


def package_lookup(ecosystem: str, name: str) -> dict[str, Any]:
    """Live package metadata from PyPI or npm registry."""
    eco = str(ecosystem or "pypi").strip().lower()
    pkg = str(name or "").strip()
    if not pkg:
        return {"ok": False, "error": "Paket adi bos."}
    if eco in ("npm", "node", "js"):
        url = f"https://registry.npmjs.org/{urllib.parse.quote(pkg, safe='@/')}/latest"
        ok, status, body = _http_get(url, timeout=10)
        if not ok:
            return {"ok": False, "ecosystem": "npm", "name": pkg, "status": status, "error": body[:300]}
        d = json.loads(body)
        return {
            "ok": True,
            "ecosystem": "npm",
            "name": d.get("name"),
            "version": d.get("version"),
            "description": (d.get("description") or "")[:240],
            "homepage": d.get("homepage") or "",
            "dependencies": list((d.get("dependencies") or {}).keys())[:15],
        }
    url = f"https://pypi.org/pypi/{urllib.parse.quote(pkg)}/json"
    ok, status, body = _http_get(url, timeout=10)
    if not ok:
        return {"ok": False, "ecosystem": "pypi", "name": pkg, "status": status, "error": body[:300]}
    d = json.loads(body).get("info") or {}
    return {
        "ok": True,
        "ecosystem": "pypi",
        "name": d.get("name"),
        "version": d.get("version"),
        "summary": (d.get("summary") or "")[:240],
        "requires_python": d.get("requires_python") or "",
        "home_page": d.get("home_page") or d.get("project_url") or "",
        "requires_dist": (d.get("requires_dist") or [])[:12],
    }


def stackoverflow_search(query: str, limit: int = 5) -> dict[str, Any]:
    """Live StackOverflow API search for high-voted answered questions."""
    q = str(query or "").strip()
    if not q:
        return {"ok": False, "error": "Bos StackOverflow sorgusu."}
    lim = max(1, min(10, int(limit or 5)))
    url = "https://api.stackexchange.com/2.3/search/advanced?" + urllib.parse.urlencode(
        {"order": "desc", "sort": "votes", "q": q, "accepted": "True", "site": "stackoverflow", "pagesize": lim}
    )
    ok, status, body = _http_get(url, timeout=12)
    if not ok:
        return {"ok": False, "status": status, "error": body[:400]}
    try:
        data = json.loads(body)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    items = []
    for it in (data.get("items") or [])[:lim]:
        items.append(
            {
                "title": html.unescape(it.get("title") or "")[:180],
                "score": it.get("score", 0),
                "answer_count": it.get("answer_count", 0),
                "tags": (it.get("tags") or [])[:5],
                "link": it.get("link"),
            }
        )
    return {"ok": True, "query": q, "count": len(items), "items": items}


# ── DYNAMIC SKILL REGISTRY ───────────────────────────────────────────────────
def _load_custom_skills() -> list[dict[str, Any]]:
    custom: list[dict[str, Any]] = []
    if not SKILLS_DIR.exists():
        return custom
    for fp in sorted(SKILLS_DIR.glob("*.md")):
        try:
            text = fp.read_text(encoding="utf-8", errors="replace").strip()
            if not text:
                continue
            first_line = text.splitlines()[0].lstrip("#").strip()
            tags_m = re.search(r"(?im)^tags\s*:\s*(.+)$", text)
            tags = [t.strip().lower() for t in re.split(r"[,;\s]+", tags_m.group(1)) if t.strip()] if tags_m else [fp.stem.lower()]
            custom.append(
                {
                    "id": fp.stem,
                    "name": first_line[:90] or fp.stem,
                    "tags": tags[:12],
                    "summary": text[:180].replace("\n", " "),
                    "instructions": text[:2800],
                    "source": f"file:{fp.name}",
                }
            )
        except Exception:
            continue
    return custom


def list_skills() -> list[dict[str, Any]]:
    builtin = [{**s, "source": "builtin"} for s in _BUILTIN_SKILLS]
    return builtin + _load_custom_skills()


def match_skills_for_goal(goal: str, max_skills: int = 3) -> list[dict[str, Any]]:
    """Select the most relevant skills for a goal and return them for prompt injection."""
    low = str(goal or "").lower()
    tokens = set(re.findall(r"[0-9a-zçğıöşü_+]{2,}", low))
    scored: list[tuple[int, dict[str, Any]]] = []
    for sk in list_skills():
        score = 0
        for tag in sk.get("tags") or []:
            if tag in tokens or tag in low:
                score += 2
        if sk["id"] == "web_live_research":
            score += 1  # Always keep live web skill accessible
        if score > 0:
            scored.append((score, sk))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [s for _, s in scored[:max_skills]]


def install_skill_from_url(name: str, url: str) -> dict[str, Any]:
    """Download a SKILL.md / markdown guide from the internet and persist it in backend/skills/."""
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", str(name or "").strip()).strip("_").lower()
    if not safe_id:
        safe_id = f"skill_{int(time.time())}"
    fetched = fetch_url(url, max_chars=14000)
    if not fetched.get("ok"):
        return {"ok": False, "error": f"Skill indirilemedi: {fetched.get('error')}"}
    target = (SKILLS_DIR / f"{safe_id}.md").resolve()
    header = f"# {safe_id}\nSource: {url}\nTags: {safe_id}, custom, web\n\n"
    content = fetched["content"]
    if not content.lstrip().startswith("#"):
        content = header + content
    target.write_text(content, encoding="utf-8")
    return {"ok": True, "id": safe_id, "path": str(target), "chars": len(content)}


def save_custom_skill(name: str, content: str, tags: str = "") -> dict[str, Any]:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", str(name or "").strip()).strip("_").lower()
    if not safe_id or not str(content or "").strip():
        return {"ok": False, "error": "Skill adi ve icerik gerekli."}
    target = (SKILLS_DIR / f"{safe_id}.md").resolve()
    body = str(content).strip()
    if tags and "tags:" not in body.lower():
        body = f"# {safe_id}\nTags: {tags}\n\n{body}"
    target.write_text(body, encoding="utf-8")
    return {"ok": True, "id": safe_id, "path": str(target), "chars": len(body)}
