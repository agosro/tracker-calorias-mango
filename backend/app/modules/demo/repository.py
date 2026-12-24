from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.demo.models import DemoVisit


class DemoRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, user_id: UUID) -> DemoVisit | None:
        return self._session.get(DemoVisit, user_id)

    def add(self, user_id: UUID) -> bool:
        """False si ya estaba: dos pedidos a la vez no cargan los ejemplos dos veces."""
        self._session.add(DemoVisit(user_id=user_id))
        try:
            self._session.commit()
        except IntegrityError:
            self._session.rollback()
            return False
        return True

    def older_than(self, limit: datetime) -> list[DemoVisit]:
        query = select(DemoVisit).where(DemoVisit.created_at < limit)
        return list(self._session.scalars(query))

    def uses_since(self, start: datetime) -> int:
        query = select(func.sum(DemoVisit.ai_uses)).where(DemoVisit.created_at >= start)
        return self._session.scalar(query) or 0

    def delete(self, visit: DemoVisit) -> None:
        self._session.delete(visit)
