# language: Python 3.14, file: backend/voice.py, target: Windows 11
from __future__ import annotations

import asyncio
import hashlib
import re
import subprocess
import uuid
from typing import AsyncGenerator

import edge_tts
import httpx

from config import AUDIO_DIR, load_config

AVAILABLE_VOICES = [
    {"id": "tr-TR-AhmetNeural", "label": "Ahmet — %100 Temiz İstanbul Türkçesi Erkek (Sıfır Bozulma)"},
    {"id": "tr-TR-EmelNeural", "label": "Emel — %100 Ultra Doğal İstanbul Türkçesi Kadın (En Akıcı)"},
    {"id": "jarvis:onyx", "label": "Onyx (OpenAI GPT-4o Bariton — İngilizce/Çok Dilli)"},
    {"id": "jarvis:ash", "label": "Ash (OpenAI GPT-4o Erkek — İngilizce/Çok Dilli)"},
    {"id": "fish:custom", "label": "Fish Audio / OpenAudio S1 (Özel Ses Klon)"},
    {"id": "elevenlabs:custom", "label": "ElevenLabs Multilingual v2 (Sinema Kalitesi Türkçe)"},
]

_OPENAI_FM_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
    "Referer": "https://www.openai.fm/",
}
_JARVIS_VOICE_DIRECTIONS: dict[str, str] = {
    "onyx": (
        "Character: Iron Man's J.A.R.V.I.S. AI assistant. "
        "Voice: Deep, calm, aristocratic, ultra-confident studio baritone male. "
        "Language: Speak flawless, crisp, natural native Istanbul Turkish with zero foreign accent. "
        "Pacing: Brisk, smooth, responsive, zero robotic pauses."
    ),
    "ash": (
        "Character: High-tech Iron Man AI partner J.A.R.V.I.S. "
        "Voice: Sharp, warm, charismatic male assistant with effortless authority. "
        "Language: Speak flawless natural native Istanbul Turkish with zero foreign accent. "
        "Pacing: Fast, crisp, natural conversation."
    ),
    "echo": (
        "Character: Sleek futuristic AI assistant J.A.R.V.I.S. "
        "Voice: Smooth, composed, refined intelligent male voice. "
        "Language: Speak flawless natural native Istanbul Turkish. "
        "Pacing: Smooth and immediate."
    ),
}

# Short-lived queue mapping speech_id -> (text, voice_override) for zero-wait audio streaming
_PENDING_SPEECH: dict[str, tuple[str, str | None]] = {}
# Ultra-fast in-memory MP3 cache (sentence_key -> bytes) for 0.01s instant playback!
_MEM_SENTENCE_CACHE: dict[str, bytes] = {}
_PREWARM_INFLIGHT: dict[str, asyncio.Task[bytes]] = {}

INSTANT_JARVIS_PHRASES: list[str] = [
    "Emrinizdeyim efendim, tüm sistemler aktif.",
    "Buradayım kral, dinliyorum.",
    "Sistemler çevrimiçi, ne yapıyoruz kral?",
    "İyiyim kral, tüm çekirdekler tam performans çalışıyor. Sen nasılsın?",
    "Rica ederim efendim, her zaman hazırım.",
    "Elbette kral, Python, JavaScript, HTML, C++ dahil her dilde eksiksiz kod yazıp PC'nde çalıştırabilirim.",
    "Ben J.A.R.V.I.S., senin kişisel yapay zeka sisteminim kral.",
    "Günaydın efendim, tüm sistemler senin için hazır.",
    "İyi geceler kral, sistemler nöbette.",
]


def register_speech_stream(text: str, voice_override: str | None = None) -> str:
    cleaned = _clean_for_speech(text)
    if not cleaned:
        return ""
    sid = uuid.uuid4().hex[:14]
    _PENDING_SPEECH[sid] = (cleaned, voice_override)
    # Keep dictionary bounded
    if len(_PENDING_SPEECH) > 60:
        for old_k in list(_PENDING_SPEECH.keys())[:-30]:
            _PENDING_SPEECH.pop(old_k, None)
    return sid


def pop_speech_stream(sid: str) -> tuple[str, str | None] | None:
    return _PENDING_SPEECH.get(sid)


