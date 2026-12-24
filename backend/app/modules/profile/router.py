from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.security import get_current_user_id
from app.modules.profile.schemas import Goals, Preferences
from app.modules.profile.service import ProfileService

router = APIRouter(prefix="/profile", tags=["profile"])


def get_profile_service(
    session: Annotated[Session, Depends(get_session)],
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ProfileService:
    return ProfileService(session, user_id)


Service = Annotated[ProfileService, Depends(get_profile_service)]


@router.get("/preferences")
def get_preferences(service: Service) -> Preferences:
    return service.preferences()


@router.put("/preferences")
def save_preferences(body: Preferences, service: Service) -> Preferences:
    return service.save(body)


@router.get("/goals")
def get_goals(service: Service) -> Goals:
    return service.goals()


@router.put("/goals")
def save_goals(body: Goals, service: Service) -> Goals:
    return service.save_goals(body)
