import os
import asyncio
import json
import time
from typing import Dict, List, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from voice_assistant.app.services.stt import STTService
from voice_assistant.app.services.llm import llm_service
from voice_assistant.app.services.tts import tts_service
from voice_assistant.app.services.audio_stream import AudioStreamManager

load_dotenv()

app = FastAPI(title="AI Voice Receptionist", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

USE_ELEVENLABS = os.getenv("USE_ELEVENLABS", "true").lower() == "true"


class ConversationSession:
    def __init__(self, websocket: WebSocket, session_id: str):
        self.websocket = websocket
        self.session_id = session_id
        self.conversation_history: List[Dict[str, str]] = []
        self.stt_service: Optional[STTService] = None
        self.audio_manager = AudioStreamManager()
        self.is_processing = False
        self.transcript_buffer = ""
        self.processing_lock = asyncio.Lock()
        self.ai_speaking = False
        self.interrupted_at: float = 0.0
        self.ai_stopped_at: float = 0.0

        # Short cooldown just to skip the immediate echo
        # NOT to block user from speaking
        self.ECHO_COOLDOWN = 0.8

    async def send_message(self, message: dict):
        try:
            await self.websocket.send_text(json.dumps(message))
        except Exception as e:
            print(f"[Session {self.session_id}] Send error: {e}")

    async def send_status(self, status: str, **kwargs):
        msg = self.audio_manager.create_status_message(status, **kwargs)
        await self.send_message(msg)

    def is_echo_garbage(self, transcript: str) -> bool:
        """
        Detect if transcript is echo/garbage from speaker.
        Real human speech after interrupt tends to be
        a meaningful phrase, not random words.
        """
        now = time.time()

        # Only apply echo filter in first 0.8s after interrupt
        if self.interrupted_at > 0:
            elapsed = now - self.interrupted_at
            if elapsed < self.ECHO_COOLDOWN:
                print(f"[Session {self.session_id}] Echo filter active ({elapsed:.2f}s): '{transcript}'")
                return True

        # Only apply echo filter in first 0.8s after AI stopped speaking
        if self.ai_stopped_at > 0:
            elapsed = now - self.ai_stopped_at
            if elapsed < self.ECHO_COOLDOWN:
                print(f"[Session {self.session_id}] Post-speech echo filter ({elapsed:.2f}s): '{transcript}'")
                return True

        return False

    async def on_transcript(
        self, transcript: str, is_final: bool, speech_final: bool
    ):
        try:
            if not transcript.strip():
                return

            # Skip echo garbage only in short window after interrupt
            if self.is_echo_garbage(transcript):
                return

            # Skip if AI is still speaking
            if self.ai_speaking:
                print(f"[Session {self.session_id}] Skipping transcript - AI speaking: '{transcript}'")
                return

            if is_final:
                self.transcript_buffer += " " + transcript
                self.transcript_buffer = self.transcript_buffer.strip()

            await self.send_message(
                self.audio_manager.create_transcript_message(
                    transcript if not is_final else self.transcript_buffer,
                    is_final,
                    speech_final,
                )
            )

            if speech_final and self.transcript_buffer and not self.is_processing:
                final_text = self.transcript_buffer
                self.transcript_buffer = ""
                asyncio.create_task(self.process_user_input(final_text))

        except Exception as e:
            print(f"[Session {self.session_id}] on_transcript error: {e}")

    async def on_utterance_end(self):
        try:
            if self.ai_speaking:
                return
            if self.transcript_buffer and not self.is_processing:
                final_text = self.transcript_buffer
                self.transcript_buffer = ""
                await self.process_user_input(final_text)
        except Exception as e:
            print(f"[Session {self.session_id}] utterance_end error: {e}")

    async def process_user_input(self, user_text: str):
        async with self.processing_lock:
            if not user_text.strip():
                return

            # Skip very short noise
            if len(user_text.strip()) < 2:
                print(f"[Session {self.session_id}] Skipping noise: '{user_text}'")
                return

            self.is_processing = True
            print(f"[Session {self.session_id}] User: {user_text}")

            try:
                await self.send_status("processing", transcript=user_text)

                ai_response = await self._get_llm_response_fast(user_text)
                print(f"[Session {self.session_id}] AI: {ai_response}")

                self.conversation_history.append(
                    {"role": "user", "content": user_text}
                )
                self.conversation_history.append(
                    {"role": "assistant", "content": ai_response}
                )

                if len(self.conversation_history) > 20:
                    self.conversation_history = self.conversation_history[-20:]

                await self.send_message(
                    self.audio_manager.create_response_message(ai_response)
                )

                if self.audio_manager.is_interrupted:
                    self.audio_manager.reset_interrupt()
                    self.is_processing = False
                    return

                self.ai_speaking = True
                self.audio_manager.start_speaking()
                await self.send_status("speaking")

                try:
                    if USE_ELEVENLABS:
                        await self._stream_elevenlabs_audio(ai_response)
                    else:
                        await self._use_browser_tts(ai_response)
                except Exception as tts_error:
                    print(f"[TTS] Error: {tts_error}")
                finally:
                    self.ai_speaking = False
                    self.ai_stopped_at = time.time()
                    self.audio_manager.stop_speaking()
                    self.audio_manager.reset_interrupt()

                await self.send_status("listening")

            except Exception as e:
                print(f"[Session {self.session_id}] Processing error: {e}")
                self.ai_speaking = False
                await self.send_message(
                    self.audio_manager.create_error_message(str(e))
                )
            finally:
                self.is_processing = False

    async def _get_llm_response_fast(self, user_text: str) -> str:
        full_response = ""
        try:
            async for token in llm_service.get_response_stream(
                self.conversation_history, user_text
            ):
                full_response += token
                if len(full_response) > 300:
                    full_response += "..."
                    break
            return full_response.strip()
        except Exception as e:
            print(f"[LLM] Stream error: {e}")
            return await llm_service.get_response(
                self.conversation_history, user_text
            )

    async def _stream_elevenlabs_audio(self, text: str):
        async for chunk in tts_service.synthesize_speech_stream(text):
            if self.audio_manager.is_interrupted:
                break
            await self.send_message(
                self.audio_manager.create_audio_message(chunk, is_final=False)
            )
        if not self.audio_manager.is_interrupted:
            await self.send_message(
                self.audio_manager.create_audio_message(b"", is_final=True)
            )

    async def _use_browser_tts(self, text: str):
        await self.send_message({"type": "browser_tts", "text": text})

    async def initialize_stt(self):
        self.stt_service = STTService()
        await self.stt_service.connect(
            on_transcript=self.on_transcript,
            on_utterance_end=self.on_utterance_end,
        )

    async def cleanup(self):
        print(f"[Session {self.session_id}] Cleaning up...")
        self.ai_speaking = False
        if self.stt_service:
            await self.stt_service.disconnect()
        self.audio_manager.interrupt()


active_sessions: Dict[str, ConversationSession] = {}


@app.get("/")
async def root():
    return {"status": "AI Voice Receptionist is running", "version": "1.0.0"}


@app.get("/health")
async def health():
    return {"status": "healthy", "active_sessions": len(active_sessions)}


@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    await websocket.accept()
    print(f"[WebSocket] New connection: session_id={session_id}")

    session = ConversationSession(websocket, session_id)
    active_sessions[session_id] = session

    try:
        print(f"[WebSocket] Initializing STT for session {session_id}")
        try:
            await asyncio.wait_for(session.initialize_stt(), timeout=15.0)
        except asyncio.TimeoutError:
            await session.send_message(
                session.audio_manager.create_error_message("STT timed out.")
            )
            return
        except Exception as stt_error:
            await session.send_message(
                session.audio_manager.create_error_message(
                    f"STT failed: {str(stt_error)}"
                )
            )
            return

        await session.send_status("ready")
        print(f"[WebSocket] Session {session_id} is ready")

        while True:
            try:
                data = await asyncio.wait_for(
                    websocket.receive(), timeout=60.0
                )

                if "bytes" in data and data["bytes"]:
                    audio_bytes = data["bytes"]
                    if session.stt_service and session.stt_service.is_connected:
                        session.stt_service.send_audio(audio_bytes)

                elif "text" in data and data["text"]:
                    try:
                        message = json.loads(data["text"])
                        msg_type = message.get("type", "")

                        if msg_type == "start":
                            await session.send_status("listening")

                        elif msg_type == "stop":
                            await session.send_status("idle")

                        elif msg_type == "interrupt":
                            session.audio_manager.interrupt()
                            session.ai_speaking = False
                            session.interrupted_at = time.time()
                            session.transcript_buffer = ""
                            session.is_processing = False
                            print(f"[WebSocket] Interrupt — short echo cooldown started")
                            await session.send_status("listening")

                        elif msg_type == "audio_done":
                            session.ai_speaking = False
                            session.ai_stopped_at = time.time()
                            print(f"[WebSocket] Audio done — short echo cooldown started")

                        elif msg_type == "ping":
                            await session.send_message({"type": "pong"})

                        elif msg_type == "pong":
                            pass

                        elif msg_type == "reset":
                            session.conversation_history = []
                            session.transcript_buffer = ""
                            session.is_processing = False
                            session.interrupted_at = 0.0
                            session.ai_speaking = False
                            session.ai_stopped_at = 0.0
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
        print(f"[WebSocket] Session {session_id} disconnected")
    except Exception as e:
        print(f"[WebSocket] Session {session_id} error: {e}")
        try:
            await session.send_message(
                session.audio_manager.create_error_message(str(e))
            )
        except Exception:
            pass
    finally:
        await session.cleanup()
        if session_id in active_sessions:
            del active_sessions[session_id]
        print(f"[WebSocket] Session {session_id} cleaned up")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "voice_assistant.app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )