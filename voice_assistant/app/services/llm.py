import os
import re
from typing import AsyncGenerator, List, Dict
from dotenv import load_dotenv

load_dotenv()

from business_config.config_loader import system_prompt, business_config

USE_GROQ = os.getenv("USE_GROQ", "false").lower() == "true"
USE_OPENROUTER = os.getenv("USE_OPENROUTER", "false").lower() == "true"

# The model sometimes continues the call as a script. Cut that off.
_SCRIPT_CUT = re.compile(
    r"\(\s*waiting\b|\bwaiting for\b|\buser\s*:|\buser's\b|\buser(?:user)+\b|\buser\s*$|\byou\s*:|\bassistant\s*:|\bcaller\s*:",
    re.IGNORECASE,
)


def reply_was_cut(text: str) -> bool:
    return bool(text and _SCRIPT_CUT.search(text))


def clip_spoken_reply(text: str) -> str:
    """Keep up to four spoken sentences and drop any fake transcript or bracket tags."""
    if not text:
        return ""
    text = re.sub(r"\[[^\]]*\]", " ", text)
    cut = _SCRIPT_CUT.search(text)
    if cut:
        text = text[:cut.start()]
    text = re.sub(r"\s+", " ", text).strip(" \n\t-")
    parts = re.split(r"(?<=[.!?।])\s+", text)
    kept = [part.strip() for part in parts if part.strip()]
    return " ".join(kept[:4]).strip()


