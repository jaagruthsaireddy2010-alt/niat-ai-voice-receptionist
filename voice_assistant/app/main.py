import os
import sys
import asyncio
import json
import time
from datetime import datetime, timezone
from datetime import datetime, timezone

os.environ["PYTHONIOENCODING"] = "utf-8"
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from typing import Dict, List, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Response, Request, Depends, HTTPException, Query, Depends, HTTPException, Query, Depends, HTTPException, Query
from pydantic import BaseModel
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import base64

# CRITICAL: load .env BEFORE importing services that read env vars at module level
load_dotenv()  # CWD-relative
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", "..", ".env"))

from voice_assistant.app.services.llm import llm_service, clip_spoken_reply, reply_was_cut
from voice_assistant.app.services.tts import tts_service
from voice_assistant.app.services.audio_stream import AudioStreamManager
from voice_assistant.app.services.stt import STTService
from voice_assistant.app.services.call_summary import extract_call_summary, is_closing_reply
from voice_assistant.app.services.call_db import save_call_record, list_calls, delete_call
from voice_assistant.app.services.rag import rag_service
from voice_assistant.app.services.supabase_service import (
    get_current_user,
    get_settings,
    get_user_dashboard_data,
    list_all_viewers,
    require_owner,
    save_supabase_call,
    update_settings,
    update_user_profile,
    verify_supabase_token,
)
from voice_assistant.app.services.supabase_service import (
    get_current_user,
    get_settings,
    get_user_dashboard_data,
    list_all_viewers,
    require_owner,
    save_supabase_call,
    update_settings,
    update_user_profile,
    verify_supabase_token,
)
from voice_assistant.app.api.llm_stream import router as llm_stream_router
from voice_assistant.app.languages import (
    LANG_NAMES,
    LANGUAGE_FILLERS,
    CONFIRM,
    SWITCH_ACK,
    RETRY,
    UNSUPPORTED,
    CLARIFY_HI_MR,
    resolve_language_choice,
    detect_language_switch,
)
from voice_assistant.app.phone_parser import is_asking_for_phone, process_phone_turn

FILLER_AUDIO_CACHE = {}  # Global cache to eliminate filler TTS latency
AUTO_HANGUP_DELAY_SEC = 1.0
INACTIVITY_TIMEOUT_SEC = 15.0

INACTIVITY_FAREWELLS = {
    "en": "Thank you, your call has ended.",
    "hi": "धन्यवाद, आपकी कॉल समाप्त हो गई है।",
    "te": "ధన్యవాదాలు, మీ కాల్ ముగిసింది.",
    "ta": "நன்றி, உங்கள் அழைப்பு முடிந்துவிட்டது.",
    "kn": "ಧನ್ಯವಾದಗಳು, ನಿಮ್ಮ ಕರೆ ಮುಗಿದಿದೆ.",
    "mr": "धन्यवाद, तुमचा कॉल समाप्त झाला आहे.",
    "bn": "ধন্যবাদ, আপনার কলটি শেষ হয়েছে।",
}


def safe_print(*args, **kwargs):
    try:
        text = " ".join(str(a) for a in args)
        print(text.encode("utf-8", errors="replace").decode("utf-8", errors="replace"), **kwargs)
    except Exception:
        pass


def _clean_origin(val: str) -> str:
    return val.strip().strip("\"'").strip("\u200b\ufeff").rstrip("/").lower()


IS_PROD = os.getenv("ENV", "development").strip().lower() == "production"
_raw_origins = next(
    (v for k, v in os.environ.items() if k.strip() == "ALLOWED_ORIGINS" and v.strip()),
    "http://localhost:5173,http://127.0.0.1:5173",
)
ALLOWED_ORIGINS = [_clean_origin(o) for o in _raw_origins.split(",") if _clean_origin(o)]
safe_print(f"[Security] IS_PROD={IS_PROD} | ALLOWED_ORIGINS={ALLOWED_ORIGINS}")

app = FastAPI(
    title="AI Voice Receptionist",
    version="2.1.0",
    docs_url=None if IS_PROD else "/docs",
    redoc_url=None if IS_PROD else "/redoc",
    openapi_url=None if IS_PROD else "/openapi.json",
)
app.include_router(llm_stream_router, prefix="/api")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), geolocation=(), microphone=(self)"
    return response


