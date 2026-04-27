import os
import sys
import asyncio
from typing import Callable, Optional
from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

load_dotenv()


class STTService:
    def __init__(self):
        self.api_key = os.getenv("DEEPGRAM_API_KEY", "").strip()
        if not self.api_key:
            raise ValueError("DEEPGRAM_API_KEY is not set in environment variables")

        self.connection = None
        self.is_connected = False
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._keepalive_task: Optional[asyncio.Task] = None

    async def connect(
        self,
        on_transcript: Callable,
        on_utterance_end: Optional[Callable] = None,
        encoding: str = "linear16",
        sample_rate: int = 16000,
    ):
        """Connect to Deepgram streaming STT using v3 SDK."""
        self._loop = asyncio.get_running_loop()

        from deepgram import (
            DeepgramClient,
            LiveTranscriptionEvents,
            LiveOptions,
        )

        client = DeepgramClient(self.api_key)
        self.connection = client.listen.live.v("1")

        stt_self = self  # capture outer self explicitly to avoid closure confusion

        def on_open(self_dg, open_event, **kwargs):
            print(f"[STT] Deepgram connection opened ({encoding} @ {sample_rate}Hz)")
            stt_self.is_connected = True

        def on_message(self_dg, result, **kwargs):
            try:
                transcript = result.channel.alternatives[0].transcript
                is_final = result.is_final
                speech_final = result.speech_final

                if transcript and transcript.strip():
                    asyncio.run_coroutine_threadsafe(
                        on_transcript(transcript, is_final, speech_final),
                        stt_self._loop,
                    )
            except Exception as e:
                print(f"[STT] Transcript error: {e}")

        def on_utterance_end_handler(self_dg, utterance_end, **kwargs):
            try:
                print("[STT] Utterance end")
                if on_utterance_end:
                    asyncio.run_coroutine_threadsafe(
                        on_utterance_end(),
                        stt_self._loop,
                    )
            except Exception as e:
                print(f"[STT] Utterance end error: {e}")

        def on_speech_started(self_dg, speech_started, **kwargs):
            print("[STT] Speech started")

        def on_error(self_dg, error, **kwargs):
            print(f"[STT] Error: {error}")
            stt_self.is_connected = False

        def on_close(self_dg, close, **kwargs):
            print("[STT] Connection closed")
            stt_self.is_connected = False

        self.connection.on(LiveTranscriptionEvents.Open, on_open)
        self.connection.on(LiveTranscriptionEvents.Transcript, on_message)
        self.connection.on(LiveTranscriptionEvents.UtteranceEnd, on_utterance_end_handler)
        self.connection.on(LiveTranscriptionEvents.SpeechStarted, on_speech_started)
        self.connection.on(LiveTranscriptionEvents.Error, on_error)
        self.connection.on(LiveTranscriptionEvents.Close, on_close)

        options = LiveOptions(
            model="nova-2",
            language="en-US",
            smart_format=True,
            interim_results=True,
            utterance_end_ms="2000",
            vad_events=True,
            encoding=encoding,
            sample_rate=sample_rate,
            channels=1,
            replace=["aim:AM", "a.m.:AM", "p.m.:PM"],
        )

        started = self.connection.start(options)
        if not started:
            raise RuntimeError("Failed to start Deepgram connection")

        # Wait for connection open
        for _ in range(30):
            if self.is_connected:
                break
            await asyncio.sleep(0.1)

        if not self.is_connected:
            raise RuntimeError("Deepgram connection timed out")

        print("[STT] Deepgram ready")

        # Start keepalive task
        self._keepalive_task = asyncio.create_task(self._keepalive_loop())

    async def _keepalive_loop(self):
        """Send KeepAlive every 8 seconds to prevent Deepgram from timing out
        during long TTS playback when no audio is sent."""
        try:
            while self.is_connected:
                await asyncio.sleep(8)
                if self.is_connected and self.connection:
                    try:
                        self.connection.keep_alive()
                        print("[STT] KeepAlive sent")
                    except Exception as e:
                        print(f"[STT] KeepAlive error: {e}")
        except asyncio.CancelledError:
            pass

    def send_audio(self, audio_data: bytes):
        """Send audio chunk to Deepgram."""
        if self.connection and self.is_connected:
            try:
                self.connection.send(audio_data)
            except Exception as e:
                print(f"[STT] Send error: {e}")

    async def disconnect(self):
        """Disconnect from Deepgram."""
        if self._keepalive_task:
            self._keepalive_task.cancel()
            self._keepalive_task = None

        if self.connection:
            try:
                self.connection.finish()
                self.is_connected = False
                print("[STT] Disconnected")
            except Exception as e:
                print(f"[STT] Disconnect error: {e}")