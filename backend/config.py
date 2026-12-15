# language: Python 3.14, file: backend/config.py, target: Windows 11
from __future__ import annotations

import json
import secrets
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.json"
NOTES_PATH = PROJECT_ROOT / "jarvis_notes.json"
SCREENSHOTS_DIR = PROJECT_ROOT / "runtime" / "screenshots"
AUDIO_DIR = PROJECT_ROOT / "runtime" / "audio"

DEFAULT_CONFIG: dict[str, Any] = {
    "assistant_name": "J.A.R.V.I.S.",
    "operator_name": "RIOT",
    "chip_mode": "jarvis",  # jarvis (Teal / Male) | friday (Amber-Orange / Female)
    "user_location": "Istanbul",
    "mic_device_id": "",
    "personality_mode": "kral",  # kral | stark | hacker | uncensored
    "language": "tr-TR",
    "host": "0.0.0.0",
    "port": 8765,
    "pin": "2026",
    "api_token": "",
    # Hybrid AI Core: Google-free uncensored auto-router + Optional Gemini Live Native Audio (300ms real-time voice!)
    "ai_provider": "auto",
    "gemini_api_key": "",
    "gemini_live_voice": "Charon",  # Charon (unlualp.com JARVIS V4 Exact Voice!) | Fenrir | Orus | Puck | Aoede | Kore
    # Film Voice Cloning (Birebir Paul Bettany / James Spader / Kerry Condon via Fish Audio or ElevenLabs Flash v2.5)
    "clone_provider": "",  # "" (off -> Cinematic DSP) | "fish" | "elevenlabs"
    "clone_live_override": True,
    "clone_jarvis_voice_id": "",
    "clone_friday_voice_id": "",
    "clone_ultron_voice_id": "",
    "pollinations_model": "openai",
    "openrouter_api_key": "",
    "openrouter_model": "cognitivecomputations/dolphin-mistral-24b-venice-edition:free",
    "groq_api_key": "",
    "groq_model": "llama-3.3-70b-versatile",
    "custom_api_url": "https://api.venice.ai/api/v1/chat/completions",
    "custom_api_key": "",
    "custom_model": "venice-uncensored",
    "ollama_url": "http://127.0.0.1:11434",
    "ollama_model": "dolphin-mistral",
    "colab_api_url": "",
    "colab_api_key": "",
    # Voice (100% Native Istanbul Turkish — ZERO foreign/Almancı accent!)
    "tts_provider": "auto",  # auto | fish | elevenlabs | openai | edge
    "tts_voice": "tr-TR-AhmetNeural",
    "fish_api_key": "",
    "fish_voice_id": "",
    "elevenlabs_api_key": "",
    "elevenlabs_voice_id": "pNInz6obpgDQGcFmaJgB",
    "openai_api_key": "",
    "experiential_api_key": "",
    "tts_rate": "+0%",
    "tts_pitch": "+0Hz",
    "wake_word": "jarvis",
    "auto_tunnel": True,
    "cloud_beacon_topic": "",
    "cloudflare_tunnel_token": "",
    "permanent_public_url": "",
    "pc_mac_address": "F4-B5-20-49-F7-40",
    "wol_broadcast": "255.255.255.255",
    "remote_wake_webhook_url": "",
    "remote_wake_webhook_token": "",
    "telegram_wake_bot_token": "",
    "telegram_wake_chat_id": "",
    "phone_adb_address": "",
    "allow_shell_commands": True,
    "require_confirm_power": False,
    "screen_fps": 6,
    "screen_quality": 55,
    "screen_scale": 0.65,
}


def ensure_runtime_dirs() -> None:
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)


def load_config() -> dict[str, Any]:
    ensure_runtime_dirs()
    if not CONFIG_PATH.exists():
        cfg = dict(DEFAULT_CONFIG)
        cfg["api_token"] = secrets.token_urlsafe(24)
        save_config(cfg)
        return cfg

    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        raw = {}

    cfg = dict(DEFAULT_CONFIG)
    cfg.update(raw)
    # Migrate any legacy google/gemini provider to google-free pollinations automatically
    if cfg.get("ai_provider") == "gemini":
        cfg["ai_provider"] = "pollinations"
        save_config(cfg)
    if not cfg.get("api_token"):
        cfg["api_token"] = secrets.token_urlsafe(24)
        save_config(cfg)
    if not cfg.get("cloud_beacon_topic"):
        cfg["cloud_beacon_topic"] = "jarvis-bc-" + secrets.token_hex(10)
        save_config(cfg)
    return cfg


def save_config(cfg: dict[str, Any]) -> dict[str, Any]:
    ensure_runtime_dirs()
    merged = dict(DEFAULT_CONFIG)
    merged.update(cfg)
    CONFIG_PATH.write_text(
        json.dumps(merged, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return merged


def mask_config(cfg: dict[str, Any]) -> dict[str, Any]:
    safe = dict(cfg)
    for secret_field in (
        "gemini_api_key",
        "openrouter_api_key",
        "groq_api_key",
        "custom_api_key",
        "colab_api_key",
        "experiential_api_key",
        "elevenlabs_api_key",
        "fish_api_key",
        "openai_api_key",
        "remote_wake_webhook_token",
    ):
        val = safe.get(secret_field, "")
        if val and len(val) > 8:
            safe[f"{secret_field}_masked"] = f"{val[:4]}...{val[-4:]}"
        else:
            safe[f"{secret_field}_masked"] = ""
    return safe


def load_notes() -> list[dict[str, Any]]:
    if not NOTES_PATH.exists():
        return []
    try:
        return json.loads(NOTES_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_notes(notes: list[dict[str, Any]]) -> None:
    NOTES_PATH.write_text(
        json.dumps(notes, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
