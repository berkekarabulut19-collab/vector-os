# language: Python 3.14, file: backend/memory_store.py, target: Windows 11
from __future__ import annotations

import datetime
import json
import re
import uuid
from typing import Any

from config import PROJECT_ROOT

MEMORY_PATH = PROJECT_ROOT / "jarvis_memory.json"


def _load_raw() -> dict[str, Any]:
    if not MEMORY_PATH.exists():
        return {"facts": [], "reminders": [], "contacts": [], "recent_topics": []}
    try:
        data = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
        data.setdefault("facts", [])
        data.setdefault("reminders", [])
        data.setdefault("contacts", [])
        data.setdefault("recent_topics", [])
        return data
    except Exception:
        return {"facts": [], "reminders": [], "contacts": [], "recent_topics": []}


def _save_raw(data: dict[str, Any]) -> None:
    MEMORY_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def remember_fact(key: str, value: str, category: str = "general") -> dict[str, Any]:
    data = _load_raw()
    now = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
    k_norm = key.strip().lower()

    for item in data["facts"]:
        if item["key"].strip().lower() == k_norm:
            item["value"] = value.strip()
            item["category"] = category
            item["updated_at"] = now
            _save_raw(data)
            return {"ok": True, "updated": True, "fact": item}

    entry = {
        "id": uuid.uuid4().hex[:8],
        "key": key.strip(),
        "value": value.strip(),
        "category": category,
        "updated_at": now,
    }
    data["facts"].append(entry)
    _save_raw(data)
    return {"ok": True, "updated": False, "fact": entry}


def forget_fact(query: str) -> dict[str, Any]:
    data = _load_raw()
    q = query.strip().lower()
    before = len(data["facts"])
    data["facts"] = [
        f for f in data["facts"]
        if q not in f["key"].lower() and q not in f["value"].lower()
    ]
    removed = before - len(data["facts"])
    _save_raw(data)
    return {"ok": removed > 0, "removed": removed}


def search_memory(query: str = "") -> dict[str, Any]:
    data = _load_raw()
    facts = data["facts"]
    if not query.strip():
        return {"ok": True, "facts": facts[-25:], "contacts": data["contacts"], "total": len(facts)}

    tokens = [t for t in query.lower().split() if len(t) > 1]
    scored: list[tuple[int, dict[str, Any]]] = []
    for f in facts:
        hay = f"{f['key']} {f['value']} {f.get('category', '')}".lower()
        score = sum(1 for t in tokens if t in hay)
        if score > 0:
            scored.append((score, f))
    scored.sort(key=lambda x: x[0], reverse=True)
    return {"ok": True, "matches": [f for _, f in scored[:10]], "total": len(facts)}


def save_contact(name: str, phone: str) -> dict[str, Any]:
    data = _load_raw()
    digits = re.sub(r"[^\d+]", "", phone.strip())
    if digits.startswith("0") and len(digits) == 11:
        digits = "+90" + digits[1:]
    elif len(digits) == 10 and digits.startswith("5"):
        digits = "+90" + digits
    elif not digits.startswith("+") and digits.startswith("90") and len(digits) == 12:
        digits = "+" + digits

    n_low = name.strip().lower()
    for c in data["contacts"]:
        if c["name"].lower() == n_low:
            c["phone"] = digits
            _save_raw(data)
            return {"ok": True, "updated": True, "contact": c}

    entry = {"name": name.strip(), "phone": digits}
    data["contacts"].append(entry)
    _save_raw(data)
    return {"ok": True, "updated": False, "contact": entry}


def resolve_contact(name_or_phone: str) -> dict[str, Any]:
    raw = name_or_phone.strip()
    digits = re.sub(r"[^\d+]", "", raw)
    if len(re.sub(r"\D", "", digits)) >= 10:
        if digits.startswith("0") and len(digits) == 11:
            digits = "+90" + digits[1:]
        elif len(digits) == 10 and digits.startswith("5"):
            digits = "+90" + digits
        elif not digits.startswith("+") and digits.startswith("90"):
            digits = "+" + digits
        return {"ok": True, "name": raw, "phone": digits}

    data = _load_raw()
    q = raw.replace("İ", "i").replace("I", "ı").lower()
    for c in data["contacts"]:
        cn = c["name"].replace("İ", "i").replace("I", "ı").lower()
        if cn == q or q in cn or cn in q:
            return {"ok": True, "name": c["name"], "phone": c["phone"]}
    return {"ok": False, "error": f"'{raw}' rehberde bulunamadı."}


def list_contacts() -> list[dict[str, Any]]:
    return _load_raw().get("contacts", [])


def get_memory_prompt_block() -> str:
    data = _load_raw()
    lines: list[str] = []
    facts = data["facts"][-30:]
    if facts:
        lines.append("Kullanıcı hakkında kalıcı hafıza kayıtların:")
        for f in facts:
            lines.append(f"- {f['key']}: {f['value']}")
    contacts = data["contacts"][-20:]
    if contacts:
        lines.append("Kayıtlı rehber kişileri:")
        for c in contacts:
            lines.append(f"- {c['name']}: {c['phone']}")
    return "\n".join(lines)


def add_reminder(message: str, delay_seconds: int) -> dict[str, Any]:
    data = _load_raw()
    fire_at = datetime.datetime.now().timestamp() + max(5, int(delay_seconds))
    entry = {
        "id": uuid.uuid4().hex[:8],
        "message": message.strip(),
        "fire_at": fire_at,
        "fire_label": datetime.datetime.fromtimestamp(fire_at).strftime("%H:%M:%S"),
        "done": False,
    }
    data["reminders"].append(entry)
    _save_raw(data)
    return {"ok": True, "reminder": entry}


def pop_due_reminders() -> list[dict[str, Any]]:
    data = _load_raw()
    now = datetime.datetime.now().timestamp()
    due: list[dict[str, Any]] = []
    changed = False
    for r in data["reminders"]:
        if not r.get("done") and float(r.get("fire_at", 0)) <= now:
            r["done"] = True
            due.append(r)
            changed = True
    if changed:
        data["reminders"] = [r for r in data["reminders"] if not r.get("done") or (now - r["fire_at"] < 3600)]
        _save_raw(data)
    return due


def list_active_reminders() -> list[dict[str, Any]]:
    data = _load_raw()
    return [r for r in data["reminders"] if not r.get("done")]
