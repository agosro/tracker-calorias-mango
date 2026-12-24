import httpx2
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from app.integrations.llm.base import LLMError, LLMProvider

TIMEOUT_MS = 10_000  # el mínimo que acepta Gemini

# Gemini rechaza los esquemas con muchos límites. Los valida el código al recibir la respuesta
LIMITS = {"minLength", "maxLength", "minItems", "maxItems", "minimum", "maximum"}


class GeminiProvider(LLMProvider):
    def __init__(self, api_key: str, model: str, fallback_model: str) -> None:
        self._client = genai.Client(
            api_key=api_key, http_options=types.HttpOptions(timeout=TIMEOUT_MS)
        )
        self._model = model
        # Los modelos gratis se saturan por momentos, pero no todos a la vez
        self._fallback_model = fallback_model

    def _call(
        self, instructions: str, content: str, schema: type[BaseModel], is_retry: bool
    ) -> str:
        config = types.GenerateContentConfig(
            system_instruction=instructions,
            response_mime_type="application/json",
            response_json_schema=without_limits(schema.model_json_schema()),
            temperature=0,
        )
        try:
            response = self._client.models.generate_content(
                model=self._fallback_model if is_retry else self._model,
                contents=content,
                config=config,
            )
        except errors.APIError as error:
            raise LLMError(f"{error.code} {error.status}", error.code) from error
        except httpx2.HTTPError as error:
            raise LLMError(type(error).__name__) from error
        if not response.text:
            raise LLMError("Respuesta vacía")
        return response.text


def without_limits(schema):
    if isinstance(schema, dict):
        return {key: without_limits(value) for key, value in schema.items() if key not in LIMITS}
    if isinstance(schema, list):
        return [without_limits(item) for item in schema]
    return schema
