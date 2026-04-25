import os
import sys
import asyncio
import json
import time

os.environ["PYTHONIOENCODING"] = "utf-8"
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from typing import Dict, List, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Response, Request
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import base64

# CRITICAL: load .env BEFORE importing services that read env vars at module level
load_dotenv()  # CWD-relative
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", "..", ".env"))  # relative from voice_assistant/app/

from voice_assistant.app.services.llm import llm_service
from voice_assistant.app.services.tts import tts_service
from voice_assistant.app.services.audio_stream import AudioStreamManager
from voice_assistant.app.services.stt import STTService   # Deepgram Nova-2 streaming
from voice_assistant.app.api.llm_stream import router as llm_stream_router

FILLER_AUDIO_CACHE = {}  # Global cache to eliminate filler TTS latency

def safe_print(*args, **kwargs):
    try:
        text = " ".join(str(a) for a in args)
        print(text.encode("utf-8", errors="replace").decode("utf-8", errors="replace"), **kwargs)
    except Exception:
        pass


app = FastAPI(title="AI Voice Receptionist", version="2.1.0")
app.include_router(llm_stream_router, prefix="/api")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:5174", "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ConversationSession:
    def __init__(self, websocket: WebSocket, session_id: str):
        self.websocket = websocket
        self.session_id = session_id
        self.conversation_history: List[Dict[str, str]] = []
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
        self.audio_container = None

        # Short echo cooldown after AI stops speaking
        self.ECHO_COOLDOWN = 0.6
        self.ai_stopped_at: float = 0.0
        self.interrupted_at: float = 0.0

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
                sample_rate=self.sample_rate
            )
        except Exception as e:
            safe_print(f"[Session] STT background init failed: {e}")
            await self.send_message(self.audio_manager.create_error_message(f"STT Connection Failed: {e}"))

    async def on_transcript(self, text: str, is_final: bool, speech_final: bool):
        # Clean text: remove characters that confuse the LLM during digit counting
        text = text.replace("(", "").replace(")", "").replace("-", "").replace(",", "")
        
        if self.ai_speaking:
            return

        # Echo cooldown: ignore transcripts right after AI finishes
        now = time.time()
        if self.ai_stopped_at > 0 and (now - self.ai_stopped_at) < self.ECHO_COOLDOWN:
            safe_print(f"[Echo filter] Ignored: '{text}'")
            return
        if self.interrupted_at > 0 and (now - self.interrupted_at) < self.ECHO_COOLDOWN:
            return

        if speech_final and text.strip():
            self.transcript_buffer += " " + text
            # Treat as interim so it updates the live bubble but doesn't double-post
            await self.send_message(
                self.audio_manager.create_transcript_message(self.transcript_buffer.strip(), False, False)
            )
        elif is_final and text.strip():
            self.transcript_buffer += " " + text
            await self.send_message(
                self.audio_manager.create_transcript_message(self.transcript_buffer.strip(), False, False)
            )
        elif text.strip():
            # Interim — show live in UI
            current_live = (self.transcript_buffer + " " + text).strip()
            await self.send_message(
                self.audio_manager.create_transcript_message(current_live, False, False)
            )

    async def on_utterance_end(self):
        if self.ai_speaking:
            return
        if self.transcript_buffer.strip() and not self.is_processing:
            self.is_processing = True   # guard immediately to prevent double-fire
            text = self.transcript_buffer.strip()
            self.transcript_buffer = ""
            await self.send_message(
                self.audio_manager.create_transcript_message(text, True, True)
            )
            asyncio.create_task(self.process_user_input(text))

    async def process_user_input(self, user_text: str):
        async with self.processing_lock:
            if not user_text.strip() or len(user_text.strip()) < 2:
                self.is_processing = False   # reset guard set by caller
                return

            self.is_processing = True
            safe_print(f"[User] {user_text}")

            try:
                await self.send_status("processing", transcript=user_text)

                # Use streaming pipeline: first sentence plays while LLM generates rest
                full_response = await self._stream_llm_tts_pipeline(user_text)
                safe_print(f"[AI] {full_response}")

                self.conversation_history.append({"role": "user", "content": user_text})
                self.conversation_history.append({"role": "assistant", "content": full_response})
                if len(self.conversation_history) > 20:
                    self.conversation_history = self.conversation_history[-20:]

                await self.send_status("listening")

            except Exception as e:
                safe_print(f"[Session] Error: {e}")
                self.ai_speaking = False
                await self.send_message(self.audio_manager.create_error_message(str(e)))
            finally:
                self.is_processing = False


    async def _stream_llm_tts_pipeline(self, user_text: str) -> str:
        self.ai_speaking = True
        self.audio_manager.start_speaking()
        await self.send_status("processing")

        # 1. Determine which of the 7 sets to use for THIS question
        from voice_assistant.app.constants import FILLER_SETS, FILLER_FIRST_TRIGGER, FILLER_INTERVAL
        current_set = FILLER_SETS[self.question_count % len(FILLER_SETS)]
        self.question_count += 1

        # 2. Define the background timer task for fillers
        async def filler_timer():
            try:
                await asyncio.sleep(FILLER_FIRST_TRIGGER)
                idx = 0
                while True:
                    await self._tts_chunk_filler(current_set[idx % len(current_set)])
                    await asyncio.sleep(FILLER_INTERVAL)
                    idx += 1
            except asyncio.CancelledError:
                pass # Main stream canceled us

        timer_task = asyncio.create_task(filler_timer())

        full_response = ""
        sentence_buf = ""
        ENDERS = {'.', '!', '?'}
        first_audio_sent = False

        try:
            # 3. Stream LLM tokens directly
            async for token in llm_service.get_response_stream(self.conversation_history, user_text):
                if self.audio_manager.is_interrupted:
                    break
                full_response += token
                sentence_buf += token

                # If sentence complete
                if sentence_buf.rstrip() and sentence_buf.rstrip()[-1] in ENDERS and len(sentence_buf.strip()) > 8:
                    if not first_audio_sent:
                        await self.send_status("speaking")

                    await self._tts_chunk(sentence_buf.strip())
                    sentence_buf = ""

                    if not first_audio_sent:
                        timer_task.cancel()
                        first_audio_sent = True

            # Any remaining text
            if sentence_buf.strip() and not self.audio_manager.is_interrupted:
                if not first_audio_sent:
                    await self.send_status("speaking")
                await self._tts_chunk(sentence_buf.strip())
                if not first_audio_sent:
                    timer_task.cancel()
                    first_audio_sent = True

        except Exception as e:
            safe_print(f"[Pipeline] Error: {e}")
            await self.send_message(self.audio_manager.create_error_message(f"Pipeline Error: {e}"))
        finally:
            timer_task.cancel()
            self.ai_speaking = False
            self.ai_stopped_at = time.time()
            self.audio_manager.stop_speaking()
            self.audio_manager.reset_interrupt()

        cleaned = full_response.strip()
        if cleaned:
            await self.send_message(self.audio_manager.create_response_message(cleaned))

        return cleaned

    async def _tts_chunk_filler(self, phrase: str):
        """Dedicated chunk sender for fillers with zero-latency caching."""
        try:
            cache_key = f"{phrase}_{self.audio_encoding}_{self.sample_rate}"
            if cache_key in FILLER_AUDIO_CACHE:
                filler_audio = FILLER_AUDIO_CACHE[cache_key]
            else:
                filler_audio = await tts_service.synthesize_speech(
                    phrase, 
                    encoding=self.audio_encoding, 
                    sample_rate=self.sample_rate,
                    container=self.audio_container
                )
                FILLER_AUDIO_CACHE[cache_key] = filler_audio

            if not self.audio_manager.is_interrupted:
                if self.is_twilio:
                    await self._send_twilio_audio(filler_audio)
                else:
                    await self.send_message(self.audio_manager.create_audio_message(filler_audio, is_final=True))
                safe_print(f"[Filler] Sent phrase: '{phrase}' (Cached: {cache_key in FILLER_AUDIO_CACHE})")
        except Exception as e:
            safe_print(f"[Filler] generation failed: {e}")

    async def _tts_chunk(self, text: str) -> bool:
        """Synthesize one sentence and stream audio chunks to client.
        Returns True if audio was successfully sent, False on failure.
        Sends is_final=True on the last chunk so the frontend decodes immediately.
        """
        try:
            # Fix TTS reading hyphens in prices as 'negative'
            tts_text = text.replace(" - ", " to ")
            
            chunks = []
            chunks = []
            async for chunk in tts_service.synthesize_speech_stream(
                tts_text, 
                encoding=self.audio_encoding, 
                sample_rate=self.sample_rate,
                container=self.audio_container
            ):
                if self.audio_manager.is_interrupted:
                    return False
                chunks.append(chunk)

            if not chunks:
                safe_print(f"[TTS] No audio returned for: {text[:40]}")
                await self.send_message(self.audio_manager.create_error_message(f"TTS returned empty for: {text[:40]}"))
                return False

            # Send all chunks except the last with is_final=False
            for chunk in chunks[:-1]:
                if self.is_twilio:
                    await self._send_twilio_audio(chunk)
                else:
                    await self.send_message(
                        self.audio_manager.create_audio_message(chunk, is_final=False)
                    )
            # Last chunk gets is_final=True
            if not self.audio_manager.is_interrupted:
                if self.is_twilio:
                    await self._send_twilio_audio(chunks[-1])
                else:
                    await self.send_message(
                        self.audio_manager.create_audio_message(chunks[-1], is_final=True)
                    )
            safe_print(f"[TTS] Sent {len(chunks)} chunks for: '{text[:40]}'")
            return True
        except Exception as e:
            err_msg = f"TTS Error: {e}"
            safe_print(f"[TTS] Chunk error: {e}")
            await self.send_message(self.audio_manager.create_error_message(err_msg))
            return False
    async def play_opening_greeting(self):
        """Read opening_message.txt and send text + audio to user instantly."""
        try:
            greeting_path = os.path.join(os.path.dirname(__file__), "opening_message.txt")
            if os.path.exists(greeting_path):
                with open(greeting_path, "r", encoding="utf-8") as f:
                    greeting = f.read().strip()
            else:
                greeting = "Hello! I am an AI receptionist. How can I help you today?"

            safe_print(f"[Greeting] Sending greeting: {greeting}")
            
            # --- PHASE 1: INSTANT TEXT ---
            # Send text message to UI immediately so user sees responsiveness
            await self.send_message(self.audio_manager.create_response_message(greeting))
            self.conversation_history.append({"role": "assistant", "content": greeting})
            
            # Send status speaking so UI updates animations
            await self.send_status("speaking")

            # --- PHASE 2: AUDIO DELIVERY ---
            # Use encoding-aware cache key
            cache_key = f"{greeting}_{self.audio_encoding}_{self.sample_rate}"
            
            if cache_key in FILLER_AUDIO_CACHE:
                greeting_audio = FILLER_AUDIO_CACHE[cache_key]
            else:
                safe_print(f"[Greeting] Cache miss for {cache_key}. Synthesizing...")
                greeting_audio = await tts_service.synthesize_speech(
                    greeting, 
                    encoding=self.audio_encoding, 
                    sample_rate=self.sample_rate,
                    container=self.audio_container
                )
                FILLER_AUDIO_CACHE[cache_key] = greeting_audio

            if not self.audio_manager.is_interrupted:
                if self.is_twilio:
                    await self._send_twilio_audio(greeting_audio)
                else:
                    await self.send_message(self.audio_manager.create_audio_message(greeting_audio, is_final=True))
                safe_print(f"[Greeting] Audio sent successfully.")

        except Exception as e:
            safe_print(f"[Greeting] Error: {e}")
            await self.send_message(self.audio_manager.create_error_message(f"Greeting Audio Failed: {e}"))

    async def _send_twilio_audio(self, audio_bytes: bytes):
        """Send audio to Twilio as a base64 encoded media message."""
        if not self.stream_sid:
            return
        
        try:
            # We already converted to mulaw in TTS service if is_twilio
            payload = base64.b64encode(audio_bytes).decode("utf-8")
            media_msg = {
                "event": "media",
                "streamSid": self.stream_sid,
                "media": {
                    "payload": payload
                }
            }
            await self.websocket.send_text(json.dumps(media_msg))
        except Exception as e:
            safe_print(f"[Twilio] Send error: {e}")

    async def cleanup(self):
        self.ai_speaking = False
        self.audio_manager.interrupt()
        if self.stt_service:
            await self.stt_service.disconnect()


