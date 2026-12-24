from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.security import get_current_user_id
from app.integrations.llm import get_llm
from app.integrations.llm.base import LLMProvider
from app.integrations.nutrition import get_brands, get_nutrition
from app.integrations.nutrition.base import NutritionProvider
from app.modules.foods.schemas import FavoriteIn, FoodMatch, LabelFood, MyFood
from app.modules.foods.service import FoodService

router = APIRouter(prefix="/foods", tags=["foods"])


def get_food_service(
    session: Annotated[Session, Depends(get_session)],
    nutrition: Annotated[NutritionProvider, Depends(get_nutrition)],
    brands: Annotated[NutritionProvider, Depends(get_brands)],
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> FoodService:
    return FoodService(session, nutrition, brands, user_id)


Service = Annotated[FoodService, Depends(get_food_service)]


@router.get("")
def list_mine(service: Service) -> list[MyFood]:
    return service.mine()


@router.get("/brands")
def search_brand_labels(
    q: Annotated[str, Query(min_length=2, max_length=100)], service: Service
) -> list[LabelFood]:
    return service.brand_labels(q)


@router.put("/{choice_id}/favorite")
def set_favorite(choice_id: UUID, body: FavoriteIn, service: Service) -> MyFood:
    return service.set_favorite(choice_id, body.favorite)


@router.delete("/{choice_id}", status_code=204)
def remove_food(choice_id: UUID, service: Service) -> None:
    service.remove(choice_id)


@router.post("")
def add_from_label(body: LabelFood, service: Service) -> FoodMatch:
    return service.add_from_label(body)


@router.get("/search")
def search(
    q: Annotated[str, Query(min_length=2, max_length=100)],
    service: Service,
    llm: Annotated[LLMProvider, Depends(get_llm)],
) -> list[FoodMatch]:
    return service.lookup(q, llm)