# Emote / Emoji / Markdown / Symbol strip patterns so TTS NEVER reads "ateş emojisi", "*gülümser*", ":D" aloud!
_EMOJI_RE = re.compile(
    "["
    "\U00010000-\U0010FFFF"
    "\u2600-\u27BF"
    "\u2300-\u23FF"
    "\u2B00-\u2BFF"
    "\u200D\u20E3\uFE00-\uFE0F"
    "]+",
    flags=re.UNICODE,
)
_RP_EMOTE_RE = re.compile(r"\*[^*\n]{1,45}\*|_[^_\n]{1,35}_")
_TEXT_EMOTICON_RE = re.compile(
    r"(?:^|\s)(?:[:;=8][\-o\*']?[\)\]\(\[dDpP/\:\}\{@\|\\]|<3|\^\^|-_-|o_o|O_O|xD|XD|:\*)(?=\s|[.,!?]|$)"
)


def _clean_for_speech(text: str) -> str:
    # 1. Strip code blocks so Jarvis NEVER reads raw code out loud
    s = re.sub(r"```[\s\S]*?```", " Kodu ekrana yazdım kral. ", text)
    s = re.sub(r"\[\[ACTION:[^\]]+\]\]", "", s)
    s = re.sub(r"https?://\S+", "bağlantı", s)
    # 2. Preserve **bold words** first, then strip roleplay emotes (*gülümser*), unicode emojis, and ASCII emoticons (:D, ;), <3)
    s = re.sub(r"\*\*([^*\n]+)\*\*", r"\1", s)
    s = _RP_EMOTE_RE.sub(" ", s)
    s = _EMOJI_RE.sub(" ", s)
    s = _TEXT_EMOTICON_RE.sub(" ", s)
    # 3. Strip markdown & stray punctuation symbols that Edge-TTS pronounces awkwardly
    s = re.sub(r"[*_`#~|<>•▪▸►→←⇒✓✔✕✖★☆⚡🔥]+", " ", s)
    s = re.sub(r"\s*[-—–]{2,}\s*", ", ", s)
    s = re.sub(r"%\s*(\d+(?:[.,]\d+)?)", r"yüzde \1", s)
    s = re.sub(r"(\d+(?:[.,]\d+)?)\s*%", r"yüzde \1", s)
    s = re.sub(r"\bGB\b", "gigabayt", s)
    s = re.sub(r"\bMB\b", "megabayt", s)
    s = re.sub(r"\bms\b", "milisaniye", s)
    s = re.sub(r"\bTL\b", "Türk Lirası", s)
    return " ".join(s.split())[:700]


def _resolve_edge_voice(voice_spec: str) -> str:
    base = voice_spec.split("|", 1)[0].strip()
    if base == "jarvis:tr":
        return "tr-TR-AhmetNeural"
    if base.startswith(("fish:", "elevenlabs:", "openai:", "gemini:")):
        return "tr-TR-AhmetNeural"
    if not base or not base.startswith("tr-TR-"):
        return "tr-TR-AhmetNeural"
    return base


def _voice_prosody(voice_spec: str) -> tuple[str, str]:
    """Zero pitch-warping (pitch=+0Hz) keeps Microsoft Neural voices 100% crisp and distortion-free!"""
    if "Emel" in voice_spec:
        return "+3%", "+0Hz"
    return "+3%", "+0Hz"


def _split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", text) if p.strip()]
    return parts if parts else [text]


def _sent_cache_key(voice_spec: str, sentence: str) -> str:
    return hashlib.sha256(f"v12crystal|{voice_spec}|{sentence}".encode("utf-8")).hexdigest()[:18]


async def _synth_openai_fm_one(sentence: str, voice_name: str) -> bytes:
    """Synthesizes real OpenAI gpt-4o-mini-tts studio J.A.R.V.I.S. MP3 (zero API key!)."""
    direction = _JARVIS_VOICE_DIRECTIONS.get(voice_name, _JARVIS_VOICE_DIRECTIONS["onyx"])
    params = {"input": sentence, "prompt": direction, "voice": voice_name}
    async with httpx.AsyncClient(timeout=14.0) as client:
        r = await client.get("https://www.openai.fm/api/generate", params=params, headers=_OPENAI_FM_HEADERS)
        if r.status_code == 200 and len(r.content) > 512 and "audio" in (r.headers.get("content-type") or "audio"):
            return r.content
    return b""