active_sessions: Dict[str, ConversationSession] = {}


@app.on_event("startup")
async def preload_greeting():
    """Background task to pre-synthesize the greeting instantly on server boot."""
    try:
        greeting_path = os.path.join(os.path.dirname(__file__), "opening_message.txt")
        if os.path.exists(greeting_path):
            with open(greeting_path, "r", encoding="utf-8") as f:
                greeting = f.read().strip()
        else:
            greeting = "Hello! I am an AI receptionist. How can I help you today?"
            
        safe_print(f"[Preload] Caching greeting: {greeting}")
        audio_web = await tts_service.synthesize_speech(greeting, encoding="linear16", sample_rate=16000)
        FILLER_AUDIO_CACHE[f"{greeting}_linear16_16000"] = audio_web
        
        audio_twilio = await tts_service.synthesize_speech(greeting, encoding="mulaw", sample_rate=8000, container="none")
        FILLER_AUDIO_CACHE[f"{greeting}_mulaw_8000"] = audio_twilio
        
        safe_print(f"[Preload] Greeting cached successfully for Web and Twilio.")
    except Exception as e:
        safe_print(f"[Preload] Failed to cache greeting: {e}")

@app.get("/")
async def root():
    return {"status": "AI Voice Receptionist", "stt": "Deepgram Nova-2", "tts": "Deepgram Helena 1.25x"}

