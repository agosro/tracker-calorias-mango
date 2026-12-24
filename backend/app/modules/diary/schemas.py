from datetime import date
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.modules.foods.service import DisplayName, FoodState, NutritionOut
from app.modules.profile.service import Goals

MAX_GRAMS = 5000


class MealKind(StrEnum):
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    MERIENDA = "merienda"
    DINNER = "dinner"
    SNACK = "snack"


class NewEntry(BaseModel):
    food_id: UUID
    name: str
    grams: Decimal
    amount_text: str | None
    state: str
    kcal: Decimal
    protein: Decimal
    carbs: Decimal
    fat: Decimal
    estimated: bool = False


class EntryOut(NutritionOut):
    id: UUID
    name: DisplayName
    grams: float
    amount_text: str | None
    state: str
    estimated: bool


class MealOut(BaseModel):
    kind: MealKind
    total: NutritionOut
    entries: list[EntryOut]


class DayOut(BaseModel):
    day: date
    total: NutritionOut
    meals: list[MealOut]
    goals: Goals
    # Objetivo menos consumido; negativo si se pasó
    remaining: NutritionOut


class EntryChange(BaseModel):
    grams: Decimal | None = Field(default=None, gt=0, le=MAX_GRAMS)
    meal: MealKind | None = None


class ManualEntry(BaseModel):
    """Carga a mano: el alimento elegido en la búsqueda y cuánto."""

    day: date
    meal: MealKind
    # Una de las dos: los gramos, o cuántas unidades
    grams: Decimal | None = Field(default=None, gt=0, le=MAX_GRAMS)
    units: Decimal | None = Field(default=None, gt=0, le=100)
    name: str = Field(min_length=1, max_length=200)
    state: FoodState
    source: str
    source_id: str
    # Con qué se buscó, para volver a pedir sus valores a la fuente
    query: str = Field(min_length=2, max_length=100)

    @model_validator(mode="after")
    def one_amount(self):
        if (self.grams is None) == (self.units is None):
            raise ValueError("Van los gramos o las unidades")
        return self


class MonthDay(BaseModel):
    day: date
    # Tiene desayuno, almuerzo, merienda y cena; el snack no cuenta
    complete: bool


class MonthOut(BaseModel):
    """Los días con registros de un mes."""

    days: list[MonthDay]
    complete_days: int
