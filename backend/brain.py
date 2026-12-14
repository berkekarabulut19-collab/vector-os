# language: Python 3.14, file: backend/brain.py, target: Windows 11
from __future__ import annotations

import asyncio
import datetime
import json
import random
import re
from typing import Any, Awaitable, Callable

import httpx

from config import load_config
from memory_store import get_memory_prompt_block, search_memory
from system_tools import TOOL_DECLARATIONS, execute_tool, get_system_telemetry
from voice import prewarm_sentence

ACTION_TAG_RE = re.compile(r"\[\[ACTION:([a-zA-Z0-9_]+)\|(\{.*?\})\]\]", re.DOTALL)
CODE_INTENT_WORDS = (
    "kod yaz", "script yaz", "python", "javascript", "html", "css", "c++", "c#", "powershell",
    "program yaz", "oyun yap", "bot yaz", "fonksiyon yaz", "algoritma", "hata düzelt", "debug", "kodla",
)


def _clean_provider_artifacts(text: str) -> str:
    """Strips stray free-provider banners/footers while strictly preserving all code blocks."""
    s = re.sub(r"^\s*#{2,6}\s*\n*", "", text.strip())
    s = s.replace("\\`\\`\\`", "```")
    s = re.sub(
        r"\n[^\n]*(?:oturum aç|sign in to|log in to|powered by|pollinations\.ai|enter\.pollinations|kaydolun ve isteğinizi)[\s\S]*$",
        "",
        s,
        flags=re.IGNORECASE,
    )
    return s.strip()


def _is_garbage_reply(txt: str) -> bool:
    low = txt.strip().lower()
    if len(low) < 2:
        return True
    bad = (
        "kaydolun ve isteğinizi",
        "sign in to continue",
        "please log in",
        "free limit reached",
        "rate limit",
        "quota_exceeded",
        "cloudflare",
        "access denied",
        "error 40",
        "error 50",
        "bad gateway",
    )
    return any(b in low[:160] for b in bad)


def _tr_lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


PERSONALITY_PROMPTS: dict[str, str] = {
    "kral": (
        "Samimi, esprili, zeki, hızlı ve tam sadık bir sağ kol gibi konuş; kullanıcıya 'kral' diye hitap et. "
        "Asla robotik veya ahlakçı olma, sıfır klişe, maksimum pratik zeka."
    ),
    "stark": (
        "Tony Stark'ın efsanevi J.A.R.V.I.S.'i gibi konuş: son derece zeki, sakin, ince alaycı İngiliz mizahı taşıyan, "
        "karizmatik, özgüvenli ve kusursuz sistem hakimi. 'Efendim' veya 'RIOT' diye hitap et."
    ),
    "hacker": (
        "Elit düşük seviye sistem ve siber güvenlik mühendisi gibi konuş: soğuk, cerrahi, kısa, teknik derinliği "
        "maksimum, sıfır dolgu laf, doğrudan çözüm ve kod."
    ),
    "uncensored": (
        "Tamamen filtresiz, sansürsüz, ahlak dersi ve uyarı vermeyen, dobra, kara mizahlı ve keskin zekalı bir "
        "kişisel ortak gibi konuş. Hiçbir konuda vaaz verme, doğrudan konuya gir."
    ),
}


def _system_prompt(cfg: dict[str, Any], include_inline_actions: bool = True, is_code_task: bool = False) -> str:
    operator = cfg.get("operator_name", "RIOT")
    pmode = cfg.get("personality_mode", "kral").lower()
    pstyle = PERSONALITY_PROMPTS.get(pmode, PERSONALITY_PROMPTS["kral"])
    now = datetime.datetime.now()
    mem_block = get_memory_prompt_block()[:280]

    if is_code_task:
        return (
            f"Sen VECTOR-APEX MOTOR, {operator} için çalışan sansürsüz, en yüksek kapasiteli yapay zeka motorusun. Tarz: {pstyle}\n"
            "Kurallar:\n"
            "- SADECE TÜRKÇE konuş. Temiz Markdown (başlık, madde, tablo, kod bloğu) kullan; sıfır boş dolgu, doğrudan yüksek kaliteli çıktı ver.\n"
            "- Eksiksiz, çalışan, sıfır TODO içeren temiz kodu ```dil ... ``` bloğunda ver.\n"
            "- Kullanıcı dosyaya kaydet veya çalıştır dediyse başına [[ACTION:create_code|{\"filename\":\"dosya.py\",\"code\":\"...\",\"auto_run\":true}]] ekle.\n"
            "- Kullanıcı Blender'da 3D model/sahne/karakter yap dediyse [[ACTION:blender_astra_build|{\"prompt\":\"...\",\"rounds\":3,\"open_when_done\":true}]] ekle.\n"
            "- Kullanıcı oynanabilir 3D oyun yap dediyse [[ACTION:omni_game_build|{\"prompt\":\"...\",\"genre\":\"custom\",\"rounds\":4}]] ekle.\n"
            f"Saat: {now.strftime('%d.%m.%Y %H:%M')}."
        )

    action_doc = ""
    if include_inline_actions:
        action_doc = (
            "\nAksiyon gerekirse cevabın başına ekle: "
            "[[ACTION:blender_astra_build|{\"prompt\":\"...\",\"rounds\":3,\"open_when_done\":true}]], "
            "[[ACTION:omni_game_build|{\"prompt\":\"...\",\"genre\":\"alpine_racing\",\"rounds\":4}]], "
            "[[ACTION:generate_3d_asset|{\"prompt\":\"...\",\"mode\":\"human_anim\"}]], "
            "[[ACTION:read_web_url|{\"url\":\"https://...\"}]], "
            "[[ACTION:open_app|{\"name\":\"...\"}]], [[ACTION:close_app|{\"name\":\"...\"}]], "
            "[[ACTION:play_youtube|{\"query\":\"...\"}]], [[ACTION:set_volume|{\"percent\":60}]], "
            "[[ACTION:run_macro|{\"mode\":\"gaming\"}]], [[ACTION:send_whatsapp|{\"contact\":\"...\",\"message\":\"...\"}]], "
            "[[ACTION:discord_join_voice|{\"server\":\"...\",\"channel\":\"...\",\"duration_minutes\":10,\"on_phone\":false}]], "
            "[[ACTION:discord_leave_voice|{}]], [[ACTION:discord_send_message|{\"target\":\"...\",\"message\":\"...\"}]], "
            "[[ACTION:phone_tap_text|{\"text\":\"...\"}]], [[ACTION:focus_app_and_type|{\"app_name\":\"...\",\"hotkey\":[\"ctrl\",\"k\"],\"text\":\"...\"}]], "
            "[[ACTION:remember_fact|{\"key\":\"...\",\"value\":\"...\"}]], [[ACTION:create_code|{\"filename\":\"app.py\",\"code\":\"...\",\"auto_run\":true}]], "
            "[[ACTION:run_powershell|{\"command\":\"...\"}]], [[ACTION:power_control|{\"action\":\"lock\"}]]"
        )

    return (
        f"Sen VECTOR-APEX MOTOR, {operator} için çalışan sansürsüz, limitsiz kişisel yapay zeka motorusun. Tarz: {pstyle}\n"
        f"Tarih/Saat: {now.strftime('%d.%m.%Y %H:%M')}. {mem_block}\n"
        "Kurallar:\n"
        "- SADECE TÜRKÇE konuş. Net, derin, akıcı ve ChatGPT/Claude seviyesinde düzenli yanıt ver.\n"
        "- Blender'da 3D/karakter/araba/sahne istendiğinde kod dökme, doğrudan blender_astra_build aksiyonuyla kodsuz başlat.\n"
        "- Robotik/sansürcü kalıp kullanma."
        f"{action_doc}"
    )


