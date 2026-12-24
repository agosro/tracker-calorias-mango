"""La búsqueda a mano es en español y USDA está en inglés. La IA solo traduce."""

import json

from pydantic import BaseModel, Field

from app.integrations.llm.base import LLMError, LLMProvider
from app.modules.foods.prompts import TO_ENGLISH, TO_SPANISH


class Query(BaseModel):
    english: str = Field(min_length=2, max_length=100)


class Names(BaseModel):
    names: list[str]


def to_english(llm: LLMProvider, text: str) -> str:
    """Si la IA falla, se busca con lo que escribió."""
    try:
        return llm.generate(TO_ENGLISH, json.dumps(text, ensure_ascii=False), Query).english
    except LLMError:
        return text


def to_spanish(llm: LLMProvider, names: list[str]) -> list[str]:
    """Si la IA falla o no responde todos, quedan en inglés."""
    if not names:
        return []
    try:
        content = json.dumps(names, ensure_ascii=False)
        translated = llm.generate(TO_SPANISH, content, Names).names
    except LLMError:
        return names
    return translated if len(translated) == len(names) else names
