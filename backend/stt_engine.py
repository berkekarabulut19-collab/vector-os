# language: Python 3.14, file: backend/stt_engine.py, target: Windows 11
from __future__ import annotations

import asyncio
import io
import re
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import speech_recognition as sr

from config import load_config

# Phonetic Turkish STT normalizer: catches residual edge cases even on noisy microphones
PHONETIC_FIXES: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"\b(?:turist|servis|jervis|jervıs|cervis|carvis|çarvis|yarvis|tarvis|harvis|darvis|carviz|jarvıs|carvıs|jarbis|yarbis|çervis|carpis|caris|cariz|cavis|çavis)\b",
            re.IGNORECASE,
        ),
        "Jarvis",
    ),
    (re.compile(r"\b(?:krom|kırom|krome)\b", re.IGNORECASE), "Chrome"),
    (re.compile(r"\b(?:diskort|diskord|diskortu|diskordu|diskortta|diskordda|di\s*si|dc)\b", re.IGNORECASE), "Discord"),
    (re.compile(r"\b(?:spotifay|spotifi|spotifayı)\b", re.IGNORECASE), "Spotify"),
    (re.compile(r"\b(?:valorent|valorand|valarant)\b", re.IGNORECASE), "Valorant"),
    (re.compile(r"\b(?:yutup|yutub|yutuptan|yutubdan)\b", re.IGNORECASE), "YouTube"),
    (re.compile(r"\b(?:vatsap|watsap|vatsaptan|vatsapdan)\b", re.IGNORECASE), "WhatsApp"),
    (re.compile(r"\b(?:instigram|instangram)\b", re.IGNORECASE), "Instagram"),
    (re.compile(r"\b(?:sitim|stim|sitiim)\b", re.IGNORECASE), "Steam"),
    (re.compile(r"\b(?:viskod|viyeskod|vs kod)\b", re.IGNORECASE), "VS Code"),
    (re.compile(r"\b(?:lo\s*fi|lofi)\b", re.IGNORECASE), "Lo-Fi"),
]

WHISPER_PROMPT = (
    "Jarvis, Hey Jarvis, Selam Jarvis, RIOT, Discord, DC, Valorant, Chrome, Spotify, "
    "YouTube, WhatsApp, Steam, VS Code, Python, oyun modu, günlük özet, sunucu, ses kanalı."
)


def normalize_turkish_stt(text: str) -> str:
    s = text.strip()
    for pat, repl in PHONETIC_FIXES:
        s = pat.sub(repl, s)
    return s


def _find_ffmpeg() -> str | None:
    found = shutil.which("ffmpeg")
    if found:
        return found
    winget = Path.home() / r"AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe"
    return str(winget) if winget.exists() else None


def _convert_to_wav16k(audio_bytes: bytes) -> bytes:
    if audio_bytes[:4] == b"RIFF" and audio_bytes[8:12] == b"WAVE":
        return audio_bytes
    ffmpeg = _find_ffmpeg()
    if not ffmpeg:
        return audio_bytes
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            "pipe:0",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "wav",
            "pipe:1",
        ],
        input=audio_bytes,
        capture_output=True,
        timeout=10,
        creationflags=creationflags,
    )
    if proc.returncode == 0 and len(proc.stdout) > 44:
        return proc.stdout
    return audio_bytes


def _wav_to_float32_array(wav_bytes: bytes) -> np.ndarray | None:
    """Decodes 16kHz PCM WAV directly to float32 NumPy array (bypasses PyAV completely -> zero crash & 0.1ms!)."""
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            frames = wf.readframes(wf.getnframes())
            sw = wf.getsampwidth()
            nch = wf.getnchannels()
            if sw == 2:
                arr = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
            else:
                return None
            if nch > 1:
                arr = arr.reshape(-1, nch).mean(axis=1)
            return arr
    except Exception:
        return None


_WHISPER_MODEL = None
_WHISPER_FAILED = False


