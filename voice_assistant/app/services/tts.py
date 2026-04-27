import os
import httpx
from typing import AsyncGenerator, Optional
from dotenv import load_dotenv

load_dotenv()


class TTSService:
    """Text-to-Speech using Deepgram Aura TTS (aura-2-helena-en)."""

    def __init__(self):
        self.api_key = os.getenv("DEEPGRAM_API_KEY", "").strip()
        self.voice = os.getenv("DEEPGRAM_TTS_VOICE", "aura-2-helena-en").strip()
        self.base_url = "https://api.deepgram.com/v1/speak"

        if not self.api_key:
            raise ValueError("DEEPGRAM_API_KEY is not set in environment variables")

        self.headers = {
            "Authorization": f"Token {self.api_key}",
            "Content-Type": "application/json",
        }

        print(f"[TTS] Provider: Deepgram Aura")
        print(f"[TTS] Voice: {self.voice}")

    async def synthesize_speech(
        self, text: str, encoding: str = "mp3", sample_rate: int = 16000, container: Optional[str] = None
    ) -> bytes:
        """Convert text to speech and return complete audio bytes."""
        params = {
            "model": self.voice,
            "encoding": encoding,
            "sample_rate": sample_rate,
        }
        if container:
            params["container"] = container

        payload = {"text": text}

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                self.base_url,
                params=params,
                json=payload,
                headers=self.headers,
            )
            response.raise_for_status()
            return response.content

    async def synthesize_speech_stream(
        self, text: str, encoding: str = "mp3", sample_rate: int = 16000, container: Optional[str] = None
    ) -> AsyncGenerator[bytes, None]:
        """Convert text to speech and stream audio chunks."""
        params = {
            "model": self.voice,
            "encoding": encoding,
            "sample_rate": sample_rate,
        }
        if container:
            params["container"] = container
            
        payload = {"text": text}

        async with httpx.AsyncClient(timeout=60.0) as client:
            async with client.stream(
                "POST",
                self.base_url,
                params=params,
                json=payload,
                headers=self.headers,
            ) as response:
                response.raise_for_status()
                async for chunk in response.aiter_bytes(chunk_size=4096):
                    if chunk:
                        yield chunk


# Singleton instance
tts_service = TTSService()