"""Corre las 20 frases con la IA y USDA reales, sobre una base temporal en memoria (OKR-1).

Uso, desde backend/: .venv\\Scripts\\python.exe -m evals.run [números de frase]

Entero tarda unos 3 minutos: el plan gratis de Gemini permite 15 pedidos por minuto.
"""

import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from threading import Lock
from uuid import uuid4

from pydantic import BaseModel
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.integrations.llm import get_llm
from app.integrations.llm.base import LLMProvider
from app.integrations.nutrition import get_brands, get_nutrition
from app.modules.chat.schemas import MessageOut
from app.modules.chat.service import ChatService
from app.modules.diary.service import DiaryService
from app.modules.foods.service import FoodService

MINIMUM = 16
PARALLEL = 4
SECONDS_PER_CALL = 4.3
SENT_AT = datetime.fromisoformat("2026-12-24T13:00:00-03:00")


class PacedLLM(LLMProvider):
    """Espacia los pedidos, para medir las respuestas y no el límite del plan gratis."""

    def __init__(self, llm: LLMProvider) -> None:
        self._llm = llm
        self._lock = Lock()
        self._next = 0.0

    def _call(
        self, instructions: str, content: str, schema: type[BaseModel], is_retry: bool
    ) -> str:
        with self._lock:
            now = time.monotonic()
            turn = max(self._next, now)
            self._next = turn + SECONDS_PER_CALL
        time.sleep(turn - now)
        return self._llm._call(instructions, content, schema, is_retry)


def ask(phrase: dict, llm: LLMProvider) -> tuple[MessageOut, list[str]]:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    user_id = uuid4()
    with Session(engine, expire_on_commit=False) as session:
        foods = FoodService(session, get_nutrition(), get_brands(), user_id)
        chat = ChatService(session, llm, foods, DiaryService(session, foods, user_id), user_id)
        reply = chat.send(phrase["text"], SENT_AT)[1]
        # Sin comida del día, primero tiene que preguntarla
        if phrase.get("ask") is None and phrase["meal"] is None:
            if reply.question != "meal" or reply.entries:
                return reply, ["no preguntó la comida"]
            reply = chat.send("sí", SENT_AT)[1]
    return reply, problems_in(phrase, reply)


def problems_in(phrase: dict, reply: MessageOut) -> list[str]:
    if phrase.get("ask"):
        names = [food[0] for food in phrase["foods"]]
        asked = reply.question == phrase["ask"] and all(n in reply.text for n in names)
        return [] if asked and not reply.entries else ["no preguntó la cantidad"]
    problems = []
    if phrase["meal"] and reply.meal != phrase["meal"]:
        problems.append(f"comida: {reply.meal}")
    if len(reply.entries) != len(phrase["foods"]):
        return [*problems, f"alimentos: {len(reply.entries)}"]
    for (name, grams, state, low, high), entry in zip(phrase["foods"], reply.entries, strict=True):
        least, most = grams if isinstance(grams, list) else (grams, grams)
        if not re.search(name, entry.name, re.IGNORECASE):
            problems.append(f"nombre: {entry.name}")
        if not least <= entry.grams <= most:
            problems.append(f"{entry.name}: {entry.grams} g")
        if state and entry.state != state:
            problems.append(f"{entry.name}: {entry.state}")
        if not low <= entry.kcal <= high:
            problems.append(f"{entry.name}: {entry.kcal:.0f} kcal")
    return problems


def main() -> None:
    phrases = json.loads(Path(__file__).with_name("phrases.json").read_text(encoding="utf-8"))
    chosen = [int(number) for number in sys.argv[1:]]
    phrases = [phrases[number - 1] for number in chosen] or phrases
    llm = PacedLLM(get_llm())
    with ThreadPoolExecutor(PARALLEL) as pool:
        results = list(pool.map(lambda phrase: ask(phrase, llm), phrases))
    correct = sum(not problems for _, problems in results)
    for phrase, (reply, problems) in zip(phrases, results, strict=True):
        print("OK  " if not problems else "MAL ", phrase["text"])
        for entry in reply.entries:
            print(f"       {entry.name}, {entry.grams:.0f} g, {entry.state}, {entry.kcal:.0f} kcal")
        if problems:
            print(f"       → {'; '.join(problems)}. Respuesta: {reply.text}")
    print(f"\n{correct} de {len(phrases)} correctas. Mínimo con las 20: {MINIMUM}")
    sys.exit(not chosen and correct < MINIMUM)


if __name__ == "__main__":
    main()