async def _synth_edge_one(sentence: str, voice_spec: str, edge_voice: str) -> bytes:
    key = _sent_cache_key(voice_spec, sentence)
    if key in _MEM_SENTENCE_CACHE:
        return _MEM_SENTENCE_CACHE[key]
    inflight = _PREWARM_INFLIGHT.get(key)
    if inflight:
        try:
            res = await inflight
            if res:
                return res
        except Exception:
            pass

    # If user picked OpenAI Studio J.A.R.V.I.S. (jarvis:onyx / jarvis:ash / jarvis:echo), synth via gpt-4o-mini-tts first!
    if voice_spec in ("jarvis:onyx", "jarvis:ash", "jarvis:echo"):
        vname = voice_spec.split(":", 1)[1]
        try:
            studio_data = await _synth_openai_fm_one(sentence, vname)
            if len(studio_data) > 512:
                _MEM_SENTENCE_CACHE[key] = studio_data
                return studio_data
        except Exception:
            pass

    rate, pitch = _voice_prosody(voice_spec)
    comm = edge_tts.Communicate(sentence, voice=edge_voice, rate=rate, pitch=pitch)
    buf = bytearray()
    async for chunk in comm.stream():
        if chunk["type"] == "audio" and chunk["data"]:
            buf.extend(chunk["data"])
    data = bytes(buf)
    if len(data) > 256:
        _MEM_SENTENCE_CACHE[key] = data
        if len(_MEM_SENTENCE_CACHE) > 90:
            for k in list(_MEM_SENTENCE_CACHE.keys())[:30]:
                _MEM_SENTENCE_CACHE.pop(k, None)
    return data


def prewarm_sentence(sentence: str, voice_override: str | None = None) -> None:
    """Starts synthesizing sentence-1 in background WHILE LLM is still finishing sentence-2!"""
    cleaned = _clean_for_speech(sentence)
    if not cleaned or len(cleaned) < 4:
        return
    cfg = load_config()
    voice_spec = (voice_override or cfg.get("tts_voice", "jarvis:tr")).strip()
    edge_voice = _resolve_edge_voice(voice_spec)
    key = _sent_cache_key(voice_spec, cleaned)
    if key in _MEM_SENTENCE_CACHE or key in _PREWARM_INFLIGHT:
        return

    async def _job() -> bytes:
        try:
            return await _synth_edge_one(cleaned, voice_spec, edge_voice)
        except Exception:
            return b""
        finally:
            _PREWARM_INFLIGHT.pop(key, None)

    try:
        _PREWARM_INFLIGHT[key] = asyncio.create_task(_job())
    except RuntimeError:
        pass


async def prewarm_common_phrases() -> None:
    """Pre-warms core instant J.A.R.V.I.S. phrases in RAM on startup for 0.01s cinematic responses."""
    cfg = load_config()
    voice_spec = str(cfg.get("tts_voice", "jarvis:tr")).strip()
    edge_voice = _resolve_edge_voice(voice_spec)
    for phrase in INSTANT_JARVIS_PHRASES:
        try:
            cleaned = _clean_for_speech(phrase)
            await _synth_edge_one(cleaned, voice_spec, edge_voice)
        except Exception:
            continue


def get_active_clone_voice(cfg: dict | None = None, chip_override: str | None = None) -> tuple[str, str, str]:
    """Returns (provider, api_key, voice_id) if per-chip film voice cloning is configured, else ('', '', '')."""
    c = cfg or load_config()
    prov = str(c.get("clone_provider", "")).strip().lower()
    if prov not in ("fish", "elevenlabs"):
        return "", "", ""
    chip = str(chip_override or c.get("chip_mode", "jarvis")).strip().lower()
    if chip == "ultron":
        vid = str(c.get("clone_ultron_voice_id", "")).strip()
    elif chip == "friday":
        vid = str(c.get("clone_friday_voice_id", "")).strip()
    else:
        vid = str(c.get("clone_jarvis_voice_id", "")).strip()

    if prov == "fish":
        key = str(c.get("fish_api_key", "")).strip()
        vid = vid or str(c.get("fish_voice_id", "")).strip()
        return ("fish", key, vid) if (key and vid) else ("", "", "")
    if prov == "elevenlabs":
        key = str(c.get("elevenlabs_api_key", "")).strip()
        vid = vid or str(c.get("elevenlabs_voice_id", "")).strip()
        return ("elevenlabs", key, vid) if (key and vid) else ("", "", "")
    return "", "", ""


