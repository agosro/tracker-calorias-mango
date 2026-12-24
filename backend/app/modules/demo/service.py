"""La demo: invitados con datos de ejemplo, borrado y tope de pedidos a la IA."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.integrations.nutrition.base import NutritionProvider
from app.modules.chat import service as chat
from app.modules.demo import samples
from app.modules.demo.repository import DemoRepository
from app.modules.diary import service as diary
from app.modules.foods import service as foods
from app.modules.profile import service as profile
from app.modules.recipes import service as recipes

# Cuánto duran los datos de un invitado
LIFETIME = timedelta(hours=24)

EXPIRED = "Tu demo venció. Recargá la página para empezar otra."
NO_MORE = "Llegaste al límite de pedidos a la IA de esta demo. Podés seguir cargando a mano."
ALL_USED = "La demo ya usó toda la IA de hoy. Volvé mañana o seguí cargando a mano."


class DemoService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._repository = DemoRepository(session)

    def start(
        self, user_id: UUID, day: date, nutrition: NutritionProvider, brands: NutritionProvider
    ) -> None:
        """Borra lo vencido y, si es un invitado nuevo, le carga los ejemplos."""
        self.clean()
        if self._repository.get(user_id) or not self._repository.add(user_id):
            return
        food_service = foods.FoodService(self._session, nutrition, brands, user_id)
        self._load_samples(user_id, day, food_service)

    def clean(self) -> None:
        for visit in self._repository.older_than(datetime.now(UTC) - LIFETIME):
            for module in (chat, diary, recipes, foods, profile):
                module.delete_user_data(self._session, visit.user_id)
            self._repository.delete(visit)
        self._session.commit()

    def check(self, user_id: UUID) -> None:
        """Sin visita registrada no se guarda nada: después no se podría borrar."""
        if self._repository.get(user_id) is None:
            raise AppError("demo_expired", EXPIRED, 403)

    def use_ai(self, user_id: UUID, per_visitor: int, per_day: int) -> None:
        visit = self._repository.get(user_id)
        if visit is None:
            raise AppError("demo_expired", EXPIRED, 403)
        if visit.ai_uses >= per_visitor:
            raise AppError("demo_limit", NO_MORE, 429)
        if self._repository.uses_since(datetime.now(UTC) - LIFETIME) >= per_day:
            raise AppError("demo_limit", ALL_USED, 429)
        visit.ai_uses += 1
        self._session.commit()

    def _load_samples(self, user_id: UUID, day: date, food_service: foods.FoodService) -> None:
        saved = {}
        for name, kcal, protein, carbs, fat, unit in samples.FOODS:
            label = foods.LabelFood(
                name=name,
                per_grams=100,
                grams_per_unit=unit,
                kcal=kcal,
                protein=protein,
                carbs=carbs,
                fat=fat,
            )
            saved[name] = food_service.use_label(name, label)

        diary_service = diary.DiaryService(self._session, food_service, user_id)
        for kind, name, grams, amount_text in samples.TODAY:
            food = saved[name]
            item = diary.NewEntry(
                food_id=food.id,
                name=name,
                grams=Decimal(grams),
                amount_text=amount_text,
                state=foods.FoodState.NOT_APPLICABLE,
                **foods.calculate(food, Decimal(grams)).model_dump(),
            )
            diary_service.add(day, diary.MealKind(kind), [item])

        recipe_service = recipes.RecipeService(self._session, food_service, user_id)
        for name, category, servings, parts in samples.RECIPES:
            new = recipes.RecipeIn(
                name=name,
                category=category,
                servings=servings,
                ingredients_text=", ".join(f"{grams} g de {food}" for food, grams in parts),
            )
            recipe_service.save(new, [(food, saved[food], Decimal(g)) for food, g in parts])
