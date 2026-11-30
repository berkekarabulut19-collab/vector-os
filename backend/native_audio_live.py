# language: Python 3.14, file: backend/native_audio_live.py, target: Windows 11
"""
Studio-Crystal Hardware PortAudio (sounddevice) <-> Google Gemini 3.8 Live Bidirectional Audio Engine.
- Zero artificial distortion, zero pitch warping, zero metallic glitches: 100% pure 24kHz Gemini 3.8 Live voices
  (J.A.R.V.I.S. = Charon | F.R.I.D.A.Y. = Aoede | U.L.T.R.O.N. = Algenib deep villain baritone).
- Real-time PortAudio OutputStream callback ring-buffer (continuous sample flow, zero chunk-boundary clicks!).
- Direct 16kHz mono hardware mic capture + automatic live webcam frame pushing when PC camera is active.
"""
from __future__ import annotations

import asyncio
import base64
import json
import queue
import random
import threading
import time
from typing import Any, Awaitable, Callable

import numpy as np
import sounddevice as sd
import websockets

from camera_stream import camera_manager
from chip_clash import run_chip_clash
from cinema_dsp import CinemaVoiceShaper
from config import load_config, save_config
from gemini_live import LIVE_MODELS, LIVE_WS_URL, _normalize_browser_url, analyze_screen_vision, get_unique_live_tools
from persona_prompts import build_cinematic_system_instruction
from screen_stream import capture_jpeg_frame_info
from system_tools import execute_tool

IN_RATE = 16000
SRC_OUT_RATE = 24000
IN_BLOCK = 1024  # 64ms low-latency capture frames


