import asyncio
import base64
import json
from typing import Optional


class AudioStreamManager:
    """Manages audio streaming state and buffering."""

    def __init__(self):
        self.is_speaking = False
        self.is_interrupted = False
        self.audio_queue: asyncio.Queue = asyncio.Queue()
        self.current_task: Optional[asyncio.Task] = None

    def interrupt(self):
        """Interrupt current audio playback."""
        self.is_interrupted = True
        self.is_speaking = False
        if self.current_task and not self.current_task.done():
            self.current_task.cancel()
        # Clear the queue
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except asyncio.QueueEmpty:
                break

    def reset_interrupt(self):
        """Reset the interrupt flag."""
        self.is_interrupted = False

    def start_speaking(self):
        """Mark the assistant as currently speaking."""
        self.is_speaking = True
        self.is_interrupted = False

    def stop_speaking(self):
        """Mark the assistant as done speaking."""
        self.is_speaking = False

    def encode_audio_chunk(self, audio_bytes: bytes) -> str:
        """Encode audio bytes to base64 string for WebSocket transmission."""
        return base64.b64encode(audio_bytes).decode("utf-8")

    def create_audio_message(self, audio_bytes: bytes, is_final: bool = False) -> dict:
        """Create a WebSocket message containing audio data."""
        return {
            "type": "audio_chunk",
            "audio": self.encode_audio_chunk(audio_bytes),
            "is_final": is_final,
        }

    def create_status_message(self, status: str, **kwargs) -> dict:
        """Create a status update message."""
        msg = {"type": "status", "status": status}
        msg.update(kwargs)
        return msg

    def create_transcript_message(
        self, transcript: str, is_final: bool, speech_final: bool
    ) -> dict:
        """Create a transcript message."""
        return {
            "type": "transcript",
            "text": transcript,
            "is_final": is_final,
            "speech_final": speech_final,
        }

    def create_response_message(self, text: str) -> dict:
        """Create an AI response text message."""
        return {
            "type": "ai_response",
            "text": text,
        }

    def create_lead_message(self, lead_data: dict) -> dict:
        """Create a lead capture message."""
        return {
            "type": "lead_captured",
            "data": lead_data,
        }

    def create_error_message(self, error: str) -> dict:
        """Create an error message."""
        return {
            "type": "error",
            "message": error,
        }