class ConversationSession:
    def __init__(self, websocket: WebSocket, session_id: str, user_id: Optional[str] = None):
        self.websocket = websocket
        self.session_id = session_id
        self.user_id = user_id
        self.conversation_history: List[Dict[str, str]] = []
        self.full_transcript: List[Dict[str, str]] = []  # Never truncated; used for post-call summary
        self.audio_manager = AudioStreamManager()
        self.is_processing = False
        self.processing_lock = asyncio.Lock()
        self.ai_speaking = False
        self.transcript_buffer = ""
        self.question_count = 0
        self.stream_sid = None  # For Twilio
        self.is_twilio = False
        self.audio_encoding = "linear16"
        self.sample_rate = 16000
        self.tts_sample_rate = 24000
        self.audio_container = None
        self.stt_service = None

        self.awaiting_language = True
        self.preferred_language: Optional[str] = None

        self.ECHO_COOLDOWN = 0.25
        self.ai_stopped_at: float = 0.0
        self.interrupted_at: float = 0.0
        self.pending_utterance = ""
        self._speak_watchdog: Optional[asyncio.Task] = None

        self.phone_buffer = ""
        self.collected_phone: Optional[str] = None
        self.stt_phone_mode = False

        # Post-call summary + 3-second cancelable auto-hangup state
        self._pending_hangup = False
        self._hangup_task: Optional[asyncio.Task] = None
        self._summary_task: Optional[asyncio.Task] = None
        self._latest_summary: Optional[Dict[str, object]] = None
        self._inactivity_task: Optional[asyncio.Task] = None
        self.started_at: float = time.time()
        self.started_at_iso: str = datetime.now(timezone.utc).isoformat()
        self._call_saved: bool = False
        self._ending_on_inactivity = False
        self._audio_done_event = asyncio.Event()
        self._tts_streaming = False
        self._audio_seq = 0
        self._last_played_audio_id = 0
        self.used_fillers: set = set()

    def _record_turn(self, role: str, content: str):
        if content and content.strip():
            self.full_transcript.append({"role": role, "content": content.strip()})

    def _cancel_pending_hangup(self, reason: str = ""):
        """If the caller speaks during the 3-second closing window, cancel hangup and resume."""
        was_pending = self._pending_hangup or (self._hangup_task and not self._hangup_task.done())
        if was_pending:
            safe_print(f"[Call End] Auto-hangup canceled ({reason}) — resuming conversation")
            if reason != "cleanup":
                try:
                    asyncio.create_task(
                        self.send_message({"type": "hangup_countdown", "seconds": 0})
                    )
                except RuntimeError:
                    pass
        self._pending_hangup = False
        if self._hangup_task and not self._hangup_task.done():
            self._hangup_task.cancel()
        self._hangup_task = None

    def _start_summary_generation(self):
        """Kick off post-call summary extraction in the background while Priya says goodbye."""
        if self._summary_task and not self._summary_task.done():
            self._summary_task.cancel()
        snapshot = list(self.full_transcript)

        async def _run():
            try:
                summary = await extract_call_summary(
                    llm_service=llm_service,
                    full_transcript=snapshot,
                    preferred_language=self.preferred_language,
                    known_phone=self.collected_phone,
                )
                self._latest_summary = summary
                return summary
            except Exception as e:
                safe_print(f"[Summary] Background extraction error: {e}")
                return {}

        self._summary_task = asyncio.create_task(_run())

    def _cancel_inactivity_timer(self):
        if self._inactivity_task and not self._inactivity_task.done():
            self._inactivity_task.cancel()
        self._inactivity_task = None

    def _arm_inactivity_timer(self):
        """Speak a closing line and return partial details if the caller stays silent for 15 seconds."""
        self._cancel_inactivity_timer()
        if self._pending_hangup or self._ending_on_inactivity or self.ai_speaking or self.is_processing:
            return

        async def _timeout():
            try:
                await asyncio.sleep(INACTIVITY_TIMEOUT_SEC)
                if (
                    self.ai_speaking
                    or self.is_processing
                    or self._pending_hangup
                    or self._ending_on_inactivity
                    or self.transcript_buffer.strip()
                ):
                    return
                safe_print(f"[Call End] No speech for {INACTIVITY_TIMEOUT_SEC:.0f}s — speaking farewell")
                self._ending_on_inactivity = True
                self.ai_speaking = True
                self._audio_done_event.clear()

                has_user_turn = any(m.get("role") == "user" for m in self.full_transcript)
                summary_task = (
                    asyncio.create_task(self._finalize_and_push_summary(ended_reason="inactivity"))
                    if has_user_turn
                    else None
                )

                farewell = INACTIVITY_FAREWELLS.get(
                    self.preferred_language or "en", INACTIVITY_FAREWELLS["en"]
                )
                await self.send_message({"type": "ai_response", "text": farewell})
                await self.send_status("speaking")
                sent = await self._tts_chunk(farewell)

                if sent:
                    if self.is_twilio:
                        await asyncio.sleep(3.0)
                    else:
                        try:
                            await asyncio.wait_for(self._audio_done_event.wait(), timeout=6.0)
                        except asyncio.TimeoutError:
                            pass

                if summary_task:
                    try:
                        await asyncio.wait_for(summary_task, timeout=8.0)
                    except Exception:
                        pass

                self.ai_speaking = False
                await self.send_message({"type": "call_ended", "reason": "inactivity"})
            except asyncio.CancelledError:
                pass

        self._inactivity_task = asyncio.create_task(_timeout())

    async def _finalize_and_push_summary(self, ended_reason: str = "completed"):
        """Ensure summary extraction finishes, save to Supabase from backend only, and push to UI."""
        if not self.full_transcript or self._call_saved:
            return
        self._call_saved = True

        summary = None
        if ended_reason == "completed" and self._summary_task:
            try:
                summary = await asyncio.wait_for(self._summary_task, timeout=8.0)
            except Exception:
                summary = self._latest_summary
        if not summary:
            summary = await extract_call_summary(
                llm_service=llm_service,
                full_transcript=list(self.full_transcript),
                preferred_language=self.preferred_language,
                known_phone=self.collected_phone,
                ended_reason=ended_reason,
            )

        ended_at_iso = datetime.now(timezone.utc).isoformat()
        elapsed = max(0, int(time.time() - self.started_at))
        duration_str = f"{elapsed // 60:02d}:{elapsed % 60:02d}"
        summary = summary or {}
        summary["duration"] = duration_str

        if self.user_id:
            try:
                saved = await save_supabase_call(
                    user_id=self.user_id,
                    session_id=self.session_id,
                    started_at_iso=self.started_at_iso,
                    ended_at_iso=ended_at_iso,
                    duration_seconds=elapsed,
                    transcript=list(self.full_transcript),
                    is_lead=bool(summary.get("is_lead", False)),
                    ended_reason=ended_reason,
                    summary=summary,
                )
                summary["call_date"] = saved["call_date"]
                summary["call_time"] = saved["call_time"]
                safe_print(f"[Supabase] Saved call {saved['id']} for user {self.user_id}")
            except Exception as db_err:
                self._call_saved = False
                safe_print(f"[Supabase] Save error: {db_err}")
        else:
            try:
                saved = save_call_record(
                    session_id=self.session_id,
                    summary=summary,
                    duration=duration_str,
                    ended_reason=ended_reason,
                )
                summary["call_number"] = saved["call_number"]
                summary["call_date"] = saved["call_date"]
                summary["call_time"] = saved["call_time"]
            except Exception as db_err:
                safe_print(f"[DB] Save error: {db_err}")

        self._latest_summary = summary
        await self.send_message({"type": "call_summary", "summary": summary})
        safe_print(f"[Summary] Pushed final Call Summary ({ended_reason})")

    def _schedule_hangup(self, delay: float = AUTO_HANGUP_DELAY_SEC):
        """Wait 3 seconds after closing audio finishes; if caller stays silent, push summary and end call."""
        if self._hangup_task and not self._hangup_task.done():
            self._hangup_task.cancel()

        async def _countdown():
            try:
                safe_print(f"[Call End] Waiting {delay:.1f}s before ending call (caller can still speak)...")
                await self.send_message({"type": "hangup_countdown", "seconds": int(round(delay))})
                await asyncio.sleep(delay)
                if not self._pending_hangup or self.is_processing or self.ai_speaking or self.transcript_buffer.strip():
                    return
                safe_print("[Call End] Countdown finished — pushing summary and ending call")
                self._pending_hangup = False
                await self.send_message({"type": "hangup_countdown", "seconds": 0})
                await self._finalize_and_push_summary()
                await self.send_message({"type": "call_ended", "reason": "completed"})
            except asyncio.CancelledError:
                pass

        self._hangup_task = asyncio.create_task(_countdown())

    async def send_message(self, message: dict):
        try:
            await self.websocket.send_text(json.dumps(message))
        except Exception:
            pass

    async def send_status(self, status: str, **kwargs):
        await self.send_message(self.audio_manager.create_status_message(status, **kwargs))

    async def initialize_stt(self):
        try:
            self.stt_service = STTService()
            await self.stt_service.connect(
                on_transcript=self.on_transcript,
                on_utterance_end=self.on_utterance_end,
                encoding=self.audio_encoding,
                sample_rate=self.sample_rate,
                languages=["en"],
                keyterms=["English", "Hindi", "Tamil", "Telugu", "Kannada", "Marathi", "Bengali"],
            )
        except Exception as e:
            safe_print(f"[Session] STT background init failed: {e}")
            await self.send_message(self.audio_manager.create_error_message(f"STT Connection Failed: {e}"))

    async def on_transcript(self, text: str, is_final: bool, speech_final: bool):
        text = text.replace("(", "").replace(")", "").replace("-", "").replace(",", "")

        if self.ai_speaking:
            return

        stripped = text.strip()
        if not stripped or (len(stripped) == 1 and not stripped.isdigit()) or stripped.lower() in {
            "um", "uh", "ah", "oh", "hmm", "hm", "mhm", "mm",
        }:
            if is_final or speech_final:
                safe_print(f"[Noise filter] Ignored noise: '{stripped}'")
            return

        now = time.time()
        if self.ai_stopped_at > 0 and (now - self.ai_stopped_at) < self.ECHO_COOLDOWN:
            safe_print(f"[Echo filter] Ignored: '{text}'")
            return
        if self.interrupted_at > 0 and (now - self.interrupted_at) < self.ECHO_COOLDOWN:
            return

        # Caller spoke -> cancel inactivity timeout (and any 3-second closing countdown)
        self._cancel_inactivity_timer()
        if self._pending_hangup:
            self._cancel_pending_hangup("caller spoke")

        if (speech_final or is_final) and text.strip():
            self._merge_transcript(text)
            await self.send_message(
                self.audio_manager.create_transcript_message(self.transcript_buffer.strip(), False, False)
            )
        elif text.strip():
            current_live = (self.transcript_buffer + " " + text).strip()
            await self.send_message(
                self.audio_manager.create_transcript_message(current_live, False, False)
            )

    def _merge_transcript(self, text: str):
        """Deepgram resends the phrase as it grows. Don't paste it on twice."""
        piece = text.strip()
        buf = self.transcript_buffer.strip()
        if not buf or piece.startswith(buf) or buf in piece:
            self.transcript_buffer = piece
        elif piece in buf:
            return
        else:
            self.transcript_buffer = f"{buf} {piece}"

    async def on_utterance_end(self):
        text = self.transcript_buffer.strip()
        if not text:
            await self.send_message(self.audio_manager.create_transcript_message("", True, True))
            return
        if self._pending_hangup:
            self._cancel_pending_hangup("new utterance")
        if self.ai_speaking or self.is_processing:
            self.pending_utterance = text
            self.transcript_buffer = ""
            safe_print(f"[Turn] Held until the line is free: '{text}'")
            return
        self.transcript_buffer = ""
        await self._dispatch_utterance(text)

    async def _dispatch_utterance(self, text: str):
        self._cancel_inactivity_timer()
        self._cancel_pending_hangup("dispatching new turn")
        self.is_processing = True
        await self.send_message(
            self.audio_manager.create_transcript_message(text, True, True)
        )
        if self.awaiting_language:
            asyncio.create_task(self.handle_language_choice(text))
        else:
            switch_to = detect_language_switch(text)
            if switch_to and switch_to != self.preferred_language:
                self._record_turn("user", text)
                asyncio.create_task(self.switch_language(switch_to))
            else:
                asyncio.create_task(
                    self.process_user_input(text, language_code=self.preferred_language)
                )

    def _take_pending(self) -> str:
        pending = (self.pending_utterance or "").strip()
        self.pending_utterance = ""
        return pending

    async def _run_pending(self):
        pending = self._take_pending()
        if pending and not self.ai_speaking and not self.is_processing:
            safe_print(f"[Turn] Running held phrase: '{pending}'")
            await self._dispatch_utterance(pending)
        elif not self.ai_speaking and not self.is_processing and not self._pending_hangup and not self._ending_on_inactivity:
            self._arm_inactivity_timer()

    async def handle_language_choice(self, user_text: str):
        """First turn: lock the call to a supported language, or say we can't."""
        choice = {"kind": "", "code": None, "passthrough": False}
        async with self.processing_lock:
            try:
                self._record_turn("user", user_text)
                choice = resolve_language_choice(user_text)
                kind = choice["kind"]
                code = choice["code"]
                safe_print(f"[Language] '{user_text}' → {kind} {code or ''}")

                if kind == "chosen" and code:
                    self.preferred_language = code
                    self.awaiting_language = False
                    tts_service.set_language(code)
                    await self._lock_stt_language(code)
                    if choice["passthrough"]:
                        _lang_filler = {
                            "i", "wanna", "want", "to", "go", "ahead", "with", "speak", "talk",
                            "use", "choose", "select", "prefer", "continue", "please", "can",
                            "we", "in", "lets", "let's", "the", "language", "my", "is", "like",
                            "would", "ok", "okay", "yes", "yeah", "sure", "just",
                            "english", "hindi", "tamil", "telugu", "kannada", "marathi", "bengali",
                        }
                        extra_words = [
                            w for w in user_text.lower().replace(".", " ").replace(",", " ").split()
                            if w not in _lang_filler
                        ]
                        if not extra_words:
                            choice["passthrough"] = False
                    if choice["passthrough"]:
                        await self._speak_direct(SWITCH_ACK[code])
                    else:
                        await self._speak_direct(CONFIRM[code])
                elif kind == "unsupported":
                    await self._speak_direct(UNSUPPORTED)
                elif kind == "clarify":
                    await self._speak_direct(CLARIFY_HI_MR)
                else:
                    await self._speak_direct(RETRY)
            except Exception as e:
                safe_print(f"[Language] Error: {e}")
                self.ai_speaking = False
                await self.send_message(self.audio_manager.create_error_message(str(e)))
            finally:
                self.is_processing = False

        if (
            choice["kind"] == "chosen"
            and choice["passthrough"]
            and self.preferred_language
        ):
            await self.process_user_input(user_text, language_code=self.preferred_language)
        else:
            await self._run_pending()

    async def switch_language(self, code: str):
        async with self.processing_lock:
            try:
                self.preferred_language = code
                self.awaiting_language = False
                tts_service.set_language(code)
                await self._lock_stt_language(code)
                await self._speak_direct(SWITCH_ACK[code])
                safe_print(f"[Language] Switched to {code}")
            except Exception as e:
                safe_print(f"[Language] Switch error: {e}")
                await self.send_message(self.audio_manager.create_error_message(str(e)))
            finally:
                self.is_processing = False
        await self._run_pending()

    async def _lock_stt_language(self, code: str):
        if not self.stt_service:
            return
        try:
            await self.stt_service.reconnect([code], phone_mode=False)
            self.stt_phone_mode = False
            safe_print(f"[STT] Locked to {LANG_NAMES.get(code, code)}")
        except Exception as e:
            safe_print(f"[STT] Could not lock language, keeping previous session: {e}")

    async def _set_stt_phone_mode(self, enabled: bool):
        if not self.stt_service or self.stt_phone_mode == enabled:
            return
        base_lang = self.preferred_language
        if enabled:
            langs = [base_lang, "en"] if (base_lang and base_lang != "en") else ["en"]
        else:
            langs = [base_lang] if base_lang else None
        try:
            await self.stt_service.reconnect(langs, phone_mode=enabled)
            self.stt_phone_mode = enabled
            safe_print(f"[STT] Phone mode {'ON' if enabled else 'OFF'}")
        except Exception as e:
            safe_print(f"[STT] Phone mode switch failed: {e}")

    async def _speak_direct(self, text: str):
        self.ai_speaking = True
        self.audio_manager.start_speaking()
        await self.send_status("speaking")
        await self.send_message(self.audio_manager.create_response_message(text))
        self.conversation_history.append({"role": "assistant", "content": text})
        self._record_turn("assistant", text)
        try:
            await self._tts_chunk(text)
        finally:
            self.audio_manager.stop_speaking()
            self.audio_manager.reset_interrupt()
            if self.is_twilio:
                self.ai_speaking = False
                self.ai_stopped_at = time.time()
            else:
                self._arm_speak_watchdog()

    async def process_user_input(self, user_text: str, language_code: str = None):
        async with self.processing_lock:
            if not user_text.strip():
                self.is_processing = False
                return

            self.is_processing = True
            language_name = LANG_NAMES.get(language_code or "", "")
            if language_name:
                safe_print(f"[User] ({language_name}) {user_text}")
            else:
                safe_print(f"[User] {user_text}")

            try:
                await self.send_status("processing", transcript=user_text)

                full_response = await self._stream_llm_tts_pipeline(
                    user_text, language_name=language_name or None
                )
                safe_print(f"[AI] {full_response}")

                self.conversation_history.append({"role": "user", "content": user_text})
                self.conversation_history.append({"role": "assistant", "content": full_response})
                if len(self.conversation_history) > 20:
                    self.conversation_history = self.conversation_history[-20:]

                self._record_turn("user", user_text)
                self._record_turn("assistant", full_response)

                # Closing thank-you detected -> extract full summary now and arm 3-second auto-hangup
                if is_closing_reply(full_response):
                    safe_print("[Call End] Closing reply detected — generating post-call summary")
                    self._pending_hangup = True
                    self._start_summary_generation()
                    if self.is_twilio or not self.ai_speaking:
                        self._schedule_hangup(AUTO_HANGUP_DELAY_SEC)

                await self.send_status("listening")

            except Exception as e:
                safe_print(f"[Session] Error: {e}")
                self.ai_speaking = False
                await self.send_message(self.audio_manager.create_error_message(str(e)))
            finally:
                self.is_processing = False
        await self._run_pending()

    async def _stream_llm_tts_pipeline(self, user_text: str, language_name: str = None) -> str:
        self.ai_speaking = True
        self._tts_streaming = True
        self._cancel_inactivity_timer()
        self.audio_manager.start_speaking()
        await self.send_status("processing")

        # 1. Non-repeating per-language fillers (only fires if reply takes > FILLER_FIRST_TRIGGER)
        from voice_assistant.app.constants import FILLER_FIRST_TRIGGER, FILLER_INTERVAL
        self.question_count += 1
        lang_code = self.preferred_language if self.preferred_language in LANGUAGE_FILLERS else "en"

        t_start = time.perf_counter()
        t_first_token: Optional[float] = None
        t_first_sentence: Optional[float] = None
        t_first_audio: Optional[float] = None

        raw_response = ""
        spoken = ""
        ENDERS = {'.', '!', '?', '।'}
        CLAUSE_ENDERS = {',', ':', ';'}
        first_queued = False
        first_audio_sent = False
        stopped_early = False

        # 2. Background filler timer (audio-only, never shown in chatbox, never repeats a used phrase)
        async def filler_timer():
            try:
                await asyncio.sleep(FILLER_FIRST_TRIGGER)
                while not first_audio_sent and not self.audio_manager.is_interrupted:
                    phrase = self._get_unused_filler(lang_code)
                    if not phrase:
                        return
                    sent = await self._tts_chunk_filler(
                        phrase, should_abort=lambda: first_audio_sent
                    )
                    if sent:
                        self.used_fillers.add(phrase)
                    else:
                        return
                    await asyncio.sleep(FILLER_INTERVAL)
            except asyncio.CancelledError:
                pass

        timer_task = asyncio.create_task(filler_timer())

        tts_queue: asyncio.Queue = asyncio.Queue()

        def mark_first_audio():
            nonlocal first_audio_sent, t_first_audio
            if not first_audio_sent:
                first_audio_sent = True
                t_first_audio = time.perf_counter()
                timer_task.cancel()

        async def tts_worker():
            while True:
                sentence = await tts_queue.get()
                try:
                    if sentence is None:
                        return
                    if self.audio_manager.is_interrupted:
                        continue
                    if not first_audio_sent:
                        await self.send_status("speaking")
                    await self._tts_chunk(sentence, on_before_send=mark_first_audio)
                finally:
                    tts_queue.task_done()

        worker_task = asyncio.create_task(tts_worker())

        def queue_sentence(sentence_text: str):
            nonlocal t_first_sentence, first_queued
            first_queued = True
            if t_first_sentence is None:
                t_first_sentence = time.perf_counter()
            tts_queue.put_nowait(sentence_text)

        try:
            llm_user_text = user_text
            last_ai = next(
                (m["content"] for m in reversed(self.conversation_history) if m["role"] == "assistant"),
                "",
            )
            asking_phone = is_asking_for_phone(last_ai) and not self.collected_phone
            phone_note, self.phone_buffer, confirmed_phone = process_phone_turn(
                user_text, self.phone_buffer, asking_phone
            )
            if confirmed_phone:
                self.collected_phone = confirmed_phone
                safe_print(f"[Phone Parser] Confirmed: {confirmed_phone}")
            elif self.phone_buffer:
                safe_print(f"[Phone Parser] Partial: {self.phone_buffer} ({len(self.phone_buffer)}/10)")
            if phone_note:
                llm_user_text = f"{user_text}\n{phone_note}"
            elif self.collected_phone:
                spaced_phone = " ".join(self.collected_phone)
                llm_user_text = (
                    f"{user_text}\n"
                    f"[Phone already confirmed: {spaced_phone}. Do NOT ask for the phone number again.]"
                )

            # Retrieve local business facts in <1ms (skipped while collecting phone digits)
            rag_context = "" if asking_phone else rag_service.retrieve(user_text)

            # 3. Stream LLM tokens while tts_worker synthesizes completed sentences concurrently
            async for token in llm_service.get_response_stream(
                self.conversation_history,
                llm_user_text,
                language_name=language_name,
                rag_context=rag_context,
            ):
                if self.audio_manager.is_interrupted or stopped_early:
                    break
                if t_first_token is None and token.strip():
                    t_first_token = time.perf_counter()
                raw_response += token
                cut_now = reply_was_cut(raw_response)
                allowed = clip_spoken_reply(raw_response)
                if len(allowed) < len(spoken):
                    stopped_early = True
                    break

                fresh = allowed[len(spoken):]
                if not fresh:
                    if cut_now:
                        stopped_early = True
                        break
                    continue

                while fresh and not stopped_early:
                    end_at = -1
                    for i, ch in enumerate(fresh):
                        if ch in ENDERS and i >= 8:
                            end_at = i
                            break
                        # Split the first chunk at a comma/colon + space to eliminate 2s TTS waits on long replies
                        if (
                            not first_queued
                            and ch in CLAUSE_ENDERS
                            and i >= 14
                            and i + 1 < len(fresh)
                            and fresh[i + 1].isspace()
                        ):
                            end_at = i
                            break
                    if end_at < 0:
                        break
                    sentence = fresh[:end_at + 1].strip()
                    fresh = fresh[end_at + 1:]
                    spoken = (spoken + " " + sentence).strip()
                    queue_sentence(sentence)
                    if spoken.count(".") + spoken.count("!") + spoken.count("?") + spoken.count("।") >= 4:
                        stopped_early = True
                        break
                if cut_now:
                    tail = fresh.strip()
                    if tail:
                        spoken = (spoken + " " + tail).strip()
                        queue_sentence(tail)
                    stopped_early = True
                    break

            if not stopped_early and not self.audio_manager.is_interrupted:
                allowed = clip_spoken_reply(raw_response)
                rest = allowed[len(spoken):].strip() if allowed.startswith(spoken) or not spoken else allowed
                if spoken and not allowed.startswith(spoken):
                    rest = ""
                if rest:
                    spoken = (spoken + " " + rest).strip()
                    queue_sentence(rest)

            if not self.audio_manager.is_interrupted:
                tts_queue.put_nowait(None)
                await worker_task

        except Exception as e:
            safe_print(f"[Pipeline] Error: {e}")
            await self.send_message(self.audio_manager.create_error_message(f"Pipeline Error: {e}"))
        finally:
            timer_task.cancel()
            if not worker_task.done():
                worker_task.cancel()
                try:
                    await worker_task
                except asyncio.CancelledError:
                    pass
            if t_first_audio is not None:
                ttft_ms = int((t_first_token - t_start) * 1000) if t_first_token else 0
                sent_ms = int((t_first_sentence - t_start) * 1000) if t_first_sentence else 0
                tts_ms = int((t_first_audio - t_first_sentence) * 1000) if t_first_sentence else 0
                total_ms = int((t_first_audio - t_start) * 1000)
                safe_print(
                    f"[Latency] LLM TTFT: {ttft_ms}ms | 1st sentence: {sent_ms}ms | "
                    f"1st TTS: {tts_ms}ms | Total (transcript->audio): {total_ms}ms"
                )
            self._tts_streaming = False
            self.audio_manager.stop_speaking()
            self.audio_manager.reset_interrupt()
            if self.is_twilio or not first_audio_sent or self._last_played_audio_id >= self._audio_seq:
                self.ai_speaking = False
                self.ai_stopped_at = time.time()
            else:
                self._arm_speak_watchdog()

        cleaned = clip_spoken_reply(spoken or raw_response)
        if cleaned:
            await self.send_message(self.audio_manager.create_response_message(cleaned))

        want_phone_mode = bool(self.phone_buffer) or (
            is_asking_for_phone(cleaned) and not self.collected_phone
        )
        if want_phone_mode != self.stt_phone_mode:
            asyncio.create_task(self._set_stt_phone_mode(want_phone_mode))

        return cleaned

    def _arm_speak_watchdog(self):
        if self._speak_watchdog and not self._speak_watchdog.done():
            self._speak_watchdog.cancel()

        async def _clear():
            try:
                await asyncio.sleep(25)
            except asyncio.CancelledError:
                return
            if self.ai_speaking:
                safe_print("[Turn] Playback notice never arrived, listening again")
                self.ai_speaking = False
                self.ai_stopped_at = time.time()
                if self._pending_hangup:
                    self._schedule_hangup(AUTO_HANGUP_DELAY_SEC)
                elif self.pending_utterance.strip():
                    await self._run_pending()
                else:
                    self._arm_inactivity_timer()

        self._speak_watchdog = asyncio.create_task(_clear())

    async def _send_web_audio(self, audio_bytes: bytes) -> int:
        self._audio_seq += 1
        seq = self._audio_seq
        msg = self.audio_manager.create_audio_message(audio_bytes, is_final=True)
        msg["audio_id"] = seq
        await self.send_message(msg)
        return seq

    async def _send_web_audio(self, audio_bytes: bytes) -> int:
        self._audio_seq += 1
        seq = self._audio_seq
        msg = self.audio_manager.create_audio_message(audio_bytes, is_final=True)
        msg["audio_id"] = seq
        await self.send_message(msg)
        return seq

    def _get_unused_filler(self, lang_code: str) -> Optional[str]:
        """Return the next filler in lang_code not yet spoken during this call, or None."""
        pool = LANGUAGE_FILLERS.get(lang_code) or LANGUAGE_FILLERS.get("en", [])
        for phrase in pool:
            if phrase not in self.used_fillers:
                return phrase
        return None

    async def _tts_chunk_filler(self, phrase: str, should_abort=None) -> bool:
        try:
            if self.audio_manager.is_interrupted or (should_abort and should_abort()):
                return False

            cache_key = f"{tts_service._current_voice}_{phrase}_{self.audio_encoding}_{self.tts_sample_rate}"
            if cache_key in FILLER_AUDIO_CACHE:
                filler_audio = FILLER_AUDIO_CACHE[cache_key]
            else:
                filler_audio = await tts_service.synthesize_speech(
                    phrase,
                    encoding=self.audio_encoding,
                    sample_rate=self.tts_sample_rate,
                    container=self.audio_container,
                )
                FILLER_AUDIO_CACHE[cache_key] = filler_audio

            if self.audio_manager.is_interrupted or (should_abort and should_abort()):
                return False

            if self.is_twilio:
                await self._send_twilio_audio(filler_audio)
            else:
                await self._send_web_audio(filler_audio)
            safe_print(f"[Filler] Sent phrase: '{phrase}'")
            return True
        except Exception as e:
            safe_print(f"[Filler] generation failed: {e}")
            return False

    async def _tts_chunk(self, text: str, on_before_send=None) -> bool:
        try:
            tts_text = text.replace(" - ", " to ")
            audio_bytes = await tts_service.synthesize_speech(
                tts_text,
                encoding=self.audio_encoding,
                sample_rate=self.tts_sample_rate,
                container=self.audio_container,
            )

            if not audio_bytes or len(audio_bytes) < 44:
                safe_print(f"[TTS] No audio returned for: {text[:40]}")
                await self.send_message(self.audio_manager.create_error_message(f"TTS returned empty for: {text[:40]}"))
                return False

            if not self.audio_manager.is_interrupted:
                if on_before_send:
                    on_before_send()
                self.ai_speaking = True
                self._cancel_inactivity_timer()
                if self.is_twilio:
                    await self._send_twilio_audio(audio_bytes)
                else:
                    await self._send_web_audio(audio_bytes)
            safe_print(f"[TTS] Sent {len(audio_bytes)} bytes, voice {tts_service._current_voice}, for: '{text[:40]}'")
            return True
        except Exception as e:
            err_msg = f"TTS Error: {e}"
            safe_print(f"[TTS] Chunk error: {e}")
            await self.send_message(self.audio_manager.create_error_message(err_msg))
            return False

    async def play_opening_greeting(self):
        self.started_at = time.time()
        self.started_at_iso = datetime.now(timezone.utc).isoformat()
        self._call_saved = False
        self.started_at_iso = datetime.now(timezone.utc).isoformat()
        self._call_saved = False
        try:
            greeting_path = os.path.join(os.path.dirname(__file__), "opening_message.txt")
            if os.path.exists(greeting_path):
                with open(greeting_path, "r", encoding="utf-8") as f:
                    greeting = f.read().strip()
            else:
                greeting = (
                    "Hello! This is Priya from FitLife Gym. Which language would you like to speak? "
                    "You can choose English, Hindi, Tamil, Telugu, Kannada, Marathi, or Bengali."
                )

            safe_print(f"[Greeting] Sending greeting: {greeting}")
            self.ai_speaking = True

            await self.send_message(self.audio_manager.create_response_message(greeting))
            self.conversation_history.append({"role": "assistant", "content": greeting})
            self._record_turn("assistant", greeting)
            await self.send_status("speaking")

            cache_key = f"{greeting}_{self.audio_encoding}_{self.tts_sample_rate}"
            if cache_key in FILLER_AUDIO_CACHE:
                greeting_audio = FILLER_AUDIO_CACHE[cache_key]
            else:
                greeting_audio = await tts_service.synthesize_speech(
                    greeting,
                    encoding=self.audio_encoding,
                    sample_rate=self.tts_sample_rate,
                    container=self.audio_container,
                )
                FILLER_AUDIO_CACHE[cache_key] = greeting_audio

            if not self.audio_manager.is_interrupted:
                if self.is_twilio:
                    await self._send_twilio_audio(greeting_audio)
                else:
                    await self._send_web_audio(greeting_audio)
                safe_print(f"[Greeting] Audio sent successfully.")
            if self.is_twilio:
                self.ai_speaking = False
            else:
                self._arm_speak_watchdog()

        except Exception as e:
            safe_print(f"[Greeting] Error: {e}")
            self.ai_speaking = False
            await self.send_message(self.audio_manager.create_error_message(f"Greeting Audio Failed: {e}"))

    async def _send_twilio_audio(self, audio_bytes: bytes):
        if not self.stream_sid:
            return
        try:
            payload = base64.b64encode(audio_bytes).decode("utf-8")
            media_msg = {
                "event": "media",
                "streamSid": self.stream_sid,
                "media": {"payload": payload},
            }
            await self.websocket.send_text(json.dumps(media_msg))
        except Exception as e:
            safe_print(f"[Twilio] Send error: {e}")

    async def cleanup(self):
        self.ai_speaking = False
        self._cancel_inactivity_timer()
        self._cancel_pending_hangup("cleanup")
        if self._speak_watchdog and not self._speak_watchdog.done():
            self._speak_watchdog.cancel()
        self.audio_manager.interrupt()
        if self.stt_service:
            await self.stt_service.disconnect()


