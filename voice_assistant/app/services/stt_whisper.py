import os
import io
import wave
import math
import struct
import asyncio
import httpx
from typing import Callable, Optional


class WhisperSTTService:
    """
    Buffers incoming PCM audio (linear16, 16kHz) with energy-based VAD.
    When silence follows speech, transcribes via Groq Whisper API.
    Compatible with Twilio audio format.
    """
    SAMPLE_RATE = 16000
    SAMPLE_WIDTH = 2   # 16-bit
    SPEECH_RMS_THRESHOLD = 500   # out of 32768
    SILENCE_CHUNKS_NEEDED = 6    # ~600ms silence before transcribing (was 10 = 1s)
    MIN_SPEECH_CHUNKS = 2        # at least ~200ms of speech

    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY")
        if not self.api_key:
            raise ValueError("GROQ_API_KEY not set")

        self._on_transcript: Optional[Callable] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

        self._buf: bytearray = bytearray()
        self._in_speech: bool = False
        self._silence_chunks: int = 0
        self._speech_chunks: int = 0

    def start(self, on_transcript: Callable, loop: asyncio.AbstractEventLoop):
        self._on_transcript = on_transcript
        self._loop = loop
        print("[Whisper] STT ready (Groq Whisper)")

    def _rms(self, chunk: bytes) -> float:
        n = len(chunk) // 2
        if n == 0:
            return 0.0
        samples = struct.unpack(f'<{n}h', chunk[:n * 2])
        return math.sqrt(sum(s * s for s in samples) / n)

    def process_audio(self, audio_bytes: bytes):
        """Call this for every PCM chunk received from the client."""
        if not self._on_transcript:
            return

        rms = self._rms(audio_bytes)
        is_speech = rms > self.SPEECH_RMS_THRESHOLD

        if is_speech:
            if not self._in_speech:
                print(f"[Whisper] Speech started (RMS={rms:.0f})")
            self._in_speech = True
            self._silence_chunks = 0
            self._speech_chunks += 1
            self._buf.extend(audio_bytes)

        elif self._in_speech:
            self._silence_chunks += 1
            self._buf.extend(audio_bytes)  # keep trailing silence for context

            if self._silence_chunks >= self.SILENCE_CHUNKS_NEEDED:
                if self._speech_chunks >= self.MIN_SPEECH_CHUNKS:
                    audio = bytes(self._buf)
                    asyncio.run_coroutine_threadsafe(
                        self._transcribe(audio), self._loop
                    )
                self._reset()

    def _reset(self):
        self._buf = bytearray()
        self._in_speech = False
        self._silence_chunks = 0
        self._speech_chunks = 0

    async def _transcribe(self, pcm_data: bytes):
        try:
            wav_bytes = self._to_wav(pcm_data)
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.post(
                    "https://api.groq.com/openai/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    files={"file": ("audio.wav", wav_bytes, "audio/wav")},
                    data={"model": "whisper-large-v3-turbo", "language": "en"},
                )
                response.raise_for_status()
                text = response.json().get("text", "").strip()

            if text and self._on_transcript:
                print(f"[Whisper] '{text}'")
                await self._on_transcript(text, True, True)

        except Exception as e:
            print(f"[Whisper] Transcription error: {e}")

    def _to_wav(self, pcm: bytes) -> bytes:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(self.SAMPLE_WIDTH)
            wf.setframerate(self.SAMPLE_RATE)
            wf.writeframes(pcm)
        return buf.getvalue()
