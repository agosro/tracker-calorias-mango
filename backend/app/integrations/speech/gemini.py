import logging

import httpx2
from google import genai
from google.genai import errors, types

from app.integrations.speech.base import SpeechError, SpeechProvider
from app.integrations.speech.prompts import INSTRUCTIONS

logger = logging.getLogger(__name__)

TIMEOUT_MS = 20_000


class GeminiSpeech(SpeechProvider):
    def __init__(self, api_key: str, model: str, fallback_model: str) -> None:
        self._client = genai.Client(
            api_key=api_key, http_options=types.HttpOptions(timeout=TIMEOUT_MS)
        )
        self._models = (model, fallback_model)

    def transcribe(self, audio: bytes, mime_type: str) -> str:
        statuses = []
        for model in self._models:
            try:
                response = self._client.models.generate_content(
                    model=model,
                    contents=[types.Part.from_bytes(data=audio, mime_type=mime_type)],
                    config=types.GenerateContentConfig(
                        system_instruction=INSTRUCTIONS, temperature=0
                    ),
                )
                return (response.text or "").strip()
            except errors.APIError as error:
                statuses.append(error.code)
                logger.warning("Falló la voz: %s %s", error.code, error.status)
            except httpx2.HTTPError as error:
                logger.warning("Falló la voz: %s", type(error).__name__)
        status = 429 if 429 in statuses else next(iter(statuses), None)
        raise SpeechError("La voz falló con los dos modelos", status)
