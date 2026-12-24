from functools import lru_cache

from app.core.config import get_settings
from app.integrations.llm.base import LLMProvider
from app.integrations.llm.gemini import GeminiProvider


@lru_cache
def get_llm() -> LLMProvider:
    settings = get_settings()
    if settings.llm_provider == "gemini":
        return GeminiProvider(
            settings.gemini_api_key, settings.llm_model, settings.llm_fallback_model
        )
    raise ValueError(f"Proveedor de IA desconocido: {settings.llm_provider}")
