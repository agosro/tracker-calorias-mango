from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.chat.models import ChatMessage


class ChatRepository:
    def __init__(self, session: Session, user_id: UUID) -> None:
        self._session = session
        self._user_id = user_id

    def last(self, limit: int, since: datetime) -> list[ChatMessage]:
        """Los últimos mensajes desde un momento, del más viejo al más nuevo."""
        newest = self._session.scalars(
            select(ChatMessage)
            .where(
                ChatMessage.user_id == self._user_id,
                ChatMessage.created_at >= since.astimezone(UTC),
            )
            .order_by(ChatMessage.created_at.desc())
            .limit(limit)
        )
        return list(newest)[::-1]

    def get(self, message_id: UUID) -> ChatMessage | None:
        return self._session.scalar(
            select(ChatMessage).where(
                ChatMessage.user_id == self._user_id, ChatMessage.id == message_id
            )
        )

    def add(self, message: ChatMessage) -> ChatMessage:
        message.user_id = self._user_id
        self._session.add(message)
        self._session.flush()
        return message

    def delete_all(self) -> None:
        query = select(ChatMessage).where(ChatMessage.user_id == self._user_id)
        for row in self._session.scalars(query):
            self._session.delete(row)
        self._session.flush()
