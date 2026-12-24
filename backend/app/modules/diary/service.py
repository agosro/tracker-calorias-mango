from calendar import monthrange
from datetime import date, time
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.diary.models import DiaryEntry
from app.modules.diary.repository import DiaryRepository
from app.modules.diary.schemas import (
    DayOut,
    EntryChange,
    EntryOut,
    ManualEntry,
    MealKind,
    MealOut,
    MonthDay,
    MonthOut,
    NewEntry,
)
from app.modules.foods import service as foods
from app.modules.profile.service import ProfileService
from app.modules.recipes.service import RecipeService

__all__ = ["DiaryService", "EntryOut", "MealKind", "EntryChange", "NewEntry", "suggest_meal"]


# Con estas cuatro un día está completo (E01-REQ-25)
FULL_DAY = {MealKind.BREAKFAST, MealKind.LUNCH, MealKind.MERIENDA, MealKind.DINNER}


PLURALS = {"unidad": "unidades", "porción": "porciones"}


def in_grams(units: Decimal, unit: foods.ItemUnit | None) -> tuple[Decimal, str]:
    """Los gramos de varias unidades, y cómo se muestra la cantidad."""
    if unit is None:
        raise AppError("no_unit", "Ese alimento se carga en gramos.", 422)
    name = unit.name if units <= 1 else PLURALS.get(unit.name, f"{unit.name}s")
    return units * Decimal(str(unit.grams)), f"{units.normalize():f} {name}".replace(".", ",")


class DiaryService:
    def __init__(self, session: Session, food_service: foods.FoodService, user_id: UUID) -> None:
        self._session = session
        self._foods = food_service
        self._repository = DiaryRepository(session, user_id)
        self._profile = ProfileService(session, user_id)
        self._recipes = RecipeService(session, food_service, user_id)

    def add(self, day: date, kind: MealKind, items: list[NewEntry]) -> list[DiaryEntry]:
        """No confirma: quien llama guarda todo junto."""
        meal = self._repository.get_or_add_meal(day, kind)
        entries = [DiaryEntry(**item.model_dump(), meal=meal) for item in items]
        self._repository.add_entries(entries)
        return entries

    def find(self, ids: list[UUID]) -> dict[UUID, DiaryEntry]:
        return {entry.id: entry for entry in self._repository.find_entries(ids)}

    def replace(self, entry: DiaryEntry, item: NewEntry) -> None:
        """Cambia el alimento y los valores de un registro."""
        for key, value in item.model_dump().items():
            setattr(entry, key, value)
        entry.corrected = True

    def edit_food(self, day: date, choice_id: UUID, label: foods.LabelFood) -> foods.MyFood:
        """Cambia un alimento suyo, las recetas que lo usan y lo anotado con él ese día."""
        food = self._foods.chosen(choice_id)
        previous, previous_name = food.id, food.description
        changed = self._foods.edit(choice_id, label)
        food = self._foods.chosen(choice_id)
        self.food_changed(day, previous, previous_name, food, changed.name)
        self._session.commit()
        return changed

    def food_changed(
        self, day: date, previous: UUID, previous_name: str, food: foods.Food, name: str
    ) -> None:
        """Lleva los valores nuevos a las recetas y a lo de ese día. Los gramos no cambian.

        Los otros días y las recetas ya anotadas quedan. No confirma: quien llama guarda.
        """
        self._recipes.use_food(previous, previous_name, food)
        for entry in self._repository.entries_of(day):
            if entry.food_id == previous:
                values = foods.calculate(food, entry.grams).model_dump()
                for key, value in values.items():
                    setattr(entry, key, value)
                entry.food_id = food.id
                entry.name = name
                entry.estimated = food.source == foods.ESTIMATE

    def day(self, day: date) -> DayOut:
        entries = self._repository.entries_of(day)
        meals = []
        for kind in MealKind:
            own = [entry for entry in entries if entry.meal.kind == kind]
            meals.append(
                MealOut(
                    kind=kind,
                    total=foods.total(own).model_dump(),
                    entries=[EntryOut.model_validate(entry, from_attributes=True) for entry in own],
                )
            )
        total = foods.total(entries)
        goals = self._profile.goals()
        remaining = {key: getattr(goals, key) - value for key, value in total}
        return DayOut(
            day=day, total=total.model_dump(), meals=meals, goals=goals, remaining=remaining
        )

    def month(self, year: int, month: int) -> MonthOut:
        first = date(year, month, 1)
        last = date(year, month, monthrange(year, month)[1])
        kinds: dict[date, set[str]] = {}
        for day, kind in self._repository.meals_between(first, last):
            kinds.setdefault(day, set()).add(kind)
        days = [MonthDay(day=day, complete=kinds[day] >= FULL_DAY) for day in sorted(kinds)]
        return MonthOut(days=days, complete_days=sum(d.complete for d in days))

    def add_by_hand(self, new: ManualEntry) -> DayOut:
        food = self._foods.obtain(new.source, new.source_id, new.query)
        grams, amount_text = new.grams, None
        if new.units is not None:
            grams, amount_text = in_grams(new.units, foods.item_unit(food))
        item = NewEntry(
            food_id=food.id,
            name=new.name,
            grams=grams,
            amount_text=amount_text,
            state=new.state,
            estimated=food.source == foods.ESTIMATE,
            **foods.calculate(food, grams).model_dump(),
        )
        self.add(new.day, new.meal, [item])
        self._session.commit()
        return self.day(new.day)

    def correct(self, entry_id: UUID, change: EntryChange) -> DayOut:
        entry = self._get(entry_id)
        day = entry.meal.day
        if change.grams is not None and change.grams != entry.grams:
            values = foods.rescale(entry, entry.grams, change.grams)
            for key, value in values.model_dump().items():
                setattr(entry, key, value)
            entry.grams = change.grams
            entry.amount_text = None
            entry.corrected = True
        if change.meal is not None and change.meal != entry.meal.kind:
            entry.meal = self._repository.get_or_add_meal(day, change.meal)
            entry.corrected = True
        self._session.commit()
        return self.day(day)

    def delete(self, entry_id: UUID) -> DayOut:
        entry = self._get(entry_id)
        day = entry.meal.day
        self._repository.delete(entry)
        self._session.commit()
        return self.day(day)

    def _get(self, entry_id: UUID) -> DiaryEntry:
        entry = self.find([entry_id]).get(entry_id)
        if entry is None:
            raise AppError("not_found", "No encontré ese registro.", 404)
        return entry


def suggest_meal(at: time) -> MealKind:
    if at.hour < 11:
        return MealKind.BREAKFAST
    if at.hour < 16:
        return MealKind.LUNCH
    if at.hour < 20:
        return MealKind.MERIENDA
    return MealKind.DINNER


def delete_user_data(session: Session, user_id: UUID) -> None:
    """No confirma: quien llama guarda todo junto."""
    DiaryRepository(session, user_id).delete_all()