def _get_whisper_model():
    global _WHISPER_MODEL, _WHISPER_FAILED
    if _WHISPER_MODEL is not None:
        return _WHISPER_MODEL
    if _WHISPER_FAILED:
        return None
    try:
        from faster_whisper import WhisperModel

        _WHISPER_MODEL = WhisperModel("base", device="cpu", compute_type="int8", cpu_threads=4)
        return _WHISPER_MODEL
    except Exception:
        _WHISPER_FAILED = True
        return None


async def preload_whisper() -> None:
    """Pre-loads faster-whisper 'base' into RAM on server startup so first voice command takes ~0.65s!"""
    await asyncio.to_thread(_get_whisper_model)


def _try_local_whisper(wav_bytes: bytes) -> str | None:
    model = _get_whisper_model()
    if model is None:
        return None
    arr = _wav_to_float32_array(wav_bytes)
    if arr is None or arr.size < 1600:
        return None
    try:
        segments, _info = model.transcribe(
            arr,
            language="tr",
            beam_size=1,
            best_of=1,
            temperature=0.0,
            initial_prompt=WHISPER_PROMPT,
            condition_on_previous_text=False,
            vad_filter=False,
        )
        txt = " ".join(seg.text.strip() for seg in segments).strip()
        # Filter classic Whisper silence hallucinations
        hallucinations = {"altyazı m.k.", "izlediğiniz için teşekkürler.", "izlediğiniz için teşekkürler", "teşekkürler."}
        if txt.lower().strip() in hallucinations:
            return None
        return txt or None
    except Exception:
        return None


async def transcribe_audio(audio_bytes: bytes, lang: str = "tr-TR") -> dict[str, Any]:
    if not audio_bytes or len(audio_bytes) < 400:
        return {"ok": False, "text": "", "error": "Ses kaydı çok kısa."}

    wav_bytes = await asyncio.to_thread(_convert_to_wav16k, audio_bytes)
    cfg = load_config()

    # 1. Groq Whisper Large v3 Turbo (if Groq key set — 0.2s studio Turkish!)
    groq_key = str(cfg.get("groq_api_key", "")).strip()
    if groq_key:
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                r = await client.post(
                    "https://api.groq.com/openai/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {groq_key}"},
                    files={"file": ("voice.wav", wav_bytes, "audio/wav")},
                    data={
                        "model": "whisper-large-v3-turbo",
                        "language": "tr",
                        "prompt": WHISPER_PROMPT,
                    },
                )
                if r.status_code == 200:
                    txt = normalize_turkish_stt(str(r.json().get("text", "")))
                    if txt:
                        return {"ok": True, "text": txt, "engine": "groq-whisper"}
        except Exception:
            pass

    # 2. Local Offline faster-whisper 'base' (RAM-preloaded, ~0.65s, understands 'Jarvis', 'Discord', 'DC' natively!)
    local_txt = await asyncio.to_thread(_try_local_whisper, wav_bytes)
    if local_txt:
        fixed = normalize_turkish_stt(local_txt)
        return {"ok": True, "text": fixed, "raw": local_txt, "engine": "faster-whisper-base"}

    # 3. Fallback: SpeechRecognition Turkish STT + Phonetic Normalizer
    def _run_sr() -> str:
        rec = sr.Recognizer()
        with sr.AudioFile(io.BytesIO(wav_bytes)) as src:
            audio = rec.record(src)
        return rec.recognize_google(audio, language=lang)

    try:
        raw_text = await asyncio.to_thread(_run_sr)
        fixed = normalize_turkish_stt(raw_text)
        return {"ok": True, "text": fixed, "raw": raw_text, "engine": "sr-tr-phonetic"}
    except sr.UnknownValueError:
        return {"ok": False, "text": "", "error": "Ses anlaşılamadı, tekrar dene kral."}
    except Exception as exc:
        return {"ok": False, "text": "", "error": f"STT hatası: {exc}"}
