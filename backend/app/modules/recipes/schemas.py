from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.foods.service import DisplayName, NutritionOut

# Desde esta cantidad de proteína por porción, la receta es "alta en proteína"
HIGH_PROTEIN = 20


class Category(StrEnum):
    OTHER = ""
    DESSERT = "postres"
    BREAKFAST = "desayunos"


class RecipeIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    ingredients_text: str = Field(min_length=3, max_length=1500)
    servings: int = Field(ge=1, le=50)
    final_weight: float | None = Field(default=None, gt=0, le=50_000)
    category: Category = Category.OTHER


class Ingredient(BaseModel):
    name: DisplayName
    grams: float
    kcal: float
    protein: float
    carbs: float
    fat: float
    estimated: bool


class RecipeOut(BaseModel):
    id: UUID
    name: DisplayName
    category: Category
    servings: int
    weight: float
    final_weight: float | None
    ingredients_text: str
    ingredients: list[Ingredient]
    total: NutritionOut
    per_serving: NutritionOut
    per_100g: NutritionOut
    high_protein: bool
