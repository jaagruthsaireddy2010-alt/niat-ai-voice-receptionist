"""
Smallest.ai Lightning TTS Service
Text-to-Speech using Smallest.ai Lightning v3.1 model.
Reuses a persistent HTTP client to eliminate per-sentence TLS handshake latency.
"""

import os
import httpx
from typing import AsyncGenerator, Optional
from dotenv import load_dotenv

load_dotenv()

LANGUAGE_VOICE_MAP = {
    "en": "suri",
    "hi": "suri",
    "ta": "mishka",
    "te": "sravani",
    "kn": "sravani",
    "mr": "mishka",
    "bn": "mishka",
}

DEFAULT_VOICE = "suri"
DEFAULT_LANGUAGE = "auto"


class TTSService:
    """Text-to-Speech using Smallest.ai Lightning model."""

    def __init__(self):
        self.api_key = os.getenv("SMALLEST_API_KEY", "").strip()
        if not self.api_key:
            raise ValueError("SMALLEST_API_KEY is not set in environment variables")

        self.model = "lightning_v3.1_pro"
        self.base_url = "https://api.smallest.ai/waves/v1/tts"
        self.stream_url = "https://api.smallest.ai/waves/v1/tts/stream"

        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "audio/wav",
        }

        self._current_language = DEFAULT_LANGUAGE
        self._current_voice = DEFAULT_VOICE
        self._client: Optional[httpx.AsyncClient] = None

        print(f"[TTS] Provider: Smallest.ai Lightning")
        print(f"[TTS] Default Voice: {self._current_voice} ({self._current_language})")

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=30.0,
                limits=httpx.Limits(max_keepalive_connections=10, max_connections=20),
            )
        return self._client

    def set_language(self, language_code: str):
        """Remember the caller's language. The request itself stays language=auto."""
        if language_code and language_code in LANGUAGE_VOICE_MAP:
            self._current_language = language_code
            self._current_voice = LANGUAGE_VOICE_MAP[language_code]
            print(f"[TTS] Caller language: {language_code} → voice: {self._current_voice} (language=auto)")

    async def synthesize_speech(
        self, text: str, encoding: str = "linear16", sample_rate: int = 16000, container: Optional[str] = None
    ) -> bytes:
        """Convert text to speech and return complete audio bytes."""
        payload = {
            "text": text,
            "voice_id": self._current_voice,
            "model": self.model,
            "sample_rate": 8000 if encoding == "mulaw" else sample_rate,
            "speed": 0.8,
            "language": "auto",
            "output_format": "wav",
            "remove_extra_silence": True,
        }

        client = self._get_client()
        response = await client.post(
            self.base_url,
            json=payload,
            headers=self.headers,
        )
        response.raise_for_status()
        return response.content

    async def synthesize_speech_stream(
        self, text: str, encoding: str = "linear16", sample_rate: int = 16000, container: Optional[str] = None
    ) -> AsyncGenerator[bytes, None]:
        """Convert text to speech and stream audio chunks."""
        payload = {
            "text": text,
            "voice_id": self._current_voice,
            "model": self.model,
            "sample_rate": 8000 if encoding == "mulaw" else sample_rate,
            "speed": 1.0,
            "language": "auto",
            "output_format": "wav",
            "remove_extra_silence": True,
        }

        client = self._get_client()
        async with client.stream(
            "POST",
            self.stream_url,
            json=payload,
            headers=self.headers,
        ) as response:
            response.raise_for_status()
            async for chunk in response.aiter_bytes(chunk_size=4096):
                if chunk:
                    yield chunk


# Singleton instance
tts_service = TTSService()