async def synthesize_clone_mp3(text: str, chip_override: str | None = None) -> bytes:
    """Fast 75-300ms film-actor cloned voice synthesis (ElevenLabs Flash v2.5 / Fish Audio) for Hybrid Live & Normal mode."""
    speech_text = _clean_for_speech(text)
    if not speech_text:
        return b""
    cfg = load_config()
    prov, api_key, vid = get_active_clone_voice(cfg, chip_override)
    if not prov:
        return b""
    try:
        if prov == "elevenlabs":
            url = f"https://api.elevenlabs.io/v1/text-to-speech/{vid}/stream?optimize_streaming_latency=3"
            headers = {"xi-api-key": api_key, "Content-Type": "application/json", "Accept": "audio/mpeg"}
            payload = {
                "text": speech_text,
                "model_id": "eleven_flash_v2_5",
                "voice_settings": {"stability": 0.42, "similarity_boost": 0.88, "style": 0.45, "use_speaker_boost": True},
            }
            async with httpx.AsyncClient(timeout=18.0) as client:
                r = await client.post(url, headers=headers, json=payload)
                if r.status_code == 200 and len(r.content) > 256:
                    return r.content
        elif prov == "fish":
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            payload = {"text": speech_text, "reference_id": vid, "format": "mp3", "latency": "balanced"}
            async with httpx.AsyncClient(timeout=18.0) as client:
                r = await client.post("https://api.fish.audio/v1/tts", headers=headers, json=payload)
                if r.status_code == 200 and len(r.content) > 256:
                    return r.content
    except Exception:
        pass
    return b""