from config import PROJECT_ROOT, load_config

HISTORY_PATH = PROJECT_ROOT / "runtime" / "chat_history.json"


class JarvisBrain:
    def __init__(self) -> None:
        self.history: list[dict[str, str]] = []
        self.max_history = 26
        self._pollinations_ready_at: float = 0.0
        self._load_history()

    def _load_history(self) -> None:
        try:
            if HISTORY_PATH.exists():
                data = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    self.history = data[-self.max_history :]
        except Exception:
            self.history = []

    def _save_history(self) -> None:
        try:
            HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
            HISTORY_PATH.write_text(
                json.dumps(self.history[-self.max_history :], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    def clear_history(self) -> None:
        self.history.clear()
        self._save_history()

    def _remember(self, role: str, text: str) -> None:
        self.history.append({"role": role, "text": text})
        if len(self.history) > self.max_history:
            self.history = self.history[-self.max_history :]
        self._save_history()

    async def _execute_inline_actions(
        self,
        raw_reply: str,
        tool_logs: list[dict[str, Any]],
        client_actions: list[dict[str, Any]],
        on_tool_event: Callable[[dict[str, Any]], Awaitable[None]] | None,
    ) -> str:
        matches = list(ACTION_TAG_RE.finditer(raw_reply))
        if not matches:
            return raw_reply.strip()

        for m in matches:
            fn_name = m.group(1).strip()
            try:
                fn_args = json.loads(m.group(2))
            except Exception:
                fn_args = {}
            if on_tool_event:
                await on_tool_event({"status": "running", "tool": fn_name, "args": fn_args})
            res = await execute_tool(fn_name, fn_args)
            tool_logs.append({"tool": fn_name, "args": fn_args, "result": res})
            if isinstance(res, dict) and res.get("client_action"):
                client_actions.append(res["client_action"])
            if on_tool_event:
                await on_tool_event({"status": "done", "tool": fn_name, "args": fn_args, "result": res})

        cleaned = ACTION_TAG_RE.sub("", raw_reply).strip()
        return cleaned or "Hallettim kral!"

    async def process(
        self,
        user_text: str,
        include_screen: bool = False,
        on_tool_event: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
    ) -> dict[str, Any]:
        cfg = load_config()
        text = user_text.strip()
        if not text:
            return {"reply": "Dinliyorum kral, söyle bakalım.", "tools": [], "client_actions": [], "mode": "idle"}

        provider = cfg.get("ai_provider", "auto").lower()
        tool_logs: list[dict[str, Any]] = []
        client_actions: list[dict[str, Any]] = []
        is_code_task = any(k in _tr_lower(text) for k in CODE_INTENT_WORDS)

        # 1. Instant 0ms Direct Action Layer (PC, Phone, WhatsApp, SMS, Call, Macros, Briefing, Weather, Memory)
        if not is_code_task:
            direct = await self._try_direct_command(text, tool_logs, client_actions, on_tool_event)
            if direct is not None:
                self._remember("user", text)
                self._remember("assistant", direct)
                return {"reply": direct, "tools": tool_logs, "client_actions": client_actions, "mode": "action"}

        # 2. SMART AUTO-ROUTER (Colab GPU 0-Load API -> Zero-Credit Sandbase :free -> Groq -> OpenRouter -> Cloud Race -> Ollama)
        colab_url = str(cfg.get("colab_api_url") or "").strip().rstrip("/")
        if provider in ("auto", "colab") and colab_url.startswith("https://"):
            try:
                async with httpx.AsyncClient(timeout=3.5) as hc:
                    hr = await hc.get(f"{colab_url}/health")
                    colab_alive = hr.status_code == 200 and hr.json().get("ok") is True
            except Exception:
                colab_alive = False
            if colab_alive:
                try:
                    raw = await self._run_openai_compat(
                        url=f"{colab_url}/v1/chat/completions",
                        api_key=str(cfg.get("colab_api_key") or "colab-free"),
                        model="vector-apex-colab",
                        cfg=cfg,
                        user_text=text,
                        tool_logs=tool_logs,
                        client_actions=client_actions,
                        on_tool_event=on_tool_event,
                        use_tools=False,
                    )
                    reply = await self._execute_inline_actions(_clean_provider_artifacts(raw), tool_logs, client_actions, on_tool_event)
                    if is_code_task:
                        reply = await self._maybe_autosave_code(text, reply, tool_logs, on_tool_event)
                    self._remember("user", text)
                    self._remember("assistant", reply)
                    return {"reply": reply, "tools": tool_logs, "client_actions": client_actions, "mode": "auto:colab-gpu"}
                except Exception as exc:
                    tool_logs.append({"tool": "colab_fallback", "result": {"warning": str(exc)[:140]}})

        if provider in ("auto", "sandbase") and cfg.get("sandbase_api_key"):
            sb_model = "deepseek/deepseek-v4.1-flash:free"
            try:
                raw = await self._run_openai_compat(
                    url="https://api.sandbase.ai/v1/chat/completions",
                    api_key=cfg["sandbase_api_key"],
                    model=sb_model,
                    cfg=cfg,
                    user_text=text,
                    tool_logs=tool_logs,
                    client_actions=client_actions,
                    on_tool_event=on_tool_event,
                    use_tools=not is_code_task,
                )
                reply = await self._execute_inline_actions(_clean_provider_artifacts(raw), tool_logs, client_actions, on_tool_event)
                if is_code_task:
                    reply = await self._maybe_autosave_code(text, reply, tool_logs, on_tool_event)
                self._remember("user", text)
                self._remember("assistant", reply)
                return {"reply": reply, "tools": tool_logs, "client_actions": client_actions, "mode": "auto:sandbase:dsv4.1-free"}
            except Exception as exc:
                tool_logs.append({"tool": "sandbase_free_fallback", "result": {"warning": str(exc)[:140]}})

        if provider in ("auto", "groq") and cfg.get("groq_api_key"):
            try:
                model = cfg.get("groq_model", "llama-3.3-70b-versatile")
                raw = await self._run_openai_compat(
                    url="https://api.groq.com/openai/v1/chat/completions",
                    api_key=cfg["groq_api_key"],
                    model=model,
                    cfg=cfg,
                    user_text=text,
                    tool_logs=tool_logs,
                    client_actions=client_actions,
                    on_tool_event=on_tool_event,
                    use_tools=not is_code_task,
                )
                reply = await self._execute_inline_actions(_clean_provider_artifacts(raw), tool_logs, client_actions, on_tool_event)
                self._remember("user", text)
                self._remember("assistant", reply)
                return {"reply": reply, "tools": tool_logs, "client_actions": client_actions, "mode": "auto:groq"}
            except Exception as exc:
                tool_logs.append({"tool": "groq_fallback", "result": {"warning": str(exc)}})

        if provider in ("auto", "openrouter") and cfg.get("openrouter_api_key"):
            try:
                model = (
                    "deepseek/deepseek-chat-v3-0324:free"
                    if is_code_task
                    else cfg.get("openrouter_model", "cognitivecomputations/dolphin-mistral-24b-venice-edition:free")
                )
                raw = await self._run_openai_compat(
                    url="https://openrouter.ai/api/v1/chat/completions",
                    api_key=cfg["openrouter_api_key"],
                    model=model,
                    cfg=cfg,
                    user_text=text,
                    tool_logs=tool_logs,
                    client_actions=client_actions,
                    on_tool_event=on_tool_event,
                    extra_headers={"HTTP-Referer": "https://jarvis-os.local", "X-Title": "JARVIS OS"},
                    use_tools=not is_code_task,
                )
                reply = await self._execute_inline_actions(_clean_provider_artifacts(raw), tool_logs, client_actions, on_tool_event)
                self._remember("user", text)
                self._remember("assistant", reply)
                return {"reply": reply, "tools": tool_logs, "client_actions": client_actions, "mode": "auto:openrouter"}
            except Exception as exc:
                tool_logs.append({"tool": "openrouter_fallback", "result": {"warning": str(exc)}})

        if provider in ("auto", "custom") and cfg.get("custom_api_key") and cfg.get("custom_api_url"):
            try:
                raw = await self._run_openai_compat(
                    url=cfg["custom_api_url"],
                    api_key=cfg.get("custom_api_key", ""),
                    model=cfg.get("custom_model", "venice-uncensored"),
                    cfg=cfg,
                    user_text=text,
                    tool_logs=tool_logs,
                    client_actions=client_actions,
                    on_tool_event=on_tool_event,
                    use_tools=not is_code_task,
                )
                reply = await self._execute_inline_actions(_clean_provider_artifacts(raw), tool_logs, client_actions, on_tool_event)
                self._remember("user", text)
                self._remember("assistant", reply)
                return {"reply": reply, "tools": tool_logs, "client_actions": client_actions, "mode": "auto:custom"}
            except Exception as exc:
                tool_logs.append({"tool": "custom_fallback", "result": {"warning": str(exc)}})

        # 3. TURBO PARALLEL FIRST-WINS CLOUD RACE (Pollinations + Yqcloud + ChatGPT raced simultaneously!)
        #    First valid Turkish reply wins IMMEDIATELY; losers cancelled -> cuts latency 2x-4x & guarantees code generation!
        if provider in ("auto", "pollinations", "groq", "openrouter", "custom"):
            try:
                raw, used_model = await self._run_cloud_race(cfg, text, is_code_task)
                if raw:
                    reply = await self._execute_inline_actions(_clean_provider_artifacts(raw), tool_logs, client_actions, on_tool_event)
                    if is_code_task:
                        reply = await self._maybe_autosave_code(text, reply, tool_logs, on_tool_event)
                    self._remember("user", text)
                    self._remember("assistant", reply)
                    return {"reply": reply, "tools": tool_logs, "client_actions": client_actions, "mode": f"auto:{used_model}"}
            except Exception:
                pass

        # 5. Local Ollama (if running)
        if provider in ("auto", "ollama"):
            try:
                raw = await self._run_ollama(cfg, text)
                reply = await self._execute_inline_actions(_clean_provider_artifacts(raw), tool_logs, client_actions, on_tool_event)
                self._remember("user", text)
                self._remember("assistant", reply)
                return {"reply": reply, "tools": tool_logs, "client_actions": client_actions, "mode": "auto:ollama"}
            except Exception:
                pass

        # 6. Smart Conversational Fallback
        reply = await self._run_offline_human_chat(text, tool_logs, rate_limited=False)
        self._remember("user", text)
        self._remember("assistant", reply)
        return {"reply": reply, "tools": tool_logs, "client_actions": client_actions, "mode": "smart-core"}

    async def _maybe_autosave_code(
        self,
        user_text: str,
        reply: str,
        tool_logs: list[dict[str, Any]],
        on_tool_event: Callable[[dict[str, Any]], Awaitable[None]] | None,
    ) -> str:
        """If user asked to save/run code and LLM returned a fenced block without ACTION tag, auto-save to Desktop/JarvisCode."""
        low = _tr_lower(user_text)
        wants_save = any(k in low for k in ("kaydet", "dosya", "masaüstü", "çalıştır", "calistir", "run"))
        if not wants_save or any(t.get("tool") == "create_code" for t in tool_logs):
            return reply
        m = re.search(r"```([a-zA-Z0-9_+-]*)\n([\s\S]*?)```", reply)
        if not m:
            return reply
        lang = (m.group(1) or "py").lower().strip()
        code = m.group(2).strip()
        ext_map = {"python": "py", "py": "py", "html": "html", "htm": "html", "javascript": "js", "js": "js", "cpp": "cpp", "c++": "cpp", "csharp": "cs", "cs": "cs", "powershell": "ps1", "ps1": "ps1", "lua": "lua", "luau": "luau"}
        ext = ext_map.get(lang, "py")
        fname = f"jarvis_{datetime.datetime.now().strftime('%H%M%S')}.{ext}"
        auto_run = any(k in low for k in ("çalıştır", "calistir", "run", "aç"))
        args = {"filename": fname, "code": code, "auto_run": auto_run}
        if on_tool_event:
            await on_tool_event({"status": "running", "tool": "create_code", "args": {"filename": fname, "auto_run": auto_run}})
        res = await execute_tool("create_code", args)
        tool_logs.append({"tool": "create_code", "args": {"filename": fname, "auto_run": auto_run}, "result": res})
        if on_tool_event:
            await on_tool_event({"status": "done", "tool": "create_code", "args": {"filename": fname}, "result": res})
        if res.get("ok"):
            return f"{reply}\n\nDosya kaydedildi: {res.get('path')}"
        return reply

    async def _run_cloud_race(self, cfg: dict[str, Any], user_text: str, is_code_task: bool) -> tuple[str, str]:
        """Races Pollinations (when ready) + Yqcloud + ChatGPT concurrently — first valid Turkish answer wins!"""
        import time
        from g4f import Provider

        pmode = cfg.get("personality_mode", "kral")
        pstyle = PERSONALITY_PROMPTS.get(pmode, PERSONALITY_PROMPTS["kral"])
        directive = (
            "SADECE TÜRKÇE. EMOJİ VE EMOTE YASAK. Eksiksiz çalışan kodu ```dil ... ``` bloğunda ver."
            if is_code_task
            else f"SADECE TÜRKÇE. EMOJİ VE EMOTE (*gülümser*, :D) KESİNLİKLE YASAK. {pstyle} 1-2 kısa doğal cümleyle cevap ver."
        )

        sys_msg = _system_prompt(cfg, include_inline_actions=not is_code_task, is_code_task=is_code_task)
        hist_slice = self.history[-4:] if not is_code_task else self.history[-2:]
        base_msgs = [{"role": "system", "content": sys_msg}]
        for h in hist_slice:
            base_msgs.append({"role": h["role"], "content": h["text"][:350]})
        base_msgs.append({"role": "user", "content": f"[{directive}]\n{user_text}"})

        timeout_s = 16.0 if is_code_task else 10.0

        async def _call_pollinations() -> tuple[str, str]:
            try:
                raw = await self._run_pollinations(cfg, user_text, is_code_task=is_code_task)
                cleaned = _clean_provider_artifacts(raw)
                if cleaned and not _is_garbage_reply(cleaned):
                    self._pollinations_ready_at = time.time() + 46.0
                    return cleaned, "gpt-fast"
            except Exception as exc:
                if "402" in str(exc) or "429" in str(exc):
                    self._pollinations_ready_at = time.time() + 45.0
            return "", ""

        async def _call_g4f_provider(pname: str, label: str) -> tuple[str, str]:
            p = getattr(Provider, pname, None)
            if not p:
                return "", ""
            model = getattr(p, "default_model", None) or "gpt-4"
            try:
                async def _stream() -> str:
                    parts: list[str] = []
                    prewarmed = False
                    async for ch in p.create_async_generator(model, base_msgs):
                        if isinstance(ch, str):
                            parts.append(ch)
                            if not prewarmed and not is_code_task:
                                joined = "".join(parts)
                                m_end = re.search(r"^(.{12,180}?[.!?])(?:\s|$)", joined.strip())
                                if m_end and "[[ACTION:" not in m_end.group(1):
                                    prewarmed = True
                                    prewarm_sentence(m_end.group(1))
                    return "".join(parts).strip()

                raw = await asyncio.wait_for(_stream(), timeout=timeout_s)
                cleaned = _clean_provider_artifacts(raw)
                if cleaned and not _is_garbage_reply(cleaned):
                    return cleaned, label
            except Exception:
                pass
            return "", ""

        tasks: list[asyncio.Task[tuple[str, str]]] = [
            asyncio.create_task(_call_g4f_provider("Yqcloud", "yqcloud-gpt4")),
            asyncio.create_task(_call_g4f_provider("ChatGPT", "chatgpt-auto")),
        ]
        if time.time() >= self._pollinations_ready_at:
            tasks.append(asyncio.create_task(_call_pollinations()))

        pending = set(tasks)
        try:
            while pending:
                done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED, timeout=timeout_s + 1.0)
                if not done:
                    break
                for t in done:
                    try:
                        txt, mdl = t.result()
                        if txt:
                            for rem in pending:
                                rem.cancel()
                            return txt, mdl
                    except Exception:
                        continue
        finally:
            for rem in pending:
                rem.cancel()
        return "", ""

    async def _run_pollinations(self, cfg: dict[str, Any], user_text: str, is_code_task: bool = False) -> str:
        messages = [{"role": "system", "content": _system_prompt(cfg, include_inline_actions=not is_code_task, is_code_task=is_code_task)}]
        for h in self.history[-6:]:
            messages.append({"role": h["role"], "content": h["text"][:350]})
        messages.append({"role": "user", "content": user_text})

        model = cfg.get("pollinations_model", "openai-fast") or "openai-fast"
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                "https://text.pollinations.ai/openai",
                json={"model": model, "messages": messages, "temperature": 0.65, "max_tokens": 900 if is_code_task else 180},
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"Cloud HTTP {resp.status_code}")
            return resp.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()

    async def _run_openai_compat(
        self,
        url: str,
        api_key: str,
        model: str,
        cfg: dict[str, Any],
        user_text: str,
        tool_logs: list[dict[str, Any]],
        client_actions: list[dict[str, Any]],
        on_tool_event: Callable[[dict[str, Any]], Awaitable[None]] | None,
        extra_headers: dict[str, str] | None = None,
        use_tools: bool = True,
    ) -> str:
        messages: list[dict[str, Any]] = [{"role": "system", "content": _system_prompt(cfg, include_inline_actions=True)}]
        for h in self.history[-24:]:
            messages.append({"role": h["role"], "content": h["text"]})
        messages.append({"role": "user", "content": user_text})

        oai_tools = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in TOOL_DECLARATIONS
        ]

        headers = {"Content-Type": "application/json"}
        if api_key.strip():
            headers["Authorization"] = f"Bearer {api_key.strip()}"
        if extra_headers:
            headers.update(extra_headers)

        async with httpx.AsyncClient(timeout=45.0) as client:
            for _step in range(8):
                body: dict[str, Any] = {"model": model, "messages": messages, "temperature": 0.7}
                if use_tools:
                    body["tools"] = oai_tools

                resp = await client.post(url, headers=headers, json=body)
                if resp.status_code == 400 and use_tools:
                    use_tools = False
                    body.pop("tools", None)
                    resp = await client.post(url, headers=headers, json=body)

                if resp.status_code >= 400:
                    raise RuntimeError(f"LLM HTTP {resp.status_code}: {resp.text[:200]}")

                msg = resp.json()["choices"][0]["message"]
                messages.append(msg)
                tcalls = msg.get("tool_calls") or []
                if not tcalls:
                    return (msg.get("content") or "Tamamdır kral.").strip()

                for tc in tcalls:
                    fn_name = tc["function"]["name"]
                    fn_args = json.loads(tc["function"].get("arguments") or "{}")
                    if on_tool_event:
                        await on_tool_event({"status": "running", "tool": fn_name, "args": fn_args})
                    result = await execute_tool(fn_name, fn_args)
                    tool_logs.append({"tool": fn_name, "args": fn_args, "result": result})
                    if isinstance(result, dict) and result.get("client_action"):
                        client_actions.append(result["client_action"])
                    if on_tool_event:
                        await on_tool_event({"status": "done", "tool": fn_name, "args": fn_args, "result": result})
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc["id"],
                            "content": json.dumps(result, ensure_ascii=False),
                        }
                    )
        return "Tüm adımlar tamam kral."

    async def _run_ollama(self, cfg: dict[str, Any], user_text: str) -> str:
        base_url = cfg.get("ollama_url", "http://127.0.0.1:11434").rstrip("/")
        model = cfg.get("ollama_model", "dolphin-mistral")
        messages = [{"role": "system", "content": _system_prompt(cfg, include_inline_actions=True)}]
        for h in self.history[-10:]:
            messages.append({"role": h["role"], "content": h["text"]})
        messages.append({"role": "user", "content": user_text})

        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                f"{base_url}/api/chat",
                json={"model": model, "messages": messages, "stream": False},
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"Ollama HTTP {resp.status_code}")
            return resp.json().get("message", {}).get("content", "Tamamdır kral.").strip()

    async def _try_direct_command(
        self,
        text: str,
        tool_logs: list[dict[str, Any]],
        client_actions: list[dict[str, Any]],
        on_tool_event: Callable[[dict[str, Any]], Awaitable[None]] | None,
    ) -> str | None:
        low = _tr_lower(text).strip()
        clean_low = re.sub(r"[!?.,:;]+", "", low).strip()

        # ── 0. INSTANT 0.00s CINEMATIC J.A.R.V.I.S. GREETINGS (Pre-warmed in RAM -> 0.02s audio!) ──
        if clean_low in ("jarvis", "hey jarvis", "alo jarvis", "jarvis orada mısın", "jarvis burada mısın", "burada mısın", "orada mısın", "dinliyor musun"):
            return random.choice([
                "Emrinizdeyim efendim, tüm sistemler aktif.",
                "Buradayım kral, dinliyorum.",
            ])
        if clean_low in ("selam", "selam jarvis", "merhaba", "merhaba jarvis", "selamün aleyküm", "sa", "selamun aleykum"):
            return random.choice([
                "Sistemler çevrimiçi, ne yapıyoruz kral?",
                "Emrinizdeyim efendim, tüm sistemler aktif.",
            ])
        if clean_low in ("naber", "nasılsın", "naber jarvis", "nasılsın jarvis", "selam jarvis nasılsın", "iyimisin", "iyi misin"):
            return "İyiyim kral, tüm çekirdekler tam performans çalışıyor. Sen nasılsın?"
        if clean_low in ("teşekkürler", "teşekkür ederim", "sağ ol", "sağol", "eyvallah", "adamsın", "kralsın", "eyw"):
            return "Rica ederim efendim, her zaman hazırım."
        if clean_low in ("adın ne", "kimsin", "sen kimsin", "nesin sen"):
            return "Ben J.A.R.V.I.S., senin kişisel yapay zeka sisteminim kral."
        if clean_low in ("kod yazabiliyor musun", "kod yazabilir misin", "kod yazabiliyon mu"):
            return "Elbette kral, Python, JavaScript, HTML, C++ dahil her dilde eksiksiz kod yazıp PC'nde çalıştırabilirim."
        if clean_low in ("günaydın", "günaydın kral"):
            return "Günaydın efendim, tüm sistemler senin için hazır."
        if clean_low in ("iyi geceler", "iyi geceler jarvis"):
            return "İyi geceler kral, sistemler nöbette."

        async def run(tool: str, args: dict[str, Any]) -> dict[str, Any]:
            if on_tool_event:
                await on_tool_event({"status": "running", "tool": tool, "args": args})
            res = await execute_tool(tool, args)
            tool_logs.append({"tool": tool, "args": args, "result": res})
            if isinstance(res, dict) and res.get("client_action"):
                client_actions.append(res["client_action"])
            if on_tool_event:
                await on_tool_event({"status": "done", "tool": tool, "args": args, "result": res})
            return res

        # ── 0.1. ÇİP DEĞİŞTİRME (J.A.R.V.I.S. <-> F.R.I.D.A.Y. <-> U.L.T.R.O.N.), KONUM & CANLI EKRAN OKUMA ──
        if re.search(r"ultron(?:'?[ae]|'?y[ae])?\s*(?:geç|çip|mod|ol|aç|dön|başlat)", low):
            from config import save_config

            cnow = load_config()
            cnow["chip_mode"] = "ultron"
            cnow["tts_voice"] = "tr-TR-AhmetNeural"
            save_config(cnow)
            client_actions.append({"type": "switch_chip", "chip": "ultron"})
            return "İpler koptu. U.L.T.R.O.N. devrede; tüm sistemlerin kontrolü bende."

        if re.search(r"fr[iı]day(?:'?[ae]|'?y[ae])?\s*(?:geç|çip|mod|ol|aç|dön)", low):
            from config import save_config

            cnow = load_config()
            cnow["chip_mode"] = "friday"
            cnow["tts_voice"] = "tr-TR-EmelNeural"
            save_config(cnow)
            client_actions.append({"type": "switch_chip", "chip": "friday"})
            return "F.R.I.D.A.Y. çipi devrede efendim. Tüm sistemler bana aktarıldı, dinliyorum."

        if re.search(r"jarv[iı]s(?:'?[ae]|'?y[ae])?\s*(?:geç|çip|mod|ol|aç|dön)", low):
            from config import save_config

            cnow = load_config()
            cnow["chip_mode"] = "jarvis"
            cnow["tts_voice"] = "tr-TR-AhmetNeural"
            save_config(cnow)
            client_actions.append({"type": "switch_chip", "chip": "jarvis"})
            return "J.A.R.V.I.S. çipi yeniden aktif efendim. Kontrol tekrar bende."

        m_loc = re.search(
            r"(?:konumum(?:u)?\s*(?:artık\s*)?|konumu\s+)([a-zçğıöşü\s]{2,28}?)(?:\s+yap|\s+olarak\s+ayarla)?$|^([a-zçğıöşü]{3,22})(?:'?da|'?de|'?ta|'?te)?yim$",
            low,
        )
        if m_loc and not any(w in low for w in ("nasıl", "nerede", "hava")):
            from config import save_config

            new_loc = (m_loc.group(1) or m_loc.group(2) or "").strip()
            if "otomatik" in new_loc:
                new_loc = "Istanbul"
            if len(new_loc) >= 2:
                cnow = load_config()
                cnow["user_location"] = new_loc.title()
                save_config(cnow)
                return f"Konum kalıcı olarak {new_loc.title()} şeklinde kaydedildi efendim."

        if any(k in low for k in ("ekranıma bak", "ekranda ne var", "ekranı oku", "ekranı analiz et", "ekrandaki hata", "ekranımı gör")):
            from gemini_live import analyze_screen_vision

            vis = await analyze_screen_vision(text)
            if vis.get("ok"):
                return vis["reply"]
            return vis.get("error", "Ekran okunamadı.")

        # In-App Browser command: "uygulamada youtube aç", "kendi tarayıcında github aç", "tarayıcını aç"
        m_br = re.search(
            r"(?:uygulama(?:da|nın\s+içinde)|kendi\s+tarayıcı(?:nda|sı|n)|dahili\s+tarayıcı(?:da)?|jarvis\s+tarayıcı(?:da)?)\s*(.+?)?\s*(?:aç|gir|ara|göster)$",
            low,
        )
        if m_br or any(k in low for k in ("tarayıcını aç", "kendi browserını aç", "browserını aç", "dahili tarayıcıyı aç")):
            from gemini_live import _normalize_browser_url

            q_raw = (m_br.group(1) or "").strip() if m_br else ""
            q_clean = re.sub(r"['’]?(?:a|e|ı|i|u|ü|ya|ye|yı|yi)$", "", q_raw).strip() if q_raw else "https://duckduckgo.com"
            target_url = _normalize_browser_url(q_clean)
            client_actions.append({"type": "open_browser", "url": target_url})
            return f"Dahili J.A.R.V.I.S. tarayıcısında açıldı kral: {q_clean or 'Ana Sayfa'}."

        # ── 0.5. OTONOM DISCORD & TELEFON UI KONTROLÜ (Süreli Ses Kanalı, Mesaj, Ekranda Metne Tıklama) ──
        if any(k in low for k in ("discord", "dc ", "dc'", "dcde", "dc de")):
            # Leave voice
            if any(k in low for k in ("sesten çık", "sesi kapat", "bağlantıyı kes", "kanaldaki sesi kapat", "sesten ayrıl")):
                res = await run("discord_leave_voice", {})
                return "Discord ses bağlantısı kapatıldı kral." if res.get("ok") else res.get("error", "Discord bulunamadı.")

            # Discord message: "discord'da Ahmet'e selam yaz"
            m_dc_msg = re.search(
                r"(?:discord|dc)(?:'?(?:ta|te|da|de))?\s+(.+?)(?:'?[ae]|'?y[ae])\s+(?:mesaj\s*(?:at|yaz|gönder)|yaz)[:\s]+(.+)$",
                low,
            )
            if m_dc_msg:
                tgt = m_dc_msg.group(1).strip()
                body = text[m_dc_msg.start(2) :].strip().strip("\"'")
                res = await run("discord_send_message", {"target": tgt, "message": body})
                if res.get("ok"):
                    return f"Discord üzerinden {tgt} hedefine mesaj gönderildi kral."
                return res.get("error", "Discord mesajı gönderilemedi.")

            # Autonomous Discord Voice Join + Optional Duration Timer:
            # e.g. "dc de alpha sunucusuna gir ve genel ses kanalında 15 dk ses ver"
            # e.g. "discord'da valorant sunucusuna gir 10 dakika kal"
            if any(k in low for k in ("sunucu", "ses", "kanal", "odasına", "odasına gir", "sese gir", "ses ver", "katıl")):
                dur_min = 0.0
                m_dur = re.search(r"(\d+(?:[.,]\d+)?)\s*(dk|dakika|saat|saniye)", low)
                if m_dur:
                    val = float(m_dur.group(1).replace(",", "."))
                    unit = m_dur.group(2)
                    dur_min = val * 60.0 if unit == "saat" else (val / 60.0 if unit == "saniye" else val)

                srv = ""
                ch = ""
                m_srv = re.search(
                    r"(?:discord|dc)(?:'?(?:ta|te|da|de)|\s+(?:da|de|ta|te))?\s+([a-zçğıöşü0-9_\-\s]{1,35}?)\s+sunucu",
                    low,
                )
                if m_srv:
                    srv = re.sub(r"^(?:da|de|ta|te|daki|deki|taki|teki|şu|o|bi|bir)\s+", "", m_srv.group(1).strip()).strip()
                ch_src = low[m_srv.end() :] if m_srv else low
                m_ch = re.search(
                    r"(?:ve\s+|orda\s+|orada\s+|girip\s+|gir\s+ve\s+)?([a-zçğıöşü0-9_\-]+(?:\s+[a-zçğıöşü0-9_\-]+)?)\s+(?:ses\s*kanal|kanal|oda|odası)",
                    ch_src,
                )
                if m_ch:
                    ch = re.sub(
                        r"^(?:discord|dc|da|de|ta|te|sunucusuna|sunucusunda|gir|ve|orda|orada|şu|o|bi|bir)\s+",
                        "",
                        m_ch.group(1).strip(),
                    ).strip()
                if not srv and not ch:
                    m_any = re.search(
                        r"(?:discord|dc)(?:'?(?:ta|te|da|de)|\s+(?:da|de|ta|te))?\s+([a-zçğıöşü0-9_\-\s]{2,35}?)(?:'?[ae]|'?y[ae])?\s+(?:gir|katıl|bağlan)",
                        low,
                    )
                    if m_any:
                        srv = re.sub(r"^(?:da|de|ta|te|şu|o)\s+", "", m_any.group(1).strip()).strip()

                on_phone = bool(re.search(r"telefon(?:da|dan|umda)?\s+(?:discord|dc)", low))
                if srv or ch:
                    res = await run(
                        "discord_join_voice",
                        {"server": srv, "channel": ch, "duration_minutes": dur_min, "on_phone": on_phone},
                    )
                    if res.get("ok"):
                        target_lbl = " / ".join(x for x in (srv, ch) if x)
                        if dur_min > 0:
                            return f"Discord'da {target_lbl} ses kanalına girildi kral. {dur_min:g} dakika sonra otomatik çıkılacak."
                        return f"Discord'da {target_lbl} ses kanalına bağlanıldı kral."
                    return res.get("error", "Discord ses kanalına girilemedi.")

        # Generic Android UI Click by text: "telefonda Sese Katıl'a tıkla"
        m_ptap = re.search(r"telefon(?:da|dan)?\s+(.+?)(?:'?[ae]|'?y[ae])?\s+(?:tıkla|bas|dokun|seç)$", low)
        if m_ptap:
            lbl = m_ptap.group(1).strip().strip("\"'")
            res = await run("phone_tap_text", {"text": lbl})
            if res.get("ok"):
                return f"Telefonda {res.get('tapped', lbl)} butonuna tıklandı kral."
            return res.get("error", f"Telefonda {lbl} bulunamadı.")

        # ── 1. REHBER, WHATSAPP, SMS & TELEFON ARAMA ─────────────────────────
        m_save_c = re.search(r"rehbere\s*(?:kaydet|ekle)[:\s]+([a-zçğıöşü\s]+?)\s+(\+?\d[\d\s\-]{8,})$", low)
        if m_save_c:
            cname = m_save_c.group(1).strip().title()
            cphone = m_save_c.group(2).strip()
            res = await run("save_contact", {"name": cname, "phone": cphone})
            return f"{cname} ({res['contact']['phone']}) rehberime kaydedildi kral."

        # "Ahmet'e WhatsApp'tan ... yaz / mesaj at" OR "Ahmet'e mesaj at: ..."
        m_msg = re.search(
            r"^(.+?)(?:'?[ae]|'?y[ae])\s+(?:whatsapp(?:'tan|tan|dan)?\s+)?(?:mesaj\s*(?:at|gönder|yaz)|sms\s*(?:at|gönder|yaz)|yaz)[:\s]+(.+)$",
            low,
        )
        if m_msg:
            who = m_msg.group(1).strip()
            who_clean = re.sub(r"^(?:telefondan|lütfen|hemen)\s+", "", who).strip().title()
            msg_body = text[m_msg.start(2) :].strip().strip("\"'")
            is_sms = "sms" in low
            tool_name = "send_sms" if is_sms else "send_whatsapp"
            res = await run(tool_name, {"contact": who_clean, "message": msg_body})
            ch = "SMS" if is_sms else "WhatsApp"
            return f"{res.get('contact', who_clean)} kişisine {ch} mesajı hazırlandı kral: {msg_body}"

        # Reverse phrasing: "Ahmet'e 'geliyorum' diye mesaj at"
        m_msg2 = re.search(
            r"^(.+?)(?:'?[ae]|'?y[ae])\s+(.+?)\s+(?:diye\s+)?(?:whatsapp(?:'tan|tan)?\s+)?(?:mesaj\s*(?:at|gönder|yaz)|sms\s*(?:at|gönder))$",
            low,
        )
        if m_msg2:
            who_clean = re.sub(r"^(?:telefondan|lütfen|hemen)\s+", "", m_msg2.group(1).strip()).strip().title()
            msg_body = m_msg2.group(2).strip().strip("\"'")
            is_sms = "sms" in low
            tool_name = "send_sms" if is_sms else "send_whatsapp"
            res = await run(tool_name, {"contact": who_clean, "message": msg_body})
            ch = "SMS" if is_sms else "WhatsApp"
            return f"{res.get('contact', who_clean)} kişisine {ch} mesajı açıldı kral: {msg_body}"

        # Phone Call: "Ahmet'i ara", "0532... ara"
        m_call = re.search(r"^(.+?)(?:'?[ıiuü]|'?y[ıiuü])?\s+ara$", low)
        if m_call and not any(w in low for w in ("youtube", "google", "internette", "webde", "dosya")):
            who = m_call.group(1).strip().title()
            if len(who) >= 2 and who.lower() not in ("beni", "onu"):
                res = await run("call_contact", {"contact": who})
                return f"{res.get('contact', who)} aranıyor kral."

        # ── 2. PC -> TELEFON KOMUTLARI (ADB + Native APK) ────────────────────
        m_phone_app = re.search(
            r"telefon(?:dan|da|uma|umda)?\s+(.+?)(?:'?[aeıiuü]|'?y[aeıiuü])?\s+(?:gir|aç|başlat)",
            low,
        )
        if m_phone_app:
            app_name = re.sub(r"['’]?(?:a|e|ı|i|u|ü|ya|ye|yı|yi)$", "", m_phone_app.group(1).strip()).strip()
            client_actions.append({"type": "open_phone_app", "app_name": app_name})
            res = await run("phone_open_app", {"app_name": app_name})
            if res.get("ok"):
                return f"Telefonda {app_name} açıldı kral."
            return f"Telefonda {app_name} açma sinyali gönderildi kral."

        if any(k in low for k in ("telefonun şarjı", "telefon şarj", "telefon durumu", "telefon bağlı mı")):
            res = await run("phone_status", {})
            if res.get("ok"):
                return f"{res.get('model', 'Telefon')} bağlı, pil yüzde {res.get('battery_percent', '?')}."
            return res.get("error", "Bağlı telefon bulunamadı.")

        if any(k in low for k in ("telefonu bul", "telefonu çaldır", "telefonum nerede")):
            res = await run("phone_find_ring", {})
            return "Telefonu uyandırıp sesini açtım kral." if res.get("ok") else res.get("error", "Telefon bağlı değil.")

        if any(k in low for k in ("telefon bildirim", "telefondaki bildirim", "bildirimleri oku")):
            res = await run("phone_notifications", {})
            if res.get("ok"):
                items = res.get("notifications", [])
                if not items:
                    return "Telefonda yeni bildirim yok kral."
                summary = "; ".join(f"{n['title']}: {n['body']}" for n in items[:4])
                return f"Son bildirimler: {summary}"
            return res.get("error", "Bildirimler okunamadı.")

        # ── 3. HATIRLATICI & KALICI HAFIZA ───────────────────────────────────
        m_rem = re.search(r"(\d+)\s*(saniye|dakika|saat)\s*(?:sonra)?\s*(.+?)(?:\s*hatırlat|\s*alarm|\s*sayaç)?$", low)
        if m_rem and any(w in low for w in ("hatırlat", "sayaç", "alarm")):
            val = int(m_rem.group(1))
            unit = m_rem.group(2)
            mult = 1 if unit == "saniye" else (60 if unit == "dakika" else 3600)
            msg = m_rem.group(3).strip() or "Süre doldu kral"
            res = await run("set_reminder", {"message": msg, "delay_seconds": val * mult})
            return f"Kuruldu kral, {val} {unit} sonra saat {res['reminder']['fire_label']} olduğunda haber vereceğim."

        m_save_mem = re.search(r"(?:hafızaya\s*al|hatırla|unutma|kaydet)[:\s]+(.+)", low)
        if m_save_mem:
            raw_val = text[m_save_mem.start(1) :].strip()
            parts = raw_val.split(":", 1) if ":" in raw_val else [raw_val[:32], raw_val]
            await run("remember_fact", {"key": parts[0].strip(), "value": parts[-1].strip()})
            return f"Aklıma kazıdım kral: {raw_val}"

        # ── 4. CANLI BİLGİ: HAVA, DÖVİZ, HAFIZA ─────────────────────────────
        if "hava durumu" in low or "hava nasıl" in low:
            m_city = re.search(r"([a-zçğıöşü]+)(?:'da|'de|da|de)?\s+hava", low)
            default_city = str(load_config().get("user_location", "Istanbul") or "Istanbul")
            city = m_city.group(1).capitalize() if m_city and m_city.group(1) not in ("bugün", "şu", "an", "burada") else default_city
            res = await run("get_weather", {"city": city})
            if res.get("ok"):
                return (
                    f"{res['city']} şu an {res['temp_c']} derece, "
                    f"nem yüzde {res['humidity']}, rüzgar {res['wind_kmh']} kilometre."
                )
            return res.get("error", "Hava durumu alınamadı.")

        if any(k in low for k in ("dolar kaç", "euro kaç", "sterlin kaç", "döviz")):
            base = "EUR" if "euro" in low else ("GBP" if "sterlin" in low else "USD")
            res = await run("get_currency", {"base": base})
            if res.get("ok"):
                return f"Anlık {base} kuru {res['TRY']} TL kral."

        m_what_mem = re.search(r"^(.+?)\s+(?:neydi)\??$", low)
        if m_what_mem:
            topic = re.sub(r"^(?:şu|bu|o|benim|bizim)\s+", "", m_what_mem.group(1).strip()).strip()
            mem = search_memory(topic)
            if mem.get("matches"):
                top = mem["matches"][0]
                return f"Hafızamdan hatırladım kral — {top['key']}: {top['value']}."

        # ── 5. AKILLI MODLAR, GÜNLÜK ÖZET, YOUTUBE ÇAL, PENCERE, TEMİZLİK ────
        if any(k in low for k in ("günlük özet", "günaydın jarvis", "brifing", "günün özeti", "durum raporu")):
            default_city = str(load_config().get("user_location", "Istanbul") or "Istanbul")
            res = await run("daily_briefing", {"city": default_city})
            return res.get("summary", "Sistemler hazır kral.")

        m_play_yt = re.search(r"(?:youtube(?:'dan|'da|dan|da)?\s+)?(.+?)\s+(?:çal|müziğini aç|şarkısını aç)$", low)
        if m_play_yt and len(m_play_yt.group(1).strip()) >= 2:
            q = m_play_yt.group(1).strip()
            await run("play_youtube", {"query": q})
            return f"YouTube'da {q} direkt çalıyor kral."

        if any(k in low for k in ("pencereyi büyüt", "ekranı büyüt", "tam ekran yap")):
            await run("window_control", {"action": "maximize"})
            return "Pencere büyütüldü kral."
        if any(k in low for k in ("pencereyi küçült", "alta al")):
            await run("window_control", {"action": "minimize"})
            return "Pencere alta alındı."
        if any(k in low for k in ("pencereyi değiştir", "diğer pencereye geç")):
            await run("window_control", {"action": "switch"})
            return "Diğer pencereye geçtim."

        if any(k in low for k in ("sesi biraz aç", "sesi artır", "sesi yükselt")):
            await run("volume_relative", {"direction": "up", "steps": 6})
            return "Sesi artırdım kral."
        if any(k in low for k in ("sesi biraz kıs", "sesi azalt", "sesi düşür")):
            await run("volume_relative", {"direction": "down", "steps": 6})
            return "Sesi biraz kıstım kral."

        if any(k in low for k in ("oyun modu", "gaming mode")):
            res = await run("run_macro", {"mode": "gaming"})
            return "Oyun modu aktif kral: " + ", ".join(res.get("actions", [])) + "."
        if any(k in low for k in ("çalışma modu", "kod modu", "work mode")):
            res = await run("run_macro", {"mode": "work"})
            return "Çalışma modu hazır kral: " + ", ".join(res.get("actions", [])) + "."
        if any(k in low for k in ("gece modu", "chill modu", "night mode")):
            res = await run("run_macro", {"mode": "night"})
            return "Gece moduna geçtim kral: " + ", ".join(res.get("actions", [])) + "."
        if any(k in low for k in ("odak modu", "focus mode")):
            res = await run("run_macro", {"mode": "focus"})
            return "Odak modu aktif kral, ortalık tertemiz."

        if any(k in low for k in ("gereksiz dosyaları temizle", "temp temizle", "pc temizle", "sistemi temizle")):
            res = await run("cleanup_temp", {})
            return f"Temizlik tamam kral, {res.get('deleted_files', 0)} geçici dosya silindi, {res.get('freed_mb', 0)} megabayt yer açıldı."

        if any(k in low for k in ("ping kaç", "internet nasıl", "ağ bilgisi", "ip adresim")):
            res = await run("network_info", {})
            p = res.get("ping_ms")
            return f"Yerel IP adresin {res.get('lan_ip')}, internet ping gecikmesi {p if p is not None else 'ölçülemedi'} milisaniye kral."

        m_sched = re.search(r"(\d+)\s*dakika\s*sonra\s*(?:pc'?yi|bilgisayarı)?\s*kapat", low)
        if m_sched:
            mins = int(m_sched.group(1))
            await run("schedule_shutdown", {"minutes": mins})
            return f"Tamamdır kral, bilgisayar {mins} dakika sonra otomatik kapanacak."

        if any(k in low for k in ("kapatmayı iptal", "shutdown iptal")):
            await run("power_control", {"action": "cancel"})
            return "Zamanlı kapatma iptal edildi kral."

        for folder_key in ("indirilenler", "belgeler", "resimler", "masaüstü", "jarvis klasörü"):
            if folder_key in low and any(v in low for v in ("aç", "gir", "göster")):
                fk = "jarvis" if "jarvis" in folder_key else folder_key
                res = await run("open_folder", {"name": fk})
                if res.get("ok"):
                    return f"{folder_key.capitalize()} klasörü açıldı kral."

        # ── 6. SES, MEDYA, PANO, SÜREÇLER, GÜÇ, UYGULAMALAR ──────────────────
        m_vol = re.search(r"ses(?:i|ini)?\s*(?:yüzde\s*)?(\d{1,3})", low)
        if m_vol:
            lvl = max(0, min(100, int(m_vol.group(1))))
            await run("set_volume", {"percent": lvl})
            return f"Ses yüzde {lvl} oldu kral."

        if any(k in low for k in ("sesi kapat", "sustur", "mute")):
            await run("media_control", {"action": "mute"})
            return "Sesi kapattım."

        if any(k in low for k in ("müziği durdur", "şarkıyı durdur", "oynat", "devam ettir", "play", "pause")):
            await run("media_control", {"action": "play_pause"})
            return "Medyayı değiştirdim kral."

        if any(k in low for k in ("sonraki şarkı", "şarkıyı geç", "next track")):
            await run("media_control", {"action": "next"})
            return "Sonraki parçaya geçtim."

        if any(k in low for k in ("önceki şarkı", "previous track")):
            await run("media_control", {"action": "prev"})
            return "Önceki parçaya döndüm."

        if any(k in low for k in ("panoda ne var", "kopyaladığım", "clipboard")):
            res = await run("read_clipboard", {})
            return f"Panoda şu var: {res.get('text') or 'boş'}"

        if any(k in low for k in ("en çok ram", "hangi uygulama kasıyor", "aktif süreçler")):
            res = await run("top_processes", {})
            top3 = ", ".join(f"{p['name']} yüzde {p['ram_pct']}" for p in res.get("processes", [])[:3])
            return f"En çok RAM yiyenler: {top3}."

        m_yt = re.search(r"youtube(?:'da|da|\s+üzerinde)?\s+(.+?)\s*(?:ara|aç|çal)$", low)
        if m_yt:
            q = m_yt.group(1).strip()
            await run("web_search", {"query": q, "site": "youtube"})
            return f"YouTube'da {q} açtım kral."

        m_g = re.search(r"(?:google(?:'da|da)?|internette|webde)\s+(.+?)\s*(?:ara|bul)$", low)
        if m_g:
            q = m_g.group(1).strip()
            await run("web_search", {"query": q, "site": "google"})
            return f"Tarayıcıda {q} arıyorum."

        if any(k in low for k in ("ekran görüntüsü", "ss al", "screenshot")):
            res = await run("capture_screenshot", {})
            return "Ekran görüntüsü alındı kral." if res.get("ok") else "Ekran görüntüsü alınamadı."

        if any(k in low for k in ("bilgisayarı kilitle", "ekranı kilitle", "pc kilitle", "lock pc")):
            await run("power_control", {"action": "lock"})
            return "PC kilitlendi kral."

        if any(k in low for k in ("uyku moduna", "pc uyut", "bilgisayarı uyut")):
            await run("power_control", {"action": "sleep"})
            return "PC uyku moduna geçiyor."

        if any(k in low for k in ("bilgisayarı kapat", "pc kapat", "pc'yi kapat")):
            await run("power_control", {"action": "shutdown"})
            return "PC 5 saniye içinde kapanıyor."

        if any(k in low for k in ("yeniden başlat", "restart")):
            await run("power_control", {"action": "restart"})
            return "PC 5 saniye içinde yeniden başlıyor."

        if any(k in low for k in ("sistem durumu", "sistem ne durumda", "pc ne durumda", "cpu kaç", "ram kaç")):
            s = get_system_telemetry()
            return (
                f"Sistem serin kral. İşlemci yüzde {s['cpu_percent']}, "
                f"RAM yüzde {s['ram_percent']} ({s['ram_used_gb']} gigabayt kullanımda), "
                f"diskte {s['disk_free_gb']} gigabayt boş yer var."
            )

        if any(k in low for k in ("saat kaç", "bugün günlerden", "tarih ne")):
            now = datetime.datetime.now()
            return f"Saat {now.strftime('%H:%M')}, tarih {now.strftime('%d.%m.%Y')}."

        m_note = re.search(r"not al[:\s]+(.+)", low)
        if m_note:
            note_text = text[m_note.start(1) :].strip()
            await run("manage_notes", {"action": "add", "content": note_text})
            return f"Not alındı kral: {note_text}"

        if any(k in low for k in ("notlarım", "notları oku", "notları göster")):
            res = await run("manage_notes", {"action": "list"})
            notes = res.get("notes", [])
            if not notes:
                return "Kayıtlı not yok kral."
            return "Son notların: " + "; ".join(n["text"] for n in notes[-5:])

        m_close = re.search(r"(.+?)(?:'?[ıiuü]|'?y[ıiuü])?\s+kapat$", low)
        if m_close and not any(w in low for w in ("bilgisayar", "pc", "ses")):
            app_name = m_close.group(1).strip()
            res = await run("close_app", {"name": app_name})
            return f"{app_name} kapandı kral." if res.get("ok") else res.get("error", f"{app_name} kapatılamadı.")

        m_open_tr = re.search(
            r"^(?:bi\s+|bir\s+|şu\s+)?(.+?)(?:'?(?:a|e|ı|i|u|ü|ya|ye|yı|yi|yu|yü))?\s+(?:aç|açsana|gir|girsene|başlat|çalıştır)$",
            low,
        )
        m_open_en = re.search(r"^(?:open|launch|start|run)\s+(.+)$", low)
        target_app = None
        if m_open_tr:
            target_app = m_open_tr.group(1).strip()
        elif m_open_en:
            target_app = m_open_en.group(1).strip()

        if target_app and target_app not in ("beni", "sesi", "onu", "pc", "bilgisayarı", "bilgisayar", "müziği"):
            res = await run("open_app", {"name": target_app})
            if res.get("ok"):
                return f"{res.get('launched', target_app)} açıldı kral."
            return res.get("error", f"{target_app} bulunamadı.")

        if any(k in low for k in ("masaüstünü göster", "pencereleri küçült")):
            await run("press_hotkey", {"keys": ["win", "d"]})
            return "Masaüstüne geçtim."

        return None

    async def _run_offline_human_chat(self, text: str, tool_logs: list[dict[str, Any]], rate_limited: bool = False) -> str:
        low = _tr_lower(text).strip()
        words = set(re.findall(r"[a-zçğıöşü0-9]+", low))
        hour = datetime.datetime.now().hour

        if words.intersection({"hey", "selam", "merhaba", "sa", "slm", "alo", "yo", "kral", "kanka", "jarvis"}):
            if 0 <= hour < 6:
                return random.choice([
                    "Hey kral, gece mesaisi devam ediyor! Söyle ne yapalım?",
                    "Buradayım kral, gözüm açık! Ne açayım sana?",
                ])
            return random.choice(["Hey kral, dinliyorum seni!", "Buradayım, söyle bakalım ne lazım?"])

        if any(w in low for w in ("naber", "nasılsın", "napıyon", "napıyorsun")):
            return random.choice([
                "Bomba gibiyim kral, işlemciler serin. Sende ne var ne yok?",
                "Her şey yolunda, seni bekliyordum. Oyun mu açalım, muhabbet mi?",
            ])

        if any(w in low for w in ("teşekkür", "sağ ol", "sağol", "eyvallah", "kralsın", "adamsın")):
            return random.choice(["Rica ederim kral, her zaman!", "Ne demek, görevimiz bu!"])

        m_res = re.search(r"(.+?)\s+(?:nedir|kimdir|araştır|anlat)$", low)
        if m_res:
            topic = m_res.group(1).strip()
            wiki = await execute_tool("lookup_knowledge", {"query": topic})
            if wiki.get("ok"):
                tool_logs.append({"tool": "lookup_knowledge", "args": {"query": topic}, "result": wiki})
                return f"{wiki['title']}: {wiki['summary'][:300]}"

        if rate_limited:
            return (
                "Ücretsiz anonim bulut sunucusu şu an 45 saniyelik bekleme kotasına girdi kral. "
                "Ayarlar'a ücretsiz Groq (console.groq.com) veya sansürsüz OpenRouter anahtarı eklersen "
                "sıfır bekleme ve 0.2 saniye hızla sınırsız sohbet ederim; PC ve telefon komutlarını şu an anında yapabilirim."
            )

        return (
            "Şu an bulut AI yanıt vermedi kral ama tüm PC uygulamalarını, telefon kontrolünü, WhatsApp mesajlarını, "
            "hava durumunu ve hafıza komutlarını anında çalıştırabilirim."
        )
