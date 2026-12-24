from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.security import get_current_user_id
from app.integrations.nutrition import get_brands, get_nutrition
from app.integrations.nutrition.base import NutritionProvider
from app.modules.foods.service import FoodService
from app.modules.recipes.schemas import RecipeOut
from app.modules.recipes.service import RecipeService

router = APIRouter(prefix="/recipes", tags=["recipes"])


def get_recipe_service(
    session: Annotated[Session, Depends(get_session)],
    nutrition: Annotated[NutritionProvider, Depends(get_nutrition)],
    brands: Annotated[NutritionProvider, Depends(get_brands)],
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> RecipeService:
    return RecipeService(session, FoodService(session, nutrition, brands, user_id), user_id)


Service = Annotated[RecipeService, Depends(get_recipe_service)]


@router.get("")
def list_recipes(service: Service) -> list[RecipeOut]:
    return service.all()


@router.delete("/{recipe_id}", status_code=204)
def delete_recipe(recipe_id: UUID, service: Service) -> None:
    service.delete(recipe_id)
