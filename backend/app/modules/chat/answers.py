"""Respuestas cortas que se entienden sin la IA: "sí", "es un snack", "150 g"."""

import re

from app.core.text import normalize
from app.modules.diary import service as diary

MEAL_WORDS = {
    "desayuno": diary.MealKind.BREAKFAST,
    "almuerzo": diary.MealKind.LUNCH,
    "merienda": diary.MealKind.MERIENDA,
    "cena": diary.MealKind.DINNER,
    "snack": diary.MealKind.SNACK,
}
YES = {"si", "dale", "ok", "correcto", "exacto", "claro", "bueno"}
FILLER = {"no", "es", "era", "fue", "un", "una", "el", "la", "en", "de", "mi", "como"} | YES


# Solo saludos: "hola, comí una banana" tiene que anotar la banana. "Mango" solo cuenta después
# de un saludo, porque solo es la fruta
_HI = (
    r"(?:hola+|holis|hey|saludos|buen dia|buenos dias|buenas tardes|buenas noches|buenas"
    r"|que tal|como estas|como andas|como va)"
)
GREETING = re.compile(rf"{_HI}(?: (?:{_HI}|mango))*")
GREETINGS = {
    "buen dia": "¡Buen día!",
    "buenos dias": "¡Buen día!",
    "buenas tardes": "¡Buenas tardes!",
    "buenas noches": "¡Buenas noches!",
}
HELLO = "¡Hola!"


def greeting_for(text: str) -> str | None:
    """El saludo con que se contesta, o None si el mensaje no es solo un saludo."""
    words = " ".join(words_of(text))
    if not GREETING.fullmatch(words):
        return None
    return next((reply for said, reply in GREETINGS.items() if said in words), HELLO)


def is_greeting_reply(text: str) -> bool:
    return text.startswith((HELLO, *GREETINGS.values()))


def words_of(text: str) -> list[str]:
    return re.findall(r"\w+", normalize(text))


def read_meal(text: str, suggested: diary.MealKind) -> diary.MealKind | None:
    words = words_of(text)
    named = {MEAL_WORDS[word] for word in words if word in MEAL_WORDS}
    rest = {word for word in words if word not in MEAL_WORDS}
    if len(named) == 1 and rest <= FILLER:
        return named.pop()
    if not named and words and rest <= YES:
        return suggested
    return None


def is_no(text: str) -> bool:
    return words_of(text) == ["no"]


def is_yes(text: str) -> bool:
    words = set(words_of(text))
    return bool(words) and words <= YES | {"guardalo", "guardala", "guarda"}


def read_grams(text: str) -> float | None:
    match = re.fullmatch(r"(\d{1,5}(?:[.,]\d{1,2})?)\s*(?:g|gr|grs|gramos?)?", normalize(text))
    return float(match[1].replace(",", ".")) if match else None
