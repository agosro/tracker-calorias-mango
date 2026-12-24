from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.text import normalize
from app.modules.foods import service as foods
from app.modules.recipes.models import Recipe
from app.modules.recipes.repository import RecipeRepository
from app.modules.recipes.schemas import HIGH_PROTEIN, Category, RecipeIn, RecipeOut

__all__ = ["Category", "RecipeIn", "RecipeOut", "RecipeService"]

NOT_FOUND = "No encontré esa receta."


class RecipeService:
    def __init__(self, session: Session, food_service: foods.FoodService, user_id: UUID) -> None:
        self._session = session
        self._foods = food_service
        self._repository = RecipeRepository(session, user_id)
        self._user_id = user_id

    def all(self) -> list[RecipeOut]:
        return [to_out(recipe) for recipe in self._repository.all()]

    def save(
        self, new: RecipeIn, ingredients: list[tuple[str, foods.Food, Decimal]], recipe_id=None
    ) -> RecipeOut:
        """Crea o reemplaza una receta con sus ingredientes ya encontrados."""
        recipe = self._existing(recipe_id) if recipe_id else None
        same_name = self._repository.find(new.name.strip())
        if same_name and same_name is not recipe:
            raise AppError("duplicated", "Ya tenés una receta con ese nombre.", 409)
        items = [ingredient(name, food, grams) for name, food, grams in ingredients]
        total = foods.total([foods.calculate(food, grams) for _, food, grams in ingredients])
        added = sum(grams for _, _, grams in ingredients)
        weight = Decimal(str(new.final_weight)) if new.final_weight else added
        is_new = recipe is None
        if is_new:
            recipe = Recipe(id=uuid4(), user_id=self._user_id)
        food = self._foods.publish_recipe(
            recipe.food_id, str(recipe.id), new.name.strip(), total, weight, new.servings
        )
        recipe.name = new.name.strip()
        recipe.category = new.category
        recipe.servings = new.servings
        recipe.weight = weight
        recipe.weighed = bool(new.final_weight)
        recipe.ingredients_text = new.ingredients_text
        recipe.ingredients = items
        recipe.food_id = food.id
        # Recién ahora está completa: antes, cualquier consulta la guardaría a medias
        if is_new:
            self._repository.add(recipe)
        self._session.commit()
        return to_out(recipe)

    def use_food(self, previous: UUID, previous_name: str, food: foods.Food) -> None:
        """Las recetas que usan un alimento pasan a sus valores nuevos, con los mismos gramos.

        Lo ya anotado de esas recetas no cambia. No confirma: quien llama guarda todo junto.
        """
        for recipe in self._repository.all():
            items = [
                ingredient(item["name"], food, Decimal(str(item["grams"])))
                if is_made_with(item, previous, previous_name)
                else item
                for item in recipe.ingredients
            ]
            if items == recipe.ingredients:
                continue
            recipe.ingredients = items
            total = foods.total([foods.Nutrition(**exact(item)) for item in items])
            self._foods.publish_recipe(
                recipe.food_id,
                str(recipe.id),
                recipe.name,
                total,
                recipe.weight,
                recipe.servings,
            )

    def delete(self, recipe_id: UUID) -> None:
        """Las comidas ya anotadas no cambian (INV-6)."""
        recipe = self._existing(recipe_id)
        self._foods.unpublish(recipe.food_id, normalize(recipe.name))
        self._repository.delete(recipe)
        self._session.commit()

    def _existing(self, recipe_id: UUID) -> Recipe:
        recipe = self._repository.get(recipe_id)
        if recipe is None:
            raise AppError("not_found", NOT_FOUND, 404)
        return recipe


def ingredient(name: str, food: foods.Food, grams: Decimal) -> dict:
    """Copia de los valores de un ingrediente, como se guardan."""
    values = foods.calculate(food, grams)
    return {
        "name": name,
        "food_id": str(food.id),
        "grams": float(grams),
        **{key: float(value) for key, value in values},
        "estimated": food.source == foods.ESTIMATE,
    }


def is_made_with(item: dict, food_id: UUID, name: str) -> bool:
    # Las recetas viejas no guardaban el alimento: se reconocen por el nombre
    if "food_id" in item:
        return item["food_id"] == str(food_id)
    return foods.key_words(item["name"]) == foods.key_words(name)


def to_out(recipe: Recipe) -> RecipeOut:
    total = foods.total([foods.Nutrition(**exact(item)) for item in recipe.ingredients])

    def scaled(factor: Decimal) -> dict:
        return {key: value * factor for key, value in total}

    per_serving = scaled(Decimal(1) / recipe.servings)
    return RecipeOut(
        id=recipe.id,
        name=recipe.name,
        category=recipe.category,
        servings=recipe.servings,
        weight=recipe.weight,
        final_weight=recipe.weight if recipe.weighed else None,
        ingredients_text=recipe.ingredients_text,
        ingredients=recipe.ingredients,
        total=total.model_dump(),
        per_serving=per_serving,
        per_100g=scaled(Decimal(100) / recipe.weight),
        high_protein=per_serving["protein"] >= HIGH_PROTEIN,
    )


def exact(item: dict) -> dict:
    return {key: Decimal(str(item[key])) for key in foods.NUTRIENTS}


def delete_user_data(session: Session, user_id: UUID) -> None:
    """No confirma: quien llama guarda todo junto."""
    RecipeRepository(session, user_id).delete_all()
