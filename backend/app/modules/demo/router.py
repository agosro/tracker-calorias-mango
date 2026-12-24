from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.core.errors import AppError
from app.core.security import get_current_user_id
from app.integrations.nutrition import get_brands, get_nutrition
from app.integrations.nutrition.base import NutritionProvider
from app.modules.demo.service import DemoService

router = APIRouter(prefix="/demo", tags=["demo"])


class DemoStart(BaseModel):
    # El día de quien entra, para que los ejemplos queden en "hoy"
    day: date


@router.post("/start", status_code=204)
def start(
    body: DemoStart,
    settings: Annotated[Settings, Depends(get_settings)],
    session: Annotated[Session, Depends(get_session)],
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    nutrition: Annotated[NutritionProvider, Depends(get_nutrition)],
    brands: Annotated[NutritionProvider, Depends(get_brands)],
) -> None:
    if not settings.demo:
        raise AppError("not_found", "No hay demo.", 404)
    DemoService(session).start(user_id, body.day, nutrition, brands)


def uses_ai(method: str, path: str) -> bool:
    if method == "POST":
        return path in ("/api/chat/messages", "/api/chat/transcriptions", "/api/chat/recipes")
    if method == "PUT":
        return path.startswith("/api/chat/recipes/")
    return path == "/api/foods/search"


def demo_limits(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    session: Annotated[Session, Depends(get_session)],
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> None:
    """Fuera de la demo no hace nada."""
    if not settings.demo:
        return
    service = DemoService(session)
    if uses_ai(request.method, request.url.path):
        service.use_ai(user_id, settings.demo_visitor_limit, settings.demo_daily_limit)
    else:
        service.check(user_id)
