from decimal import Decimal
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


def capitalized(text: str) -> str:
    return text[:1].upper() + text[1:]


# Los nombres se muestran con mayúscula, los haya escrito quien los haya escrito
DisplayName = Annotated[str, AfterValidator(capitalized)]


class FoodState(StrEnum):
    RAW = "raw"
    COOKED = "cooked"
    # Pan, queso, leche: no tiene sentido preguntar si están crudos
    NOT_APPLICABLE = "not_applicable"


class Nutrition(BaseModel):
    kcal: Decimal = Decimal(0)
    protein: Decimal = Decimal(0)
    carbs: Decimal = Decimal(0)
    fat: Decimal = Decimal(0)


class NutritionOut(BaseModel):
    """Los valores como salen por la API."""

    model_config = ConfigDict(from_attributes=True)

    kcal: float
    protein: float
    carbs: float
    fat: float


class ItemUnit(BaseModel):
    """Cuánto pesa una unidad de un alimento, para contarlo en vez de pesarlo."""

    name: str
    grams: float


class FoodMatch(BaseModel):
    """Un resultado de la búsqueda a mano."""

    source: str
    source_id: str
    name: DisplayName
    state: FoodState
    # Cada 100 g
    kcal: float
    # Ya usado antes, con el nombre que ella le puso
    saved: bool
    # Con qué se encontró: se manda al anotarlo, para volver a pedirlo a la fuente
    query: str
    # None si solo se puede cargar en gramos
    unit: ItemUnit | None = None


class MyFood(BaseModel):
    """Uno de sus alimentos, con los valores cada 100 g."""

    id: UUID
    name: DisplayName
    source: str
    state: FoodState
    kcal: float
    protein: float
    carbs: float
    fat: float
    grams_per_unit: float | None
    favorite: bool
    # La tabla como se muestra al editarlo: para los gramos que ella puso, o cada 100 g
    label: "LabelValues"


class FavoriteIn(BaseModel):
    favorite: bool


class LabelValues(BaseModel):
    per_grams: float
    kcal: float
    protein: float
    carbs: float
    fat: float


class LabelFood(BaseModel):
    """Los datos de un envase, tal como figuran."""

    name: DisplayName = Field(min_length=2, max_length=80)
    # Para cuántos gramos son los valores: 100, o lo que pese la porción del envase
    per_grams: float = Field(gt=0, le=5000)
    kcal: float = Field(ge=0, le=45_000)
    protein: float = Field(ge=0, le=5000)
    carbs: float = Field(ge=0, le=5000)
    fat: float = Field(ge=0, le=5000)
    grams_per_unit: float | None = Field(default=None, gt=0, le=5000)

    @model_validator(mode="after")
    def fits_in_its_weight(self):
        # Ni los macros pesan más que la porción, ni hay más energía que en grasa pura
        if self.protein + self.carbs + self.fat > self.per_grams:
            raise ValueError(
                "Proteínas, carbohidratos y grasas pesan más que la cantidad de la tabla"
            )
        if self.kcal > self.per_grams * 9:
            raise ValueError("Son demasiadas calorías para la cantidad de la tabla")
        return self


MyFood.model_rebuild()
