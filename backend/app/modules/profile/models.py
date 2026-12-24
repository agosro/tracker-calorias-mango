from uuid import UUID

from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Profile(Base):
    """Preferencias de una cuenta."""

    __tablename__ = "profiles"

    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    theme: Mapped[str] = mapped_column(server_default="cream")
    goal_kcal: Mapped[int] = mapped_column(server_default="1700")
    goal_protein: Mapped[int] = mapped_column(server_default="130")
    goal_carbs: Mapped[int] = mapped_column(server_default="160")
    goal_fat: Mapped[int] = mapped_column(server_default="60")
