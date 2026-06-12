from functools import lru_cache

from app.ai.providers.base import LLMProvider
from app.ai.providers.claude import ClaudeProvider
from app.ai.providers.gemini import GeminiProvider
from app.ai.providers.mock import MockProvider
from app.core.config import settings


@lru_cache(maxsize=1)
def get_provider() -> LLMProvider:
    """Selecciona el provider activo según LLM_PROVIDER (Strategy)."""
    provider = settings.llm_provider.lower()
    if provider == "mock":
        return MockProvider()
    if provider == "claude":
        return ClaudeProvider(settings.anthropic_api_key)
    if provider == "gemini":
        return GeminiProvider(settings.gemini_api_key)
    raise ValueError(f"LLM_PROVIDER desconocido: {settings.llm_provider!r}")
