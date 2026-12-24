from functools import lru_cache

from app.core.config import get_settings
from app.integrations.speech.base import SpeechProvider
from app.integrations.speech.gemini import GeminiSpeech


@lru_cache
def get_speech() -> SpeechProvider:
    settings = get_settings()
    if settings.speech_provider == "gemini":
        return GeminiSpeech(
            settings.gemini_api_key, settings.llm_model, settings.llm_fallback_model
        )
    raise ValueError(f"Proveedor de voz desconocido: {settings.speech_provider}")
