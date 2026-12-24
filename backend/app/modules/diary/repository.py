from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager, joinedload

from app.modules.diary.models import DiaryEntry, Meal


class DiaryRepository:
    def __init__(self, session: Session, user_id: UUID) -> None:
        self._session = session
        self._user_id = user_id

    def get_or_add_meal(self, day: date, kind: str) -> Meal:
        meal = self._session.scalar(
            select(Meal).where(Meal.user_id == self._user_id, Meal.day == day, Meal.kind == kind)
        )
        if meal is None:
            meal = Meal(user_id=self._user_id, day=day, kind=kind)
            self._session.add(meal)
            self._session.flush()
        return meal

    def add_entries(self, entries: list[DiaryEntry]) -> None:
        for entry in entries:
            entry.user_id = self._user_id
        self._session.add_all(entries)
        self._session.flush()

    def entries_of(self, day: date) -> list[DiaryEntry]:
        return list(
            self._session.scalars(
                select(DiaryEntry)
                .join(DiaryEntry.meal)
                .options(contains_eager(DiaryEntry.meal))
                .where(DiaryEntry.user_id == self._user_id, Meal.day == day)
                .order_by(DiaryEntry.created_at, DiaryEntry.id)
            )
        )

    def meals_between(self, first: date, last: date) -> list[tuple[date, str]]:
        """Qué comidas tienen registros en cada día."""
        query = (
            select(Meal.day, Meal.kind)
            .join(DiaryEntry, DiaryEntry.meal_id == Meal.id)
            .where(DiaryEntry.user_id == self._user_id, Meal.day.between(first, last))
            .distinct()
        )
        return [(day, kind) for day, kind in self._session.execute(query)]

    def delete(self, entry: DiaryEntry) -> None:
        self._session.delete(entry)
        self._session.flush()

    def find_entries(self, ids: list[UUID]) -> list[DiaryEntry]:
        return list(
            self._session.scalars(
                select(DiaryEntry)
                .options(joinedload(DiaryEntry.meal))
                .where(DiaryEntry.user_id == self._user_id, DiaryEntry.id.in_(ids))
            )
        )

    def delete_all(self) -> None:
        # Primero los registros: apuntan a sus comidas
        for model in (DiaryEntry, Meal):
            query = select(model).where(model.user_id == self._user_id)
            for row in self._session.scalars(query):
                self._session.delete(row)
            self._session.flush()
