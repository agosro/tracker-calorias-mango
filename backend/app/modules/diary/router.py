from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.security import get_current_user_id
from app.integrations.nutrition import get_brands, get_nutrition
from app.integrations.nutrition.base import NutritionProvider
from app.modules.diary.schemas import DayOut, EntryChange, ManualEntry, MonthOut
from app.modules.diary.service import DiaryService
from app.modules.foods.service import FoodService, LabelFood, MyFood

router = APIRouter(prefix="/diary", tags=["diary"])


def get_diary_service(
    session: Annotated[Session, Depends(get_session)],
    nutrition: Annotated[NutritionProvider, Depends(get_nutrition)],
    brands: Annotated[NutritionProvider, Depends(get_brands)],
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> DiaryService:
    return DiaryService(session, FoodService(session, nutrition, brands, user_id), user_id)


Service = Annotated[DiaryService, Depends(get_diary_service)]


@router.get("/days/{day}")
def get_day(day: date, service: Service) -> DayOut:
    return service.day(day)


@router.get("/months/{year}/{month}")
def get_month(
    year: Annotated[int, Path(ge=2000, le=2100)],
    month: Annotated[int, Path(ge=1, le=12)],
    service: Service,
) -> MonthOut:
    return service.month(year, month)


@router.post("/entries")
def add_entry(body: ManualEntry, service: Service) -> DayOut:
    return service.add_by_hand(body)


@router.patch("/entries/{entry_id}")
def correct_entry(entry_id: UUID, body: EntryChange, service: Service) -> DayOut:
    return service.correct(entry_id, body)


@router.delete("/entries/{entry_id}")
def delete_entry(entry_id: UUID, service: Service) -> DayOut:
    return service.delete(entry_id)


@router.put("/days/{day}/foods/{choice_id}")
def edit_food(day: date, choice_id: UUID, body: LabelFood, service: Service) -> MyFood:
    return service.edit_food(day, choice_id, body)
