from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.profile.repository import ProfileRepository
from app.modules.profile.schemas import Goals, Preferences

__all__ = ["Goals", "ProfileService"]


class ProfileService:
    def __init__(self, session: Session, user_id: UUID) -> None:
        self._session = session
        self._repository = ProfileRepository(session, user_id)

    def preferences(self) -> Preferences:
        profile = self._repository.get()
        return Preferences(theme=profile.theme) if profile else Preferences()

    def goals(self) -> Goals:
        profile = self._repository.get()
        if profile is None:
            return Goals()
        return Goals(
            kcal=profile.goal_kcal,
            protein=profile.goal_protein,
            carbs=profile.goal_carbs,
            fat=profile.goal_fat,
        )

    def save_goals(self, goals: Goals) -> Goals:
        self._repository.save_goals(**goals.model_dump())
        self._session.commit()
        return goals

    def save(self, preferences: Preferences) -> Preferences:
        self._repository.save_theme(preferences.theme)
        self._session.commit()
        return preferences


def delete_user_data(session: Session, user_id: UUID) -> None:
    """No confirma: quien llama guarda todo junto."""
    ProfileRepository(session, user_id).delete_all()
