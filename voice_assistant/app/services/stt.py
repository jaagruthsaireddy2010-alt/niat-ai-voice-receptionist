"""
Deepgram streaming speech-to-text (Nova-3).

The browser sends 16 kHz 16-bit PCM. Deepgram returns interim text while the
person is talking, then one final line after about a second of silence.
That pause is long enough to finish a thought, and short enough that the
reply does not sit waiting.
"""

import os
import sys
import asyncio
import json
from typing import Callable, Optional
from urllib.parse import urlencode
from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

load_dotenv()

# Languages this receptionist can hold a call in.
STT_LANGUAGES = ["en", "hi", "ta", "te", "kn", "mr", "bn"]

# Milliseconds of silence before Deepgram closes the phrase.
# 10 ms (the console's sample value) cuts a sentence on every breath.
ENDPOINTING_MS = 550


class STTService:
    def __init__(self):
        self.api_key = os.getenv("DEEPGRAM_API_KEY", "").strip()
        if not self.api_key:
            raise ValueError("DEEPGRAM_API_KEY is not set in environment variables")

        self.ws = None
        self.is_connected = False
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._receiver_task: Optional[asyncio.Task] = None
        self._keepalive_task: Optional[asyncio.Task] = None
        self._on_transcript: Optional[Callable] = None
        self._on_utterance_end: Optional[Callable] = None
        self._detected_language: Optional[str] = None
        self._languages = list(STT_LANGUAGES)
        self._sample_rate = 16000

    @property
    def detected_language(self) -> Optional[str]:
        return self._detected_language

    def _listen_url(
        self,
        sample_rate: int,
        languages: list,
        phone_mode: bool = False,
        keyterms: Optional[list] = None,
    ) -> str:
        endpointing = 1400 if phone_mode else ENDPOINTING_MS
        utterance_end = "1600" if phone_mode else "1000"
        smart_format = "false" if phone_mode else "true"

        params = [
            ("model", "nova-3"),
            ("encoding", "linear16"),
            ("sample_rate", str(sample_rate)),
            ("channels", "1"),
            ("interim_results", "true"),
            ("endpointing", str(endpointing)),
            ("utterance_end_ms", utterance_end),
            ("smart_format", smart_format),
            ("punctuate", "true"),
            ("vad_events", "true"),
        ]
        if len(languages) == 1:
            params.append(("language", languages[0]))
        else:
            params.append(("language", "multi"))

        if keyterms and languages == ["en"]:
            for term in keyterms:
                params.append(("keyterm", term))

        return "wss://api.deepgram.com/v1/listen?" + urlencode(params)

    async def connect(
        self,
        on_transcript: Callable,
        on_utterance_end: Optional[Callable] = None,
        encoding: str = "linear16",
        sample_rate: int = 16000,
        languages: Optional[list] = None,
        phone_mode: bool = False,
        keyterms: Optional[list] = None,
    ):
        import websockets

        self._loop = asyncio.get_running_loop()
        self._on_transcript = on_transcript
        self._on_utterance_end = on_utterance_end
        self._languages = list(languages or STT_LANGUAGES)
        self._sample_rate = sample_rate

        url = self._listen_url(
            sample_rate, self._languages, phone_mode=phone_mode, keyterms=keyterms
        )
        mode_tag = " [PHONE MODE]" if phone_mode else ""
        print(f"[STT] Connecting Deepgram Nova-3 ({', '.join(self._languages)}){mode_tag}")

        self.ws = await websockets.connect(
            url,
            extra_headers={"Authorization": f"Token {self.api_key}"},
            ping_interval=20,
            ping_timeout=20,
            max_size=None,
        )
        self.is_connected = True
        ep = 1400 if phone_mode else ENDPOINTING_MS
        print(f"[STT] Deepgram connected (PCM @ {sample_rate}Hz, endpointing {ep}ms){mode_tag}")

        self._receiver_task = asyncio.create_task(self._receive_loop())
        self._keepalive_task = asyncio.create_task(self._keepalive())

    async def _keepalive(self):
        try:
            while self.is_connected and self.ws:
                await asyncio.sleep(5)
                if self.is_connected and self.ws:
                    await self.ws.send(json.dumps({"type": "KeepAlive"}))
        except asyncio.CancelledError:
            pass
        except Exception as e:
            if self.is_connected:
                print(f"[STT] Keepalive ended: {e}")

    async def _receive_loop(self):
        try:
            async for raw_message in self.ws:
                if isinstance(raw_message, bytes):
                    continue
                try:
                    message = json.loads(raw_message)
                except json.JSONDecodeError:
                    continue
                msg_type = message.get("type", "")
                try:
                    if msg_type == "Results":
                        await self._handle_results(message)
                    elif msg_type == "UtteranceEnd":
                        if self._on_utterance_end:
                            await self._on_utterance_end()
                    elif msg_type == "Error":
                        print(f"[STT] Deepgram error: {message}")
                except Exception as e:
                    print(f"[STT] Message handling error: {e}")
        except Exception as e:
            if self.is_connected:
                print(f"[STT] WebSocket receive error: {e}")
        finally:
            self.is_connected = False

    async def _handle_results(self, message: dict):
        channel = message.get("channel") or {}
        alternatives = channel.get("alternatives") or [{}]
        alternative = alternatives[0] or {}
        transcript = (alternative.get("transcript") or "").strip()
        is_final = bool(message.get("is_final"))
        speech_final = bool(message.get("speech_final"))

        languages = alternative.get("languages") or []
        if languages:
            self._detected_language = str(languages[0]).split("-")[0].lower()

        confidence = alternative.get("confidence")
        low_conf = False
        if transcript and (is_final or speech_final) and confidence is not None:
            try:
                if float(confidence) < 0.25:
                    print(f"[STT] Ignored low-confidence ({float(confidence):.2f}): {transcript}")
                    low_conf = True
            except (TypeError, ValueError):
                pass

        if transcript and not low_conf:
            if is_final or speech_final:
                print(f"[STT] Final ({self._detected_language or '?'}): {transcript}")
            if self._on_transcript:
                await self._on_transcript(transcript, is_final, speech_final)

        # Always fire utterance end on speech_final, even if this trailing packet had empty text
        if speech_final and self._on_utterance_end:
            await self._on_utterance_end()

    def send_audio(self, audio_data: bytes):
        if self.ws and self.is_connected and self._loop:
            try:
                asyncio.run_coroutine_threadsafe(self.ws.send(audio_data), self._loop)
            except Exception as e:
                print(f"[STT] Send error: {e}")

    async def reconnect(self, languages: Optional[list], phone_mode: bool = False):
        """Re-open the stream locked to the caller's chosen language or phone mode."""
        sample_rate = self._sample_rate
        on_transcript = self._on_transcript
        on_utterance_end = self._on_utterance_end
        await self.disconnect()
        await self.connect(
            on_transcript=on_transcript,
            on_utterance_end=on_utterance_end,
            sample_rate=sample_rate,
            languages=languages,
            phone_mode=phone_mode,
        )

    async def disconnect(self):
        self.is_connected = False

        for task in (self._keepalive_task, self._receiver_task):
            if task:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        self._keepalive_task = None
        self._receiver_task = None

        if self.ws:
            try:
                await self.ws.send(json.dumps({"type": "CloseStream"}))
                await self.ws.close()
                print("[STT] Deepgram disconnected")
            except Exception as e:
                print(f"[STT] Disconnect error: {e}")
            self.ws = None
