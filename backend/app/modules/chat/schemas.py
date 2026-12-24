from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field

from app.modules.diary.service import EntryOut
from app.modules.foods.service import LabelFood, NutritionOut

MAX_TEXT = 1000


class Role(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


class Question(StrEnum):
    AMOUNT = "amount"
    MEAL = "meal"
    # ¿Guardo lo estimado en tus alimentos?
    SAVE = "save"


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT)
    # Con el huso horario del dispositivo: define el día y la comida sugerida
    sent_at: AwareDatetime
    # El día elegido en el calendario. Sin él, es hoy
    day: date | None = None


class TranscriptOut(BaseModel):
    text: str


class StateIn(BaseModel):
    state: Literal["raw", "cooked"]


class EntryLabel(LabelFood):
    """Los datos correctos de un registro y, si cambió, cuánto comió."""

    eaten_grams: Decimal | None = Field(default=None, gt=0, le=5000)


class MessageOut(BaseModel):
    id: UUID
    role: Role
    text: str
    question: Question | None = None
    missing_amounts: int = 0
    greeting: bool = False
    # Anotó algo, aunque después se haya borrado
    saved: bool = False
    # No pudo anotar y conviene ofrecer la carga a mano
    offer_manual: bool = False
    # Falló algo de afuera: se puede volver a mandar el mismo mensaje
    can_retry: bool = False
    suggested_meal: str | None = None
    meal: str | None = None
    day: date | None = None
    entries: list[EntryOut] = []
    total: NutritionOut | None = None