active_sessions: Dict[str, ConversationSession] = {}


@app.on_event("startup")
async def preload_greeting():
    try:
        greeting_path = os.path.join(os.path.dirname(__file__), "opening_message.txt")
        if os.path.exists(greeting_path):
            with open(greeting_path, "r", encoding="utf-8") as f:
                greeting = f.read().strip()
        else:
            greeting = (
                "Hello! This is Priya from FitLife Gym. Which language would you like to speak? "
                "You can choose English, Hindi, Tamil, Telugu, Kannada, Marathi, or Bengali."
            )

        safe_print(f"[Preload] Caching greeting: {greeting}")
        audio_web = await tts_service.synthesize_speech(greeting, encoding="linear16", sample_rate=24000)
        FILLER_AUDIO_CACHE[f"{greeting}_linear16_24000"] = audio_web

        audio_twilio = await tts_service.synthesize_speech(greeting, encoding="mulaw", sample_rate=8000, container="none")
        FILLER_AUDIO_CACHE[f"{greeting}_mulaw_8000"] = audio_twilio

        safe_print(f"[Preload] Greeting cached successfully for Web and Twilio.")
    except Exception as e:
        safe_print(f"[Preload] Failed to cache greeting: {e}")


@app.api_route("/", methods=["GET", "HEAD"])
async def root():
    return {"status": "AI Voice Receptionist", "stt": "Deepgram Nova-3", "tts": "Smallest.ai Lightning"}