async def stream_speech_chunks(text: str, voice_override: str | None = None) -> AsyncGenerator[bytes, None]:
    """
    Parallel Sentence-Split Real-Time MP3 Streamer:
    Priority 0: Per-Chip Film Voice Clone (ElevenLabs Flash v2.5 / Fish Audio) if configured.
    Priority 1+: Instant RAM cache & Native Neural Streaming.
    """
    cfg = load_config()
    speech_text = _clean_for_speech(text)
    if not speech_text:
        return

    # 0. Per-Chip Film Voice Clone override (ElevenLabs Flash v2.5 / Fish Audio)
    if not voice_override:
        c_prov, c_key, c_vid = get_active_clone_voice(cfg)
        if c_prov:
            cloned = await synthesize_clone_mp3(speech_text)
            if len(cloned) > 256:
                yield cloned
                return

    voice = (voice_override or cfg.get("tts_voice", "tr-TR-AhmetNeural")).strip()
    cache_key = hashlib.sha256(f"v12crystal|{voice}|{speech_text}".encode("utf-8")).hexdigest()[:20]
    cached_mp3 = AUDIO_DIR / f"tts_{cache_key}.mp3"

    # 0. Instant RAM hit (0.005s!) if single-sentence or pre-warmed
    direct_mem = _MEM_SENTENCE_CACHE.get(_sent_cache_key(voice, speech_text))
    if direct_mem and len(direct_mem) > 256:
        yield direct_mem
        return

    if cached_mp3.exists() and cached_mp3.stat().st_size > 256:
        yield cached_mp3.read_bytes()
        return

    # 0.5. Real OpenAI Studio gpt-4o-mini-tts J.A.R.V.I.S. Voices (jarvis:onyx / jarvis:ash / jarvis:echo) — ZERO KEY!
    if voice in ("jarvis:onyx", "jarvis:ash", "jarvis:echo"):
        vname = voice.split(":", 1)[1]
        direction = _JARVIS_VOICE_DIRECTIONS.get(vname, _JARVIS_VOICE_DIRECTIONS["onyx"])
        sentences = _split_sentences(speech_text)
        try:
            if len(sentences) <= 1:
                s0_key = _sent_cache_key(voice, speech_text)
                if s0_key in _PREWARM_INFLIGHT:
                    pre = await _PREWARM_INFLIGHT[s0_key]
                    if pre:
                        yield pre
                        cached_mp3.write_bytes(pre)
                        _trim_audio_cache()
                        return
                buf = bytearray()
                params = {"input": speech_text, "prompt": direction, "voice": vname}
                async with httpx.AsyncClient(timeout=14.0) as client:
                    async with client.stream("GET", "https://www.openai.fm/api/generate", params=params, headers=_OPENAI_FM_HEADERS) as r:
                        if r.status_code == 200 and "audio" in (r.headers.get("content-type") or "audio"):
                            async for chunk in r.aiter_bytes(4096):
                                if chunk:
                                    buf.extend(chunk)
                                    yield chunk
                if len(buf) > 512:
                    data = bytes(buf)
                    _MEM_SENTENCE_CACHE[s0_key] = data
                    cached_mp3.write_bytes(data)
                    _trim_audio_cache()
                    return
            else:
                bg_tasks = [asyncio.create_task(_synth_edge_one(s, voice, "tr-TR-AhmetNeural")) for s in sentences[1:]]
                full_buf = bytearray()
                s0_key = _sent_cache_key(voice, sentences[0])
                pre0 = _MEM_SENTENCE_CACHE.get(s0_key)
                if not pre0 and s0_key in _PREWARM_INFLIGHT:
                    pre0 = await _PREWARM_INFLIGHT[s0_key]
                if pre0:
                    full_buf.extend(pre0)
                    yield pre0
                else:
                    params0 = {"input": sentences[0], "prompt": direction, "voice": vname}
                    s0_buf = bytearray()
                    async with httpx.AsyncClient(timeout=14.0) as client:
                        async with client.stream("GET", "https://www.openai.fm/api/generate", params=params0, headers=_OPENAI_FM_HEADERS) as r:
                            if r.status_code == 200 and "audio" in (r.headers.get("content-type") or "audio"):
                                async for chunk in r.aiter_bytes(4096):
                                    if chunk:
                                        s0_buf.extend(chunk)
                                        full_buf.extend(chunk)
                                        yield chunk
                    if len(s0_buf) > 512:
                        _MEM_SENTENCE_CACHE[s0_key] = bytes(s0_buf)
                if len(full_buf) > 512:
                    for t in bg_tasks:
                        seg = await t
                        if seg:
                            full_buf.extend(seg)
                            yield seg
                    cached_mp3.write_bytes(bytes(full_buf))
                    _trim_audio_cache()
                    return
                for t in bg_tasks:
                    t.cancel()
        except Exception:
            pass

    # 1. Fish Audio / GitHub OpenAudio S1 streaming
    if voice.startswith("fish:") and cfg.get("fish_api_key"):
        try:
            headers = {"Authorization": f"Bearer {cfg['fish_api_key'].strip()}", "Content-Type": "application/json"}
            payload = {"text": speech_text, "format": "mp3", "latency": "balanced"}
            ref_id = str(cfg.get("fish_voice_id", "")).strip()
            if ref_id:
                payload["reference_id"] = ref_id
            buf = bytearray()
            async with httpx.AsyncClient(timeout=25.0) as client:
                async with client.stream("POST", "https://api.fish.audio/v1/tts", headers=headers, json=payload) as r:
                    if r.status_code == 200:
                        async for chunk in r.aiter_bytes(4096):
                            if chunk:
                                buf.extend(chunk)
                                yield chunk
            if len(buf) > 256:
                cached_mp3.write_bytes(bytes(buf))
                _trim_audio_cache()
                return
        except Exception:
            pass

    # 2. ElevenLabs Multilingual v2 streaming
    if voice.startswith("elevenlabs:") and cfg.get("elevenlabs_api_key"):
        try:
            vid = cfg.get("elevenlabs_voice_id", "pNInz6obpgDQGcFmaJgB").strip()
            url = f"https://api.elevenlabs.io/v1/text-to-speech/{vid}/stream"
            headers = {"xi-api-key": cfg["elevenlabs_api_key"].strip(), "Content-Type": "application/json"}
            payload = {
                "text": speech_text,
                "model_id": "eleven_multilingual_v2",
                "voice_settings": {"stability": 0.35, "similarity_boost": 0.85, "style": 0.6, "use_speaker_boost": True},
            }
            buf = bytearray()
            async with httpx.AsyncClient(timeout=25.0) as client:
                async with client.stream("POST", url, headers=headers, json=payload) as r:
                    if r.status_code == 200:
                        async for chunk in r.aiter_bytes(4096):
                            if chunk:
                                buf.extend(chunk)
                                yield chunk
            if len(buf) > 256:
                cached_mp3.write_bytes(bytes(buf))
                _trim_audio_cache()
                return
        except Exception:
            pass

    # 3. OpenAI HD TTS streaming
    if voice.startswith("openai:") and cfg.get("openai_api_key"):
        try:
            ov = voice.split(":", 1)[1]
            headers = {"Authorization": f"Bearer {cfg['openai_api_key'].strip()}", "Content-Type": "application/json"}
            payload = {"model": "tts-1-hd", "input": speech_text, "voice": ov, "response_format": "mp3"}
            buf = bytearray()
            async with httpx.AsyncClient(timeout=25.0) as client:
                async with client.stream("POST", "https://api.openai.com/v1/audio/speech", headers=headers, json=payload) as r:
                    if r.status_code == 200:
                        async for chunk in r.aiter_bytes(4096):
                            if chunk:
                                buf.extend(chunk)
                                yield chunk
            if len(buf) > 256:
                cached_mp3.write_bytes(bytes(buf))
                _trim_audio_cache()
                return
        except Exception:
            pass

    # 4. Parallel Sentence-Split Native Turkish Neural Streaming (checks RAM pre-warm first -> 0.01s first byte!)
    edge_voice = _resolve_edge_voice(voice)
    sentences = _split_sentences(speech_text)
    for candidate in (edge_voice, "tr-TR-AhmetNeural", "tr-TR-EmelNeural"):
        try:
            rate, pitch = _voice_prosody(voice)
            if len(sentences) <= 1:
                s0_key = _sent_cache_key(voice, speech_text)
                if s0_key in _PREWARM_INFLIGHT:
                    pre = await _PREWARM_INFLIGHT[s0_key]
                    if pre:
                        yield pre
                        cached_mp3.write_bytes(pre)
                        _trim_audio_cache()
                        return
                comm = edge_tts.Communicate(speech_text, voice=candidate, rate=rate, pitch=pitch)
                buf = bytearray()
                async for chunk in comm.stream():
                    if chunk["type"] == "audio" and chunk["data"]:
                        buf.extend(chunk["data"])
                        yield chunk["data"]
                if len(buf) > 256:
                    data = bytes(buf)
                    _MEM_SENTENCE_CACHE[s0_key] = data
                    cached_mp3.write_bytes(data)
                    _trim_audio_cache()
                    return
            else:
                # Start sentences 2..N in background WHILE yielding sentence 1 from RAM/prewarm or live stream!
                bg_tasks = [asyncio.create_task(_synth_edge_one(s, voice, candidate)) for s in sentences[1:]]
                full_buf = bytearray()
                s0_key = _sent_cache_key(voice, sentences[0])
                pre0 = _MEM_SENTENCE_CACHE.get(s0_key)
                if not pre0 and s0_key in _PREWARM_INFLIGHT:
                    pre0 = await _PREWARM_INFLIGHT[s0_key]
                if pre0:
                    full_buf.extend(pre0)
                    yield pre0
                else:
                    comm0 = edge_tts.Communicate(sentences[0], voice=candidate, rate=rate, pitch=pitch)
                    s0_buf = bytearray()
                    async for chunk in comm0.stream():
                        if chunk["type"] == "audio" and chunk["data"]:
                            s0_buf.extend(chunk["data"])
                            full_buf.extend(chunk["data"])
                            yield chunk["data"]
                    if len(s0_buf) > 256:
                        _MEM_SENTENCE_CACHE[s0_key] = bytes(s0_buf)
                for t in bg_tasks:
                    seg = await t
                    if seg:
                        full_buf.extend(seg)
                        yield seg
                if len(full_buf) > 256:
                    cached_mp3.write_bytes(bytes(full_buf))
                    _trim_audio_cache()
                    return
        except Exception:
            continue


