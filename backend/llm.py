"""Featherless AI LLM integration (OpenAI-compatible API).

Replaces the previous Gemini-based LlmChat with Featherless AI using
the DeepSeek-V4-Flash model via OpenAI-compatible endpoint.
"""
import os
import logging
from typing import Optional
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

FEATHERLESS_BASE_URL = "https://api.featherless.ai/v1"
FEATHERLESS_MODEL = "deepseek-ai/DeepSeek-V4-Flash"


class UserMessage:
    def __init__(self, text: str):
        self.text = text


class LlmChat:
    """OpenAI-compatible chat client for Featherless AI."""
    
    def __init__(self, api_key: str, session_id: str = None, system_message: str = None):
        self.api_key = api_key
        self.session_id = session_id
        self.system_message = system_message
        self.model = FEATHERLESS_MODEL
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=FEATHERLESS_BASE_URL,
        )

    def with_model(self, provider: str, model: str):
        """Compatibility shim for old API. Ignores provider, sets model if OpenAI-compatible."""
        if provider == "openai" or provider == "featherless":
            self.model = model
        # Ignore gemini/other providers - we only support Featherless now
        return self

    async def send_message(self, message: UserMessage) -> str:
        """Send a message and return the response text."""
        messages = []
        if self.system_message:
            messages.append({"role": "system", "content": self.system_message})
        messages.append({"role": "user", "content": message.text})
        
        try:
            response = await self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.2,
                max_tokens=4096,
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"Featherless AI LLM Error: {e}")
            raise


async def get_embedding(text: str, api_key: str = None) -> list[float]:
    """Generate embedding using Featherless AI or fallback to OpenAI text-embedding-3-small.
    
    Featherless AI may not expose embeddings endpoint; fallback to OpenAI if needed.
    """
    api_key = api_key or os.environ.get("FEATHERLESS_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        logger.warning("No API key for embeddings")
        return [0.0] * 1536  # Return zero vector as fallback
    
    try:
        client = AsyncOpenAI(
            api_key=api_key,
            base_url=FEATHERLESS_BASE_URL if api_key == os.environ.get("FEATHERLESS_API_KEY") else None,
        )
        response = await client.embeddings.create(
            model="text-embedding-3-small",
            input=text[:8000],  # Truncate to max tokens
        )
        return response.data[0].embedding
    except Exception as e:
        logger.warning(f"Embedding generation failed: {e}")
        # Return zero vector as fallback (1536 dims for text-embedding-3-small)
        return [0.0] * 1536