@app.api_route("/health", methods=["GET", "HEAD"])
async def health():
    return {"status": "healthy", "active_sessions": len(active_sessions)}


@app.api_route("/voice", methods=["GET", "POST"])
async def voice_webhook(request: Request):
    safe_print(f"[Twilio] Incoming call received at /voice")
    host = request.url.netloc
    twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Say>Connecting to AI voice receptionist.</Say>
    <Connect>
        <Stream url="wss://{host}/tw-media" />
    </Connect>
</Response>
"""
    return Response(content=twiml, media_type="application/xml")


@app.websocket("/tw-media")
async def twilio_websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    session_id = f"tw-{int(time.time())}"
    session = ConversationSession(websocket, session_id)
    session.is_twilio = True
    session.audio_encoding = "mulaw"
    session.sample_rate = 8000
    session.tts_sample_rate = 8000
    session.audio_container = "none"
    active_sessions[session_id] = session

    safe_print(f"[Twilio] WebSocket Connected: {session_id}")

    try:
        asyncio.create_task(session.initialize_stt())

        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            event = msg.get("event")

            if event == "start":
                session.stream_sid = msg["start"]["streamSid"]
                safe_print(f"[Twilio] Stream started: {session.stream_sid}")
                asyncio.create_task(session.play_opening_greeting())
            elif event == "media":
                payload = msg["media"]["payload"]
                audio = base64.b64decode(payload)
                if session.stt_service and session.stt_service.is_connected:
                    session.stt_service.send_audio(audio)
            elif event == "stop":
                safe_print(f"[Twilio] Stream stopped")
                break
            elif event == "mark":
                pass

    except Exception as e:
        safe_print(f"[Twilio] WS Error: {e}")
    finally:
        has_user_turn = any(m.get("role") == "user" for m in session.full_transcript)
        if has_user_turn and not session._latest_summary:
            try:
                await session._finalize_and_push_summary(ended_reason="twilio_hangup")
            except Exception as e:
                safe_print(f"[Twilio] Final summary save failed: {e}")
        await session.cleanup()
        active_sessions.pop(session_id, None)


class OnboardingPayload(BaseModel):
    full_name: str
    business_name: str


class SettingsPayload(BaseModel):
    cost_per_minute: float
    value_per_lead: float


@app.get("/api/me")
async def api_me(user: dict = Depends(get_current_user)):
    settings = await get_settings()
    return {
        "profile": user["profile"],
        "is_owner": user["is_owner"],
        "settings": settings,
    }


@app.post("/api/me/profile")
async def api_update_my_profile(
    payload: OnboardingPayload, user: dict = Depends(get_current_user)
):
    if not payload.full_name.strip() or not payload.business_name.strip():
        raise HTTPException(status_code=400, detail="Name and business name are required")
    profile = await update_user_profile(
        user_id=user["id"],
        full_name=payload.full_name,
        business_name=payload.business_name,
    )
    return {"profile": profile, "is_owner": user["is_owner"]}


@app.get("/api/calls")
async def api_my_dashboard(user: dict = Depends(get_current_user)):
    data = await get_user_dashboard_data(user["id"], read_only=False)
    data["is_owner"] = user["is_owner"]
    return data


@app.get("/api/owner/users")
async def api_owner_users(
    search: str = "", owner: dict = Depends(require_owner)
):
    users = await list_all_viewers(search=search)
    settings = await get_settings()
    return {"users": users, "settings": settings}


@app.get("/api/owner/users/{target_user_id}/dashboard")
async def api_owner_user_dashboard(
    target_user_id: str, owner: dict = Depends(require_owner)
):
    return await get_user_dashboard_data(target_user_id, read_only=True)


@app.get("/api/owner/settings")
async def api_owner_get_settings(owner: dict = Depends(require_owner)):
    return {"settings": await get_settings()}


@app.put("/api/owner/settings")
async def api_owner_update_settings(
    payload: SettingsPayload, owner: dict = Depends(require_owner)
):
    updated = await update_settings(
        cost_per_minute=payload.cost_per_minute,
        value_per_lead=payload.value_per_lead,
    )
    return {"settings": updated}


@app.websocket("/ws/{session_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    session_id: str,
    token: Optional[str] = Query(default=None),
):
    origin = _clean_origin(websocket.headers.get("origin", ""))
    if IS_PROD and origin and origin not in ALLOWED_ORIGINS:
        safe_print(f"[WS] Rejected origin={origin!r} | allowed={ALLOWED_ORIGINS}")
        await websocket.close(code=1008, reason="Forbidden origin")
        return

    try:
        ws_user = await verify_supabase_token(token or "")
    except HTTPException:
        await websocket.close(code=1008, reason="Unauthorized")
        return

    if len(active_sessions) >= int(os.getenv("MAX_ACTIVE_SESSIONS", "15")):
        await websocket.close(code=1013, reason="Server busy, please retry shortly")
        return

    await websocket.accept()
    safe_print(f"[WS] Session: {session_id} | User: {ws_user['email']}")

    session = ConversationSession(websocket, session_id, user_id=ws_user["id"])
    active_sessions[session_id] = session

    try:
        safe_print(f"[WS] Connecting Deepgram STT in background...")
        asyncio.create_task(session.initialize_stt())

        await session.send_status("ready")
        safe_print(f"[WS] Ready: {session_id}")

        while True:
            try:
                data = await asyncio.wait_for(websocket.receive(), timeout=60.0)

                if data.get("type") == "websocket.disconnect":
                    break

                if "bytes" in data and data["bytes"]:
                    if session.stt_service and session.stt_service.is_connected:
                        session.stt_service.send_audio(data["bytes"])

                elif "text" in data and data["text"]:
                    try:
                        msg = json.loads(data["text"])
                        t = msg.get("type", "")

                        if t == "start":
                            await session.send_status("listening")
                            asyncio.create_task(session.play_opening_greeting())
                        elif t == "stop":
                            session._cancel_inactivity_timer()
                            session._cancel_pending_hangup("manual stop")
                            if session.full_transcript:
                                await session._finalize_and_push_summary()
                            await session.send_message({"type": "call_ended", "reason": "manual"})
                            await session.send_status("idle")
                        elif t == "interrupt":
                            session._cancel_pending_hangup("user interrupt")
                            session.audio_manager.interrupt()
                            session.ai_speaking = False
                            session.is_processing = False
                            session._tts_streaming = False
                            session._last_played_audio_id = session._audio_seq
                            session.transcript_buffer = ""
                            session.ai_stopped_at = 0
                            if session._speak_watchdog and not session._speak_watchdog.done():
                                session._speak_watchdog.cancel()
                            await session.send_status("listening")
                            session._arm_inactivity_timer()
                        elif t == "audio_done":
                            session._audio_done_event.set()
                            if not session._ending_on_inactivity:
                                done_id = msg.get("audio_id")
                                if done_id is None:
                                    done_id = session._audio_seq
                                if isinstance(done_id, int) and done_id > session._last_played_audio_id:
                                    session._last_played_audio_id = done_id
                                if not session._tts_streaming and session._last_played_audio_id >= session._audio_seq:
                                    session.ai_speaking = False
                                    session.ai_stopped_at = time.time()
                                    if session._speak_watchdog and not session._speak_watchdog.done():
                                        session._speak_watchdog.cancel()
                                    if session._pending_hangup:
                                        session._schedule_hangup(AUTO_HANGUP_DELAY_SEC)
                                    elif session.pending_utterance.strip():
                                        asyncio.create_task(session._run_pending())
                                    else:
                                        session._arm_inactivity_timer()
                        elif t == "ping":
                            await session.send_message({"type": "pong"})
                        elif t == "reset":
                            session._cancel_inactivity_timer()
                            session._cancel_pending_hangup("reset")
                            session._ending_on_inactivity = False
                            session._tts_streaming = False
                            session._audio_seq = 0
                            session._last_played_audio_id = 0
                            session.used_fillers.clear()
                            session.conversation_history = []
                            session.full_transcript = []
                            session.is_processing = False
                            session.ai_speaking = False
                            session.transcript_buffer = ""
                            session.awaiting_language = True
                            session.preferred_language = None
                            session.phone_buffer = ""
                            session.collected_phone = None
                            session.stt_phone_mode = False
                            session._summary_task = None
                            session._latest_summary = None
                            session._call_saved = False
                            session.started_at = time.time()
                            session.started_at_iso = datetime.now(timezone.utc).isoformat()
                            await session.send_status("ready")

                    except json.JSONDecodeError:
                        pass

            except asyncio.TimeoutError:    
                try:
                    await session.send_message({"type": "ping"})
                except Exception:
                    break
            except asyncio.CancelledError:
                break

    except WebSocketDisconnect:
        safe_print(f"[WS] Disconnected: {session_id}")
    except Exception as e:
        safe_print(f"[WS] Error: {e}")
    finally:
        has_user_turn = any(m.get("role") == "user" for m in session.full_transcript)
        if has_user_turn and not session._call_saved:
            try:
                await session._finalize_and_push_summary(ended_reason="disconnected")
            except Exception as e:
                safe_print(f"[WS] Final save on disconnect failed: {e}")
        await session.cleanup()
        active_sessions.pop(session_id, None)
        safe_print(f"[WS] Cleaned up: {session_id}")