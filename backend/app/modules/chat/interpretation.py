"""Lo que se le pide a la IA y el formato en que tiene que responder."""

import json
import re
from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field

from app.core.text import normalize
from app.integrations.llm.base import LLMProvider
from app.integrations.nutrition.base import FoodData
from app.modules.chat.prompts import ESTIMATE, INTERPRET, PENDING, PICK
from app.modules.diary import service as diary


class SpokenState(StrEnum):
    RAW = "raw"
    COOKED = "cooked"
    UNSPECIFIED = "unspecified"
    NOT_APPLICABLE = "not_applicable"


class Unit(StrEnum):
    GRAM = "g"
    KILOGRAM = "kg"
    MILLILITER = "ml"
    LITER = "l"
    MEASURE = "measure"
    # Una parte de una receta suya: 0.25 es un cuarto
    WHOLE = "whole"


class SpokenFood(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    brand: str | None = Field(default=None, max_length=60)
    search_term: str = Field(min_length=1, max_length=120)
    cooking_method: str | None = None
    state: SpokenState
    state_quote: str | None = None
    quantity: float | None = Field(default=None, ge=0, le=100_000)
    unit: Unit | None = None
    measure: str | None = None
    amount_text: str | None = Field(default=None, max_length=60)
    # Es una bebida: se le pregunta cuánto tomó, no cuánto comió
    drink: bool = False


class Correction(BaseModel):
    """Un arreglo a lo último anotado."""

    # El número en "last"; None si habla de todo o no se sabe cuál
    item: int | None = None
    grams: float | None = Field(default=None, gt=0, le=10_000)
    # Sobre lo anotado: 0.5 es la mitad y 2 el doble. La cuenta la hace el código
    times: float | None = Field(default=None, gt=0, le=20)
    meal: diary.MealKind | None = None


class SpokenMeal(BaseModel):
    """Lo que la IA entendió de un mensaje."""

    foods: list[SpokenFood] = Field(max_length=20)
    meal: diary.MealKind | None = None
    another_day: bool = False
    days_ago: int | None = Field(default=None, ge=0, le=3660)
    several_meals: bool = False
    asks_remaining: bool = False
    correction: Correction | None = None


class FoodRequest(BaseModel):
    """Un alimento dicho por la persona y los resultados entre los que se puede elegir."""

    name: str
    state: str
    measure: str | None
    options: list[FoodData]
    # Ingrediente de receta: se pesa como se compra, antes de prepararlo
    ingredient: bool = False


class FoodPick(BaseModel):
    request: int
    option: int | None = None
    portion: int | None = None


class FoodPicks(BaseModel):
    picks: list[FoodPick]


WEEKDAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


class EstimateRequest(BaseModel):
    """Un alimento que no está en las bases."""

    name: str
    state: str
    measure: str | None


class Estimate(BaseModel):
    """Valores aproximados cada 100 g."""

    request: int
    recognized: bool
    kcal: float = Field(default=0, ge=0, le=900)
    protein: float = Field(default=0, ge=0, le=100)
    carbs: float = Field(default=0, ge=0, le=100)
    fat: float = Field(default=0, ge=0, le=100)
    grams_per_unit: float | None = Field(default=None, gt=0, le=5000)


class Estimates(BaseModel):
    estimates: list[Estimate]


def estimate_foods(llm: LLMProvider, requests: list[EstimateRequest]) -> dict[int, Estimate]:
    """Las estimaciones de los alimentos que la IA reconoce, por su posición."""
    content = [{"request": n, **r.model_dump()} for n, r in enumerate(requests)]
    answer = llm.generate(ESTIMATE, json.dumps(content, ensure_ascii=False), Estimates)
    return {e.request: e for e in answer.estimates if e.recognized}


# "paquete de salmas 40 g" no está en ninguna base: se busca y se guarda como "salmas"
CONTAINER = re.compile(r"^(un |una |1 )?(paquete|paquetito|sobre|pote|lata|bolsa)s? de ")
WEIGHT = re.compile(r"( de)? \d+([.,]\d+)? ?(g|gr|grs|gramos|kg|ml|l)$")


def keep_only_the_food(food: SpokenFood) -> None:
    """El envase y el peso son parte de la cantidad, no del nombre."""
    food.name = WEIGHT.sub("", CONTAINER.sub("", food.name)).strip() or food.name


def only_recipes_have_parts(food: SpokenFood, recipes: list[str]) -> None:
    """La IA a veces marca "una banana" como banana entera: eso es una unidad, no una receta."""
    if food.unit == Unit.WHOLE and normalize(food.name) not in {normalize(r) for r in recipes}:
        food.unit = Unit.MEASURE


def interpret(
    llm: LLMProvider,
    text: str,
    pending: SpokenMeal | None,
    today: date,
    recipes: list[str] | None = None,
    last: list[dict] | None = None,
    own: list[str] | None = None,
) -> SpokenMeal:
    content = {"message": text, "today": f"{WEEKDAYS[today.weekday()]} {today.isoformat()}"}
    instructions = INTERPRET
    if recipes:
        content["recipes"] = recipes
    if own:
        content["foods"] = own
    if last:
        content["last"] = last
    if pending:
        content["pending"] = pending.model_dump(mode="json")
        instructions += PENDING
    meal = llm.generate(instructions, json.dumps(content, ensure_ascii=False), SpokenMeal)
    quotes = [food.state_quote for food in pending.foods] if pending else []
    said = normalize(" ".join([text, *filter(None, quotes)]))
    for food in meal.foods:
        discard_assumed_state(food, said)
        keep_only_the_food(food)
        keep_brand_in_name(food)
        only_recipes_have_parts(food, recipes or [])
    return meal


def keep_brand_in_name(food: SpokenFood) -> None:
    """Con la marca en el nombre se busca bien y no se confunde con el genérico."""
    if food.brand and normalize(food.brand) not in normalize(food.name):
        food.name = f"{food.name} {food.brand.lower()}"


def discard_assumed_state(food: SpokenFood, said: str) -> None:
    """La IA a veces supone una cocción. Solo vale si cita palabras que la persona escribió."""
    if food.state not in (SpokenState.RAW, SpokenState.COOKED):
        return
    quote = normalize(food.state_quote or "")
    if not quote or quote not in said:
        food.state = SpokenState.UNSPECIFIED
        food.state_quote = None
        food.cooking_method = None


def pick_foods(llm: LLMProvider, requests: list[FoodRequest]) -> dict[int, FoodPick]:
    """Lo elegido para cada pedido, por su posición."""
    content = [
        {
            "request": number,
            "name": request.name,
            "state": request.state,
            "measure": request.measure,
            "ingredient": request.ingredient,
            "options": [
                {
                    "option": index,
                    "description": option.description,
                    "kcal": round(float(option.kcal)),
                    "portions": [f"{i}: {p.label}" for i, p in enumerate(option.portions)],
                }
                for index, option in enumerate(request.options)
            ],
        }
        for number, request in enumerate(requests)
    ]
    answer = llm.generate(PICK, json.dumps(content, ensure_ascii=False), FoodPicks)
    return {pick.request: pick for pick in answer.picks}
