from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class DemoVisit(Base):
    """Un invitado de la demo. Solo se borran los datos de quien figura acá."""

    __tablename__ = "demo_visits"

    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    # Cuántos pedidos le hizo a la IA
    ai_uses: Mapped[int] = mapped_column(default=0)