async def synthesize_speech(text: str, voice_override: str | None = None) -> tuple[bytes, str]:
    buf = bytearray()
    async for chunk in stream_speech_chunks(text, voice_override):
        buf.extend(chunk)
    if len(buf) > 256:
        return bytes(buf), "audio/mpeg"

    # Offline last-resort SAPI5 fallback
    speech_text = _clean_for_speech(text)
    wav_path = AUDIO_DIR / f"tts_offline_{uuid.uuid4().hex[:8]}.wav"
    escaped = speech_text.replace("'", "''")
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.Rate = 1; "
        f"$s.SetOutputToWaveFile('{str(wav_path)}'); "
        f"$s.Speak('{escaped}'); "
        "$s.Dispose();"
    )
    try:
        await asyncio.to_thread(
            subprocess.run,
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            timeout=12,
        )
        if wav_path.exists() and wav_path.stat().st_size > 128:
            data = wav_path.read_bytes()
            wav_path.unlink(missing_ok=True)
            return data, "audio/wav"
    except Exception:
        pass
    return b"", "audio/mpeg"


def _trim_audio_cache(max_files: int = 35) -> None:
    try:
        files = sorted(AUDIO_DIR.glob("tts_*"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in files[max_files:]:
            old.unlink(missing_ok=True)
    except Exception:
        pass
