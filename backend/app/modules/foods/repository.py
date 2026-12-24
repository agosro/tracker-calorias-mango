from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.foods.models import Food, FoodChoice


class FoodRepository:
    def __init__(self, session: Session, user_id: UUID) -> None:
        self._session = session
        self._user_id = user_id

    def find_choice(self, name: str, state: str) -> Food | None:
        choice = self._find_choice(name, state)
        return choice.food if choice else None

    def find_choices(self, names: list[str]) -> dict[tuple[str, str], Food]:
        """Las elecciones guardadas para esos nombres, en una sola consulta."""
        choices = self._session.scalars(
            select(FoodChoice).where(
                FoodChoice.user_id == self._user_id, FoodChoice.name.in_(names)
            )
        )
        return {(choice.name, choice.state): choice.food for choice in choices}

    def search_choices(self, text: str, limit: int) -> list[FoodChoice]:
        return list(
            self._session.scalars(
                select(FoodChoice)
                .where(
                    FoodChoice.user_id == self._user_id,
                    FoodChoice.name.contains(text, autoescape=True),
                )
                .order_by(FoodChoice.name)
                .limit(limit)
            )
        )

    def all_choices(self) -> list[FoodChoice]:
        query = select(FoodChoice).where(FoodChoice.user_id == self._user_id)
        return list(self._session.scalars(query.order_by(FoodChoice.name)))

    def get_choice(self, choice_id: UUID) -> FoodChoice | None:
        choice = self._session.get(FoodChoice, choice_id)
        return choice if choice and choice.user_id == self._user_id else None

    def delete_choice(self, choice: FoodChoice) -> None:
        self._session.delete(choice)

    def find_search_term(self, name: str, state: str) -> str | None:
        choice = self._find_choice(name, state)
        return choice.search_term if choice else None

    def _find_choice(self, name: str, state: str) -> FoodChoice | None:
        return self._session.scalar(
            select(FoodChoice).where(
                FoodChoice.user_id == self._user_id,
                FoodChoice.name == name,
                FoodChoice.state == state,
            )
        )

    def replace_choice(self, name: str, state: str, search_term: str, food: Food) -> None:
        choice = self._find_choice(name, state)
        if choice is None:
            self.add_choice(name, state, search_term, food)
        else:
            choice.food = food

    def add_choice(self, name: str, state: str, search_term: str, food: Food) -> None:
        self._session.add(
            FoodChoice(
                user_id=self._user_id,
                name=name,
                state=state,
                search_term=search_term,
                food=food,
            )
        )
        self._session.flush()

    def remove_choices(self, food: Food) -> None:
        for choice in self._session.scalars(
            select(FoodChoice).where(
                FoodChoice.user_id == self._user_id, FoodChoice.food_id == food.id
            )
        ):
            self._session.delete(choice)
        self._session.flush()

    def remove_choices_named(self, name: str) -> None:
        for choice in self._session.scalars(
            select(FoodChoice).where(FoodChoice.user_id == self._user_id, FoodChoice.name == name)
        ):
            self._session.delete(choice)
        self._session.flush()

    def descriptions_of(self, source: str) -> list[str]:
        """Los nombres de sus alimentos de una fuente."""
        query = (
            select(Food.description)
            .join(FoodChoice, FoodChoice.food_id == Food.id)
            .where(FoodChoice.user_id == self._user_id, Food.source == source)
        )
        return list(self._session.scalars(query))

    def find_food(self, source: str, source_id: str) -> Food | None:
        return self._session.scalar(
            select(Food).where(Food.source == source, Food.source_id == source_id)
        )

    def get_food(self, food_id: UUID) -> Food | None:
        return self._session.get(Food, food_id)

    def add_food(self, food: Food) -> None:
        self._session.add(food)
        self._session.flush()

    def delete_all(self) -> None:
        query = select(FoodChoice).where(FoodChoice.user_id == self._user_id)
        for row in self._session.scalars(query):
            self._session.delete(row)
        self._session.flush()
