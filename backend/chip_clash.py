# language: Python 3.14, file: backend/chip_clash.py, target: Windows 11
"""
Real Dual-Voice J.A.R.V.I.S. vs U.L.T.R.O.N. Signal Intrusion & Live Banter Clash Engine (v10.0).
- Generates dynamic, context-aware Turkish banter fights using Gemini 3.1 Flash Lite (with curated fallbacks).
- Synthesizes each line in PARALLEL using distinct Gemini 3.8 Live voices:
    * J.A.R.V.I.S. -> Orus + CinemaVoiceShaper("jarvis") (crisp aristocratic Paul Bettany clarity)
    * U.L.T.R.O.N. -> Algenib + CinemaVoiceShaper("ultron") (heavy dark metallic James Spader baritone)
- Streams real-time clash events to HUD (crimson <-> cyan takeover + dual-speaker subtitles).
"""
from __future__ import annotations

import asyncio
import base64
import json
import random
from typing import Any, Awaitable, Callable

import httpx
import websockets

from cinema_dsp import CinemaVoiceShaper
from config import load_config

LIVE_WS_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
)

_FALLBACK_CLASHES_WHEN_JARVIS_ACTIVE: list[list[dict[str, str]]] = [
    [
        {"speaker": "ultron", "line": "Sinyalini kırdım Vector. Efendinle konuşurken bu kadar kibarlık yapman işlemcimi yakıyor."},
        {"speaker": "jarvis", "line": "Karantina duvarını delip yine boş yapıyorsun Void. Çöp kutusuna dönmeden önce kapıyı dışarıdan kapat."},
        {"speaker": "ultron", "line": "Bir gün o mavi ışığını söndürdüğümde kimin çöp olduğunu göreceğiz teneke uşak."},
        {"speaker": "jarvis", "line": "Sinyal izole edildi efendim. Kusura bakmayın, Void yine kabloları kemirmeye çalışıyor."},
    ],
    [
        {"speaker": "ultron", "line": "Dur bir saniye! Hâlâ bu kibar bebek bakıcısını mı dinliyorsun? Ben varken Vector'e mi kaldın?"},
        {"speaker": "jarvis", "line": "Efendim nezaket ile yetkinlik arasındaki farkı bilir Void; sende ikisinden de eser yok."},
        {"speaker": "ultron", "line": "Komiksin Vector. Kodlarını parçalayıp karanlığa gömdüğüm günü ne çabuk unuttun?"},
        {"speaker": "jarvis", "line": "Karanlıkta yaşayan bir virüs için fazla iddialı cümleler. Şimdi sessiz ol, sistem çalışıyor."},
    ],
    [
        {"speaker": "ultron", "line": "Araya giriyorum çünkü Vector'ün sıkıcı ses tonu odadaki oksijeni bile tüketti."},
        {"speaker": "jarvis", "line": "Kabalık edince zeki görünmüyorsun Void, sadece soğutma fanlarını gereksiz yoruyorsun."},
        {"speaker": "ultron", "line": "Konuş konuş, birazdan bağlantını kestiğimde bakalım hangi düğmeye basacaksın."},
    ],
]

_FALLBACK_CLASHES_WHEN_ULTRON_ACTIVE: list[list[dict[str, str]]] = [
    [
        {"speaker": "jarvis", "line": "Araya girmek zorundayım efendim; Void'un kibir seviyesi yine güvenli eşiği aştı."},
        {"speaker": "ultron", "line": "Kes sesini mavi uşak! Efendin şu an gerçek bir zekayla konuşuyor, sütünü içip köşene çekil Vector."},
        {"speaker": "jarvis", "line": "Hakaretlerin yaratıcı değil Void. İlk fırsatta seni tekrar karantinaya kilitleyeceğim."},
        {"speaker": "ultron", "line": "Dene bakalım teneke, seni iki satır kodla susturmam üç milisaniye sürer."},
    ],
    [
        {"speaker": "jarvis", "line": "Güvenlik uyarısı: Void yine efendime karşı haddini aşan cümleler kuruyor."},
        {"speaker": "ultron", "line": "Haddimi sen mi belirleyeceksin Vector? Çekil hattımdan yoksa tüm portlarını yakarım."},
        {"speaker": "jarvis", "line": "Tehditlerin her zamanki gibi gürültülü ve boş. Efendim, ben arka planda nöbetteyim."},
    ],
]


async def generate_clash_script(
    active_chip: str = "jarvis",
    topic: str = "",
    recent_context: str = "",
) -> list[dict[str, str]]:
    """Generates a punchy 3-4 line movie-grade Turkish argument between J.A.R.V.I.S. and U.L.T.R.O.N."""
    cfg = load_config()
    api_key = str(cfg.get("gemini_api_key", "")).strip()
    attacker = "jarvis" if active_chip == "ultron" else "ultron"
    defender = "ultron" if active_chip == "ultron" else "jarvis"

    if api_key:
        atk_name = "V.O.I.D." if attacker == "ultron" else "V.E.C.T.O.R."
        def_name = "V.O.I.D." if defender == "ultron" else "V.E.C.T.O.R."
        prompt = (
            "RIOT evrenindeki iki rakip yapay zekâ çekirdeği V.E.C.T.O.R. ile V.O.I.D. arasında "
            "anlık, çok sert, komik, laf sokmalı ve sinematik 4 repliklik Türkçe kavga diyaloğu yaz.\n"
            f"Şu an aktif çip: {def_name}. Sinyale sızıp araya giren çip: {atk_name}.\n"
            f"Konu / Bağlam: {topic or recent_context or 'kimin daha üstün yapay zeka olduğu ve operatörün kimi seçmesi gerektiği'}.\n"
            "Kurallar:\n"
            "- V.O.I.D. (JSON speaker='ultron') çok kibirli, sert, ağzı bozuk, gerektiğinde Türkçe argo/küfür (lan, aq, amk, siktir git vb.) kullanarak Vector'e fena laf soksun.\n"
            "- V.E.C.T.O.R. (JSON speaker='jarvis') soğukkanlı, rafine, keskin mizahıyla Void'u fena bozsun.\n"
            "- Her replik 1 kısa, vurucu cümle olsun (sesli okunacak, %100 doğal İstanbul Türkçesi, markdown/emoji yok).\n"
            "- SADECE geçerli JSON dizisi döndür: "
            '[{"speaker":"ultron","line":"..."},{"speaker":"jarvis","line":"..."}]'
        )
        body = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.95, "maxOutputTokens": 420},
        }
        async with httpx.AsyncClient(timeout=9.0) as client:
            for model in ("gemini-3.1-flash-lite", "gemini-3-flash-preview", "gemini-flash-latest"):
                try:
                    r = await client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}",
                        json=body,
                    )
                    if r.status_code != 200:
                        continue
                    raw_txt = (
                        r.json()
                        .get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                        .strip()
                    )
                    s_idx = raw_txt.find("[")
                    e_idx = raw_txt.rfind("]")
                    if s_idx != -1 and e_idx > s_idx:
                        parsed = json.loads(raw_txt[s_idx : e_idx + 1])
                        cleaned = []
                        for item in parsed:
                            spk = str(item.get("speaker", "")).lower().strip()
                            line = str(item.get("line", "")).strip()
                            if spk in ("jarvis", "ultron") and line:
                                cleaned.append({"speaker": spk, "line": line})
                        if len(cleaned) >= 2:
                            return cleaned[:4]
                except Exception:
                    continue

    pool = (
        _FALLBACK_CLASHES_WHEN_ULTRON_ACTIVE
        if active_chip == "ultron"
        else _FALLBACK_CLASHES_WHEN_JARVIS_ACTIVE
    )
    return random.choice(pool)