@app.get("/health")
async def health():
    return {"status": "healthy", "active_sessions": len(active_sessions)}

@app.api_route("/voice", methods=["GET", "POST"])
async def voice_webhook(request: Request):
    """Twilio Voice Webhook - Returns TwiML to start audio stream."""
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
    session.audio_container = "none"
    active_sessions[session_id] = session

    safe_print(f"[Twilio] WebSocket Connected: {session_id}")

    try:
        # Start STT in background so it doesn't block the start event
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
                pass # Sync logic if needed

    except Exception as e:
        safe_print(f"[Twilio] WS Error: {e}")
    finally:
        await session.cleanup()
        active_sessions.pop(session_id, None)


@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    await websocket.accept()
    safe_print(f"[WS] Session: {session_id}")

    session = ConversationSession(websocket, session_id)
    active_sessions[session_id] = session

    try:
        # 1. Start STT in background so it doesn't block the greeting
        safe_print(f"[WS] Connecting Deepgram STT in background...")
        asyncio.create_task(session.initialize_stt())

        # 2. Go to ready immediately so frontend can send "start"
        await session.send_status("ready")
        safe_print(f"[WS] Ready: {session_id}")

        while True:
            try:
                data = await asyncio.wait_for(websocket.receive(), timeout=60.0)

                # Binary PCM audio → forward to Deepgram (or silence to keep alive)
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
                            await session.send_status("idle")
                        elif t == "interrupt":
                            session.audio_manager.interrupt()
                            session.ai_speaking = False
                            session.is_processing = False
                            session.interrupted_at = time.time()
                            session.transcript_buffer = ""
                            await session.send_status("listening")
                        elif t == "audio_done":
                            session.ai_speaking = False
                            session.ai_stopped_at = time.time()
                        elif t == "ping":
                            await session.send_message({"type": "pong"})
                        elif t == "reset":
                            session.conversation_history = []
                            session.is_processing = False
                            session.ai_speaking = False
                            session.transcript_buffer = ""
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
        await session.cleanup()
        active_sessions.pop(session_id, None)
        safe_print(f"[WS] Cleaned up: {session_id}")