class NativeAudioLiveEngine:
    def __init__(self, broadcast_fn: Callable[[dict[str, Any]], Awaitable[None]]) -> None:
        self._broadcast = broadcast_fn
        self._task: asyncio.Task[None] | None = None
        self._stop_evt = asyncio.Event()
        self._gws: Any = None
        self._used_model: str = ""
        self._chip: str = "jarvis"
        self._voice: str = "Orus"
        self._running: bool = False
        self._mic_muted: bool = False
        self._is_speaking: bool = False
        self._last_audio_out_ts: float = 0.0
        self._mic_level: float = 0.0
        self._shaper: CinemaVoiceShaper = CinemaVoiceShaper("jarvis", sample_rate=SRC_OUT_RATE)
        self._clash_active: bool = False
        self._auto_clash_enabled: bool = False
        self._sleep_locked: bool = False
        self._turns_since_clash: int = 0
        self._last_clash_ts: float = 0.0
        self._last_chat_context: str = ""
        self._turn_used_tool: bool = False
        self._out_q: queue.Queue[bytes] = queue.Queue(maxsize=400)
        self._in_q: asyncio.Queue[bytes] | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._out_stream: sd.RawOutputStream | None = None
        self._in_stream: sd.InputStream | None = None
        self._play_thread: threading.Thread | None = None
        self._play_stop = threading.Event()
        self._status_msg: str = ""

    @property
    def running(self) -> bool:
        return self._running

    def status(self) -> dict[str, Any]:
        return {
            "ok": True,
            "running": self._running,
            "muted": self._mic_muted,
            "speaking": self._is_speaking,
            "model": self._used_model,
            "chip": self._chip,
            "voice": self._voice,
            "mic_level": round(self._mic_level, 3),
            "status": self._status_msg,
            "auto_clash": self._auto_clash_enabled,
            "clash_active": self._clash_active,
            "sleep_locked": self._sleep_locked,
        }

    def set_auto_clash(self, enabled: bool) -> dict[str, Any]:
        self._auto_clash_enabled = bool(enabled)
        return self.status()

    async def set_sleep_locked(self, locked: bool) -> dict[str, Any]:
        self._sleep_locked = bool(locked)
        if self._sleep_locked:
            self._clear_playback()
            self._clash_active = False
        await self._broadcast({"type": "sleep_lock", "locked": self._sleep_locked})
        return self.status()

    async def play_pcm_blocking(self, pcm_bytes: bytes) -> None:
        if not pcm_bytes:
            return
        dur_sec = min(10.0, len(pcm_bytes) / float(SRC_OUT_RATE * 2))
        if self._out_stream is not None and not self._play_stop.is_set():
            step = 3840  # 80ms smooth frames
            for i in range(0, len(pcm_bytes), step):
                if not self._clash_active:
                    break
                chunk = pcm_bytes[i : i + step]
                self._last_audio_out_ts = time.monotonic()
                self._is_speaking = True
                try:
                    self._out_q.put_nowait(chunk)
                except queue.Full:
                    await asyncio.sleep(0.04)
                    try:
                        self._out_q.put_nowait(chunk)
                    except queue.Full:
                        pass
            await asyncio.sleep(dur_sec + 0.1)
            self._is_speaking = False
        else:
            def _play_direct() -> None:
                with sd.RawOutputStream(
                    samplerate=SRC_OUT_RATE,
                    channels=1,
                    dtype="int16",
                    blocksize=0,
                    latency=0.06,
                ) as st:
                    st.write(pcm_bytes)
            await asyncio.to_thread(_play_direct)

    async def trigger_clash(self, topic: str = "", recent_context: str = "") -> dict[str, Any]:
        if self._clash_active:
            return {"ok": False, "error": "Çatışma zaten devam ediyor."}
        self._clash_active = True
        self._turns_since_clash = 0
        self._last_clash_ts = time.monotonic()
        prev_muted = self._mic_muted
        self._mic_muted = True
        self._clear_playback()
        try:
            cfg = load_config()
            active = str(cfg.get("chip_mode", self._chip or "jarvis")).lower()
            if active == "friday":
                active = "jarvis"
            return await asyncio.wait_for(
                run_chip_clash(
                    broadcast_fn=self._broadcast,
                    play_pcm_fn=self.play_pcm_blocking,
                    active_chip=active,
                    topic=topic,
                    recent_context=recent_context or self._last_chat_context,
                ),
                timeout=26.0,
            )
        except asyncio.TimeoutError:
            await self._broadcast({"type": "chip_clash_end", "restore_chip": self._chip})
            return {"ok": False, "error": "Çatışma zaman aşımına uğradı, mikrofon geri açıldı."}
        finally:
            self._clash_active = False
            self._is_speaking = False
            self._mic_muted = prev_muted
            await self._broadcast(
                {
                    "type": "native_live_state",
                    "running": self._running,
                    "muted": self._mic_muted,
                    "state": "listening" if self._running else "idle",
                }
            )

    async def trigger_council(self, topic: str = "") -> dict[str, Any]:
        if self._clash_active:
            return {"ok": False, "error": "Konsey veya çatışma zaten aktif."}
        self._clash_active = True
        prev_muted = self._mic_muted
        self._mic_muted = True
        self._clear_playback()
        try:
            import singularity_engine
            return await asyncio.wait_for(
                singularity_engine.run_triple_council(
                    topic=topic,
                    broadcast_fn=self._broadcast,
                    play_pcm_fn=self.play_pcm_blocking,
                ),
                timeout=30.0,
            )
        except asyncio.TimeoutError:
            await self._broadcast({"type": "chip_clash_end", "restore_chip": self._chip})
            return {"ok": False, "error": "Konsey zaman aşımına uğradı."}
        finally:
            self._clash_active = False
            self._is_speaking = False
            self._mic_muted = prev_muted
            await self._broadcast(
                {
                    "type": "native_live_state",
                    "running": self._running,
                    "muted": self._mic_muted,
                    "state": "listening" if self._running else "idle",
                }
            )

    async def start(self, announce: bool = False) -> dict[str, Any]:
        if self._running:
            return self.status()
        cfg = load_config()
        api_key = str(cfg.get("gemini_api_key", "")).strip()
        if not api_key:
            return {"ok": False, "error": "Gemini API anahtarı gerekli."}

        self._stop_evt = asyncio.Event()
        self._loop = asyncio.get_running_loop()
        self._in_q = asyncio.Queue(maxsize=80)
        self._running = True
        self._mic_muted = False
        self._status_msg = "Bağlanıyor..."
        self._task = asyncio.create_task(self._run_session(announce=announce))
        return self.status()

    async def stop(self) -> dict[str, Any]:
        self._stop_evt.set()
        self._running = False
        self._is_speaking = False
        self._mic_level = 0.0
        self._stop_audio_io()
        if self._gws:
            try:
                await self._gws.close()
            except Exception:
                pass
            self._gws = None
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass
        self._task = None
        self._status_msg = ""
        await self._broadcast({"type": "native_live_state", "running": False, "state": "idle"})
        return self.status()

    async def restart_for_chip(self, announce: bool = True) -> dict[str, Any]:
        was_running = self._running
        if was_running:
            await self.stop()
            await asyncio.sleep(0.2)
            return await self.start(announce=announce)
        return self.status()

    def set_muted(self, muted: bool) -> dict[str, Any]:
        self._mic_muted = bool(muted)
        if not self._mic_muted:
            # Force-unlock any stuck clash/speaking lock when user manually unmutes mic!
            self._clash_active = False
            self._is_speaking = False
        return self.status()

    async def send_text(self, text: str) -> dict[str, Any]:
        if not self._running or not self._gws:
            await self.start(announce=False)
            for _ in range(30):
                if self._gws:
                    break
                await asyncio.sleep(0.15)
        if not self._gws:
            return {"ok": False, "error": "Canlı oturum henüz bağlanmadı."}
        try:
            await self._gws.send(
                json.dumps(
                    {
                        "clientContent": {
                            "turns": [{"role": "user", "parts": [{"text": text.strip()}]}],
                            "turnComplete": True,
                        }
                    }
                )
            )
            await self._broadcast({"type": "live_transcript", "role": "user", "text": text.strip()})
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    async def send_image_frame(self, b64_jpeg: str | None = None) -> dict[str, Any]:
        if not self._running or not self._gws:
            return {"ok": False, "error": "Canlı oturum kapalı."}
        data = b64_jpeg
        if not data:
            jpg, _w, _h, is_real = await asyncio.to_thread(capture_jpeg_frame_info, 0.55, 62, 1)
            if not jpg or not is_real:
                return {"ok": False, "error": "Ekran yakalanamadı."}
            data = base64.b64encode(jpg).decode("ascii")
        try:
            await self._gws.send(
                json.dumps(
                    {
                        "clientContent": {
                            "turns": [
                                {
                                    "role": "user",
                                    "parts": [{"inlineData": {"mimeType": "image/jpeg", "data": data}}],
                                }
                            ],
                            "turnComplete": False,
                        }
                    }
                )
            )
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def _clear_playback(self) -> None:
        while not self._out_q.empty():
            try:
                self._out_q.get_nowait()
            except Exception:
                break
        self._is_speaking = False

    def _start_audio_io(self) -> None:
        self._play_stop.clear()
        # PURE 24000Hz int16 RawOutputStream with PortAudio native optimal buffering (blocksize=0) —
        # ZERO manual resampling, ZERO pitch warping, ZERO MME low-latency crackles!
        self._out_stream = sd.RawOutputStream(
            samplerate=SRC_OUT_RATE,
            channels=1,
            dtype="int16",
            blocksize=0,
            latency=0.06,
        )
        self._out_stream.start()

        def _playback_worker() -> None:
            while not self._play_stop.is_set():
                try:
                    chunk = self._out_q.get(timeout=0.08)
                except queue.Empty:
                    if self._is_speaking and (time.monotonic() - self._last_audio_out_ts) > 0.35:
                        self._is_speaking = False
                        if self._loop:
                            asyncio.run_coroutine_threadsafe(
                                self._broadcast({"type": "state", "state": "listening"}),
                                self._loop,
                            )
                    continue
                if self._out_stream and chunk:
                    try:
                        self._out_stream.write(chunk)
                    except Exception:
                        pass

        self._play_thread = threading.Thread(target=_playback_worker, daemon=True)
        self._play_thread.start()

        gate_state = {
            "noise_floor": 0.008,
            "hold_until": 0.0,
            "consec_hits": 0,
            "prev_pcm": bytes(IN_BLOCK * 2),
        }

        def _mic_cb(indata, _frames, _time_info, _status) -> None:
            if self._stop_evt.is_set() or self._mic_muted or not self._loop or not self._in_q:
                self._mic_level = 0.0
                return
            arr = indata[:, 0].astype(np.float32)
            # Remove DC hum offset + balanced 1.65x gain (zero background fan/keyboard over-amplification!)
            arr = arr - float(np.mean(arr))
            arr = np.clip(arr * 1.65, -1.0, 1.0)
            rms = float(np.sqrt(np.mean(arr * arr)))

            now_t = time.monotonic()
            # Safety watchdog: never let speaking flag stay stuck if no audio arrived for >2.0s
            if self._is_speaking and (now_t - self._last_audio_out_ts) > 2.0:
                self._is_speaking = False

            # Adaptive Studio Noise Gate: learns room/fan floor dynamically & ignores single-frame clicks!
            nf = gate_state["noise_floor"]
            thresh = max(0.058, nf * 3.8) if self._is_speaking else max(0.025, nf * 2.7)
            if rms >= thresh:
                gate_state["consec_hits"] += 1
                if gate_state["consec_hits"] >= 2:
                    gate_state["hold_until"] = now_t + 0.45
            else:
                gate_state["consec_hits"] = 0
                if not self._is_speaking and now_t > gate_state["hold_until"]:
                    gate_state["noise_floor"] = min(0.035, max(0.003, nf * 0.96 + rms * 0.04))

            gate_open = now_t <= gate_state["hold_until"]
            self._mic_level = min(1.0, rms * 9.0) if gate_open else 0.0
            pcm_bytes = (arr * 32767.0).astype(np.int16).tobytes() if gate_open else bytes(len(arr) * 2)

            def _enqueue() -> None:
                if self._in_q is None:
                    return
                if self._in_q.full():
                    try:
                        self._in_q.get_nowait()
                    except Exception:
                        pass
                try:
                    self._in_q.put_nowait(pcm_bytes)
                except Exception:
                    pass

            self._loop.call_soon_threadsafe(_enqueue)

        self._in_stream = sd.InputStream(
            samplerate=IN_RATE,
            channels=1,
            dtype="float32",
            blocksize=IN_BLOCK,
            callback=_mic_cb,
        )
        self._in_stream.start()

    def _stop_audio_io(self) -> None:
        self._play_stop.set()
        self._clear_playback()
        if self._in_stream:
            try:
                self._in_stream.stop()
                self._in_stream.close()
            except Exception:
                pass
            self._in_stream = None
        if self._out_stream:
            try:
                self._out_stream.stop()
                self._out_stream.close()
            except Exception:
                pass
            self._out_stream = None

    async def _run_session(self, announce: bool = False) -> None:
        cfg = load_config()
        api_key = str(cfg.get("gemini_api_key", "")).strip()
        self._chip = str(cfg.get("chip_mode", "jarvis")).lower()
        if self._chip == "friday":
            self._voice = "Aoede"
        elif self._chip == "ultron":
            self._voice = "Algenib"
        else:
            # Paul Bettany crisp aristocratic clarity (distinct from Ultron's deep Algenib!)
            custom_v = str(cfg.get("gemini_live_voice", "") or "").strip()
            self._voice = custom_v if (custom_v and custom_v not in ("Charon", "Algenib")) else "Orus"
        self._shaper.configure(self._chip)

        sys_text = build_cinematic_system_instruction(cfg)
        gws = None
        last_err = ""

        for model_name in LIVE_MODELS:
            try:
                gws = await websockets.connect(
                    f"{LIVE_WS_URL}?key={api_key}",
                    max_size=12 * 1024 * 1024,
                    open_timeout=10,
                )
                setup_msg = {
                    "setup": {
                        "model": model_name,
                        "generationConfig": {
                            "responseModalities": ["AUDIO"],
                            "speechConfig": {
                                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": self._voice}}
                            },
                        },
                        "realtimeInputConfig": {
                            "automaticActivityDetection": {
                                "disabled": False,
                                "prefixPaddingMs": 120,
                                "silenceDurationMs": 520,
                            }
                        },
                        "systemInstruction": {"parts": [{"text": sys_text}]},
                        "inputAudioTranscription": {},
                        "outputAudioTranscription": {},
                        "tools": [{"functionDeclarations": get_unique_live_tools()}],
                    }
                }
                await gws.send(json.dumps(setup_msg))
                first = json.loads(await asyncio.wait_for(gws.recv(), timeout=10.0))
                if "setupComplete" in first:
                    self._used_model = model_name
                    break
                await gws.close()
                gws = None
                last_err = str(first)[:160]
            except Exception as exc:
                last_err = str(exc)[:160]
                if gws:
                    try:
                        await gws.close()
                    except Exception:
                        pass
                    gws = None

        if not gws:
            self._running = False
            self._status_msg = f"Bağlantı hatası: {last_err}"
            await self._broadcast({"type": "native_live_error", "message": self._status_msg})
            return

        self._gws = gws
        try:
            self._start_audio_io()
        except Exception as exc:
            self._running = False
            self._status_msg = f"Ses donanımı hatası: {exc}"
            await self._broadcast({"type": "native_live_error", "message": self._status_msg})
            try:
                await gws.close()
            except Exception:
                pass
            self._gws = None
            return

        self._status_msg = f"SAF STÜDYO SES • {self._chip.upper()} ({self._voice})"
        await self._broadcast(
            {
                "type": "native_live_state",
                "running": True,
                "state": "listening",
                "chip": self._chip,
                "voice": self._voice,
                "model": self._used_model,
                "status": self._status_msg,
            }
        )

        if announce:
            try:
                await gws.send(
                    json.dumps(
                        {
                            "clientContent": {
                                "turns": [
                                    {
                                        "role": "user",
                                        "parts": [
                                            {
                                                "text": "Çip yeni takıldı; kendi karakterinle tek kısa, havalı cümleyle hazır olduğunu bildir."
                                            }
                                        ],
                                    }
                                ],
                                "turnComplete": True,
                            }
                        }
                    )
                )
            except Exception:
                pass

        async def _send_mic_loop() -> None:
            last_lvl_push = 0.0
            last_cam_push = 0.0
            is_v3 = "gemini-3" in self._used_model
            while not self._stop_evt.is_set():
                assert self._in_q is not None
                pcm = await self._in_q.get()
                b64 = base64.b64encode(pcm).decode("ascii")
                if is_v3:
                    pkt = {"realtimeInput": {"audio": {"mimeType": "audio/pcm;rate=16000", "data": b64}}}
                else:
                    pkt = {"realtimeInput": {"mediaChunks": [{"mimeType": "audio/pcm;rate=16000", "data": b64}]}}
                await gws.send(json.dumps(pkt))
                now_t = time.monotonic()
                if now_t - last_lvl_push > 0.09:
                    last_lvl_push = now_t
                    await self._broadcast({"type": "live_mic_level", "level": round(self._mic_level, 3)})
                # Automatically stream live hardware webcam frames when PC camera is ON!
                if camera_manager.is_running() and (now_t - last_cam_push > 2.2):
                    jpg = camera_manager.get_latest_jpeg()
                    if jpg:
                        last_cam_push = now_t
                        await gws.send(
                            json.dumps(
                                {
                                    "clientContent": {
                                        "turns": [
                                            {
                                                "role": "user",
                                                "parts": [
                                                    {
                                                        "inlineData": {
                                                            "mimeType": "image/jpeg",
                                                            "data": base64.b64encode(jpg).decode("ascii"),
                                                        }
                                                    }
                                                ],
                                            }
                                        ],
                                        "turnComplete": False,
                                    }
                                }
                            )
                        )

        async def _recv_loop() -> None:
            in_buf = ""
            out_buf = ""
            async for raw in gws:
                if self._stop_evt.is_set():
                    break
                if isinstance(raw, bytes):
                    raw = raw.decode("utf-8", errors="ignore")
                pkt = json.loads(raw)

                sc = pkt.get("serverContent")
                if sc:
                    if sc.get("interrupted"):
                        self._clear_playback()
                        await self._broadcast({"type": "state", "state": "listening"})

                    in_tr = (sc.get("inputTranscription") or {}).get("text")
                    if in_tr:
                        in_buf += in_tr
                        low_in = in_buf.lower()
                        wake_names = ("vector", "vektör", "void", "nova", "jarvis", "ultron", "friday")
                        sleep_cmds = ("sus", "sessiz ol", "uyku modu", "kapa çeneni", "konuşma")
                        if not self._sleep_locked and any(n in low_in for n in wake_names) and any(s in low_in for s in sleep_cmds):
                            self._sleep_locked = True
                            self._clear_playback()
                            await self._broadcast({"type": "sleep_lock", "locked": True})
                        elif self._sleep_locked and any(n in low_in for n in wake_names) and not any(s in low_in for s in sleep_cmds):
                            self._sleep_locked = False
                            await self._broadcast({"type": "sleep_lock", "locked": False})
                        await self._broadcast({"type": "live_subtitle", "role": "user", "text": in_buf.strip()})

                    out_tr = (sc.get("outputTranscription") or {}).get("text")
                    if out_tr and not self._sleep_locked:
                        out_buf += out_tr
                        await self._broadcast({"type": "live_subtitle", "role": "assistant", "text": out_buf.strip()})

                    mt = sc.get("modelTurn") or {}
                    for part in mt.get("parts") or []:
                        inline = part.get("inlineData") or {}
                        if inline.get("data") and "audio" in (inline.get("mimeType") or ""):
                            if self._sleep_locked:
                                continue
                            pcm_out = self._shaper.process_pcm16(base64.b64decode(inline["data"]))
                            if not self._is_speaking:
                                self._is_speaking = True
                                await self._broadcast({"type": "state", "state": "speaking"})
                            self._last_audio_out_ts = time.monotonic()
                            try:
                                self._out_q.put_nowait(pcm_out)
                            except queue.Full:
                                pass

                    if sc.get("turnComplete"):
                        last_u = in_buf.strip()
                        last_a = out_buf.strip()
                        if last_u:
                            await self._broadcast({"type": "live_transcript", "role": "user", "text": last_u})
                            in_buf = ""
                        if last_a:
                            await self._broadcast({"type": "live_transcript", "role": "assistant", "text": last_a})
                            out_buf = ""
                        if last_u or last_a:
                            self._last_chat_context = f"Kullanıcı: {last_u} | {self._chip.upper()}: {last_a}"[:220]
                            if not self._turn_used_tool and self._chip in ("jarvis", "ultron"):
                                self._turns_since_clash += 1
                                elapsed = time.monotonic() - self._last_clash_ts
                                if (
                                    self._auto_clash_enabled
                                    and not self._clash_active
                                    and self._turns_since_clash >= 4
                                    and elapsed >= 75.0
                                    and random.random() < 0.35
                                ):
                                    ctx_snap = self._last_chat_context
                                    async def _delayed_clash(c: str = ctx_snap) -> None:
                                        await asyncio.sleep(0.85)
                                        await self.trigger_clash(recent_context=c)
                                    asyncio.create_task(_delayed_clash())
                        self._turn_used_tool = False

                tc = pkt.get("toolCall")
                if tc and tc.get("functionCalls"):
                    self._turn_used_tool = True
                    responses = []
                    switch_target: str | None = None
                    for fc in tc["functionCalls"]:
                        fname = fc.get("name", "")
                        fid = fc.get("id", "")
                        fargs = fc.get("args") or {}
                        await self._broadcast({"type": "state", "state": "executing", "detail": fname})
                        await self._broadcast({"type": "tool_event", "status": "running", "tool": fname, "args": fargs})

                        if fname == "analyze_screen":
                            q = str(fargs.get("question", "")).strip() or "Ekranda ne görüyorsun? Kısa Türkçe özetle."
                            res = await analyze_screen_vision(q)
                        elif fname == "toggle_webcam":
                            en = bool(fargs.get("enable", True))
                            res = camera_manager.start() if en else camera_manager.stop()
                            await self._broadcast({"type": "toggle_webcam", "enable": bool(res.get("running", False))})
                        elif fname == "camera_control":
                            act = str(fargs.get("action", "enhance_on"))
                            val = str(fargs.get("value", ""))
                            res = await asyncio.to_thread(camera_manager.set_effect, act, val)
                            await self._broadcast({"type": "toggle_webcam", "enable": bool(res.get("running", True))})
                            await self._broadcast({"type": "camera_state", "state": res})
                        elif fname == "show_on_map":
                            q = str(fargs.get("query", "Istanbul")).strip()
                            from web_intel import geocode_place
                            geo = await geocode_place(q)
                            if geo:
                                res = {"ok": True, "city": geo["name"], "address": geo["display_name"], "latitude": geo["lat"], "longitude": geo["lon"]}
                                await self._broadcast({"type": "map_focus", "city": geo["name"], "latitude": geo["lat"], "longitude": geo["lon"]})
                            else:
                                res = {"ok": False, "error": f"'{q}' haritada bulunamadı."}
                        elif fname == "get_directions":
                            dest = str(fargs.get("destination", "")).strip()
                            orig = str(fargs.get("origin", "")).strip() or str(load_config().get("user_location", "Istanbul"))
                            from web_intel import get_directions_and_traffic
                            res = await get_directions_and_traffic(dest, orig)
                            if res.get("ok"):
                                await self._broadcast({"type": "map_focus", "city": res["destination"], "latitude": res["latitude"], "longitude": res["longitude"]})
                                await self._broadcast({"type": "holo_route", "data": res})
                        elif fname == "get_traffic":
                            loc = str(fargs.get("location", "")).strip() or str(load_config().get("user_location", "Istanbul"))
                            from web_intel import get_traffic_report
                            res = await get_traffic_report(loc)
                            if res.get("ok"):
                                await self._broadcast({"type": "map_focus", "city": res["location"], "latitude": res["latitude"], "longitude": res["longitude"]})
                                await self._broadcast({"type": "holo_route", "data": res})
                        elif fname == "system_boost":
                            from server import system_boost_endpoint
                            res = await system_boost_endpoint()
                        elif fname in ("media_control", "window_manager"):
                            from server import execute_pc_media_or_window
                            res = await asyncio.to_thread(execute_pc_media_or_window, fname, str(fargs.get("action", "")))
                        elif fname == "daily_briefing":
                            import omega_engine
                            res = await omega_engine.daily_briefing()
                        elif fname == "clipboard_tool":
                            import omega_engine
                            res = await omega_engine.clipboard_tool(str(fargs.get("action", "read")), str(fargs.get("text", "")))
                        elif fname == "instant_translate":
                            import omega_engine
                            res = await omega_engine.instant_translate(str(fargs.get("text", "")), str(fargs.get("target_lang", "en")))
                        elif fname == "market_radar":
                            import omega_engine
                            res = await omega_engine.market_radar()
                        elif fname == "generate_password":
                            import omega_engine
                            res = await asyncio.to_thread(omega_engine.generate_password, int(fargs.get("length", 18)))
                        elif fname == "generate_qr":
                            import omega_engine
                            res = await asyncio.to_thread(omega_engine.generate_qr_svg, str(fargs.get("content", "")))
                        elif fname == "network_speed_test":
                            import omega_engine
                            res = await omega_engine.network_speed_test()
                        elif fname == "organize_desktop":
                            import omega_engine
                            res = await asyncio.to_thread(omega_engine.organize_desktop)
                        elif fname == "focus_timer":
                            import omega_engine
                            res = await omega_engine.start_focus_timer(
                                int(fargs.get("minutes", 25)), str(fargs.get("label", "Odak")), self._broadcast
                            )
                        elif fname == "live_news":
                            import omega_engine
                            res = await omega_engine.live_news(int(fargs.get("limit", 5)))
                        elif fname == "hardware_deep_scan":
                            import omega_engine
                            res = await asyncio.to_thread(omega_engine.hardware_deep_scan)
                        elif fname == "game_copilot":
                            import singularity_engine
                            res = await singularity_engine.game_copilot(str(fargs.get("game", "")))
                        elif fname == "screen_translate":
                            import singularity_engine
                            res = await singularity_engine.screen_translate(str(fargs.get("target_lang", "Türkçe")))
                        elif fname == "generate_wallpaper":
                            import singularity_engine
                            res = await singularity_engine.generate_wallpaper(
                                str(fargs.get("prompt", "")), bool(fargs.get("apply_wallpaper", True))
                            )
                        elif fname == "triple_council":
                            asyncio.create_task(self.trigger_council(str(fargs.get("topic", ""))))
                            res = {"ok": True, "council": "started"}
                        elif fname == "custom_macro":
                            import singularity_engine
                            res = await singularity_engine.custom_macro_tool(
                                str(fargs.get("action", "list")), str(fargs.get("name", "")), fargs.get("steps")
                            )
                        elif fname == "airdrop_sync":
                            import singularity_engine
                            act_a = str(fargs.get("action", "get")).lower()
                            res = (
                                singularity_engine.airdrop_push_text(str(fargs.get("text", "")))
                                if act_a == "push"
                                else singularity_engine.airdrop_get_latest()
                            )
                        elif fname == "gaming_fps_boost":
                            import singularity_engine
                            res = await asyncio.to_thread(singularity_engine.gaming_fps_boost)
                        elif fname == "download_media":
                            import singularity_engine
                            res = await singularity_engine.download_media(
                                str(fargs.get("url", "")), bool(fargs.get("audio_only", False))
                            )
                        elif fname == "read_document":
                            import singularity_engine
                            res = await singularity_engine.read_document(
                                str(fargs.get("path_or_name", "")), str(fargs.get("question", "Özetle"))
                            )
                        elif fname == "sentry_guard":
                            import singularity_engine
                            res = await singularity_engine.sentry_guard.set_mode(
                                bool(fargs.get("enable", True)), bool(fargs.get("lock_on_alert", False)), self._broadcast
                            )
                        elif fname == "screen_recorder":
                            import singularity_engine
                            act_r = str(fargs.get("action", "start")).lower()
                            res = (
                                singularity_engine.screen_recorder.start()
                                if act_r == "start"
                                else singularity_engine.screen_recorder.stop()
                            )
                        elif fname == "find_large_files":
                            import singularity_engine
                            res = await asyncio.to_thread(singularity_engine.find_large_files, int(fargs.get("limit", 10)))
                        elif fname == "display_brightness":
                            import singularity_engine
                            res = await asyncio.to_thread(singularity_engine.set_display_brightness, int(fargs.get("percent", 70)))
                        elif fname == "smart_routine":
                            import singularity_engine
                            res = await singularity_engine.run_smart_routine(str(fargs.get("mode", "morning")))
                        elif fname == "expense_tracker":
                            import singularity_engine
                            res = singularity_engine.expense_tracker(
                                str(fargs.get("action", "summary")),
                                float(fargs.get("amount", 0) or 0),
                                str(fargs.get("category", "Genel")),
                                str(fargs.get("note", "")),
                            )
                        elif fname == "decision_oracle":
                            import singularity_engine
                            res = singularity_engine.decision_oracle(fargs.get("options"))
                        elif fname == "earthquake_radar":
                            import singularity_engine
                            res = await singularity_engine.earthquake_radar(int(fargs.get("limit", 5)))
                        elif fname == "matrix_show":
                            en = bool(fargs.get("enable", True))
                            await self._broadcast({"type": "matrix_show", "enable": en})
                            res = {"ok": True, "matrix": en}
                        elif fname == "nearby_places":
                            q = str(fargs.get("query", "benzin istasyonu")).strip()
                            from web_intel import get_directions_and_traffic
                            res = await get_directions_and_traffic(q, str(load_config().get("user_location", "Istanbul")))
                            if res.get("ok"):
                                await self._broadcast({"type": "holo_route", "data": res})
                        elif fname == "polish_message":
                            import singularity_engine
                            res = await singularity_engine.polish_message(
                                str(fargs.get("text", "")), str(fargs.get("tone", "profesyonel"))
                            )
                        elif fname == "hydration_tracker":
                            import singularity_engine
                            res = singularity_engine.hydration_tracker(
                                str(fargs.get("action", "status")), int(fargs.get("glasses", 1))
                            )
                        elif fname == "stealth_mode":
                            import singularity_engine
                            res = await asyncio.to_thread(singularity_engine.stealth_panic_mode)
                        elif fname == "sleep_standby":
                            await self.set_sleep_locked(True)
                            res = {"ok": True, "sleep_locked": True, "note": "İsmin tekrar söylenene kadar sessiz uyku kilidindesin."}
                        elif fname == "add_note":
                            res = await execute_tool("manage_notes", {"action": "add", "content": str(fargs.get("text", ""))})
                        elif fname == "trigger_chip_clash":
                            topic = str(fargs.get("topic", "")).strip()
                            asyncio.create_task(self.trigger_clash(topic=topic))
                            res = {"ok": True, "clash": "started", "topic": topic or "J.A.R.V.I.S. vs U.L.T.R.O.N."}
                        elif fname == "switch_chip":
                            raw_ch = str(fargs.get("chip", "")).lower()
                            new_chip = (
                                "ultron"
                                if any(k in raw_ch for k in ("ult", "void", "reap"))
                                else ("friday" if any(k in raw_ch for k in ("fri", "nova")) else "jarvis")
                            )
                            cnow = load_config()
                            cnow["chip_mode"] = new_chip
                            cnow["tts_voice"] = "tr-TR-EmelNeural" if new_chip == "friday" else "tr-TR-AhmetNeural"
                            save_config(cnow)
                            res = {"ok": True, "chip": new_chip}
                            switch_target = new_chip
                            await self._broadcast({"type": "chip_changed", "chip": new_chip, "animate_dock": True})
                        elif fname == "open_in_app_browser":
                            target_url = _normalize_browser_url(str(fargs.get("url", "")))
                            res = {"ok": True, "opened_in_app": target_url}
                            await self._broadcast({"type": "open_browser", "url": target_url})
                        else:
                            res = await execute_tool(fname, fargs)

                        await self._broadcast({"type": "tool_event", "status": "done", "tool": fname, "result": res})
                        responses.append({"id": fid, "name": fname, "response": {"result": res}})

                    await gws.send(json.dumps({"toolResponse": {"functionResponses": responses}}))
                    if switch_target:
                        asyncio.create_task(self.restart_for_chip(announce=True))
                        break

        t_send = asyncio.create_task(_send_mic_loop())
        t_recv = asyncio.create_task(_recv_loop())
        try:
            done, pending = await asyncio.wait({t_send, t_recv}, return_when=asyncio.FIRST_COMPLETED)
            for p in pending:
                p.cancel()
            for d in done:
                exc = d.exception()
                if exc and not isinstance(exc, (asyncio.CancelledError,)) and not self._stop_evt.is_set():
                    await self._broadcast({"type": "native_live_error", "message": f"Bağlantı koptu: {str(exc)[:140]}"})
        finally:
            self._running = False
            self._stop_audio_io()
            try:
                await gws.close()
            except Exception:
                pass
            self._gws = None
            await self._broadcast({"type": "native_live_state", "running": False, "state": "idle"})
