import os
from typing import AsyncGenerator, List, Dict
from dotenv import load_dotenv

load_dotenv()

from business_config.config_loader import system_prompt, business_config

USE_GROQ = os.getenv("USE_GROQ", "false").lower() == "true"
USE_OPENROUTER = os.getenv("USE_OPENROUTER", "false").lower() == "true"


class LLMService:
    def __init__(self):
        self.model = None
        self.client = None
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
        self.model = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant").strip()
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

    async def get_response(
        self,
        conversation_history: List[Dict[str, str]],
        user_message: str,
    ) -> str:
        """Get complete response from LLM."""
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(conversation_history)
        messages.append({"role": "user", "content": user_message})

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=300,
            temperature=0.7,
        )

        return response.choices[0].message.content.strip()

    async def get_response_stream(
        self,
        conversation_history: List[Dict[str, str]],
        user_message: str,
    ) -> AsyncGenerator[str, None]:
        """Stream response token by token."""
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(conversation_history)
        messages.append({"role": "user", "content": user_message})

        stream = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=300,
            temperature=0.7,
            stream=True,
        )

        async for chunk in stream:
            if chunk.choices[0].delta.content is not None:
                yield chunk.choices[0].delta.content


llm_service = LLMService()