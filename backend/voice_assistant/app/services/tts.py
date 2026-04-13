import os
import asyncio
import httpx
from typing import AsyncGenerator
from dotenv import load_dotenv

load_dotenv()


class TTSService:
    def __init__(self):
        self.api_key = os.getenv("ELEVENLABS_API_KEY")
        self.voice_id = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
        self.base_url = "https://api.elevenlabs.io/v1"

        if not self.api_key:
            raise ValueError("ELEVENLABS_API_KEY is not set in environment variables")

        self.headers = {
            "Accept": "audio/mpeg",
            "Content-Type": "application/json",
            "xi-api-key": self.api_key,
        }

    async def synthesize_speech(self, text: str) -> bytes:
        """Convert text to speech and return complete audio bytes."""
        url = f"{self.base_url}/text-to-speech/{self.voice_id}"

        payload = {
            "text": text,
            "model_id": "eleven_turbo_v2",
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.75,
                "style": 0.0,
                "use_speaker_boost": True,
            },
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=payload, headers=self.headers)
            response.raise_for_status()
            return response.content

    async def synthesize_speech_stream(
        self, text: str
    ) -> AsyncGenerator[bytes, None]:
        """Convert text to speech and stream audio chunks."""
        url = f"{self.base_url}/text-to-speech/{self.voice_id}/stream"

        payload = {
            "text": text,
            "model_id": "eleven_turbo_v2",
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.75,
                "style": 0.0,
                "use_speaker_boost": True,
            },
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            async with client.stream(
                "POST", url, json=payload, headers=self.headers
            ) as response:
                response.raise_for_status()
                async for chunk in response.aiter_bytes(chunk_size=4096):
                    if chunk:
                        yield chunk

    async def synthesize_with_timestamps(self, text: str) -> bytes:
        """Alternative method using eleven_monolingual_v1 for faster response."""
        url = f"{self.base_url}/text-to-speech/{self.voice_id}"

        payload = {
            "text": text,
            "model_id": "eleven_turbo_v2_5",
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.75,
            },
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=payload, headers=self.headers)
            response.raise_for_status()
            return response.content


# Singleton instance
tts_service = TTSService()