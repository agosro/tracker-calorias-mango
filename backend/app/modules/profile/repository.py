from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.profile.models import Profile


class ProfileRepository:
    def __init__(self, session: Session, user_id: UUID) -> None:
        self._session = session
        self._user_id = user_id

    def get(self) -> Profile | None:
        return self._session.get(Profile, self._user_id)

    def save_theme(self, theme: str) -> None:
        self._session.merge(Profile(user_id=self._user_id, theme=theme))

    def save_goals(self, kcal: int, protein: int, carbs: int, fat: int) -> None:
        goals = {"goal_kcal": kcal, "goal_protein": protein}
        goals |= {"goal_carbs": carbs, "goal_fat": fat}
        self._session.merge(Profile(user_id=self._user_id, **goals))

    def delete_all(self) -> None:
        profile = self.get()
        if profile:
            self._session.delete(profile)
            self._session.flush()
