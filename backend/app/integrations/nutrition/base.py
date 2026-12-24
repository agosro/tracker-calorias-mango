from abc import ABC, abstractmethod
from decimal import Decimal

from pydantic import BaseModel


class NutritionError(Exception):
    """La fuente de datos nutricionales no respondió."""


class Portion(BaseModel):
    """Peso promedio de una unidad o medida casera."""

    label: str
    grams: Decimal


class FoodData(BaseModel):
    """Un alimento con sus valores cada 100 g."""

    source: str
    source_id: str
    description: str
    kcal: Decimal
    protein: Decimal
    carbs: Decimal
    fat: Decimal
    portions: list[Portion]


class NutritionProvider(ABC):
    @abstractmethod
    def search(self, query: str) -> list[FoodData]:
        """Busca alimentos por texto. Lanza NutritionError si la fuente falla."""
