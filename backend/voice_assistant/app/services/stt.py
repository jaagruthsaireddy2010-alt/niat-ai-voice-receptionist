import os
import asyncio
from typing import Callable, Optional
from dotenv import load_dotenv

load_dotenv()


class STTService:
    def __init__(self):
        self.api_key = os.getenv("DEEPGRAM_API_KEY")
        if not self.api_key:
            raise ValueError("DEEPGRAM_API_KEY is not set in environment variables")

        self.connection = None
        self.is_connected = False
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    async def connect(
        self,
        on_transcript: Callable,
        on_utterance_end: Optional[Callable] = None,
    ):
        """Connect to Deepgram streaming STT using v3 SDK."""
        self._loop = asyncio.get_event_loop()

        from deepgram import (
            DeepgramClient,
            LiveTranscriptionEvents,
            LiveOptions,
        )

        client = DeepgramClient(self.api_key)
        self.connection = client.listen.live.v("1")

        def on_open(self_dg, open_event, **kwargs):
            print("[STT] Deepgram connection opened successfully")
            self.is_connected = True

        def on_message(self_dg, result, **kwargs):
            try:
                transcript = result.channel.alternatives[0].transcript
                is_final = result.is_final
                speech_final = result.speech_final

                if transcript and transcript.strip():
                    asyncio.run_coroutine_threadsafe(
                        on_transcript(transcript, is_final, speech_final),
                        self._loop,
                    )
            except Exception as e:
                print(f"[STT] Error processing transcript: {e}")

        def on_utterance_end_handler(self_dg, utterance_end, **kwargs):
            try:
                print("[STT] Utterance end detected")
                if on_utterance_end:
                    asyncio.run_coroutine_threadsafe(
                        on_utterance_end(),
                        self._loop,
                    )
            except Exception as e:
                print(f"[STT] Error on utterance end: {e}")

        def on_speech_started(self_dg, speech_started, **kwargs):
            print("[STT] Speech started")

        def on_error(self_dg, error, **kwargs):
            print(f"[STT] Deepgram error: {error}")

        def on_close(self_dg, close, **kwargs):
            print("[STT] Deepgram connection closed")
            self.is_connected = False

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
            utterance_end_ms="1000",
            vad_events=True,
            encoding="linear16",
            sample_rate=16000,
            channels=1,
        )

        started = self.connection.start(options)
        if not started:
            raise RuntimeError("Failed to start Deepgram connection")

        # Wait for connection to fully open
        for i in range(20):
            if self.is_connected:
                break
            await asyncio.sleep(0.1)

        if not self.is_connected:
            raise RuntimeError("Deepgram connection timed out")

        print("[STT] Deepgram fully connected and ready")

    def send_audio(self, audio_data: bytes):
        """Send audio chunk to Deepgram."""
        if self.connection and self.is_connected:
            try:
                self.connection.send(audio_data)
            except Exception as e:
                print(f"[STT] Error sending audio: {e}")

    async def disconnect(self):
        """Disconnect from Deepgram."""
        if self.connection:
            try:
                self.connection.finish()
                self.is_connected = False
                print("[STT] Deepgram disconnected")
            except Exception as e:
                print(f"[STT] Error disconnecting: {e}")