class LLMService:
    def __init__(self):
        self.model = None
        self.client = None
        self.provider = ""
        self._setup_client()

    def _setup_client(self):
        """Setup the fastest available LLM client."""
        if USE_GROQ:
            self._setup_groq()
        elif USE_OPENROUTER:
            self._setup_openrouter()
        else:
            self._setup_openai()

    def _setup_groq(self):
        """Setup Groq client — fastest option."""
        from groq import AsyncGroq

        api_key = os.getenv("GROQ_API_KEY", "").strip()
        if not api_key:
            raise ValueError("GROQ_API_KEY is not set in .env file")

        self.client = AsyncGroq(api_key=api_key)
        self.model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
        self.provider = "groq"

        print(f"[LLM] Provider: Groq (fast)")
        print(f"[LLM] Model: {self.model}")
        print(f"[LLM] Business: {business_config.get('business_name')}")

    def _setup_openrouter(self):
        """Setup OpenRouter client."""
        from openai import AsyncOpenAI
        import httpx

        self.client = AsyncOpenAI(
            api_key=os.getenv("OPENROUTER_API_KEY", "").strip(),
            base_url="https://openrouter.ai/api/v1",
            http_client=httpx.AsyncClient(
                headers={
                    "HTTP-Referer": "http://localhost:5173",
                    "X-Title": business_config.get("business_name", "AI Voice Receptionist"),
                }
            ),
        )
        self.model = os.getenv("OPENROUTER_MODEL", "openai/gpt-oss-120b:free").strip()
        self.provider = "openrouter"

        print(f"[LLM] Provider: OpenRouter")
        print(f"[LLM] Model: {self.model}")

    def _setup_openai(self):
        """Setup OpenAI client."""
        from openai import AsyncOpenAI

        self.client = AsyncOpenAI(
            api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        )
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o").strip()
        self.provider = "openai"

        print(f"[LLM] Provider: OpenAI")
        print(f"[LLM] Model: {self.model}")

    def _messages(
        self,
        conversation_history,
        user_message,
        language_name: str = None,
        rag_context: str = "",
    ):
        prompt = system_prompt
        final_user_msg = user_message
        if language_name:
            if language_name.lower() == "english":
                prompt += (
                    "\n\nSTRICT LANGUAGE RULE — ACTIVE LANGUAGE: English\n"
                    "- Reply in clear, natural, concise English.\n"
                    "- If a hidden note gives a confirmed 10-digit phone number, accept it immediately, "
                    "read the digits back with spaces (e.g. 9 8 8 6 7 5 1 6 6 2), and move to the next question.\n"
                    "- If a hidden note says only partial digits were heard, ask ONLY for the missing digits.\n"
                    "- NEVER print bracketed notes or tags in your reply. Never claim we only support one language.\n"
                    "- Use 1 to 2 sentences for quick replies, or up to 3 to 4 sentences when a full explanation is needed. Never write 'User', 'User:', or 'Waiting'."
                )
                final_user_msg = f"{user_message}\n[Reply naturally in English, no 'User' text.]"
            else:
                prompt += (
                    f"\n\nSTRICT LANGUAGE RULE — ACTIVE LANGUAGE: {language_name}\n"
                    f"- Reply ONLY in natural, everyday spoken {language_name} native script (the way a friendly Indian receptionist talks on the phone — NOT formal textbook or literary {language_name}).\n"
                    f"- NEVER write English sentences anywhere in the reply — including openings, confirmations, and goodbyes (no 'Before we hang up', 'We will contact you', 'Thank you for choosing', 'Got it', or 'I'm sorry'). Translate the meaning naturally into {language_name}.\n"
                    f"- You may keep single everyday gym/booking words in English (membership, monthly, annual, trial, yoga, physiotherapy, trainer, gym, appointment) and phone numbers as digits (0-9).\n"
                    f"- Ask strictly ONE question per reply. NEVER use parentheses () or bracketed notes.\n"
                    f"- If a hidden note gives a confirmed 10-digit phone number, accept it immediately, "
                    f"read the digits back with spaces (e.g. 9 8 8 6 7 5 1 6 6 2) in {language_name}, and ask ONLY the next single missing question.\n"
                    f"- If a hidden note says only partial digits were heard, ask ONLY for the missing digits in {language_name}.\n"
                    f"- Keep routine replies to 1–2 short sentences, and explanations to 2–3 short, easy-to-understand spoken sentences. Never write 'User', 'User:', or 'Waiting'."
                )
                final_user_msg = f"{user_message}\n[Reply ONLY in {language_name} native script, no 'User' text.]"

        if rag_context:
            prompt += (
                "\n\nVERIFIED BUSINESS FACTS (use these exact facts if relevant to the caller's question; "
                "do not mention 'facts' or 'reference'):\n"
                f"{rag_context}"
            )

        messages = [{"role": "system", "content": prompt}]
        messages.extend(conversation_history)
        messages.append({"role": "user", "content": final_user_msg})
        return messages

    def _pick_model(self, language_name: str = None) -> str:
        # GPT-OSS 20B runs at ~1000 TPS for fast English replies; keep 120B for Indian languages
        if self.provider == "groq" and language_name and language_name.lower() == "english":
            return "openai/gpt-oss-20b"
        return self.model

    def _request_kwargs(self, messages, stream: bool, language_name: str = None):
        active_model = self._pick_model(language_name)
        kwargs = {
            "model": active_model,
            "messages": messages,
            "max_tokens": 450,
            "temperature": 0.3,
            "stop": ["\nUser", "User:", "Assistant:", "(waiting"],
            "stream": stream,
        }
        if "gpt-oss" in (active_model or ""):
            kwargs["reasoning_effort"] = "low"
            kwargs["reasoning_format"] = "hidden"
        return kwargs

    async def get_response(
        self,
        conversation_history: List[Dict[str, str]],
        user_message: str,
        language_name: str = None,
        rag_context: str = "",
    ) -> str:
        """Get complete response from LLM."""
        messages = self._messages(
            conversation_history, user_message, language_name, rag_context=rag_context
        )
        response = await self.client.chat.completions.create(
            **self._request_kwargs(messages, stream=False, language_name=language_name)
        )
        content = response.choices[0].message.content or ""
        return content.strip()

    async def get_response_stream(
        self,
        conversation_history: List[Dict[str, str]],
        user_message: str,
        language_name: str = None,
        rag_context: str = "",
    ) -> AsyncGenerator[str, None]:
        """Stream the spoken reply. Reasoning tokens are not spoken."""
        messages = self._messages(
            conversation_history, user_message, language_name, rag_context=rag_context
        )
        stream = await self.client.chat.completions.create(
            **self._request_kwargs(messages, stream=True, language_name=language_name)
        )

        async for chunk in stream:
            delta = chunk.choices[0].delta
            content = getattr(delta, "content", None)
            if content:
                yield content


llm_service = LLMService()