from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.recipes.models import Recipe


class RecipeRepository:
    def __init__(self, session: Session, user_id: UUID) -> None:
        self._session = session
        self._user_id = user_id

    def all(self) -> list[Recipe]:
        query = select(Recipe).where(Recipe.user_id == self._user_id).order_by(Recipe.name)
        return list(self._session.scalars(query))

    def get(self, recipe_id: UUID) -> Recipe | None:
        recipe = self._session.get(Recipe, recipe_id)
        return recipe if recipe and recipe.user_id == self._user_id else None

    def find(self, name: str) -> Recipe | None:
        query = select(Recipe).where(Recipe.user_id == self._user_id, Recipe.name == name)
        return self._session.scalar(query)

    def add(self, recipe: Recipe) -> None:
        self._session.add(recipe)

    def delete(self, recipe: Recipe) -> None:
        self._session.delete(recipe)

    def delete_all(self) -> None:
        query = select(Recipe).where(Recipe.user_id == self._user_id)
        for row in self._session.scalars(query):
            self._session.delete(row)
        self._session.flush()