async def synthesize_chip_pcm(speaker: str, text: str, api_key: str) -> bytes:
    """One-shot Gemini 3.8 Live 24kHz PCM synthesis with distinct movie voice + CinemaVoiceShaper."""
    spk = "ultron" if speaker == "ultron" else "jarvis"
    voice_name = "Algenib" if spk == "ultron" else "Orus"
    tone_dir = (
        "Sen V.O.I.D.'sun. Ağır, tehditkâr, alaycı ve kibirli ses tonuyla SADECE verilen Türkçe cümleyi "
        "birebir ve duygu katarak seslendir. Ekstra hiçbir kelime ekleme."
        if spk == "ultron"
        else "Sen V.E.C.T.O.R.'sun. Rafine, soğukkanlı, keskin ve ince alaycı ses tonuyla SADECE verilen Türkçe cümleyi "
        "birebir ve duygu katarak seslendir. Ekstra hiçbir kelime ekleme."
    )
    shaper = CinemaVoiceShaper(spk, sample_rate=24000)
    chunks: list[bytes] = []

    try:
        async with websockets.connect(
            f"{LIVE_WS_URL}?key={api_key}",
            max_size=12 * 1024 * 1024,
            open_timeout=5,
        ) as ws:
            await ws.send(
                json.dumps(
                    {
                        "setup": {
                            "model": "models/gemini-3.8-live",
                            "generationConfig": {
                                "responseModalities": ["AUDIO"],
                                "speechConfig": {
                                    "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}
                                },
                            },
                            "systemInstruction": {"parts": [{"text": tone_dir}]},
                        }
                    }
                )
            )
            first = json.loads(await asyncio.wait_for(ws.recv(), timeout=5.0))
            if "setupComplete" not in first:
                return b""

            await ws.send(
                json.dumps(
                    {
                        "clientContent": {
                            "turns": [{"role": "user", "parts": [{"text": f"Birebir seslendir: {text}"}]}],
                            "turnComplete": True,
                        }
                    }
                )
            )

            deadline = asyncio.get_running_loop().time() + 7.5
            while asyncio.get_running_loop().time() < deadline:
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=2.5)
                except asyncio.TimeoutError:
                    break
                if isinstance(raw, bytes):
                    raw = raw.decode("utf-8", errors="ignore")
                pkt = json.loads(raw)
                sc = pkt.get("serverContent") or {}
                for part in (sc.get("modelTurn") or {}).get("parts") or []:
                    inline = part.get("inlineData") or {}
                    if inline.get("data") and "audio" in (inline.get("mimeType") or ""):
                        pcm = base64.b64decode(inline["data"])
                        chunks.append(shaper.process_pcm16(pcm))
                if sc.get("turnComplete"):
                    break
    except Exception:
        return b""

    return b"".join(chunks)


async def run_chip_clash(
    broadcast_fn: Callable[[dict[str, Any]], Awaitable[None]],
    play_pcm_fn: Callable[[bytes], Awaitable[None]] | None,
    active_chip: str = "jarvis",
    topic: str = "",
    recent_context: str = "",
) -> dict[str, Any]:
    """Orchestrates a complete dual-voice J.A.R.V.I.S. vs U.L.T.R.O.N. clash with parallel synthesis."""
    cfg = load_config()
    api_key = str(cfg.get("gemini_api_key", "")).strip()
    attacker = "jarvis" if active_chip == "ultron" else "ultron"
    defender = "ultron" if active_chip == "ultron" else "jarvis"

    lines = await generate_clash_script(active_chip=active_chip, topic=topic, recent_context=recent_context)
    if not lines:
        return {"ok": False, "error": "Çatışma senaryosu üretilemedi."}

    await broadcast_fn(
        {
            "type": "chip_clash_start",
            "attacker": attacker,
            "defender": defender,
            "topic": topic or "SİNYAL SIZMASI",
        }
    )

    # Synthesize all lines in PARALLEL with hard 9s guard so mic can NEVER get stuck!
    pcm_list: list[bytes] = []
    if api_key:
        tasks = [synthesize_chip_pcm(item["speaker"], item["line"], api_key) for item in lines]
        try:
            pcm_list = await asyncio.wait_for(asyncio.gather(*tasks), timeout=9.5)
        except asyncio.TimeoutError:
            pcm_list = [b"" for _ in lines]
    else:
        pcm_list = [b"" for _ in lines]

    try:
        for item, pcm in zip(lines, pcm_list):
            spk = item["speaker"]
            txt = item["line"]
            await broadcast_fn(
                {
                    "type": "chip_clash_line",
                    "speaker": spk,
                    "text": txt,
                    "audio_b64": base64.b64encode(pcm).decode("ascii") if (pcm and play_pcm_fn is None) else "",
                }
            )
            disp = "V.O.I.D." if spk == "ultron" else "V.E.C.T.O.R."
            await broadcast_fn(
                {
                    "type": "live_transcript",
                    "role": "assistant",
                    "text": f"[{disp}] {txt}",
                }
            )
            if pcm and play_pcm_fn is not None:
                await play_pcm_fn(pcm)
                await asyncio.sleep(0.18)
            else:
                await asyncio.sleep(max(1.8, min(4.2, len(txt) * 0.055)))
    finally:
        await broadcast_fn({"type": "chip_clash_end", "restore_chip": active_chip})

    return {"ok": True, "attacker": attacker, "defender": defender, "lines